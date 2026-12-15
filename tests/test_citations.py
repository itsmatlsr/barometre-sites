"""verifier_citations.py vérifie chaque lecture contre les fichiers de son propre passage : une preuve d'un passage
précédent, ou lue avant que les textes soient relevés à nouveau, garde la vérification faite à sa date."""
import json
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"


class TestCitations(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        self.hors = self.d / "hors"
        (self.hors / "textes").mkdir(parents=True)
        (self.hors / "textes" / "Boutique_A__cgv.txt").write_text("Les frais de retour sont offerts au client.", encoding="utf-8")
        self.ancien = self.d / "resultats" / "sources-2026-01-01" / "lecture_ia_lot1.json"
        self.recent = self.d / "resultats" / "sources-2026-01-02" / "lecture_ia_lot1.json"
        for f, citation, verif in ((self.ancien, "« Texte retiré du site depuis »", "citation vérifiée"),
                                   (self.recent, "« Les frais de retour sont offerts »", None)):
            f.parent.mkdir(parents=True)
            v = ["C", f"{citation} (Boutique_A__cgv.txt)", "lecture"] + ([verif] if verif else [])
            f.write_text(json.dumps({"Boutique A": {"52": v}}), encoding="utf-8")

    def tearDown(self):
        nettoyer(self.d)

    def test_seul_le_dernier_passage_est_reverifie(self):
        r = lancer(self.d, "scripts/verifier_citations.py", str(self.hors / "textes"))
        self.assertEqual(r.returncode, 0, r.stderr)
        ancien = json.loads(self.ancien.read_text(encoding="utf-8"))["Boutique A"]["52"]
        recent = json.loads(self.recent.read_text(encoding="utf-8"))["Boutique A"]["52"]
        self.assertEqual(ancien[3], "citation vérifiée")  # pas revérifiée contre les textes du jour
        self.assertEqual(recent[3], "citation vérifiée")
        self.assertIn("passage précédent", r.stdout)

    def test_textes_releves_depuis_la_lecture(self):
        # textes relevés à nouveau le lendemain de la lecture : ce ne sont plus ceux qu'elle a lus, rien n'est revérifié
        (self.d / "resultats" / "releve-2026-01-03").mkdir(parents=True)
        v = json.loads(self.recent.read_text(encoding="utf-8"))
        v["Boutique A"]["52"] = ["C", "« Texte lu le 2 janvier » (Boutique_A__cgv.txt)", "lecture", "citation vérifiée"]
        self.recent.write_text(json.dumps(v), encoding="utf-8")
        r = lancer(self.d, "scripts/verifier_citations.py", str(self.hors / "textes"))
        self.assertEqual(r.returncode, 0, r.stderr)
        recent = json.loads(self.recent.read_text(encoding="utf-8"))["Boutique A"]["52"]
        self.assertEqual(recent[3], "citation vérifiée")  # pas marquée « introuvable » contre les textes du 3
        self.assertIn("relevés depuis", r.stdout)

    def test_dossier_plus_recent_sans_lecture(self):
        # un passage partiel (curl seul) crée un dossier plus récent sans lecture : le passage en cours reste vérifié
        (self.d / "resultats" / "sources-2026-01-03").mkdir(parents=True)
        (self.d / "resultats" / "sources-2026-01-03" / "curl.json").write_text("{}", encoding="utf-8")
        r = lancer(self.d, "scripts/verifier_citations.py", str(self.hors / "textes"))
        self.assertEqual(r.returncode, 0, r.stderr)
        recent = json.loads(self.recent.read_text(encoding="utf-8"))["Boutique A"]["52"]
        self.assertEqual(recent[3], "citation vérifiée")


if __name__ == "__main__":
    unittest.main()
