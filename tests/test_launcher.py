"""Testa o lançador ponta a ponta com um `claude` falso e um OmniRoute falso
(servidor HTTP local). No Linux/macOS usa bin/maxtoken; no Windows, bin/maxtoken.cmd."""
import http.server, json, os, stat, subprocess, sys, tempfile, threading, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOWS = os.name == "nt"
LAUNCHER = os.path.join(ROOT, "bin", "maxtoken.cmd" if WINDOWS else "maxtoken")
HOOK = os.path.join(ROOT, "scripts", "router_hook.py")

# `claude` falso em Python (roda igual em qualquer sistema)
FAKE = """import os, subprocess, sys
e = os.environ.get
print(f"CALL args=[{' '.join(sys.argv[1:])}] mode={e('MT_MODE')} model={e('ANTHROPIC_MODEL', '')} "
      f"base={e('ANTHROPIC_BASE_URL', '')} haiku={e('ANTHROPIC_DEFAULT_HAIKU_MODEL', '')} "
      f"apikey={e('ANTHROPIC_API_KEY') or 'none'} advisor_off={e('CLAUDE_CODE_DISABLE_ADVISOR_TOOL', '0')}", flush=True)
if e("MT_MODE") == "claude" and e("SIMULATE_LIMIT"):
    subprocess.run([sys.executable, "-I", %r, "limit", e("SIMULATE_LIMIT")], input='{"session_id":"x"}', text=True, encoding="utf-8")
""" % HOOK


def omniroute(models):
    body = json.dumps({"data": [{"id": m} for m in models]}).encode()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Launcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        fake_py = os.path.join(self.tmp, "fake_claude.py")
        with open(fake_py, "w", encoding="utf-8") as fh:
            fh.write(FAKE)
        if WINDOWS:
            self.fake = os.path.join(self.tmp, "claude.cmd")
            with open(self.fake, "w") as fh:
                fh.write(f'@"{sys.executable}" "{fake_py}" %*\n')
        else:
            self.fake = os.path.join(self.tmp, "claude")
            with open(self.fake, "w") as fh:
                fh.write(f"#!/bin/sh\nexec '{sys.executable}' '{fake_py}' \"$@\"\n")
            os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IEXEC)
        self.cfg = os.path.join(self.tmp, "config.json")
        self.env = dict(os.environ, CLAUDE_BIN=self.fake, MT_STATE_DIR=os.path.join(self.tmp, "st"),
                        MT_CONFIG=self.cfg, MT_CLAUDE_PROJECTS=os.path.join(self.tmp, "proj"), MT_NOTIFY="0",
                        NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        for k in ("OMNIROUTE_API_KEY", "MT_MODEL", "MT_FALLBACK", "MT_FALLBACK_MODEL", "OMNIROUTE_URL", "ANTHROPIC_API_KEY"):
            self.env.pop(k, None)

    def run_launcher(self, *args, **env):
        return subprocess.run([LAUNCHER, *args], cwd=self.tmp, env=dict(self.env, **env), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)

    def with_gateway(self, models=("glm-5.2",), reserves=None):
        srv = omniroute(models)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = f"http://127.0.0.1:{srv.server_port}"
        cfg = {"omniroute_url": url + "/v1"}
        if reserves:
            cfg["reserves"] = reserves
        with open(self.cfg, "w") as fh:
            json.dump(cfg, fh)
        return url

    def test_normal_run_stays_on_claude(self):
        r = self.run_launcher("-p", "oi")
        self.assertIn("args=[--model sonnet -p oi] mode=claude", r.stdout)
        self.assertEqual(r.stdout.count("CALL"), 1)

    def test_forced_model(self):
        self.assertIn("--model opus", self.run_launcher(MT_MODEL="opus").stdout)

    def test_version_and_subcommands(self):
        self.assertIn("maxtoken 0.", self.run_launcher("version").stdout)

    def test_limit_without_key_does_not_leave_claude(self):
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit")
        self.assertEqual(r.stdout.count("CALL"), 1)
        self.assertIn("limite de uso do Claude", r.stderr)
        self.assertIn("OMNIROUTE_API_KEY", r.stderr)
        self.assertIn("deve liberar em", r.stderr)

    def test_limit_with_fallback_off(self):
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="off", OMNIROUTE_API_KEY="k")
        self.assertEqual(r.stdout.count("CALL"), 1)

    def test_limit_switches_to_omniroute_and_warns(self):
        url = self.with_gateway()
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k",
                              ANTHROPIC_API_KEY="sk-ant-secreta")
        self.assertEqual(r.stdout.count("CALL"), 2, r.stderr)
        second = r.stdout.splitlines()[-1]
        self.assertIn("args=[--continue] mode=fallback model=auto/coding:free", second)
        self.assertIn(f"base={url} ", second)            # /v1 removido
        self.assertIn("apikey=none", second)              # ANTHROPIC_API_KEY não vaza para a reserva
        self.assertIn("advisor_off=1", second)
        self.assertIn("NÃO-Claude", r.stderr)             # regra 3: aviso sempre presente
        with open(os.path.join(self.tmp, "st", "fallback.json")) as fh:
            st = json.load(fh)
        self.assertEqual(st["model"], "auto/coding:free")

    def test_server_error_also_offers_fallback(self):
        self.with_gateway()
        r = self.run_launcher(SIMULATE_LIMIT="server_error", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k")
        self.assertIn("indisponível", r.stderr)
        self.assertEqual(r.stdout.count("CALL"), 2)

    def test_missing_reserve_is_skipped(self):
        self.with_gateway(models=("glm-5.2", "kimi-k3"), reserves=[
            {"name": "não existe", "model": "modelo-fantasma", "role": "principal", "free": True, "priority": 1},
            {"name": "Kimi", "model": "kimi-k3", "role": "principal", "free": True, "priority": 2}])
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k")
        self.assertIn("model=kimi-k3", r.stdout.splitlines()[-1])

    def test_paid_reserve_is_blocked_by_default(self):
        self.with_gateway(models=("gpt-pago",), reserves=[
            {"name": "Paga", "model": "gpt-pago", "role": "principal", "free": False}])
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k")
        self.assertEqual(r.stdout.count("CALL"), 1)          # não sai do Claude
        self.assertIn("só há reservas pagas", r.stderr)

    def test_paid_reserve_with_authorization_warns(self):
        url = self.with_gateway(models=("gpt-pago",), reserves=[
            {"name": "Paga", "model": "gpt-pago", "role": "principal", "free": False}])
        with open(self.cfg) as fh:
            cfg = json.load(fh)
        cfg["allow_paid_fallback"] = True
        with open(self.cfg, "w") as fh:
            json.dump(cfg, fh)
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k")
        self.assertIn("model=gpt-pago", r.stdout.splitlines()[-1])
        self.assertIn("reserva é PAGA", r.stderr)
        self.assertTrue(url)

    def test_priority_orders_reserves(self):
        self.with_gateway(models=("a", "b"), reserves=[
            {"name": "B", "model": "b", "free": True, "priority": 20},
            {"name": "A", "model": "a", "free": True, "priority": 5}])
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k")
        self.assertIn("model=a ", r.stdout.splitlines()[-1])

    def test_new_session_mode(self):
        self.with_gateway()
        r = self.run_launcher(SIMULATE_LIMIT="rate_limit", MT_FALLBACK="auto", OMNIROUTE_API_KEY="k",
                              MT_FALLBACK_RESUME="new")
        self.assertIn("args=[] mode=fallback", r.stdout.splitlines()[-1])


class Installer(unittest.TestCase):
    @unittest.skipIf(WINDOWS, "install.sh é para Linux/macOS")
    def test_dry_run_changes_nothing(self):
        d = tempfile.mkdtemp()
        r = subprocess.run([os.path.join(ROOT, "install.sh"), "--dry-run"], env=dict(os.environ, PREFIX=d),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ln -sf", r.stdout)
        self.assertEqual(os.listdir(d), [])

    @unittest.skipUnless(WINDOWS, "install.ps1 é para Windows")
    def test_powershell_dry_run_changes_nothing(self):
        d = os.path.join(tempfile.mkdtemp(), "bin")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            os.path.join(ROOT, "install.ps1"), "-DryRun"], env=dict(os.environ, PREFIX=d),
                           capture_output=True, text=True, errors="replace", timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("maxtoken.cmd", r.stdout)
        self.assertIn("simulacao", r.stdout)
        self.assertFalse(os.path.exists(d))


class Doctor(unittest.TestCase):
    def test_detects_plugin_from_official_registry(self):
        cfg = tempfile.mkdtemp()
        os.makedirs(os.path.join(cfg, "plugins"))
        with open(os.path.join(cfg, "plugins", "installed_plugins.json"), "w") as fh:
            json.dump({"version": 2, "plugins": {"maxtoken@maxtoken-marketplace": [
                {"scope": "user", "version": "0.1.0", "installPath": "/x"}]}}, fh)
        env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg, MT_CONFIG="/nao/existe.json",
                   MT_STATE_DIR=tempfile.mkdtemp(), MT_CLAUDE_PROJECTS=tempfile.mkdtemp())
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "doctor.py"), "--json"],
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        rep = json.loads(r.stdout)
        self.assertTrue(rep["plugin_installed"])
        self.assertEqual(rep["plugin"]["version"], "0.1.0")

    def test_json_report_has_no_secrets(self):
        env = dict(os.environ, OMNIROUTE_API_KEY="segredo-123", MT_CONFIG="/nao/existe.json",
                   MT_STATE_DIR=tempfile.mkdtemp(), MT_CLAUDE_PROJECTS=tempfile.mkdtemp())
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "doctor.py"), "--json"],
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("segredo-123", r.stdout)
        rep = json.loads(r.stdout)
        self.assertTrue(rep["omniroute"]["key_configured"])
        self.assertIn("problems", rep)


if __name__ == "__main__":
    unittest.main()
