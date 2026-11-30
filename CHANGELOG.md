# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.2.0] - 2026-11-30

### Adicionado
- **Suporte nativo ao Windows 10/11**, sem WSL:
  - `install.ps1`: instalador de uma linha (`irm … | iex`) com `-DryRun`. Cria `maxtoken.cmd` (cmd e PowerShell) e `maxtoken` (Git Bash) e põe a pasta no PATH do usuário.
  - `bin/maxtoken.cmd`: lançador para cmd e PowerShell.
  - Notificação do sistema no Windows quando o Claude para.
  - Job de CI em `windows-latest`: testes completos, hook pelo Git Bash, `install.ps1 -DryRun` e `maxtoken.cmd`.
- `scripts/mt-python`: os hooks, os comandos e a skill acham sozinhos um Python 3.10+ que funcione (`python3`, `python` ou `py -3`) e guardam a escolha. `MT_PYTHON` força um caminho.
- `MT_PROFILE_BUDGET`: limite de tempo (padrão 4 s) para medir o projeto.

### Alterado
- A lógica do lançador saiu do bash e foi para `scripts/launcher.py`, a mesma em Linux, macOS e Windows. `bin/maxtoken` agora só chama esse arquivo.
- Todos os arquivos e saídas usam UTF-8 explicitamente: no Windows, acentos e símbolos (▶, ⚠️) quebravam os hooks.
- Requisito mínimo: Python 3.10.

### Corrigido
- O `SessionStart` podia levar minutos em pastas enormes (por exemplo, a pasta do usuário inteira). Agora a medição para no limite de tempo.
- `maxtoken doctor` encontra o Claude Code instalado como `claude.cmd` no Windows.
- O `/router-status` aceita caminhos do Git Bash (`/c/Users/...`).
- A página de instalação abre com o endereço de arquivo correto no Windows.

## [0.1.0] - 2026-11-28

### Adicionado
- Lançador `maxtoken`: modelo Claude por perfil do projeto e fallback avisado via OmniRoute ao estourar o limite.
- Hooks `SessionStart`, `UserPromptSubmit` e `StopFailure`.
- Classificador local de pedidos L1–L5 (PT/EN) com guardas de qualidade.
- Perfil de projeto com cache de 24 h.
- Subagentes `mt-fast` (Haiku), `mt-balanced` (Sonnet), `mt-deep` (Opus) com protocolo `ESCALAR:`.
- Skill `model-router` e comando `/router-status`.
- Testes (classificador, perfil, hooks e lançador ponta a ponta com fallback simulado) e CI com ShellCheck.
- **Painel de tokens** (`maxtoken dashboard`): janela de 5 h e semana com previsão de esgotamento, orçamento calibrado automaticamente pelos limites observados, consumo por modelo, tipo de token e projeto, taxa de cache, complexidade dos pedidos, status das IAs reservas e recomendações automáticas. Temas claro e escuro, layout para celular, 100% local.
- Comando `/painel` com o resumo do consumo dentro do Claude Code.
- Registro de eventos (roteamento, limites, sessões, fallback) para o painel.
- `config.example.json` com orçamentos, reservas e preços.
- Fallback com política de falhas: oferece reserva só para limite, cobrança ou indisponibilidade (`rate_limit`, `billing_error`, `server_error`), com mensagem própria para cada caso.
- Reservas em ordem, validadas contra os modelos do OmniRoute: usa a primeira que existe e pula as ausentes. Painel e doctor mostram o status de cada uma.
- Estimativa de quando o Claude libera (janela de 5 h) e aviso na sessão de fallback quando já dá para voltar.
- Ambiente limpo no fallback: remove `ANTHROPIC_*` herdadas e desliga recursos que dependem dos servidores da Anthropic. Compactação antecipada (`MT_FALLBACK_COMPACT`) e `MT_FALLBACK_RESUME=new` para sessão limpa.
- `maxtoken doctor` (legível ou `--json`, sem segredos), `maxtoken update` e `maxtoken version`.
- Instalador de uma linha (`curl … | bash`) com `--dry-run`.
- Notificação do sistema quando o Claude para (`MT_NOTIFY=0` desliga).
- Aviso de que WebSearch/WebFetch podem falhar fora do Claude.
- Ruff e simulação do instalador no CI. Documento de aprendizados do free-claude-code.
- Artefatos: página de instalação (`instalacao.html`, gerada a cada instalação/atualização e por `maxtoken report`) e pacote da versão (.zip + SHA-256) gerado pelo GitHub Actions a cada release.
- Nome da aplicação: MaxToken.IA.
- Política "Claude primeiro → reserva gratuita → pausar": reservas com `free` e `priority`; reservas pagas só com `allow_paid_fallback` e com aviso. Reserva padrão `auto/coding:free`.
- Painel com 4 abas: Visão geral (mapa de calor, tendência do cache, alternância tokens/custo), Limites (janela móvel de 5 h com orçamento e limites marcados), Projetos e sessões (detalhe por sessão), IAs e ganhos (painel de política e proporção atendida por reservas). Filtro por projeto e exportação CSV.
- Aba "Ao vivo" (padrão do painel, atualiza a cada 5 s): medidor da janela de 5 h com contagens regressivas, fluxo de tokens por minuto, Índice MaxToken (0–100, A–E), feed de atividade, mapa das IAs com caminho ativo animado, fluxo de roteamento L1–L5 → destino e alertas na tela.
- Cartões da visão geral com minigráfico e variação contra o período anterior; números animados; respeito a movimento reduzido.
- Demonstração com 14 dias, sessão em andamento, limite no pico real e simulador `--demo-live`.
- Proteção do painel contra DNS rebinding (só atende 127.0.0.1/localhost).
- `docs/DECISOES.md` (ADRs) e `docs/ROADMAP.md`, a partir do projeto anterior do autor.
- Pasta `Base_modelos`: manifesto com commit e licença dos projetos estudados e scripts (bash e PowerShell) que baixam os originais sem alteração.
- Aba "IAs e ganhos" no painel: economia por roteamento, cache e IAs reservas, ganho por modelo, IAs acessadas em ordem e modelos disponíveis no gateway.
- Ícone do plugin, modelos de issue/PR, Dependabot para GitHub Actions.

[Unreleased]: https://github.com/carlos-dataengineer/MaxToken.IA/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/carlos-dataengineer/MaxToken.IA/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/carlos-dataengineer/MaxToken.IA/releases/tag/v0.1.0
