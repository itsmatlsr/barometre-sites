"""Le contrôle des commits bloque données personnelles, secrets et fichiers du dossier --hors (garde-fou du hook pre-commit)."""
import subprocess
import unittest

from aide import copie_projet, lancer, nettoyer

ECRANS = "service,gabarit,url\nBoutique A,Accueil,https://www.boutique-a.example/\n"
# valeurs factices assemblées à l'exécution : le hook ne doit pas les trouver telles quelles dans ce fichier
PERSONNE = "jeanne.martin" + "@" + "boutique-a.fr"
EQUIPE = "equipe-web" + "@" + "boutique-a.fr"
TELEPHONE = "06 12 " + "34 56 78"


class TestVerifierCommit(unittest.TestCase):
    def setUp(self):
        self.d = copie_projet(ECRANS)
        for cmd in (["init", "-q"], ["config", "user.email", "test@exemple.fr"], ["config", "user.name", "Test"],
                    ["add", "-A"], ["commit", "-qm", "départ"]):
            subprocess.run(["git", *cmd], cwd=self.d, check=True, capture_output=True)

    def tearDown(self):
        nettoyer(self.d)

    def indexer(self, chemin, texte):
        f = self.d / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")
        subprocess.run(["git", "add", chemin], cwd=self.d, check=True)
        return lancer(self.d, "scripts/verifier_commit.py")

    def test_rien_a_signaler(self):
        r = self.indexer("notes.md", "Score de la boutique : 66, note C.\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_email_de_personne_bloque(self):
        r = self.indexer("notes.md", f"Écrire à {PERSONNE}\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("jeanne.martin@", r.stdout)

    def test_telephone_bloque(self):
        r = self.indexer("notes.md", f"Appeler le {TELEPHONE}\n")
        self.assertEqual(r.returncode, 1)

    def test_adresse_de_service_admise(self):
        r = self.indexer("notes.md", "Contact : contact@boutique-a.fr, rapports dmarc_rua@relais.fr\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_adresse_confirmee_generique(self):
        (self.d / "config" / "adresses-generiques.txt").write_text(EQUIPE + "\n", encoding="utf-8")
        r = self.indexer("notes.md", f"Écrire à {EQUIPE}\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_secret_bloque(self):
        cle = "ghp_" + "a1B2c3D4e5" * 4  # jeton GitHub factice, assemblé pour ne pas figurer tel quel ici
        r = self.indexer("config/outil.json", f'{{"jeton": "{cle}"}}\n')
        self.assertEqual(r.returncode, 1)
        self.assertIn("secret possible", r.stdout)

    def test_fichier_du_dossier_hors_bloque(self):
        r = self.indexer("dom/accueil.html", "<html></html>\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("hors du dépôt", r.stdout)

    def test_lignes_anciennes_ignorees(self):
        # une adresse déjà versionnée ne bloque pas un commit qui ajoute autre chose au même fichier
        (self.d / "ancien.md").write_text(PERSONNE + "\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.d, check=True)
        subprocess.run(["git", "commit", "-qm", "ancien", "--no-verify"], cwd=self.d, check=True)
        r = self.indexer("ancien.md", f"{PERSONNE}\nnouvelle ligne sans donnée\n")
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
