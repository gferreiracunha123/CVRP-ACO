# 0003 — AG memético, eliminação de rota e reinício do feromônio

- Status: aceita
- Data: 2026-12-01

## Contexto

Com 30 min por instância (ADR 0002), o ACO estagnava no Li: Li_25 e Li_32 não melhoraram nada entre
10 e 30 min. Nas instâncias com limite de comprimento apertado (Li_22/25/27), as soluções usavam 1–3
rotas a mais que as conhecidas. O usuário pediu para usar o AG de forma efetiva, com o objetivo de
obter rotas melhores.

O AG antigo (`cvrp_ag_*`) não servia: limite fixo de 10 clientes por rota, distâncias float próprias,
nenhum limite de comprimento. Em Li_21 gerava 51 rotas (ótimo: 10), custo 2,3× o ótimo e solução
inviável, que o ACO descartava.

## Decisão

1. **AG memético novo** (`memetic_ga.py`, `--AG`), no mesmo modelo do ACO (rotas 0-based, custos
   inteiros escalados, capacidade, comprimento e frota): população inicial evoluída antes do ACO;
   a melhor formiga de cada iteração entra na população; a cada 5 iterações, 10 filhos por
   cruzamento por setor angular (ideia do "biggest overlap" do AG antigo, mantendo viabilidade),
   mutação, VND e eliminação de rota. O AG antigo continua como `--ag_legacy`.
2. **Eliminação de rota** (padrão ligado): na melhor formiga da iteração, tenta esvaziar uma das 2
   menores rotas com reinserção mais barata viável + VND.
3. **Reinício do feromônio** (`--restart R`): implementado, mas **desligado por padrão**.

## Evidência

A + B (46 instâncias, 3 sementes, gap médio sobre o ótimo):

| Configuração | Gap médio | Ótimos | Tempo médio |
|---|---|---|---|
| Anterior | 0,393% | 22,3 | 10,8 s |
| + eliminação | 0,393% (sem efeito: frota já mínima) | 22,3 | 14,1 s |
| + reinício + eliminação | 0,445% (pior) | 18,3 | 13,2 s |
| + eliminação + AG | 0,265% | 23,7 | 15,5 s |
| + reinício + eliminação + AG | 0,256% | 23,3 | 15,8 s |

Li, 30 min por instância, semente 1 (gap):

| Instância | Só ACO | ACO + AG | ACO + AG + reinício (50) |
|---|---|---|---|
| Li_25 | 4,31% | 3,14% | 3,14% |
| Li_27 | 4,53% | 3,61% | 3,62% |
| Li_31 | 1,32% | 1,07% | 1,07% |
| Li_32 | 1,55% | 1,42% | 1,42% |

O reinício piorou A/B (paciência curta: o reinício apaga o aprendizado antes da parada) e não mudou o
Li quando combinado com o AG; por isso fica desligado.

## Resultado oficial (semente 1, `--AG`)

Li, 30 min por instância, 6 em paralelo (`analise/analise_Ant_AG_ACO_20261201182634.csv`): 12/12
viáveis, gap médio **1,21%** (antes: 2,51% com ACO 10 min); 6 instâncias abaixo de 0,4%; Li_22/25/27
(limite de comprimento apertado) seguem em ~3%.

A + B (`analise/analise_Ant_AG_ACO_20261201192802.csv`): gap médio 0,279% e 24 ótimos (antes:
0,383% e 20). `arq_sol/` só foi sobrescrito onde a rota nova é melhor.

## Consequências

- Recomendação: usar `--AG` para obter as melhores rotas. Custo extra: ~5 s por instância em A/B.
- Sem `--AG`, o comportamento é idêntico ao anterior em A/B (a eliminação não encontra rota
  removível); no Li a eliminação pode alterar resultados.
