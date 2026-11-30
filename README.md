<p align="center"><img src=".claude-plugin/icon.png" width="96" alt="MaxToken.IA"></p>

<h1 align="center">MaxToken.IA</h1>

> Plugin para o **Claude Code** que economiza tokens sem perder qualidade:
> **Claude primeiro**, o **modelo Claude certo** para cada projeto e tarefa, e
> **fallback avisado** para outros modelos (via [OmniRoute](https://github.com/cheaper-inference/OmniRoute))
> **só quando o limite do Claude estoura**.

[![CI](https://github.com/carlos-dataengineer/MaxToken.IA/actions/workflows/ci.yml/badge.svg)](https://github.com/carlos-dataengineer/MaxToken.IA/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)

---

## Sumário

- [Por que](#por-que)
- [As 3 regras](#as-3-regras)
- [Como funciona](#como-funciona)
- [Requisitos](#requisitos)
- [Instalação passo a passo](#instalação-passo-a-passo)
- [Configurar o fallback com OmniRoute (opcional)](#configurar-o-fallback-com-omniroute-opcional)
- [Uso no dia a dia](#uso-no-dia-a-dia)
- [Diagnóstico e atualização](#diagnóstico-e-atualização)
- [Artefatos](#artefatos)
- [Economia extra (opcional)](#economia-extra-opcional)
- [Painel de tokens](#painel-de-tokens)
- [Configuração](#configuração)
- [Níveis de complexidade](#níveis-de-complexidade)
- [Calibração](#calibração)
- [Limitações conhecidas](#limitações-conhecidas)
- [Desenvolvimento](#desenvolvimento)
- [Desinstalar](#desinstalar)
- [Referências](#referências)
- [Licença](#licença)

## Por que

A maior parte dos pedidos do dia a dia (renomear, resumir, gerar boilerplate,
varrer arquivos) não precisa do modelo mais caro. Já debugging, arquitetura e
segurança precisam. O MaxToken.IA separa os dois casos **sem chamar nenhum
LLM para decidir** (a classificação é local, custo zero de tokens) e mantém um
piso de qualidade: casos sensíveis nunca vão para o modelo barato.

## As 3 regras

| # | Regra | Como o plugin aplica |
|---|---|---|
| 1 | **Claude para tudo**; outros modelos só quando os tokens estourarem | O lançador `maxtoken` sempre abre o Claude. O hook `StopFailure` marca quando o Claude para por limite, cobrança ou indisponibilidade, e só então o fallback é oferecido. Depois, o MaxToken.IA avisa quando já dá para voltar ao Claude. |
| 2 | **Dentro do Claude, o melhor modelo para o projeto**, sem desperdício | O perfil do projeto (tamanho, linguagens, infra, domínio sensível) escolhe o modelo da sessão (Sonnet ou Opus). A cada pedido, o hook classifica a tarefa e indica a delegação para subagentes Haiku, Sonnet ou Opus. |
| 3 | **Sempre informar** quando sair do Claude | O lançador avisa e pede confirmação antes de trocar. Na sessão de fallback, um aviso aparece ao abrir e **a cada pedido**. |

## Como funciona

```mermaid
flowchart TD
    A[maxtoken] --> B[Perfil do projeto<br/>local, sem LLM]
    B -->|L1-L3| C[claude --model sonnet]
    B -->|L4-L5| D[claude --model opus]
    C & D --> E{Cada pedido<br/>hook UserPromptSubmit}
    E -->|L1| F[Responde direto, curto]
    E -->|L2| G[subagente mt-fast · Haiku]
    E -->|L3| H[subagente mt-balanced · Sonnet]
    E -->|L4/L5| I[sessão principal / mt-deep · Opus]
    G -.->|ESCALAR:| H -.->|ESCALAR:| I
    C & D -->|limite estourou<br/>hook StopFailure| J[⚠️ Aviso + confirmação]
    J -->|sim| K[claude --continue via OmniRoute<br/>modelo NÃO-Claude, avisado a cada pedido]
    J -->|não| L[Aguarda o limite renovar]
```

Componentes:

| Peça | Arquivo | Função |
|---|---|---|
| Lançador | `bin/maxtoken` (Linux/macOS), `bin/maxtoken.cmd` (Windows) → `scripts/launcher.py` | Escolhe o modelo pelo projeto, abre o Claude e, se o limite estourar, oferece o fallback. A lógica é a mesma nos três sistemas. |
| Perfil do projeto | `scripts/project_profile.py` | Mede a complexidade do repositório (cache de 24 h em `~/.cache/maxtoken`). |
| Classificador | `skills/model-router/scripts/classify.py` | Classifica o pedido em L1–L5 por sinais ponderados (PT e EN). |
| Hooks | `hooks/hooks.json` → `scripts/mt-python` → `scripts/router_hook.py` | `SessionStart` (política + aviso de fallback), `UserPromptSubmit` (dica de roteamento), `StopFailure` (marca o estouro). |
| Subagentes | `agents/mt-fast.md`, `mt-balanced.md`, `mt-deep.md` | Executores Haiku, Sonnet e Opus com saída curta e protocolo `ESCALAR:`. |
| Skill | `skills/model-router/SKILL.md` | Ensina o Claude a delegar bem (prompt autocontido, resposta curta, verificação). |
| Comando | `/router-status` | Mostra nível do projeto, modelo e modo (Claude ou fallback). |
| Painel | `maxtoken dashboard` → `scripts/dashboard.py`, `scripts/usage.py`, `dashboard/index.html` | Painel local de consumo, orçamento, IAs reservas e recomendações. Também em `/painel` dentro do Claude Code. |

## Requisitos

- [Claude Code](https://code.claude.com/docs) com suporte a plugins
- Python 3.10+ (somente biblioteca padrão)
- **Linux ou macOS:** `bash`, `curl` e `git`
- **Windows 10/11:** PowerShell e [Git for Windows](https://git-scm.com/download/win), que o Claude Code no Windows já usa.
  No instalador do Python, marque **"Add python.exe to PATH"**. O atalho `python3` da Microsoft Store não serve,
  e o MaxToken.IA o ignora sozinho.
- Opcional, para o fallback: [OmniRoute](https://github.com/cheaper-inference/OmniRoute) (Node.js 22+)

## Instalação passo a passo

### 1. Instalar o plugin no Claude Code

Dentro do Claude Code:

```text
/plugin marketplace add carlos-dataengineer/MaxToken.IA
/plugin install maxtoken@maxtoken-marketplace
```

Ou pelo terminal:

```bash
claude plugin marketplace add carlos-dataengineer/MaxToken.IA
```

```bash
claude plugin install maxtoken@maxtoken-marketplace
```

Reinicie o Claude Code. Os hooks, agentes, a skill e o comando `/router-status` passam a valer.

### 2. Instalar o lançador `maxtoken` (regras 1 e 3)

O lançador é o que escolhe o modelo da sessão e conduz o fallback.

**Windows (PowerShell):**

```powershell
irm https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.ps1 | iex
```

Isso clona o projeto em `%USERPROFILE%\.maxtoken`, cria `maxtoken.cmd` (para cmd e PowerShell) e `maxtoken`
(para o Git Bash) em `%USERPROFILE%\.local\bin` e coloca essa pasta no PATH do seu usuário, se ainda não estiver.
Abra um terminal novo depois. Para só ver o que seria feito: baixe o `install.ps1` e rode
`powershell -ExecutionPolicy Bypass -File install.ps1 -DryRun`.

**Linux e macOS:**

```bash
curl -fsSL https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.sh | bash
```

Para ver antes o que será feito, sem alterar nada:

```bash
curl -fsSL https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.sh | bash -s -- --dry-run
```

Isso clona o projeto em `~/.maxtoken` e cria `~/.local/bin/maxtoken`. Se preferir, clone
manualmente e rode `./install.sh` dentro da pasta. Se essa pasta não estiver no seu `PATH`:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && source ~/.bashrc
```

(no zsh, use `~/.zshrc`).

### 3. Testar

```bash
cd ~/algum-projeto
```

```bash
maxtoken
```

Você verá algo como `▶ maxtoken: Claude sonnet (projeto L2: 22 arquivos, 3006 linhas)`. Dentro da sessão, rode `/router-status`.

No Windows é igual, no PowerShell ou no cmd: `cd C:\caminho\do\projeto` e depois `maxtoken`.

Para conferir a instalação inteira:

```bash
maxtoken doctor
```

> Sem o lançador (abrindo `claude` direto), o plugin continua roteando tarefas para os
> subagentes, mas não escolhe o modelo da sessão nem oferece fallback.

## Configurar o fallback com OmniRoute (opcional)

O OmniRoute é um gateway gratuito (MIT) com endpoint compatível com a API da
Anthropic, combos e failover automático entre provedores.

1. Instale e inicie:

   ```bash
   npm install -g omniroute
   ```

   ```bash
   omniroute
   ```

2. Abra `http://localhost:20128`, defina a senha, conecte ao menos um provedor
   **não-Claude** (há vários gratuitos) e crie uma chave em **Dashboard → API Keys**.

3. Exporte a chave no seu shell (`~/.bashrc` / `~/.zshrc`):

   ```bash
   export OMNIROUTE_API_KEY="cole-sua-chave-aqui"
   ```

   No Windows, grave a chave para o seu usuário e abra um terminal novo:

   ```powershell
   setx OMNIROUTE_API_KEY "cole-sua-chave-aqui"
   ```

4. (Opcional) Liste reservas em ordem em `~/.config/maxtoken/config.json` (campo `reserves`).
   O MaxToken.IA usa a **primeira que existir** no OmniRoute e pula as que não existem.
   Ou crie um combo próprio no OmniRoute e aponte o plugin para ele:

   ```bash
   omniroute combo create mt-fallback --strategy fill-first --models "provedor-a/modelo-1,provedor-b/modelo-2"
   ```

   ```bash
   export MT_FALLBACK_MODEL="mt-fallback"
   ```

   Sem isso, o padrão é `auto/coding:free`, a escolha automática do OmniRoute restrita ao nível gratuito, com
   prioridade para qualidade de código.

Quando o Claude parar, você recebe uma notificação do sistema. Ao sair da sessão (`/exit`), verá:

```text
⚠️  O limite de uso do Claude foi atingido nesta sessão.
   O Claude deve liberar em ~1 h 12 (estimativa pela janela de 5 h).
Próximo passo: continuar FORA DO CLAUDE via OmniRoute
  gateway: http://localhost:20128 (42 modelos)   reserva: auto/coding:free
Continuar fora do Claude? [s/N]
```

**Política: Claude primeiro → reserva gratuita → pausar.** Cada reserva tem `free` e
`priority` no config.json. Só reservas gratuitas entram sozinhas. Uma reserva paga só é
usada com `allow_paid_fallback: true`, e o MaxToken.IA avisa que ela é paga antes de trocar.
Sem reserva elegível, ele não troca: é melhor pausar do que gerar gasto não autorizado. A
reserva padrão é `auto/coding:free`, o nível gratuito do OmniRoute.

**Quando o fallback é oferecido.** Só quando trocar de modelo resolve o problema:

| O Claude parou por | Oferece reserva? |
|---|---|
| Limite de uso (`rate_limit`) | Sim, com a estimativa de quando o Claude libera |
| Cobrança ou créditos (`billing_error`) | Sim |
| Indisponibilidade depois das novas tentativas (`server_error`) | Sim |
| Pedido inválido, contexto grande demais, autenticação | Não, porque outro modelo teria o mesmo problema |

**Na sessão de fallback:**
- cada pedido mostra `⚠️ Fora do Claude: respondendo via OmniRoute (...)`;
- quando a janela do Claude provavelmente já renovou, o aviso passa a dizer para voltar;
- as variáveis `ANTHROPIC_*` do seu shell são removidas, e recursos que dependem dos
  servidores da Anthropic (advisor, relatórios de erro) ficam desligados;
- WebSearch e WebFetch podem falhar, porque rodam nos servidores da Anthropic. O Claude é
  orientado a usar `curl` no lugar.

Para voltar ao Claude, saia e rode `maxtoken` de novo. Ele sempre tenta o Claude primeiro.

## Uso no dia a dia

```bash
maxtoken                 # abre no modelo certo para o projeto
```

```bash
maxtoken -p "resuma o README"        # qualquer argumento do claude é repassado
```

```bash
MT_MODEL=opus maxtoken   # força um modelo nesta execução
```

Classificar um pedido manualmente (sem gastar tokens):

```bash
python3 ~/.maxtoken/skills/model-router/scripts/classify.py "investigue o deadlock no worker"
```

## Diagnóstico e atualização

```bash
maxtoken doctor           # verifica Claude Code, plugin, config, OmniRoute, reservas e dados
```

```bash
maxtoken doctor --json    # relatório para anexar a uma issue (sem chaves nem URLs completas)
```

```bash
maxtoken update           # atualiza o lançador (git pull)
```

```bash
claude plugin update maxtoken@maxtoken-marketplace
```

## Artefatos

O MaxToken.IA gera dois artefatos:

| Artefato | Quando é gerado | Onde fica |
|---|---|---|
| **Página de instalação** (`instalacao.html`) | Em toda instalação (`install.sh`) e atualização (`maxtoken update`). Gere de novo quando quiser com `maxtoken report`. | Na pasta do MaxToken.IA (por padrão `~/.maxtoken/instalacao.html`). Mostra a verificação, o que fazer agora, as IAs reservas e os comandos. Não contém segredos. |
| **Pacote da versão** (`maxtoken-<versão>.zip` + `.sha256`) | Automaticamente pelo GitHub Actions a cada release publicada. | Anexado à página da [release](https://github.com/carlos-dataengineer/MaxToken.IA/releases). Para gerar localmente: `scripts/build_release.sh`. |

Para conferir um pacote baixado:

```bash
sha256sum -c maxtoken-0.2.0.zip.sha256
```

No Windows, compare o resultado de `Get-FileHash maxtoken-0.2.0.zip` com o conteúdo do `.sha256`.

## Economia extra (opcional)

O MaxToken.IA decide **qual modelo** usar. Duas ferramentas de terceiros reduzem **quantos
tokens** entram no contexto e combinam bem com ele (o `maxtoken doctor` detecta as duas):

| Ferramenta | O que faz | Como ativar no Claude Code |
|---|---|---|
| [RTK](https://github.com/rtk-ai/rtk) | Resume saídas de comandos (git, testes, listagens) antes de entrarem no contexto | `rtk init --global --auto-patch` |
| [Headroom](https://github.com/headroomlabs-ai/headroom) | Servidor MCP que comprime contexto | `pip install "headroom-ai[mcp]"` e depois `headroom mcp install --agent claude` |

Instale pelas instruções oficiais de cada projeto. São softwares independentes, com
licenças próprias.

## Painel de tokens

```bash
maxtoken dashboard
```

Abre `http://127.0.0.1:8787` no navegador. Tudo roda localmente: o painel lê as
transcrições do Claude Code (`~/.claude/projects`) e os eventos do roteador. Nada
sai da sua máquina e nenhum token é gasto. Dentro do Claude Code, `/painel` mostra
um resumo em texto.

<p align="center"><img src="docs/img/painel.png" width="900" alt="Painel MaxToken.IA: janela de 5 horas, semana, ritmo, cache, consumo por modelo, recomendações, reservas e projetos"></p>

O painel abre na aba **Ao vivo**, que se atualiza a cada 5 segundos:

| Componente da aba "Ao vivo" | O que mostra |
|---|---|
| **Medidor da janela de 5 h** | Uso da janela com faixas de 70% e 90%, contagem regressiva até a janela liberar e até esgotar no ritmo atual |
| **Fluxo agora** | Tokens por minuto na última hora, em colunas por modelo, mais tokens/min, US$/h e o total de hoje com números animados |
| **Índice MaxToken** | Nota de 0 a 100 (A a E) que combina cache, roteamento, higiene de contexto e delegação, com o detalhe de cada parte |
| **Atividade ao vivo** | Cada resposta do Claude Code no momento em que acontece: projeto, modelo, subagente, contexto, tokens e custo |
| **Mapa das IAs** | Você → Claude → subagentes Haiku, Sonnet e Opus, e o caminho de reserva Claude → OmniRoute → reservas, com status e o caminho ativo animado |
| **Roteamento dos pedidos** | Fluxo animado da complexidade (L1–L5) para o destino (resposta direta, Haiku, Sonnet, Opus) |
| **Alertas na tela** | O Claude parou, a sessão saiu do Claude, uma nova sessão começou |

As outras abas trazem a análise do período:

| O que o painel mostra | Por que importa |
|---|---|
| **Janela de 5 h e semana** em % do orçamento, quando a janela libera e **previsão de esgotamento** no ritmo atual | Os planos do Claude limitam por janela de 5 h e por semana. Ver o limite chegando dá tempo de mudar de estratégia. |
| **Calibração automática do orçamento**: cada limite atingido registra quanto foi gasto na janela | A Anthropic não publica limites em tokens. O painel aprende o seu limite real com o próprio uso. |
| **Ritmo atual** (US$/h) e consumo de hoje | Mostra picos causados por sessões longas ou leituras grandes. |
| **Taxa de cache de prompt** | Entrada lida do cache custa 10% do preço. Taxa baixa indica contexto instável. |
| **Consumo no tempo por modelo** (Opus, Sonnet, Haiku, outros) | Mostra se o modelo caro está sendo usado no que não precisa. |
| **Para onde vão os tokens**: leitura e escrita de cache, entrada nova, saída e raciocínio | Separa o custo de contexto do custo de geração. |
| **Complexidade dos pedidos** (L1–L5) e quantos pedidos simples foram atendidos pelo Opus | Mede o desperdício que o roteador ajuda a evitar. |
| **IAs reservas**: ordem de uso (Claude → reservas do OmniRoute), chave configurada, gateway online e quantos modelos ele oferece | Garante que existe para onde ir **antes** de o Claude acabar. |
| **Limites e trocas recentes** e participação dos subagentes no custo | Histórico de incidentes e verificação de que a delegação compensa. |
| **Projetos, modelos e sessões mais caras** (contexto médio por resposta) | Mostra onde cortar: sessões com contexto enorme pedem `/compact`. |
| **Recomendações automáticas** com nível ok, atenção ou crítico | Transforma os números em ações concretas. |
| **Mapa de calor** de consumo por dia da semana e hora, e **tendência do cache** | Mostra os horários de pico e se o cache está se mantendo. |
| **Aba "Limites"**: gráfico da janela móvel de 5 h com a linha do orçamento e os limites atingidos marcados | Mostra o quanto você chegou perto do limite e quando. |
| **Aba "Projetos e sessões"**: participação de cada projeto no custo e detalhe de cada sessão (contexto resposta a resposta, modelos usados, subagentes) | Encontra a sessão que inflou o consumo e mostra quando um `/compact` teria ajudado. |
| **Filtro por projeto** em todas as abas e **exportação CSV** de todas as respostas do período | Análise por projeto e dados para planilhas. |
| **Aba "IAs e ganhos"**: economia por roteamento (comparada a rodar tudo no Opus), economia por cache, tokens atendidos pelas IAs reservas, ganho por modelo, a ordem das IAs que o MaxToken.IA acessa e os modelos disponíveis no gateway | Mostra quanto cada decisão economizou e quais IAs estão prontas para assumir. O modelo de referência é configurável (`baseline_model`). |

Os custos são **equivalentes à API**, calculados com o preço público por modelo e
os multiplicadores de cache. Na assinatura você não paga por token, mas os limites
acompanham esse consumo, então essa é a melhor medida comum. Os períodos são 24 h,
7 dias e 30 dias, o painel atualiza a cada 30 s e funciona nos temas claro e escuro.

Os cartões da "Visão geral" mostram a variação em relação ao período anterior (▲▼) e um
minigráfico da tendência. Com o sistema configurado para movimento reduzido, as animações
são desligadas.

Para experimentar sem histórico de uso:

```bash
python3 ~/.maxtoken/scripts/usage.py --demo /tmp/mt-demo
```

```bash
MT_CLAUDE_PROJECTS=/tmp/mt-demo/projects MT_STATE_DIR=/tmp/mt-demo/state maxtoken dashboard
```

Para ver a aba "Ao vivo" em movimento com a demonstração, rode em outro terminal:

```bash
python3 ~/.maxtoken/scripts/usage.py --demo-live /tmp/mt-demo
```

### Configurar orçamentos e reservas

Copie o exemplo e ajuste:

```bash
mkdir -p ~/.config/maxtoken && cp ~/.maxtoken/config.example.json ~/.config/maxtoken/config.json
```

| Campo | Efeito |
|---|---|
| `budget_5h_usd` | Orçamento da janela de 5 h em custo equivalente. `0` = calibra sozinho no primeiro limite atingido. |
| `budget_week_usd` | Orçamento semanal (opcional). |
| `omniroute_url` | Endereço do OmniRoute que o painel verifica. |
| `reserves` | IAs reservas: `name`, `model`, `role`, `free` (gratuita?) e `priority` (menor é tentada primeiro). |
| `allow_paid_fallback` | `false` (padrão): reservas pagas nunca entram sozinhas. `true`: podem entrar, com aviso. |
| `baseline_model` | Modelo de referência para calcular os ganhos (padrão `claude-opus-5-5`). |
| `pricing` | Sobrescreve preços por modelo: `{"modelo": [entrada, saída]}` em US$ por milhão de tokens. |

## Configuração

| Variável | Padrão | Efeito |
|---|---|---|
| `MT_MODEL` | detectado | Força o modelo Claude da sessão (`haiku`, `sonnet`, `opus`, `fable` ou um ID). |
| `MT_FALLBACK` | `ask` | `ask` pede confirmação, `auto` troca sem perguntar (mas avisa) e `off` desativa o fallback. |
| `OMNIROUTE_URL` | `http://localhost:20128` | Endereço do OmniRoute (sem `/v1`). |
| `OMNIROUTE_API_KEY` | — | Chave do OmniRoute. Sem ela, o fallback não é oferecido. |
| `MT_FALLBACK_MODEL` | `auto/coding:free` | Reserva principal (modelo ou combo do OmniRoute). |
| `MT_FALLBACK_FREE` | `1` | `0` marca a reserva de `MT_FALLBACK_MODEL` como paga (fica sujeita a `allow_paid_fallback`). |
| `MT_FALLBACK_FAST_MODEL` | `auto/cheap` | Reserva para tarefas rápidas (onde o Claude Code usaria Haiku). |
| `MT_FALLBACK_RESUME` | `continue` | `continue` retoma a conversa na reserva; `new` abre uma sessão limpa. |
| `MT_FALLBACK_COMPACT` | `190000` | Janela de auto-compactação fora do Claude, em tokens (modelos menores lotam antes). |
| `MT_NOTIFY` | `1` | `0` desliga a notificação do sistema quando o Claude para. |
| `MT_STATE_DIR` | `~/.cache/maxtoken` | Cache de perfis e marcadores. |
| `CLAUDE_BIN` | `claude` | Caminho do binário do Claude Code. |
| `MT_DEBUG` | — | Mostra erros dos hooks no stderr. |
| `MT_DASHBOARD_PORT` | `8787` | Porta do painel. |
| `MT_CONFIG` | `~/.config/maxtoken/config.json` | Arquivo de orçamentos, reservas e preços. |
| `MT_CLAUDE_PROJECTS` | `~/.claude/projects` | De onde o painel lê o uso do Claude Code. |
| `MT_PYTHON` | detectado | Caminho do Python usado pelo lançador e pelos hooks (Python 3.10+). |
| `MT_PROFILE_BUDGET` | `4` | Tempo máximo, em segundos, para medir o projeto. Evita atrasar a sessão em pastas enormes. |

No Windows, `~` é a sua pasta de usuário (`%USERPROFILE%`): o config fica em
`%USERPROFILE%\.config\maxtoken\config.json` e o cache em `%USERPROFILE%\.cache\maxtoken`.

## Níveis de complexidade

| Nível | Exemplos | Destino |
|---|---|---|
| L1 trivial | saudação, definição, typo, tradução curta | resposta direta e curta |
| L2 simples | boilerplate, testes/stubs que copiam padrão, resumo, extração | `mt-fast` (Haiku) |
| L3 moderado | feature comum, refatoração local, comparação, pesquisa | `mt-balanced` (Sonnet) |
| L4 complexo | debugging, mudanças multi-arquivo, decisões de design | Opus |
| L5 expert | arquitetura, segurança, concorrência, produção | Opus |

**Guardas de qualidade:** debugging, segurança, arquitetura, concorrência e domínios
financeiro, médico e jurídico nunca vão para o Haiku. Na dúvida, o nível sobe. Um
subagente que responde `ESCALAR:` faz a tarefa subir um nível.

**Modelo da sessão por projeto:** projetos L1–L3 abrem em Sonnet e projetos L4–L5
(grandes, monorepo, infra, domínio sensível) abrem em Opus. O Haiku é usado só em
subagentes, para não rebaixar a sessão inteira.

## Calibração

A classificação é heurística. Ajuste-a ao seu tráfego real:

- Pedidos: `UP`, `DOWN`, `NEVER_CHEAP` e `LEVELS` em `skills/model-router/scripts/classify.py`.
- Projetos: pesos e limites em `profile()` de `scripts/project_profile.py`.
- Se tarefas L2 vivem sendo escaladas, suba o limite do L2. Se quase nada vai para o Haiku, baixe.
- Rode `python3 -m unittest discover -s tests` depois de mudar.

## Limitações conhecidas

- **Nenhum plugin troca o modelo de uma sessão já aberta.** A escolha por projeto
  acontece ao iniciar com `maxtoken`. Dentro da sessão, a alternância é feita por
  subagentes.
- O fallback acontece **ao sair** da sessão em que o Claude parou. Ela é retomada
  com `--continue` no outro modelo. Blocos de raciocínio do Claude não são lidos por
  outros modelos, então um pouco de contexto pode se perder. Use `MT_FALLBACK_RESUME=new`
  se preferir começar limpo.
- A hora em que o Claude libera é uma estimativa pela janela de 5 h, a partir do uso
  registrado nesta máquina.
- O custo dos subagentes aparece somado ao da sessão. Delegar tarefas muito pequenas
  pode sair mais caro, e a skill orienta a não fazer isso.
- Modelos não-Claude podem seguir as ferramentas do Claude Code com menos precisão.
- O painel só enxerga o uso registrado nesta máquina. Uso do Claude em outros
  dispositivos (web, celular) conta para o mesmo limite, mas não aparece no painel.
- Os custos são estimativas pelo preço público da API e podem divergir da cobrança real.

## Desenvolvimento

```bash
git clone https://github.com/carlos-dataengineer/MaxToken.IA.git && cd maxtoken
```

```bash
python3 -m unittest discover -s tests -v   # 40 testes: classificador, perfil, hooks, lançador, fallback, doctor, instaladores e painel
```

```bash
ruff check scripts tests skills && shellcheck bin/maxtoken install.sh scripts/mt-python
```

```bash
claude plugin validate .
```

```bash
claude --plugin-dir .
```

Veja [CONTRIBUTING.md](CONTRIBUTING.md), a [arquitetura](docs/ARCHITECTURE.md), as [decisões](docs/DECISOES.md) e o [roadmap](docs/ROADMAP.md).

## Desinstalar

```bash
claude plugin uninstall maxtoken@maxtoken-marketplace
```

```bash
rm -f ~/.local/bin/maxtoken && rm -rf ~/.maxtoken ~/.cache/maxtoken
```

No Windows (PowerShell):

```powershell
Remove-Item "$HOME\.local\bin\maxtoken.cmd", "$HOME\.local\bin\maxtoken"; Remove-Item -Recurse "$HOME\.maxtoken", "$HOME\.cache\maxtoken"
```

## Referências

Ideias estudadas (sem código copiado):

- [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute): gateway, combos e fallback em camadas
- [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM): roteamento forte/fraco com limiar calibrável
- [elisionist/prompt-router](https://github.com/elisionist/prompt-router): classificação local L1–L5 sem LLM
- [ToolMonsters/claude-code-routing](https://github.com/ToolMonsters/claude-code-routing): medição real de delegação ao Haiku no Claude Code
- [musistudio/claude-code-router](https://github.com/musistudio/claude-code-router): roteamento por tipo de tarefa
- [Alishahryar1/free-claude-code](https://github.com/Alishahryar1/free-claude-code): classificação de falhas, ambiente do Claude Code em gateways, diagnóstico e instalador. Veja [o que aprendemos](docs/APRENDIZADOS-FCC.md).

Projeto independente, sem afiliação com a Anthropic nem com o OmniRoute.

## Licença

[MIT](LICENSE) © 2026 carlos-dataengineer
