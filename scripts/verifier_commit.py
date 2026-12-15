#!/usr/bin/env python3
"""Contrôle rapide de ce qui entre dans Git : données personnelles, secrets et fichiers qui doivent rester hors du dépôt.

Ne regarde que les lignes ajoutées (pas l'historique) : un fichier ancien ne bloque pas un commit qui n'y touche pas.
Lancé par le hook pre-commit (`.githooks/pre-commit`) et par la CI (`.github/workflows/tests.yml`).

Usage :
  python3 scripts/verifier_commit.py                 # lignes ajoutées dans l'index (avant un commit)
  python3 scripts/verifier_commit.py --depuis <ref>  # lignes ajoutées entre <ref> et HEAD (CI)
Code de sortie : 0 si rien trouvé, 1 sinon (chaque occurrence est affichée avec son fichier).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verifier_donnees_perso import IGNORER, MOTIF  # noqa: E402  même motif que le contrôle avant publication

RACINE = Path(__file__).resolve().parent.parent

# Secrets : formes connues de clés et de jetons (jamais dans le dépôt, voir AGENTS.md)
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\bAKIA[0-9A-Z]{16}\b"                      # AWS
    r"|\bgh[pousr]_[A-Za-z0-9]{30,}\b"            # GitHub
    r"|\bgithub_pat_[A-Za-z0-9_]{40,}\b"
    r"|\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}\b"  # Anthropic, OpenAI
    r"|\bxox[abpr]-[A-Za-z0-9-]{20,}\b"           # Slack
    r"|\bshp(?:at|ss|ca|pa)_[a-f0-9]{32}\b"        # Shopify
    r"|\bpk_[A-Za-z0-9]{30,}\b"                   # Klaviyo (clé privée)
    r"|(?i:\b(?:api[_-]?key|secret|token|password|mot_de_passe)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"'])"
)

# Chemins qui ne doivent jamais être versionnés : contenu du dossier --hors, supports confidentiels, secrets
CHEMINS_INTERDITS = re.compile(
    r"(^|/)(dom|captures|textes|paiement|opquast-devtools)/"
    r"|^formation/.*\.pdf$"
    r"|(^|/)\.env(\.|$)|\.key$|\.pem$"
)
# Adresses de service (pas une personne) : contact@, sav@, dmarc_rua@… ; les autres se masquent ou se confirment
# génériques en les ajoutant à config/adresses-generiques.txt (une par ligne).
ROLES = re.compile(r"^(contact|info|infos|hello|bonjour|service|serviceclient|service-client|sav|support|help|aide|"
                   r"commande|commandes|order|orders|shop|boutique|affiliation|partenariat|presse|press|rgpd|dpo|"
                   r"privacy|legal|juridique|noreply|no-reply|ne-pas-repondre|newsletter|marketing|dmarc[_a-z]*)@", re.I)
GENERIQUES = RACINE / "config" / "adresses-generiques.txt"
TAILLE_MAX = 5 * 1024 * 1024  # au-delà, c'est une capture ou un export, pas du code


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RACINE, capture_output=True, text=True, errors="replace", check=True).stdout


def lignes_ajoutees(diff: str):
    fichier = None
    for ligne in diff.splitlines():
        if ligne.startswith("+++ "):
            fichier = None if ligne[4:] == "/dev/null" else ligne[6:]
        elif ligne.startswith("+") and fichier:
            yield fichier, ligne[1:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--depuis", help="contrôler les lignes ajoutées entre cette référence et HEAD (CI)")
    a = ap.parse_args()
    plage = [f"{a.depuis}...HEAD"] if a.depuis else ["--cached"]

    connues = set()
    if GENERIQUES.exists():
        connues = {l.strip().lower() for l in GENERIQUES.read_text(encoding="utf-8").splitlines()
                   if l.strip() and not l.startswith("#")}
    problemes: list[str] = []
    noms = git("diff", *plage, "--name-only", "--diff-filter=AM").splitlines()
    for nom in noms:
        if CHEMINS_INTERDITS.search(nom):
            problemes.append(f"{nom} : fichier qui doit rester hors du dépôt (dossier --hors, support confidentiel ou secret)")
        chemin = RACINE / nom
        if chemin.is_file() and chemin.stat().st_size > TAILLE_MAX:
            problemes.append(f"{nom} : plus de 5 Mo, à garder hors du dépôt")

    diff = git("diff", *plage, "--unified=0", "--no-color")
    for fichier, texte in lignes_ajoutees(diff):
        for m in SECRETS.finditer(texte):
            problemes.append(f"{fichier} : secret possible « {m.group(0)[:12]}… »")
        for m in MOTIF.finditer(texte):
            contexte = texte[max(0, m.start() - 1):m.end() + 4]
            valeur = m.group(0)
            if not IGNORER.search(contexte) and not ROLES.match(valeur) and valeur.lower() not in connues:
                problemes.append(f"{fichier} : donnée personnelle possible « {m.group(0)} »")

    if problemes:
        for p in problemes[:100]:
            print("  " + p)
        print(f"{len(problemes)} problème(s) : masquer ou retirer avant de valider (voir AGENTS.md). "
              "Ne pas contourner le contrôle avec --no-verify.")
        return 1
    print(f"Contrôle du commit : {len(noms)} fichier(s), aucune donnée personnelle, aucun secret, aucun fichier interdit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
