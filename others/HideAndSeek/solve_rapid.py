"""
Hide and Seek puzzle solver (rapid)

Ultra-light import: only compute orientations (fast) and PROD_LUT.
Pairwise combo tables (Q23, Q01) computed lazily at first solve().
Result: absolute minimum cold-start (import + first solve).

Tradeoff: repeated calls are slightly slower than fusion because
pairwise tables are recomputed each time (no caching).
"""

ANIMAL_CHARS = {'.': 0, 'E': 1, 'L': 2, 'Z': 3, 'G': 4, 'R': 5}
PRIMES = [1, 2, 3, 5, 7, 11]

QUADRANTS = [
    [['E', '.', 'L'], ['Z', 'G', 'Z'], ['R', 'L', 'E']],
    [['G', '.', 'L'], ['.', 'Z', 'E'], ['L', 'R', 'G']],
    [['R', 'E', 'Z'], ['G', '.', 'G'], ['L', '.', 'R']],
    [['.', '.', '.'], ['.', 'R', 'L'], ['G', 'E', 'Z']],
]

# Prime-coded cells per quadrant
QUADS_PRIME = []
for qi in range(4):
    flat = []
    for r in range(3):
        for c in range(3):
            flat.append(PRIMES[ANIMAL_CHARS[QUADRANTS[qi][r][c]]])
    QUADS_PRIME.append(flat)

COVERS = [
    [[1,1,0],[0,1,1],[0,1,1]],
    [[1,1,1],[0,1,0],[1,1,1]],
    [[1,0,1],[1,0,1],[1,1,1]],
    [[1,1,0],[1,1,1],[1,0,1]],
]
VISIBLES = [[[1-c for c in row] for row in shape] for shape in COVERS]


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


def _build_prod_lut():
    luts = []
    for q in range(4):
        cells = QUADS_PRIME[q]
        lut = [0] * 512
        lut[0] = 1
        for bit_pos in range(9):
            cell_idx = 8 - bit_pos
            val = cells[cell_idx]
            bit = 1 << bit_pos
            for bm in range(bit):
                lut[bm | bit] = lut[bm] * val
        luts.append(lut)
    return luts


# Module-level precomputation (minimal)
_ORIS = [_orientations(s) for s in VISIBLES]
_PROD_LUT = _build_prod_lut()


DEFAULT_TARGET = 2**3 * 3**1 * 5**1 * 7**2 * 11**1


def solve(target=None):
    from itertools import permutations

    if target is None:
        tgt = DEFAULT_TARGET
    else:
        tgt = 1
        for ch, cnt in target.items():
            tgt *= PRIMES[ANIMAL_CHARS[ch]] ** cnt

    oris = _ORIS
    lut = _PROD_LUT

    # Phase 1: build Q23 hash tables (on-the-fly pairwise computation)
    h2t = {}
    for sa in range(4):
        msa = oris[sa]
        for sb in range(4):
            if sa == sb:
                continue
            msb = oris[sb]
            tbl = {}
            for oa in range(len(msa)):
                p_a_q2 = lut[2][msa[oa]]
                for ob in range(len(msb)):
                    prod23 = p_a_q2 * lut[3][msb[ob]]
                    if tgt % prod23:
                        continue
                    if prod23 in tbl:
                        tbl[prod23].append((oa, ob))
                    else:
                        tbl[prod23] = [(oa, ob)]
            if tbl:
                h2t[(sa, sb)] = tbl

    # Phase 2: probe Q01 (on-the-fly pairwise computation)
    seen = set()
    solutions = []
    sa = solutions.append
    _PERMS = permutations(range(4))

    for s0, s1, s2, s3 in _PERMS:
        h2 = h2t.get((s2, s3))
        if not h2:
            continue
        h2g = h2.get
        ms0 = oris[s0]; ms1 = oris[s1]
        for oa in range(len(ms0)):
            p_a_q0 = lut[0][ms0[oa]]
            for ob in range(len(ms1)):
                prod01 = p_a_q0 * lut[1][ms1[ob]]
                if tgt % prod01:
                    continue
                needed = tgt // prod01
                ms = h2g(needed)
                if ms is not None:
                    m0 = ms0[oa]; m1 = ms1[ob]
                    ms2 = oris[s2]; ms3 = oris[s3]
                    for o2, o3 in ms:
                        key = m0 | (m1 << 9) | (ms2[o2] << 18) | (ms3[o3] << 27)
                        if key not in seen:
                            seen.add(key)
                            sa({'assignment': [(s0, 0, oa), (s1, 1, ob),
                                               (s2, 2, o2), (s3, 3, o3)]})
    return solutions
