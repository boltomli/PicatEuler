"""
Hide and Seek Puzzle Solver

Optimizations:
  1. Meet-in-the-Middle: split 4 quadrants into (Q0,Q1) vs (Q2,Q3),
     build hash table for one half, probe complement from the other.
  2. SWAR (SIMD Within A Register): pack 5 animal counts into one 25-bit
     integer with guard bits; one subtraction + mask detects all overflows.
  3. All target-independent pairwise combo tables pre-built at module load.
"""

from __future__ import annotations
import itertools

# ======================= Game Data =======================

ANIMAL_CHARS: dict[str, int] = {'.': 0, 'E': 1, 'L': 2, 'Z': 3, 'G': 4, 'R': 5}
CHAR_ANIMALS: dict[int, str] = {v: k for k, v in ANIMAL_CHARS.items()}
NUM_ANIMALS = 6

# 6x6 board split into four 3x3 quadrants (row-major)
QUADRANTS: list[list[list[str]]] = [
    # Q0 top-left
    [['E', '.', 'L'],
     ['Z', 'G', 'Z'],
     ['R', 'L', 'E']],
    # Q1 top-right
    [['G', '.', 'L'],
     ['.', 'Z', 'E'],
     ['L', 'R', 'G']],
    # Q2 bottom-left
    [['R', 'E', 'Z'],
     ['G', '.', 'G'],
     ['L', '.', 'R']],
    # Q3 bottom-right
    [['.', '.', '.'],
     ['.', 'R', 'L'],
     ['G', 'E', 'Z']],
]

# Cover plates: 1=opaque(blocked), 0=hole(visible)
COVERS: list[list[list[int]]] = [
    # Shape 1 — 8 unique orientations
    [[1, 1, 0],
     [0, 1, 1],
     [0, 1, 1]],
    # Shape 2 — 2 unique orientations (rotationally symmetric)
    [[1, 1, 1],
     [0, 1, 0],
     [1, 1, 1]],
    # Shape 3 — 4 unique orientations
    [[1, 0, 1],
     [1, 0, 1],
     [1, 1, 1]],
    # Shape 4 — 8 unique orientations
    [[1, 1, 0],
     [1, 1, 1],
     [1, 0, 1]],
]

# Visible = 1 - cover (1 means animal shows through)
VISIBLES: list[list[list[int]]] = [
    [[1 - c for c in row] for row in shape] for shape in COVERS
]

# ======================= Geometry =======================


def _rot90(g: list[list[int]]) -> list[list[int]]:
    """Clockwise 90-degree rotation."""
    n = len(g)
    return [[g[n - 1 - j][i] for j in range(n)] for i in range(n)]


def _flip(g: list[list[int]]) -> list[list[int]]:
    """Horizontal mirror."""
    return [row[::-1] for row in g]


def _mask(g: list[list[int]]) -> int:
    """3x3 grid -> 9-bit int (row-major, [0][0] = MSB)."""
    v = 0
    for r in range(3):
        for c in range(3):
            v = (v << 1) | g[r][c]
    return v


def _orientations(g: list[list[int]]) -> list[int]:
    """All unique 9-bit visible-masks under rotation + flip."""
    seen: set[int] = set()
    out: list[int] = []
    cur = g
    for _ in range(4):
        for variant in (cur, _flip(cur)):
            m = _mask(variant)
            if m not in seen:
                seen.add(m)
                out.append(m)
        cur = _rot90(cur)
    return out


# ======================= SWAR =======================
# Pack 5 counts (E,L,Z,G,R) into 5x5-bit fields with guard bits.
# Field layout: [G1:1|E:4][G2:1|L:4][G3:1|Z:4][G4:1|G:4][G5:1|R:4]
# Value pack: guard=0.  Target pack: guard=1.
# Check val<=tgt per field: (tgt_swar - val_swar) & GMASK == GMASK


def _swar(e: int, l: int, z: int, g: int, r: int) -> int:
    return (e << 20) | (l << 15) | (z << 10) | (g << 5) | r


def _swar_tgt(e: int, l: int, z: int, g: int, r: int) -> int:
    return (
        ((e | 16) << 20) | ((l | 16) << 15) |
        ((z | 16) << 10) | ((g | 16) << 5) | (r | 16)
    )


_GMASK = (16 << 20) | (16 << 15) | (16 << 10) | (16 << 5) | 16

# ======================= Precomputation (target-independent) =======================


def _precompute():
    oris = [_orientations(s) for s in VISIBLES]

    # quads[q] = flat list of 9 animal codes
    quads: list[list[int]] = []
    for qi in range(4):
        flat: list[int] = []
        for r in range(3):
            for c in range(3):
                flat.append(ANIMAL_CHARS[QUADRANTS[qi][r][c]])
        quads.append(flat)

    # counts[shape][orient][quad] = (cnt0, cnt1, ..., cnt5)
    counts: list[list[list[tuple[int, ...]]]] = []
    for si, ms in enumerate(oris):
        sc: list[list[tuple[int, ...]]] = []
        for m in ms:
            oc: list[tuple[int, ...]] = []
            for qi in range(4):
                c = [0] * NUM_ANIMALS
                for p in range(9):
                    if m & (1 << (8 - p)):
                        c[quads[qi][p]] += 1
                oc.append(tuple(c))
            sc.append(oc)
        counts.append(sc)

    # Pairwise combo tables (target-independent)
    # key=(sa,sb), value=tuple of (oa, ob, swar_val, count_code)
    # count_code = 5 counts packed in base 16 (4 bits each, counts 0..9).
    # (The old base-5 code was NOT injective for a count >= 5: a half with
    #  L=5 wrapped into the next digit and produced false positives.)
    # Q23: sa@Q2, sb@Q3;  Q01: sa@Q0, sb@Q1
    q23: dict[tuple[int, int], tuple] = {}
    q01: dict[tuple[int, int], tuple] = {}

    for sa in range(4):
        for sb in range(4):
            if sa == sb:
                continue
            c23: list[tuple[int, int, int, int]] = []
            c01: list[tuple[int, int, int, int]] = []
            for oa in range(len(oris[sa])):
                a2 = counts[sa][oa][2]; a0 = counts[sa][oa][0]
                for ob in range(len(oris[sb])):
                    b3 = counts[sb][ob][3]; b1 = counts[sb][ob][1]

                    e = a2[1]+b3[1]; l = a2[2]+b3[2]; z = a2[3]+b3[3]
                    g = a2[4]+b3[4]; r = a2[5]+b3[5]
                    c23.append((oa, ob, _swar(e, l, z, g, r),
                                (e << 16) | (l << 12) | (z << 8) | (g << 4) | r))

                    e = a0[1]+b1[1]; l = a0[2]+b1[2]; z = a0[3]+b1[3]
                    g = a0[4]+b1[4]; r = a0[5]+b1[5]
                    c01.append((oa, ob, _swar(e, l, z, g, r),
                                (e << 16) | (l << 12) | (z << 8) | (g << 4) | r))

            q23[(sa, sb)] = tuple(c23)
            q01[(sa, sb)] = tuple(c01)

    return oris, quads, counts, q23, q01


_ORIS, _QUADS, _COUNTS, _Q23, _Q01 = _precompute()
_PERMS = tuple(itertools.permutations(range(4)))

# ======================= Solver =======================

DEFAULT_TARGET: dict[str, int] = {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}


def solve(target: dict[str, int] | None = None) -> list[dict]:
    """
    Solve the Hide and Seek puzzle.

    Args:
        target: desired animal counts, e.g. {'E': 3, 'L': 1, ...}.
                Unspecified animals default to 0. None = default puzzle target.

    Returns:
        List of solution dicts each containing:
          'assignment': [(shape_idx, quad_idx, orient_idx), ...] x4

    Examples:
        >>> len(solve())                                             # 13
        >>> len(solve({'E': 2, 'L': 2, 'Z': 1, 'G': 2, 'R': 1}))   # 23
        >>> len(solve({'E': 3, 'G': 3, 'R': 1}))                    #  5
    """
    if target is None:
        target = DEFAULT_TARGET

    t = [0] * NUM_ANIMALS
    for ch, cnt in target.items():
        if cnt != int(cnt) or cnt < 0 or cnt > 9:
            # 9 holes exist in total, so a count < 0 or > 9 is unsatisfiable.
            return []
        t[ANIMAL_CHARS[ch]] = int(cnt)
    t1, t2, t3, t4, t5 = t[1], t[2], t[3], t[4], t[5]

    ts = _swar_tgt(t1, t2, t3, t4, t5)
    tb = (t1 << 16) | (t2 << 12) | (t3 << 8) | (t4 << 4) | t5
    gm = _GMASK

    # Phase 1: hash tables for half-2 (Q2+Q3), keyed by nibble-packed counts
    h2t: dict[tuple[int, int], dict[int, list[tuple[int, int]]]] = {}
    for key, combos in _Q23.items():
        tbl: dict[int, list[tuple[int, int]]] = {}
        for oa, ob, sw, code in combos:
            if (ts - sw) & gm != gm:
                continue
            if code in tbl:
                tbl[code].append((oa, ob))
            else:
                tbl[code] = [(oa, ob)]
        h2t[key] = tbl

    # Phase 2: probe half-1 (Q0+Q1) against half-2
    # Deduplication: different shape→quadrant assignments may produce identical
    # physical mask patterns if two shapes share an orientation bitmask.
    # We use a set of 36-bit keys (4×9-bit orient masks packed) to guard.
    oris = _ORIS
    seen: set[int] = set()
    solutions: list[dict] = []
    sa = solutions.append
    for s0, s1, s2, s3 in _PERMS:
        h2 = h2t[(s2, s3)]
        if not h2:
            continue
        h2g = h2.get
        for oa, ob, sw, code in _Q01[(s0, s1)]:
            if (ts - sw) & gm != gm:
                continue
            ms = h2g(tb - code)
            if ms is not None:
                m0 = oris[s0][oa]; m1 = oris[s1][ob]
                for o2, o3 in ms:
                    key = m0 | (m1 << 9) | (oris[s2][o2] << 18) | (oris[s3][o3] << 27)
                    if key not in seen:
                        seen.add(key)
                        sa({'assignment': [(s0, 0, oa), (s1, 1, ob),
                                           (s2, 2, o2), (s3, 3, o3)]})
    return solutions


# ======================= Display =======================

def format_solution(sol: dict) -> str:
    """Render a solution as a 6x6 ASCII board."""
    board = [['?'] * 6 for _ in range(6)]
    for si, qi, oi in sol['assignment']:
        m = _ORIS[si][oi]
        ro = (qi // 2) * 3
        co = (qi % 2) * 3
        for p in range(9):
            r, c = divmod(p, 3)
            if m & (1 << (8 - p)):
                board[ro + r][co + c] = f' {CHAR_ANIMALS[_QUADS[qi][p]]}'
            else:
                board[ro + r][co + c] = '##'
    return '\n'.join('  '.join(f'{board[r][c]:>2s}' for c in range(6)) for r in range(6))


def print_solutions(solutions: list[dict]) -> None:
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


# ======================= Main =======================

def main() -> None:
    import time

    print('[Hide and Seek] Optimized Solver')
    print('=' * 60)
    print('Algorithm: Meet-in-the-Middle + SWAR bit-parallel checking\n')

    # Orientation sanity check
    print('Orientations per shape:', [len(o) for o in _ORIS])

    # Benchmark default target
    N = 10000
    t0 = time.perf_counter()
    for _ in range(N):
        sols = solve()
    t1 = time.perf_counter()
    print(f'Default target: {len(sols)} solutions, {(t1-t0)/N*1e6:.1f} us/call (avg {N} runs)')
    print_solutions(sols)

    # Custom targets
    print('=' * 60)
    print('Custom target tests:\n')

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
        N2 = 10000
        t0 = time.perf_counter()
        for _ in range(N2):
            s = solve(tgt)
        t1 = time.perf_counter()
        ok = 'OK' if len(s) == expect else 'FAIL'
        print(f'  {tgt} -> {len(s)} solutions (expect {expect}) [{ok}] {(t1-t0)/N2*1e6:.1f} us/call')


if __name__ == '__main__':
    main()
