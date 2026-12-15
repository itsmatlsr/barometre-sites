<!-- bmad:context -->
<!-- Vérifié le 2026-11-19 sur 933e049. Géré par bmad-project-context ; ce qui est entre ces marqueurs est remplacé au prochain rafraîchissement. Mettre ce qui doit être conservé hors des marqueurs. -->

## Baromètre qualité des sites

Mesure le taux de conformité Opquast V5 de chaque site d'un parc, chaque statut recoupé par au moins deux sources. Python 3.10+ (bibliothèque standard) et Node.js 22+ (Playwright, outils d'accessibilité). Méthode : `specs/spec-barometre-sites/SPEC.md` ; déroulé pour l'agent : `.claude/skills/barometre-sites/SKILL.md` ; avec un autre assistant que Claude, lire d'abord `.claude/skills/barometre-sites/INSTALLER-AVEC-UN-ASSISTANT-IA.md`.

## Règles

- Lecture seule sur les sites mesurés : jamais de commande, de paiement, d'envoi de formulaire ni de création de compte ; seul clic permis : le refus des cookies.
- Ne jamais contourner un anti-robot, un captcha ou un 429 : noter la page « non testé » avec la raison.
- N'auditer que des sites que la personne a le droit d'auditer ; le demander pour tout site ajouté.
- Ne rien installer (npm, brew, apt, pip, playwright install) sans l'accord explicite de la personne : montrer d'abord la liste de `python3 scripts/verifier_installation.py`.
- Ne jamais versionner le dossier `--hors` (textes légaux, DOM, captures) ; dans un dépôt partagé, ni `resultats/` ni `suivi-barometre.html`, qui citent les sites mesurés.
- Avant toute publication, lancer `python3 scripts/verifier_donnees_perso.py` ; un e-mail ou un téléphone trouvé est masqué, ou confirmé générique par la personne.

## Où trouver quoi

- Le parc : `scripts/ecrans_en_ligne.csv` (sites et écrans) et `config/parc.json` (réglages), lus par `scripts/parc.py` et `scripts/parc.mjs`.
- Les décisions sur les écarts : générales dans `ANALYSE_SOURCES` de `scripts/lecture_critique.py`, propres à un site dans `config/decisions.json`.
- L'enchaînement : `scripts/barometre.py`, une étape par liste de commandes dans `etapes()`.
- La page de suivi : `scripts/generer_suivi.py` et les volets `scripts/suivi_*.py`, importés seulement vers le bas (`suivi_commun` ← `suivi_scores` ← volets ← page) ; règles dans `specs/spec-barometre-sites/architecture/ARCHITECTURE-SPINE.md`.
- Qui regarde quoi : avec eServices Manager (`eservices_manager` dans `config/parc.json`), ESM est le tableau de bord du client et de sa direction (`scripts/passage_esm.py`, un audit par boutique et par passage) et la page garde Développement et Expert qualité (`scripts/suivi_vues.py`) ; sans ESM, la page a quatre vues. `scripts/generer_boutiques.py` écrit la page de chaque client, sans les autres boutiques. `scripts/generer_rapports.py` (puis `node scripts/rapports_pdf.mjs`) écrit les rapports PDF : parc, parc anonymisé, une boutique. Aucun montant en euros : le plan (`scripts/plan_aq.py`) reste en jours.

## Lancer et vérifier

- Lancer les tests avec `npm test` (ou `python3 -m unittest discover -s tests` ; `python3 -m unittest` seul n'en trouve aucun) : 50 tests sans réseau, dont un site local passé dans Chromium (~30 s).
- Garde-fous Git : `git config core.hooksPath .githooks` une fois par clone. Le pre-commit lance `scripts/verifier_commit.py` (données personnelles, secrets, fichiers du dossier `--hors` dans les lignes ajoutées), le pre-push lance `npm test`, et la CI GitHub (`.github/workflows/tests.yml`) rejoue les deux. Ne jamais les contourner avec `--no-verify` : masquer la donnée, ou ajouter une adresse confirmée générique par la personne à `config/adresses-generiques.txt`.
- Tester une modification sans réseau : `python3 scripts/barometre.py --hors ../hors --essai`, puis `--etapes synthese` sur une copie du dépôt, car la synthèse réécrit `resultats/*-<date du jour>/` et `suivi-barometre.html`.
- Une modification de la synthèse ne doit pas changer les livrables : comparer `md5 resultats/barometre-<date>/*.csv` avant et après, sur les mêmes résultats.
- Tester une source sur un site fictif en `.example`, qui ne répond pas : aucun site réel n'est contacté et le site doit finir « non testé », sans score.
- Itérer avec `--service "<site>"` et `--depuis <étape>` : un passage complet dure plusieurs heures (6 à 10 s entre deux requêtes par site).

## Conventions propres au projet

- Ne jamais écrire un nom de site, de personne, d'organisation ni un User-Agent dans un script : passer par `scripts/parc.py` (`SITES`, `ARBITRE`, `agent_utilisateur`) ou `scripts/parc.mjs`.
- Une nouvelle source s'ajoute dans `poser` de `scripts/lecture_critique.py` et dans `ABR` de `scripts/generer_suivi.py`, sinon elle manque au recoupement et à la matrice.
- Une source propre à Shopify vérifie la plateforme (`parc.shopify(nom)`, `plateforme(nom)`) et saute les autres sites.
- Un script de source accepte `--service` et garde alors les résultats du jour des autres sites.
- Dans les scripts Node, construire les chemins avec `fileURLToPath(new URL('..', import.meta.url))`, jamais `.pathname`, qui casse les dossiers dont le nom contient un espace.
- Textes des livrables en français, sans tiret long.

## Pièges connus

- Un site injoignable recevait des verdicts tirés de réponses vides (14 %, note E sur un domaine inexistant) : une source vérifie d'abord que l'accueil répond, sinon « non testé ».
- Une étape qui lit un dossier `resultats/` d'une date précise plante sur un poste neuf : prendre le plus récent (`dernier(...)`) ou une liste figée dans le code.
- Une lecture IA qui lit `resultats/` ou `scripts/` n'est plus indépendante : les sous-agents de lecture ne reçoivent que les fichiers de `--hors`.

<!-- /bmad:context -->
