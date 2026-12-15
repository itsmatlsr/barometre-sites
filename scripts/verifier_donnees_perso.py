#!/usr/bin/env python3
"""Cherche des e-mails et numéros de téléphone dans ce qui va être publié : les dossiers de résultats récents
(par défaut, modifiés depuis 36 heures, ce qui couvre un passage de nuit commencé la veille) et la page de suivi.

Les scripts masquent déjà noms, e-mails et téléphones ; ce contrôle vérifie qu'il ne reste rien avant publication.

Usage : python3 scripts/verifier_donnees_perso.py [--heures 36] [--tout]
Code de sortie : 0 si rien trouvé, 1 sinon (chaque occurrence est affichée avec son fichier et sa ligne).
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MOTIF = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}|(?:\+33 ?|\b0)[1-9](?:[ .-]?[0-9]{2}){4}\b", re.I)
IGNORER = re.compile(r"exemple\.|example\.|@2x|@3x|@media|@import|@font-face|@keyframes|@supports|@[0-9]+\.[0-9]+\.|@[0-9a-f]+\.js|00 ?00 ?00 ?00")  # versions, fichiers, numéros factices


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--heures", type=float, default=36, help="âge maximal des dossiers de résultats contrôlés")
    ap.add_argument("--tout", action="store_true", help="contrôler tous les résultats, quel que soit leur âge")
    a = ap.parse_args()
    limite = 0 if a.tout else time.time() - a.heures * 3600
    # âge pris sur chaque fichier : un fichier réécrit dans un dossier ancien est contrôlé aussi
    fichiers = [f for f in (RACINE / "resultats").rglob("*")
                if f.is_file() and f.suffix in (".json", ".csv", ".md", ".html", ".txt", ".log") and f.stat().st_mtime >= limite]
    page = RACINE / "suivi-barometre.html"
    if page.exists():
        fichiers.append(page)
    # adresses confirmées génériques par la personne (config/adresses-generiques.txt) : jamais signalées
    generiques = RACINE / "config" / "adresses-generiques.txt"
    connues = {l.strip().lower() for l in generiques.read_text(encoding="utf-8").splitlines()
               if l.strip() and not l.startswith("#")} if generiques.exists() else set()
    trouves = []
    for f in fichiers:
        for n, ligne in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in MOTIF.finditer(ligne):
                # exemples, @media, fichiers versionnés… jugés sur la valeur elle-même et ce qui la touche
                contexte = ligne[max(0, m.start() - 1):m.end() + 4]
                if not IGNORER.search(contexte) and m.group(0).lower() not in connues:
                    trouves.append((f.relative_to(RACINE), n, m.group(0)))
    print(f"{len(fichiers)} fichier(s) contrôlé(s).")
    for f, n, v in trouves[:200]:
        print(f"  {f}:{n}  {v}")
    if trouves:
        print(f"{len(trouves)} donnée(s) personnelle(s) possible(s) : masquer avant de publier (ou confirmer qu'il s'agit d'une adresse générique).")
        return 1
    print("Aucune adresse e-mail ni numéro de téléphone trouvé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
