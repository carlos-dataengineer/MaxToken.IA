# Arquitetura

## Ciclo de vida

```mermaid
sequenceDiagram
    participant U as Usuário
    participant L as maxtoken (bash)
    participant C as Claude Code
    participant H as router_hook.py
    participant O as OmniRoute
    U->>L: maxtoken
    L->>L: project_profile.py → sonnet|opus
    L->>C: claude --model X (MT_MODE=claude, MT_RUN_ID)
    C->>H: SessionStart → política + perfil (additionalContext)
    loop cada pedido
        C->>H: UserPromptSubmit → classify → "[router] Lx → agente"
        C->>C: responde ou delega (mt-fast / mt-balanced / mt-deep)
    end
    C-->>H: StopFailure(rate_limit | billing_error | server_error) → limit-RUN_ID.json + notificação
    C->>L: sai
    L->>O: fallback.py plan → /v1/models (reservas válidas) + estimativa de volta do Claude
    L->>U: ⚠️ motivo · Claude libera em ~X · continuar fora do Claude? [s/N]
    U->>L: s
    L->>C: env limpo (sem ANTHROPIC_* herdadas) + claude --continue (ANTHROPIC_BASE_URL=OmniRoute, MT_MODE=fallback)
    C->>H: SessionStart / cada pedido → "Fora do Claude" + "já dá para voltar" quando a janela renova
```

## Painel de tokens

```mermaid
flowchart LR
    T["~/.claude/projects (jsonl)<br/>uso por resposta"] --> U["usage.py<br/>dedup · custo · janelas · insights"]
    E["events.jsonl<br/>route · limit · session · fallback"] --> U
    C["config.json<br/>orçamentos · reservas · preços"] --> U
    O["OmniRoute /v1/models"] -.->|verificação| U
    U --> S["dashboard.py<br/>127.0.0.1:8787 /api/summary"]
    S --> H["dashboard/index.html<br/>SVG sem dependências"]
    U --> B["comando /painel<br/>resumo em texto"]
```

- Cada resposta aparece no transcript uma vez por bloco de conteúdo; o coletor deduplica pelo `message.id`.
- Custo equivalente: entrada × preço, saída × preço, leitura de cache × 0,1, escrita de cache × 1,25 (5 min) ou × 2 (1 h).
- Orçamento da janela de 5 h: definido pelo usuário ou calibrado com o menor gasto observado em uma janela que terminou num limite.
- O coletor guarda em cache o resultado por arquivo (mtime), então o painel atualiza sem reler tudo.

## Decisões

| Decisão | Motivo |
|---|---|
| Classificação local por regex e pesos | Custo zero de tokens e latência abaixo de 1 ms. Um classificador baseado em LLM gastaria justamente o que queremos economizar. |
| Sessão principal com piso Sonnet | Um projeto pequeno ainda pode ter uma tarefa difícil. O Haiku fica só para subagentes com escopo fechado. |
| Fallback no lançador, não em proxy permanente | A regra 1 diz Claude para tudo. Um proxy no meio do tráfego Claude seria um ponto de falha e de latência sem necessidade. |
| Confirmação antes de sair do Claude | Regra 3: o usuário sempre sabe e decide (`MT_FALLBACK=auto` dispensa só a pergunta, nunca o aviso). |
| Cache de perfil fora do projeto | Não deixa arquivos no repositório do usuário. |
| Painel com servidor só em 127.0.0.1 e HTML sem CDN | Dados de uso são privados. Funciona offline e sem dependências. |
| Fallback só para falhas de capacidade ou cobrança | Inspirado na classificação de falhas do free-claude-code: pedido inválido, contexto grande demais ou autenticação falhariam igual em outro modelo. |
| Ambiente limpo ao trocar para a reserva | Variáveis `ANTHROPIC_*` herdadas poderiam vazar credenciais para o gateway ou apontar para o lugar errado. |
| Custo equivalente como unidade dos limites | Os limites dos planos não são publicados em tokens. O custo pondera modelo e cache de forma consistente. |

## Contratos dos hooks

- Entrada: JSON no stdin (`prompt`, `cwd`, `session_id`...).
- Saída: JSON com `hookSpecificOutput.additionalContext` e, quando preciso, `systemMessage`.
- Qualquer exceção resulta em exit 0 sem saída.
