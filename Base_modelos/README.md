# Base_modelos

Projetos originais estudados na construção do **MaxToken.IA**, guardados **sem nenhuma
alteração**, cada um no commit exato que foi analisado.

> **Nenhum código destes projetos foi copiado para o MaxToken.IA.** Eles serviram de
> referência de ideias e padrões. Cada projeto mantém **a própria licença** (arquivo
> `LICENSE` dentro da pasta dele). A licença MIT do MaxToken.IA **não** se aplica a eles.

## Projetos

| Pasta | Repositório | Commit | Licença | O que aprendemos |
|---|---|---|---|---|
| `free-claude-code` | [Alishahryar1/free-claude-code](https://github.com/Alishahryar1/free-claude-code) | `e0fdc169e6` | **AGPL-3.0-only** | Classificação de falhas, ambiente do Claude Code em gateways, reservas validadas, diagnóstico sem segredos, instalador ([detalhes](../docs/APRENDIZADOS-FCC.md)) |
| `OmniRoute` | [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) | `b15b2ee6ac` | MIT | Gateway usado como IA reserva: endpoint compatível com a Anthropic, combos e fallback em camadas |
| `RouteLLM` | [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM) | `0b64fdafe0` | Apache-2.0 | Roteamento entre modelo forte e fraco com limiar calibrável |
| `prompt-router` | [elisionist/prompt-router](https://github.com/elisionist/prompt-router) | `ab76eb0a05` | Apache-2.0 | Classificação local L1–L5 sem LLM, modelo como piso de qualidade |
| `claude-code-routing` | [ToolMonsters/claude-code-routing](https://github.com/ToolMonsters/claude-code-routing) | `4c664b54c1` | MIT | Medição real de delegação ao Haiku no Claude Code: onde compensa e onde piora |
| `claude-code-router` | [musistudio/claude-code-router](https://github.com/musistudio/claude-code-router) | `6b6ca0cbc4` | MIT | Roteamento por tipo de tarefa (contexto longo, raciocínio, segundo plano) |

Os commits completos estão em [`manifesto.tsv`](manifesto.tsv).

### Projeto anterior do autor

| Pasta | Origem | Licença | O que aproveitamos |
|---|---|---|---|
| `maxtoken-ia-gateway` | Projeto `maxtoken-ia` v0.1.0 (gateway FastAPI), enviado pelo autor; não publicado no GitHub | Do autor | Política "primário primeiro → reserva gratuita → pausar", reservas com `free` e `priority`, painel de política, ADRs e roadmap ([decisões](../docs/DECISOES.md), [roadmap](../docs/ROADMAP.md)) |

Por não estar num repositório público, esta pasta só existe na cópia local e não é baixada
pelos scripts.

## Por que os arquivos não ficam no repositório do GitHub

Juntos, os seis projetos passam de **1 GB** (o OmniRoute sozinho tem 972 MB, quase tudo
documentação traduzida). Se ficassem no repositório, **toda pessoa que instalasse o
plugin baixaria mais de 1 GB**, porque o Claude Code clona o repositório do plugin. Além
disso, código AGPL ficaria misturado ao código MIT.

Por isso o repositório guarda só este README, o manifesto e os scripts. As pastas dos
projetos são baixadas localmente, sempre no commit do manifesto, e ignoradas pelo Git.

## Baixar os originais

Linux, macOS ou Git Bash no Windows:

```bash
./baixar.sh
```

PowerShell no Windows:

```powershell
.\baixar.ps1
```

Para baixar só alguns: `./baixar.sh free-claude-code RouteLLM`. O script confere se o
commit recebido é o do manifesto e não altera nenhum arquivo.

### Windows: caminhos longos

Dois arquivos do `claude-code-router` passam do limite de 260 caracteres do Windows quando
a pasta fica dentro do OneDrive. Ative caminhos longos uma vez, no PowerShell **como
administrador**, e reinicie:

```powershell
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force
```

Se extrair um `.zip` pelo Explorador de Arquivos e ele reclamar de nome longo, use o
7-Zip.
