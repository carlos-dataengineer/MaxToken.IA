---
name: model-router
description: Roteador Claude-first para economizar tokens sem perder qualidade. Use antes de executar uma tarefa nova ou um lote de tarefas para decidir se ela deve ser respondida direto, delegada a mt-fast (haiku), mt-balanced (sonnet) ou mt-deep (opus). Use também quando o usuário falar em economizar tokens, custo, modelo mais barato ou limite de uso.
---

# model-router (Claude-first)

Ordem de prioridade do plugin:
1. **Claude para tudo.** Outros modelos só entram quando o limite do Claude estoura
   (o lançador `maxtoken` cuida disso, nunca você).
2. **Dentro do Claude, o menor modelo que entrega com qualidade.**
3. **Toda troca para fora do Claude é avisada ao usuário.** Se o contexto disser
   que a sessão está em MODO FALLBACK, diga isso na primeira resposta.

## Classificar (custo zero)

O hook `UserPromptSubmit` já injeta uma linha `[router] Lx ...`. Para classificar
outra tarefa (por ex. uma sub-tarefa de um plano):

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/mt-python" "${CLAUDE_PLUGIN_ROOT}/skills/model-router/scripts/classify.py" "<tarefa>"
```

| Nível | Exemplo | Onde executar |
|---|---|---|
| L1 trivial | saudação, definição, typo, tradução curta | Responda direto, curto. Não delegue. |
| L2 simples | boilerplate, stubs/testes que copiam padrão, resumo, extração, varrer muitos arquivos | agente `mt-fast` (haiku) |
| L3 moderado | feature comum, refatoração local, comparação, pesquisa | agente `mt-balanced` (sonnet) ou a própria sessão se ela já for sonnet |
| L4/L5 | debugging difícil, arquitetura, segurança, concorrência, produção | sessão principal; se ela for sonnet, `mt-deep` (opus) |

## Delegar bem (é aqui que se economiza)

- Prompt **autocontido**: objetivo, caminhos exatos, restrições, critério de pronto.
- Peça **resposta curta** (o que fez, arquivos, como verificou). Nunca peça o arquivo inteiro de volta.
- **Agrupe** tarefas L2 parecidas num único agente; rode agentes independentes em paralelo.
- **Verifique** com teste/compilador/linter, não relendo tudo.
- Se o agente responder `ESCALAR:`, refaça um nível acima (haiku → sonnet → opus).

## Guardas de qualidade

- Haiku nunca recebe debugging, segurança, arquitetura, concorrência, código financeiro/médico/jurídico.
- Na dúvida entre dois níveis, escolha o mais alto.
- Delegar tem custo fixo (o agente começa sem contexto): para tarefas pequenas que você
  já tem em contexto, faça direto.

## Economia independente de modelo

- `grep`/leituras por intervalo em vez de abrir arquivos grandes inteiros.
- Respostas sem preâmbulo e sem repetir o que acabou de fazer.
