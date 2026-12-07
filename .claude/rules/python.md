---
paths:
  - "**/*.py"
---

# Regras de Python

- Alvo: Python 3.11 (ambiente conda `cvrp-env`, `environment.yml`). Dependência nova → adicionar ao
  `environment.yml` com versão fixada (e ao `requirements.txt`).
- Código novo em inglês (nomes, docstrings, comentários). Comentários em português existentes podem
  permanecer; não traduza em massa sem pedido.
- Use type hints e docstrings curtas em funções novas ou alteradas.
- Não use `except:` genérico nem silencie exceções; capture tipos específicos e registre o erro.
- Não use `eval` para ler dados; use `ast.literal_eval` ou JSON.
- Aleatoriedade: aceite um `random.Random`/semente como parâmetro em código novo, em vez de usar o
  estado global de `random`/`numpy`.
- Prefira operações numpy vetorizadas nos laços quentes (`_ant_run`, vizinhanças), medindo antes e
  depois em uma instância de `dataset/Vrp-Set-A`.
- Não sombreie builtins (`list`, `sum`, `max`...).
- Caminhos de arquivo: use `pathlib` e caminhos relativos à raiz do projeto, não strings concatenadas.
