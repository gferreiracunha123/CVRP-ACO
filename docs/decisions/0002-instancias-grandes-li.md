# 0002 — Suporte às instâncias grandes (conjunto Li, 560–1200 nós)

- Status: aceita
- Data: 2026-12-01

## Contexto

Com a configuração ajustada em A e B (ADR 0001), o conjunto Li era inviável e os resultados não
eram comparáveis com os ótimos conhecidos:

1. **Tempo**: um único VND levava ~16 s em Li_21 (n = 561); swap e 2-opt* avaliam todos os pares de
   clientes. Com 20 formigas × 100 iterações, seriam dias por instância.
2. **Precisão**: os ótimos do Li usam distâncias reais (ex.: Li_25 = 16665,7; coordenadas como
   `29.8975`), mas o código arredondava cada aresta para inteiro (convenção TSPLIB, correta para A/B).
3. **Restrição ausente**: uma primeira varredura deu Li_25 5,8% *abaixo* do ótimo. As rotas das
   soluções `.sol` param logo abaixo de valores redondos (899,5 → 900; 999,1 → 1000): as instâncias Li
   têm **comprimento máximo por rota**, que os `.vrp` não declaram (sem campo `DISTANCE`).

## Decisão

1. **Custo em ponto fixo** (`CVRP.cost_scale`): `rint(distância · escala)`, escala 1 se todas as
   coordenadas são inteiras (A/B, inalterado), senão 1000. Mantém aritmética inteira exata; o CSV
   reporta o custo na unidade original. Validado: as 11 soluções `.sol` do Li recalculadas ficam a
   ≤ 0,05 do custo publicado.
2. **Comprimento máximo por rota**: lido de `DISTANCE` no `.vrp` ou de
   `Vrp-Set-Li/route_length_limits.csv`, com os 12 limites extraídos da tese de F. Li (2005,
   UMD, hdl.handle.net/1903/2824). Aplicado na construção, em todas as vizinhanças e em
   `is_feasible`. Validado: todas as `.sol` são viáveis com os limites.
3. **Listas de candidatos** (`--granular K`, automático K = 30 se n > 200): construção sorteia entre
   os K vizinhos mais próximos disponíveis; swap, replace e 2-opt* granulares avaliam só pares
   (cliente, vizinho). VND + Tabu em Li_21: de ~31 s para ~1 s, com qualidade equivalente.
4. **Cache intra-rota**: rotas já em ótimo local de 2-opt/3-opt não são reprocessadas (exato).
5. **Novas opções**: `--time_limit`, `--ls_iters`, `--cost_scale`; ótimo de reserva lido do `COMMENT`
   quando não há `.sol` (Li_30).
6. **Parâmetros para Li** (varredura em Li_21 e Li_25, 3 min por configuração, com o limite de
   comprimento): K ∈ {30, 50} × beta ∈ {2, 4} × formigas ∈ {10, 20}. Melhor nas duas instâncias:
   **K = 30, beta = 4, 10 formigas** (gap 2,08% e 4,64%). Comando recomendado:

   ```bash
   python main.py --dataset Vrp-Set-Li --granular 30 --beta 4 --ants 10 --ite 1000 --patience 60 \
       --time_limit 600 --elitist --save_routes --workers 6
   ```

## Resultado (semente 1, 10 min por instância, 6 em paralelo, 20 min no total)

`analise/analise_Ant_ACO_20261201155253.csv`: 12/12 soluções viáveis (capacidade e comprimento),
gap médio 2,51% (mín. 0,59% em Li_21, máx. 5,32% em Li_27). As instâncias com limite de
comprimento apertado (Li_22, Li_25, Li_27, limite ≈ capacidade) têm os maiores gaps e usam 1–2 rotas
a mais que as soluções conhecidas.

## Consequências

- A e B: execução completa com semente 1 idêntica à da ADR 0001 (46/46 instâncias com mesmo custo,
  frota e iteração), pois escala = 1, sem limite de comprimento e sem listas de candidatos.
- Resultados Li antigos em `analise/` (ex.: `Li_analise_Ant_AG_ACO.csv`) não são comparáveis:
  usavam distâncias arredondadas e ignoravam o limite de comprimento.
- O número de rotas não é limitado no Li (os nomes não têm `-kN`); as soluções podem usar mais
  rotas que as `.sol`.
