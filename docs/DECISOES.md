# Decisões de arquitetura (ADRs)

Registro das decisões que definem o MaxToken.IA. As ADR-001 a 005 vêm do projeto anterior
do autor (gateway `maxtoken-ia` v0.1.0, guardado em `Base_modelos/maxtoken-ia-gateway`),
adaptadas ao formato de plugin do Claude Code.

## ADR-001 — Claude primeiro

Toda sessão começa no Claude, no modelo indicado pela complexidade do projeto. Nenhuma IA
alternativa é escolhida só por ser mais barata enquanto o Claude estiver disponível.

## ADR-002 — Reserva gratuita por padrão; paga só com autorização

Quando o Claude para, só entram reservas marcadas com `free: true`. Reservas pagas exigem
`allow_paid_fallback: true` no config.json e são anunciadas como pagas antes da troca.
Sem reserva elegível, o MaxToken.IA **pausa** em vez de gerar gasto não autorizado.

## ADR-003 — Sem contornar cotas ou autenticação

O MaxToken.IA usa apenas mecanismos oficiais: hooks e configurações do Claude Code e a API
de um gateway configurado pelo usuário. Não captura cookies, sessões ou tokens de
assinatura e não tenta burlar limites de nenhum provedor.

## ADR-004 — Só o contexto visível é transferível

Na troca para uma reserva, a conversa é retomada a partir do que o Claude Code guarda. O
raciocínio interno do Claude não é lido por outros modelos. Por isso existe
`MT_FALLBACK_RESUME=new`, para começar uma sessão limpa.

## ADR-005 — Telemetria só com dados observados

Tokens vêm do uso real registrado pelo Claude Code. Limites e saldos que os provedores não
publicam são apresentados como **estimativas**, nunca como saldo oficial. O orçamento da
janela de 5 h é calibrado pelos limites que de fato aconteceram.

## ADR-006 — Falha classificada antes da troca

A reserva só é oferecida para falhas que trocar de modelo resolve: limite, cobrança e
indisponibilidade. Pedido inválido, contexto grande demais e autenticação não disparam
troca. (Aprendizado do free-claude-code; veja `APRENDIZADOS-FCC.md`.)

## ADR-007 — Plugin, não proxy permanente

O tráfego normal vai direto para o Claude. O gateway (OmniRoute) só entra no fallback.
Assim não há ponto de falha nem latência extra no uso do dia a dia.

## ADR-008 — Painel local e privado

O painel escuta só em `127.0.0.1`, recusa pedidos endereçados a outros hosts (proteção
contra DNS rebinding) e não usa CDN. Os dados de uso nunca saem do computador.

## ADR-009 — Sem dependências externas

Somente a biblioteca padrão do Python, bash e curl. Instalação simples e nada para
atualizar além do próprio MaxToken.IA.
