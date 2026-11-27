#!/usr/bin/env bash
# Gera o pacote de release do MaxToken.IA: maxtoken-<versão>.zip + .sha256
# Uso: scripts/build_release.sh [pasta-de-saída]   (padrão: dist/)
# Empacota exatamente o que está commitado (git archive), sem arquivos locais.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$ROOT/dist}"
VERSION="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$ROOT/.claude-plugin/plugin.json")"
NAME="maxtoken-$VERSION"
mkdir -p "$OUT"
git -C "$ROOT" archive --format=zip --prefix="$NAME/" -o "$OUT/$NAME.zip" HEAD
( cd "$OUT" && if command -v sha256sum >/dev/null; then sha256sum "$NAME.zip"; else shasum -a 256 "$NAME.zip"; fi > "$NAME.zip.sha256" )
echo "$OUT/$NAME.zip"
echo "$OUT/$NAME.zip.sha256"
