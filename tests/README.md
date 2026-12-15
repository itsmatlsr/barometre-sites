# Tests du baromètre

```bash
npm test
```

50 tests, sans réseau ni site réel, en une trentaine de secondes. Chaque test travaille sur une copie temporaire du projet (dans un dossier dont le nom contient un espace, exprès) : rien n'écrit dans `resultats/`.

| Fichier | Ce qui est vérifié | Exigence |
|---|---|---|
| `test_parc.py` | valeurs par défaut, précisions de la config, CSV d'Excel (BOM, « ; »), `null`, champ inconnu, site absent, accueil en premier, `--service` inconnu, essai à blanc sans écriture | CAP-1 |
| `test_anonymat.py` | noms de sites, domaines, personnes, préfixes (casse exacte), identifiants d'audit, binaires, dossier sans rapport jamais effacé | CAP-8 |
| `test_injoignable.py` | réseau et curl : site injoignable, 403, 429 ou 503 « non testé », sans batterie de requêtes | contrainte « jamais noté » |
| `test_ecarts.py` | un écart n'est tranché que par une décision écrite (générale ou propre au site) | CAP-5 |
| `test_verifier_commit.py` | contrôle des commits : e-mail ou téléphone d'une personne, secret, fichier du dossier `--hors` bloqués ; adresses de service et adresses confirmées génériques admises ; lignes anciennes ignorées | garde-fou du pre-commit et de la CI |
| `test_changements_esm.py` | feuille de route d'eServices Manager : seuls les statuts qui changent, jamais un audit du robot comme cible, référence enregistrée après le report | publication, étape 6 |
| `test_plan_aq.py` | plan d'assurance qualité : ordre des priorités (gravité, étendue, effort), aucun montant en euros, projection du score | critère 4 du jury |
| `test_passage_esm.py` | passage dans eServices Manager : un audit par boutique, seulement les règles tranchées, priorité en commentaire, score ESM attendu égal au taux | publication, étape 6 |
| `test_vues_public.py` | avec ESM la page garde Développement et Expert, sans ESM les quatre vues ; la page d'une boutique ne cite aucune autre boutique ni aucun euro | vues par public |
| `test_rapports.py` | rapports PDF : le rapport d'une boutique ne cite aucune autre boutique, l'anonymisé aucune ; aucun euro ni tiret long ; le score du baromètre tel quel | rapports clients |
| `test_citations.py` | chaque lecture est vérifiée contre les fichiers de son propre passage : une preuve plus ancienne, ou lue avant un nouveau relevé des textes, garde la vérification faite à sa date | lectures IA |
| `test_lectures.py` | fusion des lectures de plusieurs passages : le plus récent l'emporte, une réponse NT ou vide n'efface jamais un C, NC ou NA plus ancien (56 et 162) | lectures IA |
| `test_frais_cgv.py` | règles 36 et 52 conformes quand les CGV (ou les politiques Shopify en anglais) donnent les frais de livraison et la charge des frais de retour | protocole Opquast |
| `test_site_local.py` | bout en bout : `page_playwright.mjs` dans Chromium sur `site-test/` trouve la vidéo lancée seule (124) et l'image sans alt (116) ; sauté si Chromium manque | CAP-3 |
| `test_rendu.py` | écran renvoyé vers l'accueil (panier en tiroir) « non testé » sans verdict ; texte d'une page légale injecté dans un cadre après le chargement relevé ; source panier sur un site fictif en `.example` sans score ; les trois derniers sautés si Chromium manque | contrainte « jamais noté » |

`site-test/` : deux pages aux défauts connus, plus une page panier qui renvoie vers l'accueil et une page de contact remplie par un cadre. Pour tester une nouvelle règle, y ajouter le défaut et une assertion.
