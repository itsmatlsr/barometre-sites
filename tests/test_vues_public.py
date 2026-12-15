"""Vues par public : avec eServices Manager, la page garde Développement et Expert ; sans ESM, les quatre vues.
La page d'une boutique ne cite aucune autre boutique et aucun montant en euros."""
import subprocess
import sys
import unittest

from aide import copie_projet, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique B,Accueil,https://www.boutique-b.example/\n"
SITES = {"Boutique A": {"id": "boutique-a"}, "Boutique B": {"id": "boutique-b"}}
NAV = "import sys; sys.path.insert(0, 'scripts'); import suivi_vues as v; print(v.nav_vues())"
PAGE = """import sys, json; sys.path.insert(0, 'scripts'); import generer_boutiques as g
actions = [{"priorite": "P1", "indice": "9", "regle": "25", "intitule": "Règle 25", "sites_touches": "2", "sites": "Boutique A, Boutique B",
            "gravite": "3", "jours": "1", "recommandation": "Ajouter l'en-tête."}]
proj = {"Boutique A": {"note_actuelle": "D", "note_apres_P1": "C", "note_apres_P1_P2": "B"}}
s = {"nom": "Boutique A", "id": "boutique-a", "score": 60, "note": "D"}
print(g.page_boutique(s, 1, 2, 55, 60, actions, proj, {"25": "Protéger les utilisateurs"}, "02/01/2026"))"""


class TestVuesPublic(unittest.TestCase):
    def tearDown(self):
        nettoyer(self.d)

    def nav(self, config):
        self.d = copie_projet(ECRANS, config)
        r = subprocess.run([sys.executable, "-c", NAV], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_sans_esm_quatre_vues(self):
        nav = self.nav({"sites": SITES})
        for vue in ("#direction", "#client", "#developpement", "#ensemble"):
            self.assertIn(vue, nav)
        self.assertNotIn("esm.opquast.com", nav)

    def test_avec_esm_dev_et_expert(self):
        nav = self.nav({"sites": SITES, "eservices_manager": {"organisation": "Test", "auditeur": "TST", "audits": "referentiel/audits-esm.json"}})
        self.assertNotIn("#direction", nav)
        self.assertNotIn("#client", nav)
        self.assertIn("#developpement", nav)
        self.assertIn("esm.opquast.com", nav)

    def test_page_boutique_anonyme(self):
        self.d = copie_projet(ECRANS, {"sites": SITES})
        r = subprocess.run([sys.executable, "-c", PAGE], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Boutique A", r.stdout)
        self.assertNotIn("Boutique B", r.stdout)
        self.assertNotIn("€", r.stdout)
        self.assertIn("environ 0,5 jour", r.stdout)  # 1 jour partagé entre 2 boutiques


if __name__ == "__main__":
    unittest.main()
