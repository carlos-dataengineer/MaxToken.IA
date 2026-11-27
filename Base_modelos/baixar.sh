#!/usr/bin/env bash
# Baixa os projetos originais usados como base do MaxToken.IA, exatamente no commit
# estudado (manifesto.tsv), sem nenhuma alteração. Uso: ./baixar.sh [pasta ...]
# Cada projeto mantém a própria licença (veja README.md).
set -euo pipefail
BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v git >/dev/null || { echo "git não encontrado" >&2; exit 1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
want=" $* "
while IFS=$'\t' read -r name url sha lic; do
  case "$name" in ''|\#*) continue ;; esac
  [ "$#" -eq 0 ] || [[ "$want" == *" $name "* ]] || continue
  dest="$BASE/$name"
  if grep -qx "$name $sha" "$BASE/.baixados" 2>/dev/null && [ -d "$dest" ]; then
    echo "✔ $name já está no commit ${sha:0:10}"; continue
  fi
  echo "▶ $name ($lic) @ ${sha:0:10}"
  repo="$TMP/$name"
  git init -q "$repo"
  git -C "$repo" fetch -q --depth 1 "$url" "$sha"
  got="$(git -C "$repo" rev-parse FETCH_HEAD)"
  [ "$got" = "$sha" ] || { echo "✘ $name: commit recebido $got difere do manifesto" >&2; exit 1; }
  rm -rf "${BASE:?}/${name:?}"
  mkdir -p "$dest"
  git -C "$repo" archive "$sha" | tar -x -C "$dest"
  grep -v "^$name " "$BASE/.baixados" 2>/dev/null > "$TMP/b" || true
  echo "$name $sha" >> "$TMP/b"; mv "$TMP/b" "$BASE/.baixados"
  echo "  ✔ $(find "$dest" -type f | wc -l | tr -d ' ') arquivos em $dest"
done < "$BASE/manifesto.tsv"
