# Mini Real-Garment Suite - validation

Source: GarmentCode commit 3b3c23c (MIT). Sheet 6000x1500 mm, seed 42, `wp21_flat_only`, Z 60 s, B/S 30 s.

Gate 4 cells: `n / coverage%` (checker utilization). Pass rule: Z coverage in 74-87, all modes valid, margin >= 1.0001, orientation ok, n>=1. gap_lb = min margin_audit lower bound over Z,B,S (mm).

| id | grp | garment | sizes | types | pcs/kit | kit % | conv_min | v_max | area ratio | Z | B | S | gap_lb | gates 0-5 | visual verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mg_A01_trousers_f | A | trousers | 1xM | 4 | 4 | 14.02 | 0.96 | 33 | 1.2 | 6 / 84.1 | 6 / 84.1 | 6 / 84.1 | 1.0096 | PPPPPP | OK: 4 leg panels (front/back, L/R mirrored pairs), 987-1009 mm, waist at +X, crotch curves and back darts intact. |
| mg_A02_jeans_slim | A | slim jeans with waistband | 1xM | 6 | 6 | 13.23 | 0.94 | 39 | 12.1 | 6 / 79.4 | 6 / 79.4 | 6 / 79.4 | 1.0093 | PPPPPP | OK: slim legs + 2 waistband strips (long axis on X); recognisable jeans. |
| mg_A03_shirt_ls_f | A | long-sleeve shirt | 1xM | 7 | 12 | 14.36 | 0.93 | 33 | 6.1 | 6 / 86.2 | 6 / 86.2 | 5 / 71.8 | 1.0006 | PPPPPP | OK: 4 half-torsos 621-623 mm, 4 sleeves (2 types x2), cuffs x4; armholes/necklines smooth. |
| mg_A04_dress_fitted | A | long fitted dress | 1xM | 8 | 8 | 14.44 | 0.74 | 36 | 17.8 | 6 / 86.6 | 6 / 86.6 | 5 / 72.2 | 1.0092 | PPPPPP | OK: bodice halves with darts, curved waist bands, skirt front/back with waist darts; no mirrored mix-ups. |
| mg_A05_pants_bootcut | A | pants with waistband | 1xM | 6 | 6 | 14.48 | 0.96 | 33 | 12.1 | 6 / 86.9 | 6 / 86.9 | 6 / 86.9 | 1.0094 | PPPPPP | OK: 4 legs 980-1003 mm + 2 waistband strips. |
| mg_A06_shirt_ls_m | A | long-sleeve shirt (male body) | 1xM | 9 | 12 | 13.54 | 0.91 | 34 | 5.3 | 6 / 81.2 | 6 / 81.2 | 6 / 81.2 | 1.0100 | PPPPPP | OK: torso 625-627 mm, sleeves 440 mm, cuffs x4; sleeve length axis on X. |
| mg_B01_tee_SMMLx | B | t-shirt | 1xS+2xM+1xL | 24 | 32 | 15.38 | 0.77 | 35 | 1.3 | 5 / 76.9 | 5 / 76.9 | 4 / 61.5 | 1.0100 | PPPPPP | OK: S/M/L tees (M qty 2 merged), sizes visibly graded; L/R mirrored pairs separate. |
| mg_B02_tank_SMMLx | B | fitted tank top | 1xS+2xM+1xL | 12 | 16 | 15.26 | 0.89 | 39 | 1.3 | 5 / 76.3 | 5 / 76.3 | 4 / 61.1 | 1.0100 | PPPPPP | OK: fitted bodice halves with bust/waist darts, graded S/M/L. |
| mg_B03_circskirt_SMLx | B | circle skirt | 1xS+1xM+1xL | 6 | 6 | 15.02 | 0.91 | 50 | 1.1 | 5 / 75.1 | 5 / 75.1 | 4 / 60.1 | 1.0093 | PPPPPP | OK: 90-degree annular sector circle-skirt panels, symmetric axis on X, graded. |
| mg_B04_shorts_SMLx | B | shorts | 1xS+1xM+1xL | 12 | 12 | 19.00 | 0.92 | 33 | 1.3 | 4 / 76.0 | 4 / 76.0 | 4 / 76.0 | 1.0100 | PPPPPP | OK: short-leg panels (front/back L/R), graded. |
| mg_B05_croptee_SMMLx | B | cropped square-armhole tee | 1xS+2xM+1xL | 24 | 32 | 13.72 | 0.77 | 35 | 1.6 | 6 / 82.3 | 5 / 68.6 | 5 / 68.6 | 1.0100 | PPPPPP | OK: cropped tee with square armhole sleeves, graded S/M/L. |
| mg_B06_strapless_SMMLx | B | strapless top | 1xS+2xM+1xL | 12 | 16 | 9.96 | 0.81 | 23 | 1.2 | 8 / 79.7 | 7 / 69.7 | 7 / 69.7 | 1.0089 | PPPPPP | OK: strapless bodice halves (angled top edge), graded. |
| mg_C01_lapel_levels | C | tee + lapel + cuffs + waistband + 3-level skirt | 1xM | 20 | 26 | 13.04 | 0.41 | 66 | 16.8 | 6 / 78.3 | 5 / 65.2 | 5 / 65.2 | 1.0100 | PPPPPP | OK: torso, sleeves, cuffs, lapel/collar pieces, waistband, 3-level skirt (ring sectors + rectangles). |
| mg_C02_fitted_levels | C | fitted top + lapel + cuffs + waistband + 2-level skirt | 1xS | 20 | 24 | 12.94 | 0.46 | 66 | 16.9 | 6 / 77.6 | 6 / 77.6 | 6 / 77.6 | 1.0086 | PPPPPP | OK: fitted bodice with darts, lapels, collar back, cuffs, wb curves, 2-level skirt. |
| mg_C03_hood_levels | C | hooded tee + cuffs + waistband + asym 3-level skirt | 1xM | 19 | 24 | 13.68 | 0.32 | 66 | 15.9 | 6 / 82.1 | 5 / 68.4 | 5 / 68.4 | 1.0081 | PPPPPP | OK: hood halves (curvy), tee, cuffs, waistband, 3-level asym skirt; smoke layout looks sane. |
| mg_C04_fitted_asym | C | fitted top + lapel + cuffs + waistband + asym 2-level skirt | 1xS | 20 | 24 | 12.82 | 0.24 | 82 | 15.9 | 6 / 76.9 | 5 / 64.1 | 5 / 64.1 | 1.0091 | PPPPPP | OK: fitted bodice, lapel, asym half-ring skirt levels (convexity 0.24). |
| mg_C05_turtle_levels | C | turtle tee + cuffs + waistband + asym 3-level skirt | 1xM | 19 | 26 | 12.44 | 0.32 | 66 | 19.1 | 6 / 74.6 | 6 / 74.6 | 5 / 62.2 | 1.0100 | PPPPPP | OK: turtle collar rectangles, tee, cuffs, wb, asym ring skirt levels. |
| mg_C06_cuffskirt_levels | C | tee + flared cuffs + waistband + 3-level skirt | 1xM | 20 | 26 | 13.26 | 0.41 | 66 | 15.3 | 6 / 79.5 | 5 / 66.3 | 5 / 66.3 | 1.0100 | PPPPPP | OK: flared cuff-skirt trapezoids (x4), sleeves, tee, pencil base with darts, ring levels. |

Previews: `previews/<id>.png` (piece grid, grain arrow, scale bar) and `previews/<id>_smokeZ.png` (Mode Z smoke layout).
Raw Gate-4 numbers: `gate4_results.json`; structural gate results: `validation_summary.json`/`.md`.

## Notes / approximations
- Solver coverage is not fully deterministic under CPU load: mg_C03 Z gave n=6 (82.06%) in two runs and n=5 (68.4%) once in a 2-parallel full run; mg_B06 Z also varied (73.2-81.4%) before kit retune. Borderline: B03 (75.11%), C05 (74.62%).
- S/B coverage is reported only; the 74-87 window is applied to Mode Z as specified.
- Left/right pieces are mirror images in GarmentCode and stay separate types (no mirroring allowed). Front/back circle-skirt sectors that are symmetric are not merged unless bit-identical after rounding.

## Independent review (parent session) and quantization headroom

Re-checked after the worker finished: `python scripts/validate_mini_garment.py` -> `problems: 18 failing: 0`;
`python -m unittest scripts/test_mini_garment.py` -> 9 tests OK. Two stale iteration files that were not in the
manifest (`mg_B03_skirt_SMLx`, `mg_B05_pencil_MLXLx`, their previews, and two unused `kit_fitted_*__M` source specs)
were deleted so the folder holds exactly the 18 frozen problems. Previews checked by eye: A01, B01, C03 and the
C01 Mode Z smoke layout.

Headroom = density a solver would need for one more kit (n+1) at the Gate-4 n:

| id | kit % | ub | Z n | Z needs for n+1 | S n | S needs for n+1 |
|---|---:|---:|---:|---:|---:|---:|
| mg_A01_trousers_f | 14.02 | 7 | 6 | 98.1% | 6 | 98.1% |
| mg_A02_jeans_slim | 13.23 | 7 | 6 | 92.6% | 6 | 92.6% |
| mg_A03_shirt_ls_f | 14.36 | 6 | 6 | 100.5% | 5 | 86.2% |
| mg_A04_dress_fitted | 14.44 | 6 | 6 | 101.1% | 5 | 86.6% |
| mg_A05_pants_bootcut | 14.48 | 6 | 6 | 101.4% | 6 | 101.4% |
| mg_A06_shirt_ls_m | 13.54 | 7 | 6 | 94.8% | 6 | 94.8% |
| mg_B01_tee_SMMLx | 15.38 | 6 | 5 | 92.3% | 4 | 76.9% |
| mg_B02_tank_SMMLx | 15.26 | 6 | 5 | 91.6% | 4 | 76.3% |
| mg_B03_circskirt_SMLx | 15.02 | 6 | 5 | 90.1% | 4 | 75.1% |
| mg_B04_shorts_SMLx | 19.00 | 5 | 4 | 95.0% | 4 | 95.0% |
| mg_B05_croptee_SMMLx | 13.72 | 7 | 6 | 96.1% | 5 | 82.3% |
| mg_B06_strapless_SMMLx | 9.96 | 10 | 8 | 89.6% | 7 | 79.7% |
| mg_C01_lapel_levels | 13.04 | 7 | 6 | 91.3% | 5 | 78.3% |
| mg_C02_fitted_levels | 12.94 | 7 | 6 | 90.6% | 6 | 90.6% |
| mg_C03_hood_levels | 13.68 | 7 | 6 | 95.7% | 5 | 82.1% |
| mg_C04_fitted_asym | 12.82 | 7 | 6 | 89.7% | 5 | 76.9% |
| mg_C05_turtle_levels | 12.44 | 8 | 6 | 87.1% | 5 | 74.6% |
| mg_C06_cuffskirt_levels | 13.26 | 7 | 6 | 92.8% | 5 | 79.5% |

What this means for scoring:
- Mode Z: 15/18 problems would need > 90% density for one more kit (A03, A04, A05 need > 100%). Real garment kits are
  10-19% of a 6000 x 1500 sheet, so the kit count in Mode Z is close to fixed; Mode Z pairs on this suite will mostly tie.
- Modes S/B keep real headroom (S needs <= 87% density for n+1 on 12/18 problems), so this suite discriminates mainly in B/S.
- When n ties, compare the continuous secondary metric `best_next_len` (strip length reached for n+1). The pair runner
  now records it per run and `d_next_len_mm` per pair (`experiments/wallpaper_router/bs_pair_runner.py`).

Known realism limits (documented, not hidden):
- Group B garments are short tops/skirts (cropped tee, tank, strapless top, circle skirt, shorts) so that a 3-4 garment
  size bundle stays within the 8-22% kit-size gate on a 6000 mm sheet. A full-length tee bundle needs the brief's
  L = 6000-9000 mm order variant.
- Group C kits are GarmentCode outfits (top + sleeves/cuffs/collar or hood + waistband + tiered ring skirt). GarmentCode
  has no plackets, pockets or linings, so shirt/jacket construction pieces of that kind are absent; the deep concavity
  (convexity 0.24-0.46) comes from the ring-shaped skirt levels.
- Some garment lengths (skirt length/flare, top length, cuff length, S size in C02/C04) were tuned inside GarmentCode's
  own design ranges until Mode Z coverage landed in 74-87%.
