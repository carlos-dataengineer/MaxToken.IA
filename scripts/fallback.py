#!/usr/bin/env python3
"""Planejamento do fallback do MaxToken.IA (usado pelo lançador e pelos hooks).

  fallback.py plan [motivo]   -> JSON: reserva escolhida, estado do OmniRoute e
                                 estimativa de quando o Claude libera de novo
  fallback.py start MODELO    -> registra que a sessão saiu do Claude
  fallback.py status          -> JSON do fallback ativo (ou {})
  fallback.py clear           -> encerra o registro de fallback

Política de falhas (inspirada na classificação de falhas de gateways como o
free-claude-code): só faz sentido sair do Claude quando o problema é de
capacidade ou cobrança. Pedido inválido, contexto grande demais ou erro de
autenticação não se resolvem trocando de modelo.
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage  # noqa: E402

# tipo de falha (matcher do StopFailure) -> (texto para o usuário, troca de modelo resolve?)
FAILURES = {
    "rate_limit": ("O limite de uso do Claude foi atingido", True),
    "billing_error": ("A conta do Claude está sem créditos ou com problema de cobrança", True),
    "server_error": ("O Claude está indisponível (erro do servidor, depois das novas tentativas)", True),
    "max_output_tokens": ("A resposta passou do limite de saída", False),
    "invalid_request": ("O pedido foi recusado como inválido", False),
    "authentication_failed": ("A autenticação do Claude falhou", False),
}
WINDOW_H = 5


def state_path():
    return os.path.join(os.environ.get("MT_STATE_DIR", os.path.join(os.path.expanduser("~"), ".cache", "maxtoken")),
                        "fallback.json")


def claude_back_at(now=None):
    """Estimativa de quando a janela de 5 h libera: 5 h depois da resposta mais
    antiga ainda dentro da janela. Sem dados, assume a janela inteira."""
    now = now or time.time()
    recs = [r for r in usage.load_usage() if r["ts"] >= now - WINDOW_H * 3600]
    return (recs[0]["ts"] if recs else now) + WINDOW_H * 3600


def plan(kind="rate_limit"):
    cfg = usage.load_config()
    omni = usage.probe_omniroute(cfg)
    reserves = usage.plan_reserves(cfg, omni)
    ready = [r for r in reserves if r["status"] == "pronta"]
    text, helps = FAILURES.get(kind, ("O Claude parou com um erro", True))
    reason = None
    if not helps:
        reason = "trocar de modelo não resolve este tipo de falha"
    elif not omni.get("key_set"):
        reason = "defina OMNIROUTE_API_KEY (veja o README, seção OmniRoute)"
    elif not omni.get("reachable"):
        reason = f"o OmniRoute não respondeu em {omni.get('url')} (rode: omniroute)"
    elif not ready and any(r["status"] == "paga_bloqueada" for r in reserves):
        reason = ("só há reservas pagas, e fallback pago não está autorizado. Melhor pausar do que gerar gasto: "
                  "adicione uma reserva gratuita (free: true) ou defina allow_paid_fallback: true no config.json")
    elif not ready:
        reason = "nenhuma reserva configurada existe no OmniRoute (confira os modelos em config.json)"
    fast = next((r["model"] for r in ready if r.get("role") == "tarefas rápidas"), None)
    return {
        "ok": reason is None, "reason": reason, "kind": kind, "message": text,
        "model": ready[0]["model"] if ready else None,
        "fast_model": fast or (ready[0]["model"] if ready else None),
        "url": omni.get("url"), "models": omni.get("models", 0),
        "reserves": [{"name": r.get("name"), "model": r.get("model"), "free": r["free"], "status": r["status"]}
                     for r in reserves],
        "paid": bool(ready) and not ready[0]["free"],
        "claude_back_at": claude_back_at() if kind == "rate_limit" else None,
    }


def start(model, back_at=None):
    p = state_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"since": time.time(), "model": model, "claude_back_at": back_at}, fh)


def status():
    try:
        with open(state_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def fmt_eta(ts, now=None):
    if not ts:
        return None
    m = (ts - (now or time.time())) / 60
    if m <= 0:
        return "agora"
    return f"{int(m)} min" if m < 60 else f"{int(m // 60)} h {int(m % 60):02d}"


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "plan":
        p = plan(sys.argv[2] if len(sys.argv) > 2 else "rate_limit")
        p["claude_back_in"] = fmt_eta(p["claude_back_at"])
        print(json.dumps(p, ensure_ascii=False))
    elif cmd == "start":
        start(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] not in ("", "None") else None)
    elif cmd == "status":
        print(json.dumps(status()))
    elif cmd == "clear":
        try:
            os.remove(state_path())
        except OSError:
            pass
    else:
        sys.exit(f"comando desconhecido: {cmd}")


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
