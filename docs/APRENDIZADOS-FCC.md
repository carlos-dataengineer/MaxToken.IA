# Aprendizados do free-claude-code

Estudo do projeto [Alishahryar1/free-claude-code](https://github.com/Alishahryar1/free-claude-code)
(FCC, ~74 mil estrelas, commit `e0fdc16` de 27/11/2026) para melhorar o MaxToken.IA.

> **Licença:** o FCC é **AGPL-3.0**; o MaxToken.IA é **MIT**. Aproveitamos **ideias, padrões
> e conhecimento operacional**, nunca código. Todo o código do MaxToken.IA é escrito do zero.

## O que o FCC é

Um gateway local (porta 8082) que coloca 61 provedores (gratuitos, pagos, por assinatura
e locais) atrás das APIs da Anthropic, OpenAI e Gemini. Ele lança 12 agentes de código,
incluindo o Claude Code, apontados para esse gateway. Tem um painel de administração para
chaves e modelos, fallback entre modelos e chaves, controle de limites e um bot de
Discord/Telegram.

A diferença de propósito em relação ao MaxToken.IA: o FCC troca o Claude por modelos
gratuitos **sempre**, enquanto o MaxToken.IA mantém o Claude **primeiro** e só usa
outros modelos como reserva.

## Aprendizados aplicados no MaxToken.IA

| # | Aprendizado no FCC | Onde está no FCC | Como entrou no MaxToken.IA |
|---|---|---|---|
| 1 | **Classificar a falha antes de reagir.** Limite (429), sobrecarga (5xx) e cobrança (402) justificam tentar outro modelo. Pedido inválido, contexto grande demais e autenticação não. | `providers/failure_classification/classifier.py` | `scripts/fallback.py` tem uma tabela de falhas. O hook `StopFailure` agora trata `rate_limit`, `billing_error` e `server_error`, cada um com sua mensagem, e o tipo fica registrado no painel. |
| 2 | **Ambiente limpo ao apontar o Claude Code para um gateway.** Remove todas as variáveis `ANTHROPIC_*` herdadas e define `CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST=1` para ignorar provedor e autenticação dos arquivos de configuração. | `harnesses/claude.py` | O fallback do `maxtoken` usa `env -u` em cada `ANTHROPIC_*`. Uma `ANTHROPIC_API_KEY` no seu shell não vaza para a reserva (há teste para isso). |
| 3 | **Desligar o que depende dos servidores da Anthropic:** ferramenta advisor, descoberta de modelos bloqueada por `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`, relatórios de erro e feedback. | `harnesses/claude.py` | `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`, `CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY=1`, `DISABLE_ERROR_REPORTING=1`, `DISABLE_FEEDBACK_COMMAND=1`. |
| 4 | **Compactar o contexto mais cedo fora do Claude.** Outros modelos costumam ter janelas menores; o FCC usa 190 mil tokens. | `CLAUDE_CODE_AUTO_COMPACT_WINDOW` | `MT_FALLBACK_COMPACT` (padrão 190000). |
| 5 | **Gateways são mais lentos e se recuperam sozinhos;** o cliente não deve desistir cedo. | `API_TIMEOUT_MS` e os watchdogs | `API_TIMEOUT_MS=600000` no fallback. |
| 6 | **Lista ordenada de reservas, validada.** O FCC confere se cada fallback aponta para um modelo e uma chave que existem. | `config/settings.py`, `MODEL_FALLBACKS` | O fallback escolhe a **primeira reserva que existe** em `/v1/models` do OmniRoute e pula as ausentes. Painel e doctor mostram o status de cada reserva: pronta, ausente, offline ou sem chave. |
| 7 | **Respeitar a janela de recuperação** (`Retry-After`, pausa por provedor, sondagem antes de voltar). | `providers/admission.py`, `recovery_policy` | O MaxToken.IA estima quando a janela de 5 h libera. O lançador mostra isso ao estourar, e a sessão de fallback avisa quando já dá para **voltar ao Claude** (regra 1). |
| 8 | **Raciocínio só volta para a origem que o gerou.** Blocos de *thinking* são marcados com provedor, protocolo e endpoint, e não são reenviados a outro modelo. | `core/history_replay.py` | O MaxToken.IA não controla o tráfego, então documenta o efeito e oferece `MT_FALLBACK_RESUME=new` para abrir uma sessão limpa em vez de retomar. |
| 9 | **Ferramentas web emuladas.** WebSearch e WebFetch rodam nos servidores da Anthropic; o FCC as reimplementa para modelos de terceiros. | `application/web_tools/` | Na sessão de fallback, o Claude é avisado de que essas ferramentas podem falhar e de que `curl` via Bash é a alternativa. |
| 10 | **Diagnóstico sem segredos para relatar bugs.** Chaves só aparecem como "configurada" e URLs só como origem. | `cli/doctor.py`, `runtime/diagnostics.py` | Novo `maxtoken doctor` (legível ou `--json`) com problemas e a correção de cada um. Há teste garantindo que a chave não aparece. |
| 11 | **Compressão de contexto como camada extra:** RTK (resume saídas de comandos) e Headroom (servidor MCP de compressão), instalados com versão fixa e SHA-256 conferido. | `scripts/install.sh` | O doctor detecta os dois e o README traz a seção "Economia extra" com os comandos oficiais. O MaxToken.IA não os instala sozinho, por serem binários de terceiros. |
| 12 | **Instalador de uma linha** com simulação (`--dry-run`) e comando de atualização. | `scripts/install.sh`, `fcc-update` | `install.sh` funciona via `curl … \| bash`, tem `--dry-run` (testado no CI) e há o `maxtoken update`. |
| 13 | **Qualidade:** Ruff, verificação de tipos, testes de contrato, smoke e e2e. | `pyproject.toml`, `tests/`, `smoke/`, `e2e/` | Ruff no CI, teste do instalador e testes do lançador ponta a ponta com gateway simulado (29 testes). |
| 14 | **Avisar fora do terminal.** O FCC tem bot de Discord/Telegram. | `messaging/` | Notificação do sistema (macOS, Linux e Windows) quando o Claude para. Desligue com `MT_NOTIFY=0`. |

## O que o FCC não tem e o MaxToken.IA tem

- **Medição de consumo e custo.** O FCC não registra tokens nem custo por sessão. O painel do MaxToken.IA (janelas de 5 h e semanal, previsão de esgotamento, orçamento calibrado, cache e recomendações) é um diferencial.
- **Roteamento por complexidade dentro do Claude.** O FCC mapeia cada camada (Opus/Sonnet/Haiku) para um modelo fixo. O MaxToken.IA escolhe o modelo pela complexidade do projeto e de cada pedido.
- **Claude primeiro, com volta automática.** No FCC a troca é permanente. No MaxToken.IA ela é temporária, avisada e reversível.

## Ideias avaliadas e deixadas para depois

| Ideia | Por que não agora |
|---|---|
| Esforço de raciocínio (*effort*) configurável por camada | Bom para custo, mas exige definir o modelo da sessão por camada. Fica para a v0.2. |
| Várias chaves por provedor com rodízio | Isso é papel do gateway, e o OmniRoute já faz. |
| Continuar uma resposta no meio quando o modelo cai | Exige ser o proxy do tráfego. O MaxToken.IA não fica no meio do caminho de propósito. |
| Bot de Discord/Telegram | Fora do foco (economia de tokens). |
| Contagem local de tokens com tokenizer embutido | O Claude Code já registra o uso real de cada resposta, então estimar seria pior. |
