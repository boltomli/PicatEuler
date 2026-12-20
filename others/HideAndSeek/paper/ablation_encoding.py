#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Encoding ablation for the Hide-and-Seek instance (paper reproducibility script).

Compares four exact encodings of the same meet-in-the-middle (MITM) solver:
  * prime     : c -> 2^c0 3^c1 5^c2 7^c3 11^c4
                filter = divisibility, residual key = integer quotient
  * packed32  : c -> sum c_i * 32^i   (5-bit digits, no filter, residual = difference)
  * packed64s : c -> sum c_i * 64^i   (6-bit digits with one guard bit per field;
                SWAR componentwise <= filter, residual = difference)
  * tuple     : c -> (c0,...,c4)      (no filter, elementwise difference)

All methods share the same orientation/placement tables and the same dataflow.
Also measures target parsing, key bit-lengths, and filter selectivity.
"""
from __future__ import annotations

import itertools
import json
import math
import random
import statistics
import sys
import time
import timeit
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Load solve_final.py explicitly so that a compiled .pyd in the same directory
# cannot shadow the pure-Python source during the ablation.
import importlib.util

_spec = importlib.util.spec_from_file_location("_solve_final_pure", ROOT / "solve_final.py")
assert _spec is not None and _spec.loader is not None
sf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sf)
assert str(sf.__file__).endswith("solve_final.py"), sf.__file__

import solve_ultra as ultra

PRIMES = (2, 3, 5, 7, 11)
LETTERS = "ELZGR"
M = len(PRIMES)
PRIME_TO_IDX = {2: 0, 3: 1, 5: 2, 7: 3, 11: 4, 1: -1}
CHAR_TO_IDX = {ch: i for i, ch in enumerate(LETTERS)}
BASE32_BITS = 5
BASE32 = 1 << BASE32_BITS
BASE64_BITS = 6
BASE64 = 1 << BASE64_BITS
GUARD = sum(1 << (BASE64_BITS * i + 5) for i in range(M))

# ---------------------------------------------------------------- shared tables

# COUNTS[si][oi][qi] -> 5-tuple of visible counts in quadrant qi
COUNTS = []
for si in range(4):
    per_shape = []
    for mask in sf._ORIS[si]:
        per_quad = []
        for qi in range(4):
            cnt = [0] * M
            for p in range(9):
                if mask & (1 << (8 - p)):
                    idx = PRIME_TO_IDX[sf.QUADS[qi][p]]
                    if idx >= 0:
                        cnt[idx] += 1
            per_quad.append(tuple(cnt))
        per_shape.append(per_quad)
    COUNTS.append(per_shape)

# Sanity: reproduced quadrant products match solve_final's cell values.
for si in range(4):
    for oi, mask in enumerate(sf._ORIS[si]):
        for qi in range(4):
            prod = 1
            for p in range(9):
                if mask & (1 << (8 - p)):
                    prod *= sf.QUADS[qi][p]
            cnt = COUNTS[si][oi][qi]
            assert prod == math.prod(PRIMES[i] ** cnt[i] for i in range(M))


def pack(counts, bits):
    v = 0
    for i, c in enumerate(counts):
        v |= c << (bits * i)
    return v


def add_t(a, b):
    return tuple(x + y for x, y in zip(a, b))


QPRIME = [[[math.prod(PRIMES[i] ** COUNTS[si][oi][qi][i] for i in range(M))
            for qi in range(4)]
           for oi in range(len(sf._ORIS[si]))] for si in range(4)]
QP32 = [[[pack(COUNTS[si][oi][qi], BASE32_BITS) for qi in range(4)]
         for oi in range(len(sf._ORIS[si]))] for si in range(4)]
QP64 = [[[pack(COUNTS[si][oi][qi], BASE64_BITS) for qi in range(4)]
         for oi in range(len(sf._ORIS[si]))] for si in range(4)]

# Nested right-half tables: key -> [(part_a, oa, [(part_ab, ob), ...]), ...]
P_Q23, K32_Q23, K64_Q23, T_Q23 = {}, {}, {}, {}
# Flat left-half tables: key -> [(part_ab, oa, ob), ...]
P_Q01, K32_Q01, K64_Q01, T_Q01 = {}, {}, {}, {}

for sa in range(4):
    for sb in range(4):
        if sa == sb:
            continue
        p23g, k23g, s23g, t23g = [], [], [], []
        p01, k01, s01, t01 = [], [], [], []
        for oa in range(len(sf._ORIS[sa])):
            q0a, q2a = QPRIME[sa][oa][0], QPRIME[sa][oa][2]
            k0a, k2a = QP32[sa][oa][0], QP32[sa][oa][2]
            s0a, s2a = QP64[sa][oa][0], QP64[sa][oa][2]
            t0a, t2a = COUNTS[sa][oa][0], COUNTS[sa][oa][2]
            p2inner, k2inner, s2inner, t2inner = [], [], [], []
            for ob in range(len(sf._ORIS[sb])):
                q1b, q3b = QPRIME[sb][ob][1], QPRIME[sb][ob][3]
                k1b, k3b = QP32[sb][ob][1], QP32[sb][ob][3]
                s1b, s3b = QP64[sb][ob][1], QP64[sb][ob][3]
                t1b, t3b = COUNTS[sb][ob][1], COUNTS[sb][ob][3]
                p23 = q2a * q3b
                p01v = q0a * q1b
                k23v, k01v = k2a + k3b, k0a + k1b
                s23v, s01v = s2a + s3b, s0a + s1b
                t23v, t01v = add_t(t2a, t3b), add_t(t0a, t1b)
                p23g_entry = (p23, ob); p2inner.append(p23g_entry)
                k23g_entry = (k23v, ob); k2inner.append(k23g_entry)
                s23g_entry = (s23v, ob); s2inner.append(s23g_entry)
                t23g_entry = (t23v, ob); t2inner.append(t23g_entry)
                p01.append((p01v, oa, ob))
                k01.append((k01v, oa, ob))
                s01.append((s01v, oa, ob))
                t01.append((t01v, oa, ob))
            p23g.append((q2a, oa, p2inner))
            k23g.append((k2a, oa, k2inner))
            s23g.append((s2a, oa, s2inner))
            t23g.append((t2a, oa, t2inner))
        P_Q23[(sa, sb)], K32_Q23[(sa, sb)] = p23g, k23g
        K64_Q23[(sa, sb)], T_Q23[(sa, sb)] = s23g, t23g
        P_Q01[(sa, sb)], K32_Q01[(sa, sb)] = p01, k01
        K64_Q01[(sa, sb)], T_Q01[(sa, sb)] = s01, t01

PERMS = list(itertools.permutations(range(4)))
ORIS = sf._ORIS


def _emit(seen, solutions, s0, s1, s2, s3, oa, ob, o2, o3):
    key = (ORIS[s0][oa] | (ORIS[s1][ob] << 9) | (ORIS[s2][o2] << 18)
           | (ORIS[s3][o3] << 27))
    if key not in seen:
        seen.add(key)
        solutions.append({"assignment": [(s0, 0, oa), (s1, 1, ob),
                                         (s2, 2, o2), (s3, 3, o3)]})


def solve_prime(tgt: int):
    """solve_final's MITM without result/Phase-1 caches."""
    if tgt < 1:
        return []
    h23 = {}
    for key, groups in P_Q23.items():
        tbl = {}
        for prod_a, oa, inner in groups:
            if tgt % prod_a:
                continue
            for prod23, ob in inner:
                if tgt % prod23:
                    continue
                if prod23 in tbl:
                    tbl[prod23].append((oa, ob))
                else:
                    tbl[prod23] = [(oa, ob)]
        if tbl:
            h23[key] = tbl
    seen, solutions = set(), []
    for s0, s1, s2, s3 in PERMS:
        h2 = h23.get((s2, s3))
        if not h2:
            continue
        h2g = h2.get
        for prod01, oa, ob in P_Q01[(s0, s1)]:
            if tgt % prod01:
                continue
            ms = h2g(tgt // prod01)
            if ms is not None:
                for o2, o3 in ms:
                    _emit(seen, solutions, s0, s1, s2, s3, oa, ob, o2, o3)
    return solutions


def solve_packed32(tgt: int):
    """No filter: base 32 > 2*9 makes subtraction alias-free."""
    if tgt < 0:
        return []
    h23 = {}
    for key, groups in K32_Q23.items():
        tbl = {}
        for _ka, oa, inner in groups:
            for k23v, ob in inner:
                if k23v in tbl:
                    tbl[k23v].append((oa, ob))
                else:
                    tbl[k23v] = [(oa, ob)]
        h23[key] = tbl
    seen, solutions = set(), []
    for s0, s1, s2, s3 in PERMS:
        h2 = h23[(s2, s3)]
        h2g = h2.get
        for k01v, oa, ob in K32_Q01[(s0, s1)]:
            needed = tgt - k01v
            if needed < 0:
                continue
            ms = h2g(needed)
            if ms is not None:
                for o2, o3 in ms:
                    _emit(seen, solutions, s0, s1, s2, s3, oa, ob, o2, o3)
    return solutions


def solve_packed64_swar(tgt: int):
    """Packed base-64 MITM with SWAR componentwise-<= filter (no prime product)."""
    if tgt < 0:
        return []
    ts = tgt + GUARD
    guard = GUARD
    h23 = {}
    for key, groups in K64_Q23.items():
        tbl = {}
        for pa, oa, inner in groups:
            if ((ts - pa) & guard) != guard:
                continue
            for p23v, ob in inner:
                if ((ts - p23v) & guard) != guard:
                    continue
                if p23v in tbl:
                    tbl[p23v].append((oa, ob))
                else:
                    tbl[p23v] = [(oa, ob)]
        if tbl:
            h23[key] = tbl
    seen, solutions = set(), []
    for s0, s1, s2, s3 in PERMS:
        h2 = h23.get((s2, s3))
        if not h2:
            continue
        h2g = h2.get
        for p01, oa, ob in K64_Q01[(s0, s1)]:
            if ((ts - p01) & guard) != guard:
                continue
            ms = h2g(tgt - p01)
            if ms is not None:
                for o2, o3 in ms:
                    _emit(seen, solutions, s0, s1, s2, s3, oa, ob, o2, o3)
    return solutions


def solve_tuple(tgt):
    """No filter: tuple subtraction and dict join."""
    if any(x < 0 for x in tgt):
        return []
    h23 = {}
    for key, groups in T_Q23.items():
        tbl = {}
        for _pa, oa, inner in groups:
            for t23v, ob in inner:
                if t23v in tbl:
                    tbl[t23v].append((oa, ob))
                else:
                    tbl[t23v] = [(oa, ob)]
        h23[key] = tbl
    seen, solutions = set(), []
    for s0, s1, s2, s3 in PERMS:
        h2 = h23[(s2, s3)]
        h2g = h2.get
        for t01v, oa, ob in T_Q01[(s0, s1)]:
            need = tuple(tgt[i] - t01v[i] for i in range(M))
            if min(need) < 0:
                continue
            ms = h2g(need)
            if ms is not None:
                for o2, o3 in ms:
                    _emit(seen, solutions, s0, s1, s2, s3, oa, ob, o2, o3)
    return solutions


# ---------------------------------------------------------------- parsing and caches

_POW = {ch: tuple(PRIMES[i] ** c for c in range(10)) for i, ch in enumerate(LETTERS)}
_POW32 = {ch: tuple(c << (BASE32_BITS * i) for c in range(10)) for i, ch in enumerate(LETTERS)}
_POW64 = {ch: tuple(c << (BASE64_BITS * i) for c in range(10)) for i, ch in enumerate(LETTERS)}


def dict_to_product_pow(d):
    r = 1
    for ch, cnt in d.items():
        r *= PRIMES[CHAR_TO_IDX[ch]] ** cnt
    return r


def dict_to_product_lut(d):
    r = 1
    for ch, cnt in d.items():
        r *= _POW[ch][cnt]
    return r


def dict_to_packed32(d):
    r = 0
    for ch, cnt in d.items():
        r += _POW32[ch][cnt]
    return r


def dict_to_packed64(d):
    r = 0
    for ch, cnt in d.items():
        r += _POW64[ch][cnt]
    return r


def dict_to_tuple(d):
    t = [0] * M
    for ch, cnt in d.items():
        t[CHAR_TO_IDX[ch]] = cnt
    return tuple(t)


_DEFAULT_PACK32 = pack((3, 1, 1, 2, 1), BASE32_BITS)
_PACK_CACHE = {}


def solve_packed32_cached(target=None):
    if target is None:
        tgt = _DEFAULT_PACK32
    elif isinstance(target, dict):
        tgt = dict_to_packed32(target)
    else:
        tgt = target
    cached = _PACK_CACHE.get(tgt)
    if cached is not None:
        return list(cached)
    res = solve_packed32(tgt)
    _PACK_CACHE[tgt] = res
    return list(res)


# ---------------------------------------------------------------- targets + correctness

TARGETS_PRIME = sorted(ultra._SOLUTIONS.keys())
TARGETS_COUNTS = []
for T in TARGETS_PRIME:
    n, c = T, []
    for p in PRIMES:
        k = 0
        while n % p == 0:
            n //= p
            k += 1
        c.append(k)
    assert n == 1
    TARGETS_COUNTS.append(tuple(c))
TARGETS_P32 = [pack(c, BASE32_BITS) for c in TARGETS_COUNTS]
TARGETS_P64 = [pack(c, BASE64_BITS) for c in TARGETS_COUNTS]
assert len(set(TARGETS_P32)) == len(set(TARGETS_P64)) == len(TARGETS_PRIME) == 1103

key_of = lambda sol: tuple(sorted(sol["assignment"]))
for T, T32, T64, c in zip(TARGETS_PRIME, TARGETS_P32, TARGETS_P64, TARGETS_COUNTS):
    a = solve_prime(T)
    b = solve_packed32(T32)
    s = solve_packed64_swar(T64)
    ref = sf.solve(T)  # cached, but correctness is cross-checked against ultra count too
    assert len(ref) == len(ultra._SOLUTIONS[T])
    ka = {key_of(x) for x in a}
    assert ka == {key_of(x) for x in b} == {key_of(x) for x in s} == {key_of(x) for x in ref}, T
# tuple reference on a deterministic sample (slower; identical table dataflow)
SAMPLE_IDX = list(range(0, len(TARGETS_PRIME), 29))
for i in SAMPLE_IDX:
    a = solve_prime(TARGETS_PRIME[i])
    t = solve_tuple(TARGETS_COUNTS[i])
    assert {key_of(x) for x in a} == {key_of(x) for x in t}, TARGETS_PRIME[i]
print(f"correctness: prime == packed32 == packed64+SWAR on all {len(TARGETS_PRIME)} targets; "
      f"tuple checked on {len(SAMPLE_IDX)} sampled targets")

# ---------------------------------------------------------------- benchmarks

def best_time(fn, number, repeat=7):
    return min(timeit.repeat(fn, repeat=repeat, number=number)) / number * 1e6


def bench_parse():
    d = {"E": 2, "L": 2, "Z": 1, "G": 2, "R": 1}
    rows = [
        ("dict -> prime (p**c)", lambda: dict_to_product_pow(d)),
        ("dict -> prime (power LUT)", lambda: dict_to_product_lut(d)),
        ("dict -> packed32 LUT", lambda: dict_to_packed32(d)),
        ("dict -> packed64 LUT", lambda: dict_to_packed64(d)),
        ("dict -> 5-tuple", lambda: dict_to_tuple(d)),
    ]
    return {label: best_time(fn, 200_000) for label, fn in rows}


def bench_hot():
    d = {"E": 2, "L": 2, "Z": 1, "G": 2, "R": 1}
    for _ in range(100):
        sf.solve(None); sf.solve(d)
        solve_packed32_cached(None); solve_packed32_cached(d)
    cached_list = [{"assignment": ((0, 0, 0), (1, 1, 0), (2, 2, 0), (3, 3, 0))}]
    lookup = {123456: cached_list}

    def arg_ret_const(_x):
        return cached_list

    def arg_ret_copy(_x):
        return cached_list[:]

    def lookup_copy(x):
        return lookup.get(x, [])[:]

    rows = [
        ("noop()", lambda: None),
        ("arg_ret_const(dict) [call+arg+return]", lambda: arg_ret_const(d)),
        ("arg_ret_copy(dict) [call+arg+list copy]", lambda: arg_ret_copy(d)),
        ("dict.get+list copy [cached-table floor]", lambda: lookup_copy(123456)),
        ("final.solve(None), prime, cached", lambda: sf.solve(None)),
        ("final.solve(dict), prime, cached", lambda: sf.solve(d)),
        ("packed32.solve(None), cached", lambda: solve_packed32_cached(None)),
        ("packed32.solve(dict), cached", lambda: solve_packed32_cached(d)),
    ]
    return {label: best_time(fn, 100_000) for label, fn in rows}


def bench_uncached():
    specs = {
        "prime": (solve_prime, TARGETS_PRIME),
        "packed32": (solve_packed32, TARGETS_P32),
        "packed64_swar": (solve_packed64_swar, TARGETS_P64),
        "tuple": (solve_tuple, TARGETS_COUNTS),
    }
    per = {m: [float("inf")] * len(TARGETS_PRIME) for m in specs}
    rng = random.Random(20261218)
    for m, (fn, ts) in specs.items():
        for x in ts[:12]:
            fn(x)
    REPS = 5
    for _ in range(REPS):
        idxs = list(range(len(TARGETS_PRIME)))
        rng.shuffle(idxs)
        ord_m = list(specs)
        rng.shuffle(ord_m)
        for i in idxs:
            for m in ord_m:
                fn, ts = specs[m]
                t0 = time.perf_counter_ns()
                fn(ts[i])
                dt = (time.perf_counter_ns() - t0) / 1000.0
                if dt < per[m][i]:
                    per[m][i] = dt
    out = {}
    for m in specs:
        xs = sorted(per[m])
        out[m] = {
            "mean": statistics.mean(xs),
            "median": statistics.median(xs),
            "p10": xs[int(0.10 * len(xs))],
            "p90": xs[int(0.90 * len(xs))],
            "min": min(xs),
            "max": max(xs),
        }
    return out, per


def key_stats():
    def stats(vals):
        bits = [v.bit_length() for v in vals]
        return {"min": min(bits), "median": statistics.median(bits),
                "mean": statistics.mean(bits), "max": max(bits),
                "max_value": max(vals)}
    return {
        "prime": stats(TARGETS_PRIME),
        "packed32": stats(TARGETS_P32),
        "packed64": stats(TARGETS_P64),
        "entropy_bits": math.log2(len(TARGETS_PRIME)),
    }


def filter_stats():
    q23_flat, q01_flat = [], []
    for sa in range(4):
        for sb in range(4):
            if sa == sb:
                continue
            for oa in range(len(ORIS[sa])):
                for ob in range(len(ORIS[sb])):
                    q23_flat.append(math.prod(PRIMES[i] ** (COUNTS[sa][oa][2][i] + COUNTS[sb][ob][3][i]) for i in range(M)))
                    q01_flat.append(math.prod(PRIMES[i] ** (COUNTS[sa][oa][0][i] + COUNTS[sb][ob][1][i]) for i in range(M)))
    total = len(q23_flat)
    assert len(q01_flat) == total
    q23_pass, q01_pass = [], []
    for T in TARGETS_PRIME:
        q23_pass.append(sum(1 for x in q23_flat if T % x == 0))
        q01_pass.append(sum(1 for x in q01_flat if T % x == 0))
    default_T = sf.DEFAULT_TARGET
    return {
        "combos_per_half": total,
        "q23_mean_pass": statistics.mean(q23_pass),
        "q23_mean_pass_pct": statistics.mean(q23_pass) / total * 100,
        "q01_mean_pass": statistics.mean(q01_pass),
        "q01_mean_pass_pct": statistics.mean(q01_pass) / total * 100,
        "default_q23_pass": sum(1 for x in q23_flat if default_T % x == 0),
        "default_q01_pass": sum(1 for x in q01_flat if default_T % x == 0),
    }


if __name__ == "__main__":
    out = {"python": sys.version.split()[0], "platform": sys.platform}
    out["parse_us"] = bench_parse()
    print("parse:", json.dumps(out["parse_us"], indent=2))
    out["hot_us"] = bench_hot()
    print("hot:", json.dumps(out["hot_us"], indent=2))
    unc, per = bench_uncached()
    out["uncached_us"] = unc
    print("uncached:", json.dumps(unc, indent=2))
    for m in ("packed32", "packed64_swar", "tuple"):
        ratios = [per[m][i] / per["prime"][i] for i in range(len(TARGETS_PRIME))]
        out[f"paired_{m}_over_prime"] = {
            "median": statistics.median(ratios),
            "mean": statistics.mean(ratios),
            "p10": sorted(ratios)[int(0.1 * len(ratios))],
            "p90": sorted(ratios)[int(0.9 * len(ratios))],
        }
    print("paired ratios:", json.dumps({k: v for k, v in out.items() if k.startswith("paired_")}, indent=2))
    out["key_stats"] = key_stats()
    print("keys:", json.dumps(out["key_stats"], indent=2))
    out["filter_stats"] = filter_stats()
    print("filter:", json.dumps(out["filter_stats"], indent=2))
    (HERE / "ablation_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", HERE / "ablation_results.json")
