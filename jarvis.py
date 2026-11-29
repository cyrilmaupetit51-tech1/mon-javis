"""Jarvis 100 % local et open source.

Les 3 pièces, toutes sur ton PC :
  🎤 Oreilles  : faster-whisper (transcrit ta voix en texte)
  🧠 Cerveau   : Ollama + modèle Qwen (réfléchit et répond)
  🔊 Bouche    : Piper (lit la réponse à voix haute)
"""
import os
import re
import unicodedata
import wave
import tempfile
import datetime
import winsound
import subprocess

import numpy as np
import requests
import speech_recognition as sr

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# --- Réglages (tu peux les changer) ---
MODELE = "qwen3.5:4b"            # cerveau Ollama (voir "ollama list")
OLLAMA_URL = "http://localhost:11434/api/chat"
TAILLE_WHISPER = "small"         # tiny / base / small / medium (plus gros = plus précis mais plus lent)
VOIX = os.path.join(DOSSIER, "voix", "fr_FR-tom-medium.onnx")
AGENDA = os.path.join(DOSSIER, "agenda.ics")   # facultatif : ton agenda exporté
MOTS_ARRET = ("stop", "arrete", "arretez", "arreter", "au revoir")  # sans accents

CONSIGNE = (
    "Tu es J.A.R.V.I.S., l'assistant vocal de Monsieur. "
    "Vouvoie-le et appelle-le 'Monsieur', avec le ton calme et précis d'un majordome britannique. "
    "Pour les questions sur son emploi du temps, réponds à partir de l'agenda ci-dessous. "
    "Tu n'as pas accès à internet : si on te demande l'actualité ou la météo, dis-le poliment. "
    "Réponds en 2 à 3 phrases courtes, en français, sans listes ni symboles, car tu es lu à voix haute."
)
JOURS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")

historique = []
_oreilles = None
_bouche = None


# ---------- 🎤 OREILLES ----------
def transcrire(audio):
    """Transforme l'audio du micro en texte, sur le PC (pas Google)."""
    global _oreilles
    if _oreilles is None:
        from faster_whisper import WhisperModel
        _oreilles = WhisperModel(TAILLE_WHISPER, device="cpu", compute_type="int8")
    brut = audio.get_raw_data(convert_rate=16000, convert_width=2)
    son = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    morceaux, _ = _oreilles.transcribe(son, language="fr", beam_size=1, vad_filter=True)
    return " ".join(m.text for m in morceaux).strip()


def veut_arreter(phrase):
    """Vrai si la phrase (courte) demande d'arrêter : « stop », « arrête », « au revoir »..."""
    texte = unicodedata.normalize("NFD", phrase.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")  # enlève les accents
    mots = re.sub(r"[^a-z ]", " ", texte).split()
    if len(mots) > 5:  # une longue phrase est une vraie question, pas un ordre d'arrêt
        return False
    texte = " " + " ".join(mots) + " "
    return any(f" {m} " in texte for m in MOTS_ARRET)


# ---------- 🔊 BOUCHE ----------
SCRIPT_VOIX_WINDOWS = (
    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$fr = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'fr*' } | Select-Object -First 1; "
    "if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }; $s.Speak($env:JARVIS_TEXTE)"
)


def parler(texte):
    """Lit le texte avec Piper (local). Secours : voix Windows (locale aussi)."""
    global _bouche
    try:
        if _bouche is None:
            from piper import PiperVoice
            _bouche = PiperVoice.load(VOIX)
        fichier = os.path.join(tempfile.gettempdir(), "jarvis_voix.wav")
        with wave.open(fichier, "wb") as w:
            _bouche.synthesize_wav(texte, w)
        winsound.PlaySound(fichier, winsound.SND_FILENAME)
    except Exception as e:
        print("(Piper indisponible :", e, "→ voix Windows)")
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", SCRIPT_VOIX_WINDOWS],
            env={**os.environ, "JARVIS_TEXTE": texte},
            creationflags=0x08000000, check=False,
        )


# ---------- 📅 AGENDA (fichier local) ----------
def lire_agenda():
    """Lit agenda.ics s'il existe. Renvoie (texte, nombre d'événements ou -1)."""
    if not os.path.exists(AGENDA):
        return "Aucun agenda fourni.", -1
    try:
        import icalendar
        with open(AGENDA, "rb") as f:
            cal = icalendar.Calendar.from_ical(f.read())
        aujourd_hui = datetime.date.today()
        debut, fin = aujourd_hui - datetime.timedelta(days=2), aujourd_hui + datetime.timedelta(days=45)
        evenements = []
        for ev in cal.walk("VEVENT"):
            dtstart = ev.get("DTSTART")
            if not dtstart:
                continue
            d = dtstart.dt
            if isinstance(d, datetime.datetime):
                d = d.astimezone() if d.tzinfo else d
                date_ev, heure = d.date(), d.strftime(" à %Hh%M")
            else:
                date_ev, heure = d, " (journée)"
            if debut <= date_ev <= fin:
                ligne = f"- {JOURS[date_ev.weekday()]} {date_ev:%d/%m/%Y}{heure} : {ev.get('SUMMARY', 'Événement')}"
                lieu = str(ev.get("LOCATION", "")).strip()
                if lieu:
                    ligne += f" | Lieu : {lieu}"
                evenements.append((date_ev.isoformat() + heure, ligne))
        evenements.sort()
        if not evenements:
            return "Aucun événement dans les 45 prochains jours.", 0
        return "\n".join(l for _, l in evenements), len(evenements)
    except Exception as e:
        return f"Agenda illisible : {e}", -1


# ---------- 🧠 CERVEAU ----------
def cerveau_pret():
    """Vérifie qu'Ollama tourne et que le modèle est là. Renvoie un message d'erreur ou ''."""
    try:
        noms = [m["name"] for m in requests.get("http://localhost:11434/api/tags", timeout=3).json()["models"]]
    except Exception:
        return "Ollama ne répond pas : lance l'application Ollama."
    if MODELE not in noms:
        return f"Modèle absent : tape « ollama pull {MODELE} »."
    return ""


def repondre(question):
    now = datetime.datetime.now()
    agenda, _ = lire_agenda()
    systeme = f"{CONSIGNE}\nDate actuelle : {JOURS[now.weekday()]} {now:%d/%m/%Y à %H:%M}.\n\nAgenda de Monsieur :\n{agenda}"
    historique.append({"role": "user", "content": question})
    del historique[:-6]  # garde seulement les 6 derniers messages
    rep = requests.post(OLLAMA_URL, timeout=180, json={
        "model": MODELE,
        "messages": [{"role": "system", "content": systeme}] + historique,
        "stream": False,
        "think": False,
        "options": {"num_predict": 120, "temperature": 0.6},
    })
    rep.raise_for_status()
    texte = rep.json()["message"]["content"].strip()
    if not texte:
        texte = "Mes excuses Monsieur, pourriez-vous répéter ?"
    historique.append({"role": "assistant", "content": texte})
    return texte


# ---------- Version console ----------
def main():
    erreur = cerveau_pret()
    if erreur:
        print(erreur)
        return
    micro = sr.Recognizer()
    micro.pause_threshold = 1.5
    parler("Bonjour Monsieur. Dites « stop » ou « au revoir » pour m'arrêter.")
    with sr.Microphone() as source:
        micro.adjust_for_ambient_noise(source, duration=0.6)
        while True:
            print("🎤 Je vous écoute...")
            try:
                audio = micro.listen(source, timeout=10, phrase_time_limit=20)
            except sr.WaitTimeoutError:
                continue
            phrase = transcrire(audio)
            if not phrase:
                continue
            print("Vous :", phrase)
            if veut_arreter(phrase):
                parler("Très bien Monsieur. À bientôt.")
                break
            texte = repondre(phrase)
            print("Jarvis :", texte)
            parler(texte)


if __name__ == "__main__":
    main()
