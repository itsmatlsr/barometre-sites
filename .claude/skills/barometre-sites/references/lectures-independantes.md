# Lectures IA indépendantes (sources probabilistes)

Trois lectures, chacune découpée en lots de trois sites au plus, pris dans l'ordre de `scripts/ecrans_en_ligne.csv` (lot 1 : les trois premiers sites, lot 2 : les trois suivants, etc.), lancées en arrière-plan avec l'outil Agent (`general-purpose`), un sous-agent par lot. Elles servent de deuxième source aux règles que les outils automatiques ne savent pas trancher. Préfixes de fichiers : le nom du site avec tout caractère hors `[A-Za-z0-9_]` remplacé par `_` (« La Boutique d'Été » devient `La_Boutique_d__t_`).

## Consignes communes (à copier dans chaque brief)

- Lecture seule, aucune requête réseau. INTERDIT de lire quoi que ce soit dans le dépôt (`resultats/`, `scripts/`, `referentiel/`) : c'est ce qui rend la lecture indépendante. Seule exception : écrire le fichier de sortie.
- Consulter le protocole de chaque règle avec l'outil MCP Opquast `get_rule` (paramètre `number`), ou à défaut sa page publique `https://checklists.opquast.com/fr/qualite-numerique/<slug>`, et l'appliquer à la lettre.
- Statuts : `C`, `NC`, `NA` avec une preuve, ou `NT` quand les fichiers ne suffisent pas. Ne jamais deviner.
- Confidentialité : remplacer noms de personnes, e-mails et téléphones par `[masqué]`. Pas de tiret long.
- Répondre par un bilan court : décompte par statut et par site, cinq constats marquants.

## 1. Textes légaux (`lecture_ia_lot1.json`, `lecture_ia_lot2.json`…)

Entrées : `<hors>/textes/<préfixe>__*.txt` (pages légales du relevé et politiques Shopify publiques `__politique_*`). Règles : celles de nature « lecture » du relevé (contenus, e-commerce, identification, données personnelles : 7, 8, 16, 22, 29, 35, 36, 37, 42 à 45, 47 à 56, 58, 68, 99 à 101, 106, 108, 109, 112, 114, 115, 129, 151, 177, 178, 208, 2, 17, 40). Preuve : « citation exacte » (25 mots au plus) et le fichier. Règles « avant validation de la commande » : appliquer le protocole de chaque règle. Pour 36 (frais de livraison) et 52 (frais de retour), le protocole admet une page disponible avant la commande (CGV, conditions de livraison) : statut tiré de cette page, citation à l'appui. Pour 35, 44, 56 et 58, qui se contrôlent dans le tunnel ou le récapitulatif de commande : NT, en notant ce que disent les CGV. Sortie : `resultats/sources-<date>/lecture_ia_lotN.json` au format `{"Site": {"16": ["C", "« citation » (fichier)", "lecture"]}}`.

## 2. Captures (`lecture_visuelle_lot1.json`, `lecture_visuelle_lot2.json`…)

Entrées : `<hors>/captures/<préfixe>__<gabarit>__haut.jpg` et `.jpg` (page entière). Règles visuelles : 2, 4, 6, 7, 8, 12, 22, 39, 40, 56, 65, 99, 100, 123, 127, 138, 139, 143, 153, 155, 157, 158, 160 à 163, 180, 184, 188, 192. Statut au niveau du site (non conforme si un écran l'est), avec l'écran en preuve. NT pour ce qu'une image fixe ne montre pas (survol, animation, focus).

## 3. DOM, captures et paiement (`lecture_dom_lot1.json`, `lecture_dom_lot2.json`…)

Entrées : `<hors>/dom/*.html`, `<hors>/captures/`, `<hors>/paiement/<préfixe>.txt` et `.jpg`. Règles : celles qui restent à une seule source après l'étape `synthese` (les lister par site dans un fichier JSON passé au sous-agent). Preuve obligatoire sous l'une de deux formes, vérifiée ensuite :
- `dom: <fichier> | <extrait exact de 20 à 160 caractères>` (introuvable mot pour mot = rejeté) ;
- `capture: <fichier .jpg> | <ce qui est vu>` (jugement visuel).
Règles du tunnel (35, 36, 41, 44, 52, 56, 57, 86, 88, 89) : seulement sur `paiement/`, sinon NT.

Après les lectures : relancer `python3 scripts/barometre.py --hors <hors> --etapes synthese`, puis trancher les nouveaux écarts.

Fusion entre passages : la synthèse prend les lectures de tous les passages, la plus récente l'emportant règle par règle, mais une réponse NT n'efface pas un verdict C, NC ou NA d'un passage précédent (sinon l'écart et sa décision écrite disparaissent). `verifier_citations.py` ne revérifie que les lectures du passage en cours (dernier dossier `sources-<date>` qui en contient), et seulement si le dossier `--hors` n'a pas été relevé depuis ; les autres gardent la vérification faite à leur date. Une consigne de lecture ciblée (une ou deux règles) cite le contrôle du protocole (`get_rule`, format actionable), jamais seulement l'intitulé de la règle : la règle 56 se contrôle sur le récapitulatif de commande, pas sur les fiches produit.
