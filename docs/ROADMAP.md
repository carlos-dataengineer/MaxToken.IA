# Roadmap

Combina o roadmap do projeto anterior (gateway `maxtoken-ia` v0.1.0) com o que o
MaxToken.IA já entrega como plugin.

## v0.1.0 — Fundação (atual)

- [x] Claude primeiro, com modelo escolhido pela complexidade do projeto
- [x] Roteamento por pedido para subagentes Haiku / Sonnet / Opus
- [x] Fallback via OmniRoute só para limite, cobrança ou indisponibilidade
- [x] Reserva gratuita por padrão; paga só com autorização
- [x] Reservas com prioridade, validadas contra os modelos do gateway
- [x] Estimativa de quando o Claude libera e aviso para voltar
- [x] Painel: visão geral, limites (janela móvel de 5 h), projetos e sessões, IAs e ganhos
- [x] Exportação CSV, `maxtoken doctor`, página de instalação, pacote de release

## v0.2 — Inteligência de recursos

- [ ] Esforço de raciocínio (*effort*) configurável por nível de complexidade
- [ ] Orçamentos por projeto, com alerta no painel
- [ ] Matriz de capacidades das reservas: ferramentas, visão, JSON e janela de contexto
- [ ] Ler o horário de reset informado pelo Claude Code, quando disponível, no lugar da estimativa
- [ ] Custo real das reservas lido da API de uso do OmniRoute

## v0.3 — Continuidade confiável

- [ ] Resumo automático da conversa antes de trocar para a reserva (checkpoint de contexto)
- [ ] Volta automática ao Claude quando a janela renovar, com confirmação
- [ ] Modo híbrido opcional: tarefas L2 em reserva gratuita mesmo com o Claude disponível

## v0.4 — Integrações e segurança

- [x] Windows nativo: lançador `maxtoken.cmd`, instalador `install.ps1` e hooks pelo Git Bash (v0.2.0)
- [ ] Notificações por canal (Slack, Telegram) quando o Claude parar
- [ ] Redação de dados sensíveis na exportação CSV

## v0.5 — Otimização

- [ ] Medir antes e depois da compressão de contexto (RTK, Headroom)
- [ ] Recalibrar o classificador com o histórico real de escaladas (`ESCALAR:`)
- [ ] Relatório semanal de economia
