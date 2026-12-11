# Regras de segurança

Projeto local de pesquisa: sem rede, sem autenticação, sem dados pessoais, sem nuvem.

- Não introduza chamadas de rede, deploy ou serviços em nuvem (AWS etc.) sem pedido explícito.
- Não versione credenciais, tokens ou arquivos `.env`.
- Trate arquivos de instância e resultados como entrada não confiável: não use `eval`/`exec` para
  interpretá-los (substitua o `eval` de `scripts/main_plot.py` quando ele for alterado).
- Não execute scripts baixados de fontes externas (ex.: novos conjuntos CVRPLIB) — apenas leia os dados.
- Não apague nem sobrescreva resultados experimentais versionados sem confirmação do usuário.
