"""Le passage ESM : un audit par boutique, seulement les règles tranchées, la priorité en commentaire, le score attendu = le taux."""
import csv
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\nBoutique B,Accueil,https://www.boutique-b.example/\n"
ENTETE = ["date", "site", "regle", "theme", "intitule", "statut_retenu", "decision_et_raison", "determinant"]


class TestPassageEsm(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        self.dos = self.d / "resultats" / "barometre-2026-01-02"
        self.dos.mkdir(parents=True)
        lignes = [
            ("Boutique A", "25", "Données personnelles", "non conforme"), ("Boutique B", "25", "Données personnelles", "non conforme"),
            ("Boutique A", "1", "Contenus", "conforme"), ("Boutique B", "1", "Contenus", "conforme"),
            ("Boutique A", "2", "Contenus", "non applicable"), ("Boutique B", "2", "Contenus", "non testé"),
            ("Boutique A", "3", "Contenus", "conforme"), ("Boutique B", "3", "Contenus", ""),
        ]
        with (self.dos / "barometre.csv").open("w", encoding="utf-8-sig", newline="") as o:
            w = csv.DictWriter(o, fieldnames=ENTETE, delimiter=";")
            w.writeheader()
            for site, regle, theme, statut in lignes:
                w.writerow({"date": "2026-01-02", "site": site, "regle": regle, "theme": theme, "intitule": f"Règle {regle}",
                            "statut_retenu": statut, "decision_et_raison": "", "determinant": f"constat {regle}"})

    def tearDown(self):
        nettoyer(self.d)

    def lire(self, nom):
        return list(csv.DictReader((self.dos / nom).read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))

    def test_un_audit_par_boutique(self):
        self.assertEqual(lancer(self.d, "scripts/plan_aq.py").returncode, 0)
        r = lancer(self.d, "scripts/passage_esm.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        lignes = self.lire("esm-passage.csv")
        self.assertEqual({l["audit"] for l in lignes}, {"Boutique A, Baromètre du 02/01/2026", "Boutique B, Baromètre du 02/01/2026"})
        # non testé et statut vide restent hors de l'audit, comme hors du taux
        self.assertEqual(sorted((l["site"], l["regle"]) for l in lignes if l["site"] == "Boutique B"), [("Boutique B", "1"), ("Boutique B", "25")])
        nc = next(l for l in lignes if l["site"] == "Boutique A" and l["regle"] == "25")
        self.assertEqual((nc["critere"], nc["resultat"]), ("opquast-25", "Non conforme"))
        self.assertTrue(nc["commentaire"].startswith("Priorité P"), nc["commentaire"])
        self.assertNotIn("€", "".join(l["commentaire"] for l in lignes))
        resume = {s["site"]: s for s in self.lire("esm-passage-resume.csv")}
        self.assertEqual((resume["Boutique A"]["taux_attendu"], resume["Boutique A"]["note_attendue"]), ("66.7", "C"))  # 2 C sur 3 tranchées

    def test_sans_barometre(self):
        (self.dos / "barometre.csv").unlink()
        self.assertEqual(lancer(self.d, "scripts/passage_esm.py").returncode, 2)


if __name__ == "__main__":
    unittest.main()
