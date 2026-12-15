#!/usr/bin/env python3
"""Plan d'assurance qualité : priorise les non-conformités du dernier baromètre et estime leur coût.

Règle par règle (une action corrige une règle sur tous les sites où elle est non conforme), à partir de
`resultats/barometre-<date>/barometre.csv`, de `referentiel/recommandations.csv` (recommandation et niveau du
correctif) et des étiquettes Opquast (`referentiel/opquast-checklist-v5.json`). Tout est déterministe : mêmes résultats,
même plan. Les hypothèses (gravité, effort, jours) sont en tête de fichier, à ajuster puis à relancer.

Priorité = gravité × nombre de sites touchés ÷ effort :
- gravité 3 : obligation légale ou risque majeur (thèmes E-commerce, Données personnelles, Sécurité, étiquette Privacy ;
  étiquette Accessibilité, l'accessibilité étant une obligation de résultat pour l'e-commerce depuis le 28/06/2025) ;
  gravité 2 : SEO, Écoconception, Mobile ; gravité 1 : le reste ;
- effort selon le niveau du correctif (paramétrage 1, contenu 2, thème 2, plateforme 3…).
P1 si la priorité vaut 9 ou plus, P2 de 4 à 9, P3 en dessous.

Coût en jours-personne : un socle commun (thème, gabarit) se corrige une fois puis se déploie site par site ;
le reste se corrige site par site. Le plan reste en jours-personne : aucun montant en euros (choix du 26/11/2026).

Usage : python3 scripts/plan_aq.py
Sorties : resultats/plan-aq-<date>/actions.csv (une ligne par règle) et projection.csv (score et note par site
si les actions P1, puis P1 et P2, sont faites).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))

# Hypothèses du plan (à ajuster, puis relancer)
GRAVITE_THEMES = {"E-commerce", "Données personnelles", "Sécurité"}
GRAVITE_3_TAGS = {"Privacy", "Accessibilité"}
GRAVITE_2_TAGS = {"SEO", "Écoconception", "Mobile"}
# niveau du correctif -> (effort de 1 à 3, jours pour le socle commun, jours par site)
EFFORT = {
    "paramétrage": (1, 0.0, 0.25), "configuration": (1, 0.0, 0.25),
    "contenu": (2, 0.0, 0.5), "formulaire": (2, 0.0, 0.5), "marque": (2, 0.0, 0.5),
    "thème": (2, 1.0, 0.25), "template": (2, 1.0, 0.25),
    "serveur": (3, 0.0, 0.5), "plateforme": (3, 0.0, 1.0),
}
EFFORT_INCONNU = (2, 0.0, 0.5)  # règle sans recommandation écrite : à chiffrer au cas par cas


def note(score: float) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 65 else "D" if score >= 50 else "E"


def lire_csv(chemin: Path, sep: str = ";") -> list[dict]:
    return list(csv.DictReader(chemin.read_text(encoding="utf-8-sig").splitlines(), delimiter=sep))


def main() -> int:
    dossiers = sorted(RACINE.glob("resultats/barometre-*/barometre.csv"))
    if not dossiers:
        print("Aucun resultats/barometre-<date>/barometre.csv : lancer d'abord l'étape synthese.", file=sys.stderr)
        return 2
    source = dossiers[-1]
    date = source.parent.name.removeprefix("barometre-")
    lignes = lire_csv(source)
    reco = {r["code"]: r for r in lire_csv(RACINE / "referentiel" / "recommandations.csv", ",")}
    meta = {str(r["number"]): r["metadata"] for r in json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))}

    nc_sites: dict[str, list[str]] = defaultdict(list)
    info: dict[str, dict] = {}
    compte: dict[str, dict[str, int]] = defaultdict(lambda: {"C": 0, "NC": 0})
    for l in lignes:
        if l["statut_retenu"] == "conforme":
            compte[l["site"]]["C"] += 1
        elif l["statut_retenu"] == "non conforme":
            compte[l["site"]]["NC"] += 1
            nc_sites[l["regle"]].append(l["site"])
            info[l["regle"]] = l

    actions = []
    for regle, sites in nc_sites.items():
        m = meta.get(regle, {})
        tags, theme = set(m.get("Tags", [])), info[regle]["theme"]
        gravite = 3 if (theme in GRAVITE_THEMES or tags & GRAVITE_3_TAGS) else 2 if tags & GRAVITE_2_TAGS else 1
        r = reco.get(regle, {})
        niveau = r.get("niveau", "") or "à chiffrer"
        effort, socle, par_site = EFFORT.get(niveau, EFFORT_INCONNU)
        priorite = gravite * len(sites) / effort
        jours = socle + par_site * len(sites)
        actions.append({
            "priorite": "P1" if priorite >= 9 else "P2" if priorite >= 4 else "P3",
            "indice": round(priorite, 1), "regle": regle, "theme": theme, "intitule": info[regle]["intitule"],
            "sites_touches": len(sites), "sites": ", ".join(sorted(sites)), "gravite": gravite,
            "etiquettes": ", ".join(sorted(tags - {"Basics"})), "niveau_correctif": niveau, "effort": effort,
            "jours": round(jours, 2),
            "recommandation": r.get("recommandation", "") or "à préciser",
        })
    actions.sort(key=lambda a: (-a["indice"], -a["sites_touches"], int(a["regle"])))

    sortie = RACINE / "resultats" / f"plan-aq-{date}"
    sortie.mkdir(parents=True, exist_ok=True)
    with (sortie / "actions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(actions[0]), delimiter=";")
        w.writeheader()
        w.writerows(actions)

    projection = []
    for site in sorted(compte):
        c, nc = compte[site]["C"], compte[site]["NC"]
        ligne = {"site": site, "score_actuel": round(100 * c / (c + nc)), "note_actuelle": note(100 * c / (c + nc))}
        for lot, garder in (("apres_P1", {"P1"}), ("apres_P1_P2", {"P1", "P2"})):
            corrigees = sum(1 for a in actions if a["priorite"] in garder and site in a["sites"].split(", "))
            s = 100 * (c + corrigees) / (c + nc)
            ligne[f"score_{lot}"], ligne[f"note_{lot}"] = round(s), note(s)
        projection.append(ligne)
    with (sortie / "projection.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(projection[0]), delimiter=";")
        w.writeheader()
        w.writerows(projection)

    print(f"Source : {source.relative_to(RACINE)}")
    for p in ("P1", "P2", "P3"):
        lot = [a for a in actions if a["priorite"] == p]
        print(f"  {p} : {len(lot)} actions, {sum(a['sites_touches'] for a in lot)} non-conformités, {round(sum(a['jours'] for a in lot), 1)} jours")
    for l in projection:
        print(f"  {l['site']} : {l['score_actuel']} ({l['note_actuelle']}) -> P1 {l['score_apres_P1']} ({l['note_apres_P1']})"
              f" -> P1+P2 {l['score_apres_P1_P2']} ({l['note_apres_P1_P2']})")
    print(f"Sorties : {sortie.relative_to(RACINE)}/actions.csv, projection.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
