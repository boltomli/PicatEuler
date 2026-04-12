#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Hide and Seek puzzle solver (v2)

Improvements over v1:
  - Added flip (horizontal mirror) support: Shape 1 and Shape 4 gain extra orientations
  - Correct deduplication via mask-pattern key (not order-dependent)
  - Better output: shows full 6×6 board with visible animals, per-quadrant summary
  - Explicit "no-flip" vs "with-flip" comparison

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

from itertools import permutations, chain, product
from collections import Counter

# ── Animal encoding (prime numbers so product is uniquely decodable) ────────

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

# ── Mask orientations ───────────────────────────────────────────────────────
# 0 = covered (██)   1 = open hole (animal visible)

def _rotate(mask):
    """Rotate 3×3 mask 90° clockwise (same convention as v1)."""
    return [mask[2], mask[5], mask[8],
            mask[1], mask[4], mask[7],
            mask[0], mask[3], mask[6]]

def _flip_h(mask):
    """Mirror 3×3 mask horizontally (left ↔ right)."""
    return [mask[2], mask[1], mask[0],
            mask[5], mask[4], mask[3],
            mask[8], mask[7], mask[6]]

def orientations(base, allow_flip=True):
    """Return all unique orientations of *base* (rotate only, or rotate+flip)."""
    starts = [base, _flip_h(base)] if allow_flip else [base]
    variants = []
    for start in starts:
        m = start[:]
        for _ in range(4):
            if m not in variants:
                variants.append(m[:])
            m = _rotate(m)
    return variants

# Base shapes (v1 comments reproduced for reference):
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

# Target: product of (animal_value ** exposed_count)
target = Elephant**3 * Lion**1 * Zebra**1 * Gazelle**2 * Rhino**1

# ── Solver ──────────────────────────────────────────────────────────────────

def solve(allow_flip: bool) -> list[tuple]:
    """Return list of unique mask-tuples (length 36) that satisfy target."""
    all_masks = [orientations(b, allow_flip) for b in BASE_MASKS]
    seen = set()
    solutions = []

    for order in permutations(range(4)):
        for combo in product(all_masks[order[0]], all_masks[order[1]],
                             all_masks[order[2]], all_masks[order[3]]):
            masks = tuple(chain.from_iterable(combo))
            if masks in seen:
                continue
            result = 1
            for i, cell in enumerate(board):
                result *= cell ** masks[i]
            if result == target:
                seen.add(masks)
                solutions.append((order, masks))
    return solutions

# ── Pretty-print ────────────────────────────────────────────────────────────

def _mask_row(mask9, row):
    return ''.join('██' if mask9[row*3+c] == 0 else '  ' for c in range(3))

def _visible_row(mask9, cells9, row):
    parts = []
    for c in range(3):
        idx = row * 3 + c
        if mask9[idx] == 1:
            parts.append(f' {SYM[cells9[idx]]} ')
        else:
            parts.append('███')
    return ''.join(parts)

def print_solution(n: int, order: tuple, masks: tuple):
    q_masks = [list(masks[q*9:(q+1)*9]) for q in range(4)]
    q_cells = [board[q*9:(q+1)*9]       for q in range(4)]

    shape_at = ['?'] * 4          # shape_at[quadrant] = shape label
    for piece, quad in enumerate(order):
        shape_at[quad] = piece + 1

    print(f"\n{'═'*50}")
    print(f"  Solution #{n}")
    print(f"{'═'*50}")
    print(f"  Placement: Q0→Shape{shape_at[0]}  Q1→Shape{shape_at[1]}"
          f"  Q2→Shape{shape_at[2]}  Q3→Shape{shape_at[3]}")

    # 6×6 combined board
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

    # Per-quadrant mask + revealed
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

    # Summary
    visible = [SYM[board[i]] for i in range(36) if masks[i] == 1]
    cnt = Counter(visible)
    print("  Visible:", "  ".join(f"{k}×{v}" for k, v in sorted(cnt.items())))

# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    for label, allow_flip in [('Rotate only (v1 behaviour)', False),
                               ('Rotate + flip  (v2)', True)]:
        print(f"\n{'#'*50}")
        print(f"# {label}")
        print(f"{'#'*50}")

        # Print orientation counts
        counts = [len(orientations(b, allow_flip)) for b in BASE_MASKS]
        print(f"Orientations per shape: {counts}")

        sols = solve(allow_flip)
        print(f"Unique solutions found: {len(sols)}")

        for i, (order, masks) in enumerate(sols):
            print_solution(i + 1, order, masks)
