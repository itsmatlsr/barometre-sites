#!/usr/bin/env python3
"""Génère suivi-barometre.html : un onglet par service du parc, avec tous ses tests.

Code découpé en couches (specs/spec-barometre-sites/architecture/ARCHITECTURE-SPINE.md) :
suivi_commun <- suivi_scores <- suivi_sites, suivi_emails, suivi_referentiels <- ce fichier (page et point d'entrée).
Relancer après chaque nouveau test, puis republier la page à la même adresse.

Usage : python3 scripts/generer_suivi.py
"""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

from suivi_commun import (  # noqa: E402, F401
    AXE,
    A_FAIRE,
    CHECKLIST_EMAIL,
    CHECKLIST_EMAIL_MAJ,
    CODE_PASTILLE,
    ECRANS_EMAIL,
    ETAT,
    FAIT,
    LIENS,
    PAGE,
    RACINE,
    RECO_GEN,
    SERVICES,
    _JOURNAL,
    _MAILS_ACTIFS,
    charger_annexes,
    charger_axe,
    charger_etat,
    charger_reseau,
    e,
    pastille,
    reco,
)

from suivi_scores import (  # noqa: E402, F401
    RESUME_SITES,
    TAUX_NAV,
    exporter_scores,
)

from suivi_sites import (  # noqa: E402, F401
    onglet_barometre_sites,
    onglet_site,
    remplir_tests,
)

from suivi_emails import (  # noqa: E402, F401
    RESUME_MAILS,
    onglet_barometre_emails,
    onglet_compte_email,
)

from suivi_commun import AVEC_ESM  # noqa: E402
from suivi_vues import CSS_VUES, JS_VUES, nav_vues, onglet_client, onglet_developpement, onglet_direction  # noqa: E402
from suivi_referentiels import (  # noqa: E402, F401
    onglet_referentiels,
)

# noms publics relus par d'autres scripts (exporter_csv.py) : AD-3
from suivi_commun import ETAT, LECTURE, charger_annexes, charger_etat  # noqa: E402, F401
from suivi_sites import ABR  # noqa: E402, F401

CSS_ONGLETS = """
/* Onglets */
.tabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; border-bottom: 1px solid var(--line); padding-bottom: 10px; }
.tabs a { display: inline-block; padding: 6px 12px; border-radius: 8px; font-size: 14px; text-decoration: none; color: var(--ink); border: 1px solid var(--line); background: var(--surface); }
.tabs a small { color: var(--muted); font-size: 11.5px; margin-left: 4px; }
.tabs a[aria-selected="true"] { background: var(--accent); color: var(--bg); border-color: var(--accent); }
.tabs a[aria-selected="true"] small { color: var(--bg); opacity: .8; }
.tab { display: grid; gap: 22px; }
.tab[hidden], tr[hidden] { display: none; }
.svc-head { display: grid; gap: 6px; }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin: 0; }
.facts div { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px; min-width: 0; }
.facts dt { font: 500 11px var(--f-mono); text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
.facts dd { margin: 2px 0 0; overflow-wrap: anywhere; }
h4 { font: 600 13px/1.3 var(--f-body); margin: 4px 0 8px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.note, .legend-line { margin: 0; color: var(--muted); font-size: 13.5px; }
details.acc { border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
details.acc > summary { cursor: pointer; padding: 14px 16px; list-style: none; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 4px 12px; }
details.acc > summary::-webkit-details-marker { display: none; }
details.acc > summary .acc-t { font: 600 16px/1.3 var(--f-body); }
details.acc > summary .acc-t::before { content: "+"; display: inline-block; width: 1.2em; font-family: var(--f-mono); color: var(--accent); }
details.acc[open] > summary .acc-t::before { content: "-"; }
details.acc > summary .acc-r { color: var(--muted); font-size: 13px; }
details.acc > summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 12px; }
.acc-body { padding: 0 16px 16px; display: grid; gap: 12px; min-width: 0; }
details.ex { margin-top: 6px; }
.tbl td:has(details.ex) { min-width: 320px; }
table.baro-table { min-width: 980px; }
.viz-grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr)); gap: 12px; }
.viz svg { max-width: 560px; }
.viz { margin: 0; padding: 12px 14px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface);
  --v-1: #17777c; --v-c: #3e9e45; --v-nc: #c9483b; --v-nt: #fab219; --v-na: #a8a69d; --v-af: #e2e0d8; --v-track: rgba(128,128,128,.12); }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) .viz { --v-1: #4fc3c8; --v-na: #77766f; --v-af: #3b3b38; --v-track: rgba(255,255,255,.07); } }
:root[data-theme="dark"] .viz { --v-1: #4fc3c8; --v-na: #77766f; --v-af: #3b3b38; --v-track: rgba(255,255,255,.07); }
.viz figcaption { font: 600 13.5px/1.3 var(--f-body); margin-bottom: 6px; }
.viz svg { width: 100%; height: auto; display: block; overflow: visible; }
.viz .v-lab { font: 12px var(--f-body); fill: var(--muted); }
.viz .v-val { font: 600 12px var(--f-mono); fill: var(--ink); }
.viz .v-bar { fill: var(--v-1); } .viz .v-track { fill: var(--v-track); }
.viz .v-c { fill: var(--v-c); } .viz .v-nc { fill: var(--v-nc); } .viz .v-nt { fill: var(--v-nt); } .viz .v-na { fill: var(--v-na); } .viz .v-af { fill: var(--v-af); }
.viz g:hover rect:not(.v-track) { opacity: .8; }
.v-leg { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 12px; margin: 0 0 6px; padding: 0; font-size: 12px; color: var(--muted); }
.v-leg i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
.v-leg i.v-c { background: var(--v-c); } .v-leg i.v-nc { background: var(--v-nc); } .v-leg i.v-nt { background: var(--v-nt); } .v-leg i.v-na { background: var(--v-na); } .v-leg i.v-af { background: var(--v-af); }
ul.mini { margin: 0; padding-left: 16px; display: grid; gap: 4px; }
table.baro-table td { vertical-align: top; font-size: 13.5px; }
table.baro-table td:first-child { min-width: 230px; }
table.baro-table td.c-afaire { color: var(--muted); }
table.baro-table tr.synthese td { background: var(--bg); }
details.ex > summary { cursor: pointer; font-size: 12.5px; color: var(--accent); }
details.ex pre { white-space: pre-wrap; overflow-wrap: anywhere; font: 12px/1.45 var(--f-mono); background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; margin: 6px 0 4px; }
.copier { font: 12px var(--f-body); padding: 2px 10px; border-radius: 6px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; }
.trois { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; }
.carte { border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; background: var(--bg); display: grid; gap: 6px; align-content: start; }
.carte h4 { text-transform: none; letter-spacing: 0; color: var(--ink); font-size: 14px; margin: 0; }
.carte p { margin: 0; font-size: 13.5px; }
.legend-line { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; }
table.compact { min-width: 640px; }
table.matrix { min-width: 760px; }
table.matrix td, table.matrix th { text-align: center; padding: 7px 8px; }
table.matrix td:first-child, table.matrix th:first-child { text-align: left; }
table.matrix td:nth-child(2), table.matrix th:nth-child(2) { text-align: left; min-width: 280px; }
.cell { display: inline-grid; place-items: center; width: 24px; height: 22px; border-radius: 6px; font: 600 12px/1 var(--f-mono); }
td.tool { font: 12.5px var(--f-mono); color: var(--muted); }
.two { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; align-items: start; }
.two > div { min-width: 0; }
ul.screens { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
ul.screens li { display: grid; gap: 2px; background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 8px 12px; min-width: 0; }
ul.screens code { overflow-wrap: anywhere; background: none; padding: 0; color: var(--muted); }
.explain { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 16px 20px; display: grid; gap: 8px; max-width: 80ch; }
.explain p { margin: 0; }
.filters { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; }
.filters label { font: 500 12px var(--f-mono); color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.filters input, .filters select { font: 14px var(--f-body); padding: 6px 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink); min-width: 0; }
.filters input { flex: 1 1 220px; }
.filters .count { color: var(--muted); font-size: 13px; }
.hint { color: var(--muted); font-size: 12px; }
ul.plain { margin: 0; padding-left: 18px; display: grid; gap: 6px; max-width: 90ch; }
table.refs td { min-width: 150px; }
table.refs small { color: var(--muted); }
.tabs-nav { display: grid; gap: 10px; border-bottom: 1px solid var(--line); padding-bottom: 12px; }
.tabs-nav .tabs { border-bottom: 0; padding-bottom: 0; }
.tabs-main a { font-weight: 600; }
.tabs-sub { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; }
.sub-label { font: 500 11px var(--f-mono); text-transform: uppercase; letter-spacing: .05em; color: var(--muted); min-width: 64px; }
.tabs-main a.t-sites { border-left: 4px solid var(--accent); }
.tabs-main a.t-mails { border-left: 4px solid var(--todo); }
.baros { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
.baro { display: grid; gap: 4px; padding: 20px 22px; border-radius: 14px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); text-decoration: none; }
.baro b { font: 700 26px/1.1 var(--f-display); }
.baro span { color: var(--muted); font-size: 14px; }
.baro .go { color: var(--accent); font-weight: 600; margin-top: 6px; }
.baro-sites { border-top: 5px solid var(--accent); }
.baro-mails { border-top: 5px solid var(--todo); }
.baro:hover, .baro:focus-visible { border-color: var(--accent); }
"""


JS_ONGLETS = """
<script>document.addEventListener('click',function(ev){var a=ev.target.closest('a.ancre');if(!a)return;var el=document.getElementById(a.getAttribute('href').slice(1));if(!el)return;ev.preventDefault();if(el.dataset.ouvre)el=document.getElementById(el.dataset.ouvre);var d=el.closest('details')||el;while(d){if(d.tagName==='DETAILS')d.open=true;d=d.parentElement&&d.parentElement.closest('details');}el.scrollIntoView({block:'start'});});</script>
<script>document.addEventListener('click',function(ev){var b=ev.target.closest('.copier');if(!b)return;var t=b.parentNode.querySelector('pre').innerText;try{navigator.clipboard.writeText(t).then(function(){b.textContent='Copié';setTimeout(function(){b.textContent='Copier'},1500)})}catch(e){}});</script>
<script>
(function () {
  var liens = document.querySelectorAll('.tabs a');
  var panneaux = document.querySelectorAll('.tab');
  function montrer() {
    var premier = document.querySelector('.tabs-vues a');
    var defaut = premier ? premier.getAttribute('href').slice(1) : 'ensemble';
    var id = (location.hash || '#' + defaut).slice(1);
    if (!document.getElementById(id) || !document.getElementById(id).classList.contains('tab')) id = defaut;
    var vue = ['direction', 'client', 'developpement'].indexOf(id) >= 0 ? id : 'expert';
    document.body.setAttribute('data-vue', vue);
    panneaux.forEach(function (p) { p.hidden = p.id !== id; });
    liens.forEach(function (a) { a.setAttribute('aria-selected', a.getAttribute('href') === '#' + id ? 'true' : 'false'); });
    var ex = document.getElementById('t-ensemble-expert'); if (ex) ex.setAttribute('aria-selected', vue === 'expert' ? 'true' : 'false');
  }
  function caler() { var n = document.querySelector('.tabs-nav'); if (n && location.hash) n.scrollIntoView({ block: 'start' }); }
  window.addEventListener('hashchange', function () { montrer(); caler(); });
  var ft = document.getElementById('f-texte'), fs = document.getElementById('f-theme'), fc = document.getElementById('f-compte');
  function filtrer() {
    var q = (ft.value || '').toLowerCase(), th = fs.value, n = 0;
    document.querySelectorAll('#t-regles tbody tr').forEach(function (tr) {
      var ok = (!th || tr.getAttribute('data-theme').indexOf(th) !== -1) && (!q || tr.textContent.toLowerCase().indexOf(q) !== -1);
      tr.hidden = !ok; if (ok) n++;
    });
    fc.textContent = n + (n > 1 ? ' règles' : ' règle');
  }
  if (ft && fs) { ft.addEventListener('input', filtrer); fs.addEventListener('change', filtrer); }
  var et = document.getElementById('e-texte'), es = document.getElementById('e-statut'), eh = document.getElementById('e-theme'), ec = document.getElementById('e-compte');
  function filtrerEtat() {
    var q = (et.value || '').toLowerCase(), st = es.value, th = eh.value, n = 0;
    document.querySelectorAll('#t-etat tbody tr').forEach(function (tr) {
      var ok = (!st || (' ' + tr.getAttribute('data-statut') + ' ').indexOf(' ' + st + ' ') !== -1) && (!th || tr.getAttribute('data-theme').indexOf(th) !== -1) && (!q || tr.textContent.toLowerCase().indexOf(q) !== -1);
      tr.hidden = !ok; if (ok) n++;
    });
    ec.textContent = n + (n > 1 ? ' règles' : ' règle');
  }
  document.querySelectorAll('select.f-etat').forEach(function (sel) {
    function f() {
      var t = document.getElementById(sel.getAttribute('data-table')), v = sel.value, n = 0;
      t.querySelectorAll('tbody tr').forEach(function (tr) { var ok = !v || tr.getAttribute('data-statut') === v; tr.hidden = !ok; if (ok) n++; });
      var c = document.getElementById(sel.getAttribute('data-table') + '-compte'); if (c) c.textContent = n + (n > 1 ? ' lignes' : ' ligne');
    }
    sel.addEventListener('change', f); f();
  });
  if (et && es && eh) { et.addEventListener('input', filtrerEtat); es.addEventListener('change', filtrerEtat); eh.addEventListener('change', filtrerEtat); filtrerEtat(); }
  montrer();
  caler();
})();
</script>
"""


def onglet_etat() -> str:
    fichiers = sorted(RACINE.glob("resultats/etat-*/etat.json"))
    if not fichiers:
        return ""
    d = json.loads(fichiers[-1].read_text(encoding="utf-8"))
    sites = d["sites"]
    noms = list(sites)
    o = ['<section class="tab" id="etat" role="tabpanel" aria-labelledby="t-etat" hidden>',
         '<div class="svc-head"><div class="eyebrow">Résultats du ' + e(d["date"]) + '</div><h2>État de chaque règle et recommandations</h2>',
         '<p class="lede">Toutes les mesures réunies, règle par règle et site par site : nos scripts sans IA (contrôles réseau, code de la page, '
         'W3C i18n Checker, REDbot) et le robot d\'eServices Manager (Opquast basics). Une règle est non conforme sur un site dès qu\'une page '
         'l\'est, quelle que soit la source. Chaque non-conformité a sa recommandation ; le détail adapté à chaque site (pages, constat, audit eServices Manager) est dans l\'onglet du site.</p></div>',
         '<div class="explain"><h3>Comment lire</h3><p>Un site, une colonne. Survolez une pastille pour voir la source et la preuve. '
         '« Non testé » : la règle n\'a été mesurée par aucun outil sur ce site (pages refusées par Shopify, règle hors périmètre de l\'outil). '
         'Les 137 règles écartées pour l\'instant n\'apparaissent pas. Tout est aussi saisi dans eServices Manager : 6 audits « scripts sans IA » '
         'et 6 audits Opquast basics.</p></div>',
         '<h3>Bilan par site</h3><div class="tbl"><table class="compact"><thead><tr><th>Site</th><th>Règles mesurées</th><th>Conformes</th>'
         '<th>Non conformes</th><th>Non applicables</th><th>Non testées</th><th>Taux de conformité</th></tr></thead><tbody>']
    for nom in noms:
        st = [v["statut"] for v in sites[nom].values()]
        c, nc, na, nt = (st.count(x) for x in ("C", "NC", "NA", "NT"))
        taux = f"{100 * c / (c + nc):.0f} %" if c + nc else "-"
        o.append(f'<tr><td>{e(nom)}</td><td class="num">{len(st)}</td><td class="num">{c}</td><td class="num">{nc}</td>'
                 f'<td class="num">{na}</td><td class="num">{nt}</td><td class="num"><strong>{taux}</strong></td></tr>')
    o.append('</tbody></table></div><p class="note">Taux = conformes / (conformes + non conformes). À comparer avec prudence : '
             'le nombre de règles mesurées varie d\'un site à l\'autre selon les pages que Shopify a laissées passer.</p>')
    regles = sorted({n for v in sites.values() for n in v}, key=int)
    themes = sorted({sites[nom][n]["theme"] for nom in noms for n in sites[nom]})
    o.append('<h3>Règles Opquast, site par site</h3>'
             '<div class="filters"><label for="e-texte">Rechercher</label><input id="e-texte" type="search" placeholder="numéro, mot…">'
             '<label for="e-statut">Statut</label><select id="e-statut"><option value="">Tous</option><option value="NC" selected>Non conforme sur au moins un site</option>'
             '<option value="C">Conforme partout</option><option value="NT">Non testé quelque part</option></select>'
             '<label for="e-theme">Thème</label><select id="e-theme"><option value="">Tous les thèmes</option>')
    o += [f'<option value="{e(t)}">{e(t)}</option>' for t in themes]
    o.append(f'</select><span class="count" id="e-compte" aria-live="polite">{len(regles)} règles</span></div>')
    o.append('<div class="tbl"><table class="compact" id="t-etat"><thead><tr><th>N°</th><th>Règle</th>'
             + "".join(f'<th>{e(n)}</th>' for n in noms) + '<th>Recommandation</th></tr></thead><tbody>')
    for n in regles:
        lignes = [sites[nom].get(n) for nom in noms]
        ref = next(x for x in lignes if x)
        sts = [x["statut"] if x else "NT" for x in lignes]
        filtre = ("NC " if "NC" in sts else "") + ("C " if all(x == "C" or x == "NA" for x in sts) else "") + ("NT" if "NT" in sts else "")
        cells = []
        for x in lignes:
            if not x:
                cells.append(f'<td>{pastille("non-testé")}</td>')
                continue
            src = "scripts : " + (x["scripts"] or "-") + " ; robot basics : " + (x["robot"] or "-")
            preuve = " ; " + " | ".join(x["determinant"]) if x["determinant"] else ""
            cells.append(f'<td title="{e(src + preuve)}">{pastille(CODE_PASTILLE[x["statut"]])}</td>')
        reco = RECO_GEN.get(n, "") if "NC" in sts else ""
        o.append(f'<tr data-statut="{filtre.strip()}" data-theme="{e(ref["theme"])}"><td class="num">{n}</td><td>{e(ref["titre"])}'
                 f'<br><small>{e(ref["theme"])} · {e(ref["methode"] or "")}</small></td>' + "".join(cells) + f'<td>{e(reco)}</td></tr>')
    o.append('</tbody></table></div>')
    for compte, crits in (d.get("emails", {}) if _MAILS_ACTIFS else {}).items():  # volet e-mails seulement s'il est actif (AD-4)
        st = [v["statut"] for v in crits.values()]
        o.append(f'<h3>E-mails : {e(compte)}</h3><p class="note">41 critères de la {CHECKLIST_EMAIL} sur 6 écrans (popup, pied de page, bienvenue, '
                 f'panier abandonné, post-achat, dernière campagne) : {st.count("NC")} critères non conformes sur au moins un écran, {st.count("C")} conformes partout. '
                 'Évaluation par script et par IA (Claude), Klaviyo en lecture seule ; importée dans eServices Manager.' + e(_JOURNAL.get("note_emails", "")) + '</p>')
        o.append('<div class="tbl"><table class="compact"><thead><tr><th>Critère</th><th>Intitulé</th>'
                 + "".join(f'<th>{e(l)}</th>' for _, l in ECRANS_EMAIL) + '<th>Recommandation</th></tr></thead><tbody>')
        for k, v in sorted(crits.items()):
            cells = "".join(f'<td title="{e(v["ecrans"].get(c, ["", ""])[1])}">{pastille(CODE_PASTILLE.get(v["ecrans"].get(c, ["NT"])[0], "non-testé"))}</td>' for c, _ in ECRANS_EMAIL)
            o.append(f'<tr><td class="num">{e(k)}</td><td>{e(v["titre"])}<br><small>{e(v["theme"])}</small></td>{cells}<td>{e(RECO_GEN.get(k, "") if v["statut"] == "NC" else "")}</td></tr>')
        o.append('</tbody></table></div>')
    o.append('</section>')
    return "\n".join(o)


def onglet(s: dict, reseau: dict) -> str:
    """Onglet d'un service : un site, ou un compte e-mail (volet e-mails)."""
    return onglet_site(s, reseau) if s["cat"] == "E-commerce" else onglet_compte_email(s)


def git_log() -> list[tuple[str, str, str]]:
    import subprocess
    out = subprocess.run(["git", "-C", str(RACINE), "log", "--reverse", "--format=%h|%ad|%s", "--date=format:%d/%m %H:%M"],
                         capture_output=True, text=True).stdout
    return [tuple(l.split("|", 2)) for l in out.splitlines() if l.count("|") >= 2]


def vue_ensemble(reseau: dict, dates: dict) -> str:
    sites = [x for x in SERVICES if x["cat"] == "E-commerce"]
    mails = [x for x in SERVICES if x["cat"] == "CRM"] if _MAILS_ACTIFS else []
    controles = [x for x in sites if x["reseau"] in reseau]
    nb_afaire = sum(len(items) for _, items in A_FAIRE)
    o = ['<section class="baros" aria-label="Les deux baromètres">',
         f'<a class="baro baro-sites" href="#barometre-sites"><span class="eyebrow">Baromètre 1</span><b>Sites</b>'
         f'<span>{len(sites)} site(s) · {sum(len(x["ecrans"]) for x in sites)} pages</span>'
         f'<span>Opquast 245 règles + axe-core WCAG 2.1</span><span class="go">{RESUME_SITES()} →</span></a>',
         (f'<a class="baro baro-mails" href="#barometre-emails"><span class="eyebrow">Baromètre 2</span><b>E-mails</b>'
          f'<span>{len(mails)} comptes Klaviyo · {sum(len(x["ecrans"]) for x in mails)} écrans</span>'
          f'<span>{CHECKLIST_EMAIL_MAJ}, 41 critères</span><span class="go">{RESUME_MAILS()} →</span></a>') if mails else '',
         '</section>',
         '<section class="status" aria-label="État en chiffres">',
         f'<div class="stat"><b>{len(SERVICES)}</b><span>services dans le parc</span></div>',
         f'<div class="stat"><b>{sum(len(x["ecrans"]) for x in SERVICES)}</b><span>écrans à auditer</span></div>',
         f'<div class="stat now"><b>{nb_afaire}</b><span>actions restantes</span></div></section>',
         '<section class="cols">']
    for titre, groupes, marque in (("Fait", FAIT, ("done", "✓")), ("À faire", A_FAIRE, ("todo", "→"))):
        o.append(f'<div class="panel"><h2>{titre}</h2>')
        for g, items in groupes:
            o.append(f'<div class="group"><h3>{e(g)}</h3><ul class="items">')
            for t, d in items:
                o.append(f'<li><span class="mark {marque[0]}">{marque[1]}</span><p>{e(t)} <small>{e(d)}</small></p></li>')
            o.append('</ul></div>')
        o.append('</div>')
    o.append('</section>')
    # historique Git affiché sauf si le journal du parc le désactive (« historique_git »: false) : les messages de
    # commit parlent du travail interne, pas toujours destiné aux lecteurs de la page
    if _JOURNAL.get("historique_git", True):
        o.append('<section><h2>Historique Git</h2><ol class="timeline">')
        for h, d, m in git_log():
            cls = ' class="merge"' if m.startswith("Fusion") else ""
            o.append(f'<li{cls}><span class="hash">{e(h)}</span>{e(m)} <span class="when">{e(d)}</span></li>')
        o.append('</ol></section>')
    o.append('<section><h2>Liens</h2><ul class="links">')
    for t, u, d in LIENS:
        o.append(f'<li><a href="{e(u)}">{e(t)}</a><small>{e(d)}</small></li>')
    o.append('</ul></section>')
    return "\n".join(o)


ENTETE_PAR_DEFAUT = """<div class="wrap">
  <header>
    <div class="eyebrow">Baromètre qualité · Opquast V5</div>
    <h1>Suivi du baromètre des sites</h1>
    <p class="lede">Taux de conformité Opquast V5 de chaque site du parc ({nb_sites}), avec au moins deux sources par règle : ce qui a été mesuré, les écarts tranchés et ce qui reste à faire. Un onglet par site. Dernier contrôle réseau : {aujourdhui}.</p>
  </header>
"""


def main() -> None:
    # l'en-tête HTML et les styles viennent toujours du modèle de la skill (referentiel/modele-suivi.html)
    page = (RACINE / "referentiel" / "modele-suivi.html").read_text(encoding="utf-8")
    reseau, dates = charger_reseau()
    axe = charger_axe()
    AXE.update(axe)
    ETAT.update(charger_etat())
    charger_annexes()
    exporter_scores([x["nom"] for x in SERVICES if x["cat"] == "E-commerce"])
    for s in SERVICES:
        remplir_tests(s, reseau, axe)
    tete = page[:page.index('<div class="wrap">')]
    tete = re.sub(r"/\* Onglets \*/.*?(?=@media \(prefers-reduced-motion)", "", tete, flags=re.S)
    tete = tete.replace("@media (prefers-reduced-motion", CSS_ONGLETS.lstrip("\n") + CSS_VUES.lstrip("\n") + "@media (prefers-reduced-motion", 1)
    aujourdhui = max(dates.values()) if dates else ""
    gabarit = _JOURNAL.get("entete") or ENTETE_PAR_DEFAUT
    entete = gabarit.replace("{aujourdhui}", e(aujourdhui)).replace("{nb_sites}", str(len([x for x in SERVICES if x["cat"] == "E-commerce"])))
    sites = [x for x in SERVICES if x["cat"] == "E-commerce"]
    mails = [x for x in SERVICES if x["cat"] == "CRM"] if _MAILS_ACTIFS else []
    nav = ['<nav class="tabs-nav" aria-label="Navigation du suivi">',
           '<ul class="tabs tabs-main" role="tablist">',
           '<li><a id="t-ensemble" role="tab" href="#ensemble">Vue d\'ensemble</a></li>',
           '<li><a id="t-barometre-sites" role="tab" href="#barometre-sites" class="t-sites">Baromètre des sites<small>' + str(len(sites)) + '</small></a></li>',
           ('<li><a id="t-barometre-emails" role="tab" href="#barometre-emails" class="t-mails">Baromètre des e-mails<small>' + str(len(mails)) + '</small></a></li>') if mails else '',
           '<li><a id="t-etat" role="tab" href="#etat">État et recommandations</a></li>',
           '<li><a id="t-referentiels" role="tab" href="#referentiels">Référentiels<small>245' + (' + 41' if mails else '') + '</small></a></li></ul>',
           '<div class="tabs-sub"><span class="sub-label">Sites</span><ul class="tabs">']
    nav += [f'<li><a id="t-{x["id"]}" role="tab" href="#{x["id"]}">{e(x["nom"])}<small>{TAUX_NAV(x["nom"])}</small></a></li>' for x in sites]
    if mails:
        nav.append('</ul></div><div class="tabs-sub"><span class="sub-label">E-mails</span><ul class="tabs">')
        nav += [f'<li><a id="t-{x["id"]}" role="tab" href="#{x["id"]}">{e(x["nom"])}<small>{TAUX_NAV(x["nom"])}</small></a></li>' for x in mails]
    nav.append('</ul></div></nav>')
    corps = (entete + nav_vues() + "\n".join(nav) + '\n' + ("" if AVEC_ESM else onglet_direction() + '\n' + onglet_client() + '\n') + onglet_developpement() + '\n<section class="tab" id="ensemble" role="tabpanel" aria-labelledby="t-ensemble">'
             + vue_ensemble(reseau, dates) + '</section>\n' + onglet_barometre_sites(reseau, dates) + "\n" + (onglet_barometre_emails() if mails else "") + "\n" + "\n".join(onglet(s, reseau) for s in SERVICES) + "\n" + onglet_etat() + "\n" + onglet_referentiels()
             + '\n  <footer>Sources : dépôt Git du projet, tests d\'accès, contrôles réseau (resultats/), protocole des règles Opquast. '
             + e(_JOURNAL.get("pied_de_page", "")) + ' Page générée par scripts/generer_suivi.py.</footer>\n</div>\n')
    PAGE.write_text((tete + corps + JS_ONGLETS + JS_VUES).replace(" — ", " - ").replace("—", "-"), encoding="utf-8")  # aucun tiret long dans le livrable, même cité
    print(f"{PAGE.name} : {len(SERVICES)} onglets de service")

if __name__ == "__main__":
    main()
