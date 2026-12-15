"""Page de suivi, onglet Référentiels : les 245 règles Opquast et, s'il existe, le référentiel e-mail."""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

from suivi_commun import (  # noqa: E402, F401
    CHECKLIST_EMAIL,
    CHECKLIST_EMAIL_MAJ,
    RACINE,
    _MAILS_ACTIFS,
    e,
    pastille,
)

def _sources(d: dict[str, int], n: int) -> str:
    if not d:
        return '<span class="tool">aucune (règle écartée ou non testée)</span>'
    tri = sorted(d.items(), key=lambda x: (-x[1], x[0]))
    return '<ul class="src-liste">' + "".join(f'<li>{e(nom)} <span class="tool">{c}/{n}</span></li>' for nom, c in tri) + '</ul>'


def onglet_referentiels() -> str:
    import csv
    regles = json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))
    themes = sorted({t for r in regles for t in r["metadata"].get("Thématiques", [])})
    fe = RACINE / "referentiel" / "checklist-email.csv"
    email = list(csv.DictReader(fe.open(encoding="utf-8"))) if fe.exists() else []
    o = ['<section class="tab" id="referentiels" role="tabpanel" aria-labelledby="t-referentiels" hidden>',
         '<div class="svc-head"><div class="eyebrow">Référentiels</div><h2>Les règles appliquées</h2>',
         '<p class="lede">Le baromètre des sites applique les 245 règles d\'Opquast et les règles WCAG d\'axe-core ; ' + (f"le baromètre des e-mails applique la {CHECKLIST_EMAIL}." if _MAILS_ACTIFS else "chaque statut est recoupé par au moins deux sources.") + '</p></div>',
         '<div class="explain"><h3>C\'est quoi, les 245 règles ?</h3>',
         '<p>Le référentiel <strong>Opquast « Qualité numérique », version 5 (2025-2030)</strong> rassemble 245 bonnes pratiques que tout site web devrait respecter, '
         'quel que soit son secteur. Il est collaboratif, publié en licence ouverte, en français, anglais et espagnol. Chaque règle est formulée pour être '
         'vérifiable : elle est respectée ou non, sans débat d\'expert.</p>',
         '<p>Les règles sont rangées en <strong>14 thèmes</strong> (contenus, données personnelles, e-commerce, formulaires, sécurité…) et portent des '
         '<strong>étiquettes</strong> : 128 touchent l\'accessibilité, 40 le référencement, 32 l\'écoconception, 21 la vie privée, 65 forment le socle « Basics ».</p>',
         '<p class="note">Les sites du parc reçoivent les 245 règles. Le MCP Opquast en classe 34 automatisables (réseau), 102 semi-automatiques (code de la page) et 109 manuelles (visuel).</p></div>',
         '<div class="explain"><h3>Et axe-core ?</h3><p><strong>axe-core</strong> (Deque, open source) vérifie automatiquement les règles WCAG 2.1 A et AA, la base de la norme EN 301 549 qu\'exige l\'European Accessibility Act pour les sites e-commerce depuis juin 2025. Il complète Opquast sur l\'accessibilité sans le coût d\'un audit RGAA complet. Il tourne dans le navigateur (<code>scripts/axe_navigateur.js</code>) ou par le robot d\'eServices Manager.</p></div>',
         '<h3>Opquast, 245 règles</h3>',
         '<div class="filters"><label for="f-texte">Rechercher</label><input id="f-texte" type="search" placeholder="numéro, mot, étiquette…">',
         '<label for="f-theme">Thème</label><select id="f-theme"><option value="">Tous les thèmes</option>']
    o += [f'<option value="{e(t)}">{e(t)}</option>' for t in themes]
    o.append('</select><span class="count" id="f-compte" aria-live="polite">245 règles</span></div>')
    meth = {int(x["numero"]): x["methode"] for x in csv.DictReader((RACINE / "referentiel" / "repartition-regles.csv").open(encoding="utf-8"))}
    LIB = {"IA": ("ko", "IA"), "réseau": ("ok", "script réseau"), "page": ("ok", "code de la page"), "écartée": ("info", "écartée pour l'instant"),
           "relevé": ("ok", "relevé navigateur"), "manuel": ("info", "lecture humaine")}
    # sources réellement utilisées au dernier passage : colonnes « audit … » non vides de resultats/barometre-<date>/barometre.csv
    utilisees: dict[str, dict[str, int]] = {}
    nb_sites: dict[str, int] = {}
    bc = sorted(RACINE.glob("resultats/barometre-*/barometre.csv"))
    if bc:
        for l in csv.DictReader(bc[-1].read_text(encoding="utf-8-sig").splitlines(), delimiter=";"):
            nb_sites[l["regle"]] = nb_sites.get(l["regle"], 0) + 1
            for k, v in l.items():
                if k.startswith("audit ") and (v or "").strip():
                    d = utilisees.setdefault(l["regle"], {})
                    d[k[6:]] = d.get(k[6:], 0) + 1
        o.append(f'<p class="note">Colonne « Sources » : les outils et lectures qui ont donné un verdict sur la règle au dernier passage ({e(bc[-1].parent.name.removeprefix("barometre-"))}), '
                 'avec le nombre de boutiques où chacun a répondu. Le verdict de chaque source, boutique par boutique, est dans l\'onglet de la boutique.</p>')
    o.append('<div class="tbl"><table class="compact" id="t-regles"><thead><tr><th>N°</th><th>Thème</th><th>Règle</th><th>Méthode</th><th>Sources</th><th>Étiquettes</th></tr></thead><tbody>')
    for r in regles:
        th = ", ".join(r["metadata"].get("Thématiques", []))
        tags = ", ".join(r["metadata"].get("Tags", []))
        m = LIB.get(meth.get(r["number"], ""), ("info", "?"))
        o.append(f'<tr data-theme="{e(th)}"><td class="num">{r["number"]}</td><td>{e(th)}</td><td>{e(r["description"]["fr"])}</td><td>{pastille(m[0], m[1])}</td><td class="sources-regle">{_sources(utilisees.get(str(r["number"]), {}), nb_sites.get(str(r["number"]), 0))}</td><td class="tool">{e(tags)}</td></tr>')
    o.append('</tbody></table></div>')
    if not _MAILS_ACTIFS:
        o.append('</section>')
        return "\n".join(o)
    o.append(f'<h3>{CHECKLIST_EMAIL_MAJ}, 41 critères</h3>'
             '<p class="note">Pour les comptes Klaviyo : critères propres aux e-mails et aux formulaires, tirés du W3C (WCAG), de l\'aide Klaviyo, de la CNIL, '
             'du CPCE, des exigences de Gmail et Yahoo et, pour le mode sombre, des tableaux open source Can I Email. Détail et sources : <code>referentiel/checklist-email.md</code>.</p>')
    o.append('<div class="tbl"><table class="compact"><thead><tr><th>Id</th><th>Thème</th><th>Critère</th><th>Vérification</th><th>Opquast</th><th>Source</th></tr></thead><tbody>')
    for c in email:
        o.append(f'<tr><td class="num">{e(c["id"])}</td><td>{e(c["theme"])}</td><td>{e(c["critere"])}</td><td>{e(c["verification"])}</td>'
                 f'<td class="num">{e(c["regle_opquast"]) or "-"}</td><td class="tool">{e(c["source"])}</td></tr>')
    o.append('</tbody></table></div></section>')
    return "\n".join(o)
