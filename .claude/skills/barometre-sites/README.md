# Baromètre qualité des sites

Mesure répétable de la qualité de sites web selon les **245 règles Opquast V5**, avec une skill Claude Code qui pilote tout : installation, mesure, recoupement des sources, décisions et livrables.

- **Un indicateur par site** : le taux de conformité, conformes ÷ (conformes + non conformes), noté de A (90 % et plus) à E (moins de 50 %).
- **Au moins deux sources par règle** : scripts réseau et page, outils libres (axe-core, IBM, Siteimprove Alfa, Sa11y, Pa11y, html-validate, Lighthouse, REDbot, W3C i18n), moteur libre Opquast devtools, relevé dans le navigateur, lectures IA dont chaque citation est vérifiée mot pour mot.
- **Les écarts se tranchent par écrit** : quand deux sources se contredisent, une décision dit quel statut retenir et pourquoi, selon le protocole Opquast.
- **Livrables** : une page HTML de suivi (`suivi-barometre.html`) et trois CSV qui s'ouvrent dans Excel : `scores.csv`, `barometre.csv` (une ligne par règle et par site), `tests.csv` (chaque test et son accord avec la décision).

## Ce qu'il faut

- macOS ou Linux (Windows : passer par WSL avec Ubuntu).
- Node.js 22 ou plus avec npm 11 ou plus (`npm install -g npm@11` si besoin), Python 3.10 ou plus, git, curl, dig, xmllint, poppler. Le script de vérification dit ce qui manque et comment l'installer.
- Environ 550 Mo d'espace disque pour les outils (paquets npm, navigateur Chromium, environnement Python).
- Claude Code de préférence. Le baromètre marche aussi avec un autre assistant (Mistral, Codex, Gemini, Cursor) : voir `.claude/skills/barometre-sites/INSTALLER-AVEC-UN-ASSISTANT-IA.md`.
- Facultatif : le connecteur MCP Opquast dans Claude (protocole détaillé des règles) et un compte eServices Manager.

## Installer

```bash
git clone <adresse du dépôt> barometre-sites
cd barometre-sites
python3 scripts/verifier_installation.py --hors ../hors
```

Garde-fous Git (une fois par clone) : `git config core.hooksPath .githooks`. Avant chaque commit, `scripts/verifier_commit.py` bloque e-mails et téléphones de personnes, secrets et fichiers du dossier `--hors` ; avant chaque push, `npm test` rejoue les tests. La CI GitHub (`.github/workflows/tests.yml`) refait les deux à chaque push.

Le script ne modifie rien : il liste ce qui est présent et ce qui manque. Pour installer ce qui manque (paquets npm sans leurs scripts d'installation, Chromium de Playwright, environnement Python, outils système par Homebrew ou apt) :

```bash
python3 scripts/verifier_installation.py --installer
```

Avec Claude Code, il suffit d'ouvrir le dossier et de dire « installe le baromètre des sites » : Claude lance la vérification, vous montre la liste et vous demande votre accord avant d'installer quoi que ce soit.

## Déclarer vos sites

N'auditez que des sites que vous avez le droit d'auditer.

1. **`scripts/ecrans_en_ligne.csv`** (obligatoire) : une ligne par écran à mesurer, `service,gabarit,url`. La colonne `service` est le nom du site ; mettez l'accueil de chaque site en premier, puis les gabarits représentatifs (collection, fiche produit, panier, recherche, compte, pages de contenu). Le fichier livré contient un exemple fictif à remplacer.
2. **`config/parc.json`** (facultatif) : copiez `config/parc.exemple.json` et adaptez :
   - `arbitre` : la personne qui tranche les écarts « à arbitrer » ;
   - `robot` : le nom et un contact (adresse web ou e-mail générique) envoyés dans l'en-tête User-Agent des scripts qui s'annoncent ;
   - `plateforme_par_defaut` ou `sites.<nom>.plateforme` : `shopify` active les sources propres à Shopify (politiques publiques, API panier) ;
   - `sites.<nom>.compte_hors_site` : `true` si la page compte quitte le site (comptes clients hébergés par Shopify, SSO) ;
   - `publication` : adresse d'un Artifact Claude à mettre à jour, push Git automatique ou non ;
   - `eservices_manager` : seulement si vous utilisez eServices Manager. ESM devient alors le tableau de bord du client et de sa direction (un audit par boutique et par passage), et la page de suivi garde les vues Développement et Expert qualité.
3. Vérifiez : `python3 scripts/parc.py` affiche le parc lu et signale toute incohérence.

## Lancer

Avec Claude Code : « lance le baromètre des sites » ou `/barometre-sites`. Claude propose de le lancer la nuit, rappelle les précautions, puis s'occupe des lectures indépendantes, de la synthèse et de la publication le lendemain.

Sans Claude, les étapes automatiques :

```bash
python3 scripts/barometre.py --hors ../hors --essai       # affiche ce qui va tourner
python3 scripts/barometre.py --hors ../hors --nuit        # passage complet, de nuit, sur secteur
python3 scripts/barometre.py --hors ../hors --etapes synthese
```

Un passage complet dure plusieurs heures : chaque site reçoit au plus une requête toutes les 6 à 10 secondes. `--nuit` empêche la mise en veille et tient un journal dans `resultats/`. Les options `--service "<site>"`, `--depuis <étape>` et `--continuer` servent à reprendre ou cibler un passage.

Le dossier `--hors` (ici `../hors`) reçoit ce qui ne doit pas entrer dans Git : textes des pages légales, DOM, captures et moteur Opquast.

## Ce que le baromètre ne fait jamais

- Aucune commande, aucun paiement, aucun envoi de formulaire, aucune création de compte. Le seul clic sur un site est le refus des cookies.
- Aucun contournement d'anti-robot, de captcha ou de limitation de débit : la page est notée « non testé ».
- Aucune installation sans votre accord, aucun robot payant sans votre accord.
- Aucune donnée personnelle dans les résultats : les scripts masquent noms, e-mails et téléphones, et `python3 scripts/verifier_donnees_perso.py` contrôle avant publication.

## Questions fréquentes

- **Mes sites ne sont pas sur Shopify.** Tout marche, sauf deux sources (politiques publiques et API panier Shopify), sautées automatiquement si la plateforme n'est pas `shopify`.
- **Je n'ai pas eServices Manager.** Il est facultatif : sans lui, le robot Opquast basics manque comme source, le reste tourne, et la page de suivi montre les quatre vues (Direction, Client, Développement, Expert qualité). Chaque client reçoit sa page, `resultats/boutiques-<date>/<id>.html`, qui ne nomme aucune autre boutique.
- **Je n'ai pas le connecteur Opquast.** Le protocole de chaque règle est public : `https://checklists.opquast.com/fr/qualite-numerique/<slug>` (slug dans `referentiel/opquast-checklist-v5.json`).
- **Une étape a échoué pendant la nuit.** Lire `resultats/journal-barometre-<date>.log`, corriger, puis `--depuis <étape>`.
- **Mes résultats sont-ils versionnés ?** Non par défaut : `resultats/` et la page de suivi sont exclus de Git, car ils citent les sites mesurés.

## Structure

| Dossier ou fichier | Rôle |
|---|---|
| `scripts/barometre.py` | l'enchaînement des étapes |
| `scripts/parc.py`, `scripts/parc.mjs` | lecture du parc et des réglages, communs à tous les scripts |
| `scripts/` (autres) | une source ou une étape chacun ; détail dans `scripts/README.md` |
| `config/` | vos réglages (`parc.json`), décisions propres à vos sites (`decisions.json`), journal de suivi facultatif (`suivi.json`) |
| `referentiel/` | checklist Opquast V5, répartition des règles, recommandations et exemples |
| `.claude/skills/barometre-sites/` | la skill : `SKILL.md`, références, guide pour les autres assistants, évals |

## Licences et crédits

Code sous licence MIT (fichier `LICENSE`). Checklist Opquast V5 : Opquast, CC BY-SA 4.0. Moteur Opquast devtools : MPL, GPL ou LGPL. Outils libres : MIT, Apache, ISC, GPL ou MPL selon l'outil (voir `package.json`). Méthode et scripts conçus pendant la formation Opquast « Expert qualité et conformité à l'ère de l'IA ».
