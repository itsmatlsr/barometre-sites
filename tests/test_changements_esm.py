"""La feuille de route d'eServices Manager ne liste que les statuts qui changent, et jamais un audit du robot comme cible."""
import csv
import json
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"
ENTETE = ["date", "site", "regle", "intitule", "statut_retenu", "decision_et_raison", "determinant", "audit_esm"]
ROBOT, SCRIPTS = "https://esm.example/audits/robot-a", "https://esm.example/audits/scripts-a"


def ecrire(chemin, lignes):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ENTETE, delimiter=";")
        w.writeheader()
        for site, regle, statut, audits in lignes:
            w.writerow({"date": "2026-01-02", "site": site, "regle": regle, "intitule": f"Règle {regle}", "statut_retenu": statut,
                        "decision_et_raison": f"décision {regle}", "determinant": "", "audit_esm": audits})


class TestChangementsEsm(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        (self.d / "referentiel" / "audits-esm.json").write_text(json.dumps(
            {"base": "https://esm.example/audits/", "basics": {"Boutique A": "robot-a"}, "scripts": {"Boutique A": "scripts-a"}}),
            encoding="utf-8")
        ecrire(self.d / "resultats" / "esm-report-2026-01-01" / "barometre.csv", [
            ("Boutique A", "3", "non conforme", f"{ROBOT} ; {SCRIPTS}"),
            ("Boutique A", "159", "non conforme", ROBOT),
            ("Boutique A", "200", "conforme", SCRIPTS)])
        ecrire(self.d / "resultats" / "barometre-2026-01-02" / "barometre.csv", [
            ("Boutique A", "3", "conforme", f"{ROBOT} ; {SCRIPTS}"),
            ("Boutique A", "159", "conforme", ROBOT),
            ("Boutique A", "200", "conforme", SCRIPTS)])

    def tearDown(self):
        nettoyer(self.d)

    def feuille(self):
        f = self.d / "resultats" / "barometre-2026-01-02" / "esm-a-reporter.csv"
        return list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))

    def test_seuls_les_changements_et_jamais_le_robot(self):
        r = lancer(self.d, "scripts/changements_esm.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        lignes = {l["regle"]: l for l in self.feuille()}
        self.assertEqual(set(lignes), {"3", "159"})  # la règle 200 n'a pas changé
        self.assertEqual((lignes["3"]["ancien"], lignes["3"]["nouveau"], lignes["3"]["audit_esm"]), ("NC", "C", SCRIPTS))
        self.assertEqual((lignes["159"]["audit_esm"], lignes["159"]["famille"]), ("", "à trouver"))
        self.assertIn("1 sans audit à nous", r.stdout)

    def test_enregistrer_fait_de_la_version_du_jour_la_reference(self):
        self.assertEqual(lancer(self.d, "scripts/changements_esm.py", "--enregistrer").returncode, 0)
        self.assertTrue((self.d / "resultats" / "esm-report-2026-01-02" / "barometre.csv").exists())
        r = lancer(self.d, "scripts/changements_esm.py")
        self.assertIn("0 statut(s) à reporter", r.stdout)
        self.assertEqual(self.feuille(), [])

    def test_sans_reference(self):
        (self.d / "resultats" / "esm-report-2026-01-01" / "barometre.csv").unlink()
        self.assertEqual(lancer(self.d, "scripts/changements_esm.py").returncode, 2)


if __name__ == "__main__":
    unittest.main()
