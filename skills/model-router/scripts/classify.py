#!/usr/bin/env python3
"""Classificador local de complexidade (zero tokens: nao chama nenhum LLM).

Uso:
  python3 classify.py "texto do pedido"
  echo "texto" | python3 classify.py
  python3 classify.py --json "texto"

Saida: nivel L1-L5, modelo sugerido, effort, motivos.
Heuristica inspirada em elisionist/prompt-router (sinais ponderados L1-L5)
e lm-sys/RouteLLM (limiar calibravel entre modelo forte e fraco).
"""
import json, re, sys

# Sinais que SOBEM a complexidade (peso, regex). Portugues + ingles.
UP = [
    (22, r"\b(arquitetur\w*|architect\w*|design de sistema|system design|trade-?offs?)\b"),
    (22, r"\b(debug\w*|bug|race condition|deadlock|vazamento de mem\w*|memory leak|stack ?trace|traceback|segfault)\b"),
    (20, r"\b(seguran\w*|security|vulnerab\w*|criptogra\w*|auth\w*|exploit|cve)\b"),
    (18, r"\b(refator\w*|refactor\w*|migra\w*|migrat\w*)\b"),
    (18, r"\b(prov[ae]\w*|proof|teorema|theorem|otimiza\w* matem\w*|complexidade assint\w*|algoritm\w*)\b"),
    (15, r"\b(concorr\w*|concurren\w*|paralel\w*|distribu\w*|thread\w*|async\w*|escal\w*|scal\w*)\b"),
    (18, r"\b(por que|porque n[aã]o|why|investig\w*|causa raiz|root cause|analis\w*|analy[sz]\w*|compar\w*|avali\w*|recomend\w*|recommend\w*)\b"),
    (12, r"\b(planej\w*|plan\w*|estrat[eé]g\w*|strateg\w*|roadmap)\b"),
    (12, r"\b(v[aá]rios arquivos|multi-?file|todo o (projeto|reposit[oó]rio)|codebase|monorepo|end-to-end)\b"),
    (10, r"\b(implement\w*|construi\w*|build|cri[ae]r? (um|uma) (sistema|app|api|servi[cç]o))\b"),
    (10, r"\b(produ[cç][aã]o|production|cr[ií]tic\w*|high[- ]stakes|financeir\w*|m[eé]dic\w*|jur[ií]dic\w*|legal)\b"),
    (8,  r"\b(passo a passo|step by step|detalhad\w*|in depth|profund\w*|completo|exhaustive)\b"),
]
# Sinais que DESCEM a complexidade.
DOWN = [
    (18, r"^\s*(oi|ol[aá]|bom dia|boa tarde|boa noite|hi|hello|hey|obrigad\w*|thanks?|valeu)\b"),
    (14, r"\b(traduz\w*|translate|corrig\w* (a )?ortografia|typo|renome\w*|rename|formata\w*|format)\b"),
    (12, r"\b(resum\w*|summari[sz]\w*|list[ae]r?|extrai\w*|extract|converte\w*|convert)\b"),
    (10, r"\b(o que [eé]|what is|defin\w*|significa|meaning of|quanto [eé]|how much is)\b"),
    (10, r"\b(boilerplate|stub|template|exemplo simples|simple example|hello world|regex simples)\b"),
    (8,  r"\b(r[aá]pido|quick|curto|short|em uma frase|one line|sim ou n[aã]o|yes or no)\b"),
]
# Palavras que proibem o modelo barato (guarda de qualidade).
NEVER_CHEAP = r"\b(debug\w*|bug|seguran\w*|security|vulnerab\w*|arquitetur\w*|architect\w*|race condition|deadlock|produ[cç][aã]o|production|financeir\w*|m[eé]dic\w*|jur[ií]dic\w*)\b"

LEVELS = [  # (limite superior do score, nivel, rotulo, modelo, effort)
    (20,  "L1", "trivial",  "haiku",  "low"),
    (35,  "L2", "simples",  "haiku",  "medium"),
    (58,  "L3", "moderado", "sonnet", "medium"),
    (78,  "L4", "complexo", "opus",   "high"),
    (999, "L5", "expert",   "opus",   "xhigh"),
]

def classify(text: str) -> dict:
    t = text.lower()
    score, why = 25.0, []
    for w, rx in UP:
        if re.search(rx, t):
            score += w; why.append(f"+{w} {rx.split('(')[1].split('|')[0]}")
    for w, rx in DOWN:
        if re.search(rx, t):
            score -= w; why.append(f"-{w} {rx.split('(')[1].split('|')[0]}")
    words = len(t.split())
    code_blocks = t.count("```") // 2
    lines = t.count("\n") + 1
    if words > 400: score += 15; why.append("+15 pedido longo (>400 palavras)")
    elif words > 150: score += 8; why.append("+8 pedido medio (>150 palavras)")
    elif words < 12: score -= 8; why.append("-8 pedido curto (<12 palavras)")
    if code_blocks: score += min(6 * code_blocks, 18); why.append(f"+{min(6*code_blocks,18)} {code_blocks} bloco(s) de codigo")
    if lines > 80: score += 8; why.append("+8 muitas linhas coladas")
    steps = len(re.findall(r"^\s*(\d+[.)]|[-*])\s", text, re.M))
    if steps >= 4: score += 8; why.append(f"+8 {steps} sub-tarefas enumeradas")
    if t.count("?") >= 3: score += 6; why.append("+6 varias perguntas")
    score = max(0.0, min(100.0, score))

    for top, lvl, label, model, effort in LEVELS:
        if score < top: break
    guard = bool(re.search(NEVER_CHEAP, t))
    if guard and model == "haiku":
        lvl, label, model, effort = "L3", "moderado (guarda)", "sonnet", "medium"
        why.append("guarda: tema sensivel nunca vai para haiku")
    return {"score": round(score, 1), "level": lvl, "label": label,
            "model": model, "effort": effort, "guard": guard,
            "tokens_est": int(len(text) / 4), "reasons": why}

def main():
    args = sys.argv[1:]
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    text = " ".join(args) if args else sys.stdin.read()
    r = classify(text)
    if as_json:
        print(json.dumps(r, ensure_ascii=False)); return
    print(f"{r['level']} {r['label']} (score {r['score']}) -> model={r['model']} effort={r['effort']}")
    for x in r["reasons"]: print("  ", x)

if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
