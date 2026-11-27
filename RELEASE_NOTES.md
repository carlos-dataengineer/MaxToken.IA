## MaxToken.IA v0.1.0

Plugin para o Claude Code que economiza tokens sem perder qualidade.

**As 3 regras**
1. **Claude para tudo.** Outros modelos só entram quando o limite do Claude estoura.
2. **O modelo Claude certo para o projeto e para cada tarefa.** Haiku, Sonnet e Opus são escolhidos por uma classificação local que gasta zero tokens.
3. **Aviso sempre** que a sessão sai do Claude (fallback via [OmniRoute](https://github.com/cheaper-inference/OmniRoute)).

**Painel de tokens:** `maxtoken dashboard` abre um painel local com a janela de 5 h e a semana (com previsão de esgotamento e orçamento que se calibra sozinho), o consumo por modelo, projeto e tipo de token, a taxa de cache, o status das IAs reservas e recomendações automáticas.

![Painel](docs/img/painel.png)

**Fallback inteligente:** a reserva só entra quando o Claude para por limite, cobrança ou indisponibilidade. O MaxToken.IA usa a primeira reserva que de fato existe no OmniRoute, limpa o ambiente antes de trocar, informa quando o Claude deve liberar e avisa quando já dá para voltar. Também traz `maxtoken doctor` para diagnosticar a instalação.

**Artefatos:** cada instalação gera a página `instalacao.html` com a verificação e os próximos passos, e cada release traz o pacote `.zip` com checksum SHA-256.

**Instalação**
```bash
claude plugin marketplace add carlos-dataengineer/MaxToken.IA
claude plugin install maxtoken@maxtoken-marketplace
curl -fsSL https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.sh | bash
maxtoken doctor
```
Depois, abra seus projetos com `maxtoken`. O passo a passo completo está no [README](https://github.com/carlos-dataengineer/MaxToken.IA#instalação-passo-a-passo).

**Inclui:** lançador `maxtoken`, hooks `SessionStart`, `UserPromptSubmit` e `StopFailure`, subagentes `mt-fast`, `mt-balanced` e `mt-deep`, a skill `model-router`, os comandos `/router-status` e `/painel`, o painel de tokens, o `maxtoken doctor` e 29 testes.

Veja o [CHANGELOG](CHANGELOG.md) e as [limitações conhecidas](https://github.com/carlos-dataengineer/MaxToken.IA#limitações-conhecidas).
