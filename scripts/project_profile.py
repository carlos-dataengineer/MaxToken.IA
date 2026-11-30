#!/usr/bin/env python3
"""Mede a complexidade do PROJETO (nao do prompt) sem gastar tokens.

Sinais: numero de arquivos de codigo, linhas, linguagens, monorepo,
infra (docker/k8s/terraform), testes, dominio sensivel.
Saida JSON: {"level": "L1".."L5", "model": "haiku|sonnet|opus", ...}
Cache em ~/.cache/maxtoken/profiles/ (recalcula a cada 24h).
"""
import hashlib, json, os, re, sys, time

CODE = {".py",".js",".ts",".tsx",".jsx",".go",".rs",".java",".kt",".rb",".php",".cs",
        ".c",".cc",".cpp",".h",".swift",".scala",".sql",".vue",".svelte",".dart",".ex"}
SKIP = {".git","node_modules","dist","build",".next","venv",".venv","__pycache__",
        "target","vendor",".claude",".idea",".vscode","coverage"}
SENSITIVE = re.compile(r"(payment|billing|stripe|auth|oauth|crypto|wallet|bank|medical|hipaa|kyc|pix)", re.I)

def scan(root, max_files=20000, budget=None):
    """Varre o projeto; para no limite de arquivos ou de tempo (MT_PROFILE_BUDGET, padrão 4 s),
    para não atrasar o início da sessão em pastas enormes (ex.: a pasta do usuário inteira)."""
    budget = float(os.environ.get("MT_PROFILE_BUDGET", "4")) if budget is None else budget
    deadline = time.monotonic() + budget
    files = lines = 0; langs = {}; infra = set(); tests = 0; sensitive = set(); pkgs = 0
    for d, dirs, fs in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if time.monotonic() > deadline: break
        for f in fs:
            low = f.lower()
            if low in ("dockerfile","docker-compose.yml","compose.yaml") or low.endswith((".tf",".tfvars")): infra.add("docker/terraform")
            if low.endswith((".yaml",".yml")) and ("k8s" in d or "helm" in d or "kubernetes" in d): infra.add("kubernetes")
            if low in ("package.json","pyproject.toml","go.mod","cargo.toml","pom.xml"): pkgs += 1
            ext = os.path.splitext(low)[1]
            if ext not in CODE: continue
            files += 1
            if files > max_files: return files, lines, langs, infra, tests, sensitive, pkgs
            langs[ext] = langs.get(ext, 0) + 1
            if "test" in low or "spec" in low: tests += 1
            m = SENSITIVE.search(os.path.join(d, f))
            if m: sensitive.add(m.group(1).lower())
            try:
                if os.path.getsize(os.path.join(d, f)) < 2_000_000:
                    with open(os.path.join(d, f), "rb") as fh: lines += fh.read().count(b"\n")
            except OSError: pass
    return files, lines, langs, infra, tests, sensitive, pkgs

def profile(root):
    files, lines, langs, infra, tests, sensitive, pkgs = scan(root)
    score = 0
    score += 10 if files > 20 else 0
    score += 15 if files > 150 else 0
    score += 15 if lines > 20000 else (8 if lines > 3000 else 0)
    score += 10 if len(langs) >= 3 else 0
    score += 10 if pkgs >= 3 else 0            # monorepo
    score += 10 if infra else 0
    score += 15 if sensitive else 0
    for top, lvl, model in ((15,"L1","haiku"),(30,"L2","haiku"),(50,"L3","sonnet"),(70,"L4","opus"),(999,"L5","opus")):
        if score < top: break
    main_model = "opus" if lvl in ("L4", "L5") else "sonnet"
    return {"level": lvl, "model": model, "main_model": main_model, "score": score, "files": files, "lines": lines,
            "languages": sorted(langs, key=langs.get, reverse=True)[:5],
            "infra": sorted(infra), "sensitive": sorted(sensitive), "packages": pkgs,
            "updated": int(time.time())}

def profile_cached(root, force=False, ttl=86400):
    state = os.environ.get("MT_STATE_DIR", os.path.join(os.path.expanduser("~"), ".cache", "maxtoken"))
    key = hashlib.sha1(os.path.abspath(root).encode()).hexdigest()[:16]
    cache = os.path.join(state, "profiles", key + ".json")
    if not force:
        try:
            with open(cache, encoding="utf-8") as fh: p = json.load(fh)
            if time.time() - p.get("updated", 0) < ttl:
                return p
        except (OSError, ValueError): pass
    p = profile(root)
    try:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "w", encoding="utf-8") as fh: json.dump(p, fh)
    except OSError: pass
    return p

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0] if args else os.getcwd()
    if os.name == "nt" and re.match(r"^/[a-zA-Z](/|$)", root):  # Git Bash: /c/Users/... -> C:/Users/...
        root = root[1].upper() + ":/" + root[3:]
    p = profile_cached(root, force="--force" in sys.argv)
    if "--model" in sys.argv:
        print(p["main_model"])
    elif "--summary" in sys.argv:
        print(f'{p["main_model"]}\tprojeto {p["level"]}: {p["files"]} arquivos, {p["lines"]} linhas')
    else:
        print(json.dumps(p))

if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: terminal e pipes não usam UTF-8 por padrão
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
