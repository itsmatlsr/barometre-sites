"""Fusion des lectures IA de plusieurs passages (lecture_critique.fusionner_lectures) : le passage le plus récent
l'emporte, mais une réponse sans verdict (NT) n'efface jamais un C, NC ou NA d'un passage précédent (règles 56 et 162)."""
import json
import subprocess
import sys
import unittest

from aide import copie_projet, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"
FUSION = ("import json, sys; sys.path.insert(0, 'scripts'); from pathlib import Path; import lecture_critique as l; "
          "print(json.dumps(l.fusionner_lectures('lecture_visuelle_lot*.json', Path('.').resolve())))")


class TestLectures(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)

    def tearDown(self):
        nettoyer(self.d)

    def lot(self, date, nom, regles):
        f = self.d / "resultats" / f"sources-{date}" / nom
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"Boutique A": regles}), encoding="utf-8")

    def test_nt_recent_ne_efface_pas_un_verdict(self):
        self.lot("2026-01-01", "lecture_visuelle_lot1.json", {"56": ["NC", "capture: récapitulatif sans taxes"], "162": ["C", "capture"], "7": ["C", "capture"], "9": ["NA", "capture"]})
        self.lot("2026-01-02", "lecture_visuelle_lot1.json", {"56": ["NT", "capture absente"], "162": ["NT", ""], "7": ["NC", "capture: défaut"], "9": ["", "sans réponse"]})
        self.lot("2026-01-02", "lecture_visuelle_lot2.json", {"8": ["C", "capture"]})
        self.lot("2026-01-02", "lecture_visuelle_lot10.json", {"8": ["NT", "lot relancé sans capture"]})
        r = subprocess.run([sys.executable, "-c", FUSION], cwd=self.d, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        f = json.loads(r.stdout)["Boutique A"]
        self.assertEqual(f["56"][0], "NC")  # décision du passage précédent gardée
        self.assertEqual(f["162"][0], "C")
        self.assertEqual(f["7"][0], "NC")   # un verdict du passage en cours l'emporte
        self.assertEqual(f["9"][0], "NA")   # une réponse vide non plus
        self.assertEqual(f["8"][0], "C")    # lot10 lu après lot2, et son NT n'efface rien


if __name__ == "__main__":
    unittest.main()
