# Visualizador de rotas

A página fica na **raiz do repositório** (`index.html` + `data.js`) para poder ser aberta pelo GitHub
Pages; esta pasta guarda só o exportador.

Página estática que anima as rotas: cada veículo sai do depósito e percorre sua rota ao mesmo tempo
que os outros; os clientes mudam de cor quando são atendidos.

| Arquivo | Papel |
|---|---|
| `index.html` (raiz) | a página (HTML + CSS + JS, sem dependências além da fonte Overpass do Google Fonts) |
| `data.js` (raiz) | dados gerados: coordenadas, demandas e rotas (nossa e de referência) |
| `web/export_data.py` | gera `data.js` a partir de `dataset/`, `Vrp-Set-*/` e `arq_sol/` |

## Uso

```bash
python web/export_data.py          # A, B, Li e Loggi (Vrp-Set-D) -> data.js (raiz)
open index.html                # abre direto do disco, sem servidor
```

- `--dataset` e `--filter` escolhem as instâncias (ex.: `--dataset dataset/Vrp-Set-D --filter Loggi`).
- Rode o exportador de novo depois de `main.py --save_routes` para ver as rotas novas.
- O link `index.html#A-n36-k5` abre direto numa instância.

## Limitações

- As rotas são desenhadas em linha reta entre as paradas. Nas instâncias Loggi a distância é por rua
  (matriz do `.vrp`), mas as coordenadas foram normalizadas para 0–1000 no CVRPLIB: não há latitude e
  longitude nem mapa real.
- Loggi ainda não tem rota nossa em `arq_sol/`; mostra só a solução de referência (`.sol`).
- Os `.sol` de B-n50-k8 e B-n57-k7 do CVRPLIB recalculados não batem com o custo declarado no próprio
  arquivo (o exportador avisa); as nossas rotas dessas instâncias atingem o ótimo.
