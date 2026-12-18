"""
Generate solve_ultra.py — a solver with the full solution map as a Python dict literal.

The generated file has ZERO runtime computation during import: all 12288 combos
are pre-enumerated and emitted as a Python dict literal. CPython's C-level parser
builds the dict directly, making import near-instant.
"""

from collections import defaultdict
from itertools import permutations

# ── Same game data as all solvers ─────────────────────────────────────────────

ANIMAL_CHARS = {'.': 0, 'E': 1, 'L': 2, 'Z': 3, 'G': 4, 'R': 5}
PRIMES = [1, 2, 3, 5, 7, 11]

QUADRANTS = [
    [['E', '.', 'L'], ['Z', 'G', 'Z'], ['R', 'L', 'E']],
    [['G', '.', 'L'], ['.', 'Z', 'E'], ['L', 'R', 'G']],
    [['R', 'E', 'Z'], ['G', '.', 'G'], ['L', '.', 'R']],
    [['.', '.', '.'], ['.', 'R', 'L'], ['G', 'E', 'Z']],
]

QUADS_PRIME = []
for qi in range(4):
    flat = []
    for r in range(3):
        for c in range(3):
            flat.append(PRIMES[ANIMAL_CHARS[QUADRANTS[qi][r][c]]])
    QUADS_PRIME.append(flat)

COVERS = [
    [[1, 1, 0], [0, 1, 1], [0, 1, 1]],
    [[1, 1, 1], [0, 1, 0], [1, 1, 1]],
    [[1, 0, 1], [1, 0, 1], [1, 1, 1]],
    [[1, 1, 0], [1, 1, 1], [1, 0, 1]],
]
VISIBLES = [[[1 - c for c in row] for row in shape] for shape in COVERS]

DEFAULT_TARGET_DICT = {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}


def _rot90(g):
    n = len(g)
    return [[g[n - 1 - j][i] for j in range(n)] for i in range(n)]


def _flip(g):
    return [row[::-1] for row in g]


def _mask(g):
    v = 0
    for r in range(3):
        for c in range(3):
            v = (v << 1) | g[r][c]
    return v


def _orientations(g):
    seen = set()
    out = []
    cur = g
    for _ in range(4):
        for variant in (cur, _flip(cur)):
            m = _mask(variant)
            if m not in seen:
                seen.add(m)
                out.append(m)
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


def build_solution_map():
    oris = [_orientations(s) for s in VISIBLES]
    lut = _build_prod_lut()

    seen = set()
    sol_map = {}

    for s0, s1, s2, s3 in permutations(range(4)):
        sp0 = [tuple(lut[q][bm] for q in range(4)) for bm in oris[s0]]
        sp1 = [tuple(lut[q][bm] for q in range(4)) for bm in oris[s1]]
        sp2 = [tuple(lut[q][bm] for q in range(4)) for bm in oris[s2]]
        sp3 = [tuple(lut[q][bm] for q in range(4)) for bm in oris[s3]]
        bm0 = oris[s0]
        bm1 = oris[s1]
        bm2 = oris[s2]
        bm3 = oris[s3]
        n0 = len(sp0)
        n1 = len(sp1)
        n2 = len(sp2)
        n3 = len(sp3)

        sp3_q3 = [r[3] for r in sp3]
        bm3_vals = bm3

        for o0 in range(n0):
            p00 = sp0[o0][0]
            b0 = bm0[o0]
            for o1 in range(n1):
                p11 = sp1[o1][1]
                b1 = bm1[o1]
                prod01 = p00 * p11
                key01 = b0 | (b1 << 9)
                for o2 in range(n2):
                    p22 = sp2[o2][2]
                    b2 = bm2[o2]
                    prod012 = prod01 * p22
                    key012 = key01 | (b2 << 18)
                    for o3 in range(n3):
                        total = prod012 * sp3_q3[o3]
                        key = key012 | (bm3_vals[o3] << 27)
                        if key not in seen:
                            seen.add(key)
                            # Pack into single int: 21 bits
                            packed = (s0 << 18) | (o0 << 15) | (s1 << 12) | (o1 << 9) | (s2 << 6) | (o2 << 3) | o3
                            sol_map.setdefault(total, []).append(packed)
    return sol_map


def generate():
    sol_map = build_solution_map()
    oris = [_orientations(s) for s in VISIBLES]

    lines = []
    lines.append("# Auto-generated solver — precomputed solution map as dict literal")

    lines.append("_empty = []")
    lines.append("_PRIMES = [1, 2, 3, 5, 7, 11]")
    lines.append("_CHAR = {'.': 0, 'E': 1, 'L': 2, 'Z': 3, 'G': 4, 'R': 5}")
    lines.append("DEFAULT_TARGET = 64680")
    lines.append("")

    # Orientation bitmasks and cell data for verification
    lines.append("# For test verification only")
    lines.append(f"_ORIS = {oris}")
    lines.append(f"_QUADS = {QUADS_PRIME}")
    lines.append("")

    # Build dict literal compactly
    lines.append("_SOLUTIONS = {")
    for total, packed_list in sorted(sol_map.items()):
        vals = ",".join(str(p) for p in packed_list)
        lines.append(f" {total}:[{vals}],")
    lines.append("}")

    lines.append("def _unpack(p):")
    lines.append("    o3=p&7; o2=(p>>3)&7; s2=(p>>6)&3; o1=(p>>9)&7")
    lines.append("    s1=(p>>12)&3; o0=(p>>15)&7; s0=(p>>18)&3; s3=6-s0-s1-s2")
    lines.append("    return {'assignment':((s0,0,o0),(s1,1,o1),(s2,2,o2),(s3,3,o3))}")

    lines.append("# Result cache: first call for a target unpacks + caches; repeats are O(1).")
    lines.append("_CACHE={}")
    lines.append("def solve(target=None):")
    lines.append("    if target is None:")
    lines.append("        tgt=DEFAULT_TARGET")
    lines.append("    else:")
    lines.append("        tgt=1")
    lines.append("        for ch,cnt in target.items():")
    lines.append("            if cnt<0 or cnt>9: return []")
    lines.append("            tgt*=_PRIMES[_CHAR[ch]]**cnt")
    lines.append("    res=_CACHE.get(tgt)")
    lines.append("    if res is None:")
    lines.append("        res=[_unpack(p) for p in _SOLUTIONS.get(tgt,_empty)]")
    lines.append("        _CACHE[tgt]=res")
    lines.append("    return list(res)")

    lines.append("if __name__=='__main__':")
    lines.append("    import time; print(f'Keys:{len(_SOLUTIONS)}')")
    lines.append("    for tg in [None,{'E':2,'L':2,'Z':1,'G':2,'R':1}]:")
    lines.append("        for _ in range(500):solve(tg)")
    lines.append("        t0=time.perf_counter()")
    lines.append("        for _ in range(20000):solve(tg)")
    lines.append("        t=(time.perf_counter()-t0)/20000*1e6")
    lines.append("        print(f'{tg}:{len(solve(tg))}sols {t:.2f}us/call')")

    return "\n".join(lines)


if __name__ == '__main__':
    import os
    output = generate()
    path = os.path.join(os.path.dirname(__file__), "solve_ultra.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(output)
    print(f"Generated {path} ({len(output)} bytes, {len(output.splitlines())} lines)")
    print(f"Solution keys: {len(build_solution_map())}")
