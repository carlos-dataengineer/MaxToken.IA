"""Testa o coletor de uso e o servidor do painel."""
import json, os, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")


def assistant(mid, model, ts, inp=10, out=100, cr=1000, cw=50, cwd="/x/proj", side=False):
    return json.dumps({"type": "assistant", "sessionId": "s1", "cwd": cwd, "isSidechain": side,
                       "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts)),
                       "message": {"id": mid, "model": model, "usage": {
                           "input_tokens": inp, "output_tokens": out,
                           "cache_read_input_tokens": cr, "cache_creation_input_tokens": cw}}})


class Usage(unittest.TestCase):
    def setUp(self):
        self._env = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self._env)))
        self.tmp = tempfile.mkdtemp()
        self.proj = os.path.join(self.tmp, "projects", "p")
        os.makedirs(self.proj)
        self.state = os.path.join(self.tmp, "state")
        os.environ.update(MT_CLAUDE_PROJECTS=os.path.join(self.tmp, "projects"), MT_STATE_DIR=self.state,
                          MT_CONFIG=os.path.join(self.tmp, "cfg.json"))
        sys.path.insert(0, SCRIPTS)
        import importlib, usage
        self.u = importlib.reload(usage)

    def write(self, lines):
        with open(os.path.join(self.proj, "s1.jsonl"), "w") as fh:
            fh.write("\n".join(lines) + "\n")

    def test_dedupes_repeated_message_ids(self):
        now = time.time()
        self.write([assistant("m1", "claude-opus-5-5", now - 60)] * 3 + [assistant("m2", "claude-haiku-5-5", now - 30)])
        s = self.u.summarize(range_h=24, probe=False)
        self.assertEqual(s["totals"]["calls"], 2)

    def test_cost_uses_cache_multipliers(self):
        r = {"model": "claude-opus-5-5", "in": 1_000_000, "out": 0, "cr": 1_000_000, "cw": 0, "cw1h": 0}
        self.assertAlmostEqual(self.u.cost(r, {"pricing": {}}), 4.0 + 0.4)

    def test_budget_calibrates_from_observed_limit(self):
        now = time.time()
        self.write([assistant(f"m{i}", "claude-opus-5-5", now - 3600 + i, inp=100_000) for i in range(5)])
        os.makedirs(self.state, exist_ok=True)
        with open(os.path.join(self.state, "events.jsonl"), "w") as fh:
            fh.write(json.dumps({"ts": now, "event": "limit"}) + "\n")
        s = self.u.summarize(range_h=24, probe=False)
        self.assertTrue(s["budget"]["calibrated"])
        self.assertGreater(s["budget"]["5h_usd"], 0)

    def test_insights_flag_missing_reserve(self):
        self.write([assistant("m1", "claude-opus-5-5", time.time() - 10)])
        s = self.u.summarize(range_h=24, probe=True)  # OmniRoute não está rodando nos testes
        self.assertTrue(any("Reserva" in i["title"] for i in s["insights"]))
        self.assertFalse(s["fallback_ready"])

    def test_gains_routing_cache_and_reserves(self):
        now = time.time()
        self.write([
            assistant("a", "claude-haiku-5-5", now - 50, inp=1_000_000, out=0, cr=0, cw=0),
            assistant("b", "claude-opus-5-5", now - 40, inp=0, out=0, cr=1_000_000, cw=0),
            assistant("c", "glm-5.2", now - 30, inp=1_000_000, out=0, cr=0, cw=0),
        ])
        g = self.u.summarize(range_h=24, probe=False)["gains"]
        # haiku: 1M de entrada custaria US$ 4 no Opus e custou US$ 0,10
        self.assertAlmostEqual(g["routing_usd"], 3.9, places=6)
        # opus: 1M de leitura de cache economiza 90% de US$ 4
        self.assertAlmostEqual(g["cache_usd"], 3.6, places=6)
        # glm: atendido fora do Claude, valorado pelo preço de referência
        self.assertEqual(g["reserve_calls"], 1)
        self.assertAlmostEqual(g["reserve_usd"], 4.0, places=6)
        self.assertTrue(any(m["model"] == "glm-5.2" and m["reserve"] for m in g["models"]))

    def test_rolling_window_series(self):
        now = 10 * 3600.0
        recs = [{"ts": 3600.0, "usd": 1.0}, {"ts": 2 * 3600.0, "usd": 2.0}, {"ts": 8 * 3600.0, "usd": 4.0}]
        w = self.u.rolling_window(recs, now, range_h=10)
        by_t = dict(zip([w["start"] + i * w["step"] for i in range(len(w["values"]))], w["values"]))
        self.assertAlmostEqual(by_t[3 * 3600.0], 3.0)     # 1 + 2 dentro da janela
        self.assertAlmostEqual(by_t[7 * 3600.0], 2.0)     # janela [2h, 7h]: a resposta da 1h já saiu
        self.assertAlmostEqual(by_t[8 * 3600.0], 4.0)     # janela [3h, 8h]: só a das 8h

    def test_project_filter_heatmap_session_and_csv(self):
        now = time.time()
        self.write([assistant("a", "claude-opus-5-5", now - 100, cwd="/x/alfa"),
                    assistant("b", "claude-haiku-5-5", now - 50, cwd="/x/beta")])
        s = self.u.summarize(range_h=24, probe=False, project="alfa")
        self.assertEqual(s["projects"], ["alfa", "beta"])
        self.assertEqual(s["totals"]["calls"], 1)
        self.assertEqual(sum(map(sum, s["heatmap"]["tokens"])), 10 + 100 + 1000 + 50)
        self.assertEqual(len(self.u.session_detail("s1")["calls"]), 2)
        csv_text = self.u.export_csv(24, project="beta")
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        self.assertIn("claude-haiku-5-5", csv_text)

    def test_live_and_efficiency(self):
        now = time.time()
        self.write([assistant("a", "claude-sonnet-5-5", now - 30, inp=100, out=100, cr=9000, cw=100),
                    assistant("b", "claude-haiku-5-5", now - 90, inp=100, out=100, cr=9000, cw=100)])
        lv = self.u.live()
        self.assertEqual(len(lv["recent"]), 2)
        self.assertEqual(lv["recent"][0]["model"], "claude-sonnet-5-5")       # mais recente primeiro
        self.assertEqual(sum(sum(v) for v in lv["per_minute"]["series"].values()), 2 * 9300)
        self.assertGreater(lv["tokens_per_min"], 0)
        s = self.u.summarize(range_h=24, probe=False)
        e = s["efficiency"]
        self.assertTrue(0 <= e["score"] <= 100)
        self.assertIn(e["grade"], "ABCDE")
        self.assertIn("previous", s)

    def test_empty(self):
        s = self.u.summarize(range_h=24, probe=False)
        self.assertTrue(s["empty"])

    def test_demo_generator(self):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.u.make_demo(os.path.join(self.tmp, "demo"))
        os.environ["MT_CLAUDE_PROJECTS"] = os.path.join(self.tmp, "demo", "projects")
        os.environ["MT_STATE_DIR"] = os.path.join(self.tmp, "demo", "state")
        s = self.u.summarize(range_h=168, probe=False)
        self.assertGreater(s["totals"]["calls"], 100)
        self.assertTrue(s["routing"]["levels"])


class Server(unittest.TestCase):
    def test_serves_page_and_api(self):
        with socket.socket() as so:
            so.bind(("127.0.0.1", 0)); port = so.getsockname()[1]
        env = dict(os.environ, MT_CLAUDE_PROJECTS=tempfile.mkdtemp(), MT_STATE_DIR=tempfile.mkdtemp(),
                   NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        p = subprocess.Popen([sys.executable, "-I", os.path.join(SCRIPTS, "dashboard.py"), "--port", str(port)],
                             env=env, stdout=subprocess.DEVNULL)
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(50):
                try:
                    page = opener.open(f"http://127.0.0.1:{port}/", timeout=2).read().decode()
                    break
                except OSError:
                    time.sleep(0.1)
            self.assertIn("Painel de tokens", page)
            data = json.loads(opener.open(f"http://127.0.0.1:{port}/api/summary?range=24h", timeout=10).read())
            self.assertTrue(data["empty"])
            self.assertEqual(data["range_h"], 24)
            csv_resp = opener.open(f"http://127.0.0.1:{port}/api/export.csv?range=24h", timeout=10)
            self.assertIn("text/csv", csv_resp.headers["Content-Type"])
            bad = urllib.request.Request(f"http://127.0.0.1:{port}/api/summary", headers={"Host": "evil.example"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                opener.open(bad, timeout=10)
            self.assertEqual(ctx.exception.code, 403)
        finally:
            p.terminate(); p.wait()


if __name__ == "__main__":
    unittest.main()
