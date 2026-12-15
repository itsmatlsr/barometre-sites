#!/usr/bin/env python3
"""Rapports PDF du baromètre, sur le modèle des études de parc d'Opquast (rapport global, puis un rapport par site).

- Rapport global du parc : sommaire numéroté, avant-propos, ce qu'il faut retenir, méthode, conformité par thème
  (radar), palmarès, thème par boutique, règles les mieux et les moins respectées, vue par étiquette (accessibilité,
  données personnelles…), plan d'action, puis « le référentiel, thème par thème » : chaque règle non respectée partout,
  à quoi elle sert (objectifs publiés par Opquast), son correctif et le résultat de chaque boutique.
  Une version anonymisée (Boutique A à F) sert au jury. Les commentaires sont écrits d'après les chiffres.
- Rapport d'une boutique, à remettre au client : sommaire, avant-propos, ce qu'il faut retenir, sa note et sa place
  dans le parc sans nommer les autres, ses thèmes comparés au parc, les points qui l'exposent, toutes ses corrections
  classées, la méthode.

Aucun montant en euros : le temps est donné en jours. Même identité visuelle que la page de suivi, la présentation
et la vidéo (bleu nuit, vert et bleu canard d'Opquast ; Lexend, Inter). Les données viennent du dernier baromètre
(resultats/barometre-<date>/barometre.csv, scores.csv) et du dernier plan (resultats/plan-aq-*/).

Usage : python3 scripts/generer_rapports.py [--service "<site>"]
Sorties : resultats/rapports-<date>/rapport-parc.html, rapport-parc-anonyme.html, <id>.html ; puis
          node scripts/rapports_pdf.mjs les met en pages (fiches qui débordent, numéros du sommaire) et les convertit en PDF A4.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))
from parc import ARBITRE, SITES  # noqa: E402

THEMES_COURTS = {"Identification et contact": "Identification", "Serveur et performances": "Serveur", "Données personnelles": "Données perso.",
                 "Structure et code": "Structure", "Images et médias": "Images", "Internationalisation": "International"}
DESC_THEMES = {
    "Contenus": "la qualité éditoriale des pages : dates explicites, nouveautés repérables, abréviations expliquées, droits de reproduction",
    "Données personnelles": "l'information et la maîtrise de l'utilisateur sur ses données : politique de confidentialité, cookies, droits d'accès et de suppression",
    "E-commerce": "ce que le client doit savoir avant d'acheter : prix et frais, disponibilité, livraison, moyens de paiement, conditions de vente et de retour",
    "Formulaires": "remplir un formulaire sans se tromper : étiquettes, champs obligatoires signalés, formats attendus, messages d'erreur",
    "Identification et contact": "savoir qui édite la boutique et comment la joindre : coordonnées, moyens de contact, délais de réponse",
    "Images et médias": "rendre les images, vidéos et sons compréhensibles par tous : alternatives textuelles, sous-titres, transcriptions, contrôle de la lecture",
    "Internationalisation": "servir chaque visiteur dans sa langue : langue préférée du navigateur, liens vers les traductions, langue déclarée des pages",
    "Liens": "reconnaître un lien et savoir où il mène : apparence, intitulés explicites, nouvelles fenêtres, fichiers à télécharger",
    "Navigation": "se repérer dans la boutique : fil d'Ariane, plan du site, retour à l'accueil, page en cours, navigation au clavier",
    "Newsletter": "ce que l'abonné doit savoir : contenu et fréquence des envois, désinscription, archives",
    "Présentation": "lire et cliquer sans effort : contrastes, taille et espacement des textes, zones cliquables, affichage sur mobile et à l'impression",
    "Serveur et performances": "ce qui se joue côté serveur : rapidité, compression, cache, poids des pages, adresses stables",
    "Structure et code": "la charpente des pages : titres et hiérarchie, titre de page, code valide, éléments bien balisés",
    "Sécurité": "protéger les échanges et les comptes : chiffrement, en-têtes de sécurité, mots de passe",
}
ETIQUETTES = ["Accessibilité", "Privacy", "SEO", "Écoconception", "Sécurité", "Mobile"]
NOM_ETIQUETTE = {"Privacy": "Données personnelles", "Mobile": "Mobile"}
SENS = {"A": "excellent", "B": "bon niveau", "C": "correct, des progrès à faire", "D": "à améliorer", "E": "insuffisant"}
COUL = {"A": "#3e9e45", "B": "#8cc98f", "C": "#e7b04b", "D": "#e08a5b", "E": "#c9483b"}


def e(t) -> str:
    return html.escape(str(t), quote=True)


def note(s: float) -> str:
    return "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 65 else "D" if s >= 50 else "E"


def lire(f: Path, sep=";") -> list[dict]:
    return list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines(), delimiter=sep)) if f and f.exists() else []


def dernier(motif: str) -> Path | None:
    t = sorted(RACINE.glob(motif))
    return t[-1] if t else None


def jours(x: float) -> str:
    return str(round(x, 1)).rstrip("0").rstrip(".").replace(".", ",")


def jours_txt(x: float) -> str:
    return f"{jours(x)} jour" + ("s" if x > 1 else "")


def pastille(n: str) -> str:
    return f'<span class="note" style="background:{COUL.get(n, "#9aa5ad")}">{e(n)}</span>'


# ---------- données ----------
class Donnees:
    def __init__(self):
        self.bc = dernier("resultats/barometre-*/barometre.csv")
        if not self.bc:
            raise SystemExit("Aucun resultats/barometre-<date>/barometre.csv : lancer d'abord l'étape synthese.")
        self.date = self.bc.parent.name.removeprefix("barometre-")
        self.jjmm = f"{self.date[8:10]}/{self.date[5:7]}/{self.date[:4]}"
        self.lignes = lire(self.bc)
        self.scores = {s["site"]: s for s in lire(self.bc.parent / "scores.csv")}
        self.actions = lire(dernier("resultats/plan-aq-*/actions.csv"))
        self.proj = {p["site"]: p for p in lire(dernier("resultats/plan-aq-*/projection.csv"))}
        regles = json.loads((RACINE / "referentiel" / "opquast-checklist-v5.json").read_text(encoding="utf-8"))
        self.objectif = {str(r["number"]): ((r.get("goal", {}).get("fr") or [""])[0].rstrip(",.").capitalize()) for r in regles}
        self.tags = {str(r["number"]): set(r["metadata"].get("Tags", [])) for r in regles}
        self.buts = {str(r["number"]): [(lambda x: x[:1].lower() + x[1:])(b.strip().rstrip(",.;").strip()) for b in ((r.get("goal") or {}).get("fr") or []) if b.strip()] for r in regles}
        self.statut = {(l["site"], l["regle"]): l["statut_retenu"] for l in self.lignes}
        self.ordre = [s["nom"] for s in SITES if s["nom"] in self.scores]
        self.ids = {s["nom"]: s["id"] for s in SITES}
        self.themes = sorted({l["theme"] for l in self.lignes})
        st = defaultdict(lambda: [0, 0])
        stt = defaultdict(lambda: [0, 0])
        regle = defaultdict(lambda: [0, 0])
        tag = defaultdict(lambda: [0, 0])
        tags_site = defaultdict(lambda: [0, 0])
        self.info = {}
        for l in self.lignes:
            r = l["statut_retenu"]
            if r not in ("conforme", "non conforme"):
                continue
            k = 0 if r == "conforme" else 1
            st[(l["site"], l["theme"])][k] += 1
            stt[l["theme"]][k] += 1
            regle[l["regle"]][k] += 1
            self.info[l["regle"]] = l
            for t in self.tags.get(l["regle"], ()):
                tag[t][k] += 1
                tags_site[(l["site"], t)][k] += 1
        taux = lambda c: round(100 * c[0] / (c[0] + c[1])) if c[0] + c[1] else None
        self.taux_site_theme = {k: taux(v) for k, v in st.items()}
        self.taux_theme = {k: taux(v) for k, v in stt.items()}
        self.taux_regle = {k: (taux(v), v[0] + v[1]) for k, v in regle.items()}
        self.taux_tag = {k: taux(v) for k, v in tag.items()}
        self.taux_site_tag = {k: taux(v) for k, v in tags_site.items()}
        tot = [0, 0]
        for s in self.scores.values():
            tot[0] += int(s["conformes"]); tot[1] += int(s["non_conformes"])
        self.taux_parc = round(100 * tot[0] / sum(tot))
        self.nc_total = tot[1]
        self.statuts = len(self.lignes)


# ---------- éléments graphiques ----------
def radar(valeurs: dict[str, float], ref: dict[str, float] | None = None, taille=420) -> str:
    axes = list(valeurs)
    n, c, r = len(axes), taille / 2, taille / 2 - 85
    pt = lambda i, v: (c + r * v / 100 * math.sin(2 * math.pi * i / n), c - r * v / 100 * math.cos(2 * math.pi * i / n))
    o = [f'<svg viewBox="-70 -10 {taille + 140} {taille + 20}" class="radar" role="img" aria-label="Conformité par thème">']
    for g in (25, 50, 75, 100):
        o.append('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, g) for i in range(n))) + '" class="grille"/>')
    for i, a in enumerate(axes):
        x, y = pt(i, 100)
        o.append(f'<line x1="{c}" y1="{c}" x2="{x:.1f}" y2="{y:.1f}" class="axe"/>')
        lx, ly = pt(i, 122)
        anc = "middle" if abs(lx - c) < 20 else ("start" if lx > c else "end")
        o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anc}" class="lab">{e(THEMES_COURTS.get(a, a))}</text>')
    if ref:
        o.append('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, ref.get(a) or 0) for i, a in enumerate(axes))) + '" class="ref"/>')
    o.append('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, valeurs[a] or 0) for i, a in enumerate(axes))) + '" class="val"/>')
    for i, a in enumerate(axes):
        if valeurs[a] is not None:
            x, y = pt(i, valeurs[a])
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" class="pt"/>')
    o.append("</svg>")
    return "".join(o)


def barre(v: float | None, coul="var(--canard)") -> str:
    if v is None:
        return '<span class="na">-</span>'
    return f'<span class="barre"><i style="width:{v}%;background:{coul}"></i></span><b class="pct">{v} %</b>'


def chaleur(v: float | None) -> str:
    if v is None:
        return '<td class="hm vide">-</td>'
    teinte = "#c9483b" if v < 50 else "#e08a5b" if v < 65 else "#e7b04b" if v < 80 else "#8cc98f" if v < 90 else "#3e9e45"
    txt = "#fff" if v < 50 or v >= 90 else "#10202a"
    return f'<td class="hm" style="background:{teinte};color:{txt}">{v}</td>'


# ---------- page ----------
CSS = """
@page { size: A4; margin: 0; }
:root { --nuit:#1A2C38; --vert:#3E9E45; --vert2:#45AE4B; --canard:#17777C; --canard2:#1E9AA0; --encre:#182B36; --gris:#536874; --fond:#F3F6F7; --ligne:#D7E0E4; }
* { box-sizing: border-box; }
html, body { margin:0; padding:0; background:#fff; color:var(--encre); font: 10.5pt/1.5 "Inter", "Helvetica Neue", Arial, sans-serif; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h1, h2, h3, .lexend { font-family: "Lexend", "Avenir Next", sans-serif; }
.page { width:210mm; min-height:297mm; padding:22mm 18mm 20mm; position:relative; break-after: page; }
.page:last-child { break-after: auto; }
.bandeau { position:absolute; top:0; left:0; right:0; height:11mm; display:flex; align-items:center; justify-content:space-between; padding:0 18mm; font: 600 7.5pt "Lexend", sans-serif; letter-spacing:.12em; text-transform:uppercase; color:var(--canard); }
.bandeau::before { content:""; position:absolute; left:18mm; top:5mm; width:42mm; height:3px; background:linear-gradient(90deg,var(--vert2),var(--canard2)); border-radius:2px; }
.bandeau span { margin-left:46mm; }
h1 { font-weight:700; font-size:26pt; line-height:1.1; margin:0 0 6mm; color:var(--nuit); }
h2 { font-weight:600; font-size:17pt; margin:0 0 4mm; color:var(--nuit); padding-bottom:2mm; border-bottom:2px solid var(--vert); display:inline-block; }
h3 { font-weight:600; font-size:12pt; margin:6mm 0 2mm; color:var(--canard); }
p { margin:0 0 3mm; }
.lede { font-size:11.5pt; color:var(--gris); }
.couverture { background: radial-gradient(1200px 600px at 85% 10%, rgba(30,154,160,.35), transparent 60%), linear-gradient(160deg, #1A2C38 0%, #13222C 70%); color:#fff; padding:28mm 20mm; display:flex; flex-direction:column; justify-content:space-between; }
.couverture .eyebrow { font: 600 9pt "Lexend"; letter-spacing:.16em; text-transform:uppercase; color:#7fd08a; display:flex; align-items:center; gap:4mm; }
.couverture .eyebrow::before { content:""; width:14mm; height:3px; background:linear-gradient(90deg,var(--vert2),var(--canard2)); border-radius:2px; }
.couverture h1 { color:#fff; font-size:38pt; margin-top:14mm; }
.couverture .sous { font: 400 14pt/1.4 "Lexend"; color:#cfe3e6; max-width:150mm; }
.couverture .chiffres { display:flex; gap:8mm; margin-top:16mm; }
.couverture .chiffres div:nth-child(2) b { color:#4fc3c8; }
.couverture .chiffres div { border-left:3px solid var(--vert2); padding-left:4mm; }
.couverture .chiffres b { display:block; font: 700 24pt/1.15 "Lexend"; color:#7fd08a; white-space:nowrap; }
.couverture .chiffres span { font-size:9pt; color:#cfe3e6; }
.couverture .pied { font-size:8.5pt; color:#9fb4bf; border-top:1px solid rgba(255,255,255,.18); padding-top:4mm; display:flex; justify-content:space-between; }
.cartes { display:grid; grid-template-columns:repeat(3,1fr); gap:4mm; margin:4mm 0; }
.carte { background:var(--fond); border-radius:4mm; padding:4mm 5mm; border:1px solid var(--ligne); }
.carte b { display:block; font: 700 20pt/1.1 "Lexend"; color:var(--canard); }
.carte span { font-size:9pt; color:var(--gris); }
.encadre { background:var(--fond); border-left:4px solid var(--canard); border-radius:0 3mm 3mm 0; padding:4mm 5mm; margin:4mm 0; }
.encadre.vert { border-color:var(--vert); }
table { width:100%; border-collapse:collapse; font-size:9.5pt; margin:3mm 0; }
th { font: 600 7.5pt "Lexend"; text-transform:uppercase; letter-spacing:.06em; color:var(--gris); text-align:left; padding:2mm; border-bottom:1.5px solid var(--nuit); }
td { padding:2mm; border-bottom:1px solid var(--ligne); vertical-align:top; }
td.num, th.num { text-align:right; font-variant-numeric: tabular-nums; }
td.hm { text-align:center; font: 600 9pt "Lexend"; border:2px solid #fff; padding:1.6mm 0; }
td.hm.vide { color:#9aa5ad; }
.note { display:inline-block; min-width:7mm; text-align:center; font: 700 10pt/1.6 "Lexend"; color:#fff; border-radius:2mm; padding:0 2mm; }
.barre { display:inline-block; width:44mm; height:3mm; background:#e6ecee; border-radius:2mm; vertical-align:middle; overflow:hidden; margin-right:2mm; }
.barre i { display:block; height:100%; border-radius:2mm; }
.pct { font: 600 9pt "Lexend"; }
.radar { width:150mm; max-height:105mm; display:block; margin:0 auto; }
.radar .grille { fill:none; stroke:#d7e0e4; stroke-width:1; }
.radar .axe { stroke:#d7e0e4; }
.radar .lab { font: 500 9.5px "Lexend"; fill:#536874; }
.radar .val { fill:rgba(23,119,124,.22); stroke:var(--canard); stroke-width:2; }
.radar .ref { fill:none; stroke:var(--vert); stroke-width:1.5; stroke-dasharray:4 3; }
.radar .pt { fill:var(--canard); }
.legende { font-size:8.5pt; color:var(--gris); text-align:center; }
.legende i { display:inline-block; width:8mm; height:3px; vertical-align:middle; margin:0 1.5mm 0 4mm; }
.listep { list-style:none; padding:0; margin:0; }
.listep li { display:flex; justify-content:space-between; gap:4mm; padding:1.6mm 0; border-bottom:1px dotted #b9c6cc; font-size:9.5pt; }
.listep li b { font-family:"Lexend"; white-space:nowrap; }
.fiche { border:1px solid var(--ligne); border-radius:3mm; padding:3.5mm 4.5mm; margin:0 0 3.5mm; break-inside:avoid; }
.fiche h4 { margin:0 0 1.5mm; font: 600 10.5pt "Lexend"; color:var(--nuit); }
.fiche h4 .num { color:var(--vert); margin-right:2mm; }
.fiche .pq { color:var(--gris); font-size:9pt; margin:0 0 1.5mm; }
.fiche .cq { font-size:9.5pt; margin:0 0 2mm; }
.pills { display:flex; flex-wrap:wrap; gap:1.5mm; }
.pill { font: 500 7.5pt "Lexend"; border-radius:10mm; padding:.6mm 2.5mm; background:#eef3f4; color:var(--gris); }
.pill.nc { background:#fbe3df; color:#a23324; }
.pill.ok { background:#e2f2e3; color:#2c7a33; }
.prio { font: 700 7.5pt "Lexend"; border-radius:1.5mm; padding:.4mm 1.8mm; color:#fff; }
.p1 { background:#c9483b; } .p2 { background:#e08a5b; } .p3 { background:#8a9aa3; }
.sommaire li { display:flex; justify-content:space-between; padding:1.5mm 0; border-bottom:1px dotted #b9c6cc; font: 500 11pt "Lexend"; }
.sommaire li.sous { font: 400 9pt "Inter"; padding:.9mm 0 .9mm 6mm; color:var(--gris); }
.deux { display:grid; grid-template-columns:1fr 1fr; gap:6mm; }
.petit { font-size:8.5pt; color:var(--gris); }
.sommaire li b.pg { font: 600 11pt "Lexend"; color:var(--canard); }
.sommaire li.sous b.pg { font: 400 9.5pt "Inter"; color:var(--gris); }
.analyse p, .analyse li { font-size:10.5pt; }
.analyse ul { margin:0 0 3mm; padding-left:6mm; }
.chapeau { font-size:10pt; background:var(--fond); border-left:4px solid var(--vert); border-radius:0 3mm 3mm 0; padding:3.5mm 4.5mm; margin:2mm 0 3mm; }
.regle { border-top:1px solid var(--ligne); padding:3mm 0 2.5mm; break-inside:avoid; }
.regle h4 { margin:0 0 1mm; font: 600 10.5pt "Lexend"; color:var(--nuit); }
.regle h4 .num, .fiche h4 .num { color:var(--vert); margin-right:2mm; }
.regle h4 .prio { margin-left:2mm; }
.regle .expl { font-size:9.5pt; color:var(--gris); margin:0 0 1.2mm; }
.regle .corr { font-size:9.5pt; margin:0 0 1.8mm; }
.acorr { margin:0 0 1mm; padding-left:0; list-style:none; font-size:9.5pt; }
.acorr li { margin:0 0 .8mm; }
.regle .taux { display:flex; flex-wrap:wrap; align-items:center; gap:1.5mm; }
.regle .taux .glob { font: 600 7.5pt "Lexend"; background:var(--nuit); color:#fff; border-radius:10mm; padding:.6mm 2.6mm; margin-right:1mm; }
.grosnote { display:flex; align-items:center; gap:6mm; margin:3mm 0 4mm; }
.radar.compact { max-height:88mm; }
.grosnote > b { font: 800 40pt/1 "Lexend"; color:var(--canard); white-space:nowrap; }
.grosnote .note { font-size:22pt; padding:1mm 4mm; border-radius:3mm; }
"""


def doc(titre: str, pages: list[str]) -> str:
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{e(titre)}</title>'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link href="https://fonts.googleapis.com/css2?family=Lexend:wght@400;500;600;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">'
            f'<style>{CSS}</style></head><body>' + "".join(pages) + "</body></html>").replace(" — ", " - ").replace("—", "-")


def page(contenu: str, bandeau: str, suite: str = "") -> str:
    """Une page A4. Avec `suite`, les fiches (.regle, .fiche) qui débordent passent sur des pages « suite »,
    créées au rendu par scripts/rapports_pdf.mjs d'après la hauteur réelle du texte."""
    attr = f' data-suite="{e(suite)}"' if suite else ""
    return f'<section class="page"{attr}><div class="bandeau"><span>{e(bandeau)}</span></div>{contenu}</section>'


# ---------- sommaire et textes ----------
class Sommaire:
    """Entrées du sommaire ; les numéros de page sont posés au rendu par scripts/rapports_pdf.mjs (attribut data-ref)."""
    def __init__(self):
        self.entrees = []

    def titre(self, ident: str, texte: str, niveau: int = 1) -> str:
        self.entrees.append((ident, texte, niveau))
        return f'<h{niveau} id="{ident}">{e(texte)}</h{niveau}>'

    def page(self) -> str:
        return ('<h1>Sommaire</h1><ul class="listep sommaire">'
                + "".join(f'<li class="{"sous" if n == 2 else ""}" data-ref="{i}"><span>{e(t)}</span><b class="pg"></b></li>' for i, t, n in self.entrees)
                + "</ul>")


def liste_fr(items: list[str]) -> str:
    items = [x for x in items if x]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " et " + items[-1]


def explication(d: "Donnees", regle: str) -> str:
    """Ce à quoi sert la règle, d'après les objectifs publiés par Opquast."""
    buts = list(dict.fromkeys(d.buts.get(regle) or []))
    return ("Elle sert à " + liste_fr(buts) + ".") if buts else ""


def themes_txt(d: "Donnees", themes: list[str], valeurs: dict) -> str:
    return liste_fr([f"<b>{e(t)}</b> ({valeurs[t]} %)" for t in themes])


# ---------- rapport global ----------
def rapport_parc(d: Donnees, anonyme: bool) -> str:
    nom = (lambda s: f"Boutique {chr(65 + d.ordre.index(s))}") if anonyme else (lambda s: s)
    court = (lambda s: nom(s)[-1]) if anonyme else nom
    band = "Qualité des boutiques du parc · Opquast V5"
    som = Sommaire()
    vals = [int(d.scores[s]["score"]) for s in d.ordre]
    classes = sorted(d.ordre, key=lambda s: -int(d.scores[s]["score"]))
    p1 = [a for a in d.actions if a["priorite"] == "P1"]
    p2 = [a for a in d.actions if a["priorite"] == "P2"]
    j1, j2 = sum(float(a["jours"]) for a in p1), sum(float(a["jours"]) for a in p2)
    deux = sum(1 for l in d.lignes if l.get("nb_sources", "0").isdigit() and int(l["nb_sources"]) >= 2)
    th_tri = sorted((t for t in d.themes if d.taux_theme.get(t) is not None), key=lambda t: -d.taux_theme[t])
    meilleur, moins = classes[0], classes[-1]
    nb_regles = len(d.taux_regle)
    corps = []

    # avant-propos
    corps.append(page(som.titre("avant-propos", "Avant-propos") + f"""<div class="analyse">
<p class="lede">Une boutique en ligne est-elle facile à trouver, à comprendre et à utiliser ? Le client sait-il ce qu'il achète, ce qu'il paiera, quand il sera livré ? Ses données sont-elles respectées ? La boutique est-elle utilisable par tous, quels que soient son handicap, son appareil ou sa connexion ?</p>
<p>C'est pour répondre à ces questions que ce baromètre mesure la qualité de {len(d.ordre)} boutiques en ligne réalisées sur Shopify, selon le référentiel Opquast « Qualité numérique » V5 : la référence française des bonnes pratiques du web, construite et relue par une communauté de professionnels.</p>
<p>L'étude poursuit trois objectifs :</p>
<ul><li>établir un état des lieux objectif et comparable de la qualité des boutiques du parc ;</li>
<li>distinguer ce qui se corrige une fois pour toutes les boutiques (le thème Shopify et les habitudes communes) de ce qui relève de chacune ;</li>
<li>bâtir un plan d'action priorisé, estimé en jours, puis mesurer la progression à chaque nouveau passage.</li></ul>
<p>Chaque résultat publié ici repose sur au moins deux sources indépendantes : outils automatiques, lectures assistées par IA dont chaque citation est vérifiée, et contre-examen humain. Quand ces sources se contredisent, une personne relit la règle Opquast et tranche par écrit. C'est ce qui permet de présenter ces chiffres comme des constats, et non comme le résultat brut d'un outil.</p>
<p>Ce rapport se lit en deux temps : d'abord la synthèse des résultats et le plan pour progresser, puis le référentiel thème par thème, où chaque règle non respectée est expliquée avec son correctif.</p></div>""", band))

    # ce qu'il faut retenir
    acc = d.taux_tag.get("Accessibilité")
    corps.append(page(som.titre("retenir", "Ce qu'il faut retenir") + f"""<div class="analyse">
<p class="lede">Peut mieux faire, et c'est atteignable. Sur les {nb_regles} règles Opquast vérifiées, les {len(d.ordre)} boutiques en respectent en moyenne <b>{d.taux_parc} %</b>. {"Aucune n'atteint encore la note B ; toutes peuvent y arriver avec les corrections décrites dans ce rapport." if max(vals) < 80 else "Toutes peuvent progresser avec les corrections décrites dans ce rapport."}</p>
<div class="cartes"><div class="carte"><b>{d.taux_parc} %</b><span>conformité moyenne du parc</span></div><div class="carte"><b>{d.nc_total}</b><span>défauts relevés, chacun avec son correctif</span></div><div class="carte"><b>{len(p1)}</b><span>corrections prioritaires, environ {jours(j1)} jours</span></div></div>
<h3>Des fondamentaux solides</h3><p>Les thèmes les mieux tenus sont {themes_txt(d, th_tri[:3], d.taux_theme)}. Ce sont ceux que la plateforme Shopify et les applications installées prennent en charge : paiement, conditions de vente, serveur. Les obligations de base du commerce en ligne sont largement en place.</p>
<h3>Des chantiers communs</h3><p>Les écarts se concentrent sur {themes_txt(d, th_tri[-3:], d.taux_theme)}. Ces défauts viennent pour beaucoup du thème graphique et de la façon dont les contenus sont saisis, partagés par les boutiques : une solution préparée une fois corrige plusieurs boutiques. C'est la principale opportunité de ce baromètre.</p>
<h3>Un écart limité entre boutiques</h3><p>De {min(vals)} % ({e(nom(moins))}) à {max(vals)} % ({e(nom(meilleur))}), l'écart n'est que de {max(vals) - min(vals)} points. Les boutiques partagent la même plateforme et souvent les mêmes défauts : le plan peut être industrialisé, et chaque correction profite à tout le parc.</p>
{f"<h3>L'accessibilité, premier enjeu</h3><p>Les règles liées à l'accessibilité ne sont respectées qu'à {acc} % en moyenne. Or, depuis le 28 juin 2025, l'accessibilité est une obligation pour les sites de commerce en ligne. C'est le premier poste du plan d'action.</p>" if acc is not None else ""}
<div class="encadre vert"><b>Le plan :</b> {len(p1)} corrections prioritaires (environ {jours(j1)} jours) font gagner une note à la plupart des boutiques ; avec le second lot ({len(p2)} corrections, environ {jours(j2)} jours), le parc vise A ou B.</div></div>""", band))

    # méthodologie
    corps.append(page(som.titre("methode", "Méthodologie") + som.titre("referentiel-intro", "Le référentiel et ses thèmes", 2) + f"""<div class="analyse">
<p>Le référentiel Opquast « Qualité numérique » V5 rassemble 245 bonnes pratiques vérifiables, publiées en licence ouverte et rangées en 14 thèmes. Chaque règle est formulée pour être contrôlable : elle est respectée ou non, sans débat d'expert. Les règles portent aussi des étiquettes qui les relient aux grands enjeux : accessibilité, données personnelles, référencement, écoconception, sécurité.</p>
<p>Le baromètre en mesure 204. Les 41 autres demanderaient de créer un compte, de passer une vraie commande ou de recevoir des e-mails réels sur des boutiques en production : elles sont écartées plutôt que devinées.</p></div>"""
                      + som.titre("boutiques", "Les boutiques mesurées", 2) + f"""<div class="analyse"><p>{len(d.ordre)} boutiques Shopify en production, de secteurs différents, réalisées et maintenues par la même agence. Elles sont mesurées sur les mêmes gabarits : accueil, collection, fiche produit, panier, recherche, compte et pages de contenu, soit 47 écrans. Mesure du {e(d.jjmm)}.</p></div>"""
                      + som.titre("outils", "Les outils et les précautions", 2) + f"""<div class="analyse"><p>Chaque statut est recoupé par plusieurs sources : le robot et le moteur libre d'Opquast, des scripts dédiés (réseau, code de la page, HTML brut), des outils libres d'accessibilité et de performance (axe-core, IBM Equal Access, Alfa, Sa11y, Pa11y, Lighthouse…), des lectures assistées par IA dont chaque citation est vérifiée mot pour mot, et un contre-examen humain. <b>{round(100 * deux / max(1, d.statuts))} %</b> des statuts reposent sur au moins deux sources.</p>
<p>Construire une boutique de qualité demande des moyens que toutes les marques n'ont pas mobilisés de la même façon. Ce baromètre n'est donc pas un jugement : c'est une photographie, au jour de la mesure, qui sert à décider des priorités. Il ne remplace pas un audit complet de conformité (RGAA par exemple). Tous les éléments d'une règle doivent être présents pour qu'elle soit conforme. La mesure est faite en lecture seule : aucune commande, aucun paiement, aucun formulaire envoyé, aucun anti-robot contourné.</p>
<div class="encadre"><b>Taux de conformité</b> = règles respectées ÷ (respectées + non respectées) ; les règles qui ne s'appliquent pas à une boutique ne comptent pas. <b>Note</b> : A dès 90 %, B dès 80 %, C dès 65 %, D dès 50 %, E en dessous.</div></div>""", band))

    # synthèse : radar
    moy = {t: d.taux_theme.get(t) for t in d.themes}
    forts = [t for t in th_tri if d.taux_theme[t] >= 70]
    faibles = [t for t in th_tri if d.taux_theme[t] < 50]
    txt_radar = []
    if forts:
        txt_radar.append(f"Les thèmes les mieux respectés sont {liste_fr([f'<b>{e(t)}</b>' for t in forts])} : la plateforme et les applications du marché y font une bonne part du travail.")
    if faibles:
        txt_radar.append(f"En revanche, d'importants efforts restent à fournir sur {liste_fr([f'<b>{e(t)}</b>' for t in faibles])}. Ces thèmes dépendent du thème graphique et de la saisie des contenus : alternatives des images, apparence des liens, contrastes, étiquettes des champs.")
    corps.append(page(som.titre("synthese", "Synthèse des principaux résultats") + f"""<div class="analyse"><p>Le taux de conformité global du parc est de <b>{d.taux_parc} %</b> : en moyenne, un peu moins des deux tiers des règles vérifiées sont respectées. Les taux vont de {min(vals)} % à {max(vals)} %. La marge de progression reste importante, mais elle est concentrée sur quelques thèmes.</p></div>"""
                      + som.titre("par-theme", "Conformité par thème", 2) + radar(moy)
                      + '<p class="legende">Taux de conformité moyen du parc, par thème Opquast (0 au centre, 100 % au bord)</p>'
                      + '<div class="analyse"><p>' + " ".join(txt_radar) + "</p></div>", band))

    # palmarès et thème × boutique
    palm = (f"{e(nom(meilleur))} arrive en tête avec {max(vals)} %"
            + (f", à {80 - max(vals)} points du seuil de la note B." if max(vals) < 80 else ".")
            + f" {e(nom(moins))} ferme la marche avec {min(vals)} %.")
    corps.append(page(som.titre("palmares", "Le palmarès", 2) + f'<div class="analyse"><p>{palm}</p></div>'
                      + '<table><thead><tr><th>Rang</th><th>Boutique</th><th>Taux de conformité</th><th class="num">Note</th></tr></thead><tbody>'
                      + "".join(f'<tr><td class="num">{i}</td><td>{e(nom(s))}</td><td>{barre(int(d.scores[s]["score"]))}</td><td class="num">{pastille(d.scores[s]["note"])}</td></tr>' for i, s in enumerate(classes, 1))
                      + "</tbody></table>", band))
    corps.append(page(som.titre("theme-boutique", "Conformité par thème et par boutique", 2)
                      + '<div class="analyse"><p>Taux de conformité de chaque boutique sur chaque thème. Les couleurs suivent les notes : rouge en dessous de 50 % (E), orange de 50 à 64 % (D), jaune de 65 à 79 % (C), vert clair de 80 à 89 % (B), vert à partir de 90 % (A).</p></div>'
                      + '<table><thead><tr><th>Thème</th>' + "".join(f'<th class="num" style="text-align:center">{e(court(s))}</th>' for s in classes) + '<th class="num">Parc</th></tr></thead><tbody>'
                      + "".join(f'<tr><td>{e(t)}</td>' + "".join(chaleur(d.taux_site_theme.get((s, t))) for s in classes) + f'<td class="num"><b>{d.taux_theme.get(t) if d.taux_theme.get(t) is not None else "-"}</b></td></tr>' for t in d.themes)
                      + "</tbody></table>"
                      + (f'<p class="petit">Colonnes : {", ".join(f"{court(s)} = {nom(s)}" for s in classes)}.</p>' if anonyme else "")
                      + _commentaire_heatmap(d, classes, nom), band))

    # tops et flops
    reg = [(k, v[0], v[1]) for k, v in d.taux_regle.items() if v[0] is not None and v[1] >= 3]
    tops = sorted(reg, key=lambda x: (-x[1], int(x[0])))[:10]
    flops = sorted(reg, key=lambda x: (x[1], int(x[0])))[:10]
    li = lambda lst: "".join(f'<li><span>{e(d.info[k]["intitule"])}</span><b>{v} %</b></li>' for k, v, _ in lst)
    n100 = sum(1 for _, v, _ in reg if v == 100)
    n0 = sum(1 for _, v, _ in reg if v == 0)
    corps.append(page(som.titre("tops-flops", "Les règles : les tops et les flops", 2) + f"""<div class="analyse"><p>Part des boutiques qui respectent la règle, parmi celles où elle s'applique. {n100} règles sont respectées par toutes les boutiques, {n0} par aucune. Les règles respectées partout relèvent pour l'essentiel de la plateforme ; celles qui ne le sont nulle part relèvent du thème commun ou d'un réglage jamais fait : c'est là que se trouvent les corrections les plus rentables.</p></div>
<h3>Les règles les mieux respectées</h3><ul class="listep">{li(tops)}</ul><h3>Les règles les moins respectées</h3><ul class="listep">{li(flops)}</ul>""", band))

    # par enjeu
    lignes_tag = []
    for t in ETIQUETTES:
        if d.taux_tag.get(t) is None:
            continue
        lignes_tag.append(f'<tr><td>{e(NOM_ETIQUETTE.get(t, t))}</td>' + "".join(chaleur(d.taux_site_tag.get((s, t))) for s in classes) + f'<td class="num"><b>{d.taux_tag[t]}</b></td></tr>')
    tags_tri = sorted((t for t in ETIQUETTES if d.taux_tag.get(t) is not None), key=lambda t: d.taux_tag[t])
    txt_tags = (f" L'enjeu le moins bien couvert est <b>{e(NOM_ETIQUETTE.get(tags_tri[0], tags_tri[0]))}</b> ({d.taux_tag[tags_tri[0]]} %), le mieux couvert <b>{e(NOM_ETIQUETTE.get(tags_tri[-1], tags_tri[-1]))}</b> ({d.taux_tag[tags_tri[-1]]} %)." if len(tags_tri) > 1 else "")
    corps.append(page(som.titre("enjeux", "Par enjeu : accessibilité, données personnelles, SEO…", 2) + f"""<div class="analyse"><p>Les règles Opquast portent des étiquettes qui les relient aux grands enjeux du numérique responsable. Ce tableau regroupe les résultats par étiquette ; une même règle peut compter pour plusieurs enjeux.{txt_tags}</p></div>
<table><thead><tr><th>Enjeu</th>""" + "".join(f'<th class="num" style="text-align:center">{e(court(s))}</th>' for s in classes) + f"""<th class="num">Parc</th></tr></thead><tbody>{"".join(lignes_tag)}</tbody></table>
<div class="encadre"><b>Accessibilité.</b> Depuis le 28 juin 2025, l'accessibilité est une obligation pour les sites de commerce en ligne (directive européenne dite European Accessibility Act, transposée en droit français). Les règles Opquast étiquetées Accessibilité en couvrent une large part, sans remplacer un audit RGAA.</div>
<div class="encadre"><b>Données personnelles.</b> Les règles concernées touchent à l'information de l'utilisateur et à son consentement : elles relèvent du RGPD et des recommandations de la CNIL.</div>
<div class="encadre"><b>Référencement et écoconception.</b> Une page bien structurée, légère et rapide est mieux comprise par les moteurs de recherche et les agents IA, et consomme moins de ressources.</div>""", band))

    # plan
    if d.actions:
        lignes_p = "".join(f'<tr><td>{e(nom(s))}</td><td class="num">{pastille(d.proj[s]["note_actuelle"])}</td><td class="num">{pastille(d.proj[s]["note_apres_P1"])}</td><td class="num">{pastille(d.proj[s]["note_apres_P1_P2"])}</td></tr>' for s in classes if s in d.proj)
        niv = defaultdict(lambda: [0, 0.0])
        for a in p1 + p2:
            niv[a["niveau_correctif"]][0] += 1
            niv[a["niveau_correctif"]][1] += float(a["jours"])
        corps.append(page(som.titre("plan", "Le plan pour progresser") + f"""<div class="analyse"><p>Chaque non-conformité reçoit une priorité, calculée de la même façon pour toutes : sa gravité (une obligation légale ou un risque majeur pèse plus lourd), le nombre de boutiques touchées et l'effort du correctif. Les corrections prioritaires sont celles qui protègent le plus de clients pour le moins d'effort.</p>
<p>Une correction préparée une fois dans le thème Shopify se déploie ensuite boutique par boutique : c'est pourquoi le temps d'une correction commune ne se multiplie pas par le nombre de boutiques.</p></div>
<div class="cartes"><div class="carte"><b>{len(p1)}</b><span>corrections prioritaires (lot 1), environ {jours(j1)} jours</span></div><div class="carte"><b>{len(p2)}</b><span>corrections du lot 2, environ {jours(j2)} jours</span></div><div class="carte"><b>{len(d.actions) - len(p1) - len(p2)}</b><span>pour aller plus loin (lot 3)</span></div></div>
<h3>La note de chaque boutique, aujourd'hui puis après chaque lot</h3>
<table><thead><tr><th>Boutique</th><th class="num">Aujourd'hui</th><th class="num">Après le lot 1</th><th class="num">Après les lots 1 et 2</th></tr></thead><tbody>{lignes_p}</tbody></table>
<h3>Où se font les corrections (lots 1 et 2)</h3>
<table><thead><tr><th>Endroit</th><th class="num">Corrections</th><th class="num">Jours</th></tr></thead><tbody>{"".join(f'<tr><td>{e(k)}</td><td class="num">{v[0]}</td><td class="num">{jours(v[1])}</td></tr>' for k, v in sorted(niv.items(), key=lambda x: -x[1][0]))}</tbody></table>
<p class="petit">Le temps est estimé en jours de travail ; aucun montant n'est donné. La projection suppose que chaque correction rend la règle conforme ; le prochain baromètre le vérifiera.</p>""", band))

    # le référentiel, thème par thème
    reco = {a["regle"]: a for a in d.actions}
    premier = True
    for t in sorted(d.themes, key=lambda t: d.taux_theme.get(t) if d.taux_theme.get(t) is not None else 101):
        regles = sorted((k for k, (v, n) in d.taux_regle.items() if v is not None and v < 100 and d.info[k]["theme"] == t), key=lambda k: (d.taux_regle[k][0], int(k)))
        if not regles:
            continue
        ok = [k for k, (v, n) in d.taux_regle.items() if v == 100 and d.info[k]["theme"] == t]
        tete = ""
        if premier:
            tete = (som.titre("referentiel", "Le référentiel, thème par thème")
                    + '<div class="analyse"><p>Les pages suivantes présentent chaque thème, du moins bien respecté au mieux respecté, puis chaque règle qui n\'est pas respectée par toutes les boutiques : à quoi elle sert, le correctif proposé et le résultat de chaque boutique (en rouge : non respectée ; en vert : respectée ; en gris : ne s\'applique pas). Les règles respectées partout ne sont pas détaillées.</p></div>')
            premier = False
        sites_t = [s for s in classes if d.taux_site_theme.get((s, t)) is not None]
        mieux = max(sites_t, key=lambda s: d.taux_site_theme[(s, t)]) if sites_t else None
        intro = (f'<div class="chapeau">Ce thème couvre {e(DESC_THEMES.get(t, t.lower()))}. Taux de conformité du parc : <b>{d.taux_theme.get(t)} %</b>.'
                 + (f' Meilleure boutique : {e(nom(mieux))} ({d.taux_site_theme[(mieux, t)]} %).' if mieux else "")
                 + (f' {len(ok)} règle{"s" if len(ok) > 1 else ""} du thème {"sont respectées" if len(ok) > 1 else "est respectée"} partout ; {len(regles)} restent à corriger dans au moins une boutique.' if ok else f" Aucune règle du thème n'est respectée partout ; {len(regles)} restent à corriger.")
                 + '</div>')
        fiches = []
        for k in regles:
            a = reco.get(k)
            pills = "".join(f'<span class="pill {"nc" if d.statut.get((s, k)) == "non conforme" else "ok" if d.statut.get((s, k)) == "conforme" else ""}">{e(court(s))}</span>' for s in classes)
            prio = f' <span class="prio {a["priorite"].lower()}">{e(a["priorite"])}</span>' if a else ""
            corr = f'<p class="corr"><b>Correctif :</b> {e(a["recommandation"])}</p>' if a else ""
            fiches.append(f'<div class="regle"><h4><span class="num">{e(k)}</span>{e(d.info[k]["intitule"])}{prio}</h4>'
                          f'<p class="expl">{e(explication(d, k))}</p>{corr}'
                          f'<div class="taux"><span class="glob">respectée par {d.taux_regle[k][0]} %</span>{pills}</div></div>')
        corps.append(page(tete + som.titre(f"th-{d.themes.index(t)}", t, 2) + intro + "".join(fiches), band, f"{t} (suite)"))

    # à propos
    corps.append(page(som.titre("a-propos", "À propos de l'étude") + f"""<div class="analyse">
<p>Baromètre qualité des boutiques en ligne, mesuré le {e(d.jjmm)} sur le référentiel Opquast « Qualité numérique » V5, avec la skill « barometre-sites » : mesure automatique, lectures assistées par IA à preuve vérifiée, contre-examen et arbitrage humains.</p>
<h3>Où retrouver les résultats</h3><ul><li>Le détail règle par règle, les sources et les décisions : la page de suivi du baromètre et les fichiers CSV.</li><li>Le tableau de bord de chaque boutique : eServices Manager, un audit « Baromètre du {e(d.jjmm)} » par boutique, avec la note et le correctif de chaque non-conformité.</li><li>Le rapport de chaque boutique, à remettre au client.</li></ul>
<h3>Prochaine étape</h3><p>Un nouveau baromètre à chaque passage mesure la progression après les corrections, sur les mêmes règles et les mêmes écrans.</p>
<p class="petit">Référentiel Opquast : licence CC BY-SA. Les statuts tranchés par une lecture IA restent à valider par l'arbitre qualité{(" (" + e(ARBITRE) + ")") if ARBITRE and not anonyme else ""}.</p></div>""", band))

    couverture = f"""<section class="page couverture"><div><div class="eyebrow">Baromètre qualité · Opquast V5</div>
<h1>La qualité des boutiques en ligne du parc</h1>
<p class="sous">Synthèse des résultats et guide des bonnes pratiques : {len(d.ordre)} boutiques Shopify mesurées sur les règles Opquast, chaque résultat confirmé par au moins deux sources.</p>
<div class="chiffres"><div><b>{d.taux_parc} %</b><span>de conformité moyenne</span></div><div><b>{min(vals)} à {max(vals)} %</b><span>d'une boutique à l'autre</span></div><div><b>{d.nc_total}</b><span>défauts relevés, avec leur correctif</span></div></div></div>
<div class="pied"><span>Mesure du {e(d.jjmm)} · référentiel Opquast « Qualité numérique » V5</span><span>{"Version anonymisée" if anonyme else "Document interne"}</span></div></section>"""
    return doc("Rapport global du baromètre" + (" (anonymisé)" if anonyme else ""), [couverture, page(som.page(), band)] + corps)


def _commentaire_heatmap(d: Donnees, classes: list[str], nom) -> str:
    ecarts = []
    for t in d.themes:
        v = [d.taux_site_theme.get((s, t)) for s in classes]
        v = [x for x in v if x is not None]
        if len(v) > 1:
            ecarts.append((t, max(v) - min(v)))
    if not ecarts:
        return ""
    ecarts.sort(key=lambda x: -x[1])
    ph = [f"Les écarts entre boutiques sont les plus forts sur {liste_fr([f'<b>{e(t)}</b> ({ec} points)' for t, ec in ecarts[:2]])} : sur ces thèmes, une boutique montre déjà la voie aux autres, et sa solution peut être reprise."]
    homog = [t for t, ec in ecarts if ec <= 20]
    if homog:
        ph.append(f"Les résultats sont homogènes sur {liste_fr([f'<b>{e(t)}</b>' for t in homog[:4]])} : bons ou mauvais, ils viennent de la plateforme ou du thème commun.")
    s = classes[0]
    fort = max((t for t in d.themes if d.taux_site_theme.get((s, t)) is not None), key=lambda t: d.taux_site_theme[(s, t)] - (d.taux_theme.get(t) or 0), default=None)
    if fort:
        ph.append(f"{e(nom(s))}, en tête du palmarès, se démarque surtout sur le thème {e(fort)} ({d.taux_site_theme[(s, fort)]} % contre {d.taux_theme.get(fort)} % pour le parc).")
    return '<div class="analyse"><p>' + " ".join(ph) + "</p></div>"


# ---------- rapport d'une boutique ----------
def rapport_boutique(d: Donnees, s: str) -> str:
    sc = d.scores[s]
    classes = sorted(d.ordre, key=lambda x: -int(d.scores[x]["score"]))
    rang = classes.index(s) + 1
    vals = [int(d.scores[x]["score"]) for x in d.ordre]
    band = f"{s} · baromètre qualité Opquast V5"
    som = Sommaire()
    mes = sorted([a for a in d.actions if s in a["sites"].split(", ")], key=lambda a: (a["priorite"], -float(a["indice"])))
    p = d.proj.get(s, {})
    th_site = {t: d.taux_site_theme.get((s, t)) for t in d.themes}
    forts = sorted((t for t in d.themes if th_site[t] is not None), key=lambda t: -th_site[t])
    au_dessus = [t for t in forts if th_site[t] - (d.taux_theme.get(t) or 0) >= 5]
    en_dessous = [t for t in forts[::-1] if (d.taux_theme.get(t) or 0) - th_site[t] >= 5]
    risques = [a for a in mes if a["gravite"] == "3"]
    j_tot = sum(float(a["jours"]) / max(1, int(a["sites_touches"])) for a in mes)
    nb1 = sum(1 for a in mes if a["priorite"] == "P1")
    total = int(sc["conformes"]) + int(sc["non_conformes"])
    r = "1<sup>re</sup>" if rang == 1 else f"{rang}<sup>e</sup>"
    corps = []

    corps.append(page(som.titre("avant-propos", "Avant-propos") + f"""<div class="analyse">
<p class="lede">Votre boutique est-elle facile à trouver, à comprendre et à utiliser ? Vos clients savent-ils ce qu'ils achètent, ce qu'ils paieront, quand ils seront livrés ? Leurs données sont-elles respectées ? Votre boutique est-elle utilisable par tous ?</p>
<p>Ce rapport répond à ces questions pour <b>{e(s)}</b>. Votre boutique a été mesurée sur les règles du référentiel Opquast « Qualité numérique » V5, la référence française des bonnes pratiques du web, avec les mêmes règles et les mêmes écrans que {len(d.ordre) - 1} autres boutiques en ligne. Vous pouvez ainsi situer votre niveau, sans que les autres boutiques soient nommées.</p>
<p>Chaque résultat repose sur au moins deux sources indépendantes, et chaque règle non respectée est accompagnée de son correctif et d'une estimation du temps nécessaire. L'objectif n'est pas de juger, mais de vous aider à décider quoi corriger d'abord.</p></div>"""
                      + som.titre("retenir", "Ce qu'il faut retenir", 2) + f"""<div class="analyse">
<p>Votre boutique respecte <b>{sc["conformes"]}</b> des {total} règles vérifiées, soit un taux de conformité de <b>{sc["score"]} %</b> et la note <b>{e(sc["note"])}</b> ({e(SENS.get(sc["note"], ""))}). Elle se classe {r} sur {len(d.ordre)} boutiques mesurées, dont les taux vont de {min(vals)} à {max(vals)} %.</p>
<p>Ses points forts sont {themes_txt(d, forts[:3], th_site)}. Ses principaux axes de progrès sont {themes_txt(d, forts[-3:][::-1], th_site)}.</p>
<p>{len(mes)} corrections sont proposées, dont {nb1} prioritaires ; l'ensemble représente environ {jours_txt(j_tot)} de travail pour votre boutique. {len(risques)} d'entre elles touchent à une obligation ou à un risque majeur (accessibilité, données personnelles, information du consommateur).</p>
{("<div class='encadre vert'>Après les corrections prioritaires, votre note passerait à " + pastille(p["note_apres_P1"]) + " ; après le second lot, à " + pastille(p["note_apres_P1_P2"]) + ".</div>") if p else ""}</div>""", band))

    txt = []
    if au_dessus:
        txt.append(f"Votre boutique fait mieux que la moyenne du parc sur {liste_fr([f'<b>{e(t)}</b>' for t in au_dessus[:4]])}.")
    if en_dessous:
        txt.append(f"Elle est en retrait sur {liste_fr([f'<b>{e(t)}</b>' for t in en_dessous[:4]])} : c'est là que les corrections vous feront le plus progresser par rapport aux autres boutiques.")
    else:
        txt.append("Elle n'est nettement en retrait sur aucun thème par rapport au parc.")
    corps.append(page(som.titre("resultat", "Votre résultat") + f'''<div class="grosnote"><b>{sc["score"]} %</b>{pastille(sc["note"])}<div><p class="lede" style="margin:0">Niveau <b>{e(SENS.get(sc["note"], ""))}</b>. Votre boutique respecte {sc["conformes"]} des {total} règles Opquast vérifiées.</p><p class="petit" style="margin:1mm 0 0">{r} sur {len(d.ordre)} boutiques mesurées, dont les taux vont de {min(vals)} à {max(vals)} %.</p></div></div>'''
                      + som.titre("par-theme", "Par thème", 2) + radar(th_site, {t: d.taux_theme.get(t) for t in d.themes}).replace('class="radar"', 'class="radar compact"', 1)
                      + '<p class="legende"><i style="background:var(--canard)"></i>votre boutique <i style="background:var(--vert)"></i>moyenne du parc (pointillés)</p>'
                      + '<div class="analyse"><p>' + " ".join(txt) + "</p></div>", band))

    # thème par thème
    nc_par_theme = defaultdict(list)
    for a in mes:
        nc_par_theme[a["theme"]].append(a)
    lignes = []
    for t in forts[::-1]:
        v, m = th_site[t], d.taux_theme.get(t)
        comp = "au-dessus de" if v - (m or 0) >= 5 else "en dessous de" if (m or 0) - v >= 5 else "proche de"
        nc = nc_par_theme.get(t, [])
        lignes.append(f'<div class="regle"><h4>{e(t)} · {v} % <span class="petit">({comp} la moyenne du parc, {m} %)</span></h4>'
                      f'<p class="expl">Ce thème couvre {e(DESC_THEMES.get(t, t.lower()))}.</p>'
                      + (('<p class="corr"><b>À corriger :</b></p><ul class="acorr">' + "".join(f'<li><span class="prio {x["priorite"].lower()}">{e(x["priorite"])}</span> {e(x["intitule"])}</li>' for x in nc) + "</ul>") if nc else '<p class="corr">Toutes les règles vérifiées de ce thème sont respectées.</p>') + '</div>')
    corps.append(page(som.titre("themes", "Vos résultats thème par thème") + '<div class="analyse"><p>Du thème le moins bien respecté au mieux respecté, avec la comparaison au parc et les règles à corriger.</p></div>' + "".join(lignes), band, "Vos résultats thème par thème (suite)"))

    if risques:
        corps.append(page(som.titre("risques", "Les points qui vous exposent") + ('<div class="analyse"><p class="lede">' + (f"{len(risques)} règles liées à une obligation ou à un risque majeur ne sont pas respectées" if len(risques) > 1 else "Une règle liée à une obligation ou à un risque majeur n'est pas respectée") + " sur votre boutique. L'accessibilité est une obligation pour le commerce en ligne depuis juin 2025 ; les données personnelles relèvent du RGPD ; l'information du consommateur, du Code de la consommation.</p></div>")
                          + "".join(f'<div class="fiche"><h4><span class="num">{e(a["regle"])}</span>{e(a["intitule"])} <span class="prio {a["priorite"].lower()}">{e(a["priorite"])}</span></h4><p class="pq">{e(d.objectif.get(a["regle"], ""))}.</p></div>' for a in risques[:7])
                          + (f'<p class="petit">Et {len(risques) - 7} autre{"s" if len(risques) > 8 else ""}, détaillée{"s" if len(risques) > 8 else ""} avec {"leur" if len(risques) > 8 else "son"} correctif dans « Vos corrections ».</p>' if len(risques) > 7 else ""), band, "Les points qui vous exposent (suite)"))

    fiches = []
    for a in mes:
        j = float(a["jours"]) / max(1, int(a["sites_touches"]))
        fiches.append(f"""<div class="fiche"><h4><span class="num">{e(a["regle"])}</span>{e(a["intitule"])} <span class="prio {a["priorite"].lower()}">{e(a["priorite"])}</span></h4>
<p class="pq">{e(explication(d, a["regle"]))} Thème {e(a["theme"])}.</p>
<p class="cq"><b>Ce qu'il faut faire :</b> {e(a["recommandation"])} <span class="petit">(environ {jours_txt(j)} pour votre boutique)</span></p></div>""")
    tete = som.titre("corrections", "Vos corrections") + f'<div class="analyse"><p class="lede">Toutes les règles non respectées, de la plus prioritaire (P1) à la moins prioritaire (P3). Temps total estimé : environ {jours_txt(j_tot)}. Les corrections P1 protègent le plus de clients pour le moins d\'effort : commencez par elles.</p></div>'
    corps.append(page(tete + "".join(fiches), band, "Vos corrections (suite)"))

    corps.append(page(som.titre("lire", "Comment lire ce rapport") + f'''<div class="analyse">
<h3>Le référentiel</h3><p>Le référentiel Opquast « Qualité numérique » V5 rassemble 245 bonnes pratiques vérifiables, rangées en 14 thèmes. Votre boutique a été mesurée sur 204 d'entre elles, sur ses principaux gabarits (accueil, collection, produit, panier, recherche, compte, pages de contenu).</p>
<h3>Le taux et la note</h3><p>Taux de conformité = règles respectées ÷ règles vérifiées ; les règles qui ne s'appliquent pas à votre boutique ne comptent pas. Note : A dès 90 %, B dès 80 %, C dès 65 %, D dès 50 %, E en dessous.</p>
<h3>Deux preuves pour chaque résultat</h3><p>Chaque résultat est confirmé par au moins deux outils ou lectures indépendants ({e(sc.get("part_deux_sources_ou_plus", ""))} des statuts de votre boutique). Quand ils se contredisent, une personne relit la règle et tranche par écrit.</p>
<h3>Mesure en lecture seule</h3><p>Aucune commande, aucun paiement, aucun formulaire envoyé : certaines règles (création de compte, commande réelle) n'ont donc pas été mesurées.</p>
<h3>Suivi</h3><p>Le détail de chaque règle est aussi dans eServices Manager, l'outil d'Opquast, avec la priorité et le correctif. Un nouveau baromètre mesure la progression après les corrections.</p></div>''', band))

    couverture = f"""<section class="page couverture"><div><div class="eyebrow">Rapport d'évaluation · Opquast V5</div>
<h1>{e(s)}</h1><p class="sous">La qualité de votre boutique en ligne, mesurée sur les règles Opquast, et les corrections qui comptent le plus pour vos clients.</p>
<div class="chiffres"><div><b>{sc["score"]} %</b><span>de conformité</span></div><div><b>{e(sc["note"])}</b><span>{e(SENS.get(sc["note"], ""))}</span></div><div><b>{len(mes)}</b><span>corrections proposées</span></div></div></div>
<div class="pied"><span>Mesure du {e(d.jjmm)} · référentiel Opquast « Qualité numérique » V5</span><span>Document confidentiel, destiné à {e(s)}</span></div></section>"""
    return doc(f"{s}, rapport du baromètre Opquast", [couverture, page(som.page(), band)] + corps)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--service")
    a = ap.parse_args()
    d = Donnees()
    sortie = RACINE / "resultats" / f"rapports-{d.date}"
    sortie.mkdir(parents=True, exist_ok=True)
    tous = set(d.ordre) | {x["nom"] for x in SITES}
    ecrits = []
    if not a.service:
        (sortie / "rapport-parc.html").write_text(rapport_parc(d, False), encoding="utf-8")
        anon = rapport_parc(d, True)
        fuite = sorted(n for n in tous if n in anon or e(n) in anon)
        if fuite:
            print(f"rapport anonymisé non écrit : il cite {', '.join(fuite)}", file=sys.stderr)
            return 1
        (sortie / "rapport-parc-anonyme.html").write_text(anon, encoding="utf-8")
        ecrits += ["rapport-parc.html", "rapport-parc-anonyme.html"]
    for s in d.ordre:
        if a.service and s != a.service:
            continue
        h = rapport_boutique(d, s)
        fuite = sorted(n for n in tous - {s} if n in h or e(n) in h)
        if fuite:
            print(f"{s} : rapport non écrit, il cite {', '.join(fuite)}", file=sys.stderr)
            return 1
        (sortie / f"{d.ids[s]}.html").write_text(h, encoding="utf-8")
        ecrits.append(f"{d.ids[s]}.html")
    print(f"{sortie.relative_to(RACINE)} : " + ", ".join(ecrits))
    print(f"Pour les PDF : node scripts/rapports_pdf.mjs {sortie.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
