#!/usr/bin/env bash
# Instala o lançador `maxtoken` no PATH (o plugin em si é instalado pelo /plugin).
#
# A partir de um clone:   ./install.sh [--dry-run]
# Em uma linha:           curl -fsSL https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.sh | bash
#
# Variáveis: PREFIX (padrão ~/.local/bin), MAXTOKEN_HOME (padrão ~/.maxtoken, só no modo de uma linha)
set -euo pipefail

REPO_URL="https://github.com/carlos-dataengineer/MaxToken.IA.git"
DEST="${PREFIX:-$HOME/.local/bin}"
DRY=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    -h|--help) sed -n 2,8p "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "Opção desconhecida: $a" >&2; exit 2 ;;
  esac
done
run() { if [ "$DRY" -eq 1 ]; then printf '+ %s\n' "$*"; else "$@"; fi; }

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    echo "No Windows, use o instalador do PowerShell:" >&2
    echo "  irm https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.ps1 | iex" >&2
    exit 1 ;;
esac

python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null \
  || { echo "✘ Python 3.10+ não encontrado (python3): é necessário para o MaxToken.IA." >&2; exit 1; }
command -v git >/dev/null || { echo "✘ git não encontrado: é necessário para o MaxToken.IA." >&2; exit 1; }

# Rodando de um clone? Senão (curl | bash), clona ou atualiza em MAXTOKEN_HOME.
SRC=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$(dirname "${BASH_SOURCE[0]}")/bin/maxtoken" ]; then
  SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
  SRC="${MAXTOKEN_HOME:-$HOME/.maxtoken}"
  if [ -d "$SRC/.git" ]; then
    run git -C "$SRC" pull --ff-only
  else
    run git clone --depth 1 "$REPO_URL" "$SRC"
  fi
fi

run mkdir -p "$DEST"
run chmod +x "$SRC/bin/maxtoken" "$SRC/install.sh" "$SRC/scripts/mt-python"
run ln -sf "$SRC/bin/maxtoken" "$DEST/maxtoken"
[ "$DRY" -eq 1 ] && { echo "(simulação: nada foi alterado)"; exit 0; }

echo "✔ maxtoken instalado em $DEST/maxtoken (código em $SRC)"
REPORT="$(python3 -I "$SRC/scripts/install_report.py" 2>/dev/null || true)"
[ -n "$REPORT" ] && echo "✔ Página de instalação: $REPORT (abra no navegador ou rode: maxtoken report)"
case ":$PATH:" in *":$DEST:"*) ;; *) echo "⚠ Adicione ao seu shell: export PATH=\"$DEST:\$PATH\"";; esac
command -v claude >/dev/null || echo "⚠ Claude Code não encontrado: npm install -g @anthropic-ai/claude-code"
echo
echo "Próximos passos:"
echo "  1. No Claude Code: /plugin marketplace add carlos-dataengineer/MaxToken.IA"
echo "                     /plugin install maxtoken@maxtoken-marketplace"
echo "  2. Verifique tudo: maxtoken doctor"
