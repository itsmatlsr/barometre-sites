"""Page de suivi, couche commune : journal du parc (config/suivi.json), état partagé rempli par les charger_*, outils HTML et SVG.
Règle : ces dictionnaires sont mis à jour, jamais réaffectés (ARCHITECTURE-SPINE AD-2)."""

from __future__ import annotations

import html
import json
from datetime import date
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


PAGE = RACINE / "suivi-barometre.html"


RESEAU_DIR = RACINE / "resultats"


# Journal propre au parc (services, tests d'accès datés, fait / à faire, liens) : config/suivi.json, facultatif.
# Sans lui, la page part des sites déclarés dans scripts/ecrans_en_ligne.csv et config/parc.json.
import sys as _sys  # noqa: E402


_sys.path.insert(0, str(Path(__file__).resolve().parent))


from parc import SITES as _PARC, ecrans as _ecrans, ARBITRE, SOURCE_CONTRE_EXAMEN, validation  # noqa: E402, F401


def _journal_par_defaut() -> dict:
    services = []
    for s in _PARC:
        services.append({
            "id": s["id"], "nom": s["nom"], "cat": "E-commerce", "reseau": s["nom"],
            "desc": s["description"] or f"Site {s['domaine']}" + (" (Shopify)" if s["plateforme"] == "shopify" else ""),
            "version": f"Production · {s['accueil']}", "regles": "Opquast V5, 245 règles",
            "ecrans": [(e["gabarit"], e["url"]) for e in _ecrans(s["nom"])], "tests": [], "afaire": []})
    return {"services": services, "fait": [], "a_faire": [], "liens": [], "ecrans_email": [], "noms_etat": {}}


_FICHIER_JOURNAL = RACINE / "config" / "suivi.json"


_JOURNAL = {**_journal_par_defaut(), **(json.loads(_FICHIER_JOURNAL.read_text(encoding="utf-8")) if _FICHIER_JOURNAL.exists() else {})}


# un site du parc absent du journal (ajouté depuis) garde son onglet et son score, avec les valeurs par défaut
_noms_journal = {x["nom"] for x in _JOURNAL["services"]}


_JOURNAL["services"] = _JOURNAL["services"] + [x for x in _journal_par_defaut()["services"] if x["nom"] not in _noms_journal]


# baromètre e-mails : seulement si des comptes e-mail (cat « CRM ») sont suivis et que leur checklist est là
_MAILS_ACTIFS = any(x["cat"] == "CRM" for x in _JOURNAL["services"]) and (RACINE / "referentiel" / "checklist-email.csv").exists()


from parc import EMAILS as _EMAILS  # noqa: E402
from parc import CFG as _CFG  # noqa: E402
# Avec eServices Manager, ESM est le tableau de bord du client et de sa direction ; la page garde le développement et l'expert
AVEC_ESM: bool = bool(_CFG.get("eservices_manager"))


CHECKLIST_EMAIL = _EMAILS.get("checklist") or "checklist e-mail"


CHECKLIST_EMAIL_MAJ = CHECKLIST_EMAIL[:1].upper() + CHECKLIST_EMAIL[1:]


# Statut -> (classe de pastille, libellé court)
PASTILLE = {
    "conforme": ("p-done", "conforme"), "non-conforme": ("p-block", "non conforme"),
    "non-applicable": ("p-na", "non applicable"), "non-testé": ("p-na", "non testé"),
    "indéterminé": ("p-todo", "indéterminé"), "ok": ("p-done", "OK"), "ko": ("p-block", "échec"),
    "attention": ("p-todo", "à surveiller"), "afaire": ("p-todo", "à faire"), "info": ("p-na", "info"),
}


# Tests d'accès et de faisabilité, par service. (date, test, outil, statut, résultat)
SERVICES = _JOURNAL['services']


def e(t: str) -> str:
    return html.escape(t, quote=True)


def pastille(statut: str, libelle: str | None = None) -> str:
    cls, txt = PASTILLE.get(statut, ("p-na", statut))
    return f'<span class="pill {cls}">{e(libelle or txt)}</span>'


FAIT = _JOURNAL['fait']


A_FAIRE = _JOURNAL['a_faire']


LIENS = _JOURNAL['liens']


CODE_PASTILLE = {"C": "conforme", "NC": "non-conforme", "NA": "non-applicable", "NT": "non-testé", "I": "indéterminé"}


ECRANS_EMAIL = _JOURNAL['ecrans_email']


RECO_GEN = {x["code"]: x["recommandation"] for x in __import__("csv").DictReader((RACINE / "referentiel" / "recommandations.csv").open(encoding="utf-8"))} if (RACINE / "referentiel" / "recommandations.csv").exists() else {}


def charger_etat() -> dict:
    f = sorted(RACINE.glob("resultats/etat-*/etat.json"))
    return json.loads(f[-1].read_text(encoding="utf-8")) if f else {}


ETAT: dict = {}


NOMS_ETAT = _JOURNAL['noms_etat']


def liens_audits(sources: list) -> str:
    return "<br>".join(f'{lien(x["nom"], x["url"])} <small>({e({"C": "conforme", "NC": "non conforme", "NA": "non applicable", "NT": "non testé"}.get(x["statut"], x["statut"]))})</small>' for x in sources)


def dernier_json(motif: str) -> dict:
    l = sorted(RACINE.glob(motif))
    return json.loads(l[-1].read_text(encoding="utf-8")) if l else {}


EXEMPLES: dict = {}


LECTURE: dict = {}


FICHE: dict = {}


OUTILS_PAGES: dict = {}


OUTILS_LIGNE: dict = {}


PARCOURS_RES: dict = {}


RELEVE: dict = {}


def charger_annexes() -> None:
    EXEMPLES.update(json.loads((RACINE / "referentiel" / "exemples.json").read_text(encoding="utf-8")))
    LECTURE.update(dernier_json("resultats/lecture-critique-*/lecture.json"))
    FICHE.update(dernier_json("resultats/contre-examen-*/fiche.json"))
    OUTILS_PAGES.update(dernier_json("resultats/outils-*/pages.json"))
    OUTILS_LIGNE.update(dernier_json("resultats/outils-*/en_ligne.json"))
    PARCOURS_RES.update(dernier_json("resultats/parcours-*/parcours.json"))
    RELEVE.update(dernier_json("resultats/releve-*/decisions.json"))
    fa = RACINE / "referentiel" / "audits-esm.json"
    for k, v in (json.loads(fa.read_text(encoding="utf-8")) if fa.exists() else {}).items():
        AUD[k] = _Noms(v) if k == "noms" else _ParSite(v) if isinstance(v, dict) else v
    AUD.setdefault("base", "")
    AUD.setdefault("noms", _Noms())
    import csv
    recos = {x["code"]: x["recommandation"] for x in csv.DictReader((RACINE / "referentiel" / "recommandations.csv").open(encoding="utf-8"))}
    RECOS.update(recos)
    for x in csv.DictReader((RACINE / "referentiel" / "repartition-regles.csv").open(encoding="utf-8")):
        METH[int(x["numero"])] = x["methode"]; RAISON[int(x["numero"])] = x["raison"]
    EXCLUSIONS.update(json.loads((RACINE / "referentiel" / "exclusions-sites.json").read_text(encoding="utf-8")))
    # règles retirées : on ne garde pas le verdict du robot, elles ne sont pas testées
    for nom, regles in ETAT.get("sites", {}).items():
        for n in [k for k in regles if METH.get(int(k)) == "écartée" and k != "33" or int(k) in EXCLUSIONS.get(nom, [])]:
            if METH.get(int(n)) == "écartée" and "Retirée le 12/11" not in RAISON.get(int(n), ""):
                continue
            del regles[n]
    ref = {str(r["number"]): r for r in json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))}
    for nom, lignes in FICHE.items():
        regles = ETAT.get("sites", {}).get(nom, {})
        for x in lignes:
            r = regles.get(str(x["regle"]))
            d = x.get("decision_statut")
            if not r:
                continue
            ce = {"nom": AUD["noms"]["contre_examen"].format(site=nom), "url": AUD["base"] + AUD["contre_examen"][nom], "statut": d or "NT"} if nom in AUD.get("contre_examen", {}) else None
            if ce:
                r["sources"].append(ce)
            if d:
                r["statut"] = d
                r["determinant"].insert(0, f"Contre-examen (tranché par Claude, {validation()}) : " + x["decision_motif"])
                r["recommandation"] = (f"Sur {nom} : " + recos[str(x["regle"])]) if d == "NC" and str(x["regle"]) in recos else ""
            else:
                r["determinant"].insert(0, "Contre-examen : " + x["decision_motif"])
    # règles jusqu'ici écartées, tranchées par le relevé navigateur (mesure ou lecture des pages légales)
    for nom, dec in RELEVE.items():
        regles = ETAT.get("sites", {}).get(nom)
        if regles is None:
            continue
        for k, (st, preuve, nature) in dec.items():
            if k in regles or int(k) in EXCLUSIONS.get(nom, []) or "Retirée le 12/11" in RAISON.get(int(k), ""):
                continue
            regles[k] = {"titre": ref[k]["description"]["fr"], "theme": ", ".join(ref[k]["metadata"].get("Thématiques", [])), "methode": "relevé",
                         "statut": st, "scripts": None, "robot": None, "pages_nc": [],
                         "determinant": [f"Relevé navigateur, {'mesure' if nature == 'mesure' else 'lecture des pages légales et d’aide'} (tranché par Claude, à valider) : {preuve}"],
                         "sources": [], "recommandation": (f"Sur {nom} : " + RECOS[k]) if st == "NC" and k in RECOS else ""}
    # la lecture critique tranche les écarts entre audits : le baromètre reprend le statut retenu
    for nom, l in LECTURE.items():
        if nom.startswith("_"):
            continue
        regles = ETAT.get("sites", {}).get(nom, {})
        for x in l["ecarts"]:
            r = regles.get(x["regle"])
            if r and x["statut"] in ("C", "NC", "NA") and r["statut"] != x["statut"]:
                r["determinant"].insert(0, f"Lecture critique ({x['type']}) : statut retenu {x['statut_lib']}. {x['pourquoi']}")
                r["statut"] = x["statut"]
                if x["statut"] == "NC" and not r.get("recommandation") and x["regle"] in RECOS:
                    r["recommandation"] = f"Sur {nom} : " + RECOS[x["regle"]]
                elif x["statut"] != "NC":
                    r["recommandation"] = ""
    # règles encore « non testé » que les deuxièmes sources (12/11) tranchent de façon concordante
    for nom, l in LECTURE.items():
        if nom.startswith("_"):
            continue
        regles = ETAT.get("sites", {}).get(nom, {})
        for k, st in (l.get("statut_sources") or {}).items():
            r = regles.get(k)
            if r and r["statut"] == "NT" and st in ("C", "NC", "NA"):
                src = [a for a in l["sources_par_regle"].get(k, [])]
                r["determinant"].insert(0, f"Tranchée par les sources concordantes ({', '.join(src)}) : {STATUT_LONG.get(st, st)}." + ("" if len(src) >= 2 else " Une seule source : à confirmer."))
                r["statut"] = st
                if st == "NC" and not r.get("recommandation") and k in RECOS:
                    r["recommandation"] = f"Sur {nom} : " + RECOS[k]
    # baromètre e-mail : statut retenu par la lecture critique, puis critères « non testé » tranchés par des sources concordantes
    import re as _re
    ORD = ["NC", "C", "NA", "NT"]
    for compte, l in LECTURE.get("_emails", {}).items():
        crits = ETAT.get("emails", {}).get(compte, {})
        for x in l.get("ecarts", []):
            m_ = _re.match(r"Sur ([A-Z0-9-]+) ", x.get("constat", ""))
            c = crits.get(x["regle"])
            if m_ and c and m_.group(1) in c["ecrans"] and x["statut"] in ("C", "NC", "NA") and c["ecrans"][m_.group(1)][0] != x["statut"]:
                c["ecrans"][m_.group(1)] = [x["statut"], f"Lecture critique ({x['type']}) : {x['pourquoi']}"]
        for code_c, par in l.get("recoupement", {}).items():
            c = crits.get(code_c)
            if not c:
                continue
            for code, src in par.items():
                if code in c["ecrans"] and c["ecrans"][code][0] in ("NT", "I"):
                    v = {x for a, x in src.items() if a != "Checklist (script et IA)" and x in ("C", "NC")}
                    if len(v) == 1:
                        st = v.pop()
                        c["ecrans"][code] = [st, f"Tranché par les sources concordantes ({', '.join(a for a in src if a != 'Checklist (script et IA)')}) : {STATUT_LONG[st]}."]
        for c in crits.values():
            sts = [v[0] for v in c["ecrans"].values()]
            c["statut"] = next((s_ for s_ in ORD if s_ in sts), c.get("statut"))
    for nom, p in PARCOURS_RES.items():
        pa = p.get("paiement", {})
        if "cases_precochees" not in pa or nom not in ETAT.get("sites", {}):
            continue
        pre = [c for c in pa["cases_precochees"] if any(w in c.lower() for w in ("offre", "offer", "news", "e-mail", "email"))]
        ETAT["sites"][nom]["33"] = {"titre": ref["33"]["description"]["fr"], "theme": ", ".join(ref["33"]["metadata"].get("Thématiques", [])),
            "methode": "parcours", "statut": "NC" if pre else "C", "scripts": None, "robot": None, "pages_nc": ["Paiement"] if pre else [],
            "determinant": [f"Parcours réel (tranché par Claude, {validation()}) : " + (f"à la page de paiement, la case « {pre[0]} » est cochée d'avance." if pre else "aucune case d'inscription cochée d'avance à la page de paiement.")],
            "sources": [{"nom": AUD["noms"]["contre_examen"].format(site=nom), "url": AUD["base"] + AUD["contre_examen"][nom], "statut": "NC" if pre else "C"}] if nom in AUD.get("contre_examen", {}) else [],
            "recommandation": (f"Sur {nom} (paiement) : " + recos["33"]) if pre else ""}


STATUT_LONG = {"C": "conforme", "NC": "non conforme", "NA": "non applicable"}


def exemple(code) -> str:
    ex = EXEMPLES.get(str(code))
    if not ex:
        return ""
    return (f'<details class="ex"><summary>Exemple clé en main</summary><pre>{e(ex)}</pre>'
            '<button type="button" class="copier">Copier</button></details>')


def reco(texte: str, code) -> str:
    return (e(texte) + exemple(code)) if texte else ""


def acc(titre: str, resume: str, corps: str, ouvert: bool = False, ident: str = "") -> str:
    return (f'<details class="acc"{f' id="{ident}"' if ident else ""}{" open" if ouvert else ""}><summary><span class="acc-t">{titre}</span>'
            f'<span class="acc-r">{resume}</span></summary><div class="acc-body">{corps}</div></details>')


TYPE_PASTILLE = {"faux positif": ("attention", "faux positif"), "faux négatif": ("non-conforme", "faux négatif"),
                 "écart à vérifier": ("afaire", "écart à vérifier"), "divergence de critère": ("afaire", "à trancher"),
                 "inattendu pertinent": ("info", "inattendu, pertinent"), "limite d'outil": ("info", "limite d'outil"),
                 "écart": ("afaire", "écart")}


class _ParSite(dict):
    """Identifiants d'audits eServices Manager par site : chaîne vide quand le site (ou ESM) n'en a pas."""
    def __missing__(self, cle):
        return ""


class _Audits(dict):
    """referentiel/audits-esm.json, tolérant : sans eServices Manager, les liens d'audit restent vides."""
    def __missing__(self, cle):
        return _ParSite()


class _Noms(dict):
    def __missing__(self, cle):
        return "{site}, " + cle.replace("_", " ")


AUD: dict = _Audits()


RECOS: dict = {}


METH: dict = {}


RAISON: dict = {}


EXCLUSIONS: dict = {}


def lien(nom: str, url: str) -> str:
    if not url or url.endswith("/audits/"):  # pas d'audit eServices Manager pour ce site : texte sans lien
        return e(nom)
    ext = url.startswith("http")
    return f'<a href="{e(url)}"' + (' target="_blank" rel="noopener"' if ext else ' class="ancre"') + f'>{e(nom)}</a>'


DECISION_PASTILLE = {"C": "conforme", "NC": "non-conforme", "NA": "non-applicable", "NT": "non-testé"}


# --- graphiques (SVG en ligne, sans bibliothèque) --------------------------------------------------------
def svg_barres(lignes: list, vmax: float, titre: str, unite: str = "", label_w: int = 128) -> str:
    """Barres horizontales, une seule série. lignes : (libellé, valeur, texte de valeur)."""
    lignes = [l for l in lignes if l[1] is not None]  # site encore sans mesure : pas de barre
    if not lignes:
        return ""
    h, larg, x0 = 24, 420, label_w
    zone = larg - x0 - 78
    o = [f'<figure class="viz"><figcaption>{e(titre)}</figcaption><svg viewBox="0 0 {larg} {len(lignes) * h + 6}" role="img" aria-label="{e(titre)}">']
    for i, (lib, v, txt) in enumerate(lignes):
        y = i * h + 4
        w = max(2, zone * (v / vmax if vmax else 0))
        o.append(f'<g><title>{e(lib)} : {e(txt)}</title><text x="{x0 - 8}" y="{y + 14}" text-anchor="end" class="v-lab">{e(lib[:20])}</text>'
                 f'<rect x="{x0}" y="{y + 3}" width="{zone}" height="14" class="v-track" rx="3"/>'
                 f'<rect x="{x0}" y="{y + 3}" width="{w:.1f}" height="14" class="v-bar" rx="3"/>'
                 f'<text x="{x0 + w + 6:.1f}" y="{y + 14}" class="v-val">{e(txt)}</text></g>')
    o.append('</svg></figure>')
    return "".join(o)


STATUTS_VIZ = [("C", "conformes", "v-c"), ("NC", "non conformes", "v-nc"), ("NT", "à trancher", "v-nt"), ("NA", "non applicables", "v-na"), ("AF", "à faire", "v-af")]


def svg_empile(lignes: list, titre: str, label_w: int = 128) -> str:
    """Barres empilées des statuts Opquast. lignes : (libellé, {statut: nombre})."""
    larg = 420
    zone = larg - label_w - 44
    h = 28
    tot_leg = {k: sum(d.get(k, 0) for _, d in lignes) for k, _, _ in STATUTS_VIZ}
    o = [f'<figure class="viz"><figcaption>{e(titre)}</figcaption><ul class="v-leg">'
         + "".join(f'<li><i class="{c}"></i>{e(l)}' + (f" ({tot_leg[k]})" if len(lignes) == 1 else "") + '</li>' for k, l, c in STATUTS_VIZ)
         + f'</ul><svg viewBox="0 0 {larg} {len(lignes) * h + 4}" role="img" aria-label="{e(titre)}">']
    for i, (lib, d) in enumerate(lignes):
        y = i * h + 4
        tot = sum(d.values()) or 1
        x = label_w
        o.append(f'<text x="{label_w - 8}" y="{y + 14}" text-anchor="end" class="v-lab">{e(lib[:20])}</text>')
        for k, l, c in STATUTS_VIZ:
            n = d.get(k, 0)
            if not n:
                continue
            w = zone * n / tot
            o.append(f'<g><title>{e(lib)} : {n} {e(l)}</title><rect x="{x:.1f}" y="{y + 3}" width="{max(w - 2, 1):.1f}" height="16" rx="3" class="{c}"/></g>')
            x += w
        c_, nc_ = d.get("C", 0), d.get("NC", 0)
        o.append(f'<text x="{label_w + zone + 6}" y="{y + 15}" class="v-val">{100 * c_ / (c_ + nc_):.0f} %</text>' if c_ + nc_ else "")
    o.append('</svg></figure>')
    return "".join(o)


def comptes_statuts(regles: dict) -> dict:
    st = [v["statut"] for v in regles.values()]
    d = {k: st.count(k) for k in ("C", "NC", "NA")}
    d["NT"] = st.count("NT") + st.count("I")
    d["AF"] = 245 - len(regles)
    return d


def moyenne(v):
    return round(sum(v) / len(v)) if v else 0


AXE: dict = {}


def charger_axe() -> dict:
    fichiers = sorted(RESEAU_DIR.glob("axe-*/resultats.json"))
    return json.loads(fichiers[-1].read_text(encoding="utf-8")) if fichiers else {}


def charger_reseau() -> tuple[dict, dict]:
    """Fusionne les résultats réseau de tous les passages (le plus récent l'emporte)."""
    services, dates = {}, {}
    for f in sorted(RESEAU_DIR.glob("reseau-*/resultats.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for nom, v in d["services"].items():
            services[nom] = v
            dates[nom] = f.parent.name.replace("reseau-", "")
    return services, dates


def bilan(v: dict) -> dict:
    regles = {}
    for r in v["site"]:
        regles[r["rule_number"]] = r["status"]
    for p in v["pages"]:
        for c in p["controles"]:
            st = c["status"]
            prec = regles.get(c["rule_number"])
            if prec == "non-conforme" or st == "non-testé":
                regles.setdefault(c["rule_number"], st)
                continue
            if st == "non-conforme" or prec in (None, "non-testé", "non-applicable"):
                regles[c["rule_number"]] = st
    nc = sorted(n for n, s in regles.items() if s == "non-conforme")
    return {"conformes": sum(1 for s in regles.values() if s == "conforme"), "nc": nc,
            "non_testees": [p["gabarit"] for p in v["pages"] if p["statut_http"] != 200]}
