#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Benchmark suite for all Hide and Seek solver versions.

All solvers share a unified interface:
    solve(target: dict[str,int] | None = None) -> list[dict]

Measures:
  1. Hot-path latency (steady-state, repeated calls) across multiple targets.
     Includes per-target rows + a "custom avg" summary row (average of all
     non-default targets).
  2. Cold-start time (import + first solve with a CUSTOM target) via subprocess.

Usage:
    python bench_solvers.py             # full benchmark
    python bench_solvers.py --quick     # fewer iterations (faster)
"""
from __future__ import annotations
import sys
import time
import statistics
import subprocess
import json

sys.path.insert(0, r"D:\exp\PicatEuler\others\HideAndSeek")

import solve_v2 as v2
import solve_v3 as v3
import solve_v4 as v4
import solve_v5 as v5
import solve_v6 as v6
import main as mn
import solve_final as sf
import solve_fusion as fus
import solve_rapid as rap
import solve_ultra as ult
import solve_tiny as tiny

# ── Benchmark targets ─────────────────────────────────────────────────────────

# (description, dict, is_default_flag)
BENCH_TARGETS: list[tuple[str, dict, bool]] = [
    ("default (3E1L1Z2G1R)", {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}, True),
    ("2E2L1Z2G1R",           {'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}, False),
    ("3E3G1R",               {'E': 3, 'G': 3, 'R': 1},                  False),
    ("1E1L2Z2G2R",           {'E': 1, 'L': 1, 'Z': 2, 'G': 2, 'R': 2}, False),
    ("2E1L1Z1G3R",           {'E': 2, 'L': 1, 'Z': 1, 'G': 1, 'R': 3}, False),
    ("1E2L2Z1G2R",           {'E': 1, 'L': 2, 'Z': 2, 'G': 1, 'R': 2}, False),
    ("1E1L1Z1G1R (min)",     {'E': 1, 'L': 1, 'Z': 1, 'G': 1, 'R': 1}, False),
    ("8E (0 solutions)",     {'E': 8},                                   False),
]

# Custom targets used for cold-start and "custom avg" summary
CUSTOM_TARGETS = [t for _, t, is_def in BENCH_TARGETS if not is_def]

SOLVERS = [
    ('v2',    v2.solve),
    ('v3',    v3.solve),
    ('main',  mn.solve),
    ('v4',    v4.solve),
    ('v5',    v5.solve),
    ('v6',    v6.solve),
    ('fusion', fus.solve),
    ('rapid',  rap.solve),
    ('ultra',  ult.solve),
    ('tiny',   tiny.solve),
    ('final', sf.solve),
]

# ── Hot-path benchmark ────────────────────────────────────────────────────────

def bench_hot(fn, n_warmup: int, n_iter: int) -> float:
    """Return average microseconds per call (best of 3 rounds)."""
    results = []
    for _ in range(3):
        for _ in range(n_warmup):
            fn()
        t0 = time.perf_counter()
        for _ in range(n_iter):
            fn()
        results.append((time.perf_counter() - t0) / n_iter * 1e6)
    return min(results)


def run_hot_bench(quick: bool = False):
    n_warmup = 100 if quick else 500
    n_iter   = 2000 if quick else 10000
    n_iter_v2 = 20 if quick else 100

    print(f"{'=' * 96}")
    print(f"  Hot-path benchmark  (best of 3 rounds)")
    print(f"{'=' * 96}")
    print()

    solver_names = [name for name, _ in SOLVERS]
    print(f"  {'Target':<25s}", end="")
    for s in solver_names:
        print(f"  {s:>10s}", end="")
    print(f"  {'#sols':>6s}  {'vs v2':>8s}")
    print(f"  {'-'*25}", end="")
    for _ in solver_names:
        print(f"  {'----------':>10s}", end="")
    print(f"  {'------':>6s}  {'--------':>8s}")

    # Collect per-solver cumulative times for custom targets (for avg row)
    custom_accum: dict[str, list[float]] = {name: [] for name in solver_names}

    for desc, tgt_dict, is_default in BENCH_TARGETS:
        times = {}
        for name, fn in SOLVERS:
            n = n_iter_v2 if name == 'v2' else n_iter
            w = 2 if name == 'v2' else n_warmup
            times[name] = bench_hot(lambda t=tgt_dict, f=fn: f(t), w, n)

        if not is_default:
            for name in solver_names:
                custom_accum[name].append(times[name])

        n_sols = len(SOLVERS[0][1](tgt_dict))
        best = min(times.values())
        v2_time = times['v2']

        print(f"  {desc:<25s}", end="")
        for name in solver_names:
            t = times[name]
            marker = " *" if t == best else "  "
            print(f"  {t:8.1f}{marker}", end="")
        speedup = v2_time / best if best > 0 else float('inf')
        print(f"  {n_sols:>6d}  {speedup:>7.0f}x")

    # Summary row: average across all custom targets
    print(f"  {'-'*25}", end="")
    for _ in solver_names:
        print(f"  {'----------':>10s}", end="")
    print(f"  {'------':>6s}  {'--------':>8s}")

    avg_times = {name: statistics.mean(custom_accum[name]) for name in solver_names}
    best_avg = min(avg_times.values())
    v2_avg = avg_times['v2']

    print(f"  {'** custom avg **':<25s}", end="")
    for name in solver_names:
        t = avg_times[name]
        marker = " *" if t == best_avg else "  "
        print(f"  {t:8.1f}{marker}", end="")
    speedup_avg = v2_avg / best_avg if best_avg > 0 else float('inf')
    print(f"  {'':>6s}  {speedup_avg:>7.0f}x")

    print()
    print("  (* = fastest;  vs v2 = speedup of fastest over v2)")
    print("  custom avg = mean of all non-default targets")
    print()


# ── Cold-start benchmark ─────────────────────────────────────────────────────

def run_cold_bench(quick: bool = False):
    n_runs = 7 if quick else 15

    # Use a custom target for cold-start (not the default)
    cold_target = {'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}
    cold_target_json = json.dumps(cold_target)

    print(f"{'=' * 96}")
    print(f"  Cold-start benchmark  (import + first solve with custom target)")
    print(f"  target = {cold_target}")
    print(f"  median of {n_runs} subprocess runs")
    print(f"{'=' * 96}")
    print()

    cases = [
        ('v2',    'import solve_v2',    f'solve_v2.solve({cold_target_json})'),
        ('v3',    'import solve_v3',    f'solve_v3.solve({cold_target_json})'),
        ('main',  'import main',        f'main.solve({cold_target_json})'),
        ('v4',    'import solve_v4',    f'solve_v4.solve({cold_target_json})'),
        ('v5',    'import solve_v5',    f'solve_v5.solve({cold_target_json})'),
        ('v6',    'import solve_v6',    f'solve_v6.solve({cold_target_json})'),
        ('fusion','import solve_fusion',f'solve_fusion.solve({cold_target_json})'),
        ('rapid', 'import solve_rapid', f'solve_rapid.solve({cold_target_json})'),
        ('ultra', 'import solve_ultra', f'solve_ultra.solve({cold_target_json})'),
        ('tiny',  'import solve_tiny',  f'solve_tiny.solve({cold_target_json})'),
        ('final', 'import solve_final', f'solve_final.solve({cold_target_json})'),
    ]

    import os
    cwd = os.path.dirname(os.path.abspath(__file__))
    python = sys.executable
    if not os.path.exists(python):
        python = "python"

    for label, imp, call in cases:
        times_import = []
        times_first  = []
        times_total  = []
        for _ in range(n_runs):
            code = (
                "import time,sys\n"
                r"sys.path.insert(0,r'D:\exp\PicatEuler\others\HideAndSeek')" "\n"
                "t0=time.perf_counter()\n"
                f"{imp}\n"
                "t1=time.perf_counter()\n"
                f"{call}\n"
                "t2=time.perf_counter()\n"
                "print(t1-t0, t2-t1)\n"
            )
            r = subprocess.run(
                [python, "-c", code],
                capture_output=True, text=True, cwd=cwd
            )
            if r.stdout.strip():
                vals = r.stdout.strip().split()
                t_imp = float(vals[0]) * 1000
                t_1st = float(vals[1]) * 1000
                times_import.append(t_imp)
                times_first.append(t_1st)
                times_total.append(t_imp + t_1st)

        if times_total:
            print(f"  {label:6s}:  import {statistics.median(times_import):6.2f} ms"
                  f"  +  first_solve {statistics.median(times_first):7.2f} ms"
                  f"  =  total {statistics.median(times_total):7.2f} ms")
        else:
            print(f"  {label:6s}:  ERROR")

    print()


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    quick = '--quick' in sys.argv

    run_hot_bench(quick)
    run_cold_bench(quick)
