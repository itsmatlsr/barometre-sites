#!/usr/bin/env python3
"""Échantillon de relecture humaine des décisions tranchées par Claude dans le relevé navigateur.

Le relevé tranche environ 95 règles par site « par Claude, à valider ». Plutôt que d'affirmer une validation, on en
tire un échantillon au hasard (graine fixe : le même tirage se refait), une personne relit chaque décision dans le
navigateur, puis le script calcule le taux d'erreur à publier avec le baromètre.

Usage :
  python3 scripts/echantillon_relecture.py --tirer [--n 30] [--graine 2026]   # écrit docs/relecture/echantillon-<date>.csv
  python3 scripts/echantillon_relecture.py --bilan docs/relecture/echantillon-<date>.csv
Dans le CSV, remplir « verdict_humain » (C, NC ou NA) et, si besoin, « commentaire ». Séparateur « ; », s'ouvre dans Excel.
« accepté en bloc » note une décision acceptée par la personne sans la relire une à une : elle est comptée à part et
n'entre jamais dans le taux d'erreur (on ne publie pas un 0 % qui n'a pas été mesuré).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
COLONNES = ["site", "regle", "intitule", "statut_claude", "preuve_claude", "verdict_humain", "commentaire"]


def tirer(n: int, graine: int) -> int:
    fichiers = sorted(RACINE.glob("resultats/releve-*/decisions.json"))
    if not fichiers:
        print("Aucun relevé (resultats/releve-*/decisions.json) : lancer d'abord l'étape releve.", file=sys.stderr)
        return 2
    d = json.loads(fichiers[-1].read_text(encoding="utf-8"))
    ref = {str(r["number"]): r["description"]["fr"] for r in json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))}
    decisions = sorted((site, k, v) for site, regles in d.items() for k, v in regles.items() if v[0] in ("C", "NC", "NA"))
    tirage = random.Random(graine).sample(decisions, min(n, len(decisions)))
    sortie = RACINE / "docs" / "relecture" / f"echantillon-{date.today():%Y-%m-%d}.csv"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLONNES)
        for site, k, v in sorted(tirage, key=lambda x: (x[0], int(x[1]))):
            w.writerow([site, k, ref.get(k, ""), v[0], v[1][:300], "", ""])
    print(f"{len(tirage)} décisions tirées sur {len(decisions)} (graine {graine}, relevé {fichiers[-1].parent.name}) -> {sortie.relative_to(RACINE)}")
    print("Relire chaque décision dans le navigateur, remplir verdict_humain (C, NC ou NA), puis lancer --bilan.")
    return 0


def bilan(fichier: Path) -> int:
    lignes = list(csv.DictReader(fichier.open(encoding="utf-8-sig"), delimiter=";"))
    faites = [l for l in lignes if l["verdict_humain"].strip().upper() in ("C", "NC", "NA")]
    en_bloc = [l for l in lignes if l["verdict_humain"].strip().lower().startswith("accepté en bloc")]
    if en_bloc:
        print(f"{len(en_bloc)} / {len(lignes)} décisions acceptées en bloc, sans relecture une à une : pas de taux d'erreur mesuré pour elles.")
    if not faites:
        print("Aucun verdict humain rempli pour l'instant.")
        return 1
    erreurs = [l for l in faites if l["verdict_humain"].strip().upper() != l["statut_claude"]]
    print(f"{len(faites)} / {len(lignes)} décisions relues ; {len(erreurs)} erreur(s) de Claude, soit {round(100 * len(erreurs) / len(faites))} %.")
    for l in erreurs:
        print(f"  {l['site']}, règle {l['regle']} : Claude {l['statut_claude']}, relecture {l['verdict_humain'].strip().upper()}. {l['commentaire']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tirer", action="store_true")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--graine", type=int, default=2026)
    ap.add_argument("--bilan", type=Path)
    a = ap.parse_args()
    if a.bilan:
        return bilan(a.bilan)
    if a.tirer:
        return tirer(a.n, a.graine)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
