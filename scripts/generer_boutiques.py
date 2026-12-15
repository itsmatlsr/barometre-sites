#!/usr/bin/env python3
"""Une page par boutique, à remettre au client : sa note, ses points forts, ses priorités, rien sur les autres boutiques.

Sans eServices Manager, c'est le livrable du client et de sa direction ; avec ESM, c'est la version à joindre à un
devis ou à présenter en réunion (le tableau de bord vivant est l'audit « Baromètre du <date> » dans ESM).
Aucune autre boutique n'est nommée : le rang est donné sur l'ensemble du parc, sans les noms. Aucun montant en euros :
le temps est donné en jours. Même modèle de page que le suivi (referentiel/modele-suivi.html), mêmes données
(l'état du baromètre et le dernier plan d'assurance qualité, lus par suivi_vues).

Usage : python3 scripts/generer_boutiques.py [--service "<site>"]
Sortie : resultats/boutiques-<date>/<id>.html (date du dernier baromètre)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suivi_commun import ETAT, RACINE, SERVICES, charger_annexes, charger_etat, e  # noqa: E402
from suivi_vues import (CSS_VUES, SENS_NOTE, boutiques_notees, objectifs_opquast, pastille_note,  # noqa: E402
                        plan_courant, taux_par_theme)

CSS_PAGE = """
.wrap { max-width: 980px; }
.bloc { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 20px 22px; display: grid; gap: 12px; }
.bloc h2 { margin: 0; }
.barres { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.barres li { display: grid; grid-template-columns: minmax(120px, 220px) 1fr 48px; gap: 10px; align-items: center; font-size: 14px; }
.barres .b { height: 10px; border-radius: 6px; background: var(--na-bg); overflow: hidden; }
.barres .b i { display: block; height: 100%; background: var(--accent); }
.barres .v { font-family: var(--f-mono); text-align: right; }
.etapes { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: 14px; color: var(--muted); }
.etapes .fl { color: var(--muted); }
@media (max-width: 560px) { .barres li { grid-template-columns: 1fr 44px; } .barres .b { grid-column: 1 / -1; grid-row: 2; } }
@media print { .wrap { max-width: none; } details { display: block; } details > summary { display: none; } }
"""


def tete() -> str:
    page = (RACINE / "referentiel" / "modele-suivi.html").read_text(encoding="utf-8")
    t = page[:page.index('<div class="wrap">')]
    t = re.sub(r"<title>.*?</title>", "<title>{titre}</title>", t, count=1, flags=re.S)
    return t.replace("</style>", CSS_VUES + CSS_PAGE + "</style>", 1)


def priorite_li(a: dict, obj: dict) -> str:
    j = float(a["jours"]) / max(1, int(a["sites_touches"]))
    jj = str(round(j, 2)).rstrip("0").rstrip(".").replace(".", ",")
    pourquoi = obj.get(a["regle"], "")
    return (f'<li><strong>{e(a["intitule"])}</strong>'
            + (f'<span class="pq">Pourquoi : {e(pourquoi)}.</span>' if pourquoi else "")
            + f'<span class="cq">Ce qu\'il faut faire : {e(a["recommandation"])}</span>'
            f'<span class="tq">Règle Opquast {e(a["regle"])} · environ {jj} jour</span></li>')


def page_boutique(s: dict, rang: int, total: int, mini: int, maxi: int, actions: list[dict], proj: dict, obj: dict, date: str) -> str:
    nom = s["nom"]
    mes = sorted([a for a in actions if nom in a["sites"].split(", ")], key=lambda a: (a["priorite"], -float(a["indice"])))
    p = proj.get(nom)
    o = ['<div class="wrap">',
         '<header class="bandeau"><div class="eyebrow">Baromètre qualité Opquast V5 · mesure du ' + e(date) + '</div>',
         f'<h1>{e(nom)}</h1>',
         '<p class="lede">Le taux de conformité de votre boutique aux règles Opquast, chaque résultat confirmé par au moins deux sources, '
         'et les corrections qui comptent le plus pour vos clients.</p></header>']
    o.append('<section class="bloc"><div class="fc-tete">'
             f'<div><span class="cs-val">{s["score"]}<small> %</small></span> {pastille_note(s["note"])}</div>'
             f'<p>Niveau <strong>{e(SENS_NOTE.get(s["note"], ""))}</strong> · {rang}<sup>e</sup> sur {total} boutiques mesurées '
             f'(de {mini} à {maxi} % dans l\'ensemble du parc)</p></div>')
    if p:
        o.append('<div class="etapes"><span>Votre note</span>' + pastille_note(p["note_actuelle"])
                 + '<span class="fl">→ après les corrections prioritaires</span>' + pastille_note(p["note_apres_P1"])
                 + '<span class="fl">→ après le second lot</span>' + pastille_note(p["note_apres_P1_P2"]) + '</div>')
    o.append('</section>')
    themes = taux_par_theme(nom, n=None, minimum=3)
    if themes:
        o.append('<section class="bloc"><h2>Par thème</h2><p class="note">Part des règles respectées dans chaque thème Opquast.</p><ul class="barres">')
        o += [f'<li><span>{e(t)}</span><span class="b"><i style="width:{v}%"></i></span><span class="v">{v} %</span></li>' for t, v in themes]
        o.append('</ul></section>')
    risques = [a for a in mes if a["gravite"] == "3"]
    if risques:
        o.append('<section class="bloc"><h2>Les points qui vous exposent</h2><p class="note">Règles liées à une obligation '
                 '(accessibilité, obligatoire pour l\'e-commerce depuis juin 2025 ; données personnelles ; information du consommateur) '
                 f'et non respectées sur votre boutique : {len(risques)}.</p><ul class="risques">')
        o += [f'<li><strong>{e(a["intitule"])}</strong><span>{e(obj.get(a["regle"], ""))}.</span></li>' for a in risques[:8]]
        o.append('</ul>' + (f'<p class="note">Et {len(risques) - 8} autre(s) dans la liste des corrections ci-dessous.</p>' if len(risques) > 8 else '') + '</section>')
    for prio, titre, ouvert in (("P1", "Corrections prioritaires", True), ("P2", "Second lot", False), ("P3", "Pour aller plus loin", False)):
        lot = [a for a in mes if a["priorite"] == prio]
        if not lot:
            continue
        j = sum(float(a["jours"]) / max(1, int(a["sites_touches"])) for a in lot)
        o.append(f'<details class="acc bloc"{" open" if ouvert else ""}><summary><span class="acc-t">{titre}</span>'
                 f'<span class="acc-r">{len(lot)} correction(s) · environ {round(j)} jour(s)</span></summary><div class="acc-body"><ol class="prio">')
        o += [priorite_li(a, obj) for a in lot]
        o.append('</ol></div></details>')
    o.append('<details class="acc glossaire"><summary><span class="acc-t">Comment lire ces chiffres</span><span class="acc-r">méthode</span></summary><div class="acc-body"><ul class="mini">'
             '<li><strong>Règle Opquast</strong> : une bonne pratique du web, vérifiable (référentiel Opquast V5, 245 règles).</li>'
             '<li><strong>Taux de conformité</strong> : règles respectées ÷ règles vérifiées ; les règles qui ne s\'appliquent pas à votre boutique ne comptent pas.</li>'
             '<li><strong>Note</strong> : A dès 90 %, B dès 80 %, C dès 65 %, D dès 50 %, E en dessous.</li>'
             '<li><strong>Deux preuves</strong> : chaque résultat est confirmé par au moins deux outils ou lectures ; quand ils se contredisent, une personne relit la règle et tranche par écrit.</li>'
             '<li><strong>Temps</strong> : estimation en jours de travail pour votre boutique ; une solution commune à plusieurs boutiques est préparée une fois.</li>'
             '<li><strong>Mesure en lecture seule</strong> : aucune commande, aucun paiement, aucun formulaire envoyé.</li>'
             '</ul></div></details>')
    o.append('<footer>Baromètre qualité des sites, référentiel Opquast V5. Page générée par scripts/generer_boutiques.py.</footer></div>')
    return "\n".join(o)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--service", help="une seule boutique")
    a = ap.parse_args()
    bc = sorted(RACINE.glob("resultats/barometre-*/barometre.csv"))
    if not bc:
        print("Aucun resultats/barometre-<date>/barometre.csv : lancer d'abord l'étape synthese.", file=sys.stderr)
        return 2
    date = bc[-1].parent.name.removeprefix("barometre-")
    ETAT.update(charger_etat())
    charger_annexes()
    sites = [s for s in boutiques_notees() if s["score"] is not None]
    if not sites:
        print("Aucune boutique notée.", file=sys.stderr)
        return 2
    actions, proj = plan_courant()
    obj = objectifs_opquast()
    vals = [s["score"] for s in sites]
    sortie = RACINE / "resultats" / f"boutiques-{date}"
    sortie.mkdir(parents=True, exist_ok=True)
    jjmm = f"{date[8:10]}/{date[5:7]}/{date[:4]}"
    gabarit = tete()
    autres = {x["nom"] for x in SERVICES}
    for rang, s in enumerate(sites, 1):
        if a.service and s["nom"] != a.service:
            continue
        html = gabarit.replace("{titre}", e(f"{s['nom']}, baromètre Opquast")) + page_boutique(s, rang, len(sites), min(vals), max(vals), actions, proj, obj, jjmm)
        html = html.replace(" — ", " - ").replace("—", "-")
        fuite = sorted(n for n in autres - {s["nom"]} if n in html or e(n) in html)
        if fuite:  # garde-fou : une page client ne nomme jamais une autre boutique du parc
            print(f"{s['nom']} : page non écrite, elle cite {', '.join(fuite)}", file=sys.stderr)
            return 1
        (sortie / f"{s['id']}.html").write_text(html, encoding="utf-8")
        print(f"  {s['nom']} : {(sortie / (s['id'] + '.html')).relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
