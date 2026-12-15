"""Configuration du baromètre, lue par tous les scripts Python : le parc de sites et les réglages de l'équipe.

Deux fichiers, tous deux à la racine du projet :
  scripts/ecrans_en_ligne.csv  les écrans à mesurer (service,gabarit,url ; l'accueil de chaque site en premier).
                               C'est la seule chose OBLIGATOIRE : chaque valeur de « service » est un site.
  config/parc.json             facultatif : réglages et précisions par site (voir config/parc.exemple.json).
                               Un autre chemin peut être donné par la variable d'environnement BAROMETRE_CONFIG.

Tout ce qui n'est pas précisé reçoit une valeur par défaut raisonnable : code et préfixe tirés du nom du site,
domaine tiré de l'adresse de l'accueil, plateforme « autre » (les sources propres à Shopify sont alors sautées).

Usage dans un script :  from parc import SITES, site, ARBITRE, agent_utilisateur
Vérification en ligne de commande :  python3 scripts/parc.py   (affiche le parc lu, code 1 si incohérent)
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

RACINE = Path(__file__).resolve().parent.parent
ECRANS = RACINE / "scripts" / "ecrans_en_ligne.csv"
CONFIG = Path(os.environ.get("BAROMETRE_CONFIG") or RACINE / "config" / "parc.json")


def _lire_config() -> dict:
    if not CONFIG.exists():
        return {}
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        sys.exit(f"{CONFIG} n'est pas un JSON valide (ligne {err.lineno}, colonne {err.colno}) : {err.msg}")


CFG: dict = _lire_config()

# Qui tranche les écarts « à arbitrer » et valide le contre-examen. Repris tel quel dans les rapports.
ARBITRE: str = CFG.get("arbitre") or "la personne responsable du baromètre"
# Nom du robot dans l'en-tête User-Agent des scripts qui s'annoncent (contrôles réseau, i18n, Shopify public…).
ROBOT: str = (CFG.get("robot") or {}).get("nom") or "Opquast-barometre"
CONTACT: str = (CFG.get("robot") or {}).get("contact") or ""
# Date à laquelle l'arbitre a validé le contre-examen et les décisions du relevé (config/parc.json, « validation »).
# Sans elle, les livrables disent « à valider » : on n'affirme jamais une validation humaine qui n'a pas eu lieu.
DATE_VALIDATION: str = (CFG.get("validation") or {}).get("date") or ""
# Nom de source stable pour le contre-examen humain (clé de données, indépendante du nom de l'arbitre)
SOURCE_CONTRE_EXAMEN = "Contre-examen"


def validation(accord: str = "é") -> str:
    """« validé(e)(s) par <arbitre> le <date> » si la validation est enregistrée, sinon « à valider par l'arbitre »."""
    return f"valid{accord} par {ARBITRE} le {DATE_VALIDATION}" if DATE_VALIDATION else "à valider par l'arbitre"
PUBLICATION: dict = CFG.get("publication") or {}
ESM: dict | None = CFG.get("eservices_manager") or None
EMAILS: dict = CFG.get("emails") or {}


def agent_utilisateur(version: str, role: str) -> str:
    """En-tête User-Agent des scripts qui s'identifient : « <robot>/<version> (<rôle>, lecture seule[; contact]) »."""
    return f"{ROBOT}/{version} ({role}, lecture seule{'; ' + CONTACT if CONTACT else ''})"


def _ascii(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def slug(nom: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _ascii(nom).lower()).strip("-")


def _code(nom: str) -> str:
    return "WEB-" + re.sub(r"[^A-Z0-9]", "", _ascii(nom).upper())[:11]


def _prefixe(nom: str) -> str:
    mots = re.findall(r"[A-Za-z0-9]+", _ascii(nom))
    return ("".join(m[0] for m in mots) or "SITE").upper()[:5]


def ecrans(service: str | None = None) -> list[dict]:
    if not ECRANS.exists():
        sys.exit(f"Fichier des écrans introuvable : {ECRANS}. Copier scripts/ecrans_en_ligne.exemple.csv et y mettre vos sites.")
    with ECRANS.open(encoding="utf-8-sig") as f:  # -sig : un CSV enregistré par Excel commence par un BOM
        lecteur = csv.DictReader(f)
        if not {"service", "gabarit", "url"} <= set(lecteur.fieldnames or []):
            sys.exit(f"{ECRANS.relative_to(RACINE)} doit avoir les colonnes service,gabarit,url séparées par des virgules "
                     f"(colonnes lues : {', '.join(lecteur.fieldnames or []) or 'aucune'}). Excel français écrit des « ; » : "
                     "enregistrer en « CSV UTF-8 (délimité par des virgules) ».")
        lignes = list(lecteur)
    return [e for e in lignes if not service or e["service"] == service]


def _sites() -> list[dict]:
    precisions = CFG.get("sites") or {}
    defaut = CFG.get("plateforme_par_defaut") or "autre"
    out = []
    for nom in dict.fromkeys(e["service"] for e in ecrans()):
        p = precisions.get(nom) or {}
        accueil = next(e["url"] for e in ecrans(nom))
        out.append({
            "nom": nom,
            "id": p.get("id") or slug(nom),
            "code": p.get("code") or _code(nom),
            "prefixe": p.get("prefixe") or _prefixe(nom),
            "domaine": p.get("domaine") or urlsplit(accueil).netloc.removeprefix("www."),
            "accueil": accueil,
            "description": p.get("description") or "",
            "plateforme": (p.get("plateforme") or defaut).lower(),
            # le compte client quitte le site (comptes clients hébergés par Shopify, SSO…) : /account non mesuré
            "compte_hors_site": bool(p.get("compte_hors_site", False)),
            "compte_email": p.get("compte_email") or None,
        })
    return out


SITES: list[dict] = _sites()
NOMS: list[str] = [s["nom"] for s in SITES]


def site(nom: str) -> dict:
    for s in SITES:
        if s["nom"] == nom:
            return s
    raise KeyError(f"Site inconnu : « {nom} ». Sites du parc : {', '.join(NOMS)}")


def shopify(nom: str) -> bool:
    return site(nom)["plateforme"] == "shopify"


def verifier(service: str | None = None) -> list[str]:
    """Problèmes de configuration, en phrases (liste vide si tout va bien)."""
    pb = []
    if not SITES:
        pb.append(f"Aucun écran dans {ECRANS.relative_to(RACINE)} : ajoutez au moins une ligne service,gabarit,url.")
    for e in ecrans():
        if not re.match(r"https?://", e.get("url") or ""):
            pb.append(f"Adresse invalide pour « {e.get('service')} » / « {e.get('gabarit')} » : {e.get('url')!r}")
    inconnus = set(CFG.get("sites") or {}) - set(NOMS)
    if inconnus:
        pb.append(f"config/parc.json précise des sites absents des écrans : {', '.join(sorted(inconnus))}")
    for cle in ("code", "id", "prefixe"):
        valeurs = [s[cle] for s in SITES]
        if len(set(valeurs)) != len(valeurs):
            pb.append(f"Deux sites ont le même {cle} : précisez « {cle} » dans config/parc.json.")
    connues = {"_aide", "_aide_avance", "arbitre", "robot", "plateforme_par_defaut", "publication", "eservices_manager", "emails", "sites", "validation", "plan_aq"}
    for cle in set(CFG) - connues:
        pb.append(f"config/parc.json : réglage inconnu « {cle} » (réglages possibles : {', '.join(sorted(connues - {'_aide'}))}).")
    champs = {"_aide", "id", "code", "prefixe", "domaine", "description", "plateforme", "compte_hors_site", "compte_email"}
    for nom, p in (CFG.get("sites") or {}).items():
        for cle in set(p or {}) - champs:
            pb.append(f"config/parc.json, site « {nom} » : champ inconnu « {cle} » (champs possibles : {', '.join(sorted(champs - {'_aide'}))}).")
        if (p or {}).get("plateforme") and p["plateforme"].lower() not in ("shopify", "autre"):
            pb.append(f"config/parc.json, site « {nom} » : plateforme « {p['plateforme']} » inconnue (shopify ou autre).")
    for s in SITES:
        premier = ecrans(s["nom"])[0]
        if "accueil" not in premier["gabarit"].lower():
            pb.append(f"« {s['nom']} » : la première ligne doit être l'accueil (lu : « {premier['gabarit']} »).")
    if service and service not in NOMS:
        pb.append(f"--service « {service} » ne correspond à aucun site. Sites du parc : {', '.join(NOMS)}")
    return pb


if __name__ == "__main__":
    print(f"Configuration : {CONFIG if CONFIG.exists() else 'aucune (valeurs par défaut)'}")
    print(f"Arbitre : {ARBITRE} · robot : {agent_utilisateur('x.y', 'rôle')}")
    for s in SITES:
        print(f"  {s['nom']:<24} {s['code']:<16} {s['prefixe']:<6} {s['plateforme']:<8} {len(ecrans(s['nom']))} écran(s)"
              + ("  compte hors site" if s["compte_hors_site"] else ""))
    problemes = verifier(sys.argv[1] if len(sys.argv) > 1 else None)
    for p in problemes:
        print("PROBLÈME :", p)
    sys.exit(1 if problemes else 0)
