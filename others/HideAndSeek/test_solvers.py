#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Cross-validation test suite for all Hide and Seek solver versions.

All solvers share a unified interface:
    solve(target: dict[str,int] | None = None) -> list[dict]
    Each dict: {'assignment': [(shape_idx, quad_idx, orient_idx), ...] x4}

Usage:
    python test_solvers.py          # run all tests
    python test_solvers.py -v       # verbose
"""
from __future__ import annotations
import sys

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

# ── Orientation tables for verification ───────────────────────────────────────
# main.py's _ORIS is the canonical orientation list.
# v3/v2 use list-of-list, v4 uses bitmask — but all now return orient_idx
# that indexes into their own orientation table.  For verification we use
# each solver's own table to reconstruct visible cells.

# Per-solver orientation table + cell data
_SOLVER_ORI_TABLES = {
    'v2':    (v2._ALL_ORIS, v2.board_q, 'list'),    # orient = [0/1 x 9]
    'v3':    (v3._ALL_ORIS, v3.board_q, 'list'),
    'v4':    (v4._ALL_BMS,  v4.board_q, 'bitmask'),  # orient = 9-bit int
    'v5':    (v5._ALL_BMS,  v5.board_q, 'bitmask'),  # orient = 9-bit int
    'v6':    (v6.ALL_BMS,   v6.board_q, 'bitmask'),  # orient = 9-bit int
    'main':  (mn._ORIS,     None,       'main'),      # 9-bit MSB-first mask
    'final': (sf._ORIS,     None,       'main'),
    'fusion': (fus._ORIS,   None,       'fusion'),
    'rapid':  (rap._ORIS,   None,       'rapid'),
    'ultra':  (ult._ORIS,   None,       'ultra'),
    'tiny':   (tiny._ORIS,  None,       'ultra'),
}

# Cell data for main/final — need prime-encoded values for product verification
_PRIME_BY_CHAR = {'.': 1, 'E': 2, 'L': 3, 'Z': 5, 'G': 7, 'R': 11}
_MAIN_QUADS = [
    [_PRIME_BY_CHAR[mn.QUADRANTS[q][r][c]] for r in range(3) for c in range(3)]
    for q in range(4)
]
_FINAL_QUADS = sf.QUADS  # already prime-encoded
_FUSION_QUADS = fus.QUADS_PRIME  # already prime-encoded
_RAPID_QUADS = rap.QUADS_PRIME  # already prime-encoded
_ULTRA_QUADS = ult._QUADS       # already prime-encoded


def _verify_solution(solver_name: str, sol: dict, target_int: int) -> bool:
    """Check that a solution actually satisfies the target (prime-product)."""
    oris, cells_q, fmt = _SOLVER_ORI_TABLES[solver_name]
    prod = 1
    for si, qi, oi in sol['assignment']:
        orient = oris[si][oi]
        if fmt == 'list':
            # orient is a list of 0/1
            for i in range(9):
                if orient[i] == 1:
                    prod *= cells_q[qi][i]
        elif fmt == 'bitmask':
            # orient is 9-bit int, bit i = 1 means visible (LSB-first)
            for i in range(9):
                if (orient >> i) & 1:
                    prod *= cells_q[qi][i]
        elif fmt == 'main':
            qcells = _MAIN_QUADS if solver_name == 'main' else _FINAL_QUADS
            for p in range(9):
                if orient & (1 << (8 - p)):
                    prod *= qcells[qi][p]
        elif fmt == 'fusion':
            qcells = _FUSION_QUADS
            for p in range(9):
                if orient & (1 << (8 - p)):
                    prod *= qcells[qi][p]
        elif fmt == 'rapid':
            qcells = _RAPID_QUADS
            for p in range(9):
                if orient & (1 << (8 - p)):
                    prod *= qcells[qi][p]
        elif fmt == 'ultra':
            qcells = _ULTRA_QUADS
            for p in range(9):
                if orient & (1 << (8 - p)):
                    prod *= qcells[qi][p]
    return prod == target_int


# ── Physical solution identity (solver-independent canonical form) ────────────

def _phys_table(name):
    if name in ('v2', 'v3'):
        M = v2 if name == 'v2' else v3
        tab = [[sum(b << i for i, b in enumerate(o)) for o in sh]
               for sh in M._ALL_ORIS]
        return tab, False
    if name in ('v4', 'v5'):
        M = v4 if name == 'v4' else v5
        return M._ALL_BMS, False
    if name == 'v6':
        return v6.ALL_BMS, False
    M = {'main': mn, 'final': sf, 'fusion': fus, 'rapid': rap,
         'ultra': ult, 'tiny': tiny}[name]
    return M._ORIS, True


def _physical_key(name, sol):
    """Canonical tuple of 4 LSB-first quadrant masks (independent of the
    solver's own orientation-index ordering / bit order)."""
    bms, msb = _phys_table(name)
    masks = [0, 0, 0, 0]
    for si, qi, oi in sol['assignment']:
        m = bms[si][oi]
        if msb:
            m = sum(1 << p for p in range(9) if (m >> (8 - p)) & 1)
        masks[qi] = m
    return tuple(masks)


# ── Animal primes ─────────────────────────────────────────────────────────────

E, L, Z, G, R = v3.Elephant, v3.Lion, v3.Zebra, v3.Gazelle, v3.Rhino

# ── Test targets ──────────────────────────────────────────────────────────────

TEST_CASES: list[tuple[str, int, dict | None, int | None]] = [
    # (description, prime-product int, dict form, expected count or None)

    # Default
    ("default (3E 1L 1Z 2G 1R)",
     E**3*L*Z*G**2*R, {'E':3,'L':1,'Z':1,'G':2,'R':1}, 13),

    # Varied
    ("2E 2L 1Z 2G 1R", E**2*L**2*Z*G**2*R, {'E':2,'L':2,'Z':1,'G':2,'R':1}, 23),
    ("3E 3G 1R",        E**3*G**3*R,        {'E':3,'G':3,'R':1},              5),
    ("1E 1L 2Z 2G 2R",  E*L*Z**2*G**2*R**2, {'E':1,'L':1,'Z':2,'G':2,'R':2}, 9),
    ("2E 1L 1Z 1G 3R",  E**2*L*Z*G*R**3,    {'E':2,'L':1,'Z':1,'G':1,'R':3}, 20),
    ("4E 1L 1Z 1G 1R",  E**4*L*Z*G*R,       {'E':4,'L':1,'Z':1,'G':1,'R':1}, 7),
    ("1E 2L 2Z 1G 2R",  E*L**2*Z**2*G*R**2, {'E':1,'L':2,'Z':2,'G':1,'R':2}, 29),
    ("2E 2L 2Z 2G",     E**2*L**2*Z**2*G**2,{'E':2,'L':2,'Z':2,'G':2},       12),
    ("2E 2L 2G 2R",     E**2*L**2*G**2*R**2,{'E':2,'L':2,'G':2,'R':2},       14),
    ("3L 3G 2R",         L**3*G**3*R**2,     {'L':3,'G':3,'R':2},              3),
    ("1E 3L 1Z 2G 1R",  E*L**3*Z*G**2*R,    {'E':1,'L':3,'Z':1,'G':2,'R':1}, 24),
    ("2E 1L 2Z 1G 2R",  E**2*L*Z**2*G*R**2, {'E':2,'L':1,'Z':2,'G':1,'R':2}, 24),

    # Minimal
    ("1E 1L 1Z 1G 1R (min)", E*L*Z*G*R, {'E':1,'L':1,'Z':1,'G':1,'R':1}, 53),
    ("all-empty target",      1,
     {'E':0,'L':0,'Z':0,'G':0,'R':0}, 0),

    # Zero-solution
    ("8E",          E**8,     {'E':8},       0),
    ("5G 3R",       G**5*R**3,{'G':5,'R':3}, 0),
    ("4E 2L 2G",    E**4*L**2*G**2, {'E':4,'L':2,'G':2}, 0),
    ("1Z (tiny)",   Z,        {'Z':1},       0),
    ("1E 1L (tiny)",E*L,      {'E':1,'L':1}, 0),

    # Single-animal
    ("3E",  E**3, {'E':3}, None),
    ("2R",  R**2, {'R':2}, None),
    ("4G",  G**4, {'G':4}, None),

    # Regression: counts >= 5 (main.py base-5 digit-carry false positives)
    ("5L",             L**5,            {'L':5},                     2),
    ("1E 5L",          E*L**5,          {'E':1,'L':5},               3),
    ("2E 5L 1G",       E**2*L**5*G,     {'E':2,'L':5,'G':1},         1),
    ("6G",             G**6,            {'G':6},                     2),
    ("2E 1Z 5G",       E**2*Z*G**5,     {'E':2,'Z':1,'G':5},         6),
    ("1E 1Z 1G 5R",    E*Z*G*R**5,      {'E':1,'Z':1,'G':1,'R':5},   2),

    # Heavy
    ("2E 2L 2Z 2G 2R", E**2*L**2*Z**2*G**2*R**2, {'E':2,'L':2,'Z':2,'G':2,'R':2}, None),
    ("3E 2L 1Z 3G 1R", E**3*L**2*Z*G**3*R,       {'E':3,'L':2,'Z':1,'G':3,'R':1}, None),
    ("1E 1L 3Z 1G 2R", E*L*Z**3*G*R**2,           {'E':1,'L':1,'Z':3,'G':1,'R':2}, None),
]

SOLVERS = {
    'v2': v2.solve,
    'v3': v3.solve,
    'main': mn.solve,
    'v4': v4.solve,
    'v5': v5.solve,
    'v6': v6.solve,
    'ultra': ult.solve,
    'fusion': fus.solve,
    'rapid': rap.solve,
    'final': sf.solve,
    'tiny': tiny.solve,
}


def run_tests(verbose: bool = False) -> bool:
    passed = 0
    failed = 0
    errors: list[str] = []

    print("=" * 70)
    print("  Hide and Seek — Cross-Validation Test Suite")
    print("=" * 70)
    print()

    for desc, tgt_int, tgt_dict, expected in TEST_CASES:
        # Call all solvers with dict form
        results = {}
        for name, fn in SOLVERS.items():
            results[name] = fn(tgt_dict)

        counts = {name: len(r) for name, r in results.items()}

        # Check 1: all counts agree
        unique_counts = set(counts.values())
        ok_cross = len(unique_counts) == 1
        count_val = unique_counts.pop() if ok_cross else -1

        # Check 2: expected count
        ok_expected = True
        if expected is not None:
            ok_expected = all(c == expected for c in counts.values())

        # Check 3: verify each solution satisfies the target
        ok_verify = True
        bad_verify = []
        for name, sols in results.items():
            for i, sol in enumerate(sols):
                if not _verify_solution(name, sol, tgt_int):
                    ok_verify = False
                    bad_verify.append(f"{name}[{i}]")

        # Check 4: every solver returns the exact same physical solution set
        ok_same = True
        bad_same = []
        ref_keys = set()
        ref_solver = None
        for name, sols in results.items():
            keys = [_physical_key(name, sol) for sol in sols]
            if len(keys) != len(set(keys)):
                ok_same = False
                bad_same.append(f"{name}:duplicate")
            if ref_solver is None and name == 'v6':
                ref_solver = 'v6'
                ref_keys = set(keys)
        for name, sols in results.items():
            keys = {_physical_key(name, sol) for sol in sols}
            if keys != ref_keys:
                ok_same = False
                bad_same.append(f"{name}:{len(keys)}vs{len(ref_keys)}")

        # Verdict
        ok = ok_cross and ok_expected and ok_verify and ok_same
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        else:
            failed += 1
            parts = []
            if not ok_cross:
                parts.append(f"count mismatch: {counts}")
            if not ok_expected:
                parts.append(f"expected {expected}")
            if not ok_verify:
                parts.append(f"bad: {bad_verify[:5]}{'...' if len(bad_verify)>5 else ''}")
            if not ok_same:
                parts.append(f"set mismatch: {bad_same[:5]}")
            errors.append(f"  {desc}: {'; '.join(parts)}")

        if verbose or not ok:
            print(f"  [{status}] {desc}")
            print(f"         count={count_val if ok_cross else counts}")
            if not ok:
                for e in errors[-1:]:
                    print(f"         {e}")
            print()
        else:
            print(f"  [PASS] {desc}  ({count_val} solutions)")

    # Summary
    print()
    print("=" * 70)
    total = passed + failed
    print(f"  {passed}/{total} tests passed, {failed} failed")
    if errors:
        print("\n  Failures:")
        for e in errors:
            print(e)
    print("=" * 70)
    return failed == 0


if __name__ == '__main__':
    verbose = '-v' in sys.argv
    ok = run_tests(verbose)
    sys.exit(0 if ok else 1)
