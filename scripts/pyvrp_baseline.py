"""Reference runs with PyVRP's Hybrid Genetic Search (HGS) under the same conditions as main.py.

The instance is read with the project's CVRP class, so PyVRP optimizes exactly the same model:
the same integer (fixed-point) distance matrix, capacity, maximum route length (Li) and fleet
limit (-kN in the name, unless --no_fleet_limit). Each run stops after a fixed wall-clock time,
either given directly (--time_limit, or --time_per_customer for the DIMACS rule T = 2.4 n s) or
read per instance and seed from one of our CSVs (--time_csv), to compare both methods with equal
time. Every solution is checked with CVRP.is_feasible and its cost is recomputed independently.

Usage examples:
    python scripts/pyvrp_baseline.py --dataset dataset/Vrp-Set-X --file X-n101-k25 --time_per_customer 2.4 --seeds 1 2
    python scripts/pyvrp_baseline.py --dataset dataset/Vrp-Set-A dataset/Vrp-Set-B --time_csv analise/ab_10sementes \
        --seeds 1 2 3 --workers 9
"""
import argparse
import csv
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pyvrp import Model
from pyvrp.stop import MaxRuntime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cvrp_aco.cvrp import CVRP  # noqa: E402

HEADER = ["Algoritmo", "Nome", "qnt Veiculos", "custo", "Tempo", "iteracao", "Valor Otimo",
          "Desvio padrão", "Gap (%)", "Otimo atingido", "Semente"]


def format_elapsed(seconds: float) -> str:
    """hh:mm:ss, as in main.py."""
    s = int(round(seconds))
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def build_model(cvrp: CVRP, fleet_limit: bool) -> Model:
    """PyVRP model with the same matrix, demands, capacity, length limit and fleet as `cvrp`."""
    m = Model()
    # real coordinates: PyVRP's SWAP* neighborhood uses them (distances come from the matrix below)
    locs = [m.add_location(float(x), float(y)) for x, y in cvrp.coord[:cvrp.n]]
    m.add_depot(locs[0])
    for v in range(1, cvrp.n):
        m.add_client(locs[v], delivery=int(cvrp.dl[v]))
    fleet = cvrp.max_vehicles if (fleet_limit and cvrp.max_vehicles) else cvrp.n - 1
    kwargs = {"num_available": int(fleet), "capacity": int(cvrp.q)}
    if cvrp.max_length_scaled is not None:
        kwargs["max_distance"] = int(cvrp.max_length_scaled)
    m.add_vehicle_type(**kwargs)
    c = cvrp.cl
    for i in range(cvrp.n):
        row = c[i]
        for j in range(cvrp.n):
            if i != j:
                m.add_edge(locs[i], locs[j], distance=int(row[j]))
    return m


def solve_one(job: tuple) -> list:
    """Run PyVRP on one (instance, seed, seconds) job; returns the CSV row."""
    path, seed, seconds, fleet_limit = job
    cvrp = CVRP(str(path))
    model = build_model(cvrp, fleet_limit)
    start = time.time()
    res = model.solve(stop=MaxRuntime(seconds), seed=seed, display=False, collect_stats=False)
    elapsed = time.time() - start
    best = res.best
    # activity idx of a client is its client index; location = idx + 1 (one depot)
    routes = [[0] + [int(a.idx) + 1 for a in r if a.is_client()] for r in best.routes()]
    name = path.name
    if not best.is_feasible() or not cvrp.is_feasible(routes):
        print(f"[PyVRP] {name} seed {seed}: infeasible solution", flush=True)
        return ["PyVRP_HGS", name, len(routes), "", format_elapsed(elapsed), "", "", "", "", "Inviável", seed]
    scaled = cvrp.route_cost(routes)
    if scaled != best.distance():
        raise ValueError(f"{name}: recomputed cost {scaled} differs from PyVRP's {best.distance()}")
    cost = scaled if cvrp.cost_scale == 1 else round(cvrp.real_cost(routes), 3)
    opt = cvrp.optimal_value
    if opt is not None:
        dev = statistics.stdev([cost, opt])
        gap = round(100.0 * (cost - opt) / opt, 2)
        within = cvrp.max_vehicles is None or not fleet_limit or len(routes) <= cvrp.max_vehicles
        reached = "Sim" if cost <= opt * (1 + 1e-5) and within else "Não"
    else:
        opt, dev, gap, reached = "", "", "", ""
    print(f"[PyVRP] {name} seed {seed}: {cost} ({len(routes)} routes, gap {gap}%)", flush=True)
    return ["PyVRP_HGS", name, len(routes), cost, format_elapsed(elapsed), "", opt, dev, gap, reached, seed]


def read_times(folder: Path) -> dict:
    """{(instance file name, seed): seconds} from our CSVs (column Tempo, hh:mm:ss)."""
    times = {}
    for f in sorted(folder.glob("*.csv")):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                h, mi, s = (int(x) for x in row["Tempo"].split(":"))
                times[(row["Nome"], int(row["Semente"]))] = max(1, h * 3600 + mi * 60 + s)
    return times


def main() -> None:
    p = argparse.ArgumentParser(description="PyVRP (HGS) reference runs on the project's instances")
    p.add_argument("--dataset", nargs="+", required=True)
    p.add_argument("--file", nargs="*", default=[], help="Substring filters (any match)")
    p.add_argument("--seeds", nargs="+", type=int, default=[1])
    p.add_argument("--time_limit", type=float, default=None, help="Seconds per run")
    p.add_argument("--time_per_customer", type=float, default=None, help="Seconds per customer per run")
    p.add_argument("--time_csv", type=str, default=None, help="Folder with our CSVs: equal time per run")
    p.add_argument("--no_fleet_limit", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--output", type=str, required=True)
    args = p.parse_args()

    files = sorted(f for d in args.dataset for f in (ROOT / d).glob("*.vrp")
                   if not args.file or any(s in f.name for s in args.file))
    times = read_times(ROOT / args.time_csv) if args.time_csv else None
    jobs = []
    for f in files:
        for s in args.seeds:
            if times is not None:
                if (f.name, s) not in times:
                    continue
                sec = times[(f.name, s)]
            elif args.time_per_customer is not None:
                sec = args.time_per_customer * (CVRP(str(f)).n - 1)
            else:
                sec = args.time_limit
            jobs.append((f, s, float(sec), not args.no_fleet_limit))

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    new = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(HEADER)
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for row in ex.map(solve_one, jobs):
                w.writerow(row)
                fh.flush()


if __name__ == "__main__":
    main()
