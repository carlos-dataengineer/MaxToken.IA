import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "skills", "model-router", "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from classify import classify            # noqa: E402
from project_profile import profile      # noqa: E402

def write(path, text):
    with open(path, "w") as fh:
        fh.write(text)


HOOK = os.path.join(ROOT, "scripts", "router_hook.py")


def hook(event, payload, **env):
    e = dict(os.environ, **env)
    r = subprocess.run([sys.executable, "-I", HOOK, event], input=json.dumps(payload),
                       capture_output=True, text=True, encoding="utf-8", env=e, check=True)
    return json.loads(r.stdout) if r.stdout.strip() else None


class Classify(unittest.TestCase):
    def test_trivial(self):
        self.assertEqual(classify("oi, tudo bem?")["level"], "L1")

    def test_boilerplate_goes_cheap(self):
        self.assertEqual(classify("crie testes pytest para o módulo de pedidos seguindo o padrão existente")["model"], "haiku")

    def test_compare_goes_sonnet(self):
        self.assertEqual(classify("compare REST vs GraphQL para nosso app mobile e recomende")["model"], "sonnet")

    def test_hard_goes_opus(self):
        r = classify("tem um bug de race condition no worker async em produção, investigue a causa raiz")
        self.assertEqual(r["model"], "opus")

    def test_guard_never_haiku_for_security(self):
        self.assertNotEqual(classify("revise a segurança do login")["model"], "haiku")


class Profile(unittest.TestCase):
    def test_small_project_uses_sonnet_floor(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.py"), "print(1)\n")
            p = profile(d)
            self.assertEqual(p["level"], "L1")
            self.assertEqual(p["main_model"], "sonnet")

    def test_sensitive_project_raises_level(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "payments"))
            for i in range(30):
                write(os.path.join(d, "payments", f"m{i}.py"), "x=1\n" * 200)
            write(os.path.join(d, "Dockerfile"), "FROM python\n")
            self.assertIn(profile(d)["level"], ("L3", "L4", "L5"))


class Hooks(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp()

    def test_prompt_hint(self):
        out = hook("prompt", {"prompt": "resuma este parágrafo"}, MT_MAIN_MODEL="sonnet", MT_STATE_DIR=self.state)
        self.assertIn("[router]", out["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("systemMessage", out)

    def test_fallback_always_warns(self):
        out = hook("prompt", {"prompt": "oi"}, MT_MODE="fallback", ANTHROPIC_MODEL="auto/coding", MT_STATE_DIR=self.state)
        self.assertIn("Fora do Claude", out["systemMessage"])
        with tempfile.TemporaryDirectory() as d:
            out = hook("session-start", {"cwd": d}, MT_MODE="fallback", MT_STATE_DIR=self.state)
            self.assertIn("NAO esta usando o Claude", out["systemMessage"])

    def test_limit_marker(self):
        hook("limit", {"session_id": "s"}, MT_RUN_ID="r1", MT_STATE_DIR=self.state)
        self.assertTrue(os.path.exists(os.path.join(self.state, "limit-r1.json")))

    def test_bad_input_never_breaks(self):
        r = subprocess.run([sys.executable, "-I", HOOK, "prompt"], input="not json",
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
