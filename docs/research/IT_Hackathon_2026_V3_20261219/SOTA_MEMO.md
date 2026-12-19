
# SOTA memo: ideas to fix the weak families (HYBRID V1)

Date: 2026-12-19. Scope: BRIEF.md families, budget 120 s, 3 CPUs, Python + Sparrow/jagua-rs + small native kernels.

**Evidence policy.** "Cited" means I read the abstract or page at the link. "Estimate" is my own guess, not a measurement. Where I could not read a source, I say so. Two limits:

- The Kaggle Santa 2025 1st-place writeup returned no extractable text. For it I only know what the repo README at https://github.com/jcottaar/packing says (GA + GPU relaxation, per the team's SOTA doc).
- I found no published paper that beats Sparrow on strip packing under a comparable protocol. Two 2026 papers claim parity or small gains (section 7).

## 1. Findings that change the plan

1. **Allocate by family, not by kit size.** The brief says most heavy losses had 1 block CPU while the winners used 3. Fixing the scheduler is the cheapest gain and needs no new geometry (idea A).
2. **Pocket and cluster ideas are published only in small pieces.** Bennell, Scheithauer, Stoyan, Romanova and Pankratov ("Optimal clustering of a pair of irregular objects", https://eprints.soton.ac.uk/390813/1/JGO_optimal_20clusters_final.pdf) formalise the best pair cluster. It minimises container area, hull perimeter or hull area, with continuous rotation and a minimum distance. GeoNest (https://arxiv.org/abs/2609.38863, 2026-09) pairs failed polygons with residual pockets, finds which placed pieces block the insertion, and repairs only that bounded neighbourhood. It reports about +0.9% utilisation over a standalone solver, on circular-container knapsack. Neither paper targets our exact setting; both give a recipe to copy.
3. **Lattice theory is clean only for convex shapes.** Kuperberg and Kuperberg's double lattice gives density at least √3/2 for any convex body (https://link.springer.com/article/10.1007/BF02187800). The optimal one comes from inscribed parallelograms (local optimality: https://arxiv.org/abs/1509.02241). Our pieces are concave kits, so it is a parameterisation to search, not a theorem. A kit cluster is a rigid body; search for the best lattice of clusters.
4. **Sparrow already keeps exactness while being fast.** jagua-rs uses a fail-fast surrogate of inscribed circles ("poles") and segments ("piers") that is a *subset* of the shape, so it never inflates items (https://arxiv.org/html/2508.08341, section 7). This matters for idea F: outer simplification inflates items, and Sparrow's own design avoids that on purpose.
5. **Algorithm selection and portfolios have known limits.** A 2026 study of 1,500 MiniZinc instances (https://arxiv.org/pdf/2612.12967) finds that parallel runs often regress on a substantial fraction of instances. Its predictors lean on family information and simple hardness measures, and do not generalise to unseen families. Racing with a gate saved about 43% of worker occupancy at no loss in solved count (https://arxiv.org/html/2611.16543, MIP, not packing). Lindauer, Hoos and Hutter (https://ml.informatik.uni-freiburg.de/wp-content/uploads/papers/15-LION-ParallelAS.pdf) rank solvers and run the top n in parallel with per-core pre-solving schedules.

## 2. Ideas

Effort: S under 1 day, M 1 to 3 days, L over 3 days. "Gain" is my estimate in kits over the 260 loss cases, not a measurement.

### A. Family-gated CPU split (3 CPUs to the block branch for frame and circle-mix families)
- **What.** Replace the rule "block gets 2 CPUs if kit has at most 8 pieces or vertices×qty above 1800, else 1" with a rule on instance features: largest-piece area / sheet area, number of pieces under 1% of the median area, circle share, mirrored-pair count. Add a time-sliced fallback: both branches run for the first 25 s; the branch with the better incumbent (n and fill) takes the third CPU for the rest.
- **Helps.** lt_chenh_kich_thuoc, lt_tron_trong_rap_L, Syn-Morph small-n losses. The brief says winners G2 and Minh used 3 CPUs for blocks.
- **Evidence.** Brief (rows.jsonl) plus parallel-portfolio work above. No packing-specific paper found.
- **Effort.** S. Python only.
- **Risk.** Low to medium. The tile branch wins on BTC and mirrored pairs. A gate that is too wide will cost those. Guard with leave-family-out cross-validation on the 5,010 runs and require a margin of at least 1 kit predicted before overriding the default.
- **Minimal experiment.** Offline, no new runs: from rows.jsonl take, per case, the (branch, CPU split) results that exist. If the data has only one split per case, run the 13 worst chenh_kich_thuoc cases with block=3 CPUs and tile=0 for 120 s, one at a time when the benchmark ends. Success: at least +2 kits on 6 of 13 and no loss on 20 control cases.

### B. Rigid "host+guest" cluster as one super-piece (cavity-first)
- **What.** For each frame (U/C/E/L) compute its cavities: convex hull minus polygon, split into pockets. Assign small pieces to pockets first, by area and inscribed-circle fit, using the pole-of-inaccessibility routine (the jagua-rs paper cites Agafonkin's polylabel). Solve a tiny Sparrow instance per pocket (host fixed, guests free, strip replaced by the pocket window, 1 mm gap), or a pure sampling search. Fuse the host and its accepted guests into one polygon (union plus 1 mm safe offset only on the hull side) and feed it to the existing block/tile pipeline as a single item. This changes the problem from "frames plus slivers" to "fat compound bodies", which Sparrow handles well.
- **Helps.** lt_chenh_kich_thuoc, e.g. _053 28 vs 36 and _040 19 vs 24, where slivers are 1 mm thick and drift into gaps between frames.
- **Evidence.** Pocket-then-repair logic in GeoNest (+0.9% utilisation, bounded repair neighbourhoods); cluster formalisation in Bennell et al. The brief's Rust R1 "zone compaction" reached 24 on _040/_090, which suggests the loss is structural (pieces not nested in cavities) and not search budget.
- **Effort.** M to L. Needs polygon union/offset (shapely is likely enough at this size) and a pocket-window Sparrow call.
- **Risk.** Medium. A fused body hides interlocks with other bodies. Keep the fused item as an alternative candidate in the existing portfolio; accept only if the fused kit's hull area is below the unfused kit's best-known packed area.
- **Minimal experiment.** Hand-run on _040 and _090 offline: build fused hosts with a 20-line shapely script, call the current tile branch with the fused items, compare n against 19 and 20.

### C. Frame dimer: 0°/180° interlock found by exact search, then tile
- **What.** For each large concave piece P, search angle θ (grid 1°, then refine) and offset on the NFP boundary of P and rotate(P, 180° + θ) for the placement minimising bounding-box area (or hull area). The tile branch then repeats the dimer along the strip. Cheap approximation: run Sparrow with two items only (strip height 1500, minimise length) for 5 to 10 s and take the pair as a rigid block.
- **Helps.** lt_chenh_kich_thuoc (U/C frames), rang_long (teeth), Syn-Adv LNK_LONG_THIN_SWARM_360. Frame interlock is where one arm sits in the other's cavity.
- **Evidence.** Bennell et al. (optimal pair clustering with rotation and a minimum distance). The brief says V1 already flips blocks by 180°, so the gain is in making the pair itself the unit rather than flipping a block after it is built.
- **Effort.** S for the two-item Sparrow route, M for NFP.
- **Risk.** Low. It is one more candidate.
- **Minimal experiment.** On 5 chenh_kich_thuoc cases, add the two-item dimer as a seed for the tile branch and compare pitch per kit.

### D. Double-lattice search over a rigid kit cluster (periodic fill, k = 1 or 2 clusters)
- **What.** Treat the kit (or the best Sparrow 1- or 2-kit cluster) as a rigid body S. Search for a lattice (u, v) for translates of S and a second copy rotated by 180° at offset w, for the minimal area per kit. Constraint: exact 1 mm gap, tested with the Rust collision engine. The search is 5 to 7 continuous parameters; run Nelder-Mead or CMA from many seeds, then lay as many full rows as fit in 6000 × 1500 and repair the ends (the tile branch already has an end-repair tile). Choose k by area per kit and end loss at the actual length.
- **Helps.** Large-n cases with one repeated multiset: BTC many-kit cases, lt_nhieu_loai, DPV_* with many kits. This is the "pitch" the tile branch measures empirically today. Gain is per-kit pitch precision times n, plus choosing 180° partners.
- **Evidence.** Kuperberg double lattice and its local optimality (links in section 1). Santa 2025: README of 1st place (GA over placements + GPU relaxation); 4th place used Sparrow plus hand edits (team's SOTA doc). Concave kit clusters have no proof; treat as a search.
- **Effort.** M to L. Needs a fast pair-distance kernel (Rust or numba) and a lattice evaluator.
- **Risk.** Medium. Lattice is only strong when the tile height equals the sheet width; otherwise rows do not tile. Always compare against the tile branch and keep the better.
- **Minimal experiment.** For 10 BTC cases where V1 loses by 1 kit to VinhTg, compute area per kit for the best double lattice vs the tile branch's measured pitch. If lattice pitch beats the tile pitch by at least 1% in 5 of 10, build it.

### E. Pairing complementary pieces to remove left/right and 180° waste
- **What.** Detect pieces of the same type and mirror-image types (rap_trai_phai) in the kit. For each pair (A, B) compute a rigid cluster by the dimer search of idea C, with B at 0° or 180°, since mirroring is forbidden. Score = area(A)+area(B) over cluster hull area. Replace the pair by one super-piece in Sparrow when the score exceeds a threshold such as 0.80. For pairs with a score below it, leave the pieces alone.
- **Helps.** lt_rap_trai_phai (VinhTg wins 17 of 91, 6 by at least 2 kits). Garment parts pair into near-rectangles.
- **Evidence.** Pair/group clustering is the classical device in nesting (e.g. polygon grouping before bottom-left, https://www.academia.edu/89359449/Extended_local_search_and_polygon_grouping_for_2D_irregular_strip_packing_problem; and Bennell et al. above). I did not find numbers for a mirrored-pair-forbidden case.
- **Effort.** S to M on top of C.
- **Risk.** Low to medium. Clustering locks decisions early; keep the unclustered run as the other candidate.
- **Minimal experiment.** On the 6 cases lost by at least 2 kits, run the tile branch with clustered pairs; compare.

### F. Circle kernel: exact hex/staggered rows and pocket fill
- **What.**
  1. Circle-only and circle-grid kits: compute exact centre distance d = r_i + r_j + 1 mm; for equal circles use hex rows with row pitch (√3/2)·d and an offset of d/2, trying both row axes (along 6000 or along 1500) and a shift to use the sheet edge (circles may touch the border). Count exactly, with a one-line formula. This is the optimal density π/√12 for equal circles in the plane (Thue), so only edge effects remain.
  2. Circle in L pockets: a circle of radius r fits at point p iff p is inside the polygon and the distance from p to the polygon boundary is at least r + 1. Compute a distance field of each L on a 0.5 mm grid with numpy and take the local maxima; place circles in descending radius, then re-validate by exact distance.
- **Helps.** lt_tron_khe_1mm, luoi_tron, lt_tron_trong_rap_L (11 cases lose at least 2 kits), Syn-Disk, LNK_MULTI_SCALE_CIRCLES_CONCAVE.
- **Evidence.** Thue/Fejes Tóth hex density (https://en.wikipedia.org/wiki/Circle_packing); distance field = pole-of-inaccessibility idea already in jagua-rs. No benchmark numbers from a paper; the claim "Sparrow's sampling is weak on exact grids" is my inference and needs the experiment.
- **Effort.** S for hex grids, M for pocket fill.
- **Risk.** Low for hex (exact and checkable). Medium for pocket fill (rounding at 1 mm; keep 0.01 mm safety).
- **Minimal experiment.** Run the hex formula on the Syn-Disk-100 cases against current n. Any case where the formula's n exceeds V1's n is an immediate gain.

### G. Failure-aware local repair for the n+1 attempt
- **What.** The squeeze that tries to add one more kit moves the whole sheet. Instead: place the missing kit's pieces into the largest pockets (Pocket scan as in F), find the placed pieces that collide, free only those plus a radius (for example 2× the largest piece diameter), and call Sparrow separation on that subset with the rest fixed. Repeat with different pockets.
- **Helps.** Cases that lose exactly 1 kit (small-n BTC, WEIRD_STAR, HIGH_VERTEX_CURVED).
- **Evidence.** GeoNest (https://arxiv.org/abs/2609.38863): bounded fixed-item repair subproblems; about +0.9% utilisation under equal time; a graph policy picks the subproblem. I drop the learned policy.
- **Effort.** M. Needs a Sparrow entry with fixed items; check whether spyrrow exposes it (unverified).
- **Risk.** Low. Runs after the current pipeline, only if time remains.
- **Minimal experiment.** 20 cases lost by exactly 1 kit; give the repair loop the last 25 s and count recovered kits.

### H. Per-instance selector learned from the 5,010 runs (conservative)
- **What.** A small gradient-boosted model or a rule tree over about 15 cheap features (piece count, vertex count, area ratio, circle share, concavity, pair count). Target: best of {block-heavy, tile-heavy, balanced}. Override the default split only when the predicted gain is above a margin, validated leave-one-family-out.
- **Evidence.** Lindauer et al. above. The 2026 parallel-solver study warns that models rely on family labels and fail on unseen families, so require leave-family-out validation and a safe default.
- **Effort.** M. Risk medium. Subsumes A if the data supports it, so do A first.
- **Minimal experiment.** Fit on 4 of 5 data groups, test on the fifth; report regret vs the current rule.

### I. Outer-simplified solve plus exact re-compaction (high vertices)
- **What.** For polygons with 200+ vertices (lt_bien_nhieu_dinh, LNK_DIRECT_TRIG_HIGH_VERTEX, DPV_OUTWARD_SIMPLIFY_SERRATION): build a conservative outer polygon (offset by ε, then Douglas-Peucker with the check that the result still contains the original), run the block search on it, then restore exact shapes and run a short exact compaction. Outer simplification inflates items by roughly ε × perimeter, so choose ε from the 1 mm gap (for example 0.3 mm).
- **Helps.** G2 beats V1 on 26 of 91 lt_bien_nhieu_dinh cases.
- **Evidence.** The jagua-rs paper chooses *inner* surrogates because outer replacements lose quality; Sparrow's README lists a simplification setting I could not verify. Treat the benefit as unproven.
- **Effort.** M. Risk medium: inflated shapes may reduce n.
- **Minimal experiment.** Before building anything, measure iterations per second of Sparrow on 5 high-vertex cases with the original vs ε-simplified polygons. If the speed-up is under 1.5×, drop the idea.

## 3. Ranking (expected kits gained per effort)

| Rank | Idea | Families | Effort | Est. gain | Risk |
|---|---|---|---|---|---|
| 1 | A. Family-gated CPU split | chenh_kich_thuoc, tron_trong_rap_L | S | high (1 to 4 kits on 20 to 40 cases) | low-med |
| 2 | F1. Exact hex/staggered circle kernel | tron_khe_1mm, luoi_tron, Syn-Disk | S | high on disk families (0 to 5 kits) | low |
| 3 | C. Frame dimer (two-item Sparrow seed) | chenh_kich_thuoc, rang_long | S | medium (1 to 3 kits) | low |
| 4 | E. Mirrored-pair clustering | rap_trai_phai | S-M | medium (1 to 2 kits, 17 cases) | low-med |
| 5 | B. Host+guest fused cluster | chenh_kich_thuoc | M-L | high (3 to 8 kits on 13 cases) | medium |
| 6 | G. Local failure-aware repair for n+1 | small-n BTC, Syn-Morph | M | medium (1 kit on some cases) | low |
| 7 | D. Double-lattice search | large-n BTC, nhieu_loai | M-L | medium (0 to 2 kits) | medium |
| 8 | F2. Circle pocket fill in L | tron_trong_rap_L | M | medium | medium |
| 9 | H. Learned selector | all | M | low over A | medium |
| 10 | I. Outer-simplified solve | bien_nhieu_dinh | M | unclear | medium |

Gains are my estimates, not measurements. Rank 5 has the biggest upside but the least evidence, so run its minimal experiment before spending days on it.

## 4. Recommended sequence (no CPU-heavy work now)

1. Offline analysis from rows.jsonl for A (no runs). Then the measured experiments in A, F and C once the benchmark ends.
2. In parallel, write F1 (exact hex counting), because it is verifiable by the checker.
3. If C shows pitch gains, do E on top.
4. Run B's hand experiment on _040 and _090.
5. Leave D, H and I until A to C are measured.

## 5. Recent SOTA notes

- **Sparrow** (https://arxiv.org/abs/2509.13329, v4 2026-10-06): feasibility sequence, guided local search on collision weights, continuous position sampling with refinement (paper sections 7 and 8.1). Reported under its own protocol (20 minutes, 3 threads per the team's SOTA doc), so do not read its numbers as 120 s results.
- **Newer claims.** The geometry-aware RL paper (https://arxiv.org/abs/2606.10611) only slightly exceeds Sparrow on 4-polygon instances and shows a clear gap on 8 polygons. GeoNest (above) is a small gain on a different container. Neither is a drop-in improvement.
- **Santa 2025.** The transferable idea is a small repeating cell relaxed continuously, as in D. Not transferable: baked-in N-specific coordinates (the team's SOTA doc already says so).
- **Licensing.** Cottaar's repo is CC BY-SA 4.0 (README). Use ideas only, in line with the brief's no-copy rule.

## 6. Unverified points

- Whether spyrrow exposes fixed items and a sub-window (needed by B and G). Check the binding before design.
- Whether Sparrow's config has a polygon simplification setting. I recall one but did not confirm it in source.
- All per-family gains above. The only hard numbers are those in the brief.
