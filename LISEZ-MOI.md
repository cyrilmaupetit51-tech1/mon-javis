# 🤖 Jarvis — local et open source

Jarvis tourne **entièrement sur ton PC**. Pas de clé API, pas d'abonnement.
Il ne va sur internet **que** pour les questions d'actualité ou de faits précis,
via SearXNG (un moteur de recherche open source installé sur ton PC).

## Comment ça marche ?
| Pièce | Rôle | Outil (gratuit, open source) |
|---|---|---|
| 🎤 Oreilles | transforme ta voix en texte | **faster-whisper** |
| 🧠 Cerveau | comprend et répond | **Ollama** + modèle **Qwen** |
| 🔊 Bouche | lit la réponse à voix haute | **Piper** (voix « Tom ») |
| 🔎 Recherche | cherche l'actualité sur plusieurs moteurs | **SearXNG** |

## L'installer (une seule fois)

**Étape 1 – Python** : python.org → Download. ⚠️ Coche « Add Python to PATH ».

**Étape 2 – Ollama (le cerveau)** : ollama.com → Download → installe.
Puis dans PowerShell :
```
ollama pull qwen2.5:1.5b
```

**Étape 3 – Les pièces Python** : dans PowerShell :
```
cd C:\Users\Mavrick\mon-javis
pip install -r requirements.txt
```

**Étape 4 – La voix** :
```
python -m piper.download_voices --data-dir voix fr_FR-tom-medium
```

**Étape 5 – La recherche internet (SearXNG)** : dans PowerShell :
```
cd C:\Users\Mavrick\mon-javis
git clone --depth 1 https://github.com/searxng/searxng
cd searxng
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```
Pas besoin de le lancer : Jarvis le démarre tout seul, en arrière-plan.

**Étape 6 – Premier lancement AVEC internet** : au tout premier démarrage,
Jarvis télécharge ses « oreilles » (~500 Mo).

## Le lancer
Double-clique sur **Jarvis.bat.bat** (fenêtre), ou tape `python jarvis.py` (console).
Dans la fenêtre, Jarvis écoute dès l'ouverture ; le bouton sert à **couper** ou **relancer** l'écoute.
Pour l'arrêter : dis **« stop »**, **« arrête »** ou **« au revoir »** (avec ou sans « Jarvis »).

## La recherche internet
Pose une question d'actualité ou sur un fait précis :
« Quelles sont les infos aujourd'hui ? », « Qui a gagné le match du PSG ? », « Quelle météo demain à Paris ? »…

Jarvis cherche sur plusieurs moteurs à la fois (Bing, Brave, Wikipédia…), lit les 5 meilleurs résultats
(un par site) et répond en **2 phrases maximum** en citant la source : « Selon Le Monde, … ».

- Il cherche quand la question commence par *qui, quand, combien, quel…* ou contient *actualité, météo,
  score, prix, hier…* (listes `MOTS_ACTU` et `DEBUTS_FAIT` en haut de `jarvis.py` : tu peux en ajouter).
- Il ne cherche **pas** pour l'agenda, l'heure ou « comment vas-tu » (liste `MOTS_LOCAL`).
- Les réglages de SearXNG sont dans `searxng_reglages.yml`.
- ⚠️ Le petit cerveau `qwen2.5:1.5b` résume parfois mal : pour des réponses plus fiables,
  passe `MODELE` à `qwen2.5:7b` (plus lent).

## Ton agenda (facultatif)
Google Agenda → Paramètres → Importer/Exporter → **Exporter**.
Dézippe, renomme le fichier en `agenda.ics` et mets-le dans le dossier `mon-javis`.

## Les réglages (en haut de `jarvis.py`)
- `MODELE` : `qwen2.5:1.5b` (par défaut) = rapide ; `qwen3.5:4b` ou `qwen2.5:7b` = plus malin mais bien plus lent.
- `TAILLE_WHISPER` : `small` (par défaut) = bon compromis, `base` = plus rapide, `medium` = comprend encore mieux.
- `PAUSE_FIN_PHRASE` : secondes de silence avant que Jarvis considère ta phrase finie (1.2 par défaut).
  En dessous de 1, une hésitation coupe ta phrase en deux.
- Au lancement, Jarvis mesure 1 seconde le bruit de la pièce : **ne parle pas pendant « Micro calibré »**.
  Si le bruit de fond (télé, conversation) le déclenche, monte `SEUIL_VOIX_MIN` (150 par défaut) à 300.
- Jarvis se souvient des `MEMOIRE = 5` derniers échanges (le petit cerveau s'en sert assez bien, pas parfaitement).
- « M'entends-tu ? » / « Tu es là ? » : réponse immédiate, sans passer par le cerveau.
- Les phrases courtes passent d'abord par une petite oreille rapide (`WHISPER_RAPIDE = "tiny"`) :
  « stop » / « au revoir » arrêtent Jarvis en 1 à 2 secondes, sans passer par le cerveau.
- `VILLE` : ville utilisée pour la météo quand tu n'en cites pas (Rueil-Malmaison par défaut).
  La météo vient d'**Open-Météo** (gratuit, open source, sans clé) : « Quel temps fait-il à Lyon demain ? ».
- Le micro est coupé pendant que Jarvis parle : il ne s'entend plus lui-même.
- Jarvis ne pose pas de question en retour : il répond directement avec ce qu'il a trouvé.
- Après chaque réponse, Jarvis affiche le temps de chaque étape (⏱ parole, transcription, recherche,
  cerveau, voix, lecture) pour voir ce qui ralentit.
- `NB_SOURCES` : nombre de sites lus pour chaque recherche (5 par défaut).

## Ça ne marche pas ?
- « Ollama ne répond pas » → ouvre l'application Ollama (icône lama).
- Première réponse très lente → normal, le cerveau se charge en mémoire.
- « SearXNG ne démarre pas » → dans PowerShell, lance `searxng\.venv\Scripts\python.exe lancer_searxng.py`
  pour voir l'erreur. Pour tester : ouvre http://127.0.0.1:8888 dans ton navigateur.
- Erreur PyAudio → `pip install pipwin` puis `pipwin install pyaudio`.
