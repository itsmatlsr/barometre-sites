"""Outils communs des tests : copie temporaire du projet (rien n'écrit dans le vrai dépôt) et site de test local."""
from __future__ import annotations

import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SITE_TEST = Path(__file__).resolve().parent / "site-test"


def copie_projet(ecrans: str, config: dict | None = None) -> Path:
    """Copie scripts/ et referentiel/ dans un dossier temporaire (dont le nom contient un espace, exprès),
    avec le CSV d'écrans et la config donnés. node_modules est relié, pas copié."""
    dossier = Path(tempfile.mkdtemp(prefix="barometre test "))
    shutil.copytree(RACINE / "scripts", dossier / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(RACINE / "referentiel", dossier / "referentiel")
    for f in ("package.json", "requirements.txt"):
        shutil.copy2(RACINE / f, dossier / f)
    if (RACINE / "node_modules").exists():
        os.symlink(RACINE / "node_modules", dossier / "node_modules")
    (dossier / "scripts" / "ecrans_en_ligne.csv").write_text(ecrans, encoding="utf-8")
    (dossier / "config").mkdir()
    if config is not None:
        import json
        (dossier / "config" / "parc.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    return dossier


def lancer(dossier: Path, *cmd: str, timeout: int = 300) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "BAROMETRE_CONFIG"}
    prog = [sys.executable] if cmd[0].endswith(".py") else ["node"]
    return subprocess.run(prog + list(cmd), cwd=dossier, capture_output=True, text=True, timeout=timeout, env=env)


class SiteLocal:
    """Sert tests/site-test sur 127.0.0.1, port libre, le temps d'un test."""

    def __enter__(self) -> str:
        gestion = functools.partial(SilencieuxHandler, directory=str(SITE_TEST))
        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), gestion)
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.serveur.server_address[1]}"

    def __exit__(self, *exc) -> None:
        self.serveur.shutdown()
        self.serveur.server_close()


class SilencieuxHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def nettoyer(dossier: Path) -> None:
    shutil.rmtree(dossier, ignore_errors=True)
