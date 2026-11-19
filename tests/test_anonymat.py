"""La copie partagée ne laisse passer aucun nom de site, de personne ni d'identifiant (SPEC CAP-8),
et n'efface jamais un dossier qui n'est pas une copie déjà fabriquée."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aide import RACINE, copie_projet, nettoyer

ECRANS = "service,gabarit,url\nBoutique Secrète,Accueil,https://www.boutique-secrete.fr/\n"
CONFIG = {"sites": {"Boutique Secrète": {"prefixe": "BSX"}}}


@unittest.skipUnless((RACINE / "scripts" / "creer_depot_partage.py").exists(), "outil du dépôt d'origine, absent de la copie partagée")
class TestAnonymat(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS, CONFIG)
        (self.d / "config" / "anonymat.json").write_text(json.dumps({"interdits": ["Camille Exemple"]}), encoding="utf-8")
        self.cible = Path(tempfile.mkdtemp(prefix="cible "))

    def tearDown(self):
        nettoyer(self.d)
        nettoyer(self.cible)

    def controler(self):
        code = ("import json,sys; sys.path.insert(0,'scripts'); from pathlib import Path; import creer_depot_partage as c; "
                f"print(json.dumps(c.controler(Path({str(self.cible)!r}))))")
        r = subprocess.run([sys.executable, "-c", code], cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_nom_de_site_dans_un_yaml(self):
        (self.cible / "case.yaml").write_text("expected_outcome: audit de Boutique Secrète\n", encoding="utf-8")
        self.assertTrue(any("Boutique Secrète" in x for x in self.controler()))

    def test_domaine_et_personne(self):
        (self.cible / "notes.md").write_text("voir boutique-secrete.fr, demander à Camille Exemple\n", encoding="utf-8")
        restes = self.controler()
        self.assertTrue(any("boutique-secrete.fr" in x for x in restes))
        self.assertTrue(any("Camille Exemple" in x for x in restes))

    def test_code_court_casse_exacte(self):
        (self.cible / "a.txt").write_text("préfixe BSX\n", encoding="utf-8")
        (self.cible / "b.txt").write_text("le mot absx ou bsx en minuscules n'est pas le préfixe\n", encoding="utf-8")
        restes = self.controler()
        self.assertTrue(any(x.startswith("a.txt") for x in restes))
        self.assertFalse(any(x.startswith("b.txt") for x in restes))

    def test_identifiant_audit_et_binaire(self):
        faux_id = "-".join(["12345678", "aaaa", "4bbb", "8ccc", "1234567890ab"])  # assemblé ici, sinon ce fichier serait bloqué lui-même
        (self.cible / "ids.json").write_text('{"x": "%s"}' % faux_id, encoding="utf-8")
        (self.cible / "image.bin").write_bytes(b"\x89PNG\x00\x00")
        restes = self.controler()
        self.assertTrue(any("identifiant" in x for x in restes))
        self.assertTrue(any("binaire" in x for x in restes))

    def test_copie_propre(self):
        (self.cible / "README.md").write_text("Baromètre qualité des sites, Boutique A sur boutique-a.example\n", encoding="utf-8")
        self.assertEqual(self.controler(), [])

    def test_refuse_un_dossier_sans_rapport(self):
        (self.cible / "precieux.txt").write_text("à garder", encoding="utf-8")
        r = subprocess.run([sys.executable, "scripts/creer_depot_partage.py", str(self.cible), "--sans-commit"],
                           cwd=self.d, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertTrue((self.cible / "precieux.txt").exists())


if __name__ == "__main__":
    unittest.main()
