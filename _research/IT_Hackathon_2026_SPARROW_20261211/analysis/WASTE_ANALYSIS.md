# Waste analysis of the PS "current" solver (40 inputs x 3 seeds, 120 layouts)

Reproduce: `waste_analysis.py` (5 mm raster, ~1 min; writes waste_fig/rows.pkl (deleted after use; rerun to regenerate) + masks.pkl + PNGs), `agg.py`, `agg2.py` (aggregate numbers). Figures: `waste_fig/layouts.png` (2 best + 2 worst utilisation; red = empty, green box = largest empty axis-aligned rectangle), `waste_fig/summary_hist.png`.
Utilisation = n * kit_area / (6000*1500). All layouts contain only complete kits (0 stray partial sets). The three seeds give almost identical n (mean spread 0.1 kit), so the solver is deterministic-ish, not seed-limited.

## Headline
- Mean utilisation 0.780 (0.743 .. 0.823). Mean n = 18.2 vs tight bound 22.3: gap 4.16 kits (18.5% of the bound); no input reaches the bound. Total 726.7 vs 893.
- Gap tracks waste: empty area is 21.9% of the sheet, evenly spread. The 1 mm gap inflation is only 1.6% of kit area (max 2.5%), so the gap is not an artifact of gap inflation.

## Q1 Where is the waste
| region | share of sheet | empty fraction of the region | share of all empty area |
|---|---|---|---|
| left 300 mm | 5% | 19.3% | 4.4% |
| right 300 mm | 5% | 22.7% | 5.2% |
| top+bottom 100 mm bands (mid part) | 12% | 24.3% | 13.3% |
| interior | 78% | 21.7% | 77.2% |
Waste is uniform (19-24% everywhere); ends and edge bands are not special (bands slightly worse, 24%).
- Largest empty axis-aligned rectangle: mean 13.4k mm2 (190 x 123 mm), i.e. 0.03 of a kit. No big hole anywhere.
- Free space is a porous network: mean 363 connected components (138 with area > smallest piece).
- Share of empty area by component size: <1k mm2 1.8%, 1-5k 7.2%, 5-20k 19.1%, 20-100k 36.0%, >100k 36.0%. Largest component = 0.79 kit area on average (median 0.64), but it is a winding channel, not a compact hole.
- "Usable" (component area > smallest piece): 98.7% of empty area (mean 1.95M mm2). Stricter (within reach of an inscribed disc of radius >= smallest piece inradius, mean 6.7 mm): 89.8% (4.58 kits worth). Share of empty area within reach of a disc of r >= 10 mm: 87%, r >= 20 mm: 46%, r >= 40 mm: 6.9%, r >= 80 mm: 0.2%. Max inscribed disc mean 60 mm. So almost all empty area is thin (<40 mm wide) slack between irregular neighbours; only small pieces could ever go in.
- Truly unusable slivers by the area criterion: only 1.3%.

## Q2 Unused tail
xmax (rightmost point of any piece) = 6000 in all 120 layouts, xmin ~ 0 (mean 0.03, max 1.5). Zero unused tail: the solver fills the whole sheet, so "N+1 failed despite space at the end" does not happen. The right end is 22.7% empty, same as elsewhere.

## Q3 Empty area vs one more kit
empty/kit_area: mean 5.07, median 4.70, min 1.66; > 1 in 100% of runs, > 2 in 95%. Strict-usable empty/kit mean 4.58, >1 in 100%. Greedy disc test (place each piece of one extra kit by its inscribed radius into holes, necessary condition only): on average 62% of the pieces of an extra kit pass, and in 0 of 120 runs does the whole kit pass. So the bottleneck is geometric fit/packing density (irregular, non-convex-ish pieces, mean convexity 0.89), not area, and not the leftover pocket sizes: the extra kit's large pieces have nowhere to go while ~5 kits' worth of area is spread as thin slack.
Under-used types: all runs have only complete kits, so every type is used exactly q_t times; no type is left behind individually (not measured per type: the disc test only shows the extra kit never fits wholly).

## Q4 Gap vs features (40 inputs, Spearman)
| feature | corr with gap (kits) | with relative gap | with utilisation |
|---|---|---|---|
| kit_area_frac | -0.96 | -0.07 | -0.17 |
| types | -0.46 | -0.11 | -0.02 |
| pieces_per_kit | -0.45 | -0.01 | -0.15 |
| max_mindim_over_W | -0.60 | 0.05 | -0.22 |
| conv_wmean | -0.15 | -0.54 | +0.65 |
| conv_min | -0.08 | -0.23 | +0.43 |
| rect_wmean | -0.07 | -0.54 | +0.57 |
| elong_max / elong_mean | -0.03 / 0.02 | 0.07 / 0.16 | -0.22 / -0.26 |
| largest_share | 0.28 | 0.06 | 0.18 |
Absolute gap is just scale (small kits -> many kits -> bigger absolute gap, rho -0.96 with kit_area_frac). Relative gap / utilisation are explained by convexity and rectangularity: more convex / rect-like kits pack denser (util rho +0.65 / +0.57). Elongation and number of types hardly matter. Best utilisation (0.81): set_000508, 000517, 000451, 000827, 000376 (conv ~0.90-0.92); worst (0.743-0.75): set_000181, 000220, 000563, 000538, 000890 (conv 0.84-0.90). Full per-input table: run `agg.py`.

## Implications for engine design
- End-of-sheet repair: no value (tail waste 0%, xmax = L always; right-end density equals the average). Skip.
- Gaining +1 kit needs +~4.5% density (1/18 of used area), while waste is 22%: the target is overall packing density, i.e. 5 kits of area exist but spread over ~360 slits. Large-hole filling / kit-swap into "usable holes" would only capture the minority: only ~7% of empty area is within reach of a 40 mm disc, 46% of 20 mm. Hole-filling is limited to the smallest pieces; helps only inputs whose kit has many small pieces (mean smallest inradius 6.7 mm).
- Lanes/strips: no evidence of sliver waste between strips (bands 24% vs interior 22%); waste is inside the irregular nesting, so a purely lane-based layout will not beat it unless it nests better than the current ~78%. Compaction/nesting-quality moves (Sparrow-style overlap minimisation, pair/rotation optimisation of complementary shapes) address the real loss.
- Seeds are nearly identical, so more seeds of the same controller add little; diversity must come from different strategies (e.g. a different n-target squeeze like Sparrow with N+1 kits from the current layout as warm start, which already fills the full sheet length).
- Prioritise inputs with low convexity (set_000181, 000220, 000563, 000890, 000538): lowest utilisation, largest relative gap.
