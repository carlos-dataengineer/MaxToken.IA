#!/usr/bin/env python3
"""Coletor de consumo de tokens do MaxToken.IA (100% local, sem LLM).

Fontes:
  * ~/.claude/projects/**/*.jsonl   transcrições do Claude Code (uso por resposta,
                                     inclusive subagentes)
  * ~/.cache/maxtoken/events.jsonl  eventos do roteador (classificação,
                                     início de sessão, limite atingido, fallback)
  * ~/.config/maxtoken/config.json opcional: orçamentos, preços e IAs reservas

Uso:
  python3 usage.py                 # resumo em JSON (o mesmo que o painel usa)
  python3 usage.py --demo DIR      # gera dados de demonstração em DIR
"""
import glob, json, os, random, sys, time, urllib.request
from collections import defaultdict
from datetime import datetime, timezone

HOME = os.path.expanduser("~")


def projects_dir():
    return os.environ.get("MT_CLAUDE_PROJECTS", os.path.join(HOME, ".claude", "projects"))


def events_path():
    return os.path.join(os.environ.get("MT_STATE_DIR", os.path.join(HOME, ".cache", "maxtoken")), "events.jsonl")


def config_path():
    return os.environ.get("MT_CONFIG", os.path.join(HOME, ".config", "maxtoken", "config.json"))


# US$ por milhão de tokens (input, output). Cache: leitura 0,1x input; escrita 5 min 1,25x, 1 h 2x.
# Fonte: tabela pública de preços da API da Anthropic (nov/2026). Sobrescreva em config.json -> "pricing".
PRICING = {
    "claude-fable-5-2": (8, 40), "claude-mythos-5-2": (8, 40),
    "claude-fable-5-1": (10, 50), "claude-fable-5": (10, 50),
    "claude-opus-5-5": (4, 20), "claude-opus-5": (5, 25),
    "claude-opus-4-8": (5, 25), "claude-opus-4-7": (5, 25), "claude-opus-4-6": (5, 25),
    "claude-sonnet-5-5": (2, 10), "claude-sonnet-5": (2, 10), "claude-sonnet-4-6": (3, 15),
    "claude-haiku-5-5": (0.10, 0.50), "claude-haiku-4-5": (1, 5),
}
FAMILY_DEFAULT = {"opus": (4, 20), "sonnet": (2, 10), "haiku": (0.10, 0.50), "fable": (8, 40)}

DEFAULT_CONFIG = {
    # Orçamentos em "custo equivalente" (US$ de API). Os planos do Claude limitam por janela
    # de 5 h e por semana; 0 = calibrar automaticamente pelos limites já observados.
    "budget_5h_usd": 0,
    "budget_week_usd": 0,
    "pricing": {},
    # Referência dos ganhos: quanto custaria se tudo rodasse neste modelo.
    "baseline_model": "claude-opus-5-5",
    "omniroute_url": os.environ.get("OMNIROUTE_URL", "http://localhost:20128"),
    # IAs reservas, em ordem de uso depois que o Claude acabar.
    # Política "Claude primeiro → reserva gratuita → pausar": reservas pagas (free: false)
    # só entram no fallback com autorização explícita.
    "allow_paid_fallback": False,
    # IAs reservas, em ordem de prioridade (menor primeiro) depois que o Claude parar.
    "reserves": [
        {"name": "OmniRoute gratuito (código)", "model": os.environ.get("MT_FALLBACK_MODEL", "auto/coding:free"),
         "role": "principal", "free": os.environ.get("MT_FALLBACK_FREE", "1") != "0", "priority": 10},
    ],
}
if os.environ.get("MT_FALLBACK_FAST_MODEL"):
    DEFAULT_CONFIG["reserves"].append({"name": "Reserva rápida", "model": os.environ["MT_FALLBACK_FAST_MODEL"],
                                       "role": "tarefas rápidas", "free": os.environ.get("MT_FALLBACK_FREE", "1") != "0",
                                       "priority": 20})


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with open(config_path(), encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    except (OSError, ValueError):
        pass
    return cfg


def family(model):
    m = (model or "").lower()
    for f in ("opus", "sonnet", "haiku", "fable", "mythos"):
        if f in m:
            return "fable" if f == "mythos" else f
    return "outro"


def price(model, cfg):
    p = cfg.get("pricing", {}).get(model) or PRICING.get(model)
    if not p:
        p = FAMILY_DEFAULT.get(family(model), (0, 0))
    return p


# ------------------------------------------------------------------ transcrições
_cache = {}  # caminho -> (mtime, registros)


def _parse_file(path):
    recs, seen = [], set()
    side = "/subagents/" in path
    try:
        fh = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return recs
    with fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") or {}
            u = m.get("usage")
            if d.get("type") != "assistant" or not u:
                continue
            key = m.get("id") or d.get("requestId") or d.get("uuid")
            if key in seen:  # a mesma resposta aparece uma vez por bloco de conteúdo
                continue
            seen.add(key)
            try:
                ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                continue
            cc = u.get("cache_creation") or {}
            recs.append({
                "ts": ts, "model": m.get("model") or "?", "session": d.get("sessionId"),
                "project": os.path.basename((d.get("cwd") or "").rstrip("/\\").replace("\\", "/")) or "?",
                "sub": bool(d.get("isSidechain") or side),
                "in": u.get("input_tokens", 0) or 0, "out": u.get("output_tokens", 0) or 0,
                "cr": u.get("cache_read_input_tokens", 0) or 0,
                "cw": u.get("cache_creation_input_tokens", 0) or 0,
                "cw1h": cc.get("ephemeral_1h_input_tokens", 0) or 0,
                "think": (u.get("output_tokens_details") or {}).get("thinking_tokens", 0) or 0,
            })
    return recs


def load_usage():
    out = []
    for path in glob.glob(os.path.join(projects_dir(), "**", "*.jsonl"), recursive=True):
        try:
            mt = os.path.getmtime(path)
        except OSError:
            continue
        hit = _cache.get(path)
        if not hit or hit[0] != mt:
            hit = (mt, _parse_file(path))
            _cache[path] = hit
        out.extend(hit[1])
    out.sort(key=lambda r: r["ts"])
    return out


def cost(r, cfg, prices=None):
    pi, po = prices or price(r["model"], cfg)
    cw5 = r["cw"] - r["cw1h"]
    return (r["in"] * pi + r["out"] * po + r["cr"] * pi * 0.1
            + cw5 * pi * 1.25 + r["cw1h"] * pi * 2) / 1e6


def load_events():
    ev = []
    try:
        with open(events_path(), encoding="utf-8") as fh:
            for line in fh:
                try:
                    ev.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return ev


# ------------------------------------------------------------------ reservas
def probe_omniroute(cfg):
    url = cfg.get("omniroute_url", "").rstrip("/")
    if url.endswith("/v1"):
        url = url[:-3]
    key = os.environ.get("OMNIROUTE_API_KEY", "")
    st = {"url": url, "key_set": bool(key), "reachable": False, "models": 0, "model_ids": [], "error": None}
    if not url:
        st["error"] = "URL não configurada"
        return st
    req = urllib.request.Request(url + "/v1/models", headers={"Authorization": f"Bearer {key}"} if key else {})
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # gateway local: sem proxy
        with opener.open(req, timeout=2) as resp:
            data = json.loads(resp.read() or b"{}")
            st["reachable"] = True
            ids = [m.get("id") for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
            st["models"] = len(ids)
            st["model_ids"] = ids[:2000]
    except Exception as e:  # noqa: BLE001 - qualquer falha = indisponível
        st["error"] = type(e).__name__ + (f": {e.code}" if hasattr(e, "code") else "")
    return st


def reserve_available(model, omni):
    """Um modelo reserva está disponível? Rotas automáticas (auto, auto/...) e combos
    nem sempre aparecem em /v1/models, então só um ID ausente de uma lista cheia é 'ausente'."""
    if not omni or not omni.get("reachable"):
        return False
    ids = omni.get("model_ids") or []
    if model == "auto" or model.startswith("auto/") or not ids:
        return True
    return model in ids


def plan_reserves(cfg, omni):
    """Reservas por prioridade, cada uma com status:
    pronta | paga_bloqueada | ausente | offline | sem_chave."""
    out = []
    allow_paid = bool(cfg.get("allow_paid_fallback"))
    reserves = sorted(cfg.get("reserves", []), key=lambda r: r.get("priority", 100))
    for r in reserves:
        r = dict(r, free=bool(r.get("free", False)))
        if not r["free"] and not allow_paid:
            st = "paga_bloqueada"
        elif not omni or not omni.get("key_set"):
            st = "sem_chave"
        elif not omni.get("reachable"):
            st = "offline"
        else:
            st = "pronta" if reserve_available(r.get("model", ""), omni) else "ausente"
        out.append(dict(r, status=st))
    return out


def is_reserve(model):
    """Resposta dada por uma IA fora do Claude (via OmniRoute)."""
    m = (model or "").lower()
    return bool(m) and not m.startswith("<") and family(m) == "outro"


def gains(sel, cfg, omni):
    """Ganhos do período, em custo equivalente (US$ de API).

    - roteamento: o que custaria se as respostas Claude rodassem todas no modelo de
      referência (Opus, por padrão), menos o custo real;
    - cache: leitura de cache paga 10% do preço de entrada; o ganho são os 90%;
    - reservas: respostas atendidas fora do Claude, valoradas pelo preço de referência
      (o que o Claude teria custado e o limite que deixou de consumir).
    """
    base_model = cfg.get("baseline_model", "claude-opus-5-5")
    base = price(base_model, cfg)
    g = {"baseline_model": base_model, "routing_usd": 0.0, "cache_usd": 0.0, "reserve_usd": 0.0,
         "reserve_tokens": 0, "reserve_calls": 0, "actual_usd": 0.0, "baseline_usd": 0.0}
    models = defaultdict(lambda: {"calls": 0, "tokens": 0, "usd": 0.0, "baseline_usd": 0.0})
    for r in sel:
        if (r["model"] or "").startswith("<"):
            continue
        b = cost(r, cfg, base)
        tok = r["in"] + r["out"] + r["cr"] + r["cw"]
        m = models[r["model"]]
        m["calls"] += 1
        m["tokens"] += tok
        m["baseline_usd"] += b
        g["baseline_usd"] += b
        if is_reserve(r["model"]):
            g["reserve_usd"] += b
            g["reserve_tokens"] += tok
            g["reserve_calls"] += 1
            m["reserve"] = True
            continue
        actual = r["usd"]
        m["usd"] += actual
        g["actual_usd"] += actual
        g["routing_usd"] += max(0.0, b - actual)
        g["cache_usd"] += r["cr"] * price(r["model"], cfg)[0] * 0.9 / 1e6
    g["total_usd"] = g["routing_usd"] + g["cache_usd"] + g["reserve_usd"]
    rows = []
    for name, m in models.items():
        reserve = bool(m.get("reserve"))
        rows.append({"model": name, "family": family(name), "reserve": reserve, "calls": m["calls"],
                     "tokens": m["tokens"], "usd": None if reserve else m["usd"],
                     "saved_usd": m["baseline_usd"] - (0 if reserve else m["usd"])})
    g["models"] = sorted(rows, key=lambda x: -x["tokens"])
    ids = (omni or {}).get("model_ids") or []
    g["gateway_models"] = {"count": len(ids), "sample": ids[:24]}
    return g


# ------------------------------------------------------------------ resumo
def _prepared(cfg):
    recs = load_usage()
    for r in recs:
        r["usd"] = cost(r, cfg)
        r["fam"] = family(r["model"])
    return recs


def rolling_window(recs, now, range_h, window_h=5, max_points=240):
    """Gasto acumulado na janela móvel (padrão 5 h) em pontos regulares do período."""
    step = max(3600, int(range_h * 3600 / max_points) // 3600 * 3600)
    start = (now - range_h * 3600) // step * step
    pts, i, j, acc = [], 0, 0, 0.0
    t = start
    while t <= now + 1:
        while j < len(recs) and recs[j]["ts"] <= t:
            acc += recs[j]["usd"]; j += 1
        while i < j and recs[i]["ts"] < t - window_h * 3600:
            acc -= recs[i]["usd"]; i += 1
        pts.append(round(max(acc, 0.0), 6))
        t += step
    return {"start": start, "step": step, "values": pts}


def session_detail(session_id, now=None):
    """Respostas de uma sessão, em ordem, para o detalhe no painel."""
    cfg = load_config()
    calls = [r for r in _prepared(cfg) if r["session"] == session_id]
    return {"session": session_id, "project": calls[0]["project"] if calls else None,
            "calls": [{"ts": r["ts"], "model": r["model"], "fam": r["fam"], "sub": r["sub"], "in": r["in"], "out": r["out"],
                       "cr": r["cr"], "cw": r["cw"], "think": r["think"], "usd": r["usd"],
                       "context": r["in"] + r["cr"] + r["cw"]} for r in calls]}


def export_csv(range_h=168, project=None, now=None):
    import csv, io
    now = now or time.time()
    cfg = load_config()
    rows = [r for r in _prepared(cfg) if r["ts"] >= now - range_h * 3600 and (not project or r["project"] == project)]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["data_hora", "projeto", "sessao", "modelo", "subagente", "entrada", "saida", "leitura_cache",
                "escrita_cache", "raciocinio", "custo_equiv_usd"])
    for r in rows:
        w.writerow([datetime.fromtimestamp(r["ts"]).isoformat(timespec="seconds"), r["project"], r["session"], r["model"],
                    int(r["sub"]), r["in"], r["out"], r["cr"], r["cw"], r["think"], f"{r['usd']:.6f}"])
    return buf.getvalue()


def summarize(range_h=168, now=None, probe=True, project=None):
    cfg = load_config()
    now = now or time.time()
    events = load_events()
    recs = _prepared(cfg)

    def win(h):
        return [r for r in recs if r["ts"] >= now - h * 3600]

    def tot(rs):
        t = {"in": 0, "out": 0, "cr": 0, "cw": 0, "think": 0, "usd": 0.0, "calls": len(rs)}
        for r in rs:
            for k in ("in", "out", "cr", "cw", "think"):
                t[k] += r[k]
            t["usd"] += r["usd"]
        t["tokens"] = t["in"] + t["out"] + t["cr"] + t["cw"]
        prompt = t["in"] + t["cr"] + t["cw"]
        t["cache_hit"] = (t["cr"] / prompt) if prompt else 0
        return t

    sel = win(range_h)
    projects = sorted({r["project"] for r in sel})
    if project:
        sel = [r for r in sel if r["project"] == project]
    w5, wk, today = win(5), win(24 * 7), win(24)

    # série temporal empilhada por família de modelo
    bucket = 3600 if range_h <= 48 else 86400
    start = (now - range_h * 3600) // bucket * bucket
    nb = int((now - start) // bucket) + 1
    series = {f: [0] * nb for f in ("opus", "sonnet", "haiku", "fable", "outro")}
    series_usd = {f: [0.0] * nb for f in series}
    cread, cprompt = [0] * nb, [0] * nb
    heat_tok = [[0] * 24 for _ in range(7)]
    heat_usd = [[0.0] * 24 for _ in range(7)]
    for r in sel:
        i = int((r["ts"] - start) // bucket)
        if 0 <= i < nb:
            series[r["fam"]][i] += r["in"] + r["out"] + r["cw"] + r["cr"]
            series_usd[r["fam"]][i] += r["usd"]
            cread[i] += r["cr"]
            cprompt[i] += r["in"] + r["cr"] + r["cw"]
        lt = time.localtime(r["ts"])
        heat_tok[lt.tm_wday][lt.tm_hour] += r["in"] + r["out"] + r["cw"] + r["cr"]
        heat_usd[lt.tm_wday][lt.tm_hour] += r["usd"]
    used = [k for k, v in series.items() if any(v)]
    timeline = {"bucket": bucket, "start": start, "series": {k: series[k] for k in used},
                "series_usd": {k: [round(x, 6) for x in series_usd[k]] for k in used},
                "cache_hit": [round(cread[i] / cprompt[i], 4) if cprompt[i] else None for i in range(nb)]}

    def group(key):
        g = defaultdict(list)
        for r in sel:
            g[key(r)].append(r)
        rows = []
        for k, rs in g.items():
            t = tot(rs)
            t["name"] = k
            fams = defaultdict(int)
            for r in rs:
                fams[r["fam"]] += r["in"] + r["out"] + r["cr"] + r["cw"]
            t["top_model"] = max(fams, key=fams.get)
            t["last"] = max(r["ts"] for r in rs)
            rows.append(t)
        return sorted(rows, key=lambda x: -x["usd"])

    by_model = group(lambda r: r["model"])
    by_project = group(lambda r: r["project"])
    sessions = group(lambda r: r["session"])[:40]
    for s in sessions:
        rs = [r for r in sel if r["session"] == s["name"]]
        s["project"] = rs[0]["project"] if rs else "?"
        s["first"] = rs[0]["ts"] if rs else None
        s["max_context"] = max((r["in"] + r["cr"] + r["cw"] for r in rs), default=0)
        s["sub_calls"] = sum(1 for r in rs if r["sub"])
    sub = tot([r for r in sel if r["sub"]])

    # roteamento (eventos dos hooks)
    ev_sel = [e for e in events if e.get("ts", 0) >= now - range_h * 3600]
    levels = defaultdict(int)
    flow = defaultdict(int)  # (nível, destino) -> pedidos
    over = 0  # pedidos simples (L1/L2) atendidos por sessão Opus sem delegar
    default_dest = {"L2": "haiku", "L3": "sonnet", "L4": "opus", "L5": "opus"}
    for e in ev_sel:
        if e.get("event") == "route":
            lvl = e.get("level", "?")
            levels[lvl] += 1
            dest = "direto" if lvl == "L1" else (e.get("suggested") or default_dest.get(lvl, "opus"))
            flow[(lvl, dest)] += 1
            if lvl in ("L1", "L2") and e.get("main") == "opus":
                over += 1
    limits = [e for e in events if e.get("event") == "limit"]
    fallbacks = [e for e in events if e.get("event") == "fallback"]

    # calibração inteligente do orçamento: consumo na janela no momento de cada limite observado
    def spent_before(ts, h):
        return sum(r["usd"] for r in recs if ts - h * 3600 <= r["ts"] <= ts)

    obs5 = [spent_before(e["ts"], 5) for e in limits if e.get("ts")]
    budget5 = cfg.get("budget_5h_usd") or (min(obs5) if obs5 else 0)
    budget_wk = cfg.get("budget_week_usd") or 0
    t5, twk = tot(w5), tot(wk)

    # ritmo de consumo (última hora) e previsão de esgotamento da janela de 5 h
    last_h = sum(r["usd"] for r in recs if r["ts"] >= now - 3600)
    eta_min = None
    if budget5 and last_h > 0 and t5["usd"] < budget5:
        eta_min = (budget5 - t5["usd"]) / last_h * 60
    # quando a janela libera: 5 h após a resposta mais antiga dentro dela
    frees_in_min = ((w5[0]["ts"] + 5 * 3600 - now) / 60) if w5 else None

    omni = probe_omniroute(cfg) if probe else None
    sess = [e for e in events if e.get("event") in ("session", "fallback") and now - e.get("ts", 0) < 12 * 3600]
    mode = "fallback" if sess and sess[-1].get("event") == "fallback" else "claude"

    s = {
        "generated": now, "range_h": range_h, "config_path": config_path(),
        "totals": tot(sel), "today": tot(today), "window5h": t5, "week": twk,
        "budget": {"5h_usd": budget5, "week_usd": budget_wk, "calibrated": bool(obs5 and not cfg.get("budget_5h_usd")),
                   "observed_limits": len(obs5)},
        "burn_usd_per_h": last_h, "eta_min": eta_min, "window_frees_in_min": frees_in_min,
        "timeline": timeline, "by_model": by_model[:12], "by_project": by_project[:15], "sessions": sessions,
        "subagents": sub, "routing": {"levels": dict(levels), "overserved": over, "events": len(ev_sel)},
        "limits": [{"ts": e.get("ts")} for e in limits[-10:]],
        "fallbacks": [{"ts": e.get("ts"), "model": e.get("model")} for e in fallbacks[-10:]],
        "reserves": plan_reserves(cfg, omni), "omniroute": {k: v for k, v in (omni or {}).items() if k != "model_ids"} or None,
        "mode": mode,
        "fallback_ready": any(r["status"] == "pronta" for r in plan_reserves(cfg, omni)),
        "empty": not recs,
        "project": project, "projects": projects,
        "heatmap": {"tokens": heat_tok, "usd": [[round(x, 6) for x in row] for row in heat_usd]},
        "window_series": rolling_window(recs, now, range_h),
        "policy": {"allow_paid_fallback": bool(cfg.get("allow_paid_fallback"))},
    }
    prev = [r for r in recs if now - 2 * range_h * 3600 <= r["ts"] < now - range_h * 3600
            and (not project or r["project"] == project)]
    s["previous"] = tot(prev)
    s["flow"] = [{"level": k[0], "dest": k[1], "count": v} for k, v in sorted(flow.items())]
    s["gains"] = gains(sel, cfg, omni)
    s["policy"]["fallback_share"] = (s["gains"]["reserve_calls"] / len(sel)) if sel else 0
    s["efficiency"] = efficiency(s, sel)
    s["insights"] = insights(s)
    return s


def efficiency(s, sel):
    """Índice MaxToken (0–100, heurístico): quanto o uso do período aproveita os mecanismos de economia."""
    t = s["totals"]
    n_route = sum(s["routing"]["levels"].values())
    parts = []
    parts.append(("Cache de prompt", 35, t["cache_hit"], f"{t['cache_hit']:.0%} da entrada lida do cache"))
    routing = 1 - s["routing"]["overserved"] / n_route if n_route else None
    parts.append(("Roteamento", 30, routing,
                  f"{s['routing']['overserved']} pedidos simples atendidos por Opus" if n_route else "sem pedidos classificados"))
    big = sum(1 for r in sel if r["in"] + r["cr"] + r["cw"] > 150_000)
    hyg = 1 - big / len(sel) if sel else None
    parts.append(("Higiene de contexto", 20, hyg, f"{big} respostas com contexto acima de 150 mil"))
    sub_share = s["subagents"]["usd"] / t["usd"] if t["usd"] else 0
    deleg = 1.0 if sub_share <= 0.6 else max(0.0, 1 - (sub_share - 0.6) / 0.4)
    parts.append(("Delegação equilibrada", 15, deleg if sel else None, f"subagentes = {sub_share:.0%} do custo"))
    valid = [(w, v) for _, w, v, _ in parts if v is not None]
    score = round(100 * sum(w * v for w, v in valid) / sum(w for w, _ in valid)) if valid else 0
    grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else "D" if score >= 40 else "E"
    return {"score": score, "grade": grade,
            "parts": [{"name": n, "weight": w, "value": v, "detail": d} for n, w, v, d in parts]}


def live(since=0.0, now=None):
    """Dados leves para a aba "Ao vivo" (consultados a cada poucos segundos)."""
    cfg = load_config()
    now = now or time.time()
    recs = _prepared(cfg)
    events = load_events()
    w5 = [r for r in recs if r["ts"] >= now - 5 * 3600]
    w5usd = sum(r["usd"] for r in w5)
    limits = [e for e in events if e.get("event") == "limit"]
    obs5 = [sum(r["usd"] for r in recs if e["ts"] - 5 * 3600 <= r["ts"] <= e["ts"]) for e in limits if e.get("ts")]
    budget5 = cfg.get("budget_5h_usd") or (min(obs5) if obs5 else 0)
    last_h = sum(r["usd"] for r in recs if r["ts"] >= now - 3600)
    # fluxo por minuto na última hora, por família
    minute0 = int(now // 60) * 60 - 59 * 60
    fams = ("opus", "sonnet", "haiku", "fable", "outro")
    per_min = {f: [0] * 60 for f in fams}
    for r in recs:
        if r["ts"] >= minute0:
            i = int((r["ts"] - minute0) // 60)
            if 0 <= i < 60:
                per_min[r["fam"]][i] += r["in"] + r["out"] + r["cr"] + r["cw"]
    last5 = sum(sum(v[-5:]) for v in per_min.values())
    sess = [e for e in events if e.get("event") in ("session", "fallback") and now - e.get("ts", 0) < 12 * 3600]
    recent = [{"ts": r["ts"], "project": r["project"], "model": r["model"], "fam": r["fam"], "sub": r["sub"],
               "tokens": r["in"] + r["out"] + r["cr"] + r["cw"], "usd": r["usd"], "context": r["in"] + r["cr"] + r["cw"],
               "session": r["session"]} for r in recs[-30:]][::-1]
    today = [r for r in recs if r["ts"] >= now - 86400]
    return {
        "now": now, "mode": "fallback" if sess and sess[-1].get("event") == "fallback" else "claude",
        "window": {"usd": w5usd, "budget": budget5, "calibrated": bool(obs5 and not cfg.get("budget_5h_usd")),
                   "frees_at": (w5[0]["ts"] + 5 * 3600) if w5 else None,
                   "eta_at": (now + (budget5 - w5usd) / last_h * 3600) if (budget5 and last_h > 0 and w5usd < budget5) else None},
        "burn_usd_per_h": last_h, "tokens_per_min": last5 / 5,
        "per_minute": {"start": minute0, "series": {f: v for f, v in per_min.items() if any(v)}},
        "today": {"usd": sum(r["usd"] for r in today), "tokens": sum(r["in"] + r["out"] + r["cr"] + r["cw"] for r in today),
                  "calls": len(today)},
        "recent": recent,
        "events": [e for e in events if e.get("ts", 0) > since and e.get("event") in ("limit", "fallback", "session")][-10:],
    }


def insights(s):
    """Recomendações automáticas. level: good | warning | critical."""
    out = []
    t = s["totals"]

    def add(level, title, detail):
        out.append({"level": level, "title": title, "detail": detail})

    if s["empty"]:
        add("warning", "Sem dados ainda", "Use o Claude Code normalmente; o painel lê ~/.claude/projects automaticamente.")
        return out
    b5 = s["budget"]["5h_usd"]
    if b5:
        pct = s["window5h"]["usd"] / b5
        if pct >= 0.9:
            add("critical", f"Janela de 5 h em {pct:.0%}", "Prefira tarefas L1/L2 agora, delegue ao mt-fast e evite leituras grandes.")
        elif pct >= 0.7:
            add("warning", f"Janela de 5 h em {pct:.0%}", "Ritmo alto: agrupe tarefas e use /compact em sessões longas.")
        if s["eta_min"] is not None and s["eta_min"] < 60:
            add("critical", f"Limite previsto em ~{s['eta_min']:.0f} min", "No ritmo da última hora a janela esgota em breve. Garanta a reserva pronta.")
    else:
        add("warning", "Orçamento ainda não calibrado",
            "Defina budget_5h_usd em config.json ou aguarde o primeiro limite atingido: o painel calibra sozinho.")
    if t["cr"] + t["in"] + t["cw"] > 200_000:
        if t["cache_hit"] < 0.5:
            add("warning", f"Cache de prompt baixo ({t['cache_hit']:.0%})",
                "Sessões curtas ou contexto que muda muito. Mantenha sessões por tarefa e evite editar CLAUDE.md no meio.")
        else:
            add("good", f"Cache de prompt eficiente ({t['cache_hit']:.0%})", "A maior parte da entrada está saindo a 10% do preço.")
    fam_usd = defaultdict(float)
    for m in s["by_model"]:
        fam_usd[family(m["name"])] += m["usd"]
    total_usd = sum(fam_usd.values()) or 1
    lv = s["routing"]["levels"]
    simple = lv.get("L1", 0) + lv.get("L2", 0)
    n = sum(lv.values())
    if n >= 10 and simple / n > 0.5 and fam_usd["opus"] / total_usd > 0.7:
        add("warning", f"{simple / n:.0%} dos pedidos são simples, mas o Opus consome {fam_usd['opus'] / total_usd:.0%}",
            "Abra projetos pelo comando maxtoken (sessão Sonnet) ou delegue mais ao mt-fast.")
    if s["routing"]["overserved"] >= 5:
        add("warning", f"{s['routing']['overserved']} pedidos L1/L2 numa sessão Opus",
            "Esses pedidos poderiam custar uma fração no Haiku/Sonnet.")
    sub = s["subagents"]
    if t["usd"] and sub["usd"] / t["usd"] > 0.6:
        add("warning", f"Subagentes custam {sub['usd'] / t['usd']:.0%} do total",
            "Delegação demais também desperdiça: cada agente recomeça sem contexto. Agrupe tarefas.")
    if t["out"] and t["think"] / max(t["out"], 1) > 0.7 and t["out"] > 50_000:
        add("warning", f"Raciocínio é {t['think'] / t['out']:.0%} da saída",
            "Para tarefas rotineiras, um effort menor (low/medium) costuma bastar.")
    big = [x for x in s["sessions"] if x["calls"] and (x["in"] + x["cr"] + x["cw"]) / x["calls"] > 150_000]
    if big:
        add("warning", f"{len(big)} sessão(ões) com contexto acima de 150 mil tokens por chamada",
            "Cada resposta reenvia todo esse contexto. Use /compact ou abra uma sessão nova por tarefa.")
    missing = [r["model"] for r in s["reserves"] if r.get("status") == "ausente"]
    if missing:
        add("warning", f"Reserva não encontrada no OmniRoute: {', '.join(missing)}",
            "O fallback pula essa reserva. Use um ID de /v1/models ou uma rota auto/*.")
    if s["fallback_ready"]:
        add("good", "IA reserva pronta", f"OmniRoute respondeu com {s['omniroute']['models']} modelos disponíveis.")
    else:
        o = s["omniroute"] or {}
        why = "defina OMNIROUTE_API_KEY" if not o.get("key_set") else f"OmniRoute indisponível ({o.get('error') or 'sem resposta'})"
        add("critical" if s["limits"] else "warning", "Reserva NÃO está pronta", f"Se o Claude acabar agora, não há para onde ir: {why}.")
    return out


# ------------------------------------------------------------------ demonstração
def make_demo(root):
    """Gera transcrições e eventos sintéticos realistas (para testes e capturas de tela)."""
    rnd = random.Random(7)
    now = time.time()
    proj_dir = os.path.join(root, "projects", "-demo")
    os.makedirs(proj_dir, exist_ok=True)
    projects = [("loja-api", "claude-opus-5-5"), ("site-blog", "claude-sonnet-5-5"),
                ("etl-vendas", "claude-sonnet-5-5"), ("app-mobile", "claude-opus-5-5")]
    events = []
    for s in range(48):
        proj, main = rnd.choice(projects)
        sid = f"demo-{s:03d}"
        t0 = now - rnd.uniform(3600, 14 * 86400)
        ctx = rnd.randint(8000, 30000)
        lines = []
        for i in range(rnd.randint(6, 40)):
            ts = t0 + i * rnd.uniform(20, 240)
            if ts > now:
                break
            sub = rnd.random() < 0.25
            model = "claude-haiku-5-5" if sub and rnd.random() < 0.7 else ("claude-sonnet-5-5" if sub else main)
            ctx += rnd.randint(500, 9000)
            usage = {"input_tokens": rnd.randint(1, 400), "output_tokens": rnd.randint(150, 4000),
                     "cache_read_input_tokens": int(ctx * rnd.uniform(0.6, 0.97)),
                     "cache_creation_input_tokens": rnd.randint(300, 9000),
                     "cache_creation": {"ephemeral_1h_input_tokens": 0},
                     "output_tokens_details": {"thinking_tokens": rnd.randint(0, 1500)}}
            lines.append({"type": "assistant", "sessionId": sid, "cwd": f"/home/dev/{proj}", "isSidechain": sub,
                          "timestamp": datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z"),
                          "message": {"id": f"{sid}-{i}", "model": model, "usage": usage}})
            lvl = rnd.choices(["L1", "L2", "L3", "L4", "L5"], [3, 4, 3, 2, 1])[0]
            sug = {"L1": None, "L2": "haiku", "L3": "sonnet", "L4": "opus", "L5": "opus"}[lvl]
            events.append({"ts": ts, "event": "route", "level": lvl, "suggested": sug,
                           "main": "opus" if "opus" in main else "sonnet"})
        with open(os.path.join(proj_dir, sid + ".jsonl"), "w", encoding="utf-8") as fh:
            for ln in lines:
                fh.write(json.dumps(ln) + "\n")
    # sessão em andamento: respostas ao longo da última hora
    lines, ctx = [], 12000
    for i in range(26):
        ts = now - 3500 + i * rnd.uniform(90, 135)
        if ts > now:
            break
        sub = rnd.random() < 0.3
        model = "claude-haiku-5-5" if sub else "claude-sonnet-5-5"
        ctx += rnd.randint(800, 6000)
        usage = {"input_tokens": rnd.randint(1, 300), "output_tokens": rnd.randint(200, 3000),
                 "cache_read_input_tokens": int(ctx * 0.9), "cache_creation_input_tokens": rnd.randint(300, 5000)}
        lines.append({"type": "assistant", "sessionId": "demo-agora", "cwd": "/home/dev/etl-vendas", "isSidechain": sub,
                      "timestamp": datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z"),
                      "message": {"id": f"agora-{i}", "model": model, "usage": usage}})
        lvl = rnd.choices(["L1", "L2", "L3", "L4"], [3, 4, 3, 1])[0]
        events.append({"ts": ts, "event": "route", "level": lvl, "main": "sonnet",
                       "suggested": {"L1": None, "L2": "haiku", "L3": "sonnet", "L4": "opus"}[lvl]})
    with open(os.path.join(proj_dir, "demo-agora.jsonl"), "w", encoding="utf-8") as fh:
        for ln in lines:
            fh.write(json.dumps(ln) + "\n")
    events.append({"ts": now - 3600, "event": "session", "model": "sonnet"})

    # o limite acontece no pico real da janela de 5 h dos últimos 7 dias (como na vida real)
    pts = []
    for fn in os.listdir(proj_dir):
        with open(os.path.join(proj_dir, fn), encoding="utf-8") as fh:
            for ln in fh:
                d = json.loads(ln)
                u = d["message"]["usage"]
                r = {"model": d["message"]["model"], "in": u["input_tokens"], "out": u["output_tokens"],
                     "cr": u["cache_read_input_tokens"], "cw": u["cache_creation_input_tokens"], "cw1h": 0}
                ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
                if now - 7 * 86400 <= ts <= now - 6 * 3600:
                    pts.append((ts, cost(r, DEFAULT_CONFIG)))
    pts.sort()
    best, limit_ts, j, acc = -1.0, now - 2.5 * 86400, 0, 0.0
    for i, (ts, c) in enumerate(pts):
        acc += c
        while pts[j][0] < ts - 5 * 3600:
            acc -= pts[j][1]; j += 1
        if acc > best:
            best, limit_ts = acc, ts

    # sessão de fallback: atendida por IAs reservas via OmniRoute depois do limite
    t0 = limit_ts + 60
    lines = []
    for i in range(22):
        model = "glm-5.2" if i % 4 else "kimi-k3"
        usage = {"input_tokens": rnd.randint(200, 3000), "output_tokens": rnd.randint(200, 3000),
                 "cache_read_input_tokens": rnd.randint(20000, 60000), "cache_creation_input_tokens": rnd.randint(0, 4000)}
        lines.append({"type": "assistant", "sessionId": "demo-fallback", "cwd": "/home/dev/loja-api", "isSidechain": False,
                      "timestamp": datetime.fromtimestamp(t0 + i * 150, timezone.utc).isoformat().replace("+00:00", "Z"),
                      "message": {"id": f"fb-{i}", "model": model, "usage": usage}})
    with open(os.path.join(proj_dir, "demo-fallback.jsonl"), "w", encoding="utf-8") as fh:
        for ln in lines:
            fh.write(json.dumps(ln) + "\n")
    events.append({"ts": limit_ts, "event": "limit", "kind": "rate_limit"})
    events.append({"ts": limit_ts + 30, "event": "fallback", "model": "auto/coding:free"})
    events.sort(key=lambda e: e["ts"])
    os.makedirs(os.path.join(root, "state"), exist_ok=True)
    with open(os.path.join(root, "state", "events.jsonl"), "w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e) + "\n")
    print(f"Dados de demonstração em {root}. Rode com:\n"
          f"  MT_CLAUDE_PROJECTS={root}/projects MT_STATE_DIR={root}/state maxtoken dashboard\n"
          f"Para ver o painel se mexer, em outro terminal: python3 scripts/usage.py --demo-live {root}")


def demo_live(root, interval=4.0):
    """Simula uso em tempo real: acrescenta respostas à demonstração a cada poucos segundos."""
    rnd = random.Random()
    path = os.path.join(root, "projects", "-demo", "demo-agora.jsonl")
    ev_path = os.path.join(root, "state", "events.jsonl")
    projects = ["etl-vendas", "loja-api", "site-blog", "app-mobile"]
    i, ctx = 0, 40000
    print(f"Simulando uso ao vivo em {root} (Ctrl+C para parar)...")
    try:
        while True:
            sub = rnd.random() < 0.3
            model = "claude-haiku-5-5" if sub else rnd.choice(["claude-sonnet-5-5", "claude-sonnet-5-5", "claude-opus-5-5"])
            ctx = ctx + rnd.randint(500, 7000) if rnd.random() > 0.05 else 15000
            usage = {"input_tokens": rnd.randint(1, 300), "output_tokens": rnd.randint(150, 3500),
                     "cache_read_input_tokens": int(ctx * rnd.uniform(0.7, 0.95)),
                     "cache_creation_input_tokens": rnd.randint(200, 6000)}
            line = {"type": "assistant", "sessionId": "demo-agora", "cwd": "/home/dev/" + rnd.choice(projects),
                    "isSidechain": sub, "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "message": {"id": f"live-{time.time()}-{i}", "model": model, "usage": usage}}
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(line) + "\n")
            lvl = rnd.choices(["L1", "L2", "L3", "L4", "L5"], [3, 4, 3, 2, 1])[0]
            with open(ev_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": time.time(), "event": "route", "level": lvl, "main": "sonnet",
                                     "suggested": {"L1": None, "L2": "haiku", "L3": "sonnet", "L4": "opus", "L5": "opus"}[lvl]}) + "\n")
            i += 1
            time.sleep(interval * rnd.uniform(0.5, 1.5))
    except KeyboardInterrupt:
        print("\nSimulação encerrada.")


def brief(s):
    """Resumo curto em texto (para o comando /painel dentro do Claude Code)."""
    if s["empty"]:
        return "Sem uso registrado ainda."
    b5 = s["budget"]["5h_usd"]
    w5 = f"{s['window5h']['usd'] / b5:.0%} do orçamento" if b5 else f"US$ {s['window5h']['usd']:.2f} (orçamento não calibrado)"
    lines = [
        f"Janela 5 h: {w5} | semana: US$ {s['week']['usd']:.2f} | hoje: US$ {s['today']['usd']:.2f} "
        f"| ritmo: US$ {s['burn_usd_per_h']:.2f}/h | cache: {s['totals']['cache_hit']:.0%}",
        "Modelos (7 d): " + ", ".join(f"{m['name']} US$ {m['usd']:.2f}" for m in s["by_model"][:4]),
        "Reserva: " + ("pronta" if s["fallback_ready"] else "NÃO pronta") + f" | modo: {s['mode']}",
    ]
    lines += [f"[{i['level']}] {i['title']}: {i['detail']}" for i in s["insights"]]
    return "\n".join(lines)


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if len(sys.argv) > 2 and sys.argv[1] == "--demo":
        make_demo(sys.argv[2])
    elif len(sys.argv) > 2 and sys.argv[1] == "--demo-live":
        demo_live(sys.argv[2])
    elif "--brief" in sys.argv:
        print(brief(summarize(probe="--no-probe" not in sys.argv)))
    else:
        print(json.dumps(summarize(probe="--no-probe" not in sys.argv), indent=1, default=str))
