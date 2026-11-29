# 🤖 Jarvis — 100 % local et open source

Jarvis tourne **entièrement sur ton PC**. Pas de clé API, pas d'abonnement,
rien n'est envoyé sur internet. Il marche même avec le Wi-Fi coupé.

## Comment ça marche ?
| Pièce | Rôle | Outil (gratuit, open source) |
|---|---|---|
| 🎤 Oreilles | transforme ta voix en texte | **faster-whisper** |
| 🧠 Cerveau | comprend et répond | **Ollama** + modèle **Qwen** |
| 🔊 Bouche | lit la réponse à voix haute | **Piper** (voix « Tom ») |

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

**Étape 5 – Premier lancement AVEC internet** : au tout premier démarrage,
Jarvis télécharge ses « oreilles » (~500 Mo). Ensuite, plus besoin d'internet.

## Le lancer
Double-clique sur **Jarvis.bat.bat** (fenêtre), ou tape `python jarvis.py` (console).
Pour l'arrêter : dis **« stop »**, **« arrête »** ou **« au revoir »** (avec ou sans « Jarvis »).

## Ton agenda (facultatif)
Google Agenda → Paramètres → Importer/Exporter → **Exporter**.
Dézippe, renomme le fichier en `agenda.ics` et mets-le dans le dossier `mon-javis`.

## Les réglages (en haut de `jarvis.py`)
- `MODELE` : `qwen2.5:1.5b` (par défaut) = rapide ; `qwen3.5:4b` ou `qwen2.5:7b` = plus malin mais bien plus lent.
- `TAILLE_WHISPER` : `small` (par défaut) = bon compromis, `base` = plus rapide, `medium` = comprend encore mieux.

## Ce qu'il ne sait plus faire
Chercher sur internet (météo, actualité) : c'est le prix du « 100 % local ».

## Ça ne marche pas ?
- « Ollama ne répond pas » → ouvre l'application Ollama (icône lama).
- Première réponse très lente → normal, le cerveau se charge en mémoire.
- Erreur PyAudio → `pip install pipwin` puis `pipwin install pyaudio`.
