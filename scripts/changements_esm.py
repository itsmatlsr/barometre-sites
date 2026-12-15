#!/usr/bin/env python3
"""Liste les statuts à reporter dans eServices Manager : ce qui a changé depuis le dernier report.

Compare le statut retenu de chaque règle et de chaque site entre le CSV du dernier report (la référence) et le
dernier `resultats/barometre-<date>/barometre.csv`. Seules les lignes qui changent sont à saisir dans ESM : le reste
y est déjà. Les corrections décidées après un passage vont dans l'audit « Baromètre du <date> » de la boutique (clé « passage »
de referentiel/audits-esm.json, créé avec scripts/passage_esm.py) ; sans lui, dans les audits par famille. Sert de feuille de route à l'agent eServices Manager (`.claude/skills/barometre-sites/references/eservices-manager.md`).

Usage :
  python3 scripts/changements_esm.py                       # référence : le dernier resultats/esm-report-*/barometre.csv
  python3 scripts/changements_esm.py --avant <csv>         # référence donnée (fichier, ou « git:<commit>:<chemin> »)
  python3 scripts/changements_esm.py --enregistrer         # après le report : la version reportée devient la référence
Sortie : resultats/barometre-<date>/esm-a-reporter.csv (site ; règle ; ancien ; nouveau ; audit ESM ; commentaire).
Code de sortie : 0 (y compris quand rien n'a changé), 2 si la référence ou le CSV du jour manque.
"""
from __future__ import annotations

import argparse
import csv
import io
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
ABREGE = {"conforme": "C", "non conforme": "NC", "non applicable": "NA", "non testé": "NT", "": "absent"}
COLONNES = ["site", "regle", "intitule", "ancien", "nouveau", "audit_esm", "famille", "commentaire"]
# Audits qu'on ne réécrit jamais : le résultat du robot reste celui du robot (notre décision va dans un audit à nous)
FAMILLES_INTOUCHABLES = {"basics"}


def familles_audits() -> dict[str, str]:
    """identifiant d'audit ESM -> famille (scripts, contre_examen, releve, complement…) d'après referentiel/audits-esm.json"""
    import json
    f = RACINE / "referentiel" / "audits-esm.json"
    if not f.exists():
        return {}
    d = json.loads(f.read_text(encoding="utf-8"))
    return {ident: famille for famille, v in d.items() if isinstance(v, dict) and famille != "noms"
            for ident in v.values() if isinstance(ident, str)}


def audits_passage() -> dict[str, str]:
    """site -> audit « Baromètre du <date> » du dernier passage (clé « passage » de referentiel/audits-esm.json)."""
    import json
    f = RACINE / "referentiel" / "audits-esm.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    base = d.get("base", "")
    return {site: base + ident for site, ident in (d.get("passage") or {}).items() if site != "date"}


def audit_cible(urls: str, familles: dict[str, str]) -> tuple[str, str]:
    """Premier audit de la règle qui n'est pas un audit du robot ; sinon rien (l'agent cherche ou crée l'audit)."""
    for url in filter(None, (u.strip() for u in urls.split(" ; "))):
        famille = familles.get(url.rstrip("/").rsplit("/", 1)[-1], "inconnue")
        if famille not in FAMILLES_INTOUCHABLES:
            return url, famille
    return "", "à trouver"


def lire(source: str) -> dict[tuple[str, str], dict]:
    if source.startswith("git:"):
        _, ref, chemin = source.split(":", 2)
        texte = subprocess.run(["git", "show", f"{ref}:{chemin}"], cwd=RACINE, capture_output=True, text=True, check=True).stdout
    else:
        texte = Path(source).read_text(encoding="utf-8-sig")
    lignes = csv.DictReader(io.StringIO(texte.lstrip("﻿")), delimiter=";")
    return {(l["site"], l["regle"]): l for l in lignes}


def dernier(motif: str) -> Path | None:
    trouves = sorted(RACINE.glob(motif))
    return trouves[-1] if trouves else None


def commentaire(l: dict) -> str:
    """Le commentaire saisi dans ESM : la décision et sa raison, sinon ce qui a déterminé le statut ; jamais de donnée perso
    (les CSV sont déjà masqués et contrôlés avant publication)."""
    texte = l.get("decision_et_raison") or l.get("determinant") or ""
    return " ".join(texte.split())[:900]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--avant", help="CSV de référence (fichier ou git:<commit>:<chemin>)")
    ap.add_argument("--enregistrer", action="store_true", help="la version du jour devient la référence du prochain report")
    a = ap.parse_args()

    apres_csv = dernier("resultats/barometre-*/barometre.csv")
    if not apres_csv:
        print("Aucun resultats/barometre-<date>/barometre.csv : lancer d'abord l'étape synthese.", file=sys.stderr)
        return 2
    date = apres_csv.parent.name.removeprefix("barometre-")

    if a.enregistrer:
        cible = RACINE / "resultats" / f"esm-report-{date}" / "barometre.csv"
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(apres_csv, cible)
        print(f"Référence du prochain report : {cible.relative_to(RACINE)}")
        return 0

    avant_src = a.avant or (str(p) if (p := dernier("resultats/esm-report-*/barometre.csv")) else None)
    if not avant_src:
        print("Pas de référence : donner --avant (le CSV de l'état déjà saisi dans ESM).", file=sys.stderr)
        return 2
    avant, apres = lire(avant_src), lire(str(apres_csv))

    familles = familles_audits()
    passage = audits_passage()  # depuis le 26/11/2026 : les corrections vont dans l'audit du passage de la boutique
    changes = []
    for cle in sorted(apres, key=lambda k: (k[0], int(k[1]) if k[1].isdigit() else 0)):
        n, v = apres[cle], avant.get(cle, {})
        ancien, nouveau = ABREGE.get(v.get("statut_retenu", ""), v.get("statut_retenu", "")), ABREGE.get(n["statut_retenu"], n["statut_retenu"])
        if ancien != nouveau:
            changes.append({"site": cle[0], "regle": cle[1], "intitule": n.get("intitule", ""), "ancien": ancien,
                            "nouveau": nouveau, **dict(zip(("audit_esm", "famille"), (passage[cle[0]], "passage") if cle[0] in passage
                                                         else audit_cible(n.get("audit_esm", ""), familles))),
                            "commentaire": commentaire(n)})

    sortie = apres_csv.parent / "esm-a-reporter.csv"
    with sortie.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, delimiter=";")
        w.writeheader()
        w.writerows(changes)
    par_site: dict[str, int] = {}
    for c in changes:
        par_site[c["site"]] = par_site.get(c["site"], 0) + 1
    sans_audit = sum(1 for c in changes if not c["audit_esm"])
    print(f"Référence : {avant_src}")
    print(f"{len(changes)} statut(s) à reporter dans eServices Manager"
          + (" : " + ", ".join(f"{s} {n}" for s, n in par_site.items()) if changes else "."))
    if sans_audit:
        print(f"{sans_audit} sans audit à nous (seulement le robot, ou aucun) : chercher la règle dans les audits du site "
              "(referentiel/audits-esm.json, jamais ceux du robot), sinon la saisir dans un nouvel audit « règles complémentaires N ».")
    print(f"Feuille de route : {sortie.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
