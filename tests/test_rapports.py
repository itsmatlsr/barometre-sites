"""Rapports PDF (HTML) : le rapport d'une boutique ne cite aucune autre boutique, le rapport anonymisé n'en cite aucune,
aucun montant en euros, et la conformité affichée est celle du baromètre."""
import csv
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nAlpha Shop,Accueil,https://www.alpha.example/\nBeta Store,Accueil,https://www.beta.example/\n"
CONFIG = {"sites": {"Alpha Shop": {"id": "alpha"}, "Beta Store": {"id": "beta"}}}
ENTETE = ["date", "site", "regle", "theme", "intitule", "statut_retenu", "nb_sources"]


class TestRapports(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS, CONFIG)
        dos = self.d / "resultats" / "barometre-2026-01-02"
        dos.mkdir(parents=True)
        lignes = [("Alpha Shop", "25", "Données personnelles", "non conforme"), ("Beta Store", "25", "Données personnelles", "non conforme"),
                  ("Alpha Shop", "1", "Contenus", "conforme"), ("Beta Store", "1", "Contenus", "conforme"),
                  ("Alpha Shop", "2", "Contenus", "conforme"), ("Beta Store", "2", "Contenus", "non conforme"),
                  ("Alpha Shop", "3", "Contenus", "conforme"), ("Beta Store", "3", "Contenus", "non applicable")]
        with (dos / "barometre.csv").open("w", encoding="utf-8-sig", newline="") as o:
            w = csv.DictWriter(o, fieldnames=ENTETE, delimiter=";")
            w.writeheader()
            for s, r, t, st in lignes:
                w.writerow({"date": "2026-01-02", "site": s, "regle": r, "theme": t, "intitule": f"Règle {r}", "statut_retenu": st, "nb_sources": "2"})
        cols = ["site", "score", "note", "conformes", "non_conformes", "non_applicables", "part_deux_sources_ou_plus"]
        with (dos / "scores.csv").open("w", encoding="utf-8-sig", newline="") as o:
            w = csv.DictWriter(o, fieldnames=cols, delimiter=";")
            w.writeheader()
            w.writerow({"site": "Alpha Shop", "score": 75, "note": "C", "conformes": 3, "non_conformes": 1, "non_applicables": 0, "part_deux_sources_ou_plus": "100 %"})
            w.writerow({"site": "Beta Store", "score": 33, "note": "E", "conformes": 1, "non_conformes": 2, "non_applicables": 1, "part_deux_sources_ou_plus": "100 %"})

    def tearDown(self):
        nettoyer(self.d)

    def lire(self, nom):
        return (self.d / "resultats" / "rapports-2026-01-02" / nom).read_text(encoding="utf-8")

    def test_rapports(self):
        self.assertEqual(lancer(self.d, "scripts/plan_aq.py").returncode, 0)
        r = lancer(self.d, "scripts/generer_rapports.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        alpha, beta, anon, parc = self.lire("alpha.html"), self.lire("beta.html"), self.lire("rapport-parc-anonyme.html"), self.lire("rapport-parc.html")
        self.assertIn("Alpha Shop", alpha)
        self.assertNotIn("Beta Store", alpha)
        self.assertNotIn("Alpha Shop", beta)
        for nom in ("Alpha Shop", "Beta Store"):
            self.assertNotIn(nom, anon)
            self.assertIn(nom, parc)
        self.assertIn("Boutique A", anon)
        for h in (alpha, beta, anon, parc):
            self.assertNotIn("€", h)
            self.assertNotIn("—", h)
        self.assertIn("75 %", alpha)  # le score du baromètre, tel quel


if __name__ == "__main__":
    unittest.main()
