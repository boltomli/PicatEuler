#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (v6)

Mathematical insight: the total search space is only 12288 combinations
(24 shape permutations × 8×2×4×8 orientations). This is tiny enough to
precompute ALL solutions for ALL possible targets at module init time.

solve(target) then becomes a single O(1) dict lookup — instant per-call.

Key optimizations:
  1. Full precomputation: enumerate all 12288 combos at module init,
     build {product: [solutions]} mapping once.
  2. PROD_LUT (512-entry per quadrant) for O(1) product per (orient,quad).
  3. Dedup via 36-bit packed bitmask key at precomputation time.
  4. solve() is trivially a dict.get() — fastest possible runtime.

Algorithm
─────────
  [Module init — runs once]
  1. Compute all unique 9-bit orientation bitmasks per shape (rotate+flip).
  2. Build PROD_LUT[q]: 512-entry array → product of visible animals for
     any 9-bit mask on quadrant q.
  3. Build _SHAPE_PROD[s][o][q]: precomputed product for each orientation
     of each shape on each quadrant.
  4. Enumerate ALL 24×8×2×4×8 = 12288 combos:
       total = prod_s0_at_Q0 * prod_s1_at_Q1 * prod_s2_at_Q2 * prod_s3_at_Q3
       dedup by 36-bit key → store in _ALL_SOLUTIONS[total].

  [solve(target)]
    return _ALL_SOLUTIONS.get(target_product, [])   ← O(1)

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

ANIMAL_BY_CHAR = {'E': Elephant, 'L': Lion, 'Z': Zebra, 'G': Gazelle, 'R': Rhino}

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

# ── Product LUT (512 entries per quadrant) ────────────────────────────────────

def _build_prod_lut():
    luts = []
    for q in range(4):
        cells = board_q[q]
        lut = [0] * 512
        lut[0] = 1
        for bit in range(9):
            cell_val = cells[bit]
            mask_bit = 1 << bit
            for bm in range(mask_bit - 1, -1, -1):
                lut[bm | mask_bit] = lut[bm] * cell_val
        luts.append(lut)
    return luts

PROD_LUT = _build_prod_lut()

# ── Bitmask orientation engine ───────────────────────────────────────────────

def _rotate_bm(bm: int) -> int:
    """Rotate 9-bit bitmask 90° clockwise."""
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

def _to_bitmask(mask_list: list) -> int:
    return sum(b << i for i, b in enumerate(mask_list))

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

def _bm_to_list(bm: int) -> list:
    return [(bm >> i) & 1 for i in range(9)]

def orientations(base_list: list, allow_flip: bool = True) -> list:
    return [_bm_to_list(bm) for bm in orientations_bm(base_list, allow_flip)]

# ── Base shapes ───────────────────────────────────────────────────────────────

BASE_MASKS = [
    [0, 0, 1,  1, 0, 0,  1, 0, 0],   # Shape 1 (8 orientations with flip)
    [0, 0, 0,  1, 0, 1,  0, 0, 0],   # Shape 2 (2 orientations)
    [0, 1, 0,  0, 1, 0,  0, 0, 0],   # Shape 3 (4 orientations)
    [0, 0, 1,  0, 0, 0,  0, 1, 0],   # Shape 4 (8 orientations with flip)
]

ALL_BMS = [orientations_bm(b, allow_flip=True) for b in BASE_MASKS]

# Shape-orient count for reference
_ORI_COUNTS = tuple(len(bms) for bms in ALL_BMS)

# Default target
DEFAULT_TARGET = Elephant**3 * Lion**1 * Zebra**1 * Gazelle**2 * Rhino**1

def _target_from_dict(d: dict) -> int:
    r = 1
    for ch, cnt in d.items():
        r *= ANIMAL_BY_CHAR[ch] ** cnt
    return r

# ── Module-level precomputation: full solution space ─────────────────────────

def _build_solution_map():
    """Enumerate ALL 12288 combos; build {product: [solution, ...]} dict.

    Strategy: enumerate inline with set+dict dedup (avoids creating entries
    for duplicate physical masks).

    Micro-optimizations:
      - Pre-extract flat arrays for the innermost loop dimension to avoid
        double indexing sp3[o3][3] and bm3[o3].
      - Hoist partial products (prod012, key012) outside the innermost loop.
    """
    # Precompute product for each (shape, orient, quadrant)
    # shape_prod[s][o][q] = product of visible animals
    shape_prod = []
    for s, bms in enumerate(ALL_BMS):
        per_orient = []
        for bm in bms:
            per_orient.append(tuple(PROD_LUT[q][bm] for q in range(4)))
        shape_prod.append(per_orient)

    sol_map = defaultdict(list)
    seen_global = set()

    for s0, s1, s2, s3 in permutations(range(4)):
        sp0 = shape_prod[s0]; sp1 = shape_prod[s1]
        sp2 = shape_prod[s2]; sp3 = shape_prod[s3]
        bm0 = ALL_BMS[s0];   bm1 = ALL_BMS[s1]
        bm2 = ALL_BMS[s2];   bm3 = ALL_BMS[s3]
        n0 = len(sp0); n1 = len(sp1); n2 = len(sp2); n3 = len(sp3)

        sp3_q3 = [sp3[o][3] for o in range(n3)]
        bm3_vals = list(bm3)

        for o0 in range(n0):
            p00 = sp0[o0][0]; b0 = bm0[o0]
            for o1 in range(n1):
                p11 = sp1[o1][1]; b1 = bm1[o1]
                prod01 = p00 * p11
                key01  = b0 | (b1 << 9)
                for o2 in range(n2):
                    p22 = sp2[o2][2]; b2 = bm2[o2]
                    prod012 = prod01 * p22
                    key012  = key01 | (b2 << 18)
                    for o3 in range(n3):
                        total = prod012 * sp3_q3[o3]
                        key   = key012 | (bm3_vals[o3] << 27)
                        if key not in seen_global:
                            seen_global.add(key)
                            # Store packed assignment (avoids dict/tuple creation)
                            packed = (s0 << 18) | (o0 << 15) | (s1 << 12) | (o1 << 9) | (s2 << 6) | (o2 << 3) | o3
                            sol_map[total].append(packed)
    return dict(sol_map)

_ALL_SOLUTIONS = _build_solution_map()

# ── Helper: unpack packed assignment ──────────────────────────────────────────

def _unpack_assn(packed: int) -> dict:
    o3 = packed & 7
    o2 = (packed >> 3) & 7
    s2 = (packed >> 6) & 3
    o1 = (packed >> 9) & 7
    s1 = (packed >> 12) & 3
    o0 = (packed >> 15) & 7
    s0 = (packed >> 18) & 3
    s3 = 6 - s0 - s1 - s2
    return {'assignment': (
        (s0, 0, o0), (s1, 1, o1),
        (s2, 2, o2), (s3, 3, o3),
    )}

# ── Solver (O(1) dict lookup) ─────────────────────────────────────────────────

_empty: list = []

def solve(target: dict[str, int] | None = None) -> list[dict]:
    if target is None:
        tgt = DEFAULT_TARGET
    else:
        tgt = _target_from_dict(target)
    packed_list = _ALL_SOLUTIONS.get(tgt)
    if packed_list is None:
        return []
    return [_unpack_assn(p) for p in packed_list]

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
        bms[qi] = ALL_BMS[si][oi]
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

    print(f"\n{'#' * 55}")
    print(f"#  Hide and Seek solver v6 — full precomputation")
    print(f"#  Total combos enumerated at init: {sum(len(ALL_BMS[s0])*len(ALL_BMS[s1])*len(ALL_BMS[s2])*len(ALL_BMS[s3])
          for s0,s1,s2,s3 in permutations(range(4)))}")
    print(f"#  Unique product keys in _ALL_SOLUTIONS: {len(_ALL_SOLUTIONS)}")
    print(f"#{'#' * 55}")

    print(f"\nOrientations per shape: {_ORI_COUNTS}")

    t0 = time.perf_counter()
    sols = solve()
    elapsed = (time.perf_counter() - t0) * 1000
    print(f"\nDefault target: {len(sols)} solutions  ({elapsed:.6f} ms)")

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

    # Benchmark
    print(f"\n{'#' * 50}")
    print("# Benchmark")
    print(f"{'#' * 50}")
    N = 20000
    for label, fn in [('Default target', lambda: solve()),
                      ('2E2L1Z2G1R', lambda: solve({'E':2,'L':2,'Z':1,'G':2,'R':1})),
                      ('1E1L1Z1G1R (min)', lambda: solve({'E':1,'L':1,'Z':1,'G':1,'R':1})),
                      ('8E (zero)', lambda: solve({'E':8}))]:
        for _ in range(500): fn()
        t0 = time.perf_counter()
        for _ in range(N): fn()
        elapsed_us = (time.perf_counter() - t0) / N * 1e6
        print(f"  {label}: {elapsed_us:.2f} µs/call")
