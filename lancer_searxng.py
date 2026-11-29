"""Démarre SearXNG (le moteur de recherche de Jarvis) sur ce PC, à l'adresse http://127.0.0.1:8888

SearXNG est prévu pour Linux : sous Windows il lui manque le module « pwd ».
On lui en donne un faux (il ne s'en sert que pour une base Valkey qu'on n'utilise pas).

À lancer avec le Python de SearXNG :
    searxng\\.venv\\Scripts\\python.exe lancer_searxng.py
"""
import os
import sys
import types

DOSSIER = os.path.dirname(os.path.abspath(__file__))
os.environ["SEARXNG_SETTINGS_PATH"] = os.path.join(DOSSIER, "searxng_reglages.yml")
sys.path.insert(0, os.path.join(DOSSIER, "searxng"))

if "pwd" not in sys.modules:
    try:
        import pwd  # noqa: F401  (existe sous Linux)
    except ImportError:
        sys.modules["pwd"] = types.ModuleType("pwd")

from searx.webapp import app  # noqa: E402

if __name__ == "__main__":
    print("SearXNG démarre sur http://127.0.0.1:8888 (laisse cette fenêtre ouverte)")
    app.run(host="127.0.0.1", port=8888, debug=False, use_reloader=False, threaded=True)
