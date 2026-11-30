#!/usr/bin/env python3
"""Gera a página de instalação do MaxToken.IA (artefato local, sem segredos).

Criada pelo install.sh e pelo `maxtoken update`; pode ser regerada com
`maxtoken report`. Uso: install_report.py [arquivo.html] [--open]
"""
import html, os, pathlib, sys, time, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import doctor  # noqa: E402

ROOT = os.path.dirname(HERE)
LEVEL = {"critico": ("critical", "Crítico"), "atencao": ("warning", "Atenção"), "info": ("info", "Info")}


def version():
    import json
    try:
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return json.load(fh).get("version", "?")
    except (OSError, ValueError):
        return "?"


def build(r):
    e = html.escape
    probs = r["problems"]
    crit = sum(1 for p in probs if p["level"] == "critico")
    warn = sum(1 for p in probs if p["level"] == "atencao")
    if crit:
        state, state_txt = "critical", f"{crit} item(ns) crítico(s) para resolver"
    elif warn:
        state, state_txt = "warning", f"Instalado · {warn} ajuste(s) recomendado(s)"
    else:
        state, state_txt = "good", "Tudo pronto"
    o = r["omniroute"]
    checks = [
        ("Claude Code", r["claude_code"]["installed"], r["claude_code"].get("version") or "não encontrado"),
        ("Plugin MaxToken.IA no Claude Code", r["plugin_installed"],
         f"versão {r['plugin'].get('version')} · {r['plugin'].get('scope')}" if r["plugin_installed"] else "falta instalar"),
        ("Comando maxtoken no PATH", not any("PATH" in p["title"] for p in probs), "ok" if not any("PATH" in p["title"] for p in probs) else "ajustar PATH"),
        ("Configuração", r["config"]["valid"], ("arquivo próprio" if r["config"]["exists"] else "padrões") + " · " + r["config"]["path"]),
        ("OmniRoute (IA reserva)", o["key_configured"] and o["reachable"],
         f"{o['origin']} · chave {'sim' if o['key_configured'] else 'não'} · {'online' if o['reachable'] else 'offline'} · {o['models']} modelos"),
        ("RTK / Headroom (opcional)", any(r["token_tools"].values()),
         " · ".join(f"{k} {'sim' if v else 'não'}" for k, v in r["token_tools"].items())),
    ]
    rows = "".join(
        f'<li><span class="mark {"ok" if ok else "no"}" aria-hidden="true">{"✓" if ok else "!"}</span>'
        f'<div><b>{e(name)}</b><span>{e(str(detail))}</span></div></li>' for name, ok, detail in checks)
    reserves = "".join(f'<li><span class="n">{i}</span><code>{e(x["model"] or "")}</code><span class="tag {e(x["status"])}">{e(x["status"].replace("_", " "))}</span></li>'
                       for i, x in enumerate(r["reserves"], 1)) or "<li>Nenhuma reserva configurada.</li>"
    plist = "".join(
        f'<li class="{LEVEL[p["level"]][0]}"><b>{LEVEL[p["level"]][1]} · {e(p["title"])}</b><code>{e(p["fix"])}</code></li>'
        for p in probs) or '<li class="good"><b>Nenhum problema encontrado.</b></li>'
    cmds = [("Abrir um projeto no modelo certo", "maxtoken"), ("Painel de tokens", "maxtoken dashboard"),
            ("Diagnóstico", "maxtoken doctor"), ("Atualizar", "maxtoken update"),
            ("Instalar o plugin (dentro do Claude Code)", "/plugin marketplace add carlos-dataengineer/MaxToken.IA"),
            ("", "/plugin install maxtoken@maxtoken-marketplace")]
    cmd_html = "".join(f'<div class="cmd"><span>{e(t)}</span><code>{e(c)}</code></div>' for t, c in cmds)
    when = time.strftime("%d/%m/%Y %H:%M")
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MaxToken.IA · Instalação</title>
<style>
:root {{ color-scheme: light; --bg:#f6f6f4; --surface:#fff; --surface-2:#f0efec; --border:#e2e0dc; --text:#191919; --muted:#5f5f5f;
  --accent:#c96442; --good:#0aac23; --good-text:#006c10; --warning:#fbb315; --warning-text:#8a5a00; --critical:#dc3c3d; --critical-text:#b42323; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ color-scheme: dark; --bg:#121212; --surface:#191919; --surface-2:#222; --border:#2e2e2e;
  --text:#efefef; --muted:#a8a8a8; --accent:#e08a6a; --good-text:#4fd166; --warning-text:#fbb315; --critical-text:#ff7b7b; }} }}
:root[data-theme="dark"] {{ color-scheme: dark; --bg:#121212; --surface:#191919; --surface-2:#222; --border:#2e2e2e;
  --text:#efefef; --muted:#a8a8a8; --accent:#e08a6a; --good-text:#4fd166; --warning-text:#fbb315; --critical-text:#ff7b7b; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }}
.wrap {{ max-width: 960px; margin: 0 auto; padding: 28px 16px 48px; display: grid; gap: 14px; }}
h1 {{ font-size: 22px; margin: 0; letter-spacing: -.01em; }} h1 span {{ color: var(--accent); }}
h2 {{ font-size: 14px; margin: 0 0 10px; }}
.meta {{ color: var(--muted); font-size: 12.5px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 16px; min-width: 0; }}
.status {{ display:flex; align-items:center; gap:10px; font-weight:650; }}
.status i {{ width:12px; height:12px; border-radius:50%; background: var(--{state}); }}
.two {{ display:grid; gap:14px; grid-template-columns: repeat(2, minmax(0,1fr)); }}
@media (max-width: 720px) {{ .two {{ grid-template-columns: 1fr; }} }}
ul {{ list-style:none; margin:0; padding:0; display:grid; gap:8px; }}
.checks li {{ display:grid; grid-template-columns: 24px 1fr; gap:10px; align-items:start; }}
.checks b, .problems b {{ display:block; font-size:13px; }}
.checks span {{ color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }}
.mark {{ width:22px; height:22px; border-radius:50%; display:grid; place-items:center; font-size:12px; font-weight:700; color:#fff; }}
.mark.ok {{ background: var(--good); }} .mark.no {{ background: var(--warning); color:#191919; }}
.problems li {{ padding:10px 12px; border-radius:8px; background: var(--surface-2); border-left: 3px solid var(--border); }}
.problems li.critical {{ border-left-color: var(--critical); }} .problems li.warning {{ border-left-color: var(--warning); }}
.problems li.good {{ border-left-color: var(--good); }}
.problems code {{ display:block; margin-top:4px; white-space: pre-wrap; overflow-wrap:anywhere; color: var(--muted); }}
code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; }}
.reserves li {{ display:flex; align-items:center; gap:10px; }}
.n {{ width:22px; height:22px; border-radius:50%; background: var(--surface-2); display:grid; place-items:center; font-size:12px; font-weight:650; }}
.tag {{ margin-left:auto; font-size:11.5px; font-weight:650; padding:2px 8px; border-radius:999px; background: var(--surface-2); }}
.tag.pronta {{ color: var(--good-text); }} .tag.ausente, .tag.offline, .tag.sem_chave {{ color: var(--critical-text); }}
.tag.paga_bloqueada {{ color: var(--warning-text); }}
.cmd {{ display:grid; grid-template-columns: minmax(0,1fr) auto; gap:12px; padding:8px 0; border-bottom:1px solid var(--surface-2); align-items:center; }}
.cmd:last-child {{ border-bottom:0; }} .cmd span {{ color: var(--muted); font-size: 12.5px; }}
.cmd code {{ background: var(--surface-2); padding:3px 8px; border-radius:6px; overflow-wrap:anywhere; }}
.rules li {{ font-size: 13px; }} .rules b {{ color: var(--accent); }}
footer {{ color: var(--muted); font-size: 12px; }}
</style></head>
<body><div class="wrap">
  <header><h1><span>◆</span> MaxToken.IA {e(version())} · Instalação</h1>
    <div class="meta">Gerado em {when} · {e(r['system']['os'])} {e(r['system']['arch'])} · Python {e(r['system']['python'])} · {e(r['maxtoken']['root'])}</div></header>
  <section class="card"><div class="status"><i></i>{e(state_txt)}</div></section>
  <div class="two">
    <section class="card"><h2>Verificação</h2><ul class="checks">{rows}</ul></section>
    <section class="card"><h2>O que fazer agora</h2><ul class="problems">{plist}</ul></section>
  </div>
  <div class="two">
    <section class="card"><h2>IAs reservas (ordem de uso)</h2><ul class="reserves"><li><span class="n">0</span><b>Claude</b><span class="tag pronta">sempre primeiro</span></li>{reserves}</ul></section>
    <section class="card"><h2>Como o MaxToken.IA trabalha</h2><ul class="rules">
      <li><b>1.</b> Claude para tudo. Outros modelos só quando o Claude parar por limite, cobrança ou indisponibilidade.</li>
      <li><b>2.</b> Dentro do Claude, o menor modelo que entrega com qualidade, por projeto e por pedido.</li>
      <li><b>3.</b> Toda saída do Claude é avisada, e você é avisado quando dá para voltar.</li></ul></section>
  </div>
  <section class="card"><h2>Comandos</h2>{cmd_html}</section>
  <footer>Esta página é regerada a cada instalação ou atualização (<code>maxtoken report</code> para gerar de novo). Não contém chaves nem segredos.
    Documentação: https://github.com/carlos-dataengineer/MaxToken.IA</footer>
</div></body></html>
"""


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = args[0] if args else os.path.join(ROOT, "instalacao.html")
    page = build(doctor.collect())
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(out)
    if "--open" in sys.argv:
        try:
            webbrowser.open(pathlib.Path(out).resolve().as_uri())
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
