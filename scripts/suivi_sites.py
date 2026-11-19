"""Page de suivi, volet sites : blocs et onglets de chaque site, recoupement des sources, graphiques du parc."""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

from suivi_commun import (  # noqa: E402, F401
    _ecrans,
    ARBITRE,
    AUD,
    CODE_PASTILLE,
    DECISION_PASTILLE,
    ETAT,
    EXCLUSIONS,
    FICHE,
    LECTURE,
    OUTILS_LIGNE,
    OUTILS_PAGES,
    PARCOURS_RES,
    PASTILLE,
    RACINE,
    RAISON,
    RECOS,
    SERVICES,
    SOURCE_CONTRE_EXAMEN,
    TYPE_PASTILLE,
    acc,
    bilan,
    comptes_statuts,
    e,
    lien,
    liens_audits,
    moyenne,
    pastille,
    reco,
    svg_barres,
    svg_empile,
    validation,
)

from suivi_scores import (  # noqa: E402, F401
    AUDITS_SCORES,
    FAMILLES,
    OUTILS_RECOUP,
    _pages,
    bloc_methode_scores,
    comp_basics,
    comp_ce,
    comp_ecart,
    comp_outil,
    comp_scripts,
    note_lettre,
    pastille_score,
    scores_site,
)

REGLES = {
    197: "HTTPS sur toutes les pages", 198: "Certificat signé et valide", 199: "En-tête HSTS",
    200: "Aucune ressource en HTTP", 206: "Détection MIME désactivée (nosniff)", 207: "Type MIME indiqué",
    210: "Protection XSS (X-XSS-Protection)", 211: "Intégration en cadre restreinte", 212: "CSP qui restreint l'origine",
    213: "Aucune version de logiciel annoncée", 214: "Intégrité des ressources tierces (SRI)",
    217: "Domaine de messagerie authentifié", 218: "Fonctionne avec et sans www", 219: "robots.txt",
    220: "Sitemap", 222: "Code 404 pour une adresse inexistante", 226: "Compression", 227: "En-têtes de cache",
    228: "Jeu de caractères dans l'en-tête",
}


def _nb_volets() -> dict:
    """Nombre de règles par volet, lu dans referentiel/repartition-regles.csv (jamais recopié à la main)."""
    import csv
    f = RACINE / "referentiel" / "repartition-regles.csv"
    nb: dict = {}
    for l in (csv.DictReader(f.open(encoding="utf-8")) if f.exists() else []):
        nb[l["methode"]] = nb.get(l["methode"], 0) + 1
    return nb


_NB = _nb_volets()
_NB_ECRANS = len(_ecrans())


def bloc_reseau(donnees: dict) -> str:
    pages = donnees["pages"]
    site = sorted(donnees["site"], key=lambda r: r["rule_number"])
    regles_page = sorted({c["rule_number"] for p in pages for c in p["controles"]})
    out = ['<h3>Contrôles réseau, 19 règles Opquast</h3>',
           '<p class="note">Script <code>controles_reseau.py</code> v0.1.2 : contrôles déterministes, même entrée, même résultat. Survolez une pastille pour voir le détail.</p>',
           '<h4>Au niveau du site</h4><div class="tbl"><table class="compact"><thead><tr><th>Règle</th><th>Contrôle</th><th>Statut</th><th>Détail</th></tr></thead><tbody>']
    for r in site:
        out.append(f'<tr><td class="num">{r["rule_number"]}</td><td>{e(REGLES[r["rule_number"]])}</td>'
                   f'<td>{pastille(r["status"])}</td><td>{e(r["comment"])}</td></tr>')
    out.append('</tbody></table></div>')
    out.append('<h4>Page par page</h4><div class="tbl"><table class="matrix"><thead><tr><th>Règle</th>')
    for p in pages:
        out.append(f'<th>{e(p["gabarit"].replace(" (avec formulaire newsletter)", ""))}</th>')
    out.append('</tr></thead><tbody>')
    for n in regles_page:
        out.append(f'<tr><td><span class="num">{n}</span> {e(REGLES[n])}</td>')
        for p in pages:
            c = next((c for c in p["controles"] if c["rule_number"] == n), None)
            if not c:
                out.append('<td>-</td>')
                continue
            cls, txt = PASTILLE.get(c["status"], ("p-na", c["status"]))
            court = {"conforme": "✓", "non-conforme": "✗", "non-testé": "?", "non-applicable": "NA"}.get(c["status"], "·")
            out.append(f'<td><span class="cell {cls}" title="{e(txt + " : " + c["comment"])}" aria-label="{e(txt)}">{court}</span></td>')
        out.append('</tr>')
    out.append('</tbody></table></div>')
    out.append('<p class="legend-line"><span class="cell p-done">✓</span> conforme <span class="cell p-block">✗</span> non conforme '
               '<span class="cell p-na">?</span> non testé (page bloquée pour le robot, code 429)</p>')
    out.append('<h4>Poids du HTML</h4><div class="tbl"><table class="compact"><thead><tr><th>Page</th><th>Code</th><th>Transféré</th>'
               '<th>Décompressé</th><th>Scripts / styles / images</th><th>Tiers sans integrity</th></tr></thead><tbody>')
    for p in pages:
        w = p["poids"]
        if w:
            out.append(f'<tr><td>{e(p["gabarit"])}</td><td class="num">{p["statut_http"]}</td>'
                       f'<td class="num">{w["html_transfere_octets"] / 1024:.0f} Ko</td><td class="num">{w["html_decompresse_octets"] / 1024:.0f} Ko</td>'
                       f'<td class="num">{w["scripts"]} / {w["styles"]} / {w["images"]}</td><td class="num">{w["tiers_sans_integrity"]}</td></tr>')
        else:
            out.append(f'<tr><td>{e(p["gabarit"])}</td><td class="num">{p["statut_http"]}</td><td colspan="4">{pastille("non-testé")}</td></tr>')
    out.append('</tbody></table></div>')
    return "\n".join(out)


def bloc_etat_site(s: dict) -> str:
    regles = ETAT.get("sites", {}).get(s["nom"])
    if not regles:
        return ""
    sid = s["id"]
    st = [v["statut"] for v in regles.values()]
    c, nc, na, nt = (st.count(x) for x in ("C", "NC", "NA", "NT"))
    taux = f"{100 * c / (c + nc):.0f} %" if c + nc else "-"
    audits = {}
    for v in regles.values():
        for x in v["sources"]:
            audits[x["url"]] = x["nom"]
    o = [f'<h3>Toutes les règles mesurées et recommandations</h3>',
         f'<p class="note">{len(st)} règles Opquast mesurées sur ce site : <strong>{c} conformes, {nc} non conformes</strong>, {na} non applicables, {nt} non tranchées. '
         f'Taux de conformité : <strong>{taux}</strong>. Une règle est non conforme dès qu\'une page l\'est, quelle que soit la source. '
         'La colonne « Résultat » donne ce qui tranche (outil, page, constat) ; la colonne « Audit » renvoie vers l\'audit eServices Manager où le résultat est saisi.</p>',
         '<ul class="plain">' + "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a></li>' for u, n in audits.items()) + '</ul>',
         f'<div class="filters"><label for="fs-{sid}">Statut</label><select id="fs-{sid}" class="f-etat" data-table="te-{sid}">'
         '<option value="">Tous</option><option value="NC" selected>Non conformes</option><option value="C">Conformes</option>'
         '<option value="NA">Non applicables</option><option value="NT">Non tranchées</option></select>'
         f'<span class="count" id="te-{sid}-compte" aria-live="polite"></span></div>',
         f'<div class="tbl"><table class="compact" id="te-{sid}"><thead><tr><th>N°</th><th>Règle</th><th>Statut</th><th>Résultat qui tranche</th><th>Audit</th><th>Recommandation</th></tr></thead><tbody>']
    ordre = {"NC": 0, "NT": 1, "C": 2, "NA": 3}
    for n, v in sorted(regles.items(), key=lambda kv: (ordre[kv[1]["statut"]], int(kv[0]))):
        det = "<br>".join(e(x) for x in v["determinant"])
        if v["pages_nc"]:
            det += f'<br><small>Pages non conformes : {e(", ".join(v["pages_nc"]))}</small>'
        o.append(f'<tr data-statut="{v["statut"]}"><td class="num">{n}</td><td>{e(v["titre"])}<br><small>{e(v["theme"])} · {e(v["methode"] or "")}</small></td>'
                 f'<td>{pastille(CODE_PASTILLE[v["statut"]])}</td><td>{det}</td><td>{liens_audits(v["sources"])}</td><td>{e(v["recommandation"])}</td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)


AXE_FR = {  # intitulé français et recommandation des règles axe-core rencontrées
    "button-name": ("Les boutons ont un nom accessible", "Donner un nom à chaque bouton sans texte (aria-label sur les boutons icône : panier, fermer, quantité)."),
    "nested-interactive": ("Pas d'éléments interactifs imbriqués", "Ne pas placer de lien ou bouton dans un autre (cartes produit cliquables contenant un bouton) : séparer les zones cliquables."),
    "link-name": ("Les liens ont un intitulé", "Donner un intitulé aux liens image ou icône (aria-label ou alt de l'image)."),
    "color-contrast": ("Contraste du texte d'au moins 4,5:1", "Foncer les textes et boutons concernés pour atteindre 4,5:1 (3:1 pour les grands textes)."),
    "listitem": ("Les éléments de liste sont dans une liste", "Placer chaque <li> dans un <ul> ou <ol> (menus, carrousels)."),
    "list": ("Les listes ne contiennent que des éléments de liste", "Ne mettre que des <li> directement dans les <ul>/<ol> (pas de div intermédiaire)."),
    "scrollable-region-focusable": ("Les zones défilantes sont accessibles au clavier", "Rendre les zones défilantes focalisables (tabindex=0) ou atteignables par leurs contrôles."),
    "aria-prohibited-attr": ("Attributs ARIA autorisés", "Retirer les attributs ARIA interdits sur ces éléments (aria-label sur un div sans rôle)."),
    "aria-hidden-focus": ("Pas d'élément masqué mais focalisable", "Ne pas mettre aria-hidden sur un contenu qui contient des liens ou boutons atteignables au clavier (tiroirs, carrousels)."),
    "image-alt": ("Les images ont une alternative", "Ajouter un attribut alt à chaque image (vide si décorative)."),
    "meta-viewport": ("Le zoom n'est pas bloqué", "Retirer maximum-scale=1 et user-scalable=no de la meta viewport du thème."),
    "label": ("Les champs ont une étiquette", "Associer une étiquette à chaque champ (label for ou aria-label)."),
    "select-name": ("Les listes déroulantes ont un nom", "Donner un nom accessible aux <select> (label ou aria-label)."),
    "aria-valid-attr-value": ("Valeurs ARIA valides", "Corriger les valeurs ARIA invalides (aria-controls ou aria-labelledby pointant vers un id inexistant)."),
}


def liens_ecart(x: dict, nom: str, sid: str) -> str:
    """Liens vers l'audit (ou les audits) d'où vient chaque écart."""
    b = AUD["base"]
    basics = ("Opquast basics (robot)", b + AUD["basics"][nom])
    scripts = ("Opquast scripts sans IA", b + AUD["scripts"][nom])
    nu_acc = next(iter(OUTILS_LIGNE.get(nom, {}).get("nu", {}).values()), {}).get("details_url", "")
    obs = OUTILS_LIGNE.get(nom, {}).get("observatory", {}).get("details_url", "")
    m = {"robot / scripts": [basics, scripts],
         "robot / contre-examen navigateur": [basics, (f"Contre-examen ({validation()})", b + AUD["contre_examen"][nom])],
         "nos outils entre eux": [scripts, ("Validateur Nu", nu_acc or f"#{sid}-nu")],
         "eServices Manager": [scripts],
         "relevé navigateur": [("Traceurs avant consentement", f"#{sid}-traceurs")],
         "validateur Nu": [("Validateur Nu", f"#{sid}-nu")],
         "parcours réel (paiement)": [(f"Contre-examen et parcours ({validation()})", b + AUD["contre_examen"][nom])],
         "Lighthouse / IBM Equal Access / axe-core": [("Lighthouse", f"#{sid}-lighthouse"), ("IBM Equal Access", f"#{sid}-ibm"), ("axe-core", f"#{sid}-axe")]}
    par_audit = {"Opquast basics (robot)": basics, SOURCE_CONTRE_EXAMEN: (f"Contre-examen ({validation()})", b + AUD["contre_examen"][nom]),
                 "Parcours réel": (f"Contre-examen et parcours ({validation()})", b + AUD["contre_examen"][nom]),
                 "axe-core": ("axe-core", f"#{sid}-axe"), "IBM Equal Access": ("IBM Equal Access", f"#{sid}-ibm"),
                 "Validateur Nu (W3C)": ("Validateur Nu", f"#{sid}-nu"), "Lighthouse accessibilité": ("Lighthouse", f"#{sid}-lighthouse"),
                 "Traceurs avant consentement": ("Traceurs avant consentement", f"#{sid}-traceurs")}
    liens = []
    for a, _ in x.get("base", []):
        cible = scripts if a.startswith(("Script", "Opquast scripts", "W3C i18n", "REDbot")) else par_audit.get(a)
        if cible and cible not in liens:
            liens.append(cible)
    for c in m.get(x["entre"], []):
        if c not in liens:
            liens.append(c)
    return " · ".join(lien(n, u) for n, u in liens if u)


def bloc_lecture(nom: str, sid: str) -> tuple[str, str]:
    l = LECTURE.get(nom)
    if not l:
        return "", "à faire"
    def statut(x):
        return pastille(DECISION_PASTILLE.get(x["statut"], "info"), x["statut_lib"]) if x["statut"] else "-"
    def base(x):
        if not x.get("base"):
            return "-"
        return "<br>".join(f'{e(a)} : ' + (pastille(DECISION_PASTILLE[v]) if v in DECISION_PASTILLE else e(v or "non mesuré")) for a, v in x["base"])
    def carte(x):
        cls, lib = TYPE_PASTILLE.get(x["type"], ("info", x["type"]))
        return (f'<div class="carte">{pastille(cls, lib)}<h4>{"Règle " + e(x["regle"]) + " : " if x["regle"][0].isdigit() else ""}{e(x["titre"])}</h4>'
                f'<p><strong>Statut de départ.</strong> {base(x)}</p>'
                f'<p><strong>Constat.</strong> {e(x["constat"])}</p><p><strong>Pourquoi.</strong> {e(x["pourquoi"])}</p>'
                f'<p><strong>Que faire.</strong> {reco(x["recommandation"], x["regle"])}</p>'
                f'<p><strong>Statut à retenir.</strong> {statut(x)}{" " + pastille("afaire", f"à arbitrer par {ARBITRE}") if x.get("a_arbitrer") else ""}</p><p><strong>Audit.</strong> {liens_ecart(x, nom, sid) or "-"}</p></div>')
    o = ['<p class="note">Atelier « 3 résultats intéressants » du support J2. Pour chaque écart : le constat, pourquoi c\'est un faux positif, '
         'un faux négatif ou autre chose, ce qu\'il faut faire, et le statut à retenir dans le baromètre. '
         f'Sur les règles mesurées à la fois par le robot et nos scripts, ils sont d\'accord {l["accords_robot_scripts"]} fois.</p>',
         '<h4>Les 3 résultats intéressants</h4><div class="trois">' + "".join(carte(x) for x in l["trois_interessants"]) + '</div>']
    autres = [x for x in l["ecarts"] if x not in l["trois_interessants"]]
    if autres:
        o.append(f'<h4>Les {len(autres)} autres écarts</h4><div class="trois">' + "".join(carte(x) for x in autres) + '</div>')
    fp = sum(1 for x in l["ecarts"] if x["type"] == "faux positif"); fn = sum(1 for x in l["ecarts"] if x["type"] == "faux négatif")
    return "\n".join(o), f"{fp} faux positif(s), {fn} faux négatif(s), {len(l['ecarts'])} écarts"


def bloc_contre_examen(nom: str) -> tuple[str, str]:
    lignes = FICHE.get(nom, [])
    if not lignes:
        return "", "à faire"
    o = ['<p class="note">Les 20 règles du socle Opquast basics qu\'aucun script ne peut trancher (9 retirées le 12/11 : compte, commande ou envoi réel) : verdict du robot, constat relevé dans le navigateur, '
         f'puis décision <strong>tranchée par Claude, {validation('ée')}</strong> ; « parcours de {ARBITRE} » quand il faut un compte, une commande ou un envoi. '
         f'Saisi dans eServices Manager avec la règle 33 : {lien(AUD["noms"]["contre_examen"].format(site=nom), AUD["base"] + AUD["contre_examen"][nom])}.</p>',
         '<div class="tbl"><table class="compact"><thead><tr><th>N°</th><th>Règle</th><th>Robot</th><th>Constat dans le navigateur</th><th>Décision</th><th>Recommandation</th></tr></thead><tbody>']
    n_dec = 0
    for x in lignes:
        d = x.get("decision_statut")
        n_dec += bool(d)
        dec = (pastille(DECISION_PASTILLE[d]) + f'<br><small>{e(x.get("decision_motif", ""))}</small>') if d else pastille("afaire", f"parcours de {ARBITRE}") + f'<br><small>{e(x.get("decision_motif", ""))}</small>'
        rob = pastille(DECISION_PASTILLE.get(x["robot"], "non-testé")) if x["robot"] else "-"
        rc = f'<br><small>{e(x["robot_constat"][:200])}</small>' if x.get("robot_constat") else ""
        rec = reco(ETAT.get("sites", {}).get(nom, {}).get(str(x["regle"]), {}).get("recommandation", ""), x["regle"]) if d in ("NC", None) else ""
        o.append(f'<tr><td class="num">{x["regle"]}</td><td>{e(x["titre"])}</td><td>{rob}{rc}</td><td>{e(x["constat_navigateur"])}</td><td>{dec}</td><td>{rec}</td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o), f"{n_dec} sur {len(lignes)} tranchées"


def bloc_parcours(nom: str) -> str:
    p = PARCOURS_RES.get(nom)
    if not p:
        return ""
    o = ['<h4>Parcours réels (sans commande, sans compte, sans envoi)</h4><ul class="items">']
    if p.get("erreur"):
        o.append(f'<li>Parcours interrompu : {e(p["erreur"])}</li>')
    k = p.get("clavier_accueil")
    if k:
        o.append(f'<li><strong>Clavier, accueil (165, 166).</strong> {k["elements_atteints"]} éléments atteints en {k["tabulations"]} tabulations, '
                 f'{k["sans_indicateur"]} sans contour ni ombre de focus.</li>')
    kp = p.get("clavier_produit")
    if kp:
        t = kp["bouton_panier_atteint_en_tabulations"]
        o.append('<li><strong>Clavier, fiche produit (166).</strong> ' + (f'« Ajouter au panier » atteint en {t} tabulations ; ajout au clavier {"réussi" if kp["ajout_au_clavier"] else "sans effet (taille à choisir ?)"}.' if t else '« Ajouter au panier » non atteint en 80 tabulations. ' + reco("Recommandation : " + RECOS.get("166", ""), "166")) + '</li>')
    f = p.get("formulaire")
    if f and f.get("trouve"):
        o.append('<li><strong>Newsletter, adresse « test@ » sans envoi (79, 80).</strong> ' + (
            'Le site gère ses propres messages (novalidate) : à vérifier à l\'envoi. ' + reco("Recommandation : " + RECOS.get("80", ""), "80") if f.get("message_propre_au_site") else
            (f'Refusée avant envoi, message du navigateur : « {e(f["message_navigateur"])} ».' if not f["valide"] else 'Acceptée sans vérification.')) + '</li>')
    pa = p.get("paiement", {})
    if pa and not pa.get("non_teste"):
        o.append('<li><strong>Commande sans compte (30).</strong> ' + ("Possible." if not pa["connexion_obligatoire"] else "Connexion exigée.") + '</li>')
        o.append(f'<li><strong>Moyens de paiement (58).</strong> {e(", ".join(pa["moyens_paiement"]))}.</li>')
        o.append('<li><strong>Étapes (87).</strong> ' + (e(" > ".join(pa["etapes"])) if pa["etapes"] else "Paiement sur une seule page, sans liste d'étapes. " + reco("Recommandation : " + RECOS.get("87", ""), "87")) + '</li>')
        pre = [c for c in pa.get("cases_precochees", []) if any(w in c.lower() for w in ("offre", "offer", "news", "e-mail", "email"))]
        o.append('<li><strong>Cases cochées d\'avance (33).</strong> ' + (f'« {e(pre[0])} » : inscription aux offres activée par défaut. ' + reco("Recommandation : " + RECOS.get("33", ""), "33") if pre else "Aucune inscription cochée d'avance.") + '</li>')
    o.append('</ul>')
    return "\n".join(o)


# (clé, nom, type, ce qu'il mesure, fonction)
COMPOSANTS = [
    ("opquast-scripts", "Opquast, scripts sans IA", "déterministe", "82 règles Opquast : en-têtes réseau, code des pages, W3C i18n, REDbot", comp_scripts),
    ("opquast-basics", "Opquast basics, robot d'eServices Manager", "probabiliste (IA)", "65 règles du socle Opquast basics, page par page", comp_basics),
    ("contre-examen", "Contre-examen et parcours réels", "manuel", "20 règles basics qu'aucun script ne tranche, vérifiées dans le navigateur, et la règle 33", comp_ce),
] + [(k, nom_, "recoupement", "règles Opquast " + quoi, comp_outil(src)) for k, src, nom_, quoi in OUTILS_RECOUP] + [
    ("ecartees", "Règles Opquast écartées", "à faire", f"{_NB.get('écartée', 0)} règles (jugement visuel, ou parcours impossible sans compte, commande ou envoi réel)", comp_ecart),
]


IBM_FR = {
    "aria_content_in_landmark": ("Contenu hors des repères de page", "Placer tout le contenu dans header, main, footer ou un repère nommé (bandeau d'annonce, popups compris)."),
    "svg_graphics_labelled": ("Icônes SVG sans nom", "Donner role=\"img\" et aria-label aux SVG porteurs de sens, aria-hidden=\"true\" aux SVG décoratifs."),
    "aria_id_unique": ("Identifiants en double", "Rendre uniques les id des sections répétées (section.id, forloop.index)."),
    "aria_role_valid": ("Rôle ARIA non valide", "Retirer ou corriger les attributs role inconnus ou mal placés."),
    "label_name_visible": ("Nom accessible différent du texte visible", "Faire commencer l'aria-label par le texte visible du bouton ou du lien."),
    "aria_region_labelled": ("Région sans nom", "Donner un aria-label à chaque élément role=\"region\" ou <section> nommée."),
    "aria_form_label_unique": ("Formulaires de même nom", "Donner un nom distinct à chaque formulaire (recherche en-tête, recherche page, newsletter)."),
    "aria_landmark_name_unique": ("Repères de même nom", "Nommer différemment les repères de même type (deux <nav> : « Menu principal », « Pied de page »)."),
    "input_label_after": ("Étiquette mal placée", "Placer l'étiquette avant le champ texte (après seulement pour cases et boutons radio)."),
    "input_label_before": ("Étiquette mal placée", "Placer l'étiquette après la case à cocher ou le bouton radio."),
    "aria_attribute_valid": ("Attribut ARIA non autorisé", "Retirer les attributs ARIA non autorisés pour le rôle de l'élément."),
    "element_tabbable_role_valid": ("Élément focalisable sans rôle interactif", "Donner un rôle interactif (button, link) aux éléments atteignables au clavier, ou retirer leur tabindex."),
    "aria_hidden_nontabbable": ("Contenu masqué mais focalisable", "Ajouter inert aux contenus aria-hidden (diapositives masquées, tiroirs fermés)."),
    "target_spacing_sufficient": ("Cibles tactiles trop petites ou trop serrées", "Porter les zones cliquables à 24 x 24 px au moins, idéalement 44 x 44 px."),
    "input_label_exists": ("Champ sans étiquette", "Associer une étiquette à chaque champ (label for ou aria-label)."),
    "a_text_purpose": ("Lien sans texte", "Donner un texte ou un aria-label à chaque lien."),
    "label_ref_valid": ("Étiquette qui pointe vers un id absent", "Corriger l'attribut for de l'étiquette pour qu'il corresponde à l'id du champ."),
    "text_contrast_sufficient": ("Contraste insuffisant", "Foncer le texte pour atteindre 4,5:1 (3:1 au-delà de 24 px)."),
    "img_alt_redundant": ("Alternative redondante", "Ne pas répéter dans l'alt le texte déjà présent à côté de l'image (alt=\"\" dans ce cas)."),
    "fieldset_label_valid": ("Groupe de champs sans légende", "Donner une <legend> à chaque <fieldset> (taille, couleur)."),
    "input_checkboxes_grouped": ("Cases à cocher non groupées", "Regrouper les cases liées dans un <fieldset> avec <legend> (filtres de collection)."),
    "img_alt_valid": ("Image sans alternative valide", "Ajouter un alt à chaque image (vide si décorative)."),
    "label_content_exists": ("Étiquette vide", "Écrire un texte dans chaque <label>."),
    "aria_main_label_unique": ("Plusieurs zones principales", "Ne garder qu'un seul <main> par page."),
    "aria_navigation_label_unique": ("Menus de même nom", "Nommer chaque <nav> différemment avec aria-label."),
}


NU_FR = [
    ("Duplicate ID", "Identifiants en double", "Rendre uniques les id des sections répétées.", "236"),
    ("No space between attributes", "Attributs collés", "Séparer les attributs par un espace et entourer chaque valeur Liquid de guillemets.", "nu"),
    ("Duplicate attribute", "Attribut répété", "Ne déclarer chaque attribut qu'une fois par balise (souvent class ou style ajoutés deux fois).", "nu"),
    ("Bad value", "Valeur d'attribut invalide", "Corriger les valeurs signalées (width en pixels sans « px », URL avec espaces, rel inconnu).", "nu"),
    ("Style rule", "CSS invalide dans la page", "Corriger les règles CSS signalées dans les balises <style> du thème ou des applications.", "nu"),
    ("Element", "Élément mal placé", "Corriger l'imbrication signalée (div dans un bouton, li hors d'une liste, élément interdit à cet endroit).", "nu"),
    ("Attribute", "Attribut non autorisé", "Retirer les attributs non autorisés sur l'élément, ou les préfixer en data-.", "nu"),
    ("An", "Structure invalide", "Ouvrir le rapport : le plus souvent un élément sans attribut obligatoire (img sans alt, source sans type).", "nu"),
    ("The", "Usage déconseillé", "Ouvrir le rapport : attributs ou éléments obsolètes à remplacer (type sur script, frameborder sur iframe).", "nu"),
    ("A", "Structure invalide", "Ouvrir le rapport et corriger la balise signalée.", "nu"),
    ("When the", "Règle d'usage", "Ouvrir le rapport et corriger la balise signalée.", "nu"),
]


def reco_nu(message: str) -> tuple[str, str, str]:
    for pref, fr, rec, code in NU_FR:
        if message.startswith(pref):
            return fr, rec, code
    return message, "Ouvrir le rapport et corriger la balise signalée.", "nu"


def reco_lighthouse(lh: dict) -> str:
    r = []
    if lh["lcp_s"] > 2.5:
        r.append(f"LCP {lh['lcp_s']} s (cible 2,5 s) : précharger l'image principale et la servir à la bonne taille")
    if lh["tbt_ms"] > 300:
        r.append(f"TBT {lh['tbt_ms']} ms (cible 200 ms) : différer ou retirer les scripts d'applications tierces")
    if lh["cls"] > 0.1:
        r.append(f"CLS {lh['cls']} (cible 0,1) : fixer largeur et hauteur des images et des bandeaux")
    if lh["bonnes_pratiques"] < 90:
        r.append("bonnes pratiques : corriger les erreurs de la console et les cookies tiers")
    if lh["accessibilite"] < 90:
        r.append("accessibilité : voir axe-core")
    if lh["seo"] < 90:
        r.append("SEO : meta description et liens explicites")
    return "; ".join(r) + "." if r else "Rien de prioritaire."


def reco_eco(ec: dict) -> str:
    r = []
    if ec["dom"] > 1500:
        r.append(f"{ec['dom']} éléments (repère 600) : alléger menus, carrousels et sections cachées")
    if ec["requetes"] > 100:
        r.append(f"{ec['requetes']} requêtes (repère 40) : retirer les applications et scripts inutiles")
    if ec["poids_ko"] > 3000:
        r.append(f"{ec['poids_ko'] / 1024:.1f} Mo (repère 1 Mo) : images à la bonne taille, vidéo remplacée par une image")
    return "; ".join(r) + "." if r else "Rien de prioritaire."


def coup_doeil_site(nom: str, regles: dict) -> str:
    pages = _pages(nom)
    sc = scores_site(nom)
    aud = [(lib, sc[k], f"{sc[k]} %") for k, lib in (("opquast-scripts", "Scripts sans IA"), ("opquast-basics", "Robot basics"), ("contre-examen", "Contre-examen")) if sc.get(k) is not None]
    o = ['<div class="viz-grille">', svg_barres([("Score du baromètre", sc["global"], f'{sc["global"]} %, note {note_lettre(sc["global"])}')] + aud, 100, "Conformité Opquast : baromètre et audits"),
         svg_empile([("Opquast, 245 règles", comptes_statuts(regles))], "Les 245 règles Opquast, par statut")]
    o.append('</div>')
    return "".join(o)


def tableau_pages(nom: str, entetes: list[str], cellules) -> str:
    o = ['<div class="tbl"><table class="compact"><thead><tr><th>Page</th>' + "".join(f"<th>{h}</th>" for h in entetes) + '</tr></thead><tbody>']
    for url, p in OUTILS_PAGES.get(nom, {}).get("pages", {}).items():
        page = f'{e(p["gabarit"])}<br><small><a href="{e(url)}" target="_blank" rel="noopener">{e(url.split("/", 3)[-1] or "/")}</a></small>'
        if p.get("non_teste"):
            o.append(f'<tr><td>{page}</td><td colspan="{len(entetes)}"><small>Non testé : {e(p["non_teste"])}</small></td></tr>')
        else:
            o.append(f'<tr><td>{page}</td>' + "".join(f"<td>{c}</td>" for c in cellules(url, p)) + '</tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)


def bloc_ibm(nom):
    pages = _pages(nom)
    regles = {}
    for p in pages.values():
        for k, v in p.get("ibm", {}).get("par_regle", {}).items():
            r = regles.setdefault(k, [0, 0]); r[0] += v; r[1] += 1
    o = ['<p class="note">Moteur accessibility-checker-engine (open source), lancé dans le navigateur. Il compte chaque élément en défaut, d\'où des chiffres plus élevés qu\'axe-core.</p>',
         svg_barres([(p["gabarit"].split(" (")[0], p["ibm"]["violations"], str(p["ibm"]["violations"])) for p in pages.values() if p.get("ibm")],
                    max([p["ibm"]["violations"] for p in pages.values() if p.get("ibm")] or [1]), "Violations par page"),
         '<div class="tbl"><table class="compact"><thead><tr><th>Règle IBM</th><th>Problème</th><th>Éléments en défaut</th><th>Recommandation</th></tr></thead><tbody>']
    for k, (n, np_) in sorted(regles.items(), key=lambda kv: -kv[1][0]):
        fr, rec = IBM_FR.get(k, (k, "Ouvrir le rapport IBM pour le détail."))
        o.append(f'<tr><td class="num">{e(k)}</td><td>{e(fr)}</td><td>{n} sur {np_} page(s)</td><td>{reco("Sur " + nom + " : " + rec, "ibm" if k in ("svg_graphics_labelled", "aria_content_in_landmark") else k)}</td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)


def bloc_lighthouse(nom):
    def c(url, p):
        lh = p.get("lighthouse")
        if not lh:
            return ["<small>gabarit non mesuré</small>"] + [""] * 5
        if "performance" not in lh:
            return [f'<small>{e(lh.get("erreur", ""))[:80]}</small>'] + [""] * 5
        return [str(lh["performance"]), str(lh["accessibilite"]), str(lh["bonnes_pratiques"]), str(lh["seo"]),
                f'LCP {lh["lcp_s"]} s, CLS {lh["cls"]}, TBT {lh["tbt_ms"]} ms', reco("Sur cette page : " + reco_lighthouse(lh), "outil-lighthouse")]
    lh = [p["lighthouse"] for p in _pages(nom).values() if p.get("lighthouse", {}).get("performance") is not None]
    g = svg_barres([(lib, moyenne([x[k] for x in lh]), f"{moyenne([x[k] for x in lh])} / 100") for k, lib in
                    (("performance", "Performance"), ("accessibilite", "Accessibilité"), ("bonnes_pratiques", "Bonnes pratiques"), ("seo", "SEO"))], 100, "Moyenne des gabarits mesurés") if lh else ""
    return ('<p class="note">Lighthouse 12, bureau, sur accueil, collection, produit et panier. Scores sur 100.</p>' + g
            + tableau_pages(nom, ["Perf.", "Access.", "Bonnes pr.", "SEO", "Mesures", "Recommandation"], c))


def bloc_ecoindex(nom):
    def c(url, p):
        ec = p.get("ecoindex")
        return ([f'<strong>{ec["note"]}</strong> ({ec["score"]}/100)', str(ec["dom"]), str(ec["requetes"]), f'{ec["poids_ko"] / 1024:.1f} Mo',
                 f'{ec["ges_g"]} g CO2e, {ec["eau_cl"]} cl', reco("Sur cette page : " + reco_eco(ec), "outil-ecoindex")] if ec else ["-"] * 6)
    eco = [(p["gabarit"].split(" (")[0], p["ecoindex"]["score"], f'{p["ecoindex"]["note"]} ({p["ecoindex"]["score"]})') for p in _pages(nom).values() if p.get("ecoindex")]
    return ('<p class="note">Formule publiée de l\'EcoIndex (GreenIT), calculée sur la page défilée jusqu\'en bas. Note A (au-dessus de 80) à G (10 et moins).</p>'
            + svg_barres(eco, 100, "Score EcoIndex par page") + tableau_pages(nom, ["Note", "Éléments", "Requêtes", "Poids", "GES, eau", "Recommandation"], c))


def bloc_nu(nom):
    nu = OUTILS_LIGNE.get(nom, {}).get("nu", {})
    o = ['<p class="note">Validateur HTML du W3C (validator.w3.org/nu). Les pages « à refaire » n\'ont pas pu être testées : le service limite le nombre d\'appels.</p>',
         svg_barres([(n["gabarit"].split(" (")[0], n["erreurs"], str(n["erreurs"])) for n in nu.values() if "erreurs" in n],
                    max([n["erreurs"] for n in nu.values() if "erreurs" in n] or [1]), "Erreurs HTML par page"),
         '<div class="tbl"><table class="compact"><thead><tr><th>Page</th><th>Erreurs</th><th>Erreurs les plus fréquentes et recommandation</th></tr></thead><tbody>']
    for url, n in nu.items():
        if "erreurs" in n:
            det = "".join(f'<li><strong>{e(reco_nu(m)[0])}</strong> ({k}) : {reco(reco_nu(m)[1], reco_nu(m)[2])}</li>' for m, k in n.get("principales", [])[:4])
            o.append(f'<tr><td>{e(n["gabarit"])}</td><td><a href="{e(n["details_url"])}" target="_blank" rel="noopener">{n["erreurs"]}</a><br><small>{n["avertissements"]} avertissements</small></td>'
                     f'<td>{"<ul class=\"mini\">" + det + "</ul>" if det else "Aucune erreur."}</td></tr>')
        else:
            o.append(f'<tr><td>{e(n.get("gabarit", url))}</td><td colspan="2"><small>À refaire ({e(n.get("erreur", ""))[:40]})</small></td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)


def bloc_observatory(nom):
    o = OUTILS_LIGNE.get(nom, {}).get("observatory", {})
    if not o.get("grade"):
        return ""
    VERDICT = {
        "csp-implemented-with-unsafe-inline": ("CSP sans limite sur les scripts", "réel : la CSP de Shopify ne contient ni default-src ni script-src"),
        "cookies-without-secure-flag": ("Cookie sans attribut Secure", "réel : le cookie localization est posé sans Secure"),
        "hsts-implemented-max-age-less-than-six-months": ("HSTS trop court", "réel : max-age de 91 jours (règle Opquast 199)"),
        "sri-not-implemented-and-external-scripts-not-loaded-securely": ("Scripts externes non sécurisés et sans SRI", "non reproduit : dans le code des pages, tous les scripts externes sont en HTTPS et le seul en « // » porte un attribut integrity"),
        "x-frame-options-implemented-via-csp": ("Protection contre l\'intégration en iframe", "réel : frame-ancestors dans la CSP"),
    }
    lignes = "".join(f'<tr><td>{e(VERDICT.get(r, (r, ""))[0])}</td><td class="num">{m:+d}</td><td>{e(VERDICT.get(r, ("", "à vérifier"))[1])}</td></tr>' for _, r, m in o.get("penalites", []))
    return (f'<p><a href="{e(o["details_url"])}" target="_blank" rel="noopener">Note brute <strong>{o["grade"]}</strong>, {o["score"]}/100</a> : '
            f'{o["tests_passed"]} tests réussis, {o["tests_failed"]} échoués sur {o["tests_quantity"]}. '
            + (f'<strong>Score corrigé retenu dans le baromètre : {o["score_corrige"]}/100.</strong></p>' if "score_corrige" in o else '</p>')
            + '<p class="note">Observatory part de 100 et retire des points ; les bonus ne comptent qu\'au-dessus de 90. Chaque pénalité a été vérifiée sur le code et les en-têtes réels :</p>'
            + (f'<div class="tbl"><table class="compact"><thead><tr><th>Test</th><th>Points</th><th>Vérification</th></tr></thead><tbody>{lignes}</tbody></table></div>' if lignes else '')
            + f'<p class="note"><strong>Recommandation.</strong> {reco("Sur " + nom + " : allonger le HSTS à un an (règle 199), poser Secure sur tous les cookies, puis ajouter une CSP en mode Report-Only avec script-src.", "212")}</p>')


def bloc_ssl(nom):
    s = OUTILS_LIGNE.get(nom, {}).get("ssllabs", {})
    if not s.get("notes"):
        return ""
    return (f'<p><a href="{e(s["details_url"])}" target="_blank" rel="noopener">Note <strong>{", ".join(s["notes"])}</strong></a> sur {s["serveurs"]} serveur(s) : certificat et protocoles corrects.</p>'
            f'<p class="note"><strong>Recommandation.</strong> {reco("Sur " + nom + " : pour viser A+, allonger le HSTS à un an (règle 199), à demander au support Shopify.", "199")}</p>')


def bloc_traceurs(nom):
    t = OUTILS_PAGES.get(nom, {}).get("traceurs", {})
    if t.get("cookies_avant_consentement") is None:
        return ""
    return (f'<p>Accueil ouvert dans un navigateur vierge, aucun clic : <strong>{t["cookies_avant_consentement"]} cookies</strong> déposés, '
            f'dont de mesure ou marketing : {e(", ".join(t["cookies_de_mesure"]) or "aucun")}. {len(t["traceurs_connus"])} domaines de traceurs appelés : {e(", ".join(t["traceurs_connus"]))}. '
            f'Bandeau de consentement {"présent" if t.get("bandeau_consentement") else "non repéré"}.</p>'
            f'<p class="note"><strong>Recommandation.</strong> {reco("Sur " + nom + " : " + ("bloquer " + ", ".join(t["cookies_de_mesure"]) + " jusqu'au consentement." if t["cookies_de_mesure"] else "vérifier, cookie par cookie, que les appels aux domaines tiers attendent le consentement."), "outil-traceurs")}</p>')


ABR = {"Script réseau (controles_reseau.py)": "Réseau", "Script code de la page (controles_page.js)": "Page", "W3C i18n Checker": "i18n",
       "REDbot": "REDbot", "Opquast basics (robot)": "Robot", SOURCE_CONTRE_EXAMEN: "Contre-ex.", "axe-core": "axe",
       "IBM Equal Access": "IBM", "Pa11y (HTML_CodeSniffer)": "Pa11y", "Lighthouse": "Lighthouse", "Validateur Nu (W3C)": "Nu",
       "Qualys SSL Labs": "SSL Labs", "MDN HTTP Observatory": "Observatory", "Sitemap (xmllint)": "Sitemap",
       # deuxièmes sources du 12/11 (plusieurs outils de même nature partagent une colonne)
       "Relevé navigateur (Claude)": "Relevé", "Playwright (événements popup)": "Fenêtres", "Chromium page.pdf + pdftotext": "PDF imprimé",
       "Shopify meta.json": "Shopify", "Shopify JSON-LD et API Ajax": "Shopify", "HTML brut et JSON-LD": "Shopify",
       "HTML brut et flux Atom Shopify": "Shopify", "HTML brut de la page 404": "Shopify", "Shopify /policies/*.json": "Shopify",
       "HTML brut (sans JavaScript)": "HTML brut", "Lecture IA indépendante (probabiliste)": "Lecture IA", "Lecture visuelle IA des captures (probabiliste)": "Captures (IA)",
       # 13/11 : outils tiers de confiance et sources complémentaires
       "Moteur Opquast devtools": "Opquast devtools", "Sa11y": "Sa11y", "Siteimprove Alfa": "Alfa", "html-validate": "html-validate",
       "Impression PDF (cookies refusés)": "PDF imprimé", "HTML brut et CSS (sans JavaScript)": "HTML brut", "curl": "curl",
       "API panier Shopify (cart.js)": "Shopify", "API panier Shopify (shipping_rates)": "Shopify", "Page de paiement (affichée)": "Paiement",
       "Lecture IA du DOM et des captures (probabiliste)": "DOM (IA)", "axe-core et IBM (aria-hidden, tableaux)": "axe"}


CASE = {"C": ('<span class="cell p-done" title="conforme">C</span>'), "NC": ('<span class="cell p-block" title="non conforme">NC</span>'),
        "NA": ('<span class="cell p-na" title="non applicable">NA</span>')}


def bloc_recoupement(nom: str, sid: str, regles: dict, ref: dict) -> str:
    rec = LECTURE.get(nom, {}).get("recoupement", {})
    nsrc = LECTURE.get(nom, {}).get("sources_par_regle", {})
    cols = list(dict.fromkeys(ABR[c] for c in ABR if any(c in v for v in rec.values())))
    lignes = []
    for k in sorted(set(nsrc) or set(rec), key=lambda x: int(x) if x.isdigit() else 999):  # règles du baromètre seulement
        v = rec.get(k, {})
        par_col: dict = {}
        for src, x in v.items():
            col = ABR.get(src)
            if col and x in ("C", "NC", "NA"):
                prev = par_col.get(col)
                par_col[col] = "NC" if "NC" in (x, prev) else "C" if "C" in (x, prev) else "NA"
        vals = {x for x in par_col.values() if x in ("C", "NC")}
        ecart = vals == {"C", "NC"}
        n = max(len(par_col), len({ABR.get(a, a) for a in nsrc.get(k, [])}))  # sources concordantes en « non applicable » comprises
        st = regles.get(k, {}).get("statut")
        titre = ref[int(k)]["description"]["fr"] if k.isdigit() and int(k) in ref else k
        cells = "".join(f"<td>{CASE.get(par_col.get(c), '')}</td>" for c in cols)
        badge = f'<span class="cell {"p-done" if n >= 2 else "p-block"}" title="{n} source(s) indépendante(s)">{n}</span>'
        lignes.append((0 if ecart else 1 if n < 2 else 2, int(k) if k.isdigit() else 999, n,
                       f'<tr data-statut="{"EC" if ecart else "UN" if n < 2 else "OK"}"><td class="num">{e(k)}</td><td>{e(titre)}</td><td>{badge}</td>{cells}'
                       f'<td>{pastille(CODE_PASTILLE[st]) if st in CODE_PASTILLE else "-"}</td><td>{lien("écart", f"#{sid}-lecture") if ecart else "accord" if n >= 2 else "une seule source"}</td></tr>'))
    n_ec = sum(1 for l in lignes if l[0] == 0)
    n_un = sum(1 for l in lignes if l[2] < 2)
    n2 = len(lignes) - n_un
    return (f'<p class="note"><strong>{n2} règles sur {len(lignes)} ont au moins 2 sources</strong> ; {n_ec} présentent un écart entre sources (en tête du tableau, analysés dans la lecture critique) ; '
            f'{n_un} n\'ont encore qu\'une source (ou aucune). Colonne « Sources » : nombre de sources indépendantes qui ont tranché la règle. '
            'C = conforme, NC = non conforme, NA = non applicable selon la source ; case vide : la source ne mesure pas cette règle. '
            '« Lecture IA » est une source probabiliste (lecture des textes avec citation obligatoire) ; « HTML brut » relit le code envoyé par le serveur, sans JavaScript ; '
            '« Shopify » regroupe les données publiques de la boutique (meta.json, JSON-LD, politiques, page 404 brute).</p>'
            f'<div class="tbl"><table class="matrix"><thead><tr><th>N°</th><th>Règle</th><th>Sources</th>' + "".join(f"<th>{e(c)}</th>" for c in cols)
            + '<th>Statut retenu</th><th>Accord</th></tr></thead><tbody>' + "".join(l for _, _, _, l in sorted(lignes)) + '</tbody></table></div>')


def composition_site(s: dict, regles: dict) -> list[tuple]:
    """(clé, composant, ce qu'il mesure, résultat, état, lien)."""
    return [(k, n, quoi, *f(s["nom"], regles)) for k, n, _, quoi, f in COMPOSANTS]


def onglet_site(s: dict, reseau: dict) -> str:
    """Onglet d'un site : son baromètre seul (chiffres, composition, puis un accordéon par composant)."""
    import csv
    nom, sid = s["nom"], s["id"]
    regles = ETAT.get("sites", {}).get(nom, {})
    ref = {r["number"]: r for r in json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))}
    meth = {int(x["numero"]): x["methode"] for x in csv.DictReader((RACINE / "referentiel" / "repartition-regles.csv").open(encoding="utf-8"))}
    st = [v["statut"] for v in regles.values()]
    c, nc, na, nt = (st.count(x) for x in ("C", "NC", "NA", "NT"))
    taux = f"{100 * c / (c + nc):.0f} %" if c + nc else "-"
    afaire = 245 - len(regles)
    SC = scores_site(nom)
    o = [f'<section class="tab" id="{sid}" role="tabpanel" aria-labelledby="t-{sid}" hidden>',
         f'<div class="svc-head"><div class="eyebrow">Baromètre du site</div><h2>{e(nom)}</h2><p class="lede">{e(s["version"].split(" · ")[-1])}</p></div>',
         '<section class="status" aria-label="Le baromètre en chiffres">',
         f'<div class="stat now"><b>{SC["global"] if SC["global"] is not None else "-"}<small> / 100</small></b><span>score du baromètre, note {note_lettre(SC["global"])}</span></div>',
         f'<div class="stat"><b>{taux}</b><span>de conformité Opquast sur les règles tranchées</span></div>',
         f'<div class="stat"><b>{c}</b><span>règles conformes</span></div>',
         f'<div class="stat"><b>{nc}</b><span>règles non conformes</span></div>',
         f'<div class="stat"><b>{na + nt + afaire}</b><span>non applicables, non tranchées ou à faire</span></div></section>',
         coup_doeil_site(nom, regles),
         '<h3>De quoi se compose le baromètre</h3><div class="tbl"><table class="compact"><thead><tr><th>Composant</th><th>Ce qu\'il mesure</th><th>Score</th><th>Résultat sur ce site</th><th>Audit</th></tr></thead><tbody>']
    for k, n, quoi, res, cls, url in composition_site(s, regles):
        aud = lien("ouvrir l'audit", url) if url else ""
        scr = pastille_score(SC.get(k), True) if k in AUDITS_SCORES else '<small>preuve</small>' 
        o.append(f'<tr><td><a href="#{sid}-{k}" class="ancre"><strong>{e(n)}</strong></a></td><td>{e(quoi)}</td><td>{scr}</td><td>{pastille(cls, res)}</td><td>{aud or "-"}</td></tr>')
    o.append('</tbody></table></div><p class="note">Cliquez sur un composant pour ouvrir son détail. Sous chaque recommandation, « Exemple clé en main » donne le code ou le réglage à reprendre.</p>')
    corps, res = bloc_lecture(nom, sid)
    if corps:
        o.append(acc("Lecture critique : faux positifs, faux négatifs, résultats inattendus", e(res), corps, ident=f"{sid}-lecture"))
    # Opquast : les 245 règles (scripts, robot et contre-examen réunis)
    t = [f'<p class="note">Statut de chaque règle, toutes sources réunies : {lien("audit scripts sans IA", AUD["base"] + AUD["scripts"][nom])} · {lien("audit Opquast basics (robot)", AUD["base"] + AUD["basics"][nom])}.</p>'
         f'<div class="filters"><label for="fs-{sid}">Statut</label><select id="fs-{sid}" class="f-etat" data-table="te-{sid}">'
         '<option value="">Tous</option><option value="NC">Non conformes</option><option value="C">Conformes</option>'
         '<option value="NA">Non applicables</option><option value="NT">Non tranchées</option><option value="AF">À faire</option><option value="EC">Écartées</option></select>'
         f'<span class="count" id="te-{sid}-compte" aria-live="polite"></span></div>'
         f'<div class="tbl"><table class="compact" id="te-{sid}"><thead><tr><th>N°</th><th>Critère</th><th>Statut</th><th>Résultat qui tranche</th><th>Audit</th><th>Recommandation</th></tr></thead><tbody>']
    ordre = {"NC": 0, "NT": 2, "C": 3, "NA": 4}
    lignes = []
    for n in range(1, 246):
        v = regles.get(str(n))
        r = ref[n]
        theme = ", ".join(r["metadata"].get("Thématiques", []))
        if v:
            det = "<br>".join(e(x) for x in v["determinant"])
            if v["pages_nc"]:
                det += f'<br><small>Pages non conformes : {e(", ".join(v["pages_nc"]))}</small>'
            if meth.get(n) == "manuel":
                det += f'<br><small>{lien("Voir le contre-examen", f"#{sid}-contre-examen")}</small>'
            lignes.append((ordre[v["statut"]], n, f'<tr data-statut="{v["statut"]}"><td class="num">{n}</td><td>{e(r["description"]["fr"])}<br><small>{e(theme)}</small></td>'
                          f'<td>{pastille(CODE_PASTILLE[v["statut"]])}</td><td>{det}</td><td>{liens_audits(v["sources"])}</td><td>{reco(v["recommandation"], n)}</td></tr>'))
        else:
            pourquoi = (RAISON.get(n, "Règle écartée.") if meth.get(n) == "écartée" else
                        EXCLUSIONS.get("_raisons", {}).get(str(n), EXCLUSIONS.get("_raison", "")) if n in EXCLUSIONS.get(nom, []) else "Pas encore mesurée sur ce site.")
            ec = meth.get(n) == "écartée" or n in EXCLUSIONS.get(nom, [])
            lignes.append((1 if not ec else 5, n, f'<tr data-statut="{"EC" if ec else "AF"}"><td class="num">{n}</td><td>{e(r["description"]["fr"])}<br><small>{e(theme)}</small></td>'
                          f'<td>{pastille("info", "écartée") if ec else pastille("afaire", "à faire")}</td><td><small>{e(pourquoi)}</small></td><td>-</td><td></td></tr>'))
    t += [l for _, _, l in sorted(lignes)]
    t.append('</tbody></table></div>')
    o.append("".join(f'<span id="{sid}-{k}" data-ouvre="{sid}-opquast"></span>' for k in ("opquast-scripts", "opquast-basics", "ecartees")))
    o.append(acc("Opquast : les 245 règles (scripts sans IA, robot basics, contre-examen)", f"{c} conformes, {nc} non conformes, {afaire} à faire", "\n".join(t), ident=f"{sid}-opquast"))
    corps, res = bloc_contre_examen(nom)
    cp = bloc_parcours(nom)
    if corps or cp:
        o.append(acc("Contre-examen manuel et parcours réels", e(res), corps + cp, ident=f"{sid}-contre-examen"))
    # recoupement : chaque outil, règle par règle (seuls ses résultats qui croisent une règle Opquast)
    o.append(acc("Recoupement par les outils, règle par règle", "verdict de chaque outil sur les règles Opquast qu'il recoupe", bloc_recoupement(nom, sid, regles, ref), ident=f"{sid}-recoupement"))
    for k, *_ in OUTILS_RECOUP:
        o.append(f'<span id="{sid}-{k}" data-ouvre="{sid}-recoupement"></span>')
    o.append('</section>')
    return "\n".join(o)


LIBELLES_AXE = {
    "button-name": "Bouton sans nom accessible", "nested-interactive": "Éléments interactifs imbriqués",
    "link-name": "Lien sans intitulé accessible", "color-contrast": "Contraste du texte insuffisant",
    "list": "Liste mal structurée", "listitem": "Élément de liste hors d'une liste",
    "scrollable-region-focusable": "Zone défilante inaccessible au clavier", "aria-prohibited-attr": "Attribut ARIA interdit",
    "aria-hidden-focus": "Élément masqué aux lecteurs d'écran mais atteignable au clavier", "image-alt": "Image sans texte alternatif",
    "meta-viewport": "Zoom bloqué sur mobile", "label": "Champ sans étiquette", "select-name": "Liste déroulante sans nom",
    "aria-valid-attr-value": "Valeur d'attribut ARIA invalide",
}


GRAV = {"critical": "critique", "serious": "sérieuse", "moderate": "modérée", "minor": "mineure"}


def bloc_axe(a: dict) -> str:
    o = [f'<h3>Accessibilité automatique, WCAG 2.1 A et AA</h3><p class="note">axe-core 4.10.2 dans le navigateur, {a["pages_testees"]} pages testées'
         + (f', {a["pages_non_testees"]} hors périmètre (compte client hébergé par Shopify)' if a["pages_non_testees"] else '') + '.</p>',
         '<div class="tbl"><table class="compact"><thead><tr><th>Problème</th><th>Règle axe-core</th><th>Critère WCAG</th><th>Gravité</th><th>Pages</th><th>Éléments</th></tr></thead><tbody>']
    for rid, v in sorted(a["regles"].items(), key=lambda kv: (kv[1]["gravite"] != "critical", -kv[1]["pages"])):
        cls = "ko" if v["gravite"] == "critical" else "attention"
        o.append(f'<tr><td>{e(LIBELLES_AXE.get(rid, rid))}</td><td class="tool">{e(rid)}</td><td class="num">{e(", ".join(v["criteres"]))}</td>'
                 f'<td>{pastille(cls, GRAV.get(v["gravite"], v["gravite"]))}</td><td class="num">{v["pages"]}</td><td class="num">{v["elements"]}</td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)



REF_SITES = f"""
<h3>Les référentiels utilisés, et pourquoi</h3>
<div class="tbl"><table class="compact refs"><thead><tr><th>Référentiel</th><th>Ce que c'est</th><th>Pourquoi on l'utilise</th><th>Comment on le vérifie</th></tr></thead><tbody>
<tr><td><strong>Opquast « Qualité numérique » V5</strong><br><small>245 règles</small></td>
<td>Bonnes pratiques de qualité web, collaboratives et en licence ouverte, en 14 thèmes : contenus, formulaires, e-commerce, sécurité, données personnelles… Chaque règle se vérifie par oui ou non.</td>
<td>C'est le référentiel de la formation et il couvre <strong>toute la qualité d'un site</strong>, pas seulement l'accessibilité. Ses règles e-commerce (39) collent à des boutiques en ligne. Les mêmes règles sur chaque site rendent les 6 sites comparables.</td>
<td>Trois volets : 82 par nos scripts (déterministe), 65 par le robot Opquast basics d'eServices Manager (probabiliste), dont 20 contre-examinées à la main ; 128 écartées pour l'instant (voir ci-dessous).</td></tr>
<tr><td><strong>WCAG 2.1 A et AA</strong><br><small>via axe-core</small></td>
<td>Les règles internationales d'accessibilité du W3C. « A » est le minimum, « AA » le niveau attendu par la loi. axe-core (Deque, open source) vérifie automatiquement les critères mesurables.</td>
<td><strong>C'est ce que la loi demande</strong> : l'European Accessibility Act s'applique à ces sites e-commerce depuis juin 2025 et renvoie à la norme EN 301 549, donc aux WCAG 2.1 AA. Il couvre aussi des points absents d'Opquast : nom des boutons, attributs ARIA, messages d'état.</td>
<td>Automatique, dans le navigateur (<code>scripts/axe_navigateur.js</code>) : quelques secondes par page, même résultat à chaque fois, sans coût d'IA.</td></tr>
</tbody></table></div>

<h4>Qui vérifie quoi : les 245 règles Opquast</h4>
<div class="tbl"><table class="compact"><thead><tr><th>Méthode</th><th>Règles</th><th>Outil</th><th>Coût</th></tr></thead><tbody>
<tr><td><strong>Robot Opquast basics</strong> (probabiliste, facultatif)</td><td class="num">{_NB.get("IA", 0)}</td><td>eServices Manager, checklist native Opquast basics : règles qui ne relèvent que de lui</td><td>crédits IA d'eServices Manager</td></tr>
<tr><td><strong>Manuel</strong></td><td class="num">{_NB.get("manuel", 0)}</td><td>règles basics non scriptables : verdict du robot contre-examiné par {ARBITRE}</td><td>temps</td></tr>
<tr><td><strong>Réseau</strong> (déterministe)</td><td class="num">{_NB.get("réseau", 0)}</td><td><code>controles_reseau.py</code>, W3C i18n Checker, REDbot</td><td>aucun</td></tr>
<tr><td><strong>Code de la page</strong> (déterministe)</td><td class="num">{_NB.get("page", 0)}</td><td><code>controles_page.js</code> via Playwright sur les {_NB_ECRANS} écrans, axe-core</td><td>aucun</td></tr>
<tr><td><strong>Relevé navigateur</strong></td><td class="num">{_NB.get("relevé", 0)}</td><td>mesures dans la page et lecture des pages légales, tranchées par Claude avec preuve, {validation("ées")}</td><td>temps de relecture</td></tr>
<tr><td><strong>Écartées pour l'instant</strong></td><td class="num">{_NB.get("écartée", 0)}</td><td>non mesurées : jugement visuel ou parcours réel (commande, compte, formulaires)</td><td>aucun</td></tr>
</tbody></table></div>
<p class="note">Les résultats des scripts et du robot sont saisis dans eServices Manager (un audit « scripts sans IA » et un audit Opquast basics par site) et réunis règle par règle dans l'onglet <a href="#etat">État et recommandations</a> et dans l'onglet de chaque site. La méthode de chaque règle figure dans l'onglet <a href="#referentiels">Référentiels</a>.</p>

<h4>Opquast et WCAG se recoupent en partie</h4>
<div class="tbl"><table class="compact"><thead><tr><th>Sujet</th><th>Règle Opquast</th><th>Critère WCAG</th></tr></thead><tbody>
<tr><td>Alternatives des images</td><td class="num">116, 117, 118</td><td class="num">1.1.1</td></tr>
<tr><td>Langue de la page</td><td class="num">130</td><td class="num">3.1.1</td></tr>
<tr><td>Contraste du texte</td><td class="num">182</td><td class="num">1.4.3</td></tr>
<tr><td>Étiquettes des champs</td><td class="num">69</td><td class="num">1.3.1, 3.3.2</td></tr>
<tr><td>Focus visible, navigation au clavier</td><td class="num">165, 166</td><td class="num">2.4.7, 2.1.1</td></tr>
<tr><td>Nom des boutons, attributs ARIA</td><td>aucune</td><td class="num">4.1.2</td></tr>
</tbody></table></div>
<p class="note">Là où les deux se recoupent, ils se contrôlent mutuellement : s'ils disent la même chose, la mesure est plus fiable ; s'ils divergent, c'est un point à vérifier à la main.</p>

<h4>Cadres légaux suivis à travers ces règles</h4>
<ul class="plain">
<li><strong>RGPD et recommandation cookies de la CNIL</strong> : règles Opquast 16, 27, 29 (données personnelles, cookies).</li>
<li><strong>CPCE, article L34-5</strong> (prospection par e-mail) : règle 173, confirmation de l'inscription à la newsletter.</li>
<li><strong>European Accessibility Act</strong> : WCAG 2.1 AA via axe-core.</li>
</ul>

<h4>Référentiels écartés</h4>
<ul class="plain">
<li><strong>RGAA</strong> (méthode française des WCAG, 106 critères) : obligatoire seulement pour les organismes publics et les entreprises de plus de 250 M€ de chiffre d'affaires, ce qui n'est pas le cas de ces clients ; plusieurs jours d'expertise par site. axe-core en couvre la partie automatique.</li>
<li><strong>RGESN</strong> (écoconception, 79 critères) : hors calendrier ; les 32 règles Opquast étiquetées Écoconception en donnent un premier signal.</li>
</ul>
"""


def graphiques_parc(sites: list) -> str:
    noms = [x["nom"] for x in sites]
    SCS = {n: scores_site(n) for n in noms}
    ec = []
    for n in noms:
        rec = LECTURE.get(n, {}).get("recoupement", {})
        ec.append((n, sum(1 for v in rec.values() if {x for x in v.values() if x in ("C", "NC")} == {"C", "NC"}), ""))
    ec = [(n, v, f"{v} règle(s)") for n, v, _ in ec]
    return ('<div class="viz-grille">'
            + svg_barres([(n, SCS[n]["global"], f'{SCS[n]["global"]} %, note {note_lettre(SCS[n]["global"])}') for n in noms if SCS[n]["global"] is not None], 100, "Score du baromètre : conformité Opquast par site")
            + svg_empile([(n, comptes_statuts(ETAT.get("sites", {}).get(n, {}))) for n in noms], "Règles Opquast par statut")
            + svg_barres(ec, max([v for _, v, _ in ec] or [1]), "Règles où les outils se contredisent (à trancher par la lecture critique)")
            + '</div>')


def onglet_barometre_sites(reseau: dict, dates: dict) -> str:
    sites = [x for x in SERVICES if x["cat"] == "E-commerce"]
    o = ['<section class="tab" id="barometre-sites" role="tabpanel" aria-labelledby="t-barometre-sites" hidden>',
         '<div class="svc-head"><div class="eyebrow">Baromètre 1</div><h2>Baromètre des sites</h2>',
         f'<p class="lede">Un seul objectif de contrôle : la conformité des {len(sites)} sites e-commerce Shopify aux règles Opquast V5. '
         'Trois audits Opquast tranchent les règles ; les autres outils servent seulement à recouper ces règles. Une ligne par audit ou outil, une colonne par site.</p></div>',
         graphiques_parc(sites),
         '<h3>Ce qui compose le baromètre, site par site</h3>',
         '<div class="tbl"><table class="compact baro-table"><thead><tr><th>Ce qui compose le baromètre</th>'
         + "".join(f'<th><a href="#{x["id"]}">{e(x["nom"])}</a></th>' for x in sites) + '</tr></thead><tbody>']
    SCS = {x["nom"]: scores_site(x["nom"]) for x in sites}
    o.append('<tr class="synthese"><td><strong>Score du baromètre</strong><br><small>taux de conformité Opquast, toutes sources</small></td>'
             + "".join(f'<td>{pastille_score(SCS[x["nom"]]["global"])}</td>' for x in sites) + '</tr>')
    for k, lib, poids, _ in FAMILLES:
        o.append(f'<tr class="synthese"><td>{e(lib)} <small>({poids} %)</small></td>' + "".join(f'<td>{pastille_score(SCS[x["nom"]]["familles"][k], True)}</td>' for x in sites) + '</tr>')
    # ligne de synthèse
    o.append('<tr class="synthese"><td><strong>Conformité Opquast</strong><br><small>règles conformes sur règles tranchées, toutes sources</small></td>')
    for x in sites:
        st = [v["statut"] for v in ETAT.get("sites", {}).get(x["nom"], {}).values()]
        c, nc = st.count("C"), st.count("NC")
        o.append(f'<td><strong>{100 * c / (c + nc):.0f} %</strong><br><small>{c} C, {nc} NC</small></td>' if c + nc else '<td>-</td>')
    o.append('</tr>')
    for k, n, typ, quoi, f in COMPOSANTS:
        o.append(f'<tr><td><strong>{e(n)}</strong> {pastille("info", typ)}<br><small>{e(quoi)}</small></td>')
        for x in sites:
            res, cls, url = f(x["nom"], ETAT.get("sites", {}).get(x["nom"], {}))
            txt = f'<a href="{e(url)}" target="_blank" rel="noopener">{e(res)}</a>' if url else e(res)
            scr = SCS[x["nom"]].get(k)
            o.append(f'<td class="c-{cls}">' + (pastille_score(scr, True) + '<br>' if k in AUDITS_SCORES else '') + f'{txt}<br><small><a href="#{x["id"]}">détail</a></small></td>')
        o.append('</tr>')
    o.append('</tbody></table></div>'
             '<p class="note">Un résultat souligné ouvre l\'audit (eServices Manager ou service en ligne). « détail » ouvre l\'onglet du site, où chaque mesure a son accordéon.</p>'
             + bloc_methode_scores() + '</section>')
    return "\n".join(o)


def remplir_tests(s: dict, reseau: dict, axe: dict | None = None) -> None:
    tests = []
    for t in s["tests"]:
        if t[3] == "RESEAU":
            if s["reseau"] in reseau:
                b = bilan(reseau[s["reseau"]])
                txt = f'{b["conformes"]} conformes, {len(b["nc"])} non conformes ({", ".join(map(str, b["nc"])) or "aucune"})'
                if b["non_testees"]:
                    txt += f' ; non testé : {", ".join(b["non_testees"])}'
                tests.append((t[0], t[1], t[2], "attention" if b["nc"] else "ok", txt))
            else:
                tests.append((t[0], t[1], t[2], "afaire", "Passage en cours"))
        else:
            tests.append(t)
    if axe and s["nom"] in axe.get("sites", {}):
        a = axe["sites"][s["nom"]]
        tests.append(("12/11", f'Accessibilité automatique, WCAG 2.1 A et AA ({a["pages_testees"]} pages)', "axe-core 4.10.2, navigateur",
                      "attention" if a["regles_en_violation"] else "ok",
                      f'{a["regles_en_violation"]} règles en violation, dont {a["regles_critiques"]} critiques ; {a["elements_en_defaut"]} éléments en défaut'))
    s["tests"] = tests
