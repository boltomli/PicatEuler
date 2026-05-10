"""
Hide and Seek puzzle solver (fusion)

Merges main.py's MITM architecture (fast import, lean precomputation)
with solve_final.py's prime-product encoding (tighter filter → faster solve).

Key difference from main.py:
  - Replaces SWAR (addition + guard bits) with prime-product divisibility
  - Precompute stores a single `prod` value instead of `swar_val + base5_val`
  - Solve uses `tgt % prod == 0` (necessary & sufficient) instead of
    `(tgt_swar - val_swar) & GMASK == GMASK` (necessary only)
  - Result: Phase 1 hash tables are smaller → Phase 2 probes are faster

Key difference from solve_final.py:
  - Precompute uses flat combo lists (no nested prod_a grouping)
  - Keeps main's lightweight _precompute structure
  - Uses PROD_LUT for O(1) product lookup instead of 9-bit loops
"""

from __future__ import annotations
import itertools

# ======================= Game Data =======================

ANIMAL_CHARS: dict[str, int] = {'.': 0, 'E': 1, 'L': 2, 'Z': 3, 'G': 4, 'R': 5}
CHAR_ANIMALS: dict[int, str] = {v: k for k, v in ANIMAL_CHARS.items()}
NUM_ANIMALS = 6

# Prime encoding for product-based lookup
PRIMES = [1, 2, 3, 5, 7, 11]  # index by ANIMAL_CHARS value; Empty=0→1

QUADRANTS: list[list[list[str]]] = [
    [['E', '.', 'L'], ['Z', 'G', 'Z'], ['R', 'L', 'E']],  # Q0
    [['G', '.', 'L'], ['.', 'Z', 'E'], ['L', 'R', 'G']],  # Q1
    [['R', 'E', 'Z'], ['G', '.', 'G'], ['L', '.', 'R']],  # Q2
    [['.', '.', '.'], ['.', 'R', 'L'], ['G', 'E', 'Z']],  # Q3
]

# Prime-coded flat cell values per quadrant (for product computation)
QUADS_PRIME: list[list[int]] = []
for qi in range(4):
    flat: list[int] = []
    for r in range(3):
        for c in range(3):
            flat.append(PRIMES[ANIMAL_CHARS[QUADRANTS[qi][r][c]]])
    QUADS_PRIME.append(flat)

COVERS: list[list[list[int]]] = [
    [[1,1,0],[0,1,1],[0,1,1]],   # Shape 1
    [[1,1,1],[0,1,0],[1,1,1]],   # Shape 2
    [[1,0,1],[1,0,1],[1,1,1]],   # Shape 3
    [[1,1,0],[1,1,1],[1,0,1]],   # Shape 4
]
VISIBLES = [[[1-c for c in row] for row in shape] for shape in COVERS]


# ======================= Geometry =======================

def _rot90(g: list[list[int]]) -> list[list[int]]:
    n = len(g)
    return [[g[n-1-j][i] for j in range(n)] for i in range(n)]

def _flip(g: list[list[int]]) -> list[list[int]]:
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


# ======================= Product LUT (MSB-first, 512 per quadrant) ===========

def _build_prod_lut() -> list[list[int]]:
    """PROD_LUT[q][mask] = product of visible animals at quadrant q.

    Uses MSB-first bitmask convention (same as _mask / _orientations).
    Process bits in LSB order (0→1→...→8) for correct DP, mapping each
    bit position to the corresponding cell index (bit 0 = cell 8).
    """
    luts: list[list[int]] = []
    for q in range(4):
        cells = QUADS_PRIME[q]
        lut = [0] * 512
        lut[0] = 1
        for bit_pos in range(9):  # LSB order (DP requirement)
            cell_idx = 8 - bit_pos  # MSB-first: bit 0 = cell 8
            val = cells[cell_idx]
            bit = 1 << bit_pos
            for bm in range(bit):
                lut[bm | bit] = lut[bm] * val
        luts.append(lut)
    return luts

_PROD_LUT = _build_prod_lut()


# ======================= Precomputation (target-independent) ==================

def _precompute():
    oris = [_orientations(s) for s in VISIBLES]
    lut = _PROD_LUT

    q23: dict[tuple[int, int], tuple] = {}
    q01: dict[tuple[int, int], tuple] = {}

    for sa in range(4):
        for sb in range(4):
            if sa == sb:
                continue
            c23: list[tuple[int, int, int]] = []
            c01: list[tuple[int, int, int]] = []
            for oa in range(len(oris[sa])):
                ma = oris[sa][oa]
                p_a_q2 = lut[2][ma]
                p_a_q0 = lut[0][ma]
                for ob in range(len(oris[sb])):
                    mb = oris[sb][ob]
                    c23.append((oa, ob, p_a_q2 * lut[3][mb]))
                    c01.append((oa, ob, p_a_q0 * lut[1][mb]))
            q23[(sa, sb)] = tuple(c23)
            q01[(sa, sb)] = tuple(c01)

    return oris, q23, q01


_ORIS, _Q23, _Q01 = _precompute()
_PERMS = tuple(itertools.permutations(range(4)))


# ======================= Solver =======================

DEFAULT_TARGET: dict[str, int] = {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}


def solve(target: dict[str, int] | None = None) -> list[dict]:
    if target is None:
        target = DEFAULT_TARGET

    # Build target as prime product
    tgt = 1
    for ch, cnt in target.items():
        tgt *= PRIMES[ANIMAL_CHARS[ch]] ** cnt

    # Phase 1: hash tables for half-2 (Q2+Q3), keyed by prime product
    h2t: dict[tuple[int, int], dict[int, list[tuple[int, int]]]] = {}
    for key, combos in _Q23.items():
        tbl: dict[int, list[tuple[int, int]]] = {}
        for oa, ob, prod in combos:
            if tgt % prod:
                continue
            if prod in tbl:
                tbl[prod].append((oa, ob))
            else:
                tbl[prod] = [(oa, ob)]
        h2t[key] = tbl

    # Phase 2: probe half-1 (Q0+Q1) against half-2
    oris = _ORIS
    seen: set[int] = set()
    solutions: list[dict] = []
    sa = solutions.append
    for s0, s1, s2, s3 in _PERMS:
        h2 = h2t.get((s2, s3))
        if not h2:
            continue
        h2g = h2.get
        for oa, ob, prod in _Q01[(s0, s1)]:
            if tgt % prod:
                continue
            needed = tgt // prod
            ms = h2g(needed)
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
    board = [['?'] * 6 for _ in range(6)]
    for si, qi, oi in sol['assignment']:
        m = _ORIS[si][oi]
        ro = (qi // 2) * 3
        co = (qi % 2) * 3
        for p in range(9):
            r, c = divmod(p, 3)
            if m & (1 << (8 - p)):
                board[ro+r][co+c] = f' {CHAR_ANIMALS[_ANIMAL_CHARS.get(QUADRANTS[qi][r][c], 0)]}'
            else:
                board[ro+r][co+c] = '##'
    return '\n'.join('  '.join(f'{board[r][c]:>2s}' for c in range(6))
                     for r in range(6))

# Pre-build animal char map for display
_ANIMAL_CHARS = {v: k for k, v in ANIMAL_CHARS.items()}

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

    print('[Hide and Seek] Fusion Solver (main MITM + final prime-product)')
    print('=' * 60)
    print('Orientations per shape:', [len(o) for o in _ORIS])

    # Benchmark default target
    N = 10000
    t0 = time.perf_counter()
    for _ in range(N):
        sols = solve()
    t1 = time.perf_counter()
    print(f'Default target: {len(sols)} solutions, {(t1-t0)/N*1e6:.1f} us/call (avg {N} runs)')
    print_solutions(sols)

    # Custom target tests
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
