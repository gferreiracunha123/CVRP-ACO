# Documentação técnica — CVRP-ACO

Índice da documentação. O ponto de entrada para o Claude Code é o `CLAUDE.md` na raiz.

| Documento | Conteúdo |
|---|---|
| [architecture.md](architecture.md) | Módulos, fluxo de execução, arquitetura atual × desejada |
| [database.md](database.md) | O projeto não tem banco: formatos de dados de entrada e saída |
| [business-rules.md](business-rules.md) | Regras do problema (CVRP) e do algoritmo AG + ACO + Tabu/VND, como implementadas |
| [api-reference.md](api-reference.md) | Não há API HTTP: CLI e interfaces Python públicas |
| [testing.md](testing.md) | Situação dos testes e estratégia proposta |
| [roadmap.md](roadmap.md) | Bugs, débitos técnicos e melhorias priorizadas |
| [experimentos.md](experimentos.md) | Processo experimental: campanhas, comandos, validação e problemas |
| [decisions/README.md](decisions/README.md) | Registro de decisões (ADRs) |

Convenções desta documentação:

- Descreve o que **está implementado** no commit `fec55f1` (dez/2026), não o que se pretendia.
- Itens marcados **[não confirmado]** são inferências que precisam de validação do autor.
- Referências a código usam `arquivo.py:linha`.
