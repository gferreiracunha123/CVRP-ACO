"""Plot the routes saved in arq_sol/*.result into images/pt and images/in.

Usage: python scripts/main_plot.py [--dataset DIR ...] [--filter TEXT] [--ext png|svg]
"""
import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")  # file output only; no window needed

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cvrp_aco.cvrp import CVRP  # noqa: E402
from main import read_routes_file  # noqa: E402

DEFAULT_DATASETS = ["dataset/Vrp-Set-A", "dataset/Vrp-Set-B", "dataset/Vrp-Set-D", "dataset/Vrp-Set-E", "dataset/Vrp-Set-Li", "dataset/Vrp-Set-M",
                    "dataset/Vrp-Set-X"]


def find_instance(vrp_name, folders):
    for folder in folders:
        if not os.path.isdir(folder):
            continue
        for entry in os.listdir(folder):
            # exact match, or match ignoring an order prefix such as "1-Li_21.vrp"
            if entry == vrp_name or entry.split("-", 1)[-1] == vrp_name:
                return os.path.join(folder, entry)
    return None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Gera gráficos das rotas salvas em arq_sol/")
    parser.add_argument("--dataset", nargs="+", default=DEFAULT_DATASETS, help="Pastas onde procurar as instâncias")
    parser.add_argument("--filter", default="", help="Plota só arquivos cujo nome contém este texto")
    parser.add_argument("--ext", default="png", help="Formato da imagem (png, svg, ...)")
    args = parser.parse_args()

    folds_raiz = 'arq_sol/'
    for fold in sorted(os.listdir(folds_raiz)):
        if not fold.endswith(".result") or args.filter not in fold:
            continue
        vrp_name = fold.replace(".result", "")
        instance = find_instance(vrp_name, args.dataset)
        if instance is None:
            print(f"Instância não encontrada para {fold}; ignorado")
            continue
        try:
            routes = read_routes_file(folds_raiz + fold)
            cvrp = CVRP(instance)
            for language in ("pt", "in"):
                cvrp.plot(routes=routes, clear_edges=True, stop=False, nome=vrp_name, language=language,
                          sleep_time=0, ext=args.ext)
            print(f"Plot {vrp_name}: custo {cvrp.real_cost(routes)}")
        except (OSError, ValueError, SyntaxError, IndexError) as e:
            print(f"Erro plot {fold}: {e!r}")
