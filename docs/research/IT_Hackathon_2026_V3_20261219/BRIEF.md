# Research brief (shared by all research subagents)

## Problem (IT Hackathon 2026, fabric nesting)
- One sheet 6000 x 1500 mm. A "kit" (bộ) = a fixed multiset of piece types (each type: simple polygon 3–256 vertices, or a circle with radius). Up to 30 types, up to 40 pieces per kit.
- Goal: place as many COMPLETE kits as possible (an incomplete kit counts 0). Pieces may be rotated by any angle, NO mirroring, no scaling. Every pair of pieces must be >= 1 mm apart (true geometric distance; circles exact). Pieces may touch the sheet border (inside [0,L]x[0,W]).
- 120 s wall clock per case (we assume 3 CPUs). Output must be valid or the case scores 0. Score per case = n (number of kits) / equivalently waste area.

## Our current best engine: HYBRID V1 (repo D:\.Code\ITHackPackingSolver, read-only for you)
- Two branches run in parallel on 3 CPUs, best valid layout wins:
  1. Block branch ("ULTIMATE Final", experiments/hybrid_v1/frozen/solver/parity_i1/parity_i1.py + helpers): Sparrow (JeroenGar/sparrow, Rust, jagua-rs collision engine, separation/compaction with guided local search) builds compact "blocks" of k kits (k=1..4+), a knapsack/DP chooses a combination of blocks along the 6000 mm strip, 180° flips to interlock, slide blocks together, then an n+1 strip is "squeezed" (Sparrow compression + an analytic-gradient overlap minimizer with multi-start) to try to fit one more kit. Extra tail/extension heuristics (heterogeneous maxrect bands, disk patterns).
  2. Tile branch (VinhTg's TileSqueeze, experiments/hybrid_v1/frozen/vinh/algorithms/tile_layout.py): Sparrow (spyrrow binding) finds a dense "tile" (a strip of a few kits of full sheet height), repeats it along the length using measured pitch, adds a secondary tile at the end, then squeezes an n+1 strip if within 2% excess.
  - CPU split: block branch gets 2 CPUs if kit has <=8 pieces or total vertices*qty > 1800, else 1 CPU (tile gets the rest).
- Full results (5,010 cases, 1 run each): results/hybrid/full5010/REPORT.md, rows.jsonl. Per-case cross-solver comparison: results/landscape/cases.csv and families.csv (columns: H = our n, G2 = our older solver, VinhTg, Minh, Thanh96, Thanh8, dpvinh = other teams' public per-case results, deficit = best_other − H).
- Development history and what was tried: README.md, docs/DEVELOPMENT.md, docs/EXPERIMENTS.md, results/hybrid/stability/REPORT.md (260 cases where V1 lost; frame/"khung U" analysis), results/hybrid/rust_r1/REPORT.md.

## Datasets
- BTC1000: official public training set (bench/data/btc/*.json). Garment patterns, 6–16 types, 9–40 pieces/kit, mostly concave.
- NestBench-4100 (bench/work/thanh/NestBench-4100): BoundStress-1000 (10 families lt_*: chenh_kich_thuoc = huge U/C frames + tiny 1 mm-thick triangles; tron_khe_1mm = circles needing exactly 1 mm gaps; tron_trong_rap_L = circles + L shapes; rap_trai_phai = left/right mirrored pattern pairs (mirroring forbidden); bien_nhieu_dinh = 256-vertex boundaries; xoay_cheo = one tilted rectangle; dinh_thang_hang = collinear-vertex polygons; luoi_tron = circle grids; rang_long = interlocking teeth; nhieu_loai = 30 types), Syn-Morph-1000 (8 families), Syn-Adv-2000 (8 adversarial families: LNK_82PCT_DENSITY_CLIFF, LNK_DIRECT_TRIG_HIGH_VERTEX, LNK_MULTI_SCALE_CIRCLES_CONCAVE, LNK_LONG_THIN_SWARM_360, DPV_NON_90_ANGLE_TRAP, DPV_OUTWARD_SIMPLIFY_SERRATION, DPV_POLYLABEL_THIN_CAVITY_TRAP, DPV_MANY_TYPES_NFP_EXPLOSION), Syn-Disk-100 (5 pure-circle families). Generators: bench/work/thanh/NestBench-4100/*/generate_*.py.

## Where V1 loses badly (from results/landscape)
- lt_chenh_kich_thuoc (U/C frames + slivers): 13 cases lose >=2 kits; e.g. _053 V1 28 vs dpvinh/Thanh-v8 36; _040 V1 19 vs G2 24; _090 20 vs 24. Rust variant R1 (zone compaction) reached 24 on _040/_090 but hurt circle cases.
- lt_tron_trong_rap_L (circles + L shapes): 11 cases lose >=2 (VinhTg, dpvinh, Thanh8 better on ~20 cases each).
- lt_rap_trai_phai (mirrored pairs): VinhTg better on 17/91 (6 by >=2 kits).
- lt_bien_nhieu_dinh (high-vertex): G2 better on 26/91.
- BTC: V1 ≈ VinhTg (19,217 vs 19,237; V1 had one 120.86 s timeout costing 24 kits). Small-n BTC cases (n<=10) lose 1 kit to VinhTg in several cases.
- Syn-Morph WEIRD_STAR / HIGH_VERTEX_CURVED small-n cases lose 1 of 6–9 kits to G2/Minh (11–14% relative).
- In most heavy losses the block branch had only 1 CPU (the other 2 went to tile) while the winner (G2, Minh) used 3 CPUs for a block approach.

## Hard rules for you
- Do NOT copy code, patches or constant tables from other teams' repos (minhkoytech, dpvinh30092005, VinhTg (except what is already vendored in our repo), ChiThanh-07): they have no license. Ideas and published facts only, cite file+commit+line when you describe a technique.
- Do not modify anything under D:\.Code\ITHackPackingSolver except your own output file.
- Do not run heavy CPU jobs (a benchmark is running on this machine). Web fetches and reading files are fine.
