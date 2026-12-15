---
id: SPEC-barometre-sites
companions:
  - methode-mesure.md
  - ../../.claude/skills/barometre-sites/README.md
sources:
  - ../../note_cadrage.md
  - ../../cadrage_detaille.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Baromètre qualité des sites (Opquast V5)

## Why

Mandat et opportunité. Les sites e-commerce que l'agence conçoit et fait vivre n'ont jamais été mesurés selon un référentiel qualité ; la formation Opquast exige un baromètre défendable devant un jury (décembre 2026). Au-delà du jury, la direction et l'équipe produit veulent décider quoi corriger d'abord, quelles règles ajouter à la recette et quels clients accompagner, et toute équipe doit pouvoir rejouer la mesure sur son propre parc.

## Capabilities

- **CAP-1**
  - **intent:** Une personne déclare un parc (sites et écrans) sans toucher au code.
  - **success:** `python3 scripts/parc.py` lit le parc et sort en code 1 sur une incohérence ; `barometre.py` refuse un `--service` inconnu (code 2).
- **CAP-2**
  - **intent:** Le système vérifie ses prérequis et n'installe rien sans accord.
  - **success:** `verifier_installation.py` liste sans rien modifier ; `--installer` ne tourne qu'après un oui ; `barometre.py` s'arrête en code 3 s'il manque un outil.
- **CAP-3**
  - **intent:** Le système mesure automatiquement chaque règle mesurable avec plusieurs sources.
  - **success:** Les étapes referentiel, moteur, mesure, releve et sources produisent `resultats/<outil>-<date>/` pour chaque site ; une étape en échec se reprend avec `--depuis`.
- **CAP-4**
  - **intent:** Des lectures IA indépendantes servent de source probabiliste, retenues seulement si leur preuve est retrouvée.
  - **success:** Une réponse « conforme » dont la citation n'est pas retrouvée mot pour mot est rejetée par `verifier_citations.py`, qui vérifie chaque lecture contre les fichiers de son propre passage ; à la fusion, une réponse NT n'efface jamais un C, NC ou NA d'un passage précédent. Les règles 36 et 52 sont conformes si les CGV ou les politiques de livraison et de retour donnent l'information (protocole Opquast).
- **CAP-5**
  - **intent:** Chaque écart entre sources reçoit une décision écrite selon le protocole Opquast.
  - **success:** `ecarts_sans_decision.py` renvoie 0 après la synthèse.
- **CAP-6**
  - **intent:** Le système produit un score par site et des livrables lisibles par la direction.
  - **success:** `suivi-barometre.html`, `barometre.csv`, `tests.csv` et `scores.csv` (séparateur « ; », UTF-8 avec BOM) ; score = C ÷ (C + NC), note A (90 et plus), B (80), C (65), D (50), E (moins de 50).
- **CAP-7**
  - **intent:** Un passage de plusieurs heures tourne la nuit sans surveillance.
  - **success:** `--nuit` vérifie le secteur, bloque la mise en veille et écrit `resultats/journal-barometre-<date>.log`.
- **CAP-8**
  - **intent:** On publie et on partage sans exposer de donnée personnelle ni de client.
  - **success:** `verifier_donnees_perso.py` ne trouve rien ; `creer_depot_partage.py` échoue si un nom de site, de personne ou un identifiant d'audit reste.

## Constraints

- Lecture seule sur les sites : aucune commande, aucun paiement, aucun envoi de formulaire, aucune création de compte. Ajout au panier et affichage du paiement sans saisie admis ; seul clic autorisé : le refus des cookies.
- Aucun contournement d'anti-robot, de captcha ou de 429 : la page est « non testé » avec sa raison. Au plus une requête toutes les 6 à 10 s par site. Un site injoignable est « non testé », jamais noté.
- Le score est le taux de conformité seul. Un outil ne fait jamais le score et les outils ne votent pas ; seuls leurs résultats reliés à une règle comptent (EcoIndex, score de performance Lighthouse, traceurs : hors baromètre).
- Au moins deux sources indépendantes par règle visées ; une source qui lit `resultats/` n'est pas indépendante.
- Aucune installation ni robot payant (eServices Manager) sans accord explicite ; aucun mot de passe saisi à la place de la personne.
- Aucune donnée personnelle dans les résultats, rapports ou Git ; textes légaux, DOM, captures et moteur Opquast hors dépôt (`--hors`) ; résultats exclus du dépôt partagé.
- Reproductibilité : mêmes écrans, référentiel V5 en copie locale, versions npm et moteur Opquast épinglés, identifiant du modèle IA noté au journal de chaque passage, même modèle ou écart documenté sur 3 écrans témoins.
- Échantillon de parc : les mêmes gabarits sur chaque site (accueil, collection, produit, panier, recherche, compte, contenu), 7 à 8 pages, pour comparer les sites entre eux.

## Non-goals

- L'audit de conformité Opquast complet d'un site (12 pages minimum, pages uniques obligatoires, tirage aléatoire).
- Les parcours avec compte, commande ou envoi réel : règles 18, 23, 59, 60, 62, 63, 66, 110 et 173 retirées.
- Le RGAA complet et le RGESN, seulement approchés par les étiquettes Accessibilité et Écoconception.
- Le baromètre des e-mails, qui a son propre référentiel et sort de cette spec.
- Un score par outil.

## Success signal

- Un collègue clone le dépôt partagé, déclare ses sites dans un CSV et obtient, après un passage de nuit, la page de suivi et les trois CSV sans modifier le code.
- Rejouée sur le même parc et les mêmes résultats, la synthèse redonne les mêmes CSV à l'octet près.

## Assumptions

- La plateforme Shopify est la cible par défaut ; un autre site marche aussi, sans les sources propres à Shopify.

## Open Questions

- Le jury attend-il un échantillon de 12 pages pour un site témoin, ou l'échantillon de parc suffit-il ?
- Le robot d'eServices Manager reste-t-il une source standard pour les collègues, alors qu'il est facultatif et lié à un compte d'organisation ?
- Faut-il afficher la couverture (règles tranchées ÷ 245) à côté de chaque score ?
- Faut-il classer les sources par ce qu'elles observent (HTTP, HTML brut, page affichée, image, humain) et publier la part des règles vues par deux observations différentes, à côté des 92 % ?
- Quel échantillon de décisions de Claude relire à la main, et publier avec son taux d'erreur ?
