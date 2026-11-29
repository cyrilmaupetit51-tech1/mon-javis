"""Fenêtre de Jarvis — 100 % local (voir jarvis.py pour les pièces)."""
import threading
import tkinter as tk
from tkinter import scrolledtext

import speech_recognition as sr

from jarvis import (ADIEU, arret_rapide, cerveau_pret, charger_oreilles, demarrer_searxng, ecouter, est_un_echo,
                    lire_agenda, parler, preparer, regler_micro, repondre, resume_temps, temps, transcrire, veut_arreter)

FOND = "#070d17"


class Fenetre:
    def __init__(self):
        self.en_marche = False
        self.session = 0              # numéro de la session d'écoute en cours
        self.systemes_prets = False
        self.micro = sr.Recognizer()
        regler_micro(self.micro)

        self.root = tk.Tk()
        self.root.title("J.A.R.V.I.S. — Mode local")
        self.root.geometry("540x600")
        self.root.configure(bg=FOND)
        tk.Label(self.root, text="J.A.R.V.I.S.", font=("Consolas", 28, "bold"), fg="#00e5ff", bg=FOND).pack(pady=(16, 0))
        tk.Label(self.root, text="100 % OPEN SOURCE · RECHERCHE SEARXNG", font=("Consolas", 8, "bold"), fg="#ffb300", bg=FOND).pack(pady=(0, 6))
        self.statut = tk.Label(self.root, text="[ DÉMARRAGE DES SYSTÈMES... ]", font=("Consolas", 11, "bold"), fg="#80deea", bg=FOND)
        self.statut.pack(pady=4)
        self.zone = scrolledtext.ScrolledText(self.root, wrap="word", font=("Segoe UI", 11), bg="#0d1726", fg="#e0f7fa",
                                              height=18, state="disabled", relief="flat", highlightthickness=1,
                                              highlightbackground="#00acc1")
        self.zone.pack(fill="both", expand=True, padx=16, pady=10)
        self.bouton = tk.Button(self.root, text="COUPER L'ÉCOUTE", font=("Consolas", 14, "bold"), bg="#00838f",
                                fg="white", relief="flat", command=self.basculer)
        self.bouton.pack(fill="x", padx=16, pady=(0, 16), ipady=10)
        self.root.protocol("WM_DELETE_WINDOW", self.fermer)

    def ecrire(self, texte):
        def f():
            self.zone.config(state="normal")
            self.zone.insert("end", texte + "\n\n")
            self.zone.see("end")
            self.zone.config(state="disabled")
        self.root.after(0, f)

    def maj_statut(self, texte):
        self.root.after(0, lambda: self.statut.config(text=texte))

    def remettre_bouton(self):
        self.root.after(0, lambda: self.bouton.config(text="RELANCER L'ÉCOUTE", bg="#00838f"))
        self.maj_statut("[ ÉCOUTE COUPÉE ]")

    def actif(self, session):
        """Vrai tant que cette session d'écoute n'a pas été coupée (ou remplacée par une relance)."""
        return self.en_marche and self.session == session

    def basculer(self):
        """Bouton : coupe l'écoute si elle tourne, sinon la (re)lance."""
        if self.en_marche:
            self.en_marche = False
            self.remettre_bouton()
            return
        self.en_marche = True
        self.session += 1
        self.bouton.config(text="COUPER L'ÉCOUTE", bg="#b71c1c")
        threading.Thread(target=self.boucle, args=(self.session,), daemon=True).start()

    def demarrer_systemes(self):
        """Ne se fait qu'une fois : SearXNG, Whisper, calibrage du micro, message d'accueil."""
        self.maj_statut("[ CONNEXION AU RÉSEAU (SearXNG)... ]")
        alerte = demarrer_searxng()
        if alerte:
            self.ecrire("[ALERTE] " + alerte)
        _, nb_ev = lire_agenda()
        accueil = "Bonjour Monsieur. Systèmes locaux opérationnels."
        if nb_ev >= 0:
            accueil += f" {nb_ev} événements chargés depuis votre agenda."
        self.ecrire("J.A.R.V.I.S. : " + accueil)
        self.maj_statut("[ CHARGEMENT DE L'OUÏE (Whisper)... ]")
        charger_oreilles()
        self.maj_statut("[ CALIBRAGE DES CAPTEURS... ]")
        with sr.Microphone() as source:
            self.micro.adjust_for_ambient_noise(source, duration=0.6)
        parler(accueil)
        preparer(ADIEU)
        self.systemes_prets = True

    def boucle(self, session):
        try:
            self.maj_statut("[ VÉRIFICATION DU CERVEAU (Ollama)... ]")
            erreur = cerveau_pret()
            if erreur:
                self.ecrire("[ALERTE] " + erreur)
                return
            if not self.systemes_prets:
                self.demarrer_systemes()
            while self.actif(session):
                self.maj_statut("[ CAPTEURS ACTIFS — À VOTRE ÉCOUTE ]")
                audio = ecouter(self.micro)     # micro ouvert seulement pendant l'écoute
                if not self.actif(session):     # coupé (ou relancé) pendant l'écoute : on jette ce son
                    return
                if audio is None:
                    continue
                temps.clear()
                self.maj_statut("[ TRANSCRIPTION... ]")
                phrase = arret_rapide(audio) or transcrire(audio)
                if not phrase or est_un_echo(phrase):
                    continue
                self.ecrire("Monsieur : " + phrase)
                if veut_arreter(phrase):        # arrêt direct, sans passer par le cerveau
                    self.ecrire("J.A.R.V.I.S. : " + ADIEU + "\n" + resume_temps())
                    parler(ADIEU)
                    break
                self.maj_statut("[ ANALYSE EN COURS... ]")
                texte = repondre(phrase)
                self.ecrire("J.A.R.V.I.S. : " + texte)
                self.maj_statut("[ TRANSMISSION VOCALE... ]")
                parler(texte)
                self.ecrire(resume_temps())
        except Exception as e:
            self.ecrire("[ERREUR SYSTÈME] : " + str(e))
        finally:
            if self.session == session:         # une session remplacée ne touche plus au bouton
                self.en_marche = False
                self.remettre_bouton()

    def fermer(self):
        self.en_marche = False
        self.root.destroy()

    def lancer(self):
        self.root.after(200, self.basculer)   # écoute dès l'ouverture, sans cliquer
        self.root.mainloop()


if __name__ == "__main__":
    Fenetre().lancer()
