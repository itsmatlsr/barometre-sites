#!/usr/bin/env python3
"""Feuille de route du passage dans eServices Manager : un audit « <site>, Baromètre du <date> » par boutique.

ESM sert de tableau de bord au client et à sa direction (choix du 26/11/2026). Pour que le score d'ESM soit le taux de
conformité du baromètre, chaque passage crée UN audit par boutique qui porte le statut final de chaque règle tranchée
(conforme, non conforme, non applicable). Les règles non testées ou écartées n'y entrent pas : elles ne comptent pas
non plus dans le taux. Chaque non-conformité porte en commentaire sa priorité, le temps estimé pour cette boutique et
le correctif, pour que le client sache quoi corriger d'abord ; les autres règles une phrase fixe (la preuve détaillée
reste dans la vue Expert qualité de la page de suivi).

Lit le dernier resultats/barometre-<date>/barometre.csv et le dernier resultats/plan-aq-*/actions.csv (s'il existe).
Usage : python3 scripts/passage_esm.py [--service "<site>"]
Sorties dans resultats/barometre-<date>/ :
  esm-passage.csv         site ; code_service ; audit ; critere ; regle ; resultat ; commentaire (une ligne par règle)
  esm-passage-resume.csv  site ; audit ; criteres ; conformes ; non_conformes ; non_applicables ; taux_attendu ; note_attendue
Le taux attendu sert de contrôle : après la saisie, le score ESM de l'audit doit lui être égal.
Code de sortie : 0, ou 2 si le CSV du baromètre manque.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
from parc import ARBITRE, SITES  # noqa: E402

RESULTAT = {"conforme": "Conforme", "non conforme": "Non conforme", "non applicable": "Non applicable"}
COLONNES = ["site", "code_service", "audit", "critere", "regle", "intitule", "resultat", "commentaire"]
LIMITE = 400  # longueur gardée pour un commentaire ESM (lu par le client)


def note(score: float) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 65 else "D" if score >= 50 else "E"


def lire_csv(f: Path | None) -> list[dict]:
    return list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines(), delimiter=";")) if f else []


def dernier(motif: str) -> Path | None:
    t = sorted(RACINE.glob(motif))
    return t[-1] if t else None


def jours(x: float) -> str:
    return str(round(x, 2)).rstrip("0").rstrip(".").replace(".", ",")


def commentaire(l: dict, action: dict | None) -> str:
    """Ce que le client lit dans ESM. Non-conformité : priorité, temps pour cette boutique, correctif, puis le constat,
    coupé à LIMITE. Conforme ou non applicable : une phrase fixe, la preuve détaillée reste dans la vue Expert de la page."""
    if l["statut_retenu"] != "non conforme":
        return "Confirmé par au moins deux sources (baromètre Opquast). Détail des preuves : page de suivi, vue Expert qualité."
    preuve = " ".join((l.get("decision_et_raison") or l.get("determinant") or "").split())
    if ARBITRE:  # ESM est vu par le client : on n'y nomme pas la personne qui arbitre
        preuve = preuve.replace(ARBITRE, "l'arbitre qualité")
    tete = ""
    if action:
        part = float(action["jours"]) / max(1, int(action["sites_touches"]))
        tete = (f"Priorité {action['priorite']} (environ {jours(part)} jour pour cette boutique). "
                f"Correctif : {' '.join(action['recommandation'].split())} ")
    texte = tete + (f"Constat : {preuve}" if preuve else "")
    return (texte[:LIMITE - 1].rstrip() + "…") if len(texte) > LIMITE else (texte or "Non conforme, confirmé par au moins deux sources.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--service", help="une seule boutique")
    a = ap.parse_args()
    source = dernier("resultats/barometre-*/barometre.csv")
    if not source:
        print("Aucun resultats/barometre-<date>/barometre.csv : lancer d'abord l'étape synthese.", file=sys.stderr)
        return 2
    date = source.parent.name.removeprefix("barometre-")
    jjmm = f"{date[8:10]}/{date[5:7]}/{date[:4]}"
    actions = {x["regle"]: x for x in lire_csv(dernier("resultats/plan-aq-*/actions.csv"))}
    codes = {s["nom"]: s["code"] for s in SITES}

    lignes, resume = [], {}
    for l in lire_csv(source):
        if a.service and l["site"] != a.service:
            continue
        r = RESULTAT.get(l["statut_retenu"])
        if not r:
            continue  # non testé ou écartée : hors de l'audit, comme hors du taux
        audit = f"{l['site']}, Baromètre du {jjmm}"
        lignes.append({"site": l["site"], "code_service": codes.get(l["site"], ""), "audit": audit,
                       "critere": f"opquast-{l['regle']}", "regle": l["regle"], "intitule": l.get("intitule", ""),
                       "resultat": r, "commentaire": commentaire(l, actions.get(l["regle"]))})
        s = resume.setdefault(l["site"], {"site": l["site"], "audit": audit, "criteres": 0, "conformes": 0, "non_conformes": 0, "non_applicables": 0})
        s["criteres"] += 1
        s[{"Conforme": "conformes", "Non conforme": "non_conformes", "Non applicable": "non_applicables"}[r]] += 1
    lignes.sort(key=lambda x: (x["site"], int(x["regle"])))
    for s in resume.values():
        t = 100 * s["conformes"] / max(1, s["conformes"] + s["non_conformes"])
        s["taux_attendu"], s["note_attendue"] = round(t, 1), note(t)

    for nom, rangs, cols in (("esm-passage.csv", lignes, COLONNES),
                             ("esm-passage-resume.csv", sorted(resume.values(), key=lambda x: x["site"]),
                              ["site", "audit", "criteres", "conformes", "non_conformes", "non_applicables", "taux_attendu", "note_attendue"])):
        with (source.parent / nom).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, delimiter=";")
            w.writeheader()
            w.writerows(rangs)
    print(f"Source : {source.relative_to(RACINE)}" + ("" if actions else " (pas de plan d'assurance qualité : commentaires sans priorité)"))
    for s in sorted(resume.values(), key=lambda x: x["site"]):
        print(f"  {s['audit']} : {s['criteres']} critères ({s['conformes']} C, {s['non_conformes']} NC, {s['non_applicables']} NA), "
              f"score ESM attendu {s['taux_attendu']} % ({s['note_attendue']})")
    print(f"Feuille de route : {(source.parent / 'esm-passage.csv').relative_to(RACINE)} ; contrôle : esm-passage-resume.csv")
    print(f"À demander à la personne avant l'agent : créer {len(resume)} audit(s) dans eServices Manager.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
