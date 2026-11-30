#!/usr/bin/env python3
"""maxtoken: inicia o Claude Code com o modelo Claude certo para o projeto
e, SO quando o Claude para por limite/cobranca/indisponibilidade, oferece
continuar via OmniRoute (fora do Claude), sempre avisando antes.

Roda igual no Linux, no macOS e no Windows. E chamado por bin/maxtoken (bash)
e por bin/maxtoken.cmd (Windows).

Uso: maxtoken [argumentos do claude...]
     maxtoken dashboard [--port 8787]   painel de tokens no navegador
     maxtoken doctor                    diagnostico para relatar problemas (sem segredos)
     maxtoken update                    atualiza a instalacao (git pull) e regera a pagina de instalacao
     maxtoken report                    gera/abre a pagina de instalacao (instalacao.html)
     maxtoken version

Variaveis:
  MT_MODEL              forca o modelo Claude (haiku|sonnet|opus|fable|ID) e pula a deteccao
  MT_FALLBACK           ask (padrao) | auto | off
  MT_FALLBACK_RESUME    continue (padrao: retoma a conversa) | new (sessao nova)
  MT_FALLBACK_COMPACT   janela de auto-compactacao fora do Claude (padrao 190000 tokens)
  OMNIROUTE_URL         padrao http://localhost:20128   (sem /v1)
  OMNIROUTE_API_KEY     chave criada no dashboard do OmniRoute (Dashboard -> API Keys)
  MT_FALLBACK_MODEL     reserva principal (padrao auto/coding); demais reservas em config.json
  CLAUDE_BIN            caminho do binario claude (padrao: claude)
"""
import json, os, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _version():
    try:
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            return json.load(fh).get("version", "?")
    except (OSError, ValueError):
        return "?"


VERSION = _version()
WINDOWS = os.name == "nt"
STATE_DIR = os.environ.get("MT_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "maxtoken")

if WINDOWS:
    os.system("")  # liga as cores ANSI no console do Windows
Y, G, R, B, N = "\033[33m", "\033[32m", "\033[31m", "\033[1m", "\033[0m"


def say(msg=""):
    sys.stderr.write(msg + "\n")
    sys.stderr.flush()


def script(name, *args):
    return [sys.executable, "-I", "-X", "utf8", os.path.join(HERE, name), *args]


def py_out(name, *args):
    """Roda um script do MaxToken.IA e devolve a saída (vazia se falhar)."""
    try:
        r = subprocess.run(script(name, *args), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def log_event(event, model):
    try:
        with open(os.path.join(STATE_DIR, "events.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": int(time.time()), "event": event, "model": model}) + "\n")
    except OSError:
        pass


def call(cmd, env=None):
    """Roda um processo no terminal atual; Ctrl+C vai para ele, não para o lançador."""
    old = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        return subprocess.call(cmd, env=env)
    finally:
        signal.signal(signal.SIGINT, old)


def ask(question):
    """Pergunta no terminal, mesmo com a entrada redirecionada (como `read </dev/tty`)."""
    sys.stderr.write(question)
    sys.stderr.flush()
    try:
        if sys.stdin and sys.stdin.isatty():
            return sys.stdin.readline().strip()
        with open("CONIN$" if WINDOWS else "/dev/tty", encoding="utf-8", errors="replace") as tty:
            return tty.readline().strip()
    except (OSError, ValueError):
        return ""


def claude_bin():
    name = os.environ.get("CLAUDE_BIN") or "claude"
    path = shutil.which(name) or (name if os.path.isfile(name) else None)
    if not path:
        say(f"{R}✘ Claude Code não encontrado ({name}).{N} Instale: https://code.claude.com/docs")
        sys.exit(127)
    return path


def subcommand(argv):
    cmd = argv[0] if argv else ""
    if cmd in ("dashboard", "painel"):
        sys.exit(call(script("dashboard.py", "--open", *argv[1:])))
    if cmd == "doctor":
        sys.exit(call(script("doctor.py", *argv[1:])))
    if cmd == "report":
        sys.exit(call(script("install_report.py", "--open", *argv[1:])))
    if cmd in ("version", "--version"):
        print(f"maxtoken {VERSION}")
        sys.exit(0)
    if cmd == "update":
        if not os.path.isdir(os.path.join(ROOT, ".git")):
            print("Esta instalação não é um clone git. Rode o instalador de novo (veja o README).")
            sys.exit(1)
        rc = call(["git", "-C", ROOT, "pull", "--ff-only"])
        if rc == 0:
            rc = subprocess.call(script("install_report.py"), stdout=subprocess.DEVNULL)
        if rc == 0:
            print(f"✔ maxtoken atualizado. Página: {os.path.join(ROOT, 'instalacao.html')}. "
                  "Atualize também o plugin: claude plugin update maxtoken@maxtoken-marketplace")
        sys.exit(rc)


def main():
    argv = sys.argv[1:]
    subcommand(argv)

    # 1) Modelo Claude pelo perfil do projeto (regra 2) -----------------------
    if os.environ.get("MT_MODEL"):
        model, why = os.environ["MT_MODEL"], "MT_MODEL"
    else:
        model, _, why = py_out("project_profile.py", os.getcwd(), "--summary").partition("\t")
        model, why = model or "opus", why or "perfil indisponivel"

    claude = claude_bin()
    run_id = f"{int(time.time())}-{os.getpid()}"
    os.makedirs(STATE_DIR, exist_ok=True)
    mark = os.path.join(STATE_DIR, f"limit-{run_id}.json")

    py_out("fallback.py", "clear")  # voltou ao Claude: encerra fallback anterior
    say(f"{G}▶ maxtoken:{N} Claude {B}{model}{N} ({why})")
    log_event("session", model)

    # 2) Claude primeiro (regra 1) --------------------------------------------
    env = dict(os.environ, MT_RUN_ID=run_id, MT_MAIN_MODEL=model, MT_MODE="claude")
    status = call([claude, "--model", model, *argv], env=env)

    if not os.path.isfile(mark):
        sys.exit(status)  # saiu normalmente: nada a fazer
    try:
        with open(mark, encoding="utf-8") as fh:
            kind = json.load(fh).get("kind", "rate_limit")
    except (OSError, ValueError):
        kind = "rate_limit"
    try:
        os.remove(mark)
    except OSError:
        pass

    # 3) Claude parou: avisar SEMPRE antes de sair do Claude (regra 3) --------
    try:
        plan = json.loads(py_out("fallback.py", "plan", kind) or "{}")
    except ValueError:
        plan = {}
    say()
    say(f"{Y}{B}⚠️  {plan.get('message') or 'O Claude parou'} nesta sessão.{N}")
    if plan.get("claude_back_in"):
        say(f"   O Claude deve liberar em ~{B}{plan['claude_back_in']}{N} (estimativa pela janela de 5 h).")
    mode = os.environ.get("MT_FALLBACK", "ask")
    if mode == "off":
        say("Fallback desativado (MT_FALLBACK=off). Rode maxtoken novamente quando o Claude liberar.")
        sys.exit(status)
    if plan.get("ok") is not True:
        say(f"{R}Fallback indisponível:{N} {plan.get('reason') or 'erro ao planejar o fallback'}.")
        sys.exit(status)

    fb_model, fb_fast, fb_url = plan.get("model") or "", plan.get("fast_model") or "", plan.get("url") or ""
    say(f"Próximo passo: continuar {B}FORA DO CLAUDE{N} via OmniRoute")
    say(f"  gateway: {fb_url} ({plan.get('models')} modelos)   reserva: {B}{fb_model}{N}")
    if plan.get("paid") is True:
        say(f"  {R}{B}Atenção: esta reserva é PAGA{N} (autorizada por allow_paid_fallback no config.json).")
    resume_new = os.environ.get("MT_FALLBACK_RESUME", "continue") == "new"
    if resume_new:
        say("  Será aberta uma sessão nova (MT_FALLBACK_RESUME=new).")
    else:
        say("  A conversa atual será retomada. Parte do raciocínio interno do Claude não é lida por outros modelos.")
    say("  Para voltar ao Claude depois, saia e rode maxtoken.")
    if mode != "auto":
        if not ask("Continuar fora do Claude? [s/N] ").lower().startswith(("s", "y")):
            say("Ok, ficando no Claude. Rode maxtoken quando ele liberar.")
            sys.exit(status)

    log_event("fallback", fb_model)
    py_out("fallback.py", "start", fb_model, str(plan.get("claude_back_at") or ""))
    say(f"{Y}▶ Trocando para modelo NÃO-Claude: {fb_model} (OmniRoute){N}")

    # Ambiente limpo: nenhuma variavel ANTHROPIC_* herdada (ex.: ANTHROPIC_API_KEY) pode
    # vazar para o gateway, e recursos que dependem dos servidores da Anthropic ficam desligados.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("ANTHROPIC_") and k.upper() != "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"}
    env.update({
        "MT_RUN_ID": run_id, "MT_MODE": "fallback",
        "ANTHROPIC_BASE_URL": fb_url,
        "ANTHROPIC_AUTH_TOKEN": os.environ.get("OMNIROUTE_API_KEY", ""),
        "ANTHROPIC_MODEL": fb_model,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": fb_model,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": fb_model,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": fb_fast,
        "CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST": "1",
        "CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY": "1",
        "CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1",
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW": os.environ.get("MT_FALLBACK_COMPACT", "190000"),
        "API_TIMEOUT_MS": "600000",
        "DISABLE_ERROR_REPORTING": "1",
        "DISABLE_FEEDBACK_COMMAND": "1",
    })
    cmd = [claude] + ([] if resume_new else ["--continue"])
    if WINDOWS:
        sys.exit(call(cmd, env=env))
    sys.stdout.flush()
    os.execve(claude, cmd, env)


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
