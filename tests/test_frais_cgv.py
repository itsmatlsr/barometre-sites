"""Règles 36 et 52 : le protocole admet les frais de livraison et la charge des frais de retour donnés dans les CGV
(ou les politiques Shopify, parfois en anglais). Le relevé les y trouve et conclut conforme, preuve citée."""
import json
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique B,Accueil,https://www.boutique-b.example/\n"
CGV_A = ("Conditions générales de vente\nLes frais de livraison sont fixés sur la base forfaitaire de 6,95 € TTC.\n"
         "Procédure de renvoi : le Client aura à sa charge les frais directs de renvoi du Produit.\n")
CGV_B = ("Terms of sale\nFree shipping will be applied to your order at checkout.\n"
         "The costs and risks associated with any return are the responsibility of the sender.\n")


class TestFraisCGV(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        self.textes = self.d / "hors" / "textes"
        self.textes.mkdir(parents=True)
        (self.textes / "Boutique_A__conditions_generales_de_vente.txt").write_text(CGV_A, encoding="utf-8")
        (self.textes / "Boutique_B__politique_terms_of_sale.txt").write_text(CGV_B, encoding="utf-8")
        rel = self.d / "resultats" / "releve-2026-01-01"
        rel.mkdir(parents=True)
        (rel / "releve.json").write_text(json.dumps({"Boutique A": {"fini": True}, "Boutique B": {"fini": True}}), encoding="utf-8")
        self.sortie = rel / "decisions.json"

    def tearDown(self):
        nettoyer(self.d)

    def test_frais_trouves_dans_les_cgv(self):
        r = lancer(self.d, "scripts/regles_releve.py", str(self.textes))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(self.sortie.read_text(encoding="utf-8"))
        for site, mot36, mot52 in (("Boutique A", "6,95", "frais directs de renvoi"), ("Boutique B", "Free shipping", "responsibility of the sender")):
            self.assertEqual(d[site]["36"][0], "C", d[site]["36"])
            self.assertIn(mot36, d[site]["36"][1])
            self.assertEqual(d[site]["52"][0], "C", d[site]["52"])
            self.assertIn(mot52, d[site]["52"][1])
            self.assertIn("CGV", d[site]["52"][1])


if __name__ == "__main__":
    unittest.main()
