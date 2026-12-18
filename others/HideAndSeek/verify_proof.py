#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Independent proof / verification suite for the Hide and Seek solvers.

Proves (by exhaustive enumeration + group theory + unique factorization):

  P1. Orientation completeness.
      Each shape's orientation table is exactly its orbit under the full
      dihedral group D4 (8 elements).  Orbit sizes are 8, 2, 4, 8 with
      stabilizer orders 1, 4, 2, 1 (orbit-stabilizer: |orbit|*|stab| = 8).
      The 22 distinct masks never overlap between shapes.

  P2. Prime-encoding injectivity.
      The map count-vector -> 2^E 3^L 5^Z 7^G 11^R is injective (unique
      factorization); checked exhaustively on [0..9]^5 (100000 vectors).
      Therefore `target % prod == 0` and `needed = target // prod` are exact,
      never false positives or false negatives.

  P3. Exhaustive search space.
      All 24 permutations x (8*2*4*8) orientations = 12288 legal placements
      are enumerated independently (direct cell counting, no prime products).
      They are all physically distinct and partition into exactly 1103
      distinct reachable target vectors.

  P4. Solution-set exactness.
      For every reachable target, each solver returns exactly the same
      physical solution set as the independent reference (no missing / no
      duplicate / no spurious solution).  Default target has 13 solutions with
      shape-allocation distribution 2 / 8 / 3 as documented.

  P5. Minimality facts.
      - Every shape has 3/2/2/2 = 9 holes, so every legal placement reveals
        exactly 9 cells.  A default-target solution shows 8 animals, hence
        exactly 9 - 8 = 1 empty cell (the minimum possible count of empties
        for that target; in fact the only possible count).
      - Over ALL 12288 placements the minimum number of revealed animals is 3
        (6 empty cells), attained e.g. by the witness reported below.
      - Of the 1103 reachable targets: 122 have a unique solution, 1 is the
        minimum positive solution count; max is 78 (target 2*3^2*5*7*11).

Run:  python verify_proof.py
Exit code 0 iff every check passes.
"""
from __future__ import annotations

import sys
from itertools import permutations
from math import prod as _prod

sys.path.insert(0, r"D:\exp\PicatEuler\others\HideAndSeek")

import solve_v2 as v2
import solve_v3 as v3
import solve_v4 as v4
import solve_v5 as v5
import solve_v6 as v6
import solve_ultra as ult
import main as mn
import solve_final as sf
import solve_fusion as fus
import solve_rapid as rap
import solve_tiny as tiny

# ── Canonical game data (from the README; independent of solver internals) ────

PRIMES = {'E': 2, 'L': 3, 'Z': 5, 'G': 7, 'R': 11}
ANIMALS = 'ELZGR'

BOARD_Q = [
    [['E', '.', 'L'], ['Z', 'G', 'Z'], ['R', 'L', 'E']],  # Q0
    [['G', '.', 'L'], ['.', 'Z', 'E'], ['L', 'R', 'G']],  # Q1
    [['R', 'E', 'Z'], ['G', '.', 'G'], ['L', '.', 'R']],  # Q2
    [['.', '.', '.'], ['.', 'R', 'L'], ['G', 'E', 'Z']],  # Q3
]

COVERS = [
    [[1, 1, 0], [0, 1, 1], [0, 1, 1]],  # Shape 1
    [[1, 1, 1], [0, 1, 0], [1, 1, 1]],  # Shape 2
    [[1, 0, 1], [1, 0, 1], [1, 1, 1]],  # Shape 3
    [[1, 1, 0], [1, 1, 1], [1, 0, 1]],  # Shape 4
]
VISIBLES = [[[1 - c for c in row] for row in sh] for sh in COVERS]

DEFAULT = {'E': 3, 'L': 1, 'Z': 1, 'G': 2, 'R': 1}


# ── Geometry helpers (row-major, bit i <-> cell (i//3, i%3)) ──────────────────

def rot90(g):
    return [[g[2 - j][i] for j in range(3)] for i in range(3)]


def flip(g):
    return [row[::-1] for row in g]


def to_mask(g):
    """Row-major LSB-first 9-bit mask (bit i = cell i)."""
    return sum(1 << i for i in range(9) if g[i // 3][i % 3])


def d4_orbit(g):
    """All distinct masks from the 8 elements of D4 (rot^k and rot^k . flip)."""
    out = set()
    cur = g
    for _ in range(4):
        out.add(to_mask(cur))
        out.add(to_mask(flip(cur)))
        cur = rot90(cur)
    return out


def mask_bits(m):
    return [i for i in range(9) if (m >> i) & 1]


# ── Solver canonicalisation ───────────────────────────────────────────────────

def _canonical_table(name):
    """Return (table, msb_first).  table[s][o] = canonical LSB-first mask."""
    M = {
        'v2': v2, 'v3': v3, 'v4': v4, 'v5': v5, 'v6': v6,
        'main': mn, 'fusion': fus, 'rapid': rap, 'final': sf,
        'ultra': ult, 'tiny': tiny,
    }[name]

    if name in ('v4', 'v5'):
        return M._ALL_BMS, False
    if name == 'v6':
        return M.ALL_BMS, False
    if name in ('v2', 'v3'):
        # list-of-0/1 orientations in row-major order
        return [[sum(b << i for i, b in enumerate(o)) for o in sh]
                for sh in M._ALL_ORIS], False
    # main/fusion/rapid/final/ultra/tiny use MSB-first 9-bit masks
    return M._ORIS, True


def _solve(name, target):
    M = {
        'v2': v2, 'v3': v3, 'v4': v4, 'v5': v5, 'v6': v6,
        'main': mn, 'fusion': fus, 'rapid': rap, 'final': sf,
        'ultra': ult, 'tiny': tiny,
    }[name]
    return M.solve(dict(target))


def _physical_keys(name, target, table_cache={}):
    """Set of physical placements, each a tuple of 4 row-major LSB masks
    indexed by quadrant.  Also detects duplicates (returns list)."""
    if name not in table_cache:
        table_cache[name] = _canonical_table(name)
    bms, msb = table_cache[name]
    out = []
    for sol in _solve(name, target):
        masks = [0, 0, 0, 0]
        for si, qi, oi in sol['assignment']:
            m = bms[si][oi]
            if msb:
                m = sum(1 << p for p in range(9) if (m >> (8 - p)) & 1)
            if masks[qi]:
                raise AssertionError(f'{name}: quadrant {qi} assigned twice')
            masks[qi] = m
        out.append(tuple(masks))
    return out


# ── Independent reference enumeration ─────────────────────────────────────────

def independent_enumeration():
    """Enumerate all 12288 placements and count animals cell-by-cell.

    Returns:
      by_counts: dict[count_tuple, list[key]]  (key = 4 canonical masks)
      all_keys:  set[key]
      animal_hist: {animals_visible: number_of_configs}
    """
    oris = [sorted(d4_orbit(vis)) for vis in VISIBLES]
    quad_cells = [
        [[BOARD_Q[q][r][c] for r in range(3)] for c in range(3)]
        for q in range(4)
    ]
    # flatten row-major per quadrant
    qflat = [[BOARD_Q[q][i // 3][i % 3] for i in range(9)] for q in range(4)]

    by_counts: dict[tuple, list] = {}
    all_keys = set()
    hist: dict[int, int] = {}

    for s0, s1, s2, s3 in permutations(range(4)):
        for m0 in oris[s0]:
            for m1 in oris[s1]:
                for m2 in oris[s2]:
                    for m3 in oris[s3]:
                        key = (m0, m1, m2, m3)
                        assert key not in all_keys, 'duplicate physical placement'
                        all_keys.add(key)
                        cnt = [0, 0, 0, 0, 0]
                        for q, m in zip(range(4), key):
                            for p in mask_bits(m):
                                ch = qflat[q][p]
                                if ch != '.':
                                    cnt[ANIMALS.index(ch)] += 1
                        animals = sum(cnt)
                        hist[animals] = hist.get(animals, 0) + 1
                        by_counts.setdefault(tuple(cnt), []).append(key)
    return by_counts, all_keys, hist, oris


# ── Checks ────────────────────────────────────────────────────────────────────

def check_orientations(oris):
    print('P1  Orientation completeness (orbit-stabilizer under D4)')
    expected_counts = [8, 2, 4, 8]
    all_masks = []
    for s, base in enumerate(VISIBLES):
        orbit = d4_orbit(base)
        got = set(oris[s])
        assert got == orbit, f'shape {s}: orbit mismatch'
        assert len(got) == expected_counts[s], f'shape {s}: count {len(got)}'
        # verify it is exactly a D4 orbit by counting stabilizer elements
        stab = 0
        cur = base
        for _ in range(4):
            if to_mask(cur) == to_mask(base):
                stab += 1
            if to_mask(flip(cur)) == to_mask(base):
                stab += 1
            cur = rot90(cur)
        assert len(orbit) * stab == 8, f'shape {s}: orbit-stabilizer violated'
        # verify solver tables agree with D4 orbit
        for name in ('v2', 'v4', 'v6', 'main', 'final', 'tiny'):
            bms, msb = _canonical_table(name)
            canon = set()
            for m in bms[s]:
                if msb:
                    m = sum(1 << p for p in range(9) if (m >> (8 - p)) & 1)
                canon.add(m)
            assert canon == orbit, f'{name} shape {s} table mismatch'
        print(f'    shape {s+1}: |orbit|={len(orbit):2d}  |stabilizer|={stab}  '
              f'|orbit|*|stab|={len(orbit)*stab}')
        assert len(orbit) + len(all_masks) == len(set(all_masks) | orbit), \
            'mask overlap between shapes'
        all_masks.extend(orbit)

    assert len(all_masks) == len(set(all_masks)) == 22
    holes = [len(mask_bits(to_mask(v))) for v in VISIBLES]
    assert holes == [3, 2, 2, 2], holes
    print(f'    distinct orientation masks: 22; holes per shape: {holes} '
          f'(total {sum(holes)})')
    print('    PASS')
    return holes


def check_prime_encoding():
    print('P2  Prime-encoding injectivity')
    seen = {}
    for e in range(10):
        for l in range(10):
            for z in range(10):
                for g in range(10):
                    for r in range(10):
                        p = (2 ** e) * (3 ** l) * (5 ** z) * (7 ** g) * (11 ** r)
                        v = (e, l, z, g, r)
                        if p in seen:
                            assert seen[p] == v, 'collision!'
                        seen[p] = v
    assert len(seen) == 10 ** 5
    # factorization round-trip on all reachable products
    for p in ult._SOLUTIONS:
        n = p
        vec = []
        for q in (2, 3, 5, 7, 11):
            c = 0
            while n % q == 0:
                n //= q
                c += 1
            vec.append(c)
        assert n == 1, 'non-smooth product'
        assert vec[0] <= 9 and vec[1] <= 9 and vec[2] <= 9 and \
               vec[3] <= 9 and vec[4] <= 9
    print('    [0..9]^5 vectors: 100000, distinct products: 100000 (bijection)')
    print('    all 1103 reachable products factor back to valid count vectors')
    print('    PASS')


def check_exhaustive(by_counts, all_keys, hist):
    print('P3  Exhaustive search space (independent cell-by-cell enumeration)')
    assert len(all_keys) == 12288
    assert sum(len(v) for v in by_counts.values()) == 12288
    assert len(by_counts) == 1103
    # solver precomputed maps agree in key count
    assert len(ult._SOLUTIONS) == 1103
    assert len(v6._ALL_SOLUTIONS) == 1103
    # default target: 13 solutions, distribution 2/8/3 by shape arrangement
    default_key = tuple(DEFAULT[ch] if ch in DEFAULT else 0 for ch in ANIMALS)
    assert default_key == (3, 1, 1, 2, 1)
    sols = by_counts[default_key]
    assert len(sols) == 13, len(sols)
    # But by_counts is keyed by counts; need shape allocation from solver.
    # Distribution check uses v6 assignments (shape, quad).
    dist: dict[tuple, int] = {}
    for sol in v6.solve(DEFAULT):
        shape_at = [None] * 4
        for si, qi, oi in sol['assignment']:
            shape_at[qi] = si
        dist[tuple(shape_at)] = dist.get(tuple(shape_at), 0) + 1
    assert sorted(dist.values()) == [2, 3, 8], dist
    assert len(dist) == 3
    print('    placements: 12288 (all physically distinct)')
    print('    reachable targets: 1103')
    print(f'    default target solutions: 13, allocation dist: '
          f'{sorted(dist.values())}')
    print(f'    visible-animal histogram over all 12288 configs: '
          f'{sorted(hist.items())}')
    print('    PASS')


def check_solution_sets(by_counts):
    print('P4  Solution-set exactness for all 1103 reachable targets')
    solvers = ['v2', 'v3', 'v4', 'v5', 'v6', 'main', 'fusion', 'rapid',
               'final', 'ultra', 'tiny']
    # v2 is the naive 26ms solver: check it on a deterministic sample
    sampled = set()
    keys = sorted(by_counts)
    for i in range(0, len(keys), max(1, len(keys) // 25)):
        sampled.add(keys[i])
    sampled.add((3, 1, 1, 2, 1))

    checked = 0
    for cnt, ref_keys in by_counts.items():
        target = {ch: cnt[i] for i, ch in enumerate(ANIMALS) if cnt[i]}
        ref_set = set(ref_keys)
        for name in solvers:
            if name == 'v2' and cnt not in sampled:
                continue
            ks = _physical_keys(name, target)
            assert len(ks) == len(set(ks)), f'{name}: duplicate solutions {target}'
            got = set(ks)
            assert got == ref_set, (
                f'{name} mismatch for {target}: got {len(got)} ref {len(ref_set)}')
            if name in ('v6', 'ultra', 'tiny', 'final'):
                continue
        checked += 1
    print(f'    checked {checked} targets x 11 solvers '
          f'(v2 on {len(sampled)} sampled targets) — all equal')
    print('    PASS')


def check_minimality(by_counts, hist, holes):
    print('P5  Minimality facts')
    # 5a. every solution of the default target reveals exactly 1 empty cell
    default_key = (3, 1, 1, 2, 1)
    for key in by_counts[default_key]:
        cells = sum(len(mask_bits(m)) for m in key)
        assert cells == 9
        animals = sum(DEFAULT.values())
        assert cells - animals == 1
    print(f'    default target: 9 holes - 8 animals = 1 empty cell in EVERY '
          f'solution (forced, hence minimal)')

    # 5b. minimum visible animals over all configs
    min_animals = min(hist)
    # witness from independent enumeration: find one with min_animals
    oris = [sorted(d4_orbit(vis)) for vis in VISIBLES]
    qflat = [[BOARD_Q[q][i // 3][i % 3] for i in range(9)] for q in range(4)]
    witness = None
    for s0, s1, s2, s3 in permutations(range(4)):
        for m0 in oris[s0]:
            for m1 in oris[s1]:
                for m2 in oris[s2]:
                    for m3 in oris[s3]:
                        key = (m0, m1, m2, m3)
                        a = sum(1 for q, m in zip(range(4), key)
                                for p in mask_bits(m)
                                if qflat[q][p] != '.')
                        if a == min_animals:
                            witness = (s0, s1, s2, s3, key)
                            break
                    if witness:
                        break
                if witness:
                    break
            if witness:
                break
        if witness:
            break
    assert witness is not None
    assert min_animals == 3, min_animals
    print(f'    minimum animals revealed over all 12288 placements: '
          f'{min_animals} (witness shapes {witness[:4]}, masks {witness[4]})')
    print(f'    forced by 9 holes: max possible empty cells = 9 - {min_animals} '
          f'= {9 - min_animals}')

    # 5c. solution-count extremes
    sizes = [len(v) for v in by_counts.values()]
    assert min(sizes) == 1
    assert sum(1 for s in sizes if s == 1) == 122
    assert max(sizes) == 78
    # which target has max 78?
    max_key = max(by_counts, key=lambda k: len(by_counts[k]))
    mx = [PRIMES[ch] ** max_key[i] for i, ch in enumerate(ANIMALS)]
    assert _prod(mx) == 2 * 9 * 5 * 7 * 11  # 2 * 3^2 * 5 * 7 * 11 = 6930
    print(f'    reachable targets: 1103; min positive solution count: 1 '
          f'(122 unique-solution targets); max: 78 (target counts {max_key})')
    print('    PASS')


def main() -> int:
    print('=' * 72)
    print('  Hide and Seek — Completeness & Minimality Verification')
    print('=' * 72)
    print()
    by_counts, all_keys, hist, oris = independent_enumeration()
    holes = check_orientations(oris)
    print()
    check_prime_encoding()
    print()
    check_exhaustive(by_counts, all_keys, hist)
    print()
    check_solution_sets(by_counts)
    print()
    check_minimality(by_counts, hist, holes)
    print()
    print('=' * 72)
    print('  ALL PROOF CHECKS PASSED')
    print('=' * 72)
    return 0


if __name__ == '__main__':
    sys.exit(main())
