"""Export instances and routes to data.js (project root) for the route viewer (index.html).

For each instance it writes coordinates, demands, capacity, the known best cost (.sol) and up to two
solutions: ours (arq_sol/<file>.result) and the reference one (.sol). Costs and route lengths are
recomputed from the same cost matrix the solver uses (CVRP.c / cost_scale).

Usage (from the project root):
    python web/export_data.py
    python web/export_data.py --dataset dataset/Vrp-Set-D --filter Loggi
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cvrp_aco.cvrp import CVRP  # noqa: E402
from main import read_routes_file  # noqa: E402

DEFAULT_DATASETS = ["dataset/Vrp-Set-A", "dataset/Vrp-Set-B", "dataset/Vrp-Set-Li", "dataset/Vrp-Set-D",
                    "dataset/XL"]
DEFAULT_FILTERS = {"dataset/Vrp-Set-D": "Loggi"}  # only the Loggi instances of set D by default


def read_sol_routes(path: Path) -> list | None:
    """Routes of a CVRPLIB .sol file as 0-based lists starting at the depot, or None."""
    if not path.exists():
        return None
    routes = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = re.match(r"\s*Route\s*#\d+\s*:(.*)", line, re.IGNORECASE)
        if match:
            routes.append([0] + [int(x) for x in match.group(1).split()])
    return routes or None


def describe(cvrp: CVRP, routes: list) -> dict:
    """Routes with per-route length (real units) and load; total cost in real units."""
    c, scale = cvrp.cl, cvrp.cost_scale
    lengths, loads = [], []
    for r in routes:
        seq = list(r) + [0]
        lengths.append(round(sum(c[seq[i]][seq[i + 1]] for i in range(len(seq) - 1)) / scale, 3))
        loads.append(int(sum(cvrp.dl[x] for x in r)))
    return {"routes": [[int(x) for x in r] for r in routes], "lengths": lengths, "loads": loads,
            "cost": round(sum(lengths), 3)}


def export_instance(vrp: Path) -> dict | None:
    """One instance as a JSON-ready dict, or None when it has no solution to show."""
    cvrp = CVRP(str(vrp))
    stem = re.sub(r"^\d+-", "", vrp.stem)
    solutions = {}
    ours = ROOT / "arq_sol" / (vrp.name + ".result")
    if ours.exists():
        solutions["ours"] = describe(cvrp, read_routes_file(ours))
    ref = read_sol_routes(vrp.with_name(stem + ".sol"))
    if ref:
        solutions["ref"] = describe(cvrp, ref)
        declared = cvrp.optimal_value
        if declared and abs(solutions["ref"]["cost"] - declared) > max(0.05, 1e-6 * declared):
            print(f"  aviso: {stem} .sol recalculado {solutions['ref']['cost']} != declarado {declared}")
    if not solutions:
        return None
    return {
        "name": stem,
        "set": vrp.parent.name.replace("Vrp-Set-", ""),
        "n": int(cvrp.n),
        "capacity": int(cvrp.q),
        "maxLength": cvrp.max_length,
        "vehicles": cvrp.max_vehicles,
        "bks": cvrp.optimal_value,
        "explicit": cvrp._explicit is not None,
        "coords": [[round(float(x), 2), round(float(y), 2)] for x, y in cvrp.coord],
        "demand": [int(d) for d in cvrp.dl],
        "solutions": solutions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera data.js (raiz) para o visualizador de rotas")
    parser.add_argument("--dataset", nargs="+", default=DEFAULT_DATASETS, help="Pastas de instâncias")
    parser.add_argument("--filter", default=None, help="Só instâncias cujo nome contém este texto")
    parser.add_argument("--output", default=str(ROOT / "data.js"), help="Arquivo de saída")
    args = parser.parse_args()

    instances = []
    for folder in args.dataset:
        if not (ROOT / folder).is_dir():
            print(f"  aviso: pasta {folder} não encontrada (ignorada)")
            continue
        text = args.filter if args.filter is not None else DEFAULT_FILTERS.get(folder, "")
        for vrp in sorted((ROOT / folder).glob("*.vrp")):
            if text in vrp.name:
                item = export_instance(vrp)
                if item:
                    instances.append(item)
    out = Path(args.output)
    payload = json.dumps({"instances": instances}, separators=(",", ":"), ensure_ascii=False)
    out.write_text("window.CVRP_DATA = " + payload + ";\n", encoding="utf-8")
    print(f"{len(instances)} instâncias -> {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
