"""Le parc se déclare sans toucher au code, et toute incohérence est signalée clairement (SPEC CAP-1)."""
import json
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique A,Panier,https://www.boutique-a.example/cart\n"


class TestParc(unittest.TestCase):
    def setUp(self):
        self.dossiers = []

    def tearDown(self):
        for d in self.dossiers:
            nettoyer(d)

    def projet(self, ecrans=ECRANS, config=None):
        d = copie_projet(ecrans, config)
        self.dossiers.append(d)
        return d

    def sites(self, d):
        import subprocess, sys
        r = subprocess.run([sys.executable, "-c", "import json,sys; sys.path.insert(0,'scripts'); import parc; print(json.dumps(parc.SITES))"],
                           cwd=d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_valeurs_par_defaut_sans_config(self):
        s = self.sites(self.projet())[0]
        self.assertEqual((s["code"], s["prefixe"], s["id"]), ("WEB-BOUTIQUEA", "BA", "boutique-a"))
        self.assertEqual(s["domaine"], "boutique-a.example")
        self.assertEqual(s["plateforme"], "autre")

    def test_precisions_de_la_config(self):
        cfg = {"plateforme_par_defaut": "shopify", "sites": {"Boutique A": {"code": "WEB-A", "compte_hors_site": True}}}
        s = self.sites(self.projet(config=cfg))[0]
        self.assertEqual((s["code"], s["plateforme"], s["compte_hors_site"]), ("WEB-A", "shopify", True))

    def test_csv_enregistre_par_excel_avec_bom(self):
        s = self.sites(self.projet(ecrans="﻿" + ECRANS))
        self.assertEqual(s[0]["nom"], "Boutique A")

    def test_csv_au_point_virgule_message_clair(self):
        d = self.projet(ecrans=ECRANS.replace(",", ";"))
        r = lancer(d, "scripts/parc.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("service,gabarit,url", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_robot_ou_site_null_ne_plante_pas(self):
        s = self.sites(self.projet(config={"robot": None, "sites": {"Boutique A": None}}))
        self.assertEqual(s[0]["nom"], "Boutique A")

    def test_champ_inconnu_signale(self):
        d = self.projet(config={"sites": {"Boutique A": {"compte_hors-site": True}}})
        r = lancer(d, "scripts/parc.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("champ inconnu « compte_hors-site »", r.stdout)

    def test_site_de_config_absent_des_ecrans(self):
        r = lancer(self.projet(config={"sites": {"Boutique Z": {}}}), "scripts/parc.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Boutique Z", r.stdout)

    def test_accueil_doit_etre_en_premier(self):
        ecrans = "service,gabarit,url\nBoutique A,Panier,https://www.boutique-a.example/cart\nBoutique A,Accueil,https://www.boutique-a.example/\n"
        r = lancer(self.projet(ecrans=ecrans), "scripts/parc.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("première ligne doit être l'accueil", r.stdout)

    def test_service_inconnu_refuse_par_barometre(self):
        d = self.projet()
        r = lancer(d, "scripts/barometre.py", "--hors", str(d / "hors"), "--essai", "--service", "Boutique Z")
        self.assertEqual(r.returncode, 2)
        self.assertIn("ne correspond à aucun site", r.stderr)
        self.assertFalse((d / "hors").exists(), "un essai à blanc ne doit rien écrire")


if __name__ == "__main__":
    unittest.main()
