# Méthode de mesure

## Volets des 245 règles

Répartition calculée par `scripts/repartir_regles.py` dans `referentiel/repartition-regles.csv`.

| Volet | Règles | Comment |
|---|---|---|
| Réseau | 25 | échanges HTTP et DNS (`controles_reseau.py`), même entrée, même résultat |
| Page | 57 | code de la page rendue (`controles_page.js`, axe-core) |
| Relevé | 95 | mesures dans la page et lecture des pages légales, tranchées par Claude avec preuve, à valider par l'arbitre |
| Manuel | 20 | socle Opquast basics non scriptable, contre-examiné dans le navigateur |
| IA | 6 | robot d'eServices Manager sur Opquast basics (facultatif) |
| Écartées | 42 | compte, commande, envoi réel ou jugement visuel |

## Familles de sources

1. Opquast : robot d'eServices Manager (facultatif), moteur libre Opquast devtools (épinglé).
2. Scripts du projet : réseau, page, relevé navigateur, parcours sans commande, HTML brut et CSS, curl, données publiques et API panier Shopify.
3. Outils libres : axe-core, IBM accessibility-checker, Siteimprove Alfa, Sa11y, Pa11y, html-validate, Lighthouse, W3C i18n, REDbot, validateur Nu.
4. Lectures IA indépendantes à preuve vérifiée : textes légaux, captures, DOM et page de paiement, par lots de trois sites au plus, sans accès à `resultats/`.
5. Contre-examen humain.

## Statuts

C (conforme), NC (non conforme), NA (non applicable), NT (non testé, avec la raison), I (indéterminé, ne compte pas comme source). Le score ne compte que C et NC.

## Protocole de décision d'un écart

1. Que demande la règle ? (protocole Opquast, `get_rule` ou page publique)
2. Qu'a regardé chaque source ? (code ou page affichée, une page ou tous les écrans, robot ou navigateur)
3. Que vit l'utilisateur ? (la source qui observe ce que voit un visiteur l'emporte sur un indice dans le code)
4. Reste-t-il une interprétation ? (statut selon le protocole, écart marqué « à arbitrer »)

Décision générale : `ANALYSE_SOURCES` de `scripts/lecture_critique.py`, clé `("*", règle)`. Décision propre à un site : `config/decisions.json`, clé `"site|règle"`. Chaque décision : type d'écart, statut retenu, pourquoi, que faire, à arbitrer.

## Étapes

`scripts/barometre.py` : referentiel → moteur → mesure → releve → sources → (lectures IA indépendantes, export eServices Manager) → synthese → publication (contrôle des données personnelles, page, CSV, eServices Manager et Git selon `config/parc.json`).
