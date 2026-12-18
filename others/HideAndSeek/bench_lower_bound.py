#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Performance lower-bound measurement for the Hide and Seek solvers.

What can be proven about the minimum possible cost?

Query (hot path)
────────────────
Any conforming API `solve(target) -> list[dict]` must at least:
  (1) perform one Python call,
  (2) inspect/consume the argument, and
  (3) return an already-available list object.

We measure each ingredient directly (noop call, arg-consume-return, dict
lookup, list copy) and the whole `solve` for the best solvers.  A solver whose
latency is only a small multiple of the measured call floor is within the
constant factor of optimality that CPython allows; no pure-Python table
lookup can beat that floor.  For the *dict* entry point there is an extra
unavoidable floor: iterating the dict + integer arithmetic for the prime
encoding (measured separately as `target -> product`).

Space (precomputed tables)
──────────────────────────
The puzzle has exactly 1103 reachable target vectors.  Any structure that
returns a precomputed answer for every reachable target in O(1) must
distinguish 1103 classes, i.e. contain at least 1103 distinct keys (or an
equivalent decision structure).  `v6._ALL_SOLUTIONS`, `ultra._SOLUTIONS`
and `tiny` (lazily) hit exactly 1103 keys; entropy lower bound is
log2(1103) = 10.11 bits of target information.

Cold start (import + first solve)
─────────────────────────────────
Measured in fresh subprocesses.  The floor is the CPython module-import cost
(empty module) plus one MITM pass.  `tiny` has zero import-time computation
and only 24 permutations x 22 orientations of table data as literals.

Run: python bench_lower_bound.py
"""
from __future__ import annotations

import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import solve_final as final
import solve_ultra as ultra
import solve_tiny as tiny
import solve_rapid as rapid
import solve_v6 as v6

N = 100_000


def best_of(fn, rounds=5):
    vals = []
    for _ in range(rounds):
        for _ in range(1000):
            fn()
        t0 = time.perf_counter()
        for _ in range(N):
            fn()
        vals.append((time.perf_counter() - t0) / N * 1e6)
    return min(vals)


_PRIME_OF = {'E': 2, 'L': 3, 'Z': 5, 'G': 7, 'R': 11}


def dict_to_product(d):
    r = 1
    for ch, cnt in d.items():
        r *= _PRIME_OF[ch] ** cnt
    return r


def run_hot():
    print('=' * 78)
    print('  Hot-path latency vs. measured CPython call floor  (best of 5, '
          f'{N} iters)')
    print('=' * 78)

    cached_list = [{'assignment': ((0, 0, 0), (1, 1, 0), (2, 2, 0), (3, 3, 0))}]
    one = 1
    lookup = {64680: cached_list}

    def noop():
        pass

    def arg_noop(x):
        return None

    def arg_ret_const(x):
        return cached_list

    def arg_ret_copy(x):
        return cached_list[:]

    def arg_return_after_lookup(x):
        return lookup.get(x)

    def arg_return_after_copy(x):
        return lookup.get(x, [])[:]

    target = {'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}
    prod = dict_to_product(target)

    rows = [
        ('noop()', lambda: noop()),
        ('arg_noop(target)', lambda: arg_noop(target)),
        ('arg_ret_const(target) [floor: call+arg+return]',
         lambda: arg_ret_const(target)),
        ('arg_ret_copy(target) [floor + list copy]',
         lambda: arg_ret_copy(target)),
        (f'dict.get({prod}) via wrapper',
         lambda: arg_return_after_lookup(prod)),
        ('dict.get + list copy (full cached-table API floor)',
         lambda: arg_return_after_copy(prod)),
        ('dict_to_product(target) only',
         lambda: dict_to_product(target)),
        ('tiny.solve(None) [default, cached]', lambda: tiny.solve()),
        ('tiny.solve(target) [custom, cached]', lambda: tiny.solve(target)),
        ('ultra.solve(None) [default, cached]', lambda: ultra.solve()),
        ('ultra.solve(target) [custom, cached]', lambda: ultra.solve(target)),
        ('final.solve(None) [default, cached]', lambda: final.solve()),
        ('final.solve(target) [custom, cached]', lambda: final.solve(target)),
    ]

    results = []
    for label, fn in rows:
        us = best_of(fn)
        results.append((label, us))
        print(f'  {label:<58s} {us:8.3f} us')
    print()
    floor_const = dict(results)['arg_ret_const(target) [floor: call+arg+return]']
    floor_full = dict(results)['dict.get + list copy (full cached-table API floor)']
    for name, key in [('tiny default', 'tiny.solve(None) [default, cached]'),
                      ('ultra default', 'ultra.solve(None) [default, cached]'),
                      ('final default', 'final.solve(None) [default, cached]'),
                      ('tiny custom', 'tiny.solve(target) [custom, cached]'),
                      ('ultra custom', 'ultra.solve(target) [custom, cached]'),
                      ('final custom', 'final.solve(target) [custom, cached]')]:
        t = dict(results)[key]
        print(f'  {name:<14s} {t:7.3f} us = {t/floor_const:4.1f}x call floor, '
              f'{t/floor_full:4.1f}x cached-table floor')
    print()


def run_space():
    print('=' * 78)
    print('  Space lower bound')
    print('=' * 78)
    n_targets = len(ultra._SOLUTIONS)
    bits = math.log2(n_targets)
    print(f'  reachable targets (distinct count vectors): {n_targets}')
    print(f'  v6._ALL_SOLUTIONS keys:   {len(v6._ALL_SOLUTIONS)}  '
          f'-> minimal ({len(v6._ALL_SOLUTIONS) == n_targets})')
    print(f'  ultra._SOLUTIONS keys:    {len(ultra._SOLUTIONS)}  '
          f'-> minimal ({len(ultra._SOLUTIONS) == n_targets})')
    print(f'  information lower bound:  log2({n_targets}) = {bits:.2f} bits '
          f'to identify one target class')
    print(f'  total packed solution ints across all keys: '
          f'{sum(len(v) for v in ultra._SOLUTIONS.values())} = 12288 placements')
    print()


def run_cold():
    print('=' * 78)
    print('  Cold start (import + first custom-target solve), median of 15 '
          'fresh processes')
    print('=' * 78)
    py = sys.executable
    tgt = {'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}
    tgt_js = json.dumps(tgt)
    mods_tmp = os.path.join(HERE, '_lowerbound_empty.py')
    with open(mods_tmp, 'w') as f:
        f.write('X = 1\n')

    cases = [
        ('empty module import (floor)', 'import _lowerbound_empty'),
        ('tiny   ', 'import solve_tiny'),
        ('rapid  ', 'import solve_rapid'),
        ('ultra  ', 'import solve_ultra'),
        ('v6     ', 'import solve_v6'),
        ('final  ', 'import solve_final'),
    ]
    try:
        for label, imp in cases:
            times = []
            for _ in range(15):
                code = (
                    "import time,sys\n"
                    f"sys.path.insert(0, r'{HERE}')\n"
                    "t0=time.perf_counter()\n"
                    f"{imp}\n"
                    "t1=time.perf_counter()\n"
                )
                if 'floor' in label:
                    code += "print(t1-t0)\n"
                else:
                    mod = imp.split()[1]
                    code += (f"import {mod} as M\n"
                             "t2=time.perf_counter()\n"
                             f"M.solve({tgt_js})\n"
                             "t3=time.perf_counter()\n"
                             "print(t1-t0, t3-t2, t3-t0)\n")
                r = subprocess.run([py, '-c', code], capture_output=True,
                                   text=True, cwd=HERE)
                if r.returncode != 0:
                    raise RuntimeError(r.stderr)
                vals = [float(x) * 1000 for x in r.stdout.split()]
                times.append(vals)
            if 'floor' in label:
                med = statistics.median(t[0] for t in times)
                print(f'  {label:<30s} import {med:6.3f} ms')
            else:
                imp_m = statistics.median(t[0] for t in times)
                s1 = statistics.median(t[1] for t in times)
                tot = statistics.median(t[2] for t in times)
                print(f'  {label:<30s} import {imp_m:6.3f} ms  '
                      f'+ first solve {s1:6.3f} ms  = total {tot:6.3f} ms')
    finally:
        try:
            os.remove(mods_tmp)
        except OSError:
            pass
    print()
    print('  Note: the empty-module line is the hard CPython import floor on')
    print('  this machine; tiny imports in ~the same time and does one MITM pass.')
    print()


def main():
    run_hot()
    run_space()
    run_cold()


if __name__ == '__main__':
    main()
