#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (final)

Synthesis of main.py's pair-precomputation with v4's bitmask/pre-extracted-list
optimizations.

Key idea: precompute all (bm_a, bm_b) pairs and their combined prime-product
for each (shape_a, shape_b, quadrant_a, quadrant_b) at module init time.
At solve-time, the search drops from 4 nested loops to 2:

  for each of 24 orders:
    for (p01, bm0_list, bm1_list) in Q01_pairs[order]:   ← precomputed
      if target % p01: continue
      r1 = target // p01
      for (p2, bms2) in Q2_items[order]:
        if r1 % p2: continue
        bms3 = Q3_dict[order].get(r1 // p2)
        if bms3: emit combos

This turns a 4-deep loop into 2-deep, reducing Python interpreter overhead.
All precomputation is target-independent.

Board layout:
  Q0 (top-left)  | Q1 (top-right)
  Q2 (bot-left)  | Q3 (bot-right)
"""

from __future__ import annotations
from collections import Counter, defaultdict
from itertools import permutations

# ── Animal encoding ──────────────────────────────────────────────────────────

Empty    = 1
Elephant = 2
Lion     = 3
Zebra    = 5
Gazelle  = 7
Rhino    = 11

SYM = {Empty: '·', Elephant: 'E', Lion: 'L',
       Zebra: 'Z', Gazelle: 'G', Rhino: 'R'}

# ── Board ────────────────────────────────────────────────────────────────────

board = [
    Elephant, Empty,    Lion,       # Q0 row 0
    Zebra,    Gazelle,  Zebra,      # Q0 row 1
    Rhino,    Lion,     Elephant,   # Q0 row 2
    Gazelle,  Empty,    Lion,       # Q1 row 0
    Empty,    Zebra,    Elephant,   # Q1 row 1
    Lion,     Rhino,    Gazelle,    # Q1 row 2
    Rhino,    Elephant, Zebra,      # Q2 row 0
    Gazelle,  Empty,    Gazelle,    # Q2 row 1
    Lion,     Empty,    Rhino,      # Q2 row 2
    Empty,    Empty,    Empty,      # Q3 row 0
    Empty,    Rhino,    Lion,       # Q3 row 1
    Gazelle,  Elephant, Zebra,      # Q3 row 2
]

board_q = [board[q * 9:(q + 1) * 9] for q in range(4)]

# ── Bitmask orientations ─────────────────────────────────────────────────────

def _rotate_bm(bm: int) -> int:
    b = [(bm >> i) & 1 for i in range(9)]
    return (b[6]      | b[3] << 1 | b[0] << 2 |
            b[7] << 3 | b[4] << 4 | b[1] << 5 |
            b[8] << 6 | b[5] << 7 | b[2] << 8)

def _flip_bm(bm: int) -> int:
    b = [(bm >> i) & 1 for i in range(9)]
    return (b[2]      | b[1] << 1 | b[0] << 2 |
            b[5] << 3 | b[4] << 4 | b[3] << 5 |
            b[8] << 6 | b[7] << 7 | b[6] << 8)

def _to_bm(mask_list: list) -> int:
    return sum(b << i for i, b in enumerate(mask_list))

def _orientations_bm(base: list, allow_flip: bool = True) -> list:
    starts = [_to_bm(base)]
    if allow_flip:
        starts.append(_flip_bm(starts[0]))
    seen: set = set()
    out = []
    for s in starts:
        bm = s
        for _ in range(4):
            if bm not in seen:
                seen.add(bm); out.append(bm)
            bm = _rotate_bm(bm)
    return out

# ── Base shapes ───────────────────────────────────────────────────────────────

BASE_MASKS = [
    [0, 0, 1,  1, 0, 0,  1, 0, 0],   # Shape 1 — 8 orientations
    [0, 0, 0,  1, 0, 1,  0, 0, 0],   # Shape 2 — 2 orientations
    [0, 1, 0,  0, 1, 0,  0, 0, 0],   # Shape 3 — 4 orientations
    [0, 0, 1,  0, 0, 0,  0, 1, 0],   # Shape 4 — 8 orientations
]

# ── Prime-product helper ──────────────────────────────────────────────────────

def _bm_product(bm: int, cells: list) -> int:
    r = 1
    for i in range(9):
        if (bm >> i) & 1:
            r *= cells[i]
    return r

DEFAULT_TARGET = Elephant**3 * Lion**1 * Zebra**1 * Gazelle**2 * Rhino**1

_ANIMAL_BY_CHAR = {'E': Elephant, 'L': Lion, 'Z': Zebra, 'G': Gazelle, 'R': Rhino}

def _target_from_dict(d: dict) -> int:
    """Convert {'E': 3, 'L': 1, ...} → prime-product integer."""
    r = 1
    for ch, cnt in d.items():
        r *= _ANIMAL_BY_CHAR[ch] ** cnt
    return r

# ── Module-level precomputation (strictly target-independent) ─────────────────

def _build_tables():
    """Build per-(shape,quadrant) tables AND per-(shape_pair, quad_pair) Q01 tables."""
    # Per-(shape, quadrant) tables
    pq_items: dict = {}   # (s, q) → list of (product, [bitmask, ...])
    pq_dict:  dict = {}   # (s, q) → {product: [bitmask, ...]}
    for s, base in enumerate(BASE_MASKS):
        bms = _orientations_bm(base, allow_flip=True)
        for q in range(4):
            d: dict = defaultdict(list)
            for bm in bms:
                d[_bm_product(bm, board_q[q])].append(bm)
            pq_dict[(s, q)]  = dict(d)
            pq_items[(s, q)] = list(d.items())

    # Q01 pair tables: for each (s0, s1) assigned to (Q0, Q1),
    # precompute all (p01, [(b0, b1), ...]) entries.
    # Group by combined product p01 = p0 * p1.
    q01_pairs: dict = {}   # (s0, s1) → list of (p01, [(b0, b1), ...])
    for s0 in range(4):
        for s1 in range(4):
            if s0 == s1:
                continue
            pairs_by_p01: dict = defaultdict(list)
            for p0, bms0 in pq_items[(s0, 0)]:
                for p1, bms1 in pq_items[(s1, 1)]:
                    p01 = p0 * p1
                    for b0 in bms0:
                        for b1 in bms1:
                            pairs_by_p01[p01].append((b0, b1))
            q01_pairs[(s0, s1)] = list(pairs_by_p01.items())

    return pq_items, pq_dict, q01_pairs


_PQ_ITEMS, _PQ_DICT, _Q01_PAIRS = _build_tables()

# Pre-pack all 24 permutations (target-independent).
_ALL_ORDERS = [
    (order,
     _Q01_PAIRS.get((order[0], order[1]), []),  # Q01 pair list
     _PQ_ITEMS[(order[2], 2)],                  # Q2 iteration list
     _PQ_DICT [(order[3], 3)])                  # Q3 dict
    for order in permutations(range(4))
]

# ── Solver ────────────────────────────────────────────────────────────────────

def solve(target: int | dict | None = None) -> list:
    """Return list of (order, (bm0, bm1, bm2, bm3)) satisfying *target*.

    Args:
        target: prime-product int, dict like {'E':3,...}, or None for default.

    Algorithm: 2-deep search with precomputed Q01 pairs.
    Module-level precomputation enumerates all (p0*p1) → [(bms0, bms1)]
    for each (shape0, shape1) pair, target-independently.
    At solve-time, the outer loop iterates Q01 pairs, the inner loop
    iterates Q2, and Q3 is O(1) dict lookup.
    """
    if target is None:
        tgt = DEFAULT_TARGET
    elif isinstance(target, dict):
        tgt = _target_from_dict(target)
    else:
        tgt = target

    seen: set     = set()
    solutions: list = []

    for (order, q01_list, items2, d3) in _ALL_ORDERS:
        d3_get = d3.get
        for p01, bm01_pairs in q01_list:
            if tgt % p01:
                continue
            r01 = tgt // p01
            for p2, bms2 in items2:
                if r01 % p2:
                    continue
                bms3 = d3_get(r01 // p2)
                if bms3 is None:
                    continue
                for b0, b1 in bm01_pairs:
                    for b2 in bms2:
                        for b3 in bms3:
                            key = b0 | (b1 << 9) | (b2 << 18) | (b3 << 27)
                            if key not in seen:
                                seen.add(key)
                                solutions.append((order, (b0, b1, b2, b3)))
    return solutions

# ── Pretty-print ──────────────────────────────────────────────────────────────

def _mask_row(bm: int, row: int) -> str:
    return ''.join('██' if not ((bm >> (row * 3 + c)) & 1) else '  '
                   for c in range(3))

def _visible_row(bm: int, cells9: list, row: int) -> str:
    parts = []
    for c in range(3):
        idx = row * 3 + c
        if (bm >> idx) & 1:
            parts.append(f' {SYM[cells9[idx]]} ')
        else:
            parts.append('███')
    return ''.join(parts)

def print_solution(n: int, order: tuple, masks: tuple):
    bm0, bm1, bm2, bm3 = masks
    bms = [bm0, bm1, bm2, bm3]
    q_cells = [board_q[q] for q in range(4)]

    shape_at = ['?'] * 4
    for piece, quad in enumerate(order):
        shape_at[quad] = piece + 1

    print(f"\n{'=' * 50}")
    print(f"  Solution #{n}")
    print(f"{'=' * 50}")
    print(f"  Placement: Q0->Shape{shape_at[0]}  Q1->Shape{shape_at[1]}"
          f"  Q2->Shape{shape_at[2]}  Q3->Shape{shape_at[3]}")

    print("\n  +---------+---------+")
    for r in range(3):
        print('  |' + _visible_row(bms[0], q_cells[0], r) +
              '|'   + _visible_row(bms[1], q_cells[1], r) + '|')
    print("  +---------+---------+")
    for r in range(3):
        print('  |' + _visible_row(bms[2], q_cells[2], r) +
              '|'   + _visible_row(bms[3], q_cells[3], r) + '|')
    print("  +---------+---------+")

    QUAD_NAME = ['Top-Left', 'Top-Right', 'Bot-Left', 'Bot-Right']
    print()
    for q in range(4):
        print(f"  {QUAD_NAME[q]} (Shape {shape_at[q]})   mask -> revealed")
        for r in range(3):
            print(f"    {_mask_row(bms[q], r)}  ->  "
                  f"{_visible_row(bms[q], q_cells[q], r)}")
        print()

    visible = []
    for q in range(4):
        for i in range(9):
            if (bms[q] >> i) & 1:
                visible.append(SYM[board_q[q][i]])
    cnt = Counter(visible)
    print("  Visible:", "  ".join(f"{k}x{v}" for k, v in sorted(cnt.items())))

# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import time

    print('[Hide and Seek] Final Solver')
    print('=' * 60)
    print('Q01-pair precomputation + v4 bitmask; no target in module init.\n')

    counts = [len(_orientations_bm(b, True)) for b in BASE_MASKS]
    print(f'Orientations per shape: {counts}')
    print(f'Preloaded perm tuples:  {len(_ALL_ORDERS)} (all 24, target-independent)')
    print()

    N = 20000
    for label, tgt in [('default target', None),
                        ('custom  target', {'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1})]:
        for _ in range(500): solve(tgt)
        t0 = time.perf_counter()
        for _ in range(N): solve(tgt)
        elapsed = (time.perf_counter() - t0) / N * 1e6
        r = solve(tgt)
        print(f'Hot path [{label}]: {elapsed:.1f} us/call  ({len(r)} solutions)')

    print()
    for tgt, expect in [
        (None, 13),
        ({'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}, 23),
        ({'E': 3, 'G': 3, 'R': 1}, 5),
    ]:
        s = solve(tgt)
        ok = 'OK' if len(s) == expect else 'FAIL'
        print(f'  target={tgt} -> {len(s)} solutions (expect {expect}) [{ok}]')

    print()
    print('--- Default target solutions ---')
    sols = solve()
    for i, (order, masks) in enumerate(sols):
        print_solution(i + 1, order, masks)
