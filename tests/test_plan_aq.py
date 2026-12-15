"""Le plan d'assurance qualité priorise par gravité, étendue et effort, et projette le score après correction."""
import csv
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique B,Accueil,https://www.boutique-b.example/\n"
ENTETE = ["date", "site", "regle", "theme", "intitule", "statut_retenu"]


class TestPlanAq(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        f = self.d / "resultats" / "barometre-2026-01-02" / "barometre.csv"
        f.parent.mkdir(parents=True)
        lignes = [
            # règle 25 (Données personnelles, étiquette Privacy) : non conforme sur les 2 sites -> gravité 3
            ("Boutique A", "25", "Données personnelles", "non conforme"), ("Boutique B", "25", "Données personnelles", "non conforme"),
            # règle 1 (Contenus) : non conforme sur un seul site
            ("Boutique A", "1", "Contenus", "non conforme"), ("Boutique B", "1", "Contenus", "conforme"),
            ("Boutique A", "2", "Contenus", "conforme"), ("Boutique B", "2", "Contenus", "conforme"),
        ]
        with f.open("w", encoding="utf-8-sig", newline="") as o:
            w = csv.DictWriter(o, fieldnames=ENTETE, delimiter=";")
            w.writeheader()
            for site, regle, theme, statut in lignes:
                w.writerow({"date": "2026-01-02", "site": site, "regle": regle, "theme": theme, "intitule": f"Règle {regle}", "statut_retenu": statut})

    def tearDown(self):
        nettoyer(self.d)

    def lire(self, nom):
        f = self.d / "resultats" / "plan-aq-2026-01-02" / nom
        return list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))

    def test_priorites_et_projection(self):
        r = lancer(self.d, "scripts/plan_aq.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        actions = self.lire("actions.csv")
        self.assertEqual([a["regle"] for a in actions], ["25", "1"])  # la plus grave et la plus étendue d'abord
        self.assertEqual((actions[0]["gravite"], actions[0]["sites_touches"]), ("3", "2"))
        self.assertEqual(actions[1]["sites"], "Boutique A")
        self.assertNotIn("euros_ht", actions[0])  # le plan reste en jours : aucun montant en euros
        proj = {p["site"]: p for p in self.lire("projection.csv")}
        self.assertEqual(proj["Boutique A"]["score_actuel"], "33")  # 1 conforme sur 3 tranchées
        # gravité 3 × 2 sites ÷ effort 2 = 3 : P3 ; sur un si petit parc, rien n'atteint P1 ni P2, donc rien n'est projeté
        self.assertEqual([a["priorite"] for a in actions], ["P3", "P3"])
        self.assertEqual((proj["Boutique A"]["score_apres_P1"], proj["Boutique A"]["score_apres_P1_P2"]), ("33", "33"))

    def test_sans_barometre(self):
        (self.d / "resultats" / "barometre-2026-01-02" / "barometre.csv").unlink()
        self.assertEqual(lancer(self.d, "scripts/plan_aq.py").returncode, 2)


if __name__ == "__main__":
    unittest.main()
