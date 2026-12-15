"""Page de suivi, vues par public : direction, client (une boutique), développement.

Volet au même niveau que suivi_sites (AD-1) : il lit l'état partagé et les scores, et le dernier plan d'assurance qualité
(resultats/plan-aq-<date>/actions.csv et projection.csv, écrits par scripts/plan_aq.py). Sans plan, les blocs du plan
disparaissent et le reste s'affiche. Langage simple : ces vues s'adressent à des personnes qui ne sont pas expertes
en qualité web ; la vue experte reste celle des onglets « Vue d'ensemble », sites, état et référentiels.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict

from suivi_commun import AVEC_ESM, ETAT, RACINE, SERVICES, e  # noqa: E402
from suivi_scores import note_lettre, scores_site  # noqa: E402

SENS_NOTE = {"A": "excellent", "B": "bon niveau", "C": "correct, des progrès à faire", "D": "à améliorer", "E": "insuffisant", "-": "non mesuré"}
NIVEAUX = [("thème", "Dans le thème Shopify", "Une solution préparée une fois, puis appliquée à chaque boutique."),
           ("template", "Dans les gabarits", "Un gabarit corrigé corrige toutes les pages qui l'utilisent."),
           ("contenu", "Dans les contenus", "Textes, images et pages saisis dans l'administration de la boutique."),
           ("formulaire", "Dans les formulaires", "Champs, étiquettes et messages des formulaires."),
           ("paramétrage", "Dans le paramétrage Shopify", "Un réglage dans l'administration, sans code."),
           ("configuration", "Dans le paramétrage Shopify", "Un réglage dans l'administration, sans code."),
           ("plateforme", "Côté plateforme", "Dépend de Shopify ou d'une application : parfois hors de portée."),
           ("serveur", "Côté serveur", "En-têtes et réglages du serveur.")]


def _dernier(motif: str):
    f = sorted(RACINE.glob(motif))
    return f[-1] if f else None


def _csv(f) -> list[dict]:
    return list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines(), delimiter=";")) if f else []


def plan_courant() -> tuple[list[dict], dict]:
    actions = _csv(_dernier("resultats/plan-aq-*/actions.csv"))
    proj = {p["site"]: p for p in _csv(_dernier("resultats/plan-aq-*/projection.csv"))}
    return actions, proj


def objectifs_opquast() -> dict:
    """But de chaque règle selon Opquast (premier objectif), pour expliquer simplement pourquoi elle compte."""
    f = RACINE / "referentiel" / "opquast-checklist-v5.json"
    if not f.exists():
        return {}
    out = {}
    for r in json.loads(f.read_text(encoding="utf-8")):
        buts = r.get("goal", {}).get("fr") or []
        out[str(r["number"])] = (buts[0].rstrip(",.") if buts else "").capitalize()
    return out


def boutiques_notees() -> list[dict]:
    lignes = []
    for s in SERVICES:
        if s["cat"] != "E-commerce":
            continue
        sc = scores_site(s["nom"])["opquast"]
        lignes.append({"nom": s["nom"], "id": s["id"], "score": sc, "note": note_lettre(sc)})
    return sorted(lignes, key=lambda x: -(x["score"] or 0))


def pastille_note(n: str) -> str:
    return f'<span class="vn vn-{e(n)}">{e(n)}</span>'


def nav_vues(avec_esm: bool = AVEC_ESM) -> str:
    """Le choix de la vue. Avec eServices Manager, le client et sa direction ont leur tableau de bord dans ESM :
    la page garde Développement et Expert qualité, et renvoie vers ESM et vers les pages par boutique."""
    vues = [] if avec_esm else ['<li><a id="t-direction" role="tab" href="#direction">Direction</a></li>',
                                '<li><a id="t-client" role="tab" href="#client">Client</a></li>']
    vues += ['<li><a id="t-developpement" role="tab" href="#developpement">Développement</a></li>',
             '<li><a id="t-ensemble-expert" role="tab" href="#ensemble">Expert qualité</a></li>']
    esm = ('<p class="vers-esm">Client et direction : tableau de bord dans <a href="https://esm.opquast.com" rel="noopener">eServices Manager</a> '
           '(un audit « Baromètre du &lt;date&gt; » par boutique), et une page par boutique à remettre au client '
           '(<code>resultats/boutiques-&lt;date&gt;/</code>).</p>') if avec_esm else ""
    return ('<nav class="vues" aria-label="Choisir une vue"><span class="vues-lab">Pour qui ?</span><ul class="tabs tabs-vues" role="tablist">'
            + "".join(vues) + '</ul>' + esm + '</nav>')


def onglet_direction() -> str:
    sites = boutiques_notees()
    actions, proj = plan_courant()
    obj = objectifs_opquast()
    vals = [s["score"] for s in sites if s["score"] is not None]
    o = ['<section class="tab vue" id="direction" role="tabpanel" aria-labelledby="t-direction">',
         '<div class="svc-head"><div class="eyebrow">Vue direction</div><h2>Où en sont les boutiques, et ce que coûte la note suivante</h2>',
         f'<p class="lede">Les boutiques respectent entre {min(vals)} et {max(vals)} % des règles Opquast mesurées. '
         + ('Aucune n\'atteint encore la note B.' if max(vals) < 80 else '') + '</p></div>' if vals else '<div class="svc-head"><h2>Aucun score pour l\'instant</h2></div>']
    o.append('<div class="cartes-scores">')
    for s in sites:
        o.append(f'<div class="carte-score"><span class="cs-nom">{e(s["nom"])}</span><span class="cs-val">{s["score"] if s["score"] is not None else "-"}<small> %</small></span>'
                 f'{pastille_note(s["note"])}<span class="cs-sens">{e(SENS_NOTE.get(s["note"], ""))}</span></div>')
    o.append('</div>')
    if actions:
        p1 = [a for a in actions if a["priorite"] == "P1"]
        p2 = [a for a in actions if a["priorite"] == "P2"]
        j1 = sum(float(a["jours"]) for a in p1)
        j2 = sum(float(a["jours"]) for a in p2)
        o.append('<div class="deux">')
        o.append(f'<div class="encadre"><h3>Le plan pour progresser</h3><p class="gros">{len(p1)} actions prioritaires · environ {round(j1)} jours</p>'
                 f'<p>Elles corrigent {sum(int(a["sites_touches"]) for a in p1)} défauts sur l\'ensemble des boutiques. Un second lot de {len(p2)} actions (environ {round(j2)} jours) mène les boutiques à la note '
                 + " ou ".join(sorted({p["note_apres_P1_P2"] for p in proj.values()})) + '.</p>')
        if proj:
            o.append('<table class="projection"><caption>Note de chaque boutique, aujourd\'hui puis après chaque lot</caption><thead><tr><th>Boutique</th><th>Aujourd\'hui</th><th>Lot 1</th><th>Lots 1 et 2</th></tr></thead><tbody>')
            for s in sites:
                p = proj.get(s["nom"])
                if p:
                    o.append(f'<tr><td>{e(s["nom"])}</td><td>{pastille_note(p["note_actuelle"])}</td>'
                             f'<td>{pastille_note(p["note_apres_P1"])}</td><td>{pastille_note(p["note_apres_P1_P2"])}</td></tr>')
            o.append('</tbody></table>')
        o.append('</div>')
        legaux = [a for a in p1 if a["gravite"] == "3"][:5]
        o.append('<div class="encadre"><h3>Les risques à traiter d\'abord</h3><p>Des règles liées à une obligation (accessibilité, données personnelles, commerce en ligne), non respectées sur plusieurs boutiques.</p><ul class="risques">')
        for a in legaux:
            o.append(f'<li><strong>{e(a["intitule"])}</strong><span>{e(obj.get(a["regle"], ""))}. Boutiques concernées : {a["sites_touches"]}.</span></li>')
        o.append('</ul></div></div>')
    o.append('<details class="acc glossaire"><summary><span class="acc-t">Comment lire ces chiffres</span><span class="acc-r">en trente secondes</span></summary><div class="acc-body"><ul class="mini">'
             '<li><strong>Règle Opquast</strong> : une bonne pratique du web, vérifiable (245 au total, 204 mesurées ici).</li>'
             '<li><strong>Taux de conformité</strong> : règles respectées ÷ règles vérifiées. Les règles qui ne s\'appliquent pas à une boutique ne comptent pas.</li>'
             '<li><strong>Note</strong> : A dès 90 %, B dès 80 %, C dès 65 %, D dès 50 %, E en dessous.</li>'
             '<li><strong>Deux preuves</strong> : chaque résultat est confirmé par au moins deux outils ou lectures ; quand ils se contredisent, une personne relit la règle et tranche par écrit.</li>'
             '</ul></div></details>')
    o.append('</section>')
    return "\n".join(o)


def taux_par_theme(nom: str, n: int | None = 3, minimum: int = 4) -> list[tuple[str, int]]:
    """Taux de conformité par thème Opquast pour une boutique, du meilleur au moins bon (thèmes d'au moins `minimum` règles tranchées)."""
    par = defaultdict(lambda: [0, 0])
    for r in ETAT.get("sites", {}).get(nom, {}).values():
        if r.get("statut") in ("C", "NC"):
            par[r.get("theme", "")][0 if r["statut"] == "C" else 1] += 1
    taux = [(t, round(100 * c / (c + nc))) for t, (c, nc) in par.items() if c + nc >= minimum]
    return sorted(taux, key=lambda x: (-x[1], x[0]))[:n]


def onglet_client() -> str:
    sites = boutiques_notees()
    actions, proj = plan_courant()
    obj = objectifs_opquast()
    o = ['<section class="tab vue" id="client" role="tabpanel" aria-labelledby="t-client">',
         '<div class="svc-head"><div class="eyebrow">Vue client</div><h2>Votre boutique en un coup d\'œil</h2>'
         '<p class="lede">Choisissez une boutique : son niveau, ce qui va bien, et les cinq corrections qui comptent le plus pour vos clients.</p></div>',
         '<div class="choix-boutique" role="group" aria-label="Choisir une boutique">']
    o += [f'<button type="button" class="cb" data-cible="cl-{e(s["id"])}"{" aria-pressed=\"true\"" if i == 0 else " aria-pressed=\"false\""}>{e(s["nom"])}</button>' for i, s in enumerate(sites)]
    o.append('</div>')
    for i, s in enumerate(sites):
        rang = i + 1
        p = proj.get(s["nom"])
        mes = sorted([a for a in actions if s["nom"] in a["sites"].split(", ")], key=lambda a: -float(a["indice"]))[:5]
        o.append(f'<div class="fiche-client" id="cl-{e(s["id"])}"{"" if i == 0 else " hidden"}>')
        o.append(f'<div class="fc-tete"><div><span class="cs-val">{s["score"]}<small> %</small></span> {pastille_note(s["note"])}</div>'
                 f'<p>Niveau <strong>{e(SENS_NOTE.get(s["note"], ""))}</strong> · {rang}<sup>e</sup> sur {len(sites)} boutiques suivies'
                 + (f' · note après les corrections prioritaires : <strong>{p["note_apres_P1"]}</strong>' if p else '') + '</p></div>')
        forts = taux_par_theme(s["nom"])
        if forts:
            o.append('<h3>Ce qui va bien</h3><ul class="forts">' + "".join(f'<li><span>{e(t)}</span><b>{v} %</b></li>' for t, v in forts) + '</ul>')
        if mes:
            o.append('<h3>Vos cinq priorités</h3><ol class="prio">')
            for a in mes:
                j = float(a["jours"]) / max(1, int(a["sites_touches"]))
                o.append(f'<li><strong>{e(a["intitule"])}</strong><span class="pq">Pourquoi : {e(obj.get(a["regle"], ""))}.</span>'
                         f'<span class="cq">Ce qu\'il faut faire : {e(a["recommandation"].split(" ; ")[0])}</span><span class="tq">Règle Opquast {e(a["regle"])} · environ {str(round(j, 2)).replace(".", ",")} jour pour cette boutique</span></li>')
            o.append('</ol>')
        o.append('</div>')
    o.append('</section>')
    return "\n".join(o)


def onglet_developpement() -> str:
    actions, _ = plan_courant()
    ex = {}
    f = RACINE / "referentiel" / "exemples.json"
    if f.exists():
        ex = json.loads(f.read_text(encoding="utf-8"))
    o = ['<section class="tab vue" id="developpement" role="tabpanel" aria-labelledby="t-developpement">',
         '<div class="svc-head"><div class="eyebrow">Vue développement</div><h2>Quoi corriger, où, et comment</h2>'
         '<p class="lede">Les règles non respectées, rangées par endroit où se fait la correction, de la plus prioritaire à la moins prioritaire. '
         'Un exemple de code est donné quand il existe.</p></div>']
    if not actions:
        o.append('<p class="note">Le plan d\'assurance qualité n\'a pas encore été calculé : lancer <code>python3 scripts/plan_aq.py</code>.</p></section>')
        return "\n".join(o)
    vus = set()
    for cle, titre, desc in NIVEAUX:
        lot = [a for a in actions if a["niveau_correctif"] == cle]
        if not lot or titre in vus and not lot:
            continue
        vus.add(titre)
        lot.sort(key=lambda a: (a["priorite"], -float(a["indice"])))
        o.append(f'<details class="acc"{" open" if cle == "thème" else ""}><summary><span class="acc-t">{e(titre)}</span><span class="acc-r">{len(lot)} règle(s) · {e(desc)}</span></summary><div class="acc-body">')
        o.append('<div class="tbl"><table class="compact"><thead><tr><th>Priorité</th><th>Règle</th><th>Correction</th><th>Boutiques</th></tr></thead><tbody>')
        for a in lot:
            code = ex.get(a["regle"])
            exemple = (f'<details class="ex"><summary>Exemple clé en main</summary><pre>{e(code)}</pre><button type="button" class="copier">Copier</button></details>') if code else ""
            o.append(f'<tr><td><span class="vp vp-{e(a["priorite"])}">{e(a["priorite"])}</span></td><td><strong>{e(a["regle"])}</strong> · {e(a["intitule"])}</td>'
                     f'<td>{e(a["recommandation"])}{exemple}</td><td class="num">{e(a["sites_touches"])}</td></tr>')
        o.append('</tbody></table></div></div></details>')
    autres = [a for a in actions if a["niveau_correctif"] not in {c for c, _, _ in NIVEAUX}]
    if autres:
        o.append(f'<details class="acc"><summary><span class="acc-t">À chiffrer</span><span class="acc-r">{len(autres)} règle(s) sans correctif type</span></summary><div class="acc-body"><ul class="mini">'
                 + "".join(f'<li>{e(a["regle"])} · {e(a["intitule"])}</li>' for a in autres) + '</ul></div></details>')
    o.append('</section>')
    return "\n".join(o)


CSS_VUES = """
/* Vues par public */
.vues { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 12px 16px; }
.vers-esm { flex-basis: 100%; margin: 0; font-size: 13.5px; color: var(--muted); }
.vues-lab { font: 600 13px var(--f-display); color: var(--muted); text-transform: uppercase; letter-spacing: .08em; }
.tabs-vues { border-bottom: 0; padding-bottom: 0; }
.tabs-vues a { font: 600 15px var(--f-display); padding: 8px 16px; border-radius: 999px; }
.cartes-scores { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.carte-score { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 16px 18px; display: grid; gap: 6px; justify-items: start; min-width: 0; }
.cs-nom { font: 600 15px var(--f-display); }
.cs-val { font: 800 40px/1 var(--f-display); color: var(--accent); font-variant-numeric: tabular-nums; }
.cs-val small { font-size: 18px; color: var(--muted); }
.cs-sens { font-size: 13px; color: var(--muted); }
.vn { display: inline-block; font: 700 14px var(--f-display); padding: 2px 10px; border-radius: 8px; color: #10202a; vertical-align: middle; }
.vn-A { background: #3e9e45; color: #fff; } .vn-B { background: #8cc98f; } .vn-C { background: #e7b04b; } .vn-D { background: #e08a5b; } .vn-E { background: #c9483b; color: #fff; }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }
.encadre { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 18px 20px; display: grid; gap: 10px; align-content: start; min-width: 0; }
.encadre h3 { font: 600 18px var(--f-display); margin: 0; }
.encadre p { margin: 0; color: var(--muted); }
.encadre .gros { font: 700 22px var(--f-display); color: var(--ink); }
ul.risques { margin: 0; padding-left: 18px; display: grid; gap: 8px; }
ul.risques li span { display: block; color: var(--muted); font-size: 14px; }
.choix-boutique { display: flex; flex-wrap: wrap; gap: 8px; }
.cb { font: 600 14px var(--f-display); padding: 8px 14px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; }
.cb[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
.cb:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.fiche-client { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 20px 22px; display: grid; gap: 12px; }
.fiche-client h3 { font: 600 18px var(--f-display); margin: 8px 0 0; }
.fiche-client[hidden] { display: none; }
.fc-tete { display: grid; gap: 6px; }
.fc-tete p { margin: 0; color: var(--muted); }
ul.forts { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 8px; }
ul.forts li { background: var(--done-bg); color: var(--done); border-radius: 10px; padding: 6px 12px; display: flex; gap: 10px; }
ol.prio { margin: 0; padding-left: 22px; display: grid; gap: 12px; }
ol.prio li span { display: block; font-size: 14px; color: var(--muted); }
ol.prio .cq { color: var(--ink); }
ol.prio .tq { font-family: var(--f-mono); font-size: 12px; }
.vp { font: 700 12px var(--f-display); padding: 2px 8px; border-radius: 6px; }
.vp-P1 { background: var(--block-bg); color: var(--block); } .vp-P2 { background: var(--todo-bg); color: var(--todo); } .vp-P3 { background: var(--na-bg); color: var(--na); }
table.projection { width: 100%; min-width: 0; border-collapse: collapse; font-size: 14px; }
table.projection caption { text-align: left; font-size: 13px; color: var(--muted); padding-bottom: 6px; }
table.projection th, table.projection td { padding: 6px 8px; border-bottom: 1px solid var(--line); text-align: left; }
table.projection th { font: 500 11px var(--f-mono); text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }
.glossaire .acc-body { padding-top: 0; }
body[data-vue="direction"] .tabs-nav, body[data-vue="client"] .tabs-nav, body[data-vue="developpement"] .tabs-nav { display: none; }
.tabs-vues a[aria-selected="true"] { background: var(--accent); border-color: var(--accent); color: #fff; }
"""

JS_VUES = """
<script>document.addEventListener('click',function(ev){var b=ev.target.closest('.cb');if(!b)return;document.querySelectorAll('.cb').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});document.querySelectorAll('.fiche-client').forEach(function(f){f.hidden=f.id!==b.dataset.cible});});</script>
"""
