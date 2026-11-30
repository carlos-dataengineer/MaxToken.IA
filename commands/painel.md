---
description: Resumo do consumo de tokens, orçamento da janela de 5 h, IAs reservas e recomendações
allowed-tools: Bash(sh:*)
---
Dados locais do painel MaxToken.IA:

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/mt-python" "${CLAUDE_PLUGIN_ROOT}/scripts/usage.py" --brief`

Apresente ao usuário em até 8 linhas: situação da janela de 5 h e da semana, se a reserva está pronta e as 2 recomendações mais importantes. Termine lembrando que o painel completo abre com `maxtoken dashboard`.
