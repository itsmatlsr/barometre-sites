"""Écrans qui ne sont pas ce qu'ils semblent : panier renvoyé vers l'accueil (tiroir), contenu injecté par une
application dans un cadre, site fictif en .example pour la source panier. Rien n'est noté à la place de l'écran."""
import json
import shutil
import subprocess
import unittest

from aide import RACINE, SiteLocal, copie_projet, lancer, nettoyer
from test_site_local import chromium_present


def node(code: str, cwd=RACINE) -> str:
    r = subprocess.run(["node", "--input-type=module", "-e", code], cwd=cwd, capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise AssertionError(r.stderr[-2000:])
    return r.stdout


@unittest.skipUnless(shutil.which("node"), "Node.js absent")
class TestRenvoiVersAccueil(unittest.TestCase):
    def test_detection(self):
        cas = [
            ("https://boutique.example/cart", "https://boutique.example/?cart=true", True),
            ("https://boutique.example/fr/cart", "https://boutique.example/fr?cart=true", True),
            ("https://boutique.example/fr/cart", "https://boutique.example/?cart=true", True),
            ("https://boutique.example/cart", "https://boutique.example/cart", False),
            ("https://boutique.example/", "https://boutique.example/?cart=true", False),  # l'accueil reste l'accueil
            ("https://boutique.example/fr", "https://boutique.example/fr/", False),
            ("https://boutique.example/account", "https://shopify.com/123/account", False),  # autre site : règle à part
            ("https://boutique.example/products/a", "https://boutique.example/products/b", False),
        ]
        sortie = node("import { renvoiVersAccueil } from './scripts/rendu.mjs';\n"
                      f"console.log(JSON.stringify({json.dumps([c[:2] for c in cas])}.map(([a, b]) => renvoiVersAccueil(a, b))));")
        self.assertEqual(json.loads(sortie), [c[2] for c in cas])


@unittest.skipUnless(chromium_present(), "Node.js, Playwright ou Chromium absent")
class TestRenduNavigateur(unittest.TestCase):
    def test_panier_renvoye_vers_accueil_non_teste(self):
        with SiteLocal() as base:
            ecrans = f"service,gabarit,url\nBoutique test,Accueil,{base}/\nBoutique test,Panier,{base}/panier.html\n"
            d = copie_projet(ecrans)
            try:
                r = lancer(d, "scripts/page_playwright.mjs", timeout=240)
                self.assertEqual(r.returncode, 0, r.stderr[-2000:])
                f = sorted((d / "resultats").glob("page-*/resultats.json"))[-1]
                pages = {p["gabarit"]: p for p in json.loads(f.read_text(encoding="utf-8"))["services"]["Boutique test"]["pages"]}
            finally:
                nettoyer(d)
        self.assertIn("renvoyé vers l'accueil", pages["Panier"].get("non_teste", ""))
        self.assertEqual(pages["Panier"]["controles"], [], "aucun verdict tiré de l'accueil sous le nom du panier")
        self.assertTrue(pages["Accueil"]["controles"])

    def test_texte_rendu_lit_le_cadre_de_l_application(self):
        with SiteLocal() as base:
            sortie = node("import { chromium } from 'playwright';\nimport { texteRendu } from './scripts/rendu.mjs';\n"
                          "const nav = await chromium.launch(); const p = await nav.newPage();\n"
                          f"await p.goto('{base}/contact.html', {{ waitUntil: 'load' }}); await new Promise(ok => setTimeout(ok, 300));\n"
                          "const t = await texteRendu(p); await nav.close(); console.log(JSON.stringify(t));")
        t = json.loads(sortie)
        self.assertIn("Nous contacter", t)
        self.assertIn("réponse sous 48 heures", t, "le texte injecté dans le cadre après le chargement doit être relevé")

    def test_source_panier_site_fictif_sans_score(self):
        ecrans = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique A,Produit,https://www.boutique-a.example/products/a\n"
        d = copie_projet(ecrans, {"plateforme_par_defaut": "shopify"})
        try:
            r = lancer(d, "scripts/sources_panier.mjs", str(d / "hors"), timeout=180)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            res = json.loads(next((d / "resultats").glob("sources-*/panier.json")).read_text(encoding="utf-8"))
        finally:
            nettoyer(d)
        site = res["Boutique A"]
        self.assertTrue(site.get("_non_teste"))
        self.assertEqual([k for k in site if not k.startswith("_")], [], "un site qui ne répond pas n'a aucun verdict")


if __name__ == "__main__":
    unittest.main()
