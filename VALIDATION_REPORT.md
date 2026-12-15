# Validation report — selected recorded evidence

Date: 15 December 2026. Release candidate 2.1.0rc1. This report summarizes recorded development and terminal results, not a new independent execution or a full raw-data archive.

## Scientific validation before packaging
| Experiment | Recorded result | Scope |
|---|---|---|
| 13C.4 | 44/44 checks | Independent sequence checks, 4 datasets, 6 queries |
| 13D.4 | 60/60 checks | Selected annotation comparisons; 242 TP, 0 FP, 0 FN |
| 13E.6C.6 | 529/529 checks | Batch regression suite |
| 13F.3F | 96/96 checks | Visualization containment |
| 13F.5B | 42/42 checks | Selected biological feature comparisons |
| 13F.6B/C | 132/132 checks | Image export checks |
| 13F.7B | 16/16 checks | Regression fingerprints and baseline comparisons |

References included E. coli ASM584v2, S. cerevisiae R64 and A. thaliana TAIR10, plus synthetic fixtures. These are selected historical checks, not independent samples of universal accuracy. The last consolidated historical ledger was 3275/3286 checks; subsequent packaging checks are not added to it here.

## Cross-platform extraction (14F)
E. coli U00096.3:10000–19000, 9001 bp, 24 annotation records. Seven selected comparisons passed, including normalized DNA identity and annotation/report equality between Windows and WSL. DNA SHA256: `a4a92c72bc167708d1c114b2f81c5a1660116a26fe4c9b0f9a606c9c1cf02fac`. FASTA byte sizes differed with line endings. This comparison used the earlier wheel before the visualization-only correction.

## Final corrected wheel (14G.1)
Wheel SHA256: `46B4E15673195055D47C3D2FD4BACA38F7AB29C028CF0BBC5861E5AE79F4D80B`.

Visualizer SHA256 (source, wheel member and installed Windows/WSL module): `DE6B49F8AF015321FD43184FD6F90347A3837FC74020D299BAD0B84BDD8E07E0`.

An older visualizer persisted in build artifacts. Moving stale build artifacts aside, rebuilding and verifying the wheel member resolved the mismatch. Final Windows plot exited 0; final WSL installation, sequence and plot exited 0, pip check found no broken requirements. Synthetic chr1:10–50 returned 41 bp and two annotation records. Windows PNG 46924 bytes; WSL PNG 53577 bytes. Pixel equivalence was not tested. Final WSL smoke test: 15/15 selected observations. Final Windows dependency check after the last reinstall was not included in the supplied excerpt.

## Performance evidence (historical CLI)
13E.7: 51 configurations across three modes, 51 warmups and 255 measured runs. Sum of per-configuration median times: sequence 2.9933 s, annotation 12.9973 s, combined 20.8853 s. These are aggregate medians, not elapsed time for a single job. Specialized modes perform less work; this is not a comparison against external tools. Peak RAM was not measured. Earlier stress testing included 8000 yeast queries. No universal capacity or speed guarantee is implied.

Raw logs, benchmark manifests and development records should be retained separately. No new consolidated test total is claimed for the final wheel.
