import argparse
import ast
import csv
import datetime
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

from cvrp_aco.cvrp import CVRP
from cvrp_aco.heuristicas import Heuristicas

CSV_HEADER = ["Algoritmo", "Nome", "qnt Veiculos", "custo", "Tempo", "iteracao", "Valor Otimo",
              "Desvio padrão", "Gap (%)", "Otimo atingido", "Semente"]


def cria_csv(heuristica_name, arq, nome, qnt_veiculo, total_custo, tempo, interacao, otimo, desvio, *extra):
    with open(arq, 'a', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([heuristica_name, nome, qnt_veiculo, total_custo, tempo, interacao, otimo, desvio,
                                *extra])


def read_routes_file(path):
    """Parse an arq_sol/*.result file: one CSV cell holding the routes list as text."""
    with open(path, newline='', encoding='utf-8') as f:
        return ast.literal_eval(next(csv.reader(f))[0])


def save_best_routes(cvrp, name, routes, cost, folder='arq_sol'):
    """Write routes to <folder>/<name>.result unless the existing file already holds a solution at least as good
    (ranked by routes above the fleet size k, then cost).

    Returns True if the file was written."""
    path = os.path.join(folder, name + '.result')

    def rank(n_routes, value):
        # A solution within the instance fleet size (k) always beats one that exceeds it
        excess = max(0, n_routes - cvrp.max_vehicles) if cvrp.max_vehicles else 0
        return excess, value

    if os.path.exists(path):
        try:
            old = read_routes_file(path)
            if cvrp.is_feasible(old) and rank(len(old), cvrp.route_cost(old)) <= rank(len(routes), cost):
                return False
        except (ValueError, SyntaxError, IndexError, StopIteration):
            pass  # unreadable or incompatible file: overwrite it
    os.makedirs(folder, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow([str([[int(v) for v in r] for r in routes])])
    return True


def format_elapsed(seconds: float) -> str:
    return "{:02}:{:02}:{:02}".format(int(seconds // 3600), int((seconds % 3600) // 60), int(seconds % 60))


def runner(heuristica_name, arq, file, ite: int = None, ants: int = 20, evapor=0.1, k=3, worst=False, elitist=False,
           AG=False, alpha=1.0, beta=2.0, patience=None, seed=None, save_routes=False, fleet_limit=True,
           granular=None, time_limit=None, ls_iters=None, cost_scale=None, restart=None, eliminate=True,
           ga_pop=20, ga_every=1, ga_children=30, penalty=True, split_rate=0.5, init_routes=None,
           trace=False):
    """Solve one instance with the ACO (AG=True adds the memetic GA).
    Returns the CSV row; also appends it to `arq` if given."""
    if seed is None:
        seed = random.randrange(2 ** 31)
    random.seed(seed)
    np.random.seed(seed)
    if ite is None:
        ite = 100

    cvrp = CVRP(str(file), cost_scale=cost_scale)
    if granular is None:
        # Full neighborhood scans are fine (and validated) up to ~200 nodes; beyond that use candidate lists
        granular = 0 if cvrp.n <= 200 else 30
    heuristicas = Heuristicas(cvrp, plot=False)
    name = os.path.basename(str(file))
    print("Start :" + name)
    inicio = time.time()

    initial_routes = None
    # Warm start from saved routes (0-based, as in arq_sol/*.result); "auto" = arq_sol/<instance>.result
    if init_routes:
        path = os.path.join('arq_sol', name + '.result') if init_routes == 'auto' else init_routes
        if os.path.exists(path):
            initial_routes = read_routes_file(path)
            print(f"Solução inicial lida de {path} (custo {cvrp.route_cost(initial_routes) / cvrp.cost_scale:.2f})")
        else:
            print(f"Aviso: {path} não encontrado; começando do zero")

    _, routes, interacao = heuristicas.ant_colony(sol=initial_routes, ite=ite, ants=ants, k=k, worst=worst,
                                                  elitist=elitist, evapor=evapor, alpha=alpha, beta=beta,
                                                  patience=patience, ls_iters=ls_iters,
                                                  max_vehicles=cvrp.max_vehicles if fleet_limit else None,
                                                  granular=granular or None, time_limit=time_limit,
                                                  restart=restart, eliminate=eliminate, ga=AG, ga_pop=ga_pop,
                                                  ga_every=ga_every, ga_children=ga_children,
                                                  penalty=penalty, split_rate=split_rate, trace=trace)
    fim = time.time()
    print("Finalizado " + name)
    for route in routes:
        print("Rotas: ", route, " Custo: ", cvrp.route_one_cost(route))

    # Report the cost in the original distance unit (integer for TSPLIB-rounded instances)
    cost_result = cvrp.route_cost(routes) if cvrp.cost_scale == 1 else round(cvrp.real_cost(routes), 3)
    optimal_value = cvrp.optimal_value
    if optimal_value is not None:
        desvio = statistics.stdev([cost_result, optimal_value])
        gap = round(100.0 * (cost_result - optimal_value) / optimal_value, 2)
        # Known optima in .sol files are integers for EUC_2D-rounded instances (A, B); some sets (Li) use real costs
        within_fleet = cvrp.max_vehicles is None or len(routes) <= cvrp.max_vehicles
        # Relative tolerance absorbs fixed-point rounding of real-valued distances
        reached = "Sim" if cost_result <= optimal_value * (1 + 1e-5) and within_fleet else "Não"
    else:
        optimal_value, desvio, gap, reached = "", "", "", ""
    row = [heuristica_name, name, len(routes), cost_result, format_elapsed(fim - inicio), interacao,
           optimal_value, desvio, gap, reached, seed]
    if save_routes and save_best_routes(cvrp, name, routes, cvrp.route_cost(routes)):
        print("Rotas salvas em arq_sol/" + name + ".result")
    if arq:
        cria_csv(row[0], arq, *row[1:])
    return row


def list_instances(roots):
    """All .vrp files directly inside each root or inside its immediate subfolders, sorted."""
    files = []
    for root in roots:
        for entry in sorted(os.listdir(root)):
            path = os.path.join(root, entry)
            if os.path.isdir(path):
                files.extend(os.path.join(path, f) for f in sorted(os.listdir(path)) if f.endswith('.vrp'))
            elif entry.endswith('.vrp'):
                files.append(path)
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="CVRP: colônia de formigas com busca local (AG opcional)")
    parser.add_argument("--ite", type=int, default=100, help="Número máximo de iterações do ACO")
    parser.add_argument("--ants", type=int, default=20, help="Número de formigas")
    parser.add_argument("--evapor", type=float, default=0.1, help="Taxa de evaporação")
    parser.add_argument("-k", type=int, default=3, help="Soluções que reforçam feromônio / rotas destruídas no shake")
    parser.add_argument("--worst", action="store_true", help="Evaporação extra nas arestas da pior formiga")
    parser.add_argument("--elitist", action="store_true", help="A melhor solução global também reforça")
    parser.add_argument("--alpha", type=float, default=1.0, help="Peso do feromônio")
    parser.add_argument("--beta", type=float, default=2.0, help="Peso da heurística 1/distância")
    parser.add_argument("--patience", type=int, default=None,
                        help="Iterações sem melhoria até parar (padrão: max(10, ite/3))")
    parser.add_argument("--AG", action="store_true",
                        help="AG memético integrado ao ACO (população inicial evoluída + filhos periódicos)")
    parser.add_argument("--ga_pop", type=int, default=20, help="Tamanho da população do AG memético")
    parser.add_argument("--ga_every", type=int, default=1, help="Iterações do ACO entre rodadas do AG")
    parser.add_argument("--ga_children", type=int, default=30, help="Filhos gerados por rodada do AG")
    parser.add_argument("--restart", type=int, default=None,
                        help="Iterações sem melhora até reiniciar o feromônio (padrão: desligado)")
    parser.add_argument("--no_eliminate", action="store_true", help="Desliga a eliminação de rota")
    parser.add_argument("--no_penalty", action="store_true",
                        help="Eliminação de rota e AG sem a busca penalizada (só soluções viáveis; ADR 0004)")
    parser.add_argument("--split_rate", type=float, default=0.5,
                        help="Probabilidade de o AG usar cruzamento OX + Split em vez do cruzamento por setor")
    parser.add_argument("--file", type=str, default='', help="Filtro (substring) do nome do arquivo")
    parser.add_argument("--dataset", nargs="+", default=["dataset"],
                        help="Pastas de instâncias (ex.: dataset/Vrp-Set-A dataset/Vrp-Set-B)")
    parser.add_argument("--seed", type=int, default=None, help="Semente aleatória (mesma para cada instância)")
    parser.add_argument("--workers", type=int, default=1, help="Instâncias processadas em paralelo")
    parser.add_argument("--no_fleet_limit", action="store_true",
                        help="Não prioriza soluções com até k veículos (k do nome da instância, ex.: -k7)")
    parser.add_argument("--granular", type=int, default=None,
                        help="Vizinhos mais próximos por cliente na construção e na busca local "
                             "(padrão: 0 = varredura completa se n ≤ 200, senão 30)")
    parser.add_argument("--ls_iters", type=int, default=None,
                        help="Rodadas da Busca Tabu na melhor formiga (padrão: min(max(2, n/10), 8))")
    parser.add_argument("--time_limit", type=float, default=None, help="Limite de tempo do ACO por instância (s)")
    parser.add_argument("--cost_scale", type=int, default=None,
                        help="Escala do custo inteiro (padrão: 1 se coordenadas inteiras, senão 1000)")
    parser.add_argument("--save_routes", action="store_true",
                        help="Salva a melhor rota em arq_sol/<instancia>.result (só se melhor que a existente)")
    parser.add_argument("--output", type=str, default=None, help="CSV de saída (padrão: analise/analise_Ant_*.csv)")
    parser.add_argument("--init_routes", type=str, default=None,
                        help="Solução inicial: arquivo .result (rotas 0-based) ou 'auto' = arq_sol/<instancia>.result")
    parser.add_argument("--trace", action="store_true",
                        help="Imprime [trace] tempo/iteração/custo a cada melhora (só saída; não muda a busca)")
    args = parser.parse_args()

    ag = "AG_ACO" if args.AG else "ACO"
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    arq = args.output or "analise/analise_Ant_" + ag + "_" + timestamp + ".csv"
    with open(arq, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerow(CSV_HEADER)

    files = [f for f in list_instances(args.dataset) if args.file in f]
    params = dict(ite=args.ite, ants=args.ants, evapor=args.evapor, k=args.k, worst=args.worst,
                  elitist=args.elitist,
                  AG=args.AG, alpha=args.alpha, beta=args.beta, patience=args.patience, seed=args.seed,
                  save_routes=args.save_routes,
                  fleet_limit=not args.no_fleet_limit, granular=args.granular, time_limit=args.time_limit,
                  ls_iters=args.ls_iters, cost_scale=args.cost_scale,
                  restart=args.restart, eliminate=not args.no_eliminate, ga_pop=args.ga_pop,
                  ga_every=args.ga_every, ga_children=args.ga_children,
                  penalty=not args.no_penalty, split_rate=args.split_rate, init_routes=args.init_routes,
                  trace=args.trace)

    if args.workers <= 1:
        for file in files:
            runner(ag, arq, file, **params)
    else:
        # Workers return rows; only the parent process writes the CSV
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            futures = {executor.submit(runner, ag, None, file, **params): file for file in files}
            for future in as_completed(futures):
                cria_csv(future.result()[0], arq, *future.result()[1:])
    print("Resultados em " + arq)
