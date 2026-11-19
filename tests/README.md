# Tests du baromètre

```bash
npm test
```

22 tests, sans réseau ni site réel, en une trentaine de secondes. Chaque test travaille sur une copie temporaire du projet (dans un dossier dont le nom contient un espace, exprès) : rien n'écrit dans `resultats/`.

| Fichier | Ce qui est vérifié | Exigence |
|---|---|---|
| `test_parc.py` | valeurs par défaut, précisions de la config, CSV d'Excel (BOM, « ; »), `null`, champ inconnu, site absent, accueil en premier, `--service` inconnu, essai à blanc sans écriture | CAP-1 |
| `test_anonymat.py` | noms de sites, domaines, personnes, préfixes (casse exacte), identifiants d'audit, binaires, dossier sans rapport jamais effacé | CAP-8 |
| `test_injoignable.py` | réseau et curl : site injoignable, 403, 429 ou 503 « non testé », sans batterie de requêtes | contrainte « jamais noté » |
| `test_ecarts.py` | un écart n'est tranché que par une décision écrite (générale ou propre au site) | CAP-5 |
| `test_site_local.py` | bout en bout : `page_playwright.mjs` dans Chromium sur `site-test/` trouve la vidéo lancée seule (124) et l'image sans alt (116) ; sauté si Chromium manque | CAP-3 |

`site-test/` : deux pages aux défauts connus. Pour tester une nouvelle règle, y ajouter le défaut et une assertion.
