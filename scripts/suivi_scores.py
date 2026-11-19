"""Page de suivi, scores : taux de conformité par site et par audit, notes A à E, export des scores."""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

from suivi_commun import (  # noqa: E402, F401
    AUD,
    AXE,
    ETAT,
    EXCLUSIONS,
    FICHE,
    LECTURE,
    METH,
    NOMS_ETAT,
    OUTILS_LIGNE,
    OUTILS_PAGES,
    RACINE,
    _EMAILS,
    _JOURNAL,
    acc,
    e,
    pastille,
    validation,
)

def TAUX_NAV(nom: str) -> str:
    v = ETAT.get("sites", {}).get(nom) or ETAT.get("emails", {}).get(NOMS_ETAT.get(nom, nom))
    if not v:
        return "à faire"
    st = [x["statut"] for x in v.values()]
    c, nc = st.count("C"), st.count("NC")
    return f"{100 * c / (c + nc):.0f} %" if c + nc else "à faire"


def RESUME_SITES() -> str:
    sites = ETAT.get("sites", {})
    if not sites:
        return "contrôles en cours"
    t = []
    for v in sites.values():
        st = [x["statut"] for x in v.values()]
        c, nc = st.count("C"), st.count("NC")
        t.append(100 * c / (c + nc) if c + nc else 0)
    return f"{len(sites)} sites mesurés : {min(t):.0f} à {max(t):.0f} % de conformité"


def TAUX_SITE(nom: str) -> str:
    v = ETAT.get("sites", {}).get(nom)
    if not v:
        return pastille("afaire", "à faire")
    st = [x["statut"] for x in v.values()]
    c, nc = st.count("C"), st.count("NC")
    return pastille("attention", f"{100 * c / (c + nc):.0f} % conformes, {nc} règles non conformes")


# --- les composants du baromètre des sites, dans l'ordre -------------------------------------------------
def _pages(nom):
    return {u: p for u, p in OUTILS_PAGES.get(nom, {}).get("pages", {}).items() if not p.get("non_teste")}


def comp_scripts(nom, regles):
    sc = [v["scripts"] for v in regles.values() if v["scripts"] in ("C", "NC")]
    return (f'{sc.count("C")} conformes, {sc.count("NC")} non conformes', "ok", AUD["base"] + AUD["scripts"][nom])


def comp_basics(nom, regles):
    v = _JOURNAL.get("scores_basics_esm", {}).get(nom)  # score de l'audit robot Opquast basics, relevé dans eServices Manager
    s = f"{v:.1f}".replace(".", ",") if v is not None else "-"
    return (f"score {s} %", "ok", AUD["base"] + AUD["basics"][nom])


def comp_ce(nom, regles):
    f = FICHE.get(nom, [])
    d = [x for x in f if x.get("decision_statut")]
    if not f:
        return ("à faire", "afaire", "")
    return (f'{len(d)} / {len(f)} tranchées ({validation('ées')}), {sum(1 for x in d if x["decision_statut"] == "NC")} non conformes', "attention", AUD["base"] + AUD["contre_examen"][nom] if nom in AUD.get("contre_examen", {}) else "")


def comp_axe(nom, regles):
    a = AXE.get("sites", {}).get(nom)
    return (f'{a["regles_en_violation"]} règles en défaut (à relancer)', "attention", "") if a else ("à faire", "afaire", "")


def comp_ibm(nom, regles):
    v = [p["ibm"]["violations"] for p in _pages(nom).values() if p.get("ibm")]
    return (f'{min(v)} à {max(v)} violations par page', "ok", "") if v else ("à faire", "afaire", "")


def comp_lh(nom, regles):
    v = [p["lighthouse"] for p in _pages(nom).values() if p.get("lighthouse", {}).get("performance") is not None]
    if not v:
        return ("en cours", "afaire", "")
    return (f'performance {min(x["performance"] for x in v)} à {max(x["performance"] for x in v)}, accessibilité {min(x["accessibilite"] for x in v)} à {max(x["accessibilite"] for x in v)}', "ok" if len(v) >= 4 else "attention", "")


def comp_eco(nom, regles):
    from collections import Counter
    v = [p["ecoindex"]["note"] for p in _pages(nom).values() if p.get("ecoindex")]
    return ("notes " + ", ".join(f"{k} x {n}" for k, n in sorted(Counter(v).items())), "ok", "") if v else ("à faire", "afaire", "")


def comp_nu(nom, regles):
    v = [x["erreurs"] for x in OUTILS_LIGNE.get(nom, {}).get("nu", {}).values() if "erreurs" in x]
    t = len(OUTILS_LIGNE.get(nom, {}).get("nu", {}))
    return (f'{min(v)} à {max(v)} erreurs ({len(v)} pages sur {t})', "ok" if len(v) == t else "attention", "") if v else ("à faire", "afaire", "")


def comp_obs(nom, regles):
    o = OUTILS_LIGNE.get(nom, {}).get("observatory", {})
    return ((f'note brute {o["grade"]} ({o["score"]}/100), corrigée {o["score_corrige"]}/100' if "score_corrige" in o else f'note {o["grade"]} ({o["score"]}/100)'), "ok", o["details_url"]) if o.get("grade") else ("à faire", "afaire", "")


def comp_ssl(nom, regles):
    s = OUTILS_LIGNE.get(nom, {}).get("ssllabs", {})
    return (f'note {", ".join(s["notes"])}', "ok", s["details_url"]) if s.get("notes") else ("à faire", "afaire", "")


def comp_trac(nom, regles):
    t = OUTILS_PAGES.get(nom, {}).get("traceurs", {})
    return (f'{t["cookies_avant_consentement"]} cookies avant consentement, dont {len(t["cookies_de_mesure"])} de mesure', "ok", "") if t.get("cookies_avant_consentement") is not None else ("à faire", "afaire", "")


def comp_ecart(nom, regles):
    return (f"{sum(1 for x in METH.values() if x == 'écartée') + len(EXCLUSIONS.get(nom, []))} règles écartées", "afaire", "")


# --- scores sur 100 ---------------------------------------------------------------------------------------
NOTES_SSL = {"A+": 100, "A": 95, "A-": 90, "B": 80, "C": 70, "D": 60, "E": 50, "F": 40, "T": 0, "M": 0}


# Un seul objectif (décision du 12/11) : la conformité Opquast. Plus de familles pondérées ; les autres outils sont des
# preuves qui aident à trancher les règles Opquast, leurs chiffres sont affichés mais ne comptent pas dans le score.
FAMILLES: list = []


AUDITS_SCORES = ("opquast", "opquast-scripts", "opquast-basics", "contre-examen")


METHODE_SCORES = [
    ("Score du baromètre", "taux de conformité Opquast : règles conformes / (conformes + non conformes), toutes sources réunies après lecture critique (scripts, robot, contre-examen, outils de recoupement)"),
    ("Audit « scripts sans IA »", "même calcul sur les seules règles mesurées par nos scripts"),
    ("Audit « Opquast basics » (robot)", "score affiché par eServices Manager"),
    ("Contre-examen et parcours", "même calcul sur les règles tranchées dans le navigateur"),
    ("Autres outils (axe-core, IBM, Pa11y, Lighthouse, Nu, W3C i18n, REDbot, SSL Labs, Observatory, sitemap)", "pas de score propre : ils servent de preuves pour trancher les règles Opquast qu'ils recoupent, et à repérer les faux positifs et faux négatifs"),
    ("Contexte (note EcoIndex, score de performance Lighthouse, traceurs avant consentement)", "affiché pour information, hors score : aucune règle Opquast mesurée ne leur correspond"),
]


GRADES = [(90, "A"), (80, "B"), (65, "C"), (50, "D"), (0, "E")]


def note_lettre(s):
    return next(l for seuil, l in GRADES if s >= seuil) if s is not None else "-"


def _taux(sts):
    c, nc = sts.count("C"), sts.count("NC")
    return round(100 * c / (c + nc)) if c + nc else None


def scores_site(nom: str) -> dict:
    regles = ETAT.get("sites", {}).get(nom, {})
    pages = _pages(nom)
    sc = {}
    sc["opquast"] = _taux([v["statut"] for v in regles.values()])
    sc["opquast-scripts"] = _taux([v["scripts"] for v in regles.values() if v["scripts"]])
    v = _JOURNAL.get("scores_basics_esm", {}).get(nom)
    sc["opquast-basics"] = round(v) if v is not None else None
    sc["contre-examen"] = _taux([x.get("decision_statut") for x in FICHE.get(nom, []) if x.get("decision_statut")])
    a = AXE.get("sites", {}).get(nom)
    if a:
        v = [p["regles_respectees"] / (p["regles_respectees"] + len(p["violations"])) for p in a["pages"] if p.get("teste")]
        sc["axe"] = round(100 * sum(v) / len(v)) if v else None
    ib = [p["ibm"]["regles"] for p in pages.values() if p.get("ibm")]
    sc["ibm"] = round(sum(max(0, 100 - 5 * x) for x in ib) / len(ib)) if ib else None
    lh = [p["lighthouse"] for p in pages.values() if p.get("lighthouse", {}).get("performance") is not None]
    sc["lighthouse"] = round(sum((x["performance"] + x["accessibilite"] + x["bonnes_pratiques"] + x["seo"]) / 4 for x in lh) / len(lh)) if lh else None
    eco = [p["ecoindex"]["score"] for p in pages.values() if p.get("ecoindex")]
    sc["ecoindex"] = round(sum(eco) / len(eco)) if eco else None
    nu = [x["erreurs"] for x in OUTILS_LIGNE.get(nom, {}).get("nu", {}).values() if "erreurs" in x]
    sc["nu"] = round(100 * sum(1 for x in nu if x == 0) / len(nu)) if nu else None
    s = OUTILS_LIGNE.get(nom, {}).get("ssllabs", {})
    sc["ssllabs"] = min(NOTES_SSL.get(n, 0) for n in s["notes"]) if s.get("notes") else None
    t = OUTILS_PAGES.get(nom, {}).get("traceurs", {})
    sc["traceurs"] = max(0, 100 - 25 * len(t["cookies_de_mesure"])) if t.get("cookies_de_mesure") is not None else None
    fam = {}
    for k, lib, poids, comps in FAMILLES:
        v = [sc[c] for c in comps if sc.get(c) is not None]
        fam[k] = round(sum(v) / len(v)) if v else None
    sc["familles"] = fam
    sc["global"] = sc["opquast"]
    return sc


def score_email(compte: str) -> dict:
    crits = ETAT.get("emails", {}).get(compte, {})
    s = _taux([v["statut"] for v in crits.values()])
    return {"checklist": s, "global": s}


def pastille_score(s, petit=False) -> str:
    if s is None:
        return pastille("afaire", "à faire")
    cls = "ok" if s >= 80 else "attention" if s >= 50 else "non-conforme"
    return pastille(cls, f"{s} / 100" + ("" if petit else f" ({note_lettre(s)})"))


def bloc_methode_scores() -> str:
    lignes = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td></tr>" for a, b in METHODE_SCORES)
    return acc("Comment le score est calculé", "un seul objectif : la conformité Opquast",
               '<p class="note">Le baromètre a un seul objectif de contrôle : la conformité des sites aux règles Opquast V5. '
               'Le score est donc le taux de conformité Opquast. Tous les autres outils servent à trancher ces règles et à repérer '
               'les faux positifs et faux négatifs ; leurs chiffres sont affichés, sans entrer dans le score. '
               'Note : A dès 90, B dès 80, C dès 65, D dès 50, E en dessous.</p>'
               f'<div class="tbl"><table class="compact"><thead><tr><th>Élément</th><th>Calcul</th></tr></thead><tbody>{lignes}</tbody></table></div>')


def exporter_scores(sites: list) -> None:
    import csv
    d = RACINE / "resultats" / f"scores-{date.today():%Y-%m-%d}"
    d.mkdir(parents=True, exist_ok=True)
    tout = {n: scores_site(n) for n in sites}
    if _EMAILS.get("compte"):
        tout[_EMAILS["compte"]] = score_email(_EMAILS["compte"])
    (d / "scores.json").write_text(json.dumps(tout, ensure_ascii=False, indent=1), encoding="utf-8")
    with (d / "scores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["service", "audit", "score_sur_100", "note"])
        for n, sc in tout.items():
            for k, v in sc.items():
                if k not in AUDITS_SCORES + ("global", "checklist"):
                    continue
                else:
                    w.writerow([n, k, "" if v is None else v, note_lettre(v)])


OUTILS_RECOUP = [  # (clé, source dans la lecture critique, nom affiché, ce qu'il recoupe)
    ("axe", "axe-core", "axe-core", "accessibilité : 69, 118, 136, 182, 193"),
    ("ibm", "IBM Equal Access", "IBM Equal Access", "accessibilité : 69, 118, 136, 182, 186, 236"),
    ("pa11y", "Pa11y (HTML_CodeSniffer)", "Pa11y (HTML_CodeSniffer)", "accessibilité : 69, 117, 118, 136, 182, 236"),
    ("lighthouse", "Lighthouse", "Lighthouse (audits)", "3, 69, 118, 119, 136, 182, 193, 197, 226, 227, 229, 230"),
    ("nu", "Validateur Nu (W3C)", "Validateur Nu (W3C)", "236 (identifiants en double)"),
    ("i18n", "W3C i18n Checker", "W3C i18n Checker", "130, 228, 232, 233"),
    ("redbot", "REDbot", "REDbot", "en-têtes HTTP : 224 à 231"),
    ("ssllabs", "Qualys SSL Labs", "Qualys SSL Labs", "197, 198"),
    ("observatory", "MDN HTTP Observatory", "MDN HTTP Observatory", "199, 211, 212"),
    ("sitemap", "Sitemap (xmllint)", "Sitemap (xmllint)", "220"),
]


def comp_outil(src):
    def f(nom, regles):
        rec = LECTURE.get(nom, {}).get("recoupement", {})
        n = sum(1 for v in rec.values() if v.get(src) in ("C", "NC"))
        if not n:
            return ("à faire", "afaire", "")
        ec = sum(1 for k, v in rec.items() if v.get(src) in ("C", "NC") and {x for x in v.values() if x in ("C", "NC")} == {"C", "NC"})
        return (f"{n} règle(s) recoupée(s), {ec} écart(s) avec une autre source", "ok", "")
    return f
