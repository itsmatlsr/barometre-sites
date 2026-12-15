---
name: 'Page de suivi du baromètre'
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: 'architecture en couches (layered), dépendances descendantes seulement'
scope: 'scripts/generer_suivi.py et les modules scripts/suivi_*.py qui produisent suivi-barometre.html'
status: final
created: '2026-11-19'
updated: '2026-11-19'
binds: [CAP-6]
sources: []
companions: [../SPEC.md]
---

# Architecture Spine — Page de suivi du baromètre

## Design Paradigm

Couches, chacune dans un module de `scripts/` : `suivi_commun` (journal du parc, état partagé, outils HTML et SVG) ← `suivi_scores` (taux et notes) ← `suivi_sites`, `suivi_emails`, `suivi_referentiels`, `suivi_vues` (volets ; `suivi_vues` : vues direction, client et développement, en langage simple, lues aussi dans le dernier `resultats/plan-aq-*/` ; direction et client seulement sans eServices Manager, `AVEC_ESM` de `suivi_commun`) ← `generer_suivi` et `generer_boutiques` (une page par client, au même niveau que la page de suivi) ← `generer_suivi` (page et point d'entrée).

```mermaid
graph TD
  page[generer_suivi.py : page, onglet, main] --> sites[suivi_sites.py]
  page --> emails[suivi_emails.py]
  page --> refs[suivi_referentiels.py]
  page --> vues[suivi_vues.py]
  boutiques[generer_boutiques.py : une page par client] --> vues
  boutiques --> commun
  vues --> scores
  vues --> commun
  page --> scores[suivi_scores.py]
  page --> commun[suivi_commun.py]
  sites --> scores
  emails --> scores
  sites --> commun
  emails --> commun
  refs --> commun
  scores --> commun
  commun --> parc[parc.py : config du parc]
```

## Invariants & Rules

### AD-1 — Dépendances descendantes seulement

- **Binds:** tous les modules `suivi_*.py` et `generer_suivi.py`
- **Prevents:** les imports circulaires, et un volet e-mails qui tirerait le volet sites (ou l'inverse)
- **Rule:** un module n'importe que des couches situées sous lui dans le schéma ; deux volets ne s'importent jamais l'un l'autre ; ce qui sert à deux volets descend dans `suivi_scores` ou `suivi_commun`.

### AD-2 — Un seul état partagé, mis à jour et jamais réaffecté

- **Binds:** `ETAT`, `AXE`, `LECTURE`, `FICHE`, `AUD`, `RECOS`, `METH`, `RAISON`, `EXCLUSIONS` et les autres dictionnaires de `suivi_commun`
- **Prevents:** deux copies divergentes d'un même état après import (`from … import` lie l'objet, pas le nom)
- **Rule:** ces dictionnaires vivent dans `suivi_commun`, sont remplis seulement par les fonctions `charger_*`, avec `.update()` ou par clé ; jamais d'affectation du nom ni de `global`.

### AD-3 — Point d'entrée et noms publics inchangés [ADOPTED]

- **Binds:** `generer_suivi.py`, `exporter_csv.py`
- **Prevents:** casser les scripts et la skill qui lancent ou importent la page
- **Rule:** la page se génère toujours avec `python3 scripts/generer_suivi.py` ; `ABR`, `ETAT`, `LECTURE`, `charger_annexes` et `charger_etat` restent importables depuis `generer_suivi`.

### AD-4 — Volet e-mails facultatif et isolé

- **Binds:** `suivi_emails.py`, `generer_suivi.onglet`
- **Prevents:** un plantage ou un onglet vide quand le parc n'a pas de compte e-mail
- **Rule:** seule la page appelle le volet e-mails, et seulement si `_MAILS_ACTIFS` (des services `CRM` et `referentiel/checklist-email.csv`) ; l'aiguillage par service se fait dans `generer_suivi.onglet`.

### AD-5 — Aucun parc dans le code [ADOPTED]

- **Binds:** tous les modules
- **Prevents:** un nom de site ou de personne qui fuit dans la copie partagée
- **Rule:** les données propres au parc viennent de `config/suivi.json` et `config/parc.json` par `suivi_commun` et `parc.py` ; le contrôle d'anonymat de `creer_depot_partage.py` bloque toute exception.

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Naming | un volet = `suivi_<volet>.py` ; une fonction qui rend du HTML commence par `bloc_` ou `onglet_` |
| Data & formats | statuts C, NC, NA, NT, I ; libellés de pastille par `pastille()` et `CODE_PASTILLE` |
| State & cross-cutting | échappement HTML par `e()` ; liens par `lien()`, qui rend un texte simple sans adresse d'audit |

## Stack

| Name | Version |
| --- | --- |
| Python | 3.10 ou plus, bibliothèque standard seule |

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| CAP-6 page de suivi | `generer_suivi.py` et volets | AD-1, AD-3, AD-4 |
| CAP-6 scores | `suivi_scores.py` | AD-2 |

## Deferred

- Découpage de `suivi_sites.py` (763 lignes) en sous-volets par composant : à faire si un nouvel outil y ajoute un bloc.
- Gabarit HTML hors du code (Jinja ou fichiers) : écarté tant que la bibliothèque standard suffit.
- Retrait de `suivi_emails.py` du dépôt partagé : gardé dormant (sans compte e-mail, il ne s'affiche pas).
