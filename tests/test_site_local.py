"""Bout en bout : le script de page mesure un vrai site (servi en local) dans Chromium et trouve les défauts connus.
Sauté si Node.js, les paquets npm ou Chromium manquent (python3 scripts/verifier_installation.py)."""
import json
import shutil
import unittest

from aide import RACINE, SiteLocal, copie_projet, lancer, nettoyer


def chromium_present() -> bool:
    if not shutil.which("node") or not (RACINE / "node_modules" / "playwright").exists():
        return False
    import subprocess
    r = subprocess.run(["node", "-e", "const {chromium}=require('playwright');console.log(require('fs').existsSync(chromium.executablePath()))"],
                       cwd=RACINE, capture_output=True, text=True)
    return r.stdout.strip() == "true"


@unittest.skipUnless(chromium_present(), "Node.js, Playwright ou Chromium absent")
class TestSiteLocal(unittest.TestCase):
    def test_page_playwright_trouve_les_defauts(self):
        with SiteLocal() as base:
            ecrans = f"service,gabarit,url\nBoutique test,Accueil,{base}/index.html\nBoutique test,Produit,{base}/produit.html\n"
            d = copie_projet(ecrans)
            try:
                r = lancer(d, "scripts/page_playwright.mjs", timeout=240)
                self.assertEqual(r.returncode, 0, r.stderr[-2000:])
                f = sorted((d / "resultats").glob("page-*/resultats.json"))[-1]
                pages = {p["gabarit"]: {c["rule_number"]: c["status"] for c in p["controles"]}
                         for p in json.loads(f.read_text(encoding="utf-8"))["services"]["Boutique test"]["pages"]}
            finally:
                nettoyer(d)
        self.assertEqual(pages["Accueil"][124], "non-conforme", "vidéo lancée seule avec le son")
        self.assertEqual(pages["Accueil"][116], "non-conforme", "image sans attribut alt")
        self.assertEqual(pages["Produit"][116], "conforme")
        self.assertEqual(pages["Produit"][124], "non-applicable", "aucune vidéo")


if __name__ == "__main__":
    unittest.main()
