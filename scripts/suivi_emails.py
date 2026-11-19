"""Page de suivi, volet e-mails (facultatif) : affiché seulement si des comptes e-mail et leur checklist existent (AD-4)."""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

from suivi_commun import (  # noqa: E402, F401
    CHECKLIST_EMAIL,
    CODE_PASTILLE,
    DECISION_PASTILLE,
    ECRANS_EMAIL,
    ETAT,
    LECTURE,
    NOMS_ETAT,
    RACINE,
    SERVICES,
    TYPE_PASTILLE,
    _JOURNAL,
    _MAILS_ACTIFS,
    acc,
    e,
    lien,
    pastille,
    reco,
)

from suivi_scores import (  # noqa: E402, F401
    note_lettre,
)

def bloc_etat_email(s: dict) -> str:
    compte = NOMS_ETAT.get(s["nom"], s["nom"])
    crits = ETAT.get("emails", {}).get(compte)
    if not crits:
        return ""
    sid = s["id"]
    st = [v["statut"] for v in crits.values()]
    src = next(iter(crits.values()))["source"]
    o = ['<h3>Les 41 critères, écran par écran, et recommandations</h3>',
         f'<p class="note">{st.count("NC")} critères non conformes sur au moins un écran, {st.count("C")} conformes, {st.count("NA")} non applicables, '
         f'{st.count("NT") + st.count("I")} non tranchés (parcours réels, captures en mode sombre). Évaluation par script et par IA (Claude), Klaviyo en lecture seule. '
         f'Audit : <a href="{e(src["url"])}" target="_blank" rel="noopener">{e(src["nom"])}</a>. Survolez une pastille pour voir le résultat de l\'écran.</p>',
         f'<div class="filters"><label for="fs-{sid}">Statut</label><select id="fs-{sid}" class="f-etat" data-table="te-{sid}">'
         '<option value="">Tous</option><option value="NC" selected>Non conformes</option><option value="C">Conformes</option>'
         '<option value="NA">Non applicables</option><option value="NT">Non tranchés</option></select>'
         f'<span class="count" id="te-{sid}-compte" aria-live="polite"></span></div>',
         f'<div class="tbl"><table class="compact" id="te-{sid}"><thead><tr><th>Critère</th><th>Intitulé</th>'
         + "".join(f'<th>{e(l)}</th>' for _, l in ECRANS_EMAIL) + '<th>Résultat qui tranche</th><th>Recommandation</th></tr></thead><tbody>']
    for k, v in sorted(crits.items()):
        stf = "NT" if v["statut"] == "I" else v["statut"]
        cells = "".join(f'<td title="{e(v["ecrans"].get(c, ["", ""])[1])}">{pastille(CODE_PASTILLE.get(v["ecrans"].get(c, ["NT"])[0], "non-testé"))}</td>' for c, _ in ECRANS_EMAIL)
        cle = next((c for c, val in v["ecrans"].items() if val[0] == v["statut"]), None)
        det = (dict(ECRANS_EMAIL).get(cle, "") + " : " + v["ecrans"][cle][1]) if cle else ""
        o.append(f'<tr data-statut="{stf}"><td class="num">{e(k)}</td><td>{e(v["titre"])}<br><small>{e(v["theme"])}</small></td>{cells}<td>{e(det)}</td><td>{e(v["recommandation"])}</td></tr>')
    o.append('</tbody></table></div>')
    return "\n".join(o)


def RESUME_MAILS() -> str:
    m = ETAT.get("emails", {})
    if not m:
        return "0 critère évalué pour l'instant"
    v = next(iter(m.values()))
    st = [x["statut"] for x in v.values()]
    modele = _JOURNAL.get("resume_emails") or "{compte} : {nc} critères non conformes sur 41"
    return modele.format(compte=next(iter(m)), nc=st.count('NC'))


def CRIT_COMPTE(nom: str, total: int) -> str:
    v = ETAT.get("emails", {}).get(NOMS_ETAT.get(nom, nom))
    if not v:
        return pastille("afaire", f"0 sur {total}")
    st = [x["statut"] for x in v.values()]
    return pastille("attention", f"{total - st.count('NT') - st.count('I')} sur {total} tranchés, {st.count('NC')} non conformes")


def SOMBRE_COMPTE(nom: str) -> str:
    v = ETAT.get("emails", {}).get(NOMS_ETAT.get(nom, nom))
    if not v:
        return pastille("afaire", "à vérifier")
    return pastille("ko", "non prévu") if any(v.get(k, {}).get("statut") == "NC" for k in ("EM35", "EM36", "EM37")) else pastille("ok", "prévu")


def THEME_COMPTE(nom: str, theme: str) -> str:
    v = ETAT.get("emails", {}).get(NOMS_ETAT.get(nom, nom))
    if not v:
        return pastille("afaire", "à évaluer")
    st = [x["statut"] for x in v.values() if x["theme"] == theme]
    nc = st.count("NC")
    return pastille("ko" if nc else "ok", f"{nc} non conforme(s) sur {len(st)}" if nc else f"{st.count('C')} conformes, aucun non conforme")


def onglet_compte_email(s: dict) -> str:
    import csv
    sid = s["id"]
    compte = NOMS_ETAT.get(s["nom"], s["nom"])
    crits = ETAT.get("emails", {}).get(compte)
    aud = json.loads((RACINE / "referentiel" / "audits-esm.json").read_text(encoding="utf-8"))
    o = [f'<section class="tab" id="{sid}" role="tabpanel" aria-labelledby="t-{sid}" hidden>',
         f'<div class="svc-head"><div class="eyebrow">Baromètre des e-mails</div><h2>{e(s["nom"])}</h2><p class="lede">{e(s["desc"])}</p></div>']
    if crits:
        st = [v["statut"] for v in crits.values()]
        c, nc = st.count("C"), st.count("NC")
        o += ['<section class="status">',
              f'<div class="stat now"><b>{round(100 * c / (c + nc))}<small> / 100</small></b><span>score du baromètre e-mail, note {note_lettre(round(100 * c / (c + nc)))} (critères conformes / critères tranchés)</span></div>',
              f'<div class="stat"><b>{c}</b><span>critères conformes partout</span></div>',
              f'<div class="stat"><b>{nc}</b><span>critères non conformes sur au moins un écran</span></div>',
              f'<div class="stat"><b>{st.count("NA") + st.count("NT") + st.count("I")}</b><span>non applicables ou non tranchés</span></div></section>']
    url = aud["base"] + aud["email"][compte] if compte in aud["email"] else ""
    comp = [(aud["noms"]["email"].format(site=compte), "Script sur le HTML des templates + jugement IA (Claude) : 41 critères sur 6 écrans",
             ("ok", "fait le 12/11") if crits else ("afaire", "à faire"), url),
            ("Tests de parcours à la main", "Désinscription en un clic, clavier, lecteur d'écran, captures en mode sombre (Gmail, Outlook, Apple Mail)", ("afaire", "à faire"), "")]
    if not crits:
        comp.insert(0, ("Accès au compte Klaviyo", "Connecter le compte au connecteur Klaviyo (lecture seule)", ("afaire", "à faire"), ""))
    o.append('<h3>De quoi se compose le baromètre</h3><div class="tbl"><table class="compact"><thead><tr><th>Audit</th><th>Ce qu\'il mesure</th><th>État</th><th>eServices Manager</th></tr></thead><tbody>')
    for titre, quoi, (cls, lib), u in comp:
        o.append(f'<tr><td><strong>{e(titre)}</strong></td><td>{e(quoi)}</td><td>{pastille(cls, lib)}</td><td>{(f"<a href=\"{e(u)}\" target=\"_blank\" rel=\"noopener\">ouvrir l&#x27;audit</a>") if u else "-"}</td></tr>')
    o.append('</tbody></table></div>')
    liste = list(csv.DictReader((RACINE / "referentiel" / "checklist-email.csv").open(encoding="utf-8")))
    o.append('<details class="acc"><summary><span class="acc-t">Les 41 critères de la checklist e-mail</span><span class="acc-r">statut par écran, résultat et recommandation</span></summary><div class="acc-body">'
             f'<div class="filters"><label for="fs-{sid}">Statut</label><select id="fs-{sid}" class="f-etat" data-table="te-{sid}">'
             '<option value="">Tous</option><option value="NC">Non conformes</option><option value="C">Conformes</option>'
             '<option value="NA">Non applicables</option><option value="NT">Non tranchés</option><option value="AF">À faire</option><option value="EC">Écartées</option></select>'
             f'<span class="count" id="te-{sid}-compte" aria-live="polite"></span></div>'
             f'<div class="tbl"><table class="compact" id="te-{sid}"><thead><tr><th>Critère</th><th>Intitulé</th>'
             + "".join(f'<th>{e(l)}</th>' for _, l in ECRANS_EMAIL) + '<th>Résultat qui tranche</th><th>Recommandation</th></tr></thead><tbody>')
    ordre = {"NC": 0, "I": 1, "NT": 1, "C": 2, "NA": 3}
    rows = []
    for cr in liste:
        k = cr["id"]
        v = (crits or {}).get(k)
        if not v:
            rows.append((1, k, f'<tr data-statut="AF"><td class="num">{e(k)}</td><td>{e(cr["critere"])}<br><small>{e(cr["theme"])}</small></td>'
                        + "".join(f'<td>{pastille("afaire", "à faire")}</td>' for _ in ECRANS_EMAIL) + '<td><small>Pas encore évalué.</small></td><td></td></tr>'))
            continue
        stf = "NT" if v["statut"] == "I" else v["statut"]
        cells = "".join(f'<td title="{e(v["ecrans"].get(c, ["", ""])[1])}">{pastille(CODE_PASTILLE.get(v["ecrans"].get(c, ["NT"])[0], "non-testé"))}</td>' for c, _ in ECRANS_EMAIL)
        cle = next((c for c, val in v["ecrans"].items() if val[0] == v["statut"]), None)
        det = (dict(ECRANS_EMAIL).get(cle, "") + " : " + v["ecrans"][cle][1]) if cle else ""
        lien = f'<br><small><a href="{e(v["source"]["url"])}" target="_blank" rel="noopener">{e(v["source"]["nom"])}</a></small>'
        rows.append((ordre[v["statut"]], k, f'<tr data-statut="{stf}"><td class="num">{e(k)}</td><td>{e(v["titre"])}<br><small>{e(v["theme"])}</small></td>{cells}<td>{e(det)}{lien}</td><td>{reco(v["recommandation"], k)}</td></tr>'))
    o += [r for _, _, r in sorted(rows)]
    o.append('</tbody></table></div></div></details>')
    lec = LECTURE.get("_emails", {}).get(compte)
    if lec and lec["ecarts"]:
        grp = {}
        for x in lec["ecarts"]:
            g = grp.setdefault((x["regle"], x["type"]), {**x, "ecrans": []})
            g["ecrans"].append(re.sub(r"^(Sur )?[A-Z0-9]+-EM-", "", x["constat"].split(" :")[0]).replace("Sur ", "").lower())
        cartes = []
        for (crit, typ), x in grp.items():
            cls, lib = TYPE_PASTILLE.get(typ, ("info", typ))
            base = "<br>".join(f'{e(a_)} : ' + (pastille(DECISION_PASTILLE[v]) if v in DECISION_PASTILLE else e(v)) for a_, v in x["base"])
            cartes.append(f'<div class="carte">{pastille(cls, lib)}<h4>{e(crit)} : {e(x["titre"])}</h4>'
                          f'<p><strong>Écrans.</strong> {e(", ".join(x["ecrans"]))}</p><p><strong>Statut de départ.</strong> {base}</p>'
                          f'<p><strong>Constat.</strong> {e(x["constat"].split(" : ", 1)[-1])}</p><p><strong>Pourquoi.</strong> {e(x["pourquoi"])}</p>'
                          f'<p><strong>Que faire.</strong> {reco(x["recommandation"], crit)}</p><p><strong>Statut à retenir.</strong> {pastille(DECISION_PASTILLE.get(x["statut"], "info"), x["statut_lib"])}</p></div>')
        n_rec = sum(len(v) for v in lec["recoupement"].values())
        o.append(acc("Lecture critique : recoupement par axe-core et checkdmarc", f"{n_rec} résultats recoupés, {len(grp)} écart(s)",
                     '<p class="note">Seuls les résultats d\'outils qui croisent un critère de la checklist sont gardés : axe-core sur le HTML des e-mails '
                     '(EM01, EM02, EM03, EM04, EM06, EM08) et checkdmarc sur le DNS (EM25).</p><div class="trois">' + "".join(cartes) + '</div>'))
    o.append('</section>')
    return "\n".join(o)


REF_EMAILS = """
<h3>Le référentiel utilisé, et pourquoi</h3>
<div class="tbl"><table class="compact refs"><thead><tr><th>Référentiel</th><th>Ce que c'est</th><th>Pourquoi on l'utilise</th><th>Comment on le vérifie</th></tr></thead><tbody>
<tr><td><strong>Checklist e-mail</strong><br><small>41 critères, version 2</small></td>
<td>Critères propres aux e-mails et aux formulaires d'inscription, en 6 thèmes : accessibilité, contenu, conformité, délivrabilité, formulaires, mode sombre. 26 critères sont reliés à une règle Opquast.</td>
<td><strong>Opquast est fait pour le web</strong> : plus de la moitié de ses règles n'a pas de sens pour un e-mail (sitemap, robots.txt, page 404, navigation…), et il ne parle ni de texte de prévisualisation, ni de désinscription en un clic, ni d'authentification du domaine d'envoi, ni de mode sombre.</td>
<td>Script sur le HTML des templates lus par le connecteur Klaviyo (lecture seule) et DNS du domaine d'envoi, puis jugement IA (Claude) ; parcours réels à la main. Résultats importés dans eServices Manager.</td></tr>
</tbody></table></div>

<h4>D'où viennent les 41 critères</h4>
<div class="tbl"><table class="compact"><thead><tr><th>Source</th><th>Critères</th><th>Pourquoi cette source</th></tr></thead><tbody>
<tr><td><strong>W3C, WCAG 2.1 et 2.2</strong></td><td>Accessibilité (EM01 à EM12)</td><td>Un e-mail est du HTML : les mêmes règles d'accessibilité s'appliquent (alternatives, contraste, langue, intitulés de liens).</td></tr>
<tr><td><strong>Aide Klaviyo</strong> (e-mails et formulaires accessibles, délivrabilité)</td><td>Contenu, formulaires, délivrabilité</td><td>L'outil d'e-mailing du parc : ses recommandations et ses réglages (contour de focus, alertes de l'éditeur, domaine d'envoi).</td></tr>
<tr><td><strong>CNIL et CPCE article L34-5</strong></td><td>Conformité (EM18 à EM24)</td><td>La loi française de la prospection par e-mail : consentement préalable, désinscription simple, identité de l'annonceur.</td></tr>
<tr><td><strong>Exigences de Gmail et Yahoo</strong> (2024)</td><td>Délivrabilité (EM25 à EM29)</td><td>Sans SPF, DKIM, DMARC et désinscription en un clic, les e-mails n'arrivent plus en boîte de réception chez ces fournisseurs.</td></tr>
<tr><td><strong>Can I Email</strong> (open source, licence MIT) et guides Litmus</td><td>Mode sombre (EM35 à EM41)</td><td>Tableaux de compatibilité client par client : Gmail et Yahoo ignorent les styles prévus pour le mode sombre, Outlook Windows inverse tout, Apple Mail les respecte.</td></tr>
</tbody></table></div>
<p class="note">Les seuils de taux de plaintes (0,3 % et 0,1 %) viennent de synthèses tierces et du blog Klaviyo : à revérifier dans la documentation de Google avant de les présenter comme des obligations. Liste complète : onglet <a href="#referentiels">Référentiels</a>.</p>
"""


def onglet_barometre_emails() -> str:
    import csv
    mails = [x for x in SERVICES if x["cat"] == "CRM"] if _MAILS_ACTIFS else []
    crit = list(csv.DictReader((RACINE / "referentiel" / "checklist-email.csv").open(encoding="utf-8")))
    themes = {}
    for c in crit:
        themes.setdefault(c["theme"], []).append(c["id"])
    o = ['<section class="tab" id="barometre-emails" role="tabpanel" aria-labelledby="t-barometre-emails" hidden>',
         '<div class="svc-head"><div class="eyebrow">Baromètre 2</div><h2>Baromètre des e-mails</h2>',
         '<p class="lede">2 comptes Klaviyo, 6 écrans chacun (popup, pied de page, bienvenue, panier abandonné, post-achat, campagne). '
         'Référentiel : ' + CHECKLIST_EMAIL + ', 41 critères. Klaviyo en lecture seule.</p></div>',
         REF_EMAILS,
         '<h3>Où en est chaque compte</h3><div class="tbl"><table><thead><tr><th>Compte</th><th>Accès</th>'
         '<th>Critères évalués</th><th>Mode sombre</th><th>Écrans</th></tr></thead><tbody>']
    for x in mails:
        acces = x["tests"][0]
        o.append(f'<tr><td><a href="#{x["id"]}"><strong>{e(x["nom"])}</strong></a></td>'
                 f'<td>{pastille(acces[3], "lecture OK" if acces[3] == "ok" else "à ouvrir")}</td>'
                 f'<td>{CRIT_COMPTE(x["nom"], len(crit))}</td><td>{SOMBRE_COMPTE(x["nom"])}</td>'
                 f'<td class="num">{len(x["ecrans"])}</td></tr>')
    o.append('</tbody></table></div>')
    o.append('<h3>Les critères, par thème</h3><div class="tbl"><table class="compact"><thead><tr><th>Thème</th><th>Critères</th>'
             + "".join(f'<th>{e(x["nom"])}</th>' for x in mails) + '</tr></thead><tbody>')
    evalues = {x["nom"] for x in mails if ETAT.get("emails", {}).get(NOMS_ETAT.get(x["nom"], x["nom"]))}
    for th, ids in themes.items():
        o.append(f'<tr><td><strong>{e(th)}</strong></td><td class="num">{len(ids)} ({ids[0]} à {ids[-1]})</td>'
                 + "".join(f'<td>{THEME_COMPTE(x["nom"], th)}</td>' if x["nom"] in evalues else f'<td>{pastille("info", "accès à ouvrir")}</td>' for x in mails) + '</tr>')
    o.append('</tbody></table></div>')
    o.append('<h3>Reste à faire sur ce baromètre</h3><ul class="items">')
    for t in _JOURNAL.get("a_faire_emails", []):
        o.append(f'<li><span class="mark todo">→</span><p>{e(t)}</p></li>')
    o.append('</ul><p class="note">Liste complète des 41 critères et de leurs sources : onglet <a href="#referentiels">Référentiels</a>.</p></section>')
    return "\n".join(o)
