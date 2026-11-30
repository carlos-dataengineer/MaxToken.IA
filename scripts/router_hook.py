#!/usr/bin/env python3
"""Hooks do maxtoken.

  session-start  -> perfila o projeto, injeta a politica de roteamento e,
                    se a sessao estiver fora do Claude (OmniRoute), AVISA.
  prompt         -> classifica o pedido (sem LLM) e injeta 1 linha de dica
                    de roteamento; em modo fallback avisa a cada pedido.
  limit          -> (StopFailure rate_limit|billing_error) grava um marcador
                    para o lancador `maxtoken` oferecer o fallback.

Nunca falha a sessao: qualquer erro vira saida vazia com exit 0.
"""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "model-router", "scripts"))
sys.path.insert(0, HERE)

STATE_DIR = os.environ.get("MT_STATE_DIR",
                           os.path.join(os.path.expanduser("~"), ".cache", "maxtoken"))
ORDER = {"haiku": 0, "sonnet": 1, "opus": 2}
AGENT = {"haiku": "mt-fast", "sonnet": "mt-balanced", "opus": "mt-deep"}


def read_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def fallback_active():
    """True quando o Claude Code esta apontado para um gateway (OmniRoute)."""
    return os.environ.get("MT_MODE") == "fallback"


def main_model():
    m = (os.environ.get("MT_MAIN_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "").lower()
    for k in ORDER:
        if k in m:
            return k
    return "opus"  # padrao do Claude Code: assume o mais forte (nao sugere subir)


def log_event(**ev):
    """Registra um evento para o painel (append-only, local)."""
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        ev["ts"] = time.time()
        with open(os.path.join(STATE_DIR, "events.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev) + "\n")
    except OSError:
        pass


def fallback_notes():
    """Avisos da sessão fora do Claude: ferramentas web e hora estimada de voltar."""
    notes = []
    try:
        from fallback import fmt_eta, status
        st = status()
    except Exception:  # noqa: BLE001
        st = {}
    back = st.get("claude_back_at")
    if back and time.time() >= back:
        notes.append("O limite do Claude provavelmente já renovou: saia e rode `maxtoken` para voltar ao Claude.")
    elif back:
        notes.append(f"O Claude deve liberar em ~{fmt_eta(back)}.")
    return notes


WEB_NOTE = ("WebSearch e WebFetch são ferramentas executadas nos servidores da Anthropic e podem falhar "
            "fora do Claude. Se falharem, use Bash com curl para buscar páginas.")


def notify(title, body):
    """Notificação do sistema, best-effort (desligue com MT_NOTIFY=0)."""
    if os.environ.get("MT_NOTIFY", "1") == "0":
        return
    try:
        if shutil.which("osascript"):
            subprocess.run(["osascript", "-e", f'display notification {json.dumps(body)} with title {json.dumps(title)}'],
                           timeout=3, capture_output=True)
        elif shutil.which("notify-send"):
            subprocess.run(["notify-send", title, body], timeout=3, capture_output=True)
        elif os.name == "nt" and shutil.which("powershell"):
            q = lambda s: "'" + s.replace("'", "''") + "'"  # noqa: E731
            ps = ("Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing;"
                  "$n = New-Object System.Windows.Forms.NotifyIcon; $n.Icon = [System.Drawing.SystemIcons]::Warning;"
                  f"$n.Visible = $true; $n.ShowBalloonTip(8000, {q(title)}, {q(body)}, 'Warning');"
                  "Start-Sleep -Seconds 8; $n.Dispose()")
            subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        pass


def out(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))


def session_start(data):
    from project_profile import profile_cached
    root = data.get("cwd") or os.getcwd()
    p = profile_cached(root)
    lines = [
        "[maxtoken] Politica: Claude primeiro. Escolha o menor modelo Claude que entrega com qualidade.",
        f"Projeto: {p['level']} (arquivos={p['files']}, linhas={p['lines']}, linguagens={','.join(p['languages']) or '-'}"
        + (f", sensivel={','.join(p['sensitive'])}" if p['sensitive'] else "") + ").",
        "Delegacao: L2 -> agente mt-fast (haiku); L3 -> mt-balanced (sonnet); L4/L5 -> faca voce mesmo "
        "ou mt-deep (opus) se esta sessao estiver num modelo menor. L1: responda direto e curto.",
        "Nunca use haiku para debugging, seguranca, arquitetura ou concorrencia. Se um agente responder ESCALAR:, suba um nivel.",
    ]
    res = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}
    if fallback_active():
        model = os.environ.get("ANTHROPIC_MODEL", "auto")
        res["systemMessage"] = (f"⚠️  MODO FALLBACK: esta sessao NAO esta usando o Claude. "
                                f"Modelo via OmniRoute: {model}. Rode `maxtoken` de novo para voltar ao Claude.")
        res["hookSpecificOutput"]["additionalContext"] += (
            f"\nATENCAO: sessao em fallback fora do Claude (OmniRoute, modelo {model}). "
            "Comece sua primeira resposta informando isso ao usuario em uma linha.\n" + WEB_NOTE)
        notes = fallback_notes()
        if notes:
            res["systemMessage"] += " " + " ".join(notes)
    out(res)


def prompt(data):
    from classify import classify
    text = data.get("prompt") or ""
    if not text.strip():
        return
    r = classify(text)
    cur = main_model()
    log_event(event="route", level=r["level"], suggested=r["model"], main=cur,
              mode="fallback" if fallback_active() else "claude")
    target = r["model"]
    if r["level"] == "L1":
        hint = "[router] L1 trivial: responda direto, curto, sem ferramentas desnecessarias."
    elif ORDER[target] < ORDER[cur]:
        hint = (f"[router] {r['level']} {r['label']}: considere delegar ao agente {AGENT[target]} ({target}) "
                "com prompt autocontido e resposta curta; verifique o resultado.")
    elif ORDER[target] > ORDER[cur]:
        hint = (f"[router] {r['level']} {r['label']}: acima do modelo atual ({cur}). "
                f"Delegue as partes dificeis ao agente {AGENT[target]} ({target}).")
    else:
        hint = f"[router] {r['level']} {r['label']}: resolva nesta sessao ({cur})."
    res = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": hint}}
    if fallback_active():
        res["systemMessage"] = " ".join(
            [f"⚠️  Fora do Claude: respondendo via OmniRoute ({os.environ.get('ANTHROPIC_MODEL', 'auto')})."] + fallback_notes())
    out(res)


def limit(data, kind="rate_limit"):
    log_event(event="limit", kind=kind, session=data.get("session_id"),
              mode="fallback" if fallback_active() else "claude")
    if fallback_active():
        return  # em fallback não repete o fluxo
    run = os.environ.get("MT_RUN_ID")
    if run:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(os.path.join(STATE_DIR, f"limit-{run}.json"), "w", encoding="utf-8") as fh:
            json.dump({"time": int(time.time()), "kind": kind, "session_id": data.get("session_id")}, fh)
        notify("MaxToken.IA", "O Claude parou (" + kind + "). Saia da sessão (/exit) para ver as opções de reserva.")
    else:
        notify("MaxToken.IA", "O Claude parou (" + kind + "). Abra pelo comando maxtoken para ter fallback.")


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    data = read_input()
    try:
        if event == "limit":
            limit(data, sys.argv[2] if len(sys.argv) > 2 else "rate_limit")
        else:
            {"session-start": session_start, "prompt": prompt}[event](data)
    except Exception as e:  # nunca quebrar a sessao do usuario
        if os.environ.get("MT_DEBUG"):
            sys.stderr.write(f"maxtoken: {e!r}\n")


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
