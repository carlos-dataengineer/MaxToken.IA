#!/usr/bin/env python3
"""Servidor local do painel de tokens. Só escuta em 127.0.0.1.

Uso: python3 dashboard.py [--port 8787] [--open]
"""
import json, os, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage  # noqa: E402

PAGE = os.path.join(HERE, "..", "dashboard", "index.html")
RANGES = {"24h": 24, "7d": 168, "30d": 720}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        """Só atende pedidos endereçados ao próprio computador. Bloqueia páginas externas que
        tentem ler o painel via DNS rebinding (o navegador manda o Host do site atacante)."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in ("127.0.0.1", "localhost", "::1")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            with open(PAGE, "rb") as fh:
                return self._send(200, fh.read(), "text/html; charset=utf-8")
        q = parse_qs(url.query)
        h = RANGES.get((q.get("range") or ["7d"])[0], 168)
        project = (q.get("project") or [None])[0] or None
        if url.path == "/api/live":
            try:
                since = float((q.get("since") or ["0"])[0])
            except ValueError:
                since = 0.0
            return self._send(200, json.dumps(usage.live(since=since), default=str).encode(), "application/json")
        if url.path == "/api/session":
            sid = (q.get("id") or [""])[0]
            return self._send(200, json.dumps(usage.session_detail(sid), default=str).encode(), "application/json")
        if url.path == "/api/export.csv":
            body = usage.export_csv(range_h=h, project=project).encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="maxtoken-uso.csv"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if url.path == "/api/summary":
            try:
                data = usage.summarize(range_h=h, project=project)
            except Exception as e:  # noqa: BLE001
                return self._send(500, json.dumps({"error": repr(e)}).encode(), "application/json")
            return self._send(200, json.dumps(data, default=str).encode(), "application/json")
        self._send(404, b"not found", "text/plain")

    def log_message(self, *a):
        pass


def main():
    port = int(os.environ.get("MT_DASHBOARD_PORT", "8787"))
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"▶ Painel MaxToken.IA em {url}  (Ctrl+C para sair)")
    if "--open" in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nPainel encerrado.")


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
