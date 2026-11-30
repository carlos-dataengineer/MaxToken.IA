# Contribuindo

Obrigado pelo interesse! Contribuições são bem-vindas: calibração do classificador,
novos sinais, suporte a outros idiomas, documentação e correções.

## Fluxo

1. Abra uma *issue* descrevendo o problema ou a ideia (use os modelos).
2. Faça um fork e crie um branch: `git checkout -b feat/minha-melhoria`.
3. Rode os testes e o validador:
   ```bash
   python3 -m unittest discover -s tests -v
   ruff check scripts tests skills
   shellcheck bin/maxtoken install.sh scripts/mt-python
   claude plugin validate .
   ```
4. Use [Conventional Commits](https://www.conventionalcommits.org/pt-br/) (`feat:`, `fix:`, `docs:`...).
5. Abra o *pull request* preenchendo o modelo e atualize o `CHANGELOG.md` em `[Unreleased]`.

## Regras do projeto

- **Sem dependências externas**: somente a biblioteca padrão do Python e bash/curl.
- **Hooks nunca quebram a sessão**: qualquer erro vira saída vazia com exit 0.
- **Nenhuma chamada de rede ou LLM nos hooks**, que precisam ser instantâneos e custar zero tokens.
- **A regra 3 é inegociável**: qualquer caminho que saia do Claude precisa avisar o usuário.
- Mudou a calibração? Inclua casos de teste que mostrem o antes e o depois.
- **Nada de código copiado de projetos com licença incompatível** (por exemplo AGPL). Ideias sim; código, só o seu.

## Código de conduta

Este projeto segue o [Código de Conduta](CODE_OF_CONDUCT.md).
