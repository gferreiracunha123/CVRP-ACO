# 0006 — Conjunto XL: retomada a partir de rotas salvas e registro de convergência

- Status: aceita
- Data: 2026-12-10

## Contexto

A campanha XL (Queiroga et al., 2026; 100 instâncias, 1.000–10.000 clientes; 1 semente, 3 h cada,
`scripts/queue_xl.py`) terminou com gap médio de 2,23% sobre o InitBKS (`analise/xl/xl_resultados_3h_s1.csv`).
Nenhuma instância atingiu o melhor valor conhecido. Para tentar reduzir o gap nas instâncias mais
promissoras (rotas curtas, gap < 0,6%), faltavam duas coisas:

- o log só registrava o custo final, então não dava para saber se a busca ainda melhorava quando o
  tempo acabou;
- toda execução começava do zero, sem como emendar rodadas de 3 h nas instâncias que não convergiram
  (n7353, n3484: menos de 500 iterações em 3 h).

## Decisão

1. **`--trace`** (`main.py`) → `Heuristicas.ant_colony(trace=True)`: imprime
   `[trace] t=<s> it=<iteração> cost=<custo> routes=<rotas>` após a população inicial e a cada melhora da
   melhor solução. Só saída; a busca não muda (conferido: A-n45-k7, semente 1, mesmo custo e mesmas
   iterações com e sem `--trace`).
2. **`--init_routes <arquivo|auto>`** (`main.py`): lê rotas 0-based no formato de `arq_sol/*.result`
   (`auto` = `arq_sol/<instancia>.result`) e as passa como solução inicial pelo parâmetro `sol` já
   existente do `ant_colony` (o mesmo usado pelo AG antigo). A rota passa pela VND e entra na população
   do AG como a melhor; o resto do algoritmo não muda. Com `--save_routes`, a rota só é regravada se
   melhorar, então rodadas sucessivas formam uma cadeia monotônica.
3. `scripts/tune_xl.sh`: triagem de parâmetros numa instância XL (30 min por execução).

## Consequências

- Sem `--init_routes` e `--trace`, os resultados são idênticos aos anteriores.
- Execuções com `--init_routes` não são comparáveis às da Tabela 2 de Queiroga et al. (2026), que
  usa execuções independentes de 2 h: o tempo efetivo é a soma das rodadas. Registrar o tempo
  acumulado ao reportar.
