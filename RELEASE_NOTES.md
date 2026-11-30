## MaxToken.IA v0.2.0: agora também no Windows

O MaxToken.IA passa a funcionar nativamente no **Windows 10/11**, sem WSL: no PowerShell, no cmd e no Git Bash.

**Instalação no Windows (PowerShell)**
```powershell
claude plugin marketplace add carlos-dataengineer/MaxToken.IA
claude plugin install maxtoken@maxtoken-marketplace
irm https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.ps1 | iex
maxtoken doctor
```
Abra um terminal novo depois do instalador. Precisa de Python 3.10+ (marque "Add python.exe to PATH") e do Git for Windows.

**Linux e macOS** continuam como antes:
```bash
curl -fsSL https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.sh | bash
```
Quem já usa a v0.1.0: `maxtoken update` e `claude plugin update maxtoken@maxtoken-marketplace`.

**O que mudou**
- `install.ps1` (instalador de uma linha, com `-DryRun`) e o lançador `maxtoken.cmd`.
- Os hooks acham sozinhos um Python que funcione. No Windows, o atalho `python3` da Microsoft Store é ignorado.
- O lançador agora é um só, em Python (`scripts/launcher.py`), igual nos três sistemas.
- UTF-8 em todos os arquivos e saídas: acentos e símbolos não quebram mais os hooks no Windows.
- Notificação do sistema no Windows quando o Claude para.
- O início da sessão não trava mais em pastas enormes: a medição do projeto tem limite de tempo (`MT_PROFILE_BUDGET`, 4 s).
- CI também em `windows-latest`.
- Requisito mínimo: Python 3.10.

Veja o [CHANGELOG](CHANGELOG.md) e o [README](https://github.com/carlos-dataengineer/MaxToken.IA#instalação-passo-a-passo).
