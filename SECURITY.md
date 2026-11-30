# Política de Segurança

## Versões suportadas

| Versão | Suporte |
|---|---|
| 0.2.x | ✅ |
| 0.1.x | ❌ |

## Reportar uma vulnerabilidade

**Não abra uma issue pública.** Use o
[relato privado de vulnerabilidades](https://github.com/carlos-dataengineer/MaxToken.IA/security/advisories/new)
do GitHub.

## Notas de segurança

- O plugin não envia dados para nenhum serviço: hooks e classificadores rodam localmente.
- O painel escuta apenas em `127.0.0.1` e só lê arquivos locais. A única requisição de rede que ele faz é a verificação do OmniRoute configurado.
- `OMNIROUTE_API_KEY` é lida do ambiente e passada só ao processo do Claude Code em modo fallback. Nunca é gravada em disco.
- Em fallback, suas conversas passam pelo OmniRoute e pelos provedores que você conectou nele. Avalie a política de dados deles.
