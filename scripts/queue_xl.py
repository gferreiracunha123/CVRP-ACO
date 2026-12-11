"""Run the XL set (Queiroga et al., 2026) with a memory-aware job queue.

Each (instance, seed) runs in its own `main.py` process (one CSV per run in analise/xl/runs/).
Peak memory grows with n^2 (about 8.5 GB at n = 10001), so jobs are packed under a memory
budget, largest first. Runs that already have a result row are skipped (safe to restart).

    python scripts/queue_xl.py --time_limit 10800 --seeds 1 --budget_gb 13 --max_jobs 8
    python scripts/queue_xl.py --dry_run        # print the schedule estimate only
    # selected instances, several seeds, optional warm start (ADR 0006):
    python scripts/queue_xl.py --instances XL-n4535-k1134 XL-n2727-k546 --seeds 2 3 4 5 --tag rerun
    python scripts/queue_xl.py --instances XL-n4535-k1134 --seeds 2 --tag warm --init_routes auto
"""
import argparse
import csv
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = "/opt/miniconda3/envs/cvrp-env/bin/python"


def mem_gb(n: int) -> float:
    """Estimated peak memory (GB) of one run with n nodes."""
    return 0.3 + 8.2 * (n / 10001) ** 2


def done(csv_path: Path) -> bool:
    """True if the run's CSV already holds a result row."""
    if not csv_path.exists():
        return False
    with open(csv_path, encoding="utf-8") as f:
        return sum(1 for _ in csv.reader(f)) > 1


def simulate(mems: list, budget: float, max_jobs: int, hours: float) -> float:
    """Greedy largest-first packing with equal job length; returns total hours."""
    pending = sorted(mems, reverse=True)
    t, running = 0.0, []
    while pending or running:
        used = sum(m for _, m in running)
        for m in list(pending):
            if len(running) < max_jobs and used + m <= budget:
                running.append((t + hours, m))
                used += m
                pending.remove(m)
        t = min(e for e, _ in running)
        running = [(e, m) for e, m in running if e > t]
    return t


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--time_limit", type=float, default=10800)
    p.add_argument("--seeds", type=int, nargs="+", default=[1])
    p.add_argument("--instances", nargs="+", default=None, help="Instance names (default: all of dataset/XL)")
    p.add_argument("--tag", default="", help="Suffix for output/log names (e.g. rerun, warm)")
    p.add_argument("--init_routes", default=None, help="Passed to main.py (ADR 0006), e.g. auto")
    p.add_argument("--budget_gb", type=float, default=13)
    p.add_argument("--max_jobs", type=int, default=8)
    p.add_argument("--dry_run", action="store_true")
    a = p.parse_args()

    out_dir = ROOT / "analise/xl/runs"
    log_dir = ROOT / "logs/xl"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    names = a.instances or [v.stem for v in sorted((ROOT / "dataset/XL").glob("*.vrp"))]
    tag = f"_{a.tag}" if a.tag else ""
    jobs = []  # (name, seed, mem, out)
    for name in names:
        n = int(re.search(r"-n(\d+)-", name).group(1))
        for seed in a.seeds:
            out = out_dir / f"{name}{tag}_s{seed}.csv"
            if not done(out):
                jobs.append((name, seed, mem_gb(n), out))

    est = simulate([j[2] for j in jobs], a.budget_gb, a.max_jobs, a.time_limit / 3600 * 1.05)
    print(f"{len(jobs)} runs pending; estimated wall time {est:.1f} h", flush=True)
    if a.dry_run:
        return

    pending = sorted(jobs, key=lambda j: -j[2])
    running = []  # (proc, label, mem)
    while pending or running:
        still = []
        for r in running:
            if r[0].poll() is None:
                still.append(r)
            else:
                print(f"{datetime.now():%F %T} done {r[1]} (exit {r[0].returncode})", flush=True)
        running = still
        used = sum(r[2] for r in running)
        for j in list(pending):
            name, seed, mem, out = j
            if len(running) < a.max_jobs and used + mem <= a.budget_gb:
                cmd = [PY, "main.py", "--dataset", "dataset/XL", "--file", name + ".vrp",
                       "--granular", "30", "--beta", "4", "--ants", "10", "--ite", "100000000",
                       "--patience", "100000000", "--time_limit", str(a.time_limit), "--elitist",
                       "--AG", "--no_fleet_limit", "--save_routes", "--trace", "--seed", str(seed),
                       "--output", str(out)] + (["--init_routes", a.init_routes] if a.init_routes else [])
                log = open(log_dir / f"{out.stem}.log", "w")
                running.append((subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT),
                                out.stem, mem))
                used += mem
                pending.remove(j)
                print(f"{datetime.now():%F %T} start {out.stem} ({mem:.1f} GB; running {len(running)})",
                      flush=True)
        time.sleep(30)
    print(f"{datetime.now():%F %T} ALL DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())
