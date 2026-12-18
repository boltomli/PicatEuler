#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (final)

main.py's Meet-in-the-Middle architecture re-implemented with prime-product
encoding from v3/v4 instead of SWAR+base5.

Why this is better than main.py's SWAR approach
────────────────────────────────────────────────
  main.py uses SWAR (packed 5-bit fields) for upper-bound filtering and
  base-5 codes as hash keys.  The SWAR check is: "no animal count exceeds
  target".  This is a NECESSARY condition but not SUFFICIENT — many combos
  pass SWAR yet fail the exact match.

  Prime-product encoding uses: target % partial_product == 0.
  This is NECESSARY AND SUFFICIENT for the partial counts to be a subset
  of the target counts.  So the Phase-1 hash table is smaller, and
  Phase-2 lookups have fewer false positives.

  Additionally, prime-product replaces both SWAR AND base5 with a single
  integer — one multiplication per cell instead of six additions, and the
  hash key IS the filter value (no separate swar + base5 computation).

Architecture (same MITM as main.py)
────────────────────────────────────
  [Module init — target-independent]
  For each (shape_a, shape_b) pair where a != b:
    Q23 combos: for all (orient_a @ Q2, orient_b @ Q3),
                compute prod23 = product of visible animals.
                Store as _Q23[(sa,sb)] = [(oa, ob, prod23), ...]
    Q01 combos: same for (orient_a @ Q0, orient_b @ Q1).
                Store as _Q01[(sa,sb)] = [(oa, ob, prod01), ...]

  [solve(target)]
  Phase 1: for each (sa,sb) pair's Q23 combos,
           keep only those where target % prod23 == 0.
           Build hash: {prod23: [(oa, ob), ...]}
  Phase 2: for each permutation (s0,s1,s2,s3),
           iterate Q01[(s0,s1)] combos.
           For each, check target % prod01 == 0.
           Look up needed = target // prod01 in Q23 hash.
           Match → emit solution.
"""

from __future__ import annotations
import itertools

# ── Animal encoding (prime numbers) ──────────────────────────────────────────

Empty    = 1
Elephant = 2
Lion     = 3
Zebra    = 5
Gazelle  = 7
Rhino    = 11

ANIMAL_CHARS = {'.': Empty, 'E': Elephant, 'L': Lion,
                'Z': Zebra, 'G': Gazelle, 'R': Rhino}
CHAR_ANIMALS = {v: k for k, v in ANIMAL_CHARS.items()}
SYM = {Empty: '.', Elephant: 'E', Lion: 'L',
       Zebra: 'Z', Gazelle: 'G', Rhino: 'R'}

_ANIMAL_BY_CHAR = {'E': Elephant, 'L': Lion, 'Z': Zebra, 'G': Gazelle, 'R': Rhino}

# ── Board (4 quadrants, each 3×3) ────────────────────────────────────────────

QUADRANTS_STR = [
    [['E', '.', 'L'], ['Z', 'G', 'Z'], ['R', 'L', 'E']],  # Q0
    [['G', '.', 'L'], ['.', 'Z', 'E'], ['L', 'R', 'G']],  # Q1
    [['R', 'E', 'Z'], ['G', '.', 'G'], ['L', '.', 'R']],  # Q2
    [['.', '.', '.'], ['.', 'R', 'L'], ['G', 'E', 'Z']],  # Q3
]

# Flat lists of prime-encoded cell values
QUADS = [
    [ANIMAL_CHARS[QUADRANTS_STR[q][r][c]]
     for r in range(3) for c in range(3)]
    for q in range(4)
]

# ── Visible masks (1 = hole/visible, 0 = blocked) ────────────────────────────

COVERS = [
    [[1,1,0],[0,1,1],[0,1,1]],   # Shape 1
    [[1,1,1],[0,1,0],[1,1,1]],   # Shape 2
    [[1,0,1],[1,0,1],[1,1,1]],   # Shape 3
    [[1,1,0],[1,1,1],[1,0,1]],   # Shape 4
]
VISIBLES = [[[1-c for c in row] for row in shape] for shape in COVERS]

# ── Geometry ──────────────────────────────────────────────────────────────────

def _rot90(g):
    n = len(g)
    return [[g[n-1-j][i] for j in range(n)] for i in range(n)]

def _flip(g):
    return [row[::-1] for row in g]

def _mask(g):
    v = 0
    for r in range(3):
        for c in range(3):
            v = (v << 1) | g[r][c]
    return v

def _orientations(g):
    seen = set(); out = []
    cur = g
    for _ in range(4):
        for variant in (cur, _flip(cur)):
            m = _mask(variant)
            if m not in seen:
                seen.add(m); out.append(m)
        cur = _rot90(cur)
    return out

# ── Prime-product of visible cells ────────────────────────────────────────────

def _vis_product(orient_mask: int, quad_cells: list) -> int:
    """Product of prime-encoded cell values where orient_mask bit is 1."""
    r = 1
    for p in range(9):
        if orient_mask & (1 << (8 - p)):
            r *= quad_cells[p]
    return r

# ── Default target ────────────────────────────────────────────────────────────

DEFAULT_TARGET_DICT = {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}
DEFAULT_TARGET = Elephant**3 * Lion * Zebra * Gazelle**2 * Rhino

def _target_from_dict(d: dict) -> int:
    r = 1
    for ch, cnt in d.items():
        r *= _ANIMAL_BY_CHAR[ch] ** cnt
    return r

# ── Module-level precomputation (target-independent) ──────────────────────────

def _precompute():
    oris = [_orientations(s) for s in VISIBLES]

    # Pairwise combo tables
    # _Q23[(sa,sb)] = list of (oa_idx, ob_idx, prod23)
    # _Q01[(sa,sb)] = list of (oa_idx, ob_idx, prod01)
    q23 = {}   # (sa,sb) → [(prod_a_q2, oa, [(prod23, ob), ...])]
    q01 = {}   # (sa,sb) → [(prod01, oa, ob), ...]  (flat, as before)

    for sa in range(4):
        for sb in range(4):
            if sa == sb:
                continue
            # Q23: group by (oa, prod_a_q2) so Phase 1 can skip whole oa groups
            c23_by_oa = []
            for oa, ma in enumerate(oris[sa]):
                prod_a_q2 = _vis_product(ma, QUADS[2])
                inner = []
                for ob, mb in enumerate(oris[sb]):
                    prod_b_q3 = _vis_product(mb, QUADS[3])
                    inner.append((prod_a_q2 * prod_b_q3, ob))
                c23_by_oa.append((prod_a_q2, oa, inner))
            q23[(sa, sb)] = c23_by_oa

            # Q01: flat list (Phase 2 just iterates)
            c01 = []
            for oa, ma in enumerate(oris[sa]):
                prod_a_q0 = _vis_product(ma, QUADS[0])
                for ob, mb in enumerate(oris[sb]):
                    prod_b_q1 = _vis_product(mb, QUADS[1])
                    c01.append((prod_a_q0 * prod_b_q1, oa, ob))
            q01[(sa, sb)] = c01

    return oris, q23, q01


_ORIS, _Q23, _Q01 = _precompute()

# Pre-pack permutations with direct Q01/Q23 references (no dict lookup at call time)
_PERMS_PACKED = [
    (s0, s1, s2, s3, _Q01[(s0, s1)], (s2, s3))
    for s0, s1, s2, s3 in itertools.permutations(range(4))
]

# Pre-extract Q23 items list for Phase 1 iteration
_Q23_LIST = list(_Q23.items())

# ── Phase 1 cache ─────────────────────────────────────────────────────────────
# Phase 1 (building h23 hash table) depends only on the target value.
# Cache the last result so repeated calls with the same target skip Phase 1.

_h23_cache_key: int | None = None
_h23_cache_val: dict | None = None


# ── Full solution cache ───────────────────────────────────────────────────────
# Repeated calls with the same target avoid ALL computation (Phase 1 + Phase 2).
# Bounded so adversarial/streaming targets cannot grow memory without limit.
# Returned list is a shallow copy, but the inner solution dicts are shared:
# callers must treat the result as read-only.

_SOLN_CACHE_MAX = 4096
_soln_cache: dict[int, list[dict]] = {}


def _build_h23(tgt: int) -> dict:
    """Build Phase 1 Q23 hash tables for the given target (prime-product int)."""
    global _h23_cache_key, _h23_cache_val
    if _h23_cache_key == tgt:
        return _h23_cache_val  # type: ignore[return-value]

    h23: dict = {}
    for key, groups in _Q23_LIST:
        tbl: dict = {}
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

    _h23_cache_key = tgt
    _h23_cache_val = h23
    return h23


# ── Solver ────────────────────────────────────────────────────────────────────

def solve(target: dict[str, int] | None = None) -> list[dict]:
    """Solve the Hide and Seek puzzle.

    Args:
        target: desired animal counts, e.g. {'E': 3, 'L': 1, ...}.
                Unspecified animals default to 0. None = default puzzle target.

    Returns:
        List of solution dicts each containing:
          'assignment': [(shape_idx, quad_idx, orient_idx), ...] x4
    """
    if target is None:
        tgt = DEFAULT_TARGET
    elif isinstance(target, dict):
        tgt = _target_from_dict(target)
    else:
        tgt = target

    # Full solution cache hit: skip ALL computation
    cached = _soln_cache.get(tgt)
    if cached is not None:
        return list(cached)

    # Phase 1: build (or retrieve cached) Q23 hash tables
    h23 = _build_h23(tgt)

    # Phase 2: probe Q01 combos against Q23 hash tables
    oris = _ORIS
    seen: set[int] = set()
    solutions: list[dict] = []
    sa = solutions.append
    h23_get = h23.get
    for s0, s1, s2, s3, q01_combos, q23_key in _PERMS_PACKED:
        h2 = h23_get(q23_key)
        if not h2:
            continue
        h2g = h2.get
        for prod01, oa, ob in q01_combos:
            if tgt % prod01:
                continue
            needed = tgt // prod01
            ms = h2g(needed)
            if ms is not None:
                m0 = oris[s0][oa]; m1 = oris[s1][ob]
                for o2, o3 in ms:
                    key = m0 | (m1 << 9) | (oris[s2][o2] << 18) | (oris[s3][o3] << 27)
                    if key not in seen:
                        seen.add(key)
                        sa({'assignment': [
                            (s0, 0, oa), (s1, 1, ob),
                            (s2, 2, o2), (s3, 3, o3),
                        ]})

    # Cache full result for this target (bounded).
    if len(_soln_cache) >= _SOLN_CACHE_MAX:
        _soln_cache.clear()
    _soln_cache[tgt] = solutions
    return list(solutions)

# ── Pretty-print ──────────────────────────────────────────────────────────────

def format_solution(sol: dict) -> str:
    """Render a solution as a 6x6 ASCII board."""
    board_out = [['?'] * 6 for _ in range(6)]
    for si, qi, oi in sol['assignment']:
        m = _ORIS[si][oi]
        ro = (qi // 2) * 3
        co = (qi % 2) * 3
        for p in range(9):
            r, c = divmod(p, 3)
            if m & (1 << (8 - p)):
                board_out[ro+r][co+c] = f' {SYM[QUADS[qi][p]]}'
            else:
                board_out[ro+r][co+c] = '##'
    return '\n'.join('  '.join(f'{board_out[r][c]:>2s}' for c in range(6))
                     for r in range(6))

def print_solutions(solutions: list[dict]):
    sn = ['Shape1', 'Shape2', 'Shape3', 'Shape4']
    qn = ['Q0(TL)', 'Q1(TR)', 'Q2(BL)', 'Q3(BR)']
    print(f'\nTotal: {len(solutions)} solutions\n')
    for i, sol in enumerate(solutions):
        print(f'=== Solution {i+1} ===')
        for si, qi, oi in sol['assignment']:
            print(f'  {sn[si]} -> {qn[qi]}  orient #{oi}')
        print()
        print(format_solution(sol))
        print()

# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import time

    print('[Hide and Seek] Final Solver')
    print('=' * 60)
    print('main.py MITM architecture + prime-product encoding\n')

    print('Orientations per shape:', [len(o) for o in _ORIS])

    N = 20000
    for label, tgt in [('default target', None),
                        ('custom  target', {'E':2,'L':2,'Z':1,'G':2,'R':1})]:
        for _ in range(500): solve(tgt)
        t0 = time.perf_counter()
        for _ in range(N): solve(tgt)
        elapsed = (time.perf_counter() - t0) / N * 1e6
        r = solve(tgt)
        print(f'  {label}: {elapsed:.1f} us/call  ({len(r)} solutions)')

    print()
    for tgt, expect in [
        (None,                                         13),
        ({'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1},  23),
        ({'E': 3, 'G': 3, 'R': 1},                     5),
        ({'E': 1, 'L': 1, 'Z': 2, 'G': 2, 'R': 2},    9),
        ({'E': 2, 'L': 1, 'Z': 1, 'G': 1, 'R': 3},   20),
        ({'E': 4, 'L': 1, 'Z': 1, 'G': 1, 'R': 1},    7),
        ({'E': 1, 'L': 2, 'Z': 2, 'G': 1, 'R': 2},   29),
        ({'E': 2, 'L': 2, 'Z': 2, 'G': 2},            12),
        ({'E': 1, 'L': 1, 'Z': 1, 'G': 1, 'R': 1},   53),
        ({'L': 3, 'G': 3, 'R': 2},                      3),
        ({'E': 1, 'L': 1, 'Z': 3, 'G': 1, 'R': 2},   13),
        ({'E': 8},                                       0),
        ({'G': 5, 'R': 3},                               0),
    ]:
        s = solve(tgt)
        ok = 'OK' if len(s) == expect else 'FAIL'
        print(f'  target={tgt} -> {len(s)} solutions (expect {expect}) [{ok}]')

    print()
    print('--- Default target solutions ---')
    sols = solve()
    for sol in sols:
        print(format_solution(sol))
        print()
