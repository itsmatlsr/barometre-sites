#!/usr/bin/env python3
"""Liste les écarts entre sources qui n'ont pas encore de décision après l'étape « synthese ».

Un écart (une source dit conforme, une autre non conforme) doit être tranché par une décision écrite : générale dans
ANALYSE_SOURCES de scripts/lecture_critique.py (clé « * »), ou propre à un site dans config/decisions.json. Un écart
qui n'a reçu que le texte générique « à vérifier » de la lecture critique n'est PAS tranché, même s'il a un statut.

Usage : python3 scripts/ecarts_sans_decision.py
Code de sortie : 0 si tout est tranché, 1 s'il reste des écarts (listés site par site), 2 si la synthèse n'a pas tourné.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def main() -> int:
    fichiers = sorted(RACINE.glob("resultats/lecture-critique-*/lecture.json"))
    if not fichiers:
        print("Aucune lecture critique : lancer d'abord python3 scripts/barometre.py --hors <dossier> --etapes synthese", file=sys.stderr)
        return 2
    d = json.loads(fichiers[-1].read_text(encoding="utf-8"))
    sys.path.insert(0, str(RACINE / "scripts"))
    from lecture_critique import ANALYSE_SOURCES  # noqa: E402  (décisions générales + config/decisions.json)

    def decide(site: str, e: dict) -> bool:
        regle = str(e.get("regle", ""))
        if (site, regle) in ANALYSE_SOURCES or ("*", regle) in ANALYSE_SOURCES:
            return True  # décision écrite
        # sans décision écrite : seuls les écarts tranchés par une règle automatique de la lecture critique comptent
        return e.get("statut") in ("C", "NC", "NA") and e.get("type") not in ("écart", "écart à vérifier")
    restes = [(site, e["regle"]) for site, v in d.items() if not site.startswith("_")
              for e in v.get("ecarts", []) if str(e.get("regle", "")).isdigit() and not decide(site, e)]
    print(f"Lecture critique : {fichiers[-1].relative_to(RACINE)}")
    if not restes:
        print("Tous les écarts ont une décision.")
        return 0
    par_site: dict[str, list[str]] = {}
    for site, regle in restes:
        par_site.setdefault(site, []).append(str(regle))
    print(f"{len(restes)} écart(s) sans décision :")
    for site, regles in par_site.items():
        print(f"  {site} : règles {', '.join(regles)}")
    print("Trancher chacun avec les quatre questions de la skill, puis relancer l'étape synthese.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
