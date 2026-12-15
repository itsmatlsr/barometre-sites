---
name: barometre-sites
description: Baromètre qualité des sites web selon les 245 règles Opquast V5 — installe, configure et lance la mesure complète d'un parc de sites (scripts réseau et page, axe-core, IBM, Siteimprove Alfa, Sa11y, Pa11y, html-validate, Lighthouse, moteur libre Opquast devtools, relevé navigateur, lectures IA à preuve vérifiée), recoupe au moins deux sources par règle, tranche les écarts selon le protocole Opquast, puis produit une page de suivi HTML et trois CSV (détail par règle, tests, scores notés de A à E). Utiliser dès qu'on veut installer, configurer, lancer, relancer, reprendre ou mettre à jour le baromètre des sites, ajouter un site au parc, lire ou expliquer ses scores, ses écarts ou son CSV, ou /barometre-sites, même sans dire « skill ». Pour vérifier une seule règle ou faire l'audit Opquast ponctuel d'une page, passer plutôt par le connecteur Opquast ou répondre directement : un passage du baromètre dure plusieurs heures.
---

# Baromètre qualité des sites

Un seul objectif de contrôle : le **taux de conformité Opquast V5** de chaque site, conformes ÷ (conformes + non conformes), noté A (90 et plus), B (80), C (65), D (50) ou E (moins de 50). Les outils ne font pas le score : ils confirment ou contredisent chaque statut. Chaque règle doit reposer sur **au moins deux sources indépendantes**, et chaque désaccord entre sources reçoit une décision écrite. C'est ce recoupement qui rend la mesure défendable : un outil seul se trompe souvent (faux positifs, faux négatifs, critère différent de celui d'Opquast).

Tout se lance depuis la racine du projet (le dossier qui contient `scripts/`, `config/` et `referentiel/`).

## Règles à ne jamais enfreindre

Le baromètre tourne sur des sites en production qui appartiennent souvent à d'autres. Ces règles protègent leurs clients, leurs données et la personne qui lance la mesure.

- **Lecture seule** : aucune commande, aucun paiement, aucun envoi de formulaire, aucune création de compte. Ajouter un article au panier et afficher la page de paiement sans rien saisir est admis. Le seul clic autorisé est **le refus des cookies** (le choix le plus protecteur).
- **Aucun contournement** de vérification anti-robot, de captcha ou de limitation (code 429) : la page est notée « non testé », avec la raison. Les scripts espacent déjà leurs requêtes (une toutes les 6 à 10 s par site).
- **N'auditer que des sites qu'on a le droit d'auditer.** Si la personne ajoute un site, lui demander si c'est le cas.
- **Aucune donnée personnelle** dans les résultats, les rapports ou Git : les scripts masquent noms, e-mails et téléphones ; vérifier avant chaque publication (voir Publication).
- Textes légaux, DOM, captures et moteur Opquast restent **hors du dépôt**, dans le dossier `--hors`.
- **Rien n'est installé sans l'accord explicite de la personne**, et on ne saisit jamais un mot de passe à sa place. Aucun robot payant (eServices Manager ou autre) sans son accord, au cas par cas.

## Premier lancement sur un ordinateur

1. **Prérequis.** `python3 scripts/verifier_installation.py --hors <dossier>` ne modifie rien et liste ce qui est présent ou manquant : Node.js 22+ avec npm 11+, les paquets npm épinglés, Chromium de Playwright, Python 3.10+ avec `.venv`, git, curl, dig, xmllint, poppler. S'il manque quelque chose, montrer la liste (élément, à quoi il sert, commande prévue) et demander avec AskUserQuestion : tout installer, une partie, ou rien. Seulement après un oui : `python3 scripts/verifier_installation.py --installer` (npm avec `--ignore-scripts`, Homebrew sur macOS, apt sur Linux, WSL sous Windows). Compter environ 550 Mo.
2. **Le parc.** `scripts/ecrans_en_ligne.csv` déclare les sites : une ligne par écran, `service,gabarit,url`, l'accueil de chaque site en premier (accueil, collection, fiche produit, panier, recherche, compte, pages de contenu). Si le fichier contient encore les exemples, demander à la personne ses sites et ses écrans.
3. **Les réglages**, facultatifs : copier `config/parc.exemple.json` en `config/parc.json` pour nommer l'arbitre (la personne qui tranche les écarts et valide le contre-examen), le nom du robot dans l'en-tête User-Agent, la plateforme des sites (`shopify` active les sources propres à Shopify), les comptes clients qui quittent le site, la publication et eServices Manager.
4. **Vérifier** : `python3 scripts/parc.py` affiche le parc lu et s'arrête (code 1) sur une incohérence. Puis un essai à blanc : `python3 scripts/barometre.py --hors <dossier> --essai`.

Hors de l'ordinateur : le connecteur MCP Opquast donne le protocole de chaque règle (`get_rule`). Sans lui, la page publique de la règle fait foi : `https://checklists.opquast.com/fr/qualite-numerique/<slug>` (slug dans `referentiel/opquast-checklist-v5.json`).

## Déroulé

`scripts/barometre.py` enchaîne tout ce qui est automatique. Il refuse de partir si le parc est incohérent (code 2) ou s'il manque un outil (code 3), s'arrête au premier échec et se reprend avec `--depuis <étape>`. Un passage complet dure plusieurs heures.

**Proposer de le lancer la nuit** (AskUserQuestion : « ce soir, en mode nuit » ou « maintenant, en arrière-plan »). Avant un passage de nuit, rappeler de brancher l'ordinateur sur secteur (le mode nuit s'arrête sur batterie), de laisser le capot ouvert, de garder une connexion stable, de repousser les mises à jour automatiques et de fermer les applications lourdes.

```bash
python3 scripts/barometre.py --hors "<dossier hors dépôt>" --nuit
```

`--nuit` vérifie le secteur, bloque la mise en veille (macOS : `caffeinate` ; Linux : `systemd-inhibit` ; Windows : régler l'alimentation à la main) et écrit tout dans `resultats/journal-barometre-<date>.log`. Le matin : lire le journal, reprendre une étape en échec avec `--depuis`, puis faire les lectures indépendantes et la synthèse.

Options : `--etapes synthese` (seulement le rapport et les CSV, quelques secondes), `--depuis sources`, `--service "<nom exact du site>"` (un site ; les autres gardent leurs résultats du jour), `--essai` (affiche les commandes), `--continuer` (ne s'arrête pas sur un échec).

| Étape | Ce qu'elle fait | Sorties |
|---|---|---|
| referentiel | répartit les 245 règles en volets | `referentiel/repartition-regles.csv` |
| moteur | construit le moteur libre Opquast devtools, version épinglée, hors dépôt | `<hors>/opquast-devtools/public/engine` |
| mesure | réseau, code de la page, W3C i18n, REDbot, axe-core, IBM, Lighthouse, Pa11y, sitemap, aria | `resultats/{reseau,page,i18n,redbot,axe,outils,aria}-<date>/` |
| releve | relevé navigateur (mesures, pages légales, impression, 404, panier), parcours sans commande | `resultats/releve-<date>/decisions.json` |
| sources | deuxièmes sources : axe et IBM complémentaires, HTML brut et CSS, curl, outils tiers ; données publiques et API panier pour les sites Shopify | `resultats/sources-<date>/*.json` |
| synthese | vérifie les citations, fusionne, recoupe, tranche, sort les CSV, le plan d'assurance qualité (en jours, jamais en euros), la page de suivi, une page par boutique, les rapports PDF (parc, parc anonymisé, une boutique) et, avec ESM, la feuille de route du passage | `resultats/barometre-<date>/`, `resultats/plan-aq-<date>/`, `suivi-barometre.html`, `resultats/boutiques-<date>/`, `resultats/rapports-<date>/` |

Entre `sources` et `synthese`, deux étapes demandent Claude ou une personne :

1. **Lectures IA indépendantes** (sources probabilistes à preuve vérifiée) : lancer en arrière-plan les sous-agents décrits dans `references/lectures-independantes.md`. Noter d'abord dans `resultats/journal-barometre-<date>.log` l'identifiant exact du modèle qui fait les lectures (reproductibilité : un autre modèle se compare sur 3 écrans témoins avant tout rapprochement de scores). Ils ne lisent jamais `resultats/` ni les scripts : c'est ce qui les rend indépendants. Une réponse « conforme » n'est retenue que si sa citation est retrouvée mot pour mot (`verifier_citations.py`, lancé par `synthese`).
2. **Robot Opquast basics d'eServices Manager**, seulement si `eservices_manager` est configuré : réutiliser le dernier export (`resultats/esm-basics-*`) ; un nouvel audit robot ne se lance qu'avec l'accord de la personne.

## Trancher les écarts

`lecture_critique.py` confronte les sources règle par règle. Un écart se tranche avec quatre questions, dans cet ordre :

1. **Que demande la règle ?** Relire le protocole (`get_rule`, format `detailed`, ou la page publique). Exemple : la règle 124 exclut toute vidéo à démarrage automatique, même muette.
2. **Qu'a regardé chaque source ?** Code ou page affichée, une page ou tous les écrans, identité de robot ou de navigateur.
3. **Que vit l'utilisateur ?** Retenir la source qui observe ce que voit et fait un visiteur plutôt qu'un indice dans le code.
4. **Reste-t-il une interprétation ?** Le statut suit le protocole et l'écart est marqué « à arbitrer » pour l'arbitre du parc.

On ne fait jamais voter les outils. Chaque décision s'écrit : type d'écart, statut retenu, pourquoi, que faire, à arbitrer ou non.
- Valable pour tout site : `ANALYSE_SOURCES` de `scripts/lecture_critique.py`, clé `("*", "<règle>")`.
- Propre à un site : `config/decisions.json`, clé `"<site>|<règle>"`.

Après `synthese`, `python3 scripts/ecarts_sans_decision.py` doit répondre « Tous les écarts ont une décision » (code 0). Une nouvelle source s'ajoute dans `lecture_critique.py` (fonction `poser`) et dans `ABR` de `generer_suivi.py`.

## Publication

Lire la section `publication` de `config/parc.json` ; sans elle, livrer la page locale et les CSV.

**Qui regarde quoi.** Avec eServices Manager (`eservices_manager` renseigné), ESM est le tableau de bord du client et de sa direction (un audit « Baromètre du <date> » par boutique) et la page de suivi garde les vues Développement et Expert qualité. Sans ESM, la page de suivi a quatre vues (Direction, Client, Développement, Expert qualité). Dans les deux cas, `resultats/boutiques-<date>/<id>.html` est la page à remettre à chaque client : elle ne nomme aucune autre boutique. Aucun montant en euros nulle part : le temps est donné en jours.

1. **Relecture humaine** : si aucun échantillon n'a été relu depuis le dernier relevé, proposer `python3 scripts/echantillon_relecture.py --tirer` (30 décisions de Claude à relire dans le navigateur), puis `--bilan` ; donner le taux d'erreur dans le compte rendu. `scores.csv` donne aussi la couverture et la part des règles vues par deux observations différentes (HTTP, HTML brut, page affichée, image, humain) : les citer à côté de chaque score.
2. **Données personnelles** : `python3 scripts/verifier_donnees_perso.py` doit répondre « Aucune adresse e-mail ni numéro de téléphone trouvé », ou ne lister que des adresses génériques que la personne confirme.
3. **Page** : publier `suivi-barometre.html` avec l'outil Artifact, sur `publication.artifact_url` s'il est renseigné (pour garder le lien), sinon comme nouvel Artifact, dont on donne l'adresse à la personne pour qu'elle la note dans sa config. Hors Claude, ouvrir le fichier dans un navigateur.
4. **Rapports PDF** (`resultats/rapports-<date>/`, sur le modèle des études de parc d'Opquast) : `rapport-parc.pdf` (interne, boutiques nommées), `rapport-parc-anonyme.pdf` (Boutique A à F, pour une présentation), `<id>.pdf` (le rapport d'une boutique, à remettre à ce client seulement). Chacun a un sommaire numéroté, un avant-propos et des commentaires écrits d'après les chiffres ; le rapport du parc finit par « le référentiel, thème par thème » (chaque règle non respectée partout : à quoi elle sert, son correctif, le résultat de chaque boutique). `rapports_pdf.mjs` fait la mise en pages : les fiches qui débordent passent sur une page « suite », puis les numéros du sommaire sont posés ; un avertissement « texte qui déborde » signale une page à raccourcir. Relire les PDF avant de les envoyer avec SendUserFile ; ils ne se versionnent pas.
5. **Pages par boutique** : elles ne se publient qu'à la demande de la personne, une par client (Artifact privé, que la personne partage elle-même avec ce client seulement).
6. **CSV** : envoyer avec SendUserFile les trois fichiers de `resultats/barometre-<date>/` : `barometre.csv` (une ligne par règle et par site, une colonne par type d'audit, statut retenu et décision), `tests.csv` (chaque test, son verdict et son accord ou non avec la décision) et `scores.csv`. Séparateur « ; », UTF-8 avec BOM : ils s'ouvrent tels quels dans Excel.
7. **eServices Manager**, seulement s'il est configuré : `resultats/barometre-<date>/esm-passage.csv` (écrit par `scripts/passage_esm.py` à la synthèse) est la feuille de route du passage, un audit « <site>, Baromètre du <date> » par boutique, priorité et correctif en commentaire de chaque non-conformité ; l'agent décrit dans `references/eservices-manager.md` le saisit, puis vérifie que le score ESM de chaque audit égale le taux attendu (`esm-passage-resume.csv`). Une décision qui change ensuite : `python3 scripts/changements_esm.py`, qui vise l'audit du passage. La personne se connecte elle-même ; aucun robot payant ; créer un audit demande son accord explicite dans la conversation (un accord relayé ne vaut pas). Enfin `--enregistrer` fait de cette version la référence du prochain report.
8. **Note de cadrage**, si `publication.note_de_cadrage` est renseigné : y mettre à jour les chiffres.
9. **Git** : commit si le projet est un dépôt Git, push seulement si `publication.git_push` vaut `true`. Puis faire le compte rendu : score et note par site, part des statuts à deux sources ou plus, écarts tranchés et à arbitrer, ce qui n'a pas pu être mesuré et pourquoi.

## Fichiers utiles

- `README.md` (dans ce dossier, et à la racine du dépôt partagé) : installation et usage pour un humain.
- `scripts/barometre.py` : l'enchaînement. `scripts/parc.py` : le parc lu et ses vérifications. `scripts/exporter_csv.py` : les trois CSV.
- `config/parc.exemple.json` : tous les réglages, commentés. `config/decisions.json` et `config/suivi.json` (facultatifs) : décisions et journal propres au parc.
- `references/lectures-independantes.md` : consignes des sous-agents de lecture.
- `references/eservices-manager.md` : l'agent qui saisit le passage dans eServices Manager (un audit par boutique) et les corrections ; `scripts/passage_esm.py` et `scripts/changements_esm.py` lui préparent la feuille de route.
- `scripts/plan_aq.py` : le plan d'assurance qualité (priorité = gravité × boutiques ÷ effort, temps en jours). `scripts/generer_boutiques.py` : la page de chaque client. `scripts/generer_rapports.py` et `scripts/rapports_pdf.mjs` : les rapports PDF.
- `INSTALLER-AVEC-UN-ASSISTANT-IA.md` : installation et lancement avec un autre assistant (Mistral, Codex, Gemini, Cursor…).
- `referentiel/recommandations.csv` et `referentiel/exemples.json` : une recommandation et un exemple par règle non conforme.
