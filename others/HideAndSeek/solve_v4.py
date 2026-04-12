#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (v4)

Improvements over v3:
  - Bitmask representation: each 3×3 orientation stored as a 9-bit integer
    (bit i = 1 → cell i open); rotate/flip done with integer bit-permutations,
    no list allocation per orientation.
  - Pre-extracted iteration lists: pq_table[(s,q)].items() is converted to a
    plain Python list once at module init, eliminating repeated dict-view
    creation inside the hot loop.
  - 4-bitmask dedup key: seen set stores a single 36-bit int
    (b0 | b1<<9 | b2<<18 | b3<<27) instead of a 36-element tuple, reducing
    hashing cost.
  - All 24 permutations pre-packaged at import time (target-independent).
  - Supports custom targets via solve(target=...) parameter.

Algorithm
─────────
  [Module init — runs once, target-independent]
  1. Compute all unique 9-bit bitmasks per shape (rotate + optional flip).
  2. For every (shape s, quadrant q) pair, build:
       PQ_ITEMS[(s,q)] = [(product_value, [bitmask, ...]), ...]  (list, not dict)
       PQ_DICT [(s,q)] = {product_value: [bitmask, ...]}        (dict, for O(1) Q3)
  3. Pre-pack all 24 permutations as (order, items0, items1, items2, dict3).

  [solve(target)]
  For each of 24 orders (sA→Q0, sB→Q1, sC→Q2, sD→Q3):
    Iterate p0 in PQ_ITEMS[(sA,0)]:
      if target % p0 ≠ 0 → skip
      r0 = target // p0
      Iterate p1 in PQ_ITEMS[(sB,1)]:
        if r0 % p1 ≠ 0 → skip
        r1 = r0 // p1
        Iterate p2 in PQ_ITEMS[(sC,2)]:
          if r1 % p2 ≠ 0 → skip
          bms3 = PQ_DICT[(sD,3)].get(r1 // p2)   ← O(1)
          if None → skip
          emit all (b0,b1,b2,b3) combos

Board layout (stored by quadrant, each quadrant is 3×3 row-major):
  Q0 (top-left)  | Q1 (top-right)
  ───────────────+───────────────
  Q2 (bot-left)  | Q3 (bot-right)

  E   L | G   L
  Z G Z |   Z E
  R L E | L R G
  ──────+──────
  R E Z |
  G   G |   R L
  L   R | G E Z
"""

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

# Board stored quadrant-by-quadrant (Q0, Q1, Q2, Q3), each 3×3 row-major
board = [
    Elephant, Empty,    Lion,     # Q0 row 0
    Zebra,    Gazelle,  Zebra,    # Q0 row 1
    Rhino,    Lion,     Elephant, # Q0 row 2
    Gazelle,  Empty,    Lion,     # Q1 row 0
    Empty,    Zebra,    Elephant, # Q1 row 1
    Lion,     Rhino,    Gazelle,  # Q1 row 2
    Rhino,    Elephant, Zebra,    # Q2 row 0
    Gazelle,  Empty,    Gazelle,  # Q2 row 1
    Lion,     Empty,    Rhino,    # Q2 row 2
    Empty,    Empty,    Empty,    # Q3 row 0
    Empty,    Rhino,    Lion,     # Q3 row 1
    Gazelle,  Elephant, Zebra,    # Q3 row 2
]

board_q = [board[q * 9:(q + 1) * 9] for q in range(4)]

# ── Bitmask orientation engine ───────────────────────────────────────────────
# Bit i (0-based, LSB = cell 0) = 1 → cell i is open (animal visible).
# Cell layout:  0 1 2
#               3 4 5
#               6 7 8

def _to_bitmask(mask_list: list) -> int:
    return sum(b << i for i, b in enumerate(mask_list))

def _rotate_bm(bm: int) -> int:
    """Rotate 9-bit bitmask 90° clockwise (same convention as v1–v3)."""
    b = [(bm >> i) & 1 for i in range(9)]
    return (b[6]     | b[3] << 1 | b[0] << 2 |
            b[7] << 3 | b[4] << 4 | b[1] << 5 |
            b[8] << 6 | b[5] << 7 | b[2] << 8)

def _flip_bm(bm: int) -> int:
    """Mirror 9-bit bitmask horizontally (columns 0 ↔ 2)."""
    b = [(bm >> i) & 1 for i in range(9)]
    return (b[2]     | b[1] << 1 | b[0] << 2 |
            b[5] << 3 | b[4] << 4 | b[3] << 5 |
            b[8] << 6 | b[7] << 7 | b[6] << 8)

def _bm_to_list(bm: int) -> list:
    return [(bm >> i) & 1 for i in range(9)]

def orientations_bm(base_list: list, allow_flip: bool = True) -> list:
    """Return all unique 9-bit bitmasks for the given base shape."""
    starts = [_to_bitmask(base_list)]
    if allow_flip:
        starts.append(_flip_bm(starts[0]))
    seen: set = set()
    result = []
    for s in starts:
        bm = s
        for _ in range(4):
            if bm not in seen:
                seen.add(bm)
                result.append(bm)
            bm = _rotate_bm(bm)
    return result

# Public helper for display / compatibility with v3
def orientations(base_list: list, allow_flip: bool = True) -> list:
    return [_bm_to_list(bm) for bm in orientations_bm(base_list, allow_flip)]

# ── Base shapes ───────────────────────────────────────────────────────────────
#   Shape 1        Shape 2        Shape 3        Shape 4
#   ██ ██ ·        ██ ██ ██       ██ ·  ██       ██ ██ ·
#   ·  ██ ██       ·  ██ ·        ██ ·  ██       ██ ██ ██
#   ·  ██ ██       ██ ██ ██       ██ ██ ██       ██ ·  ██

BASE_MASKS = [
    [0, 0, 1,  1, 0, 0,  1, 0, 0],   # Shape 1
    [0, 0, 0,  1, 0, 1,  0, 0, 0],   # Shape 2
    [0, 1, 0,  0, 1, 0,  0, 0, 0],   # Shape 3
    [0, 0, 1,  0, 0, 0,  0, 1, 0],   # Shape 4
]

# ── Product helper ────────────────────────────────────────────────────────────

_ANIMAL_SHIFT = {Elephant: 0, Lion: 8, Zebra: 16, Gazelle: 24, Rhino: 32}

def _bm_product(bm: int, q_cells: list) -> int:
    """Prime-product of visible cells (for compatibility with v3 pruning)."""
    r = 1
    for i in range(9):
        if (bm >> i) & 1:
            r *= q_cells[i]
    return r

# Default target
DEFAULT_TARGET = Elephant**3 * Lion**1 * Zebra**1 * Gazelle**2 * Rhino**1

_ANIMAL_BY_CHAR = {'E': Elephant, 'L': Lion, 'Z': Zebra, 'G': Gazelle, 'R': Rhino}

def _target_from_dict(d: dict) -> int:
    """Convert {'E': 3, 'L': 1, ...} → prime-product integer."""
    r = 1
    for ch, cnt in d.items():
        r *= _ANIMAL_BY_CHAR[ch] ** cnt
    return r

# ── Module-level precomputed tables ──────────────────────────────────────────

def _build_tables(allow_flip: bool):
    """Build PQ_ITEMS and PQ_DICT for all (shape, quadrant) pairs."""
    pq_items = {}   # (s,q) → list of (product, [bitmask,...])
    pq_dict  = {}   # (s,q) → dict  product → [bitmask,...]
    for s, base in enumerate(BASE_MASKS):
        bms = orientations_bm(base, allow_flip)
        for q in range(4):
            d: dict = defaultdict(list)
            for bm in bms:
                d[_bm_product(bm, board_q[q])].append(bm)
            pq_dict[(s, q)]  = dict(d)
            pq_items[(s, q)] = list(d.items())
    return pq_items, pq_dict

_PQ_ITEMS_NO_FLIP,   _PQ_DICT_NO_FLIP   = _build_tables(allow_flip=False)
_PQ_ITEMS_WITH_FLIP, _PQ_DICT_WITH_FLIP = _build_tables(allow_flip=True)

# Bitmask → orient_idx lookup for each shape (with-flip orientations)
_ALL_BMS = [orientations_bm(b, allow_flip=True) for b in BASE_MASKS]
_BM_INDEX: dict[tuple[int, int], int] = {}
for _s, _bms in enumerate(_ALL_BMS):
    for _idx, _bm in enumerate(_bms):
        _BM_INDEX[(_s, _bm)] = _idx


# Pre-pack all 24 permutations as (order, items0, items1, items2, dict3).
# Strictly target-independent: just references to the PQ tables.
_ALL_ORDERS_NO_FLIP = [
    (order,
     _PQ_ITEMS_NO_FLIP[(order[0], 0)], _PQ_ITEMS_NO_FLIP[(order[1], 1)],
     _PQ_ITEMS_NO_FLIP[(order[2], 2)], _PQ_DICT_NO_FLIP[(order[3], 3)])
    for order in permutations(range(4))
]
_ALL_ORDERS_WITH_FLIP = [
    (order,
     _PQ_ITEMS_WITH_FLIP[(order[0], 0)], _PQ_ITEMS_WITH_FLIP[(order[1], 1)],
     _PQ_ITEMS_WITH_FLIP[(order[2], 2)], _PQ_DICT_WITH_FLIP[(order[3], 3)])
    for order in permutations(range(4))
]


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

    all_orders = _ALL_ORDERS_WITH_FLIP

    seen      = set()
    solutions = []
    bm_idx    = _BM_INDEX

    for (order, items0, items1, items2, d3) in all_orders:
        s0, s1, s2, s3 = order
        for p0, bms0 in items0:
            if tgt % p0:
                continue
            r0 = tgt // p0
            for p1, bms1 in items1:
                if r0 % p1:
                    continue
                r1 = r0 // p1
                for p2, bms2 in items2:
                    if r1 % p2:
                        continue
                    bms3 = d3.get(r1 // p2)
                    if bms3 is None:
                        continue
                    for b0 in bms0:
                        for b1 in bms1:
                            for b2 in bms2:
                                for b3 in bms3:
                                    key = b0 | (b1 << 9) | (b2 << 18) | (b3 << 27)
                                    if key not in seen:
                                        seen.add(key)
                                        solutions.append({'assignment': [
                                            (s0, 0, bm_idx[(s0, b0)]),
                                            (s1, 1, bm_idx[(s1, b1)]),
                                            (s2, 2, bm_idx[(s2, b2)]),
                                            (s3, 3, bm_idx[(s3, b3)]),
                                        ]})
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

def print_solution(n: int, sol: dict):
    assignment = sol['assignment']
    bms = [0] * 4
    shape_at = ['?'] * 4
    for si, qi, oi in assignment:
        bms[qi] = _ALL_BMS[si][oi]
        shape_at[qi] = si + 1
    q_cells = [board_q[q] for q in range(4)]

    print(f"\n{'═' * 50}")
    print(f"  Solution #{n}")
    print(f"{'═' * 50}")
    print(f"  Placement: Q0→Shape{shape_at[0]}  Q1→Shape{shape_at[1]}"
          f"  Q2→Shape{shape_at[2]}  Q3→Shape{shape_at[3]}")

    print("\n  ┌─────────┬─────────┐")
    for r in range(3):
        row = ('  │' + _visible_row(bms[0], q_cells[0], r) +
               '│' + _visible_row(bms[1], q_cells[1], r) + '│')
        print(row)
    print("  ├─────────┼─────────┤")
    for r in range(3):
        row = ('  │' + _visible_row(bms[2], q_cells[2], r) +
               '│' + _visible_row(bms[3], q_cells[3], r) + '│')
        print(row)
    print("  └─────────┴─────────┘")

    QUAD_NAME = ['Top-Left', 'Top-Right', 'Bot-Left', 'Bot-Right']
    print()
    for q in range(4):
        print(f"  {QUAD_NAME[q]} (Shape {shape_at[q]})"
              f"   mask → revealed")
        for r in range(3):
            print(f"    {_mask_row(bms[q], r)}  →  "
                  f"{_visible_row(bms[q], q_cells[q], r)}")
        print()

    visible = []
    for q in range(4):
        for i in range(9):
            if (bms[q] >> i) & 1:
                visible.append(SYM[board_q[q][i]])
    cnt = Counter(visible)
    print("  Visible:", "  ".join(f"{k}×{v}" for k, v in sorted(cnt.items())))


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import time

    print(f"\n{'#' * 50}")
    print(f"# Rotate + flip")
    print(f"{'#' * 50}")

    counts = [len(orientations_bm(b, True)) for b in BASE_MASKS]
    print(f"Orientations per shape: {counts}")

    t0 = time.perf_counter()
    sols = solve()
    elapsed = (time.perf_counter() - t0) * 1000
    print(f"Unique solutions found: {len(sols)}  ({elapsed:.4f} ms)")

    for i, sol in enumerate(sols):
        print_solution(i + 1, sol)

    # Custom target tests
    print(f"\n{'#' * 50}")
    print("# Custom target tests")
    print(f"{'#' * 50}")
    for tgt, expect in [
        ({'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}, 13),
        ({'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}, 23),
        ({'E': 3, 'G': 3, 'R': 1},                    5),
        ({'E': 1, 'L': 1, 'Z': 2, 'G': 2, 'R': 2},   9),
        ({'E': 2, 'L': 1, 'Z': 1, 'G': 1, 'R': 3},  20),
        ({'E': 4, 'L': 1, 'Z': 1, 'G': 1, 'R': 1},   7),
        ({'E': 1, 'L': 2, 'Z': 2, 'G': 1, 'R': 2},  29),
        ({'E': 2, 'L': 2, 'Z': 2, 'G': 2},           12),
        ({'E': 1, 'L': 1, 'Z': 1, 'G': 1, 'R': 1},  53),
        ({'L': 3, 'G': 3, 'R': 2},                    3),
        ({'E': 1, 'L': 1, 'Z': 3, 'G': 1, 'R': 2},  13),
        ({'E': 8},                                     0),
        ({'G': 5, 'R': 3},                             0),
    ]:
        s = solve(target=tgt)
        ok = 'OK' if len(s) == expect else 'FAIL'
        print(f"  {tgt} -> {len(s)} solutions (expect {expect}) [{ok}]")
