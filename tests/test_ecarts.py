"""Un écart entre sources n'est tranché que par une décision écrite (SPEC CAP-5)."""
import json
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"


class TestEcarts(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        self.f = self.d / "resultats" / "lecture-critique-2026-01-01" / "lecture.json"
        self.f.parent.mkdir(parents=True)

    def tearDown(self):
        nettoyer(self.d)

    def ecrire(self, ecarts):
        self.f.write_text(json.dumps({"Boutique A": {"ecarts": ecarts}}), encoding="utf-8")

    def test_texte_generique_a_verifier_nest_pas_une_decision(self):
        self.ecrire([{"regle": "3", "type": "écart à vérifier", "statut": "NC"}])
        r = lancer(self.d, "scripts/ecarts_sans_decision.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Boutique A : règles 3", r.stdout)

    def test_decision_generale_ecrite(self):
        # la règle 124 a une décision « * » dans ANALYSE_SOURCES
        self.ecrire([{"regle": "124", "type": "écart à vérifier", "statut": "NC"}])
        self.assertEqual(lancer(self.d, "scripts/ecarts_sans_decision.py").returncode, 0)

    def test_decision_propre_au_site(self):
        (self.d / "config" / "decisions.json").write_text(json.dumps({"Boutique A|3": ["faux positif", "C", "pourquoi", "que faire", False]}), encoding="utf-8")
        self.ecrire([{"regle": "3", "type": "écart à vérifier", "statut": "C"}])
        self.assertEqual(lancer(self.d, "scripts/ecarts_sans_decision.py").returncode, 0)

    def test_entree_non_numerique_ignoree(self):
        self.ecrire([{"regle": "Nu", "type": "écart", "statut": "NT"}])
        self.assertEqual(lancer(self.d, "scripts/ecarts_sans_decision.py").returncode, 0)


if __name__ == "__main__":
    unittest.main()
