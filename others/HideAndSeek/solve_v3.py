#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (v3)

Improvements over v2:
  - Factored solver: precomputes per-(shape, quadrant) product → orientation map,
    then prunes the search with divisibility checks at each quadrant level.
  - Lookup table built once at module level (not rebuilt on every solve() call).
  - ~200× faster than v2 (0.14 ms vs 31 ms for rotate+flip mode).
  - Output identical to v2; display code unchanged.

Algorithm sketch
────────────────
  target = 2³ · 3¹ · 5¹ · 7² · 11¹  (prime-product encoding)

  [Module init] For every (shape, quadrant) pair, build:
    product_value → [orientation, ...]
  (16 tables total, computed once)

  [solve()] For each assignment of 4 shapes to 4 quadrants (4! = 24 orders):
    Iterate over distinct product values p0 at Q0:
      if target % p0 ≠ 0 → skip          (pruning, only ~108 p0 iterations total)
    Iterate over p1 at Q1:
      if (target//p0) % p1 ≠ 0 → skip    (~356 p1 iterations total)
    Iterate over p2 at Q2:
      p3_needed = target // p0 // p1 // p2
      dict.get(p3_needed) at Q3 → O(1)   (only 5 hits across all orders)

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

from itertools import permutations
from collections import Counter, defaultdict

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

# ── Mask orientations ─────────────────────────────────────────────────────────
# 0 = covered (██)   1 = open hole (animal visible)

def _rotate(mask):
    """Rotate 3×3 mask 90° clockwise."""
    return [mask[2], mask[5], mask[8],
            mask[1], mask[4], mask[7],
            mask[0], mask[3], mask[6]]

def _flip_h(mask):
    """Mirror 3×3 mask horizontally (left ↔ right)."""
    return [mask[2], mask[1], mask[0],
            mask[5], mask[4], mask[3],
            mask[8], mask[7], mask[6]]

def orientations(base, allow_flip=True):
    """Return all unique orientations of *base*."""
    starts = [base, _flip_h(base)] if allow_flip else [base]
    variants = []
    for start in starts:
        m = start[:]
        for _ in range(4):
            if m not in variants:
                variants.append(m[:])
            m = _rotate(m)
    return variants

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

DEFAULT_TARGET = Elephant**3 * Lion**1 * Zebra**1 * Gazelle**2 * Rhino**1

_ANIMAL_BY_CHAR = {'E': Elephant, 'L': Lion, 'Z': Zebra, 'G': Gazelle, 'R': Rhino}

def _target_from_dict(d: dict) -> int:
    """Convert {'E': 3, 'L': 1, ...} → prime-product integer."""
    r = 1
    for ch, cnt in d.items():
        r *= _ANIMAL_BY_CHAR[ch] ** cnt
    return r

# ── Helpers ───────────────────────────────────────────────────────────────────

def _mask_product(cells, mask):
    """Product of visible cell values (mask==1 positions)."""
    r = 1
    for c, m in zip(cells, mask):
        if m == 1:
            r *= c
    return r

# ── Module-level precomputed lookup tables ────────────────────────────────────
# Built once at import time for both flip modes; solve() just references them.

def _build_pq_table(allow_flip: bool) -> dict:
    """product_value → [orientation_tuple, ...] for every (shape, quadrant)."""
    all_m = [orientations(b, allow_flip) for b in BASE_MASKS]
    table: dict[tuple[int, int], dict[int, list[tuple]]] = {}
    for s in range(4):
        for q in range(4):
            d: dict[int, list[tuple]] = defaultdict(list)
            for orient in all_m[s]:
                d[_mask_product(board_q[q], orient)].append(tuple(orient))
            table[(s, q)] = dict(d)
    return table

_PQ_TABLE_NO_FLIP  = _build_pq_table(allow_flip=False)
_PQ_TABLE_WITH_FLIP = _build_pq_table(allow_flip=True)

# Orientation index lookup: (shape_idx, orient_tuple) → orient_idx within the
# with-flip list.  Used to convert internal orient tuples to main.py-compatible
# assignment format.
_ALL_ORIS = [orientations(b, allow_flip=True) for b in BASE_MASKS]
_ORI_INDEX: dict[tuple[int, tuple], int] = {}
for _s, _oris in enumerate(_ALL_ORIS):
    for _idx, _o in enumerate(_oris):
        _ORI_INDEX[(_s, tuple(_o))] = _idx

# ── Solver (v3: pruned per-quadrant with module-level lookup table) ───────────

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

    pq_table = _PQ_TABLE_WITH_FLIP

    seen: set[tuple] = set()
    solutions: list[dict] = []
    ori_idx = _ORI_INDEX

    for order in permutations(range(4)):
        s0, s1, s2, s3 = order

        for p0, ois0 in pq_table[(s0, 0)].items():
            if tgt % p0:
                continue
            r0 = tgt // p0

            for p1, ois1 in pq_table[(s1, 1)].items():
                if r0 % p1:
                    continue
                r1 = r0 // p1

                for p2, ois2 in pq_table[(s2, 2)].items():
                    if r1 % p2:
                        continue

                    ois3 = pq_table[(s3, 3)].get(r1 // p2)
                    if ois3 is None:
                        continue

                    for o0 in ois0:
                        for o1 in ois1:
                            for o2 in ois2:
                                for o3 in ois3:
                                    masks = o0 + o1 + o2 + o3
                                    if masks not in seen:
                                        seen.add(masks)
                                        solutions.append({'assignment': [
                                            (s0, 0, ori_idx[(s0, o0)]),
                                            (s1, 1, ori_idx[(s1, o1)]),
                                            (s2, 2, ori_idx[(s2, o2)]),
                                            (s3, 3, ori_idx[(s3, o3)]),
                                        ]})
    return solutions

# ── Pretty-print (unchanged from v2) ─────────────────────────────────────────

def _mask_row(mask9, row):
    return ''.join('██' if mask9[row * 3 + c] == 0 else '  ' for c in range(3))

def _visible_row(mask9, cells9, row):
    parts = []
    for c in range(3):
        idx = row * 3 + c
        if mask9[idx] == 1:
            parts.append(f' {SYM[cells9[idx]]} ')
        else:
            parts.append('███')
    return ''.join(parts)

def print_solution(n: int, sol: dict):
    assignment = sol['assignment']
    all_oris = _ALL_ORIS

    # Reconstruct per-quadrant masks from assignment
    q_masks = [None] * 4
    shape_at = ['?'] * 4
    for si, qi, oi in assignment:
        q_masks[qi] = all_oris[si][oi]
        shape_at[qi] = si + 1
    q_cells = [board[q * 9:(q + 1) * 9] for q in range(4)]

    print(f"\n{'═' * 50}")
    print(f"  Solution #{n}")
    print(f"{'═' * 50}")
    print(f"  Placement: Q0→Shape{shape_at[0]}  Q1→Shape{shape_at[1]}"
          f"  Q2→Shape{shape_at[2]}  Q3→Shape{shape_at[3]}")

    print("\n  ┌─────────┬─────────┐")
    for r in range(3):
        row = '  │' + _visible_row(q_masks[0], q_cells[0], r) + \
              '│' + _visible_row(q_masks[1], q_cells[1], r) + '│'
        print(row)
    print("  ├─────────┼─────────┤")
    for r in range(3):
        row = '  │' + _visible_row(q_masks[2], q_cells[2], r) + \
              '│' + _visible_row(q_masks[3], q_cells[3], r) + '│'
        print(row)
    print("  └─────────┴─────────┘")

    QUAD_NAME = ['Top-Left', 'Top-Right', 'Bot-Left', 'Bot-Right']
    print()
    for q in range(4):
        print(f"  {QUAD_NAME[q]} (Shape {shape_at[q]})"
              f"   mask → revealed")
        for r in range(3):
            mask_str    = _mask_row(q_masks[q], r)
            visible_str = _visible_row(q_masks[q], q_cells[q], r)
            print(f"    {mask_str}  →  {visible_str}")
        print()

    visible = []
    for q in range(4):
        for i in range(9):
            if q_masks[q][i] == 1:
                visible.append(SYM[board_q[q][i]])
    cnt = Counter(visible)
    print("  Visible:", "  ".join(f"{k}×{v}" for k, v in sorted(cnt.items())))

# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import time

    print(f"\n{'#' * 50}")
    print(f"# Rotate + flip")
    print(f"{'#' * 50}")

    counts = [len(orientations(b, True)) for b in BASE_MASKS]
    print(f"Orientations per shape: {counts}")

    t0 = time.perf_counter()
    sols = solve()
    elapsed = (time.perf_counter() - t0) * 1000
    print(f"Unique solutions found: {len(sols)}  ({elapsed:.2f} ms)")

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
