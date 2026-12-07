"""Summaries, Wilcoxon tests and LaTeX tables for the paper revision (ADR 0005).

Reads the multi-seed CSVs written by main.py and pyvrp_baseline.py and prints, per method and
instance, the best and average cost, standard deviation, number of runs at the optimum/BKS and
average time; paired Wilcoxon signed-rank tests on the per-instance average gap; and LaTeX rows.

    python scripts/analise_revisao.py ab     # sets A and B (10 seeds): GA+ACO+TS, ACO+TS, PyVRP
    python scripts/analise_revisao.py x      # X sample (5 seeds): GA+ACO+TS vs PyVRP, T = 2.4 n s
    python scripts/analise_revisao.py big    # Li and LoggiBUD: PyVRP 2 h vs our 2 h seeds
"""
import csv
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
AN = ROOT / "analise"


def seconds(t: str) -> int:
    h, m, s = (int(x) for x in t.split(":"))
    return h * 3600 + m * 60 + s


def load(paths) -> dict:
    """{instance: [rows]} from CSV files (skips infeasible PyVRP rows)."""
    out = defaultdict(list)
    for p in paths:
        with open(p, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["custo"] == "":
                    continue
                out[r["Nome"].replace(".vrp", "")].append(r)
    return out


def summary(rows: list) -> dict:
    costs = [float(r["custo"]) for r in rows]
    opt = float(rows[0]["Valor Otimo"]) if rows[0]["Valor Otimo"] else None
    gaps = [100 * (c - opt) / opt for c in costs] if opt else []
    return {
        "runs": len(rows), "best": min(costs), "mean": st.mean(costs),
        "sd": st.stdev(costs) if len(costs) > 1 else 0.0,
        "opt": opt, "hits": sum(r["Otimo atingido"] == "Sim" for r in rows),
        "gap_best": min(gaps) if gaps else None, "gap_mean": st.mean(gaps) if gaps else None,
        "time": st.mean(seconds(r["Tempo"]) for r in rows),
    }


def key_n(name: str):
    m = re.match(r"([A-Za-z]+)-n(\d+)-k(\d+)", name)
    return (m[1], int(m[2]), int(m[3])) if m else (name, 0, 0)


def fmt(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}"


def test(name_a: str, a: dict, name_b: str, b: dict) -> None:
    """Paired Wilcoxon on per-instance average gap (instances present in both)."""
    common = sorted(set(a) & set(b))
    ga = [summary(a[i])["gap_mean"] for i in common]
    gb = [summary(b[i])["gap_mean"] for i in common]
    diffs = [x - y for x, y in zip(ga, gb)]
    better = sum(d < -1e-9 for d in diffs)
    worse = sum(d > 1e-9 for d in diffs)
    print(f"\n{name_a} vs {name_b}: {len(common)} instances; avg gap {fmt(st.mean(ga), 3)}% vs "
          f"{fmt(st.mean(gb), 3)}%; {name_a} better in {better}, worse in {worse}, tied in "
          f"{len(common) - better - worse}")
    if better + worse == 0:
        print("  Wilcoxon: all differences are zero")
        return
    res = wilcoxon(ga, gb, zero_method="wilcox", alternative="two-sided")
    print(f"  Wilcoxon signed-rank (two-sided): W = {res.statistic:.1f}, p = {res.pvalue:.3g}")


def table(methods: list, insts: list) -> None:
    """LaTeX rows: instance & opt & for each method: best & avg gap & sd & hits & time."""
    print("\n% LaTeX rows: Instance & BKS & [Best & Avg. gap & SD & Hits & Time] per method")
    for i in insts:
        cells = []
        opt = None
        for _, data in methods:
            if i not in data:
                cells += ["--"] * 5
                continue
            s = summary(data[i])
            opt = s["opt"]
            best = f"{s['best']:.2f}" if s["best"] % 1 else f"{int(s['best'])}"
            if s["gap_best"] is not None and s["gap_best"] <= 1e-3:
                best = "\\textbf{" + best + "}"
            cells += [best, fmt(s["gap_mean"]), fmt(s["sd"], 1), f"{s['hits']}/{s['runs']}",
                      f"{s['time']:.0f}"]
        o = "--" if opt is None else (f"{opt:.2f}" if opt % 1 else f"{int(opt)}")
        print(f"{i.replace('_', chr(92) + '_')} & {o} & " + " & ".join(cells) + " \\\\")
    for label, data in methods:
        ss = [summary(data[i]) for i in insts if i in data]
        if not ss:
            continue
        print(f"% {label}: avg gap {fmt(st.mean(s['gap_mean'] for s in ss), 3)}%, best-gap avg "
              f"{fmt(st.mean(s['gap_best'] for s in ss), 3)}%, instances with BKS in some run "
              f"{sum(s['gap_best'] <= 1e-3 for s in ss)}/{len(ss)}, runs at BKS "
              f"{sum(s['hits'] for s in ss)}/{sum(s['runs'] for s in ss)}, avg time "
              f"{fmt(st.mean(s['time'] for s in ss), 1)} s")


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else "ab"
    if what == "ab":
        ours = load(sorted((AN / "ab_10sementes").glob("*.csv")))
        aco = load(sorted((AN / "ab_10sementes_aco_ts").glob("*.csv")))
        pv = load([AN / "pyvrp" / "AB_pyvrp_mesmo_tempo.csv"]) if (AN / "pyvrp" / "AB_pyvrp_mesmo_tempo.csv").exists() else {}
        insts = sorted(ours, key=key_n)
        methods = [("GA+ACO+TS", ours), ("ACO+TS", aco), ("PyVRP (equal time)", pv)]
        table([m for m in methods if m[1]], insts)
        if aco:
            test("GA+ACO+TS", ours, "ACO+TS", aco)
        if pv:
            test("GA+ACO+TS", ours, "PyVRP", pv)
    elif what == "x":
        ours = load(sorted((AN / "x_amostra").glob("*.csv")))
        pv = load([AN / "pyvrp" / "X_pyvrp_dimacs.csv"]) if (AN / "pyvrp" / "X_pyvrp_dimacs.csv").exists() else {}
        insts = sorted(set(ours) | set(pv), key=key_n)
        table([m for m in [("GA+ACO+TS", ours), ("PyVRP", pv)] if m[1]], insts)
        if ours and pv:
            test("GA+ACO+TS", ours, "PyVRP", pv)
    elif what == "big":
        li = load([AN / "analise_Ant_AG_ACO_20261202142500_Li_sementes.csv"])
        lg = load([AN / "analise_Ant_AG_ACO_20261202233119_Loggi.csv",
                   AN / "analise_Ant_AG_ACO_20261203032248_Loggi_sementes.csv"])
        ours = {**li, **lg}
        # keep only 2-hour runs (Loggi seed 2 was interrupted by sleep; its wall time is not 2 h of work)
        ours = {k: [r for r in v if r["Semente"] != "2" or not k.startswith("Loggi")] for k, v in ours.items()}
        pv = load([AN / "pyvrp" / "Li_Loggi_pyvrp_2h.csv"]) if (AN / "pyvrp" / "Li_Loggi_pyvrp_2h.csv").exists() else {}
        insts = sorted(set(ours) | set(pv), key=key_n)
        table([m for m in [("GA+ACO+TS 2 h", ours), ("PyVRP 2 h", pv)] if m[1]], insts)
        if ours and pv:
            test("GA+ACO+TS", ours, "PyVRP", pv)


if __name__ == "__main__":
    main()
