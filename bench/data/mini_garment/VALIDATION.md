# Mini Real-Garment Suite v2 - validation (Round 2, Commit 1)

Source: GarmentCode commit 3b3c23c (MIT), 100% real sewing-pattern panels, 0% random polygons. Strip W = 1500 mm, **L per problem
(12000-14000 mm), read from each input JSON and manifest row**. Seed 42, `wp21_flat_only`, Z 60 s, B/S 30 s, `--jobs 2`.
v1 (L = 6000, ids without `_v2`) is replaced in place and stays readable in commit 970a5ba. Ids carry the `_v2` suffix so GHA v1 and v2 results do not mix.

Gate 4 cells: `n / coverage%` (checker utilization). Gate 4: all modes valid, margin >= 1.0001, orientation ok, n >= 1.
Gate 4b: `smoke_Z_n < ub` and Z coverage in **75-88**. `need_next_pct` = (n+1) * kit_area / (L*W) * 100 for the Z run (report only, not a gate).
`Z seed 2`: extra run when the seed-42 Z coverage is within 1 pp of a window edge (recorded, never re-run until it passes; the verdict stays with seed 42).
gates column = gate0, 1, 2, 2b, 3, 4, 4b, 5 (P = pass). gap_lb = min margin_audit lower bound over Z, B, S (mm).
Solver used for Gate 4 / pilot: the shared patched spyrrow `bench/work/runtime/patched` of the main checkout (read only, `--spyrrow`), Windows, local.

## Pilot (before building all 18)

v1 problems re-sheeted to L = 12000, Z 60 s, seed 42: `mg_A01_trousers_f` n = 12, coverage 84.1 %, ub 14; `mg_C03_hood_levels` n = 11, 75.2 %, ub 14.
Both inside 75-88 %, so Z stayed at 60 s (no 120 s run needed).

## Results (18 problems)

| id | grp | garment | sizes | L | types | pcs/kit | kit % | ub | conv_min | v_max | area ratio | Z n / cov% | B n / cov% | S n / cov% | need_next_pct (Z) | Z seed 2 | gap_lb | gates | visual verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mg_A01_trousers_f_v2 | A | trousers | 1xM | 12000 | 4 | 4 | 7.01 | 14 | 0.96 | 33 | 1.18 | 12 / 84.1 | 12 / 84.1 | 11 / 77.1 | 91.1 | - | 1.0089 | PPPPPPPP | OK: 4 leg panels (front/back, L/R pairs) 987-1009 mm, crotch curves and darts intact. |
| mg_A02_jeans_slim_v2 | A | slim jeans with waistband | 1xM | 12000 | 6 | 6 | 6.62 | 15 | 0.94 | 39 | 12.13 | 12 / 79.4 | 12 / 79.4 | 12 / 79.4 | 86.0 | - | 1.0092 | PPPPPPPP | OK: slim legs + 2 waistband strips (long axis on X). |
| mg_A03_shirt_ls_f_v2 | A | long-sleeve shirt | 1xM | 12000 | 7 | 12 | 7.18 | 13 | 0.93 | 33 | 6.09 | 12 / 86.2 | 12 / 86.2 | 10 / 71.8 | 93.3 | - | 1.0089 | PPPPPPPP | OK: 4 half-torsos ~621 mm, 4 sleeves, 4 cuffs; armholes/necklines smooth. |
| mg_A04_dress_fitted_v2 | A | long fitted dress | 1xM | 12000 | 8 | 8 | 7.22 | 13 | 0.74 | 36 | 17.81 | 12 / 86.6 | 12 / 86.6 | 10 / 72.2 | 93.8 | - | 1.0093 | PPPPPPPP | OK: bodice halves with darts, curved waist bands, skirt front/back. |
| mg_A05_pants_bootcut_v2 | A | pants with waistband | 1xM | 12000 | 6 | 6 | 7.24 | 13 | 0.96 | 33 | 12.11 | 12 / 86.9 | 12 / 86.9 | 12 / 86.9 | 94.1 | - | 1.0084 | PPPPPPPP | OK: 4 legs ~1000 mm + 2 waistband strips. |
| mg_A06_shirt_ls_m_v2 | A | long-sleeve shirt (male body) | 1xM | 12000 | 9 | 12 | 6.77 | 14 | 0.91 | 34 | 5.31 | 13 / 88.0 | 12 / 81.2 | 11 / 74.5 | 94.8 | 13 / 88.0 | 1.0100 | PPPPPPPP | OK: torso ~625 mm, sleeves 440 mm, cuffs x4. |
| mg_B01_tee_SMLx_v2 | B | full-length t-shirt | 1xS+1xM+1xL | 13000 | 24 | 24 | 11.55 | 8 | 0.91 | 35 | 3.5 | 7 / 80.9 | 7 / 80.9 | 6 / 69.3 | 92.4 | - | 1.0100 | PPPPPPPP | OK: adult tee, torso 599/612/629 mm (S/M/L) x 257-305; sleeves ~230; visibly graded; L/R pairs separate. |
| mg_B02_tank_SMMLx_v2 | B | full-length tank top | 1xS+2xM+1xL | 13000 | 12 | 16 | 11.21 | 8 | 0.91 | 34 | 1.15 | 7 / 78.5 | 7 / 78.5 | 6 / 67.3 | 89.7 | - | 1.0100 | PPPPPPPP | OK: sleeveless full-length tank, torsos 582-611 mm, armhole + neck curves. |
| mg_B03_circskirt_SMLx_v2 | B | circle skirt | 1xS+1xM+1xL | 14000 | 5 | 6 | 11.24 | 8 | 0.97 | 42 | 1.12 | 7 / 78.7 | 5 / 56.2 | 4 / 44.9 | 89.9 | - | 1.0100 | PPPPPPPP | OK: 90-degree annular-sector circle skirt, 612-638 mm along grain, graded. |
| mg_B04_shorts_SMLx_v2 | B | shorts | 1xS+1xM+1xL | 12000 | 12 | 12 | 9.50 | 10 | 0.92 | 33 | 1.33 | 9 / 85.5 | 8 / 76.0 | 8 / 76.0 | 95.0 | - | 1.0100 | PPPPPPPP | OK: adult shorts legs 460-500 mm (front/back, L/R), crotch curves + back darts. |
| mg_B05_croptee_SMLx_v2 | B | square-armhole tee (hip length) | 1xS+1xM+1xL | 12000 | 24 | 24 | 9.54 | 10 | 0.89 | 35 | 3.34 | 8 / 76.3 | 8 / 76.3 | 8 / 76.3 | 85.9 | - | 1.0100 | PPPPPPPP | OK: hip-length square-armhole tee, torsos 477-501 mm (>= 450, no exemption). |
| mg_B06_strapless_SMMLx_v2 | B | strapless top | 1xS+2xM+1xL | 13200 | 12 | 16 | 11.14 | 8 | 0.92 | 23 | 1.15 | 7 / 78.0 | 7 / 78.0 | 6 / 66.8 | 89.1 | - | 1.0100 | PPPPPPPP | OK: strapless torso with angled top edge, 582-611 mm. |
| mg_C01_jumpsuit_v2 | C | jumpsuit: fitted top + lapel + cuffs + waistband + short-leg pants | 1xS | 12000 | 18 | 22 | 8.46 | 11 | 0.74 | 37 | 18.47 | 10 / 84.6 | 10 / 84.6 | 10 / 84.6 | 93.0 | - | 1.0079 | PPPPPPPP | OK: jumpsuit: fitted torso halves with darts, lapel collar, cuffs x4, 2 waist bands, 4 pants legs 678-699 mm. |
| mg_C02_coat_pants_v2 | C | jacket with lapel + cuffs + waistband + trousers | 1xS | 12000 | 18 | 22 | 8.56 | 11 | 0.90 | 34 | 13.0 | 10 / 85.6 | 10 / 85.6 | 9 / 77.0 | 94.1 | - | 1.0082 | PPPPPPPP | OK: jacket torsos ~610 mm, 3/4 sleeves ~319 mm, lapel, cuffs x4, waistband strips, 4 pants legs 477-499 mm. |
| mg_C03_hood_levels_v2 | C | hooded tee + cuffs + waistband + asym 3-level skirt | 1xM | 12000 | 19 | 24 | 6.84 | 14 | 0.32 | 66 | 15.9 | 11 / 75.2 | 11 / 75.2 | 10 / 68.4 | 82.1 | 12 / 82.1 | 1.0100 | PPPPPPPP | OK: hood halves, tee, cuffs, waistband, 3-level asym skirt rings (kept from v1). |
| mg_C04_fitted_asym_v2 | C | fitted top + lapel + cuffs + waistband + asym 2-level skirt | 1xS | 12000 | 20 | 24 | 6.41 | 15 | 0.24 | 82 | 15.86 | 12 / 76.9 | 11 / 70.5 | 11 / 70.5 | 83.3 | - | 1.0091 | PPPPPPPP | OK: fitted bodice, lapel, asym half-ring skirt levels, convexity 0.24 (kept from v1). |
| mg_C05_turtle_levels_v2 | C | turtle tee + cuffs + waistband + asym 3-level skirt | 1xM | 12000 | 19 | 26 | 6.22 | 16 | 0.32 | 66 | 19.12 | 13 / 80.8 | 13 / 80.8 | 12 / 74.6 | 87.0 | - | 1.0088 | PPPPPPPP | OK: turtle collar, tee, cuffs, waistband, asym ring skirt levels (kept from v1). |
| mg_C06_panel_dress_v2 | C | multi-panel dress: fitted top + lapel + cuffs + waistband + gored skirt | 1xS | 12000 | 15 | 22 | 7.39 | 13 | 0.74 | 36 | 14.56 | 11 / 81.3 | 11 / 81.3 | 10 / 73.9 | 88.7 | - | 1.0100 | PPPPPPPP | OK: fitted torso, lapel, cuffs, waist bands, 4 identical gored skirt panels (437 x 716 mm), no ring skirt. |

## Main piece sizes (bbox mm, grain x cross; v2 B keeps real adult sizes)
| id | piece | class | bbox mm (grain x cross) |
|---|---|---|---|
| mg_A01_trousers_f_v2 | pants leg | 4 types | 987-1009 x 323-375 |
| mg_A02_jeans_slim_v2 | pants leg | 4 types | 978-1000 x 347-387 |
| mg_A03_shirt_ls_f_v2 | torso | 2 types | 621-623 x 256-256 |
| mg_A03_shirt_ls_f_v2 | sleeve | 1 types | 627-627 x 259-259 |
| mg_A04_dress_fitted_v2 | torso | 2 types | 398-469 x 245-246 |
| mg_A04_dress_fitted_v2 | skirt | 2 types | 814-825 x 540-570 |
| mg_A05_pants_bootcut_v2 | pants leg | 4 types | 980-1003 x 325-369 |
| mg_A06_shirt_ls_m_v2 | torso | 2 types | 625-627 x 272-293 |
| mg_A06_shirt_ls_m_v2 | sleeve | 2 types | 440-440 x 295-302 |
| mg_B01_tee_SMLx_v2 | torso | 6 types | L torso: 625x268; L torso: 629x305; M torso: 616x289; M torso: 612x262; S torso: 599x257; S torso: 603x273 |
| mg_B01_tee_SMLx_v2 | sleeve | 6 types | L sleeve: 236x237; M sleeve: 231x230; M sleeve: 232x230; S sleeve: 226x223; S sleeve: 227x223 |
| mg_B02_tank_SMMLx_v2 | torso | 6 types | L torso: 607x268; L torso: 611x305; M torso: 594x262; M torso: 598x289; S torso: 586x273; S torso: 582x257 |
| mg_B03_circskirt_SMLx_v2 | skirt | 5 types | L skirt: 638x947; M skirt: 625x918; S skirt: 612x890 |
| mg_B04_shorts_SMLx_v2 | pants leg | 12 types | L pants leg: 477x346; L pants leg: 500x380; M pants leg: 468x327; M pants leg: 491x379; S pants leg: 483x377; S pants leg: 460x308; S pants leg: 483x378 |
| mg_B05_croptee_SMLx_v2 | torso | 6 types | L torso: 497x268; L torso: 501x305; M torso: 487x262; M torso: 491x289; S torso: 477x257; S torso: 481x273 |
| mg_B05_croptee_SMLx_v2 | sleeve | 6 types | L sleeve: 192x237; M sleeve: 188x230; M sleeve: 187x230; S sleeve: 183x223; S sleeve: 184x223 |
| mg_B06_strapless_SMMLx_v2 | torso | 6 types | L torso: 607x268; L torso: 611x305; M torso: 594x262; M torso: 598x289; S torso: 586x273; S torso: 582x257 |
| mg_C01_jumpsuit_v2 | torso | 2 types | 390-463 x 231-240 |
| mg_C01_jumpsuit_v2 | sleeve | 2 types | 246-246 x 248-251 |
| mg_C01_jumpsuit_v2 | pants leg | 4 types | 678-699 x 329-387 |
| mg_C02_coat_pants_v2 | torso | 2 types | 573-575 x 240-251 |
| mg_C02_coat_pants_v2 | sleeve | 2 types | 282-282 x 251-253 |
| mg_C02_coat_pants_v2 | pants leg | 4 types | 477-499 x 331-389 |
| mg_C03_hood_levels_v2 | torso | 2 types | 225-227 x 256-256 |
| mg_C03_hood_levels_v2 | sleeve | 1 types | 206-206 x 217-217 |
| mg_C03_hood_levels_v2 | skirt | 8 types | 211-357 x 426-579 |
| mg_C04_fitted_asym_v2 | torso | 2 types | 390-463 x 231-240 |
| mg_C04_fitted_asym_v2 | sleeve | 2 types | 134-134 x 248-251 |
| mg_C04_fitted_asym_v2 | skirt | 6 types | 268-420 x 637-796 |
| mg_C05_turtle_levels_v2 | torso | 2 types | 225-227 x 256-256 |
| mg_C05_turtle_levels_v2 | sleeve | 1 types | 206-206 x 217-217 |
| mg_C05_turtle_levels_v2 | skirt | 8 types | 211-352 x 426-579 |
| mg_C06_panel_dress_v2 | torso | 2 types | 390-463 x 231-240 |
| mg_C06_panel_dress_v2 | sleeve | 2 types | 171-171 x 248-251 |
| mg_C06_panel_dress_v2 | skirt | 1 types | 397-397 x 669-669 |

Previews: `previews/<id>.png` (piece grid, grain arrow, scale bar, title with L and ub) and `previews/<id>_smokeZ.png` (Mode Z smoke layout). 36 PNG.
Raw numbers: `gate4_results.json`; structural results: `validation_summary.json` / `.md`. Re-check without a solver run:
`python scripts/validate_mini_garment.py --gates 1,2,3 --stored-gate4` -> `problems: 18 failing: 0`.

## Visual check (Group B and the 3 new C kits, every PNG opened)

B01 tee, B02 tank, B03 circle skirt, B04 shorts, B05 hip-length tee, B06 strapless, C01 jumpsuit, C02 jacket + trousers, C06 gored dress:
recognisable pattern pieces, adult sizes, no squashed garments, S/M/L visibly graded, left/right pieces kept as separate types.
Garment lengths are real: tee/tank/strapless torso 582-629 mm, shorts leg 460-500 mm, circle skirt 612-638 mm along the grain.

## Notes on v2 changes (each changed constant has its reason)

| constant / rule | v1 | v2 | reason |
|---|---|---|---|
| sheet | 6000 x 1500 everywhere | L per problem (12000-14000), W 1500 | v1 had n = ub = 6 on 6/6 A problems and 6/6 C problems; no headroom |
| kit % bands (Gate 2) | 2.5-15 (B 8-22) of 6000 x 1500 | same bands, computed on the problem's own L x W; B lower bound 8 -> 7 | v2 kits are 6-12 % of the sheet; the real resolution rule is ub (Gate 2b) |
| piece size limits | h <= 1485, w <= 5985 | h <= W-15, w <= L-15 | same 15 mm clearance, now from the input |
| Z window | 74-87 | 75-88 | Round 2 brief |
| Gate 2b | - | ub = floor(L*W/kit_area) computed by the validator: A, C >= 11; B >= 7. Adult torso (largest piece whose id contains `torso`, extent along the grain) >= 450 mm for A/B. Exemption only through manifest field `exempt_short_top` (reason string), only group B, max 2, only when the top really is < 450 mm | brief |
| Gate 4b | - | `smoke_Z_n < ub` and Z coverage 75-88 | brief |
| Group C per-kit rule | convexity <= 0.70, v_max 50-150, area ratio > 15 | convexity <= 0.95, v_max 30-150, area ratio > 12 per kit, plus suite rule: >= 3 C kits still meet the v1 bar (C03, C04, C05 do) | GarmentCode jumpsuit / jacket + trousers / gored dress have no arcs: convexity 0.74-0.90, v_max 34-37, ratio 13-18 (hood, lapel, SkirtManyPanels with panel_curve tried: no deeper concavity) |
| solver concurrency (Gate 4) | up to 2, stop below 800 MB | 1 process when free RAM < 2.5 GB, else 2 | shared machine |

Exemptions used: none (all A/B tops have torso >= 477 mm; B05 hip-length tee has the shortest at 477-501 mm).
C03 and C05 keep v1's short tee (torso 225 mm); Gate 2b does not apply to group C.

Data tuning after the first full Gate 4 run (written down, not hidden): B02 tank and B06 strapless landed at Z 72.9 / 73.5 % (n = 6 / 7), C02 at 89.6 % and C06 at 88.1 %.
Fix: B02 L 12000 -> 13000, B06 L 14000 -> 13200, C02 jacket length 1.6 -> 1.5 and sleeve 0.45 -> 0.4, C06 skirt length 0.25 -> 0.20. These 4 were re-run once (Z 78.5, 78.0, 85.6, 81.3 %); the other 14 were not touched.
v1 vs v2 on ids that kept the same garment (A group): the same GarmentCode programs, only L changed.

Near-edge problems (within 1 pp of the Z window, seed 2 recorded): `mg_A06_shirt_ls_m_v2` Z 87.996 % (seed 2: n 13, 87.996 %, it is 0.004 pp inside the window),
`mg_C03_hood_levels_v2` Z 75.223 % (seed 2: n 12, 82.062 %). Z coverage is not deterministic under CPU load; expect A06 to move out of the window on some runs.
Z n = B n on 14/18 problems, so Z pairs will mostly tie; S has the lower n (and more headroom) on 14/18.

Solver code paths: `trial_wallpaper.py` switches behaviour at piece-count thresholds (250 pieces in a tile, 185 for fused 2k/tail). v2 kits have 4-26 pieces and
up to 14-16 kits per sheet, so tiles cross those thresholds and run different code branches than v1 and BTC60 (L = 6000). The thresholds were left unchanged on purpose.
The absolute-mm windows in `trial_wallpaper.py` (`length + 45.0` rescue, `length + 18.0` SLP/razor, `flat_guard_mm` added to `length`) were already relative to L; nothing to change, a unit test pins them (6045 / 6018 at L = 6000).

Runner fixes: `bs_pair_runner.py` and `sweep_pair_runner.py` use `saved_mm2(inp_data, du) = L*W*du` from the input (was 9000000.0);
`build_poc_config.py` `req_density_pct` uses the input's L*W (was 6000.0*1500.0). At L = 6000 the values are identical.
`grep -nE "6000|9000000"` on the owned files finds only comments, docstrings and tests.

Red Laws: `checker/checker.py` SHA-256 before = after = `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`. No val / test_locked, no Vinh / lt_* / NestBench, no 300 s run, no push to main.

## GHA wave `mg18-v2` (18 problems x 3 modes x 3 seeds = 162 pairs; 300 s x 3 CPU per run, one run_tag at a time)

```bash
# 1) calibration: wp21_cleanfix vs wp21_flat_only on Z / B / S, 3 seeds
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp21_cleanfix \
    --base-variant wp21_flat_only --modes Z B S --seeds 42 271828 314159 --run-tag mg18-v2-calib-3seed
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_mini_garment.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_mini_garment.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_mini_garment.json --interval 45

# 2) tilt in B / S (18 x 2 x 3 = 108 pairs); variant wp22_flat_tilt2 exists on this branch
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp22_flat_tilt2 \
    --modes B S --seeds 42 271828 314159 --run-tag mg18-v2-tilt2-bs-3seed
#    then prepare / dispatch / watch with the same config path
```

Score by `dn`, and on ties by `d_next_len_mm` (strip length reached for n+1). `saved_mm2` now uses each input's own L x W.

## Reproduce

```bash
python scripts/build_mini_garment.py --from-source          # rebuild from the saved specs (no GarmentCode needed)
python scripts/build_mini_garment.py --garmentcode <clone of GarmentCode at 3b3c23c>   # regenerate the specs
python scripts/validate_mini_garment.py --gates 1,2,3 --gate4 --spyrrow <patched spyrrow dir> --budget-z 60 --budget-bs 30 --jobs 2
python -m unittest discover -s scripts -p "test_*.py" -v
```
GarmentCode needs `pyyaml svgpathtools svgwrite` and a stub `cairosvg` module (PNG export is not used).
Local numbers are Windows; absolute values on `ubuntu-24.04` will differ, the paired comparison is what GHA measures.
