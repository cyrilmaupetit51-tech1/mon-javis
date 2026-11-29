"""Jarvis 100 % local et open source.

Les 4 pièces, toutes sur ton PC :
  🎤 Oreilles  : faster-whisper (transcrit ta voix en texte)
  🧠 Cerveau   : Ollama + modèle Qwen (réfléchit et répond)
  🔊 Bouche    : Piper (lit la réponse à voix haute)
  🔎 Recherche : SearXNG (cherche sur plusieurs moteurs à la fois, pour l'actualité)
"""
import os
import re
import unicodedata
import wave
import tempfile
import datetime
import winsound
import subprocess
import time
from urllib.parse import urlparse

import numpy as np
import requests
import speech_recognition as sr

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# --- Réglages (tu peux les changer) ---
MODELE = "qwen2.5:1.5b"          # cerveau Ollama (voir "ollama list")
OLLAMA_URL = "http://localhost:11434/api/chat"
TAILLE_WHISPER = "small"         # tiny / base / small / medium (plus gros = plus précis mais plus lent)
WHISPER_RAPIDE = "tiny"          # petite oreille ultra-rapide, juste pour repérer « stop » / « au revoir »
DUREE_ORDRE_COURT = 2.5          # secondes : en dessous, on vérifie d'abord si c'est un ordre d'arrêt
VOIX = os.path.join(DOSSIER, "voix", "fr_FR-tom-medium.onnx")
AGENDA = os.path.join(DOSSIER, "agenda.ics")   # facultatif : ton agenda exporté
MOTS_ARRET = ("stop", "stoppe", "stope", "stoque", "stuk", "arret", "arrete", "arretez", "arreter", "au revoir")  # sans accents
SEARXNG_URL = "http://127.0.0.1:8888"   # le moteur de recherche local (voir lancer_searxng.py)
NB_SOURCES = 5                          # nombre de résultats (de sites différents) lus par Jarvis
PAUSE_FIN_PHRASE = 1.2   # secondes de silence qui marquent la fin de ta phrase (plus petit = plus réactif,
                         # mais en dessous de 1 s, une hésitation coupe la phrase en deux)
SEUIL_VOIX_MIN = 150     # énergie minimale considérée comme de la voix (monte-le si le bruit de fond le déclenche)
ADIEU = "Très bien Monsieur. À bientôt."  # préparé à l'avance pour être dit tout de suite

# Jarvis cherche sur internet si la question contient un de ces mots (sans accents)...
MOTS_ACTU = ("actualite", "actu", "nouvelles", "info", "infos", "news", "aujourd hui", "hier", "ce matin",
             "ce soir", "cette semaine", "en ce moment", "recemment", "dernier", "derniere", "derniers",
             "dernieres", "nouveau", "nouvelle", "score", "match", "resultat", "resultats", "election",
             "elections", "meteo", "temps qu il fait", "prix", "cours", "bourse", "sortie", "sorti", "mort",
             "decede", "gagne", "vainqueur", "president", "ministre", "cherche", "recherche", "internet",
             "2025", "2026", "2027")
# ... ou commence par un de ces mots (question sur un fait précis)
DEBUTS_FAIT = ("qui", "quand", "combien", "ou est", "ou se", "quel", "quelle", "quels", "quelles",
               "c est qui", "qu est ce que", "comment s appelle")
# ... mais pas si Monsieur parle de lui ou à Jarvis (« est-ce que tu m'entends ? », « quel est ton nom ? »)
MOTS_PERSONNELS = {"tu", "te", "toi", "ton", "ta", "tes", "je", "j", "me", "mon", "ma", "mes"}
MOTS_CALCUL = ("font", "fait combien", "fois", "divise", "multiplie", "racine carree")
# Mots qui ne disent pas DE QUOI on parle : si la question n'a que ça (« quelles sont les infos ? »),
# Jarvis cherche simplement « actualités du jour ».
MOTS_VIDES = {"jarvis", "dis", "moi", "donne", "donnez", "quelles", "quelle", "quels", "quel", "sont", "est", "les",
              "le", "la", "l", "des", "de", "du", "d", "un", "une", "ce", "qu", "que", "quoi", "il", "y", "a", "se",
              "passe", "t", "s", "on", "en", "aujourd", "hui", "actualite", "actualites", "actu", "actus", "info",
              "infos", "information", "informations", "nouvelles", "news", "jour", "principales", "grandes",
              "dernieres", "ce", "matin", "soir", "moment", "monde", "france", "titres", "resume", "me", "nous",
              "c", "quoi", "neuf", "vous", "pouvez", "peux", "tu", "s il", "plait", "merci", "et"}
# ... sauf si elle parle de l'agenda, de l'heure ou de Jarvis lui-même.
MOTS_LOCAL = ("agenda", "rendez vous", "emploi du temps", "planning", "reunion", "quelle heure",
              "quel jour", "quelle date", "on est quel", "tu t appelles", "qui es tu", "qui etes vous",
              "comment vas tu", "comment allez vous", "ca va")

# Pour dire « selon Le Monde » plutôt que « selon lemonde.fr »
NOMS_SOURCES = {
    "lemonde.fr": "Le Monde", "lefigaro.fr": "Le Figaro", "liberation.fr": "Libération",
    "francetvinfo.fr": "France Info", "franceinfo.fr": "France Info", "bfmtv.com": "BFM TV",
    "ouest-france.fr": "Ouest-France", "20minutes.fr": "20 Minutes", "lexpress.fr": "L'Express",
    "leparisien.fr": "Le Parisien", "lepoint.fr": "Le Point", "nouvelobs.com": "L'Obs",
    "huffingtonpost.fr": "le HuffPost", "tf1info.fr": "TF1 Info", "lci.fr": "LCI", "rfi.fr": "RFI",
    "france24.com": "France 24", "radiofrance.fr": "Radio France", "europe1.fr": "Europe 1",
    "rtl.fr": "RTL", "lesechos.fr": "Les Échos", "latribune.fr": "La Tribune", "lequipe.fr": "L'Équipe",
    "mediapart.fr": "Mediapart", "ladepeche.fr": "La Dépêche", "sudouest.fr": "Sud Ouest",
    "lavoixdunord.fr": "La Voix du Nord", "midilibre.fr": "Midi Libre", "rmcsport.bfmtv.com": "RMC Sport",
    "meteofrance.com": "Météo-France", "lachainemeteo.com": "La Chaîne Météo",
    "wikipedia.org": "Wikipédia", "wikidata.org": "Wikidata", "service-public.fr": "Service-Public",
    "gouvernement.fr": "le Gouvernement", "insee.fr": "l'Insee", "reuters.com": "Reuters",
    "bbc.com": "la BBC", "bbc.co.uk": "la BBC", "lesnumeriques.com": "Les Numériques",
    "numerama.com": "Numerama", "01net.com": "01net", "futura-sciences.com": "Futura",
    "allocine.fr": "AlloCiné", "boursorama.com": "Boursorama", "zonebourse.com": "Zonebourse",
    "msn.com": "MSN", "yahoo.com": "Yahoo", "cnews.fr": "CNews", "actu.fr": "Actu.fr", "lejdd.fr": "le JDD",
    "sofoot.com": "So Foot", "linternaute.com": "L'Internaute", "marianne.net": "Marianne",
    "challenges.fr": "Challenges", "capital.fr": "Capital", "franceinter.fr": "France Inter",
    "francebleu.fr": "France Bleu", "ici.fr": "ICI", "weather.com": "The Weather Channel",
}

MEMOIRE = 5   # nombre d'échanges (question + réponse) gardés en mémoire et renvoyés au cerveau

CONSIGNE = (
    "Tu es J.A.R.V.I.S., l'assistant vocal de ton maître, qui te parle en ce moment au micro. "
    "Tu l'appelles « Monsieur » par politesse : ce n'est pas son prénom. "
    "Réponds directement à son dernier message, même très court, en t'aidant de la conversation qui précède "
    "(s'il t'a dit son prénom ou autre chose, tu t'en souviens). Ne répète pas tes réponses précédentes. "
    "Ne dis jamais que tu n'as pas reçu de demande et ne pose jamais de question. "
    "Vouvoie-le, ton calme de majordome britannique. "
    "Une à trois phrases courtes en français, sans listes ni symboles : tu es lu à voix haute."
)
PAS_DE_DEMANDE = re.compile(r"pas (re[çc]u|eu|entendu) .{0,20}(demande|question|requ[eê]te)"
                            r"|(aucune|pas de) (demande|question|requ[eê]te) (sp[ée]cifique|pr[ée]cise|claire|re[çc]ue)",
                            re.I)

# ---------- Météo (Open-Météo : gratuit, open source, sans clé) ----------
VILLE = "Rueil-Malmaison"                # ville utilisée quand tu ne précises pas (« quel temps fait-il ? »)
METEO_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODAGE_URL = "https://geocoding-api.open-meteo.com/v1/search"
MOTS_METEO = ("meteo", "quel temps", "temps qu il fait", "temps fait il", "temps fera t il", "temps va t il",
              "temps va faire", "pluie", "pleut", "pleuvoir", "pleuvra", "neige", "neiger", "neigera",
              "temperature", "temperatures", "parapluie", "fait il chaud", "fait il froid", "fera t il chaud",
              "fera t il froid", "orage", "orages", "previsions")
CIEL = {0: "ciel dégagé", 1: "ciel plutôt dégagé", 2: "ciel partiellement nuageux", 3: "ciel couvert",
        45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine", 55: "forte bruine",
        56: "bruine verglaçante", 57: "bruine verglaçante", 61: "pluie faible", 63: "pluie", 65: "forte pluie",
        66: "pluie verglaçante", 67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "forte neige",
        77: "grains de neige", 80: "quelques averses", 81: "averses", 82: "fortes averses",
        85: "averses de neige", 86: "fortes averses de neige", 95: "orages", 96: "orages avec grêle",
        99: "orages avec grêle"}
JOURS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")

historique = []
_oreilles = None
_oreille_rapide = None
_bouche = None
_sons_prets = {}   # texte → fichier .wav déjà fabriqué
_dernier_dit = [""]   # dernière phrase prononcée par Jarvis (pour reconnaître son écho)
PAUSE_APRES_PAROLE = 0.3   # secondes de silence après avoir parlé, le temps que le son des haut-parleurs s'éteigne


# ---------- ⏱ CHRONO ----------
temps = {}   # durée de chaque étape de l'échange en cours, en secondes


class chrono:
    """with chrono("cerveau"): ...  → note combien de temps a pris l'étape."""
    def __init__(self, etape):
        self.etape = etape

    def __enter__(self):
        self.debut = time.perf_counter()

    def __exit__(self, *_):
        temps[self.etape] = temps.get(self.etape, 0) + time.perf_counter() - self.debut


def resume_temps():
    """« ⏱ parole 1.4 s · transcription 0.9 s · cerveau 2.1 s (total 4.4 s) »"""
    if not temps:
        return ""
    etapes = " · ".join(f"{e} {s:.1f} s" for e, s in temps.items())
    return f"⏱ {etapes}  (total {sum(temps.values()):.1f} s)"


def ecouter(micro):
    """Ouvre le micro UNIQUEMENT le temps d'écouter Monsieur, puis le referme.
    Pendant que Jarvis parle, le micro est donc coupé : il ne s'entend pas lui-même."""
    with sr.Microphone() as source:
        try:
            return micro.listen(source, timeout=10, phrase_time_limit=15)
        except sr.WaitTimeoutError:
            return None


def est_un_echo(phrase):
    """Vrai si le micro a quand même capté la fin de ce que Jarvis vient de dire (haut-parleurs forts)."""
    mots, dits = set(simplifier(phrase)), set(simplifier(_dernier_dit[0]))
    if len(mots) < 5:                    # phrases courtes (« stop », « quel temps fait-il ? ») : jamais un écho
        return False
    if len(mots & dits) / len(mots) >= 0.85:
        print("(Écho de ma propre voix ignoré :", phrase, ")")
        return True
    return False


def regler_micro(micro):
    """Réglages d'écoute communs à la console et à la fenêtre."""
    micro.pause_threshold = PAUSE_FIN_PHRASE
    micro.non_speaking_duration = min(0.4, PAUSE_FIN_PHRASE)
    # Seuil voix/bruit FIXE : en automatique, il dérivait (parfois sous le bruit de la pièce → Jarvis
    # enregistrait 15 s de bruit et comprenait n'importe quoi ; parfois trop haut → « stop » ignoré).
    micro.dynamic_energy_threshold = False


def calibrer_micro(micro):
    """Mesure le bruit de la pièce (1 s, ne parlez pas) et fixe le seuil voix/bruit juste au-dessus."""
    with sr.Microphone() as source:
        micro.adjust_for_ambient_noise(source, duration=1)
    micro.energy_threshold = max(micro.energy_threshold, SEUIL_VOIX_MIN)
    print(f"(Micro calibré : seuil voix {micro.energy_threshold:.0f})")


# ---------- 🎤 OREILLES ----------
def charger_oreilles():
    """Charge les 2 Whisper dès le démarrage (sinon la 1re phrase attend plusieurs secondes)."""
    global _oreilles, _oreille_rapide
    from faster_whisper import WhisperModel
    for nom, taille in (("_oreilles", TAILLE_WHISPER), ("_oreille_rapide", WHISPER_RAPIDE)):
        if globals()[nom] is None:
            modele = WhisperModel(taille, device="cpu", compute_type="int8")
            silence = np.zeros(16000, dtype=np.float32)          # préchauffage : la 1re écoute est plus lente
            list(modele.transcribe(silence, language="fr", beam_size=1, without_timestamps=True)[0])
            globals()[nom] = modele


# Phrases que Whisper invente sur du bruit (il a appris sur des vidéos sous-titrées)
HALLUCINATIONS = ("amara", "sous-titr", "sous titr", "merci d'avoir regard", "abonnez-vous", "thank you",
                  "thanks for watching", "radio-canada", "s'il vous plaît, abonnez")


def _ecouter(modele, audio, souffle=None, doute_max=0.5, silencieux=False):
    """Transcrit, en jetant les morceaux où Whisper doute qu'il y ait de la parole (bruit de la pièce).
    Renvoie None si le détecteur de voix n'a trouvé aucune parole du tout."""
    brut = audio.get_raw_data(convert_rate=16000, convert_width=2)
    son = np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0
    morceaux, _ = modele.transcribe(son, language="fr", beam_size=1, vad_filter=True,
                                    without_timestamps=True, condition_on_previous_text=False,
                                    initial_prompt=souffle)
    morceaux = list(morceaux)
    if not morceaux:
        return None
    gardes = []
    for m in morceaux:
        texte = m.text.strip()
        if m.no_speech_prob > doute_max or m.avg_logprob < -1.0 or any(h in texte.lower() for h in HALLUCINATIONS):
            if not silencieux:
                print(f"(Bruit ignoré : « {texte} »)")
            continue
        gardes.append(texte)
    return " ".join(gardes).strip()


def entendre(audio):
    """Transforme ce que le micro a capté en phrase ('' si ce n'était que du bruit).

    Son court : l'oreille rapide (0,5 s) passe d'abord. Si c'est « stop » / « au revoir », on s'arrête là ;
    si elle n'a entendu personne parler (simple bruit), on n'appelle pas le gros Whisper (3,5 s pendant
    lesquelles le micro serait fermé et Jarvis sourd) ; sinon le gros Whisper transcrit la phrase."""
    charger_oreilles()
    # durée enregistrée = ta phrase + l'attente de fin de phrase (PAUSE_FIN_PHRASE)
    temps["parole"] = len(audio.frame_data) / (audio.sample_rate * audio.sample_width)
    if temps["parole"] <= DUREE_ORDRE_COURT:
        with chrono("détection arrêt"):
            # le souffle aide à reconnaître ces mots, mais pousse à les inventer sur du bruit : on exige donc
            # que Whisper soit sûr d'avoir entendu quelqu'un parler (doute_max bas)
            phrase = _ecouter(_oreille_rapide, audio, souffle="Stop. Au revoir. Arrête.", doute_max=0.3,
                              silencieux=True)
        if phrase is None:              # aucune parole détectée : juste du bruit
            return ""
        if veut_arreter(phrase):
            return phrase
    return transcrire(audio)


def transcrire(audio):
    """Transforme l'audio du micro en texte, sur le PC (pas Google)."""
    charger_oreilles()
    with chrono("transcription"):
        return _ecouter(_oreilles, audio) or ""


def simplifier(phrase):
    """« Qu'est-ce que l'actu ? » → ['qu', 'est', 'ce', 'que', 'l', 'actu'] (minuscules, sans accents)."""
    texte = unicodedata.normalize("NFD", phrase.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")  # enlève les accents
    return re.sub(r"[^a-z0-9 ]", " ", texte).split()


def veut_arreter(phrase):
    """Vrai si la phrase (courte) demande d'arrêter : « stop », « arrête », « au revoir »..."""
    mots = simplifier(phrase)
    if len(mots) > 5:  # une longue phrase est une vraie question, pas un ordre d'arrêt
        return False
    texte = " " + " ".join(mots) + " "
    if any(f" {m} " in texte for m in MOTS_ARRET):
        return True
    # « Stop » dit seul est souvent mal entendu (« Stup », « Sto... », « Stun ») : on l'accepte s'il est seul
    sans_jarvis = [m for m in mots if not m.startswith(("jarvi", "jervi")) and m not in ("j", "arrive")]
    return len(sans_jarvis) == 1 and sans_jarvis[0].startswith(("sto", "stu"))


# ---------- 🔊 BOUCHE ----------
SCRIPT_VOIX_WINDOWS = (
    "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$fr = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'fr*' } | Select-Object -First 1; "
    "if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }; $s.Speak($env:JARVIS_TEXTE)"
)


def synthetiser(texte, fichier):
    """Fabrique le fichier son avec Piper."""
    global _bouche
    if _bouche is None:
        from piper import PiperVoice
        _bouche = PiperVoice.load(VOIX)
    with wave.open(fichier, "wb") as w:
        _bouche.synthesize_wav(texte, w)


def preparer(texte):
    """Fabrique le son à l'avance : il sera joué sans attendre (ex. l'au revoir)."""
    try:
        fichier = os.path.join(tempfile.gettempdir(), f"jarvis_pret_{len(_sons_prets)}.wav")
        synthetiser(texte, fichier)
        _sons_prets[texte] = fichier
    except Exception as e:
        print("(Son non préparé :", e, ")")


def parler(texte):
    """Lit le texte avec Piper (local). Secours : voix Windows (locale aussi).
    Le micro est fermé pendant ce temps (voir ecouter) : Jarvis ne s'entend pas parler."""
    _dernier_dit[0] = texte
    try:
        fichier = _sons_prets.get(texte)
        if not fichier:
            fichier = os.path.join(tempfile.gettempdir(), "jarvis_voix.wav")
            with chrono("voix"):
                synthetiser(texte, fichier)
        with chrono("lecture"):
            winsound.PlaySound(fichier, winsound.SND_FILENAME)
    except Exception as e:
        print("(Piper indisponible :", e, "→ voix Windows)")
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", SCRIPT_VOIX_WINDOWS],
            env={**os.environ, "JARVIS_TEXTE": texte},
            creationflags=0x08000000, check=False,
        )
    time.sleep(PAUSE_APRES_PAROLE)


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


# ---------- 🔎 RECHERCHE INTERNET (SearXNG, local) ----------
def parle_actu(question):
    texte = " " + " ".join(simplifier(question)) + " "
    return any(f" {m} " in texte for m in MOTS_ACTU)


def doit_chercher(question):
    """Vrai si la question parle d'actualité ou d'un fait précis (et pas de l'agenda ni de Jarvis)."""
    mots = simplifier(question)
    while mots[:1] in (["jarvis"], ["dis"], ["dites"], ["moi"]):
        mots = mots[1:]                       # « Jarvis, dis-moi qui a gagné... » → « qui a gagné... »
    texte = " " + " ".join(mots) + " "
    if any(f" {m} " in texte for m in MOTS_LOCAL + MOTS_CALCUL):
        return False
    if parle_actu(question):
        return True
    if MOTS_PERSONNELS & set(mots):                # conversation avec Jarvis, pas un fait à chercher
        return False
    return any(texte.startswith(f" {d} ") for d in DEBUTS_FAIT)


def searxng_pret():
    try:
        return requests.get(SEARXNG_URL, timeout=2).ok
    except Exception:
        return False


def demarrer_searxng():
    """Lance SearXNG en arrière-plan (fenêtre cachée) s'il ne tourne pas déjà. Renvoie '' ou un message."""
    if searxng_pret():
        return ""
    python_searxng = os.path.join(DOSSIER, "searxng", ".venv", "Scripts", "python.exe")
    if not os.path.exists(python_searxng):
        return "Recherche internet désactivée : SearXNG n'est pas installé (voir LISEZ-MOI)."
    subprocess.Popen([python_searxng, os.path.join(DOSSIER, "lancer_searxng.py")], cwd=DOSSIER,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     env={**os.environ, "PYTHONIOENCODING": "utf-8"}, creationflags=0x08000000)
    for _ in range(40):                        # attend jusqu'à 20 secondes
        if searxng_pret():
            return ""
        time.sleep(0.5)
    return "SearXNG ne démarre pas : lance « searxng\\.venv\\Scripts\\python.exe lancer_searxng.py » pour voir l'erreur."


def nom_source(url):
    """https://www.lemonde.fr/... → « Le Monde » ; https://www.exemple.com/... → « Exemple »"""
    domaine = urlparse(url).netloc.lower().split(":")[0]
    for d, nom in sorted(NOMS_SOURCES.items(), key=lambda x: -len(x[0])):   # le plus précis d'abord
        if domaine == d or domaine.endswith("." + d):
            return nom
    morceaux = domaine.removeprefix("www.").split(".")
    return morceaux[-2].capitalize() if len(morceaux) >= 2 else domaine


def chercher(question):
    """Cherche sur plusieurs moteurs via SearXNG. Renvoie une liste de (source, titre, extrait), 1 par site."""
    params = {"q": question, "format": "json", "language": "fr", "categories": "general"}
    if parle_actu(question):
        params["categories"] = "news,general"
        if all(m in MOTS_VIDES for m in simplifier(question)):   # question vague → titres des dernières 24 h
            params.update(q="actualité France", categories="news", time_range="day")
    rep = requests.get(f"{SEARXNG_URL}/search", timeout=15, params=params)
    rep.raise_for_status()
    resultats, sites_vus = [], set()
    for r in rep.json().get("results", []):
        source = nom_source(r.get("url", ""))
        titre = (r.get("title") or "").strip()
        extrait = " ".join((r.get("content") or "").split())[:400]
        if source in sites_vus or not (titre or extrait):
            continue
        sites_vus.add(source)
        resultats.append((source, titre, extrait))
        if len(resultats) >= NB_SOURCES:
            break
    return resultats


PETITS_MOTS = {"le", "la", "les", "l'", "un", "une", "des", "il", "elle", "ils", "elles", "on", "ce", "cette",
               "ces", "c'est", "en", "depuis", "aujourd'hui", "demain", "hier", "actuellement", "oui", "non"}


def raccourcir(texte, max_phrases=2):
    """Garde seulement les 2 premières phrases (au cas où le cerveau serait bavard)."""
    # un point suivi d'un espace = fin de phrase (« Weather.com » n'en est pas une)
    phrases = [p.strip() for p in re.findall(r".+?(?:[.!?]+(?=\s|$)|$)", texte.strip()) if p.strip()]
    phrases = phrases[:max_phrases]
    if len(phrases) > 1 and phrases[-1][-1] not in ".!?":   # dernière phrase coupée en plein milieu → on l'enlève
        phrases.pop()
    return " ".join(phrases)


# ---------- 🌦 MÉTÉO (Open-Météo) ----------
def parle_meteo(question):
    texte = " " + " ".join(simplifier(question)) + " "
    return any(f" {m} " in texte for m in MOTS_METEO)


PAS_UNE_VILLE = {"jarvis", "monsieur", "meteo", "quel", "quelle", "est", "il", "demain", "aujourd", "dis",
                 "dites", "merci", "bonjour", "va", "fera", "fait"} | {j.lower() for j in JOURS}
LIAISONS = {"en", "sur", "de", "du", "la", "le", "les", "d", "l"}   # Aix-en-Provence, Boulogne-sur-Mer...
PREPOSITIONS = {"a", "au", "aux", "en", "pour", "sur", "vers", "dans", "de", "du"}


def ville_demandee(question):
    """« Quel temps fait-il à Lyon demain ? » → « Lyon » ; rien de précisé → VILLE."""
    mots = re.findall(r"[\wÀ-ÿ'’-]+", question)
    for i, mot in enumerate(mots[1:], 1):          # le 1er mot a toujours une majuscule : on l'ignore
        # (« Quel temps fait-il ? À Lyon ! » : le « À » a une majuscule mais n'est pas la ville)
        if mot[0].isupper() and simplifier(mot)[0] not in PAS_UNE_VILLE | PREPOSITIONS:
            ville = [mot]
            for suite in mots[i + 1:]:                 # « Aix en Provence »
                if suite[0].isupper() or suite.lower() in LIAISONS:
                    ville.append(suite)
                else:
                    break
            while ville[-1].lower() in LIAISONS:
                ville.pop()
            return " ".join(ville)
    return VILLE


def jour_demande(question):
    """Nombre de jours à partir d'aujourd'hui : 0 = aujourd'hui, 1 = demain, ..."""
    texte = " " + " ".join(simplifier(question)) + " "
    if " apres demain " in texte:
        return 2
    if " demain " in texte:
        return 1
    aujourd_hui = datetime.date.today().weekday()
    for i, jour in enumerate(JOURS):
        if f" {jour.lower()} " in texte:
            return (i - aujourd_hui) % 7
    return 0


def localiser(ville):
    """« Lyon » → (« Lyon », latitude, longitude), en France d'abord, sinon dans le monde."""
    for pays in ({"countryCode": "FR"}, {}):
        rep = requests.get(GEOCODAGE_URL, timeout=8,
                           params={"name": ville, "count": 1, "language": "fr", **pays})
        rep.raise_for_status()
        lieux = rep.json().get("results") or []
        if lieux:
            return lieux[0]["name"], lieux[0]["latitude"], lieux[0]["longitude"]
    return None


def degres(t):
    t = round(t)
    return f"moins {-t} degrés" if t < 0 else f"{t} degré" + ("s" if t > 1 else "")


def meteo(question):
    """Répond directement avec les données d'Open-Météo, sans passer par le cerveau."""
    ville, jour = ville_demandee(question), jour_demande(question)
    try:
        lieu = localiser(ville)
        if not lieu:
            return f"Mes excuses Monsieur, je ne trouve pas la ville {ville}."
        nom, lat, lon = lieu
        rep = requests.get(METEO_URL, timeout=8, params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 7,
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max",
        })
        rep.raise_for_status()
        d = rep.json()
    except Exception as e:
        print("(Open-Météo injoignable :", e, ")")
        return "Mes excuses Monsieur, le service météo ne répond pas pour le moment."

    jour_ = {k: v[jour] for k, v in d["daily"].items()}
    pluie = jour_.get("precipitation_probability_max")
    mini, maxi = round(jour_["temperature_2m_min"]), round(jour_["temperature_2m_max"])
    fin = f"entre {'moins ' + str(-mini) if mini < 0 else mini} et {degres(maxi)}"
    if pluie is not None:
        fin += ", pas de pluie prévue." if pluie < 10 else f", avec {pluie} pour cent de risque de pluie."
    else:
        fin += "."
    ciel = CIEL.get(jour_["weather_code"], "temps variable")
    if jour == 0:
        c = d["current"]
        texte = (f"Monsieur, il fait actuellement {degres(c['temperature_2m'])} à {nom}, "
                 f"{CIEL.get(c['weather_code'], 'temps variable')}")
        if abs(c["apparent_temperature"] - c["temperature_2m"]) >= 3:
            texte += f", ressenti {degres(c['apparent_temperature'])}"
        if c["wind_speed_10m"] >= 30:
            texte += f", avec du vent à {round(c['wind_speed_10m'])} kilomètres heure"
        return texte + f". Aujourd'hui, {ciel}, {fin}"
    quand = {1: "Demain", 2: "Après-demain"}.get(jour)
    if not quand:
        date = datetime.date.fromisoformat(jour_["time"])
        quand = JOURS[date.weekday()]
    return f"{quand} à {nom}, {ciel}, {fin}"


def sans_questions(texte):
    """Enlève les questions que le cerveau poserait quand même (« Souhaitez-vous autre chose ? »)."""
    phrases = re.findall(r".+?(?:[.!?…]+(?=\s|$)|$)", texte.strip())
    gardees = [p.strip() for p in phrases if p.strip() and not p.strip().endswith("?")]
    return " ".join(gardees)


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


def memoriser(question, reponse):
    """Garde les MEMOIRE derniers échanges : ils sont renvoyés au cerveau à chaque question."""
    historique.extend([{"role": "user", "content": question}, {"role": "assistant", "content": reponse}])
    del historique[:-2 * MEMOIRE]


def demander_au_cerveau(systeme, question, options):
    with chrono("cerveau"):
        rep = requests.post(OLLAMA_URL, timeout=180, json={
            "model": MODELE,
            "messages": [{"role": "system", "content": systeme}] + historique
                        + [{"role": "user", "content": question}],
            "stream": False,
            "think": False,
            "options": options,
        })
        rep.raise_for_status()
    return sans_questions(rep.json()["message"]["content"])


PRESENCE = ("m entends tu", "m entend tu", "m entendu", "tu m entends", "tu m entend", "vous m entendez", "m entendez vous",
            "tu es la", "es tu la", "t es la", "vous etes la", "etes vous la", "tu m ecoutes", "tu m ecoute")
OUI_PRESENT = "Oui Monsieur, je vous entends parfaitement."


def verifie_presence(question):
    """« M'entends-tu ? », « Tu es là ? » (phrase courte) → Jarvis répond oui tout de suite."""
    mots = [m for m in simplifier(question) if not m.startswith(("jarvi", "jervi")) and m not in ("est", "ce", "que")]
    texte = " " + " ".join(mots) + " "
    return len(mots) <= 5 and any(f" {p} " in texte for p in PRESENCE)


def repondre(question):
    if verifie_presence(question):                  # réponse immédiate, sans cerveau
        memoriser(question, OUI_PRESENT)
        return OUI_PRESENT
    if parle_meteo(question):                       # météo : Open-Météo, réponse directe
        with chrono("météo"):
            texte = meteo(question)
        memoriser(question, texte)
        return texte
    now = datetime.datetime.now()
    date = f"Date actuelle : {JOURS[now.weekday()]} {now:%d/%m/%Y à %H:%M}."
    resultats = []
    if doit_chercher(question):
        try:
            with chrono("recherche"):
                resultats = chercher(question)
        except Exception as e:
            print("(Recherche internet impossible :", e, ")")

    if resultats:
        lus = "\n".join(f"- Source : {s}. {t}. {x}" for s, t, x in resultats)
        systeme = (
            f"{CONSIGNE}\n{date}\n\n"
            f"Résultats de ta recherche internet pour sa question :\n{lus}\n\n"
            "Réponds avec ces résultats en citant la source en quelques mots (« selon Le Monde »). "
            "Pour l'actualité en général, donne les 2 titres les plus importants."
        )
        options = {"num_predict": 130, "temperature": 0.3}
    else:
        agenda, _ = lire_agenda()
        systeme = f"{CONSIGNE}\n{date}\n\nAgenda de Monsieur :\n{agenda}"
        options = {"num_predict": 120, "temperature": 0.6}

    texte = demander_au_cerveau(systeme, question, options)
    if not texte or PAS_DE_DEMANDE.search(texte):  # filet de sécurité : il redemande une fois, plus fermement
        print("(Réponse vide ou « pas de demande » écartée, nouvel essai)")
        texte = demander_au_cerveau(systeme + f"\n\nMonsieur vient de te dire : « {question} ». Réponds-lui.",
                                    question, {**options, "temperature": 0.2})
        if PAS_DE_DEMANDE.search(texte):
            texte = ""
    if resultats:
        texte = raccourcir(re.sub(r"[*\[\]]", "", texte))                 # enlève ** et [ ]
        cite = re.search(r"\b(selon|d'apr[eè]s|source)\b", texte, re.I)
        if texte and not cite and not any(s.lower() in texte.lower() for s, _, _ in resultats):
            # source oubliée → on l'ajoute (« Le PSG a gagné » → « Selon X, le PSG a gagné » ; « Harry » reste « Harry »)
            premier = texte.split()[0]
            if premier.lower() in PETITS_MOTS:
                texte = premier.lower() + texte[len(premier):]
            texte = f"Selon {resultats[0][0]}, {texte}"
    if not texte:
        texte = "Mes excuses Monsieur, je n'ai pas de réponse fiable à cela."
    memoriser(question, texte)
    return texte


# ---------- Version console ----------
def main():
    erreur = cerveau_pret()
    if erreur:
        print(erreur)
        return
    alerte = demarrer_searxng()
    if alerte:
        print(alerte)
    micro = sr.Recognizer()
    regler_micro(micro)
    print("(Chargement de Whisper...)")
    charger_oreilles()
    parler("Bonjour Monsieur. Dites « stop » ou « au revoir » pour m'arrêter.")
    preparer(ADIEU)
    calibrer_micro(micro)
    while True:
        print("🎤 Je vous écoute...")
        audio = ecouter(micro)
        if audio is None:
            continue
        temps.clear()
        phrase = entendre(audio)
        if not phrase or est_un_echo(phrase):
            continue
        print("Vous :", phrase)
        if veut_arreter(phrase):        # arrêt direct, sans passer par le cerveau
            print(resume_temps())
            parler(ADIEU)
            break
        texte = repondre(phrase)
        print("Jarvis :", texte)
        parler(texte)
        print(resume_temps())


if __name__ == "__main__":
    main()
