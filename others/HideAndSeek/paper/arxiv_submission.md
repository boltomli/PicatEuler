# arXiv submission checklist and metadata

Checked on 19 December 2026 against the official arXiv help pages listed at the bottom of this file.

## Source package

- Upload `paper/main.tex` as the main LaTeX source. It is self-contained: the algorithm, tables, and the pgfplots figure are inline (no external figure files).
- Do **not** include `main.pdf`, `main.aux`, `main.log`, `main.out`, or the ablation scripts in the main source package. The scripts and logs can remain available through the public repository; use arXiv auxiliary files only if separate bundles are desired.
- Local compile check: pdfLaTeX, 23 pages, 8 tables, 1 figure, no undefined citations or references.
- arXiv currently supports TeX Live 2023 and TeX Live 2025 (2025 is the default). The source uses standard TeX Live packages (including TikZ/pgfplots and algorithm/algpseudocode); a local pdfLaTeX compile succeeds, but availability on arXiv's TeX Live images was not independently tested. Check the arXiv-compiled PDF before finalizing.

## Metadata fields (copy-paste ready)

**Title:** Prime-Product Lifting for Multiset-Target Meet-in-the-Middle Search: Exactness, Ablations, and Limits

**Authors:** Song Li (Independent Researcher)

**Abstract** (pure ASCII, 1896 characters; arXiv limit is 1920):

A multiset-target placement problem asks for configurations whose visible-type count vector equals a query vector. We follow this representation through three stages: introduction, optimization of meet-in-the-middle (MITM) search, and consequences for understanding and implementation. The representation is the prime-product lift phi(c)=prod_i p_i^{c_i}. Unique factorization makes phi an injective monoid homomorphism and order embedding: a partial placement is feasible exactly when its product divides the target product, and the residual vector is the exact quotient. We prove these facts and use them to optimize the MITM join: precompute partial products, filter right configurations by divisibility before insertion and left configurations before probing, and read the residual key directly from the quotient. One code serves as feasibility certificate and hash key, and its quotient as complement; the core implementation needs no field layout, guard bits, or borrow bookkeeping. On a four-piece stencil-placement instance (12,288 placements, 1,103 reachable targets), exhaustive checks on every target agree with two alternative exact encodings, and a tuple encoding agrees on a 39-target sample. For uncached queries, prime-product MITM has a median latency of 80.8 microseconds, versus 98.0 for hand-optimized guard-bit (SWAR) packing, 158.2 for unfiltered base-32 packing, and 750.3 for tuples (paired median ratios 1.22x, 1.94x, 9.06x). A structural decomposition separates integer packing, early filtering, and key width. Limits are explicit: cached floors, cold start, and the 1,103-key bound are representation-independent; removing prime products preserves exactness and MITM structure. Prime-factorization multiset keys are classical; we contribute the filter-and-join formulation, full verification, and an ablation separating constant-factor gains from lower-bound necessity.

**Comments:** 23 pages, 8 tables, 1 figure; code and verification artifacts available at https://github.com/boltomli/PicatEuler/tree/master/others/HideAndSeek

**Primary category:** cs.DS (Data Structures and Algorithms). A cross-list such as cs.DM is optional and should depend on the intended audience.

**ORCID and homepage:** ORCID 0009-0001-2286-7524 and https://github.com/boltomli are printed in the PDF and can be entered in the corresponding account/profile fields. Linking ORCID to the arXiv account is encouraged but not required by arXiv.

**Report number:** not applicable (no institutional report number).

**License:** choose during submission. The license is irrevocable for that version; arXiv offers its own distribution license and Creative Commons options such as CC BY 4.0.

## Email and author information

- arXiv requires a registered author account with a verified email address, and requires complete author names and affiliations in the metadata and in the paper. Anonymous submissions are not accepted.
- arXiv's submission metadata has no author-email field, and arXiv does not require an email address to be printed in the PDF. Printing one is allowed, but this manuscript does not print an author email address.
- The title block prints only the author name, affiliation, homepage, and ORCID. Contact is through the arXiv submitting account, whose address is not printed in the paper and is shown only through the logged-in `[view email]` link.
- The submitter account email should be an address the author can access for arXiv confirmation and correspondence.

## Reference audit (19 December 2026)

After cleanup the bibliography has 20 entries, all cited in the text; there are no uncited or undefined entries.

| Reference group | Check | Result |
|---|---|---|
| 8 retained DOI-bearing references (11 audited before cleanup) | Crossref API metadata, authors, journal/book, volume, pages | All resolve; authors, venue, year, volume, and pages match (Crossref adds "Special Feature" to the Diffie-Hellman title) |
| Knuth (2000), Tarau (2008) | arXiv abstract pages `cs/0011047`, `0808.2953` | Both resolve; Tarau v4 dated January 2009 |
| xcover | PyPI JSON API and release history | Package resolves; updated to version 0.2.6 (2 June 2026) |
| Scipython blog post | Direct page fetch | Reachable; title and 1 February 2018 date match |
| Andersen blog post | Direct fetch and redirect | `https://dotat.at/:/HKNOL` redirects to `https://wiredream.com/anagram-fun/`; canonical URL now used; 27 October 2026 date matches |
| SmartGames and Raf Peeters | Archive page, packaging image, design notes | Archive lists Hide & Seek Safari, SG 101, Classic Games, Discontinued; packaging shows ages 7-99, 1 player, 48 challenges; design notes report four tiles, 3,072 placements, 48 challenges, and 2005 |
| GitHub artifact | Repository page and local Git history | Repository tree resolves; commits `f78109b` (4 December 2016) and `59c9e1d` (18 December 2026) exist, and `59c9e1d` is contained in `origin/master` |

Changes made during this audit: the paper abstract was shortened to fit arXiv's 1920-character metadata limit (1896 ASCII characters in the metadata version); Shannon, Fredman-Komlos-Szemeredi, and Carter-Wegman were removed as uncited; Papadakis was cited in the prime-encoding prior-art discussion; xcover was updated from 0.2.4 to 0.2.6; and the Andersen link was changed to its canonical destination.

## Official sources consulted

- Metadata fields, abstract limit, ASCII requirement, author format: https://info.arxiv.org/help/prep.html
- Account email requirement: https://info.arxiv.org/help/registerhelp.html
- Submitter email protection: https://info.arxiv.org/help/email-protection.html
- ORCID linking: https://info.arxiv.org/help/orcid.html
- TeX source submission rules: https://info.arxiv.org/help/submit_tex.html
- Supported TeX Live versions: https://info.arxiv.org/help/faq/texlive.html
- License choices: https://info.arxiv.org/help/license/index.html
- Submission agreement: https://info.arxiv.org/help/policies/submission_agreement.html
