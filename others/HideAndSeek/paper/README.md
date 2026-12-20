# Manuscript package: Prime-Product Lifting for Multiset-Target Meet-in-the-Middle Search

This directory contains the arXiv-style preprint, the encoding-ablation code, and the raw logs referenced by the paper. The manuscript follows the prime-product thread in order: Section 3 introduces the lift, Section 4 optimizes the MITM join with it, Section 5 examines its consequences for understanding and implementation, including what remains hand-computable on paper, and Section 6 reports verification, ablation, and performance limits.

## Contents

- `main.tex` — self-contained LaTeX source (no external figures or bibliography files).
- `main.pdf` — local build artifact (23 pages); not committed to this repository and not part of the arXiv source package. Build it from `main.tex` as described below.
- `arxiv_submission.md` — arXiv metadata, author/ORCID notes, reference audit, and pre-submission checklist.
- `ablation_encoding.py` — pure-Python four-way encoding ablation (prime, packed32, packed64+SWAR, tuple).
- `ablation_results.json` — machine-readable output of the reported ablation run.
- `results/ablation.txt` — console output corresponding to `ablation_results.json`.
- `results/verify_proof.txt` — output of the independent verifier `verify_proof.py`.
- `results/test_solvers.txt` — output of `test_solvers.py` (31/31 passed).
- `results/lower_bound.txt` — output of `bench_lower_bound.py`.
- `paper_edu/` — Chinese-language manuscript source typeset for China Sciencepaper Online (中国科技论文在线, paper.edu.cn): `main.tex` and `README.md` with the required template adaptation and platform submission notes. The platform's official template/logo files and compiled PDFs are not redistributed in this repository (see `paper_edu/README.md`). It is independent of the arXiv version; nothing here changes `main.tex`.

## Building the PDF

Requires a LaTeX distribution with `pdflatex` and the packages loaded in the preamble (`tikz`, `pgfplots`, `tabularx`, `algorithm`, `algpseudocode`, `csquotes`, `microtype`, `hyperref`). From this directory:

```powershell
pdflatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error -file-line-error main.tex
```

Run `pdflatex` twice so that cross-references settle. `latexmk` is not required.

## Reproducing the reported results

Run from the repository root (`others/HideAndSeek`) with the project virtual-environment interpreter (CPython 3.14.5 on the reported machine):

```powershell
.venv\Scripts\python.exe verify_proof.py
.venv\Scripts\python.exe test_solvers.py
.venv\Scripts\python.exe bench_lower_bound.py
.venv\Scripts\python.exe paper\ablation_encoding.py
```

The first two scripts are deterministic and were re-run during the final consistency check; their outputs match the saved logs byte-for-byte. The ablation script overwrites `paper/ablation_results.json`; because it reports microsecond timings, a fresh run may shift absolute numbers and paired ratios relative to Tables 4–7 and Figure 1. The reported JSON and log come from the earlier four-variant run; a full re-measurement is deferred to a later revision. The structural decomposition in Section 6.6 uses filter selectivity, key widths, and component counts rather than new timing figures.

## Implementation notes

- `ablation_encoding.py` uses only the Python standard library and loads `solve_final.py` explicitly from source via `importlib`, so the compiled `.pyd` extension in the parent directory cannot shadow the pure-Python implementation.
- All four encodings share the same orientation and placement tables and the same meet-in-the-middle dataflow. Correctness is checked against the prime solver on all 1,103 reachable targets for packed32 and packed64+SWAR, and on a deterministic 39-target sample for tuples; tuple exactness is also immediate from its componentwise construction, so the sample is an implementation check.
- The companion `bench_lower_bound.py` intentionally imports the artifact's modules normally; on the reported machine the compiled extensions shadow the source for `final`, `rapid`, and `v6`, as noted in Section 6.2 of the paper.
- `verify_proof.py` enumerates placements cell by cell without prime products and checks orientation completeness, prime-encoding injectivity, exhaustive counts, solution-set equality across solver variants, and minimality facts.

## Citation context

The evaluation instance is reconstructed from SmartGames' *Hide & Seek Safari* (packaged as *Safari Hide & Seek*, SKU SG 101, 2005, designed by Raf Peeters); see the official archive at <https://smartgames.eu/uk/smartgames-archive> and the designer's notes at <https://smartgamesandpuzzles.com/hide-and-seek.html>. The commercial puzzle has 3,072 rotation-only placements and 48 challenges; the paper's reflection-augmented evaluation instance has 12,288 placements.

The evaluation artifact is the public repository `boltomli/PicatEuler`, directory `others/HideAndSeek`. The original prime-product solver dates to commit `f78109b` (4 December 2016); the reported artifact state is commit `59c9e1d` (18 December 2026).
