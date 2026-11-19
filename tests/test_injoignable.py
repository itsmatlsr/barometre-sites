"""Un site qui ne répond pas est « non testé », jamais noté (contrainte de la SPEC)."""
import json
import subprocess
import sys
import unittest

from aide import copie_projet, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"


class TestInjoignable(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS, {"plateforme_par_defaut": "shopify"})

    def tearDown(self):
        nettoyer(self.d)

    def executer(self, code):
        r = subprocess.run([sys.executable, "-c", code], cwd=self.d, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_controles_reseau_site_injoignable(self):
        sortie = self.executer(
            "import json,sys; sys.path.insert(0,'scripts'); import controles_reseau as c\n"
            "class Faux:\n    appels = 0\n"
            "    def requete(self, url, *a, **k):\n        Faux.appels += 1\n        return {'statut': 0, 'erreur': 'DNS'}\n"
            "r = c.controles_site(Faux(), 'https://www.boutique-a.example/')\n"
            "print(json.dumps({'statuts': sorted({x['status'] for x in r}), 'regles': sorted(x['rule_number'] for x in r), 'appels': Faux.appels}))")
        d = json.loads(sortie)
        self.assertEqual(d["statuts"], ["non-testé"])
        self.assertEqual(d["regles"], [135, 197, 198, 209, 217, 218, 219, 220, 221, 222])
        self.assertLessEqual(d["appels"], 2, "la batterie ne doit pas tourner sur un site mort")

    def test_sources_curl_site_injoignable(self):
        for code in (0, 403, 429, 503):
            with self.subTest(code=code):
                self.executer(
                    "import sys; sys.path.insert(0,'scripts'); import sources_curl as s\n"
                    f"s.curl = lambda url, *o: ({{}}, '', url, {code})\n"
                    "sys.argv = ['sources_curl.py']; s.main()")
                f = sorted((self.d / "resultats").glob("sources-*/curl.json"))[-1]
                r = json.loads(f.read_text(encoding="utf-8"))["Boutique A"]
                self.assertEqual(set(r), {"_non_teste"}, r)


if __name__ == "__main__":
    unittest.main()
