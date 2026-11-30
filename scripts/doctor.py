#!/usr/bin/env python3
"""maxtoken doctor: diagnóstico local para configurar e relatar problemas.

Nunca inclui segredos: chaves aparecem só como "configurada: sim/não" e URLs só
com esquema e host. Uso: maxtoken doctor [--json]
"""
import json, os, platform, shutil, subprocess, sys
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage  # noqa: E402
import fallback  # noqa: E402

ROOT = os.path.dirname(HERE)


def _origin(url):
    try:
        u = urlsplit(url)
        return f"{u.scheme}://{u.hostname}" + (f":{u.port}" if u.port else "")
    except ValueError:
        return None


def _version(cmd):
    path = shutil.which(cmd[0])
    if not path:
        return {"installed": False}
    try:
        out = subprocess.run([path, *cmd[1:]], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=10)
        return {"installed": True, "version": (out.stdout or out.stderr).strip().splitlines()[0][:80]}
    except Exception as e:  # noqa: BLE001
        return {"installed": True, "version": None, "error": type(e).__name__}


def installed_plugin():
    """Lê o registro oficial do Claude Code (plugins/installed_plugins.json)."""
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    try:
        with open(os.path.join(base, "plugins", "installed_plugins.json"), encoding="utf-8") as fh:
            reg = json.load(fh).get("plugins", {})
    except (OSError, ValueError, AttributeError):
        return None
    for key, entries in reg.items():
        if key.split("@")[0] == "maxtoken" and entries:
            e = entries[0] if isinstance(entries, list) else entries
            return {"id": key, "version": e.get("version"), "scope": e.get("scope")}
    return None


def collect():
    problems = []
    cfg_path = usage.config_path()
    cfg_ok = True
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, encoding="utf-8") as fh:
                json.load(fh)
        except ValueError as e:
            cfg_ok = False
            problems.append(("critico", f"config.json inválido: {e}", f"Corrija {cfg_path} (compare com config.example.json)."))
    cfg = usage.load_config()
    omni = usage.probe_omniroute(cfg)
    reserves = usage.plan_reserves(cfg, omni)
    claude = _version(["claude", "--version"])
    recs = usage.load_usage()
    events = usage.load_events()
    fb = fallback.status()
    plugin = installed_plugin()
    tools = {"rtk": bool(shutil.which("rtk")), "headroom": bool(shutil.which("headroom"))}

    if not claude["installed"]:
        problems.append(("critico", "Claude Code não encontrado no PATH", "Instale: npm install -g @anthropic-ai/claude-code"))
    if not shutil.which("maxtoken"):
        fix = ("Rode install.ps1 e abra um terminal novo (ele adiciona %USERPROFILE%\\.local\\bin ao PATH)."
               if os.name == "nt" else "Rode install.sh e adicione ~/.local/bin ao PATH.")
        problems.append(("atencao", "Comando maxtoken fora do PATH", fix))
    if not plugin:
        problems.append(("atencao", "Plugin não encontrado na configuração do Claude Code",
                         "claude plugin marketplace add carlos-dataengineer/MaxToken.IA && claude plugin install maxtoken@maxtoken-marketplace"))
    if not omni["key_set"]:
        problems.append(("atencao", "OMNIROUTE_API_KEY não definida: sem IA reserva", "Veja a seção OmniRoute do README."))
    elif not omni["reachable"]:
        problems.append(("atencao", f"OmniRoute não respondeu ({omni.get('error')})", "Inicie com: omniroute"))
    for r in reserves:
        if r["status"] == "paga_bloqueada":
            problems.append(("info", f"Reserva paga '{r.get('model')}' bloqueada pela política",
                             "Só entra com allow_paid_fallback: true no config.json. Prefira reservas gratuitas (free: true)."))
        if r["status"] == "ausente":
            problems.append(("atencao", f"Reserva '{r.get('model')}' não existe no OmniRoute",
                             "Escolha um ID listado em /v1/models ou use auto/coding."))
    if not recs:
        problems.append(("info", "Nenhum uso do Claude Code encontrado ainda", "Normal numa instalação nova."))
    if not any(tools.values()):
        problems.append(("info", "Nenhuma ferramenta de compressão de contexto instalada (RTK, Headroom)",
                         "Opcional: veja a seção 'Economia extra' do README."))

    report = {
        "maxtoken": {"root": ROOT, "git": os.path.isdir(os.path.join(ROOT, ".git"))},
        "system": {"os": platform.system(), "release": platform.release(), "arch": platform.machine(),
                   "python": platform.python_version()},
        "claude_code": claude,
        "plugin_installed": bool(plugin), "plugin": plugin,
        "config": {"path": cfg_path, "exists": os.path.exists(cfg_path), "valid": cfg_ok,
                   "budget_5h_usd": cfg.get("budget_5h_usd"), "budget_week_usd": cfg.get("budget_week_usd")},
        "omniroute": {"origin": _origin(omni.get("url") or ""), "key_configured": omni["key_set"],
                      "reachable": omni["reachable"], "models": omni["models"], "error": omni.get("error")},
        "reserves": [{"name": r.get("name"), "model": r.get("model"), "status": r["status"]} for r in reserves],
        "data": {"responses_found": len(recs), "events": len(events),
                 "limits": sum(1 for e in events if e.get("event") == "limit"),
                 "fallback_active": bool(fb)},
        "token_tools": tools,
        "env": {k: ("definida" if os.environ.get(k) else "não definida")
                for k in ("MT_MODEL", "MT_FALLBACK", "MT_FALLBACK_MODEL", "MT_FALLBACK_RESUME", "OMNIROUTE_URL")},
        "problems": [{"level": a, "title": b, "fix": c} for a, b, c in problems],
    }
    return report


def main():
    r = collect()
    if "--json" in sys.argv:
        print(json.dumps(r, indent=2, ensure_ascii=False))
        return
    ok = lambda b: "✔" if b else "✘"  # noqa: E731
    print("MaxToken.IA doctor")
    print(f"  Claude Code ........ {ok(r['claude_code']['installed'])} {r['claude_code'].get('version') or ''}")
    print(f"  Plugin instalado ... {ok(r['plugin_installed'])} {(r['plugin'] or {}).get('version') or ''}")
    print(f"  Config ............. {r['config']['path']} ({'ok' if r['config']['valid'] else 'inválida'}"
          f"{'' if r['config']['exists'] else ', usando padrões'})")
    o = r["omniroute"]
    print(f"  OmniRoute .......... {o['origin']} chave={'sim' if o['key_configured'] else 'não'} "
          f"online={'sim' if o['reachable'] else 'não'} modelos={o['models']}")
    for i, x in enumerate(r["reserves"], 1):
        print(f"  Reserva {i} .......... {x['model']}: {x['status']}")
    d = r["data"]
    print(f"  Dados .............. {d['responses_found']} respostas, {d['events']} eventos, {d['limits']} limites"
          + (" · FALLBACK ATIVO" if d["fallback_active"] else ""))
    print(f"  RTK / Headroom ..... {ok(r['token_tools']['rtk'])} / {ok(r['token_tools']['headroom'])}")
    if r["problems"]:
        print("\nProblemas e sugestões:")
        for p in r["problems"]:
            print(f"  [{p['level']}] {p['title']}\n      → {p['fix']}")
    else:
        print("\nTudo certo.")
    print("\nPara relatar um problema: maxtoken doctor --json (sem segredos) e cole na issue.")


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
