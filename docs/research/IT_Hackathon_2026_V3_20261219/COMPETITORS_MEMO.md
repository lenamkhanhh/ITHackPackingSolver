# Competitor techniques vs our hybrid_v1 (ideas only, no code copied)

Sources read (public GitHub, `main` on 2026-12-19): dpvinh30092005/ithackathon2026-fabric-nesting (`docs/ALGO.md`, `solver/src/**`), minhkoytech/it-hackathon-2026-nesting (`README.md`, `nest/blocks.py`, `nest/solve_sparrow.py`, `nest/sparrow_bridge.py`), VinhTg/xep-rap-song-song (`algorithms/tile_layout.py`, `docs/benchmark.md`), ChiThanh-07/IT-Hackathon-2026 (`nest9/`, `demo_ver_7/`, `IMPROVEMENT_LOG.md`, `RESEARCH.md`). Scratch copies were used for reading only. Nothing was run. None of the repos has a license, so this memo describes mechanisms and numbers, not code.

Limits of the evidence: no team publishes per-case layouts. Statements marked **[inferred]** come from instance geometry plus the team's documented method, not from seeing their layout. Statements marked **[read]** are cited from their files.

## 0. VinhTg: what changed since our frozen copy

Our vendored copy is commit `0f81bc0`. Latest `main` is `81fcd13`, three commits ahead. I compared the file lists and hashes. `algorithms/tile_layout.py`, `timed_layout.py`, `raster_layout.py` are byte-identical to our `experiments/hybrid_v1/frozen/vinh/algorithms/`. The three commits (`088aea1` rename to TileSqueeze, `672f08f` workflow sharding, `81fcd13` result files) touch only workflows, `README.md`, benchmark scripts, `docs/benchmark.md` and two `.jsonl` result files. No algorithm change. His published runs used 4 vCPU, `workers=1` case at a time, mean 110.9 s per case, max 114.7 s (`bench/work/comp/vinhtg/benchmark-luyen-tap-1000-2026-12-18.jsonl`; `docs/benchmark.md` line 21). The Tile branch in his runs therefore had about 4 CPUs. Ours has 1 or 2 CPUs (see section 2).

## 1. lt_chenh_kich_thuoc (U frames + slivers or nuts)

**Geometry (from the input JSON).**
- `_053`: kit = 1 `khung` (U frame, 8 vertices, bbox 844 x 567, wall 29 mm, area 55,680) + 1 disc r=129 + 22 "nut" circles r=1. Slot inside the U: 786 wide, 538 deep.
- `_089`: frame 1226 x 552, wall 68; disc r=170; 14 nuts r=1.
- `_022`: frame 1207 x 630, wall 97 (area 220,481); 11 triangles 222 x 1.001 (area 111 each).
- `_050`: frame 1221 x 647, wall about 100 (area 161,772); 10 triangles 235 x 1.
- The frame is the only large piece. Its bbox area (for `_022` 760k mm2) times our kit count (16) is already 12.2M mm2, more than the 9M mm2 sheet. So even our layouts interlock frames. Everything else in the kit (nuts, discs, slivers, total under 15% of the kit area on `_022`, and tiny on `_053` nuts) is filler that fits in leftover space.

**What the winners do [read + inferred].**
1. **dpvinh** places pieces with exact NFP bottom-left-fill (`docs/ALGO.md` lines 126-197; `solver/src/place/blf.cpp`, `nfp.cpp`). Free region = IFP minus the union of NFPs of placed parts; candidates are the region's vertices, taken in (x,y) order (ALGO.md lines 147-170). Holes of the NFP union are kept (only holes under 100 mm2 are dropped, line 139), so a point inside another frame's slot, or in a thin channel between two frames, is a legal candidate. Rotations are the 4 input-aligned angles (`in4`, line 176 table). **[inferred]** For U frames this finds "threading" poses: one arm of a frame slid into the slot of another, or a frame rotated 90 degrees with its arm lying across another frame's slot. Random-sample optimisers (Sparrow) almost never hit these, because the feasible pose set is a narrow slot, 1 mm of play out of hundreds. This is the most likely reason dpvinh and Thanh v8 reach 36 on `_053` while Sparrow-based blocks (ours 28, VinhTg 32 with workers=1) stall.
2. dpvinh also treats kits as a pool: "Set labels are assigned only at output" (ALGO.md line 129; section 6 line 325 sorts copies by (x,y) and cuts them into kits). So N frames, N discs and 22N nuts are one packing problem; no kit needs spatial locality. Our block approach builds blocks of k whole kits, which forces nuts and slivers to stay close to their own frame.
3. **Thanh nest9** goes further with host/guest separation. `nest9/specialize.py` lines 25-35 (read): if any circle has r <= 12, the tiny circles are removed from the instance ("guests"), the remaining pieces ("hosts") are packed by the cached-NFP raster solver, then `cavities.py` (`attempt`, `inject`) drops the tiny circles into free space using an image distance transform and a true center-to-boundary check (clearance >= r + 1.001). It retries with 1, 2, 3 fewer host kits if the guests do not fit (`cavities.py` last lines). **[inferred]** For `_053` and `_089` this reduces the problem to packing 2 pieces per kit (frame, disc) and nuts are free.
4. Thanh v8 (`demo_ver_7/solver_v8.py`) runs C++ `nest8.cpp` with pocket detection (`detectPockets`, line 235 of `nest8.cpp`) and host-guest pairing: a guest circle of radius g goes to a host whose best inscribed pocket radius is at least g + 1.001 + 0.5 (`nest8.cpp` lines 356-369, `ORDER_MODE=3`). Frame slots are exactly such pockets.

**For slivers (`_022`, `_050`)**: no source describes a sliver rule. The U slot of a 1207 x 630 frame is 1013 x 533, so slivers fit in any cavity or channel; the host-guest decomposition in point 3 applies unchanged. **[inferred]**

## 2. lt_rap_trai_phai (17 of 91 cases VinhTg wins)

Geometry (`_009`): `phai` and `trai` are exact mirror images, 190 x 187, 6 vertices each, one wedge notch (121..190, 62..175). Kit = 2 + 2. Notches interlock with 180-degree rotated copies in the same chirality. Fill is about 88%.

Evidence that this is mostly compute, not a new technique:
- In all 17 cases our own Tile branch value equals H or is within one kit (`cases.csv`: `_009` tile=70, H=70, VinhTg=73; `_033` 76/76 vs 79; `_064` 49/49 vs 51). The Tile branch is VinhTg's algorithm (`algorithms/tile_layout.py`).
- In 16 of the 17 cases our block branch had 2 CPUs, so the tile branch had 1. VinhTg's tile code uses `workers = os.cpu_count()` for tile search and splits the squeeze into parallel regions (`tile_layout.py` lines 288-289, 349-368; `timed_layout.py` line 109: `cpu_count()-1`), on 4 vCPU. His Tile branch had 4x the CPU of ours.
- His time split: 60% of the tile budget goes to finding the dense main tile (`tile_layout.py` lines 385-387, comment says 25 < 40 < 55 < 70 s tested on 32 sets), the rest to secondary tiles and squeezing the whole n+1 line in parallel regions.
- In these 17 cases dpvinh is above us in 4 and Thanh v8 in 4; they tie or lose in the others. So the 17 losses are specific to VinhTg's tile search.


## 3. lt_tron_trong_rap_L (circles + U shapes)

Geometry (`_008`): `rap` is a U (288 x 413, walls 67, slot 154 wide x 339 deep) plus 2 discs of r=76 (diameter 152). In 46 of 91 family files, **slot width = disc diameter + 2.000004 mm** (computed over all 91 inputs: `_046` slot 112.000004 vs dia 110; `_084` 120 vs 118). That is a gap of 1.000002 mm per side. Our 5 largest deficits against the best other solver (`_008` -5, `_046` -4, `_084` -3, `_064` -2, `_078` -2) are all in this exact-fit group. (Other 2-kit losses such as `_025`, `_071`, `_073` have a different shape, which I did not analyse.)

What this means [inferred from geometry + gap constants]:
- Putting a disc into a slot is only legal with a gap below 1.000002 mm. dpvinh inflates by 0.501 and uses 32-gon circles circumscribing the disc (`ALGO.md` lines 12, 60, 78-79), i.e. a margin of at least 1.002. Thanh nest8 uses 1.001 (`nest8.cpp` line 58: `GAP=1.0, MARG=0.001`) and a pocket rule needing r+1.501. VinhTg uses 1.015 to 1.022; we use about 1.021 (`rows.jsonl` field `min_gap_lb_mm`). **Nobody's published solver can seat a disc in these slots.** So their wins on these cases are not slot fills. They come from packing U shapes with each other (NFP threading, same as section 1) and putting discs in leftover space.
- Opportunity nobody uses **[inferred]**: a kit would be a solid "U + 2 stacked discs" rectangle (2 x 152 + 1 = 305 < 339 deep), 288 x 413. Rotated 90 degrees, a 14 x 5 grid of them fits 6000 x 1500 with 1 mm gaps (14 x 414 = 5796, 5 x 289 = 1445). That is 70 kits on `_008`, against dpvinh 69 and ours 64. This needs gap exactly 1.0 to 1.000002 for the disc/slot pair only, with the official checker tolerance (dpvinh states the checker accepts 1 - 1e-6, `ALGO.md` line 100) and our own validator accepting it. This is an analytic composite construction, not a search. Check first that our validator and the real checker accept gap 1.000001.
- Where the winners use circles: VinhTg and Minh via Sparrow with discretised circles (`CIRCLE_SIDES = 64`, `nest/sparrow_bridge.py` line 25); Thanh nest9 analytic circle distances plus hexagonal tangent seeding for disc swarms (`nest8.cpp` line 947) and staggered hex rows with pitch w+1.002 and row height sqrt(0.75) (`nest9/blocks.py` `fill`).

## 4. Small-n BTC cases (set_000470, _264, _720)

Our data (`cases.csv`): H = 8, 9, 9; VinhTg = 9, 10, 10; Thanh and dpvinh equal to us. Our own repeated runs (`H_rep_max`) reached 9 on `_470` and `_264`, so the plain result 8 is run variance, not a missing capability. Over BTC cases with H <= 10 (128 cases), VinhTg wins 6 and loses 7; this is noise around equal strength.

What in TileSqueeze can help at n of 9 to 10 (30 items per kit, so 270 items in the strip): `tile_layout.py`
- tile library keyed by kit count with densities, a main tile plus up to 2 secondary tiles, and plans enumerated by total kits (`_plans`, lines 264-275). That gives a fine choice of 1, 2, 3-kit tiles;
- the n+1 line is cut into parts, one Sparrow squeeze per part in parallel (`_split`, `_Group.step` lines 198-250, `run_squeeze` lines 349-380), with a gap schedule: separation 1.015 minus a relief that rises by 0.001 per failed round up to 0.012 (`SQUEEZE_SEPARATION`, `SQUEEZE_RELIEF`, lines 23-27, 216-243);
- early abort when the next round shrinks less than needed to finish in time (line 377).
With 4 CPUs he can run all of this. With 1 CPU for tile in our hybrid on these three cases (`H_block_cpu=1` means block has 1 CPU, tile has 2) the squeeze has half the threads. Suggestion: at n <= 10, spend CPUs on the squeeze, not on more block candidates.

## 5. Time, CPU, margins, circles

| | threads | time | gap constants | notes |
|---|---|---|---|---|
| dpvinh | up to 16 (`main.cpp` 321-322) | `--time 100`, reserve min(2.5, 0.15 t), phase 1 capped at 12 s (`main.cpp` 324-329, `ALGO.md` 107-124) | 0.501 offset per piece, total about 1.002; circles 32-gon circumscribed | watchdog keeps last validated layout; stall rule exists but default off (`ALGO.md` 13.3: every stall rule loses sets) |
| Thanh v8 | 4 workers (`solver_v8.py` 626) | limit 112 s, deadline = limit - 5.5 s, hard kill 114.5 s (lines 548-582) | nest8 1.001; spyrrow 1.006/1.010; tile seam 1.012 | early stop when n equals the area bound |
| Thanh nest9 | 4 spyrrow threads | 110 s requested, 107 s internal stop (`nest9/README.md`) | blocks `G=1.002` | geometry dispatch in `specialize.py`, no case ids |
| VinhTg | all CPUs for tile search, `cpu_count()-1` | about 111 s mean, 114.7 s max | SEAM 1.02, separation 1.022, squeeze 1.015 minus relief, `HEIGHT_TRIM` 0.03 | |
| Minh | 4 workers per Sparrow process, at least 3 processes (`solve_sparrow.py` 37, 250) | 110 s; stops 4 s before; min job 8 s | `SEAM_CLEAR` 1.02; Sparrow strip made 2 x 1.01 mm taller so pieces can touch the fabric edge (`EDGE_ROOM`, `sparrow_bridge.py` 29; README v15 section) | stops squeezing at length <= 6001.97 because Sparrow strip length includes 1.02 mm at each end |
| Ours | 3 CPUs | wall 113-115 s; one 120.86 s timeout | about 1.021 | |



Cheap checks: Minh's edge room (Sparrow strip 2 x 1.01 mm taller, stop at length <= 6001.97) recovers about 0.14% of width (README v15 section); our wall time of 113-115 s needs a hard watchdog like Thanh's (solver_v8.py 569-582).

## 6. Technique table

| technique | team | where | our weak families it targets | how we could build our own |
|---|---|---|---|---|
| Exact NFP bottom-left-fill with hole-aware free region, 4 input-aligned rotations, N-search over a portfolio of orders | dpvinh | `ALGO.md` 126-197; `solver/src/place/blf.cpp`, `nfp.cpp`, `portfolio.cpp` | chenh_kich_thuoc (frame threading), tron_trong_rap_L | Write our own NFP via Minkowski sum on the frame types only (few types, 4 angles), strip-wise free region from our own polygon library; use as a constructive start for frame-dominated kits (largest piece area share above 60%), then hand to Sparrow. Detection by geometry, not case name |
| Pool kits, assign sets at output | dpvinh | `ALGO.md` 129, 325 | chenh_kich_thuoc | Pack N x quantities as one pool and form kits last (sort by x). Check whether our n+1 strip squeeze already does this |
| Host/guest split: remove tiny circles, pack hosts, refill guests by distance-transform maxima with exact distance check, retry with fewer hosts | Thanh nest9 | `nest9/specialize.py` 25-35, `cavities.py` | chenh_kich_thuoc (nuts r=1), luoi_tron, MULTI_SCALE circles | Our own version: guest = circle with r below 1% of the kit's largest dimension; pack remaining pieces with the existing branches; fill guests with a rasterised free-space map at 0.25 mm (numpy) and exact check against polygons; fall back to n-1, n-2 hosts |
| Pocket-seeded placement of small and circle pieces | Thanh v8 | `nest8.cpp` 235-285, 356-369, 886-930 | tron_trong_rap_L, chenh_kich_thuoc | Compute largest inscribed circle of each concave piece pocket (polylabel); pre-assign matching guests before block building |
| Parallel region squeeze of the whole n+1 line (several Sparrow runs on disjoint windows, merged every few seconds) | VinhTg (tiles), Minh (windows in a patched Sparrow, `windows.rs` per README v9) | `tile_layout.py` 198-250, 349-380; Minh README v9 | small-n BTC, rap_trai_phai, rang_long | We already squeeze n+1. The missing part is CPU allocation: give all 3 CPUs to the squeeze once a candidate line within about 2% exists; windows can be done on our own side by fixing pieces outside a window and running Sparrow on a sub-strip (no patch needed) |
| Tile library with several tile sizes plus up to 2 secondary tiles; plans enumerated by total kits | VinhTg | `tile_layout.py` 264-275, 283-430 | rap_trai_phai, BTC | Already in our tile branch (vendored). Gain is the CPU (4 vs 1) and 60% of time on the main tile |
| Gap relief schedule in squeeze (1.015 down by 0.001 per failed round) | VinhTg | `tile_layout.py` 23-27, 216-243 | all squeeze cases | Try our own: squeeze at the minimum safe gap, restore to the final gap with a cheap push-apart |
| Exact-gap composite (disc in slot at gap 1.000001, then rectangle-like grid) | none; derived from geometry | section 3 above | tron_trong_rap_L (46 of 91 files) | Analytic: detect slot width = diameter + 2 within 1e-5, build composite, grid-pack on 14 x 5 or similar. Must verify that our validator and the contest checker accept 1.000001 |
| Paired-row / staggered hex blocks with analytic interlock by bisection of the offset between a polygon and its 180-degree copy | Thanh nest9 | `nest9/blocks.py` `geometry`, `fill`, `pack` | luoi_tron, Syn-Disk, dinh_thang_hang (5-vertex shapes) | Closed-form pattern generator, 3 s budget; good only for single-type or disc instances |

## 7. What we do not have at all

1. Exact NFP constructive placement (dpvinh). We only use random-sample Sparrow.
2. Host/guest decomposition with free-space refill of tiny pieces (Thanh nest9) and pocket-matched guests (Thanh nest8).
3. Hole-aware free region that finds slot and channel placements.
4. Analytic closed-form block generators for single-type or disc instances (Thanh `blocks.py`).
5. Edge-room trick and tightened stop length (Minh); to verify, not assume.
6. 3-to-4-CPU parallel region squeeze with a gap relief schedule (VinhTg). We have the pieces; the CPU split removes the benefit.



