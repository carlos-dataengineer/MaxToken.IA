"""Testa os artefatos: página de instalação e pacote de release."""
import os, subprocess, sys, tempfile, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class InstallReport(unittest.TestCase):
    def test_page_is_generated_without_secrets(self):
        out = os.path.join(tempfile.mkdtemp(), "instalacao.html")
        env = dict(os.environ, OMNIROUTE_API_KEY="segredo-xyz", MT_CONFIG="/nao/existe.json",
                   MT_STATE_DIR=tempfile.mkdtemp(), MT_CLAUDE_PROJECTS=tempfile.mkdtemp())
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "install_report.py"), out],
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out, encoding="utf-8") as fh:
            page = fh.read()
        self.assertIn("MaxToken.IA", page)
        self.assertIn("Verificação", page)
        self.assertNotIn("segredo-xyz", page)


class ReleasePackage(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "build_release.sh roda no CI de release (Linux)")
    def test_zip_and_checksum(self):
        if not os.path.isdir(os.path.join(ROOT, ".git")):
            self.skipTest("precisa de um clone git")
        out = tempfile.mkdtemp()
        r = subprocess.run([os.path.join(ROOT, "scripts", "build_release.sh"), out],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        zips = [f for f in os.listdir(out) if f.endswith(".zip")]
        self.assertEqual(len(zips), 1)
        with zipfile.ZipFile(os.path.join(out, zips[0])) as z:
            names = z.namelist()
        self.assertTrue(any(n.endswith("bin/maxtoken") for n in names))
        self.assertTrue(any(n.endswith(".claude-plugin/plugin.json") for n in names))
        self.assertTrue(os.path.exists(os.path.join(out, zips[0] + ".sha256")))


if __name__ == "__main__":
    unittest.main()
