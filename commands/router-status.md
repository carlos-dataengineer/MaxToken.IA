---
description: Mostra o perfil do projeto, o modelo escolhido e o modo (Claude ou fallback)
allowed-tools: Bash(sh:*)
---
Perfil do projeto: !`sh "${CLAUDE_PLUGIN_ROOT}/scripts/mt-python" "${CLAUDE_PLUGIN_ROOT}/scripts/project_profile.py" "$PWD"`
Modo: !`printf '%s' "${MT_MODE:-claude (iniciado sem maxtoken)}"` | Modelo principal: !`printf '%s' "${MT_MAIN_MODEL:-${ANTHROPIC_MODEL:-padrão do Claude Code}}"`

Mostre ao usuário, em até 6 linhas: nível do projeto, modelo principal, se está no Claude ou em fallback (OmniRoute) e uma dica curta de economia para este projeto.
