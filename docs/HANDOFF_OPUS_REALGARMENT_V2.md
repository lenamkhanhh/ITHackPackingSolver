# Handoff Master Plan — Chat Claude Opus #2: RealGarment v2 CAD Test Suite

**Date:** 2026-12-24
**Isolated Branch:** `feat/realgarment-v2` (branched from `origin/main`)
**Parallelism:** Runs **100% independently** alongside Chat Opus #1 (`research/wp23-e2e-tonight`, solver & GHA).

---

## 0. Strict Isolation & Red Laws (MANDATORY)

1. **Create & stay on your own branch:** `git fetch origin && git checkout -b feat/realgarment-v2 origin/main`.
2. **ONLY create/edit files inside:**
   - `bench/data/realgarment_v2/` (JSON tests, `manifest.json`, `README.md`, `previews/*.png`)
   - `scripts/test_realgarment_v2.py` (automated pytest validator)
3. **NEVER modify:** `RealGarment-100/` (preserve teammate's raw original), `checker/checker.py`, `solver/`, `experiments/`, `bench/splits/manifest.jsonl`, `bench/data/mini_garment/`.
4. **NEVER open or inspect:** `bench/data/locked/` or `bench/data/val/` (holdout).
5. **NEVER dispatch any GitHub Actions jobs** (leave all 8 GHA accounts 100% free for Chat Opus #1!).

---

## 1. Context & Audit of Existing Garment Datasets on `main`

| Suite | Location | Strengths | Exact Gaps to Fix in `RealGarment v2` |
|---|---|---|---|
| **Claude `Mini Garment v2`** | `bench/data/mini_garment/` (`18` cases) | `18/18` pass `checker.py`; `L=12–14m`, `W=1500mm`; `ub=8..16` (med `13`, `0` cases `ub ≤ 3`); clean pytest suite | Only `18` cases; parametric curves; no circle (`radius`) pieces; fixed `W=1500mm` |
| **Thành `RealGarment-100`** | `RealGarment-100/` (`100` cases, PR #8) | Genuine traced CAD garments (`28` base patterns: jeans, blazer, dress, jackets, cargo, raglan, bucket hat); `0/100` invalid polygons; `0/100` oversize; balanced `33Z / 34S / 33B`; includes BTC circle `radius` pieces (`real_045..048`) | **Bug 1:** `real_073_denim_jacket_full_S_M_rotS.json` crashes `checker.py` (`> 30` piece types, limit is `1..30`).<br>**Bug 2:** Hardcoded `L=6000 × 1500mm` on all 100 cases → `23/100` multi-size bundles have `ub ≤ 3` (`2` cases `ub=1`, 1 bundle = `56%` of sheet). |

---

## 2. Target Specification for `bench/data/realgarment_v2/` (`60–100` Clean Cases)

### 2.1 Upgraded Core from `RealGarment-100`
- Preserve the genuine CAD geometry from `RealGarment-100/`, fixing BOTH bugs:
  1. Fix `real_073_denim_jacket_full_S_M_rotS.json` by merging identical/symmetric small piece types (pockets/cuffs/tabs) so `piece_types ≤ 30` (`100%` pass `checker/checker.py`).
  2. Replace hardcoded `6000 × 1500` on multi-size bundles with realistic textile factory roll sizes (`W ∈ {1100, 1450, 1500, 1600, 1800} mm`, `L ∈ {6000, 9000, 12000, 15000} mm`) so **100% of cases satisfy `5 ≤ ub ≤ 35`**.

### 2.2 Expanded Real-World CAD Diversity (No Synthetic Triangles / Toy Shapes)
Research genuine industrial apparel & CNC pattern drafting to add high-value missing archetypes:
- **Realistic factory size-ratio markers:** e.g., `1S : 2M : 2L : 1XL` nested sets (not only `1:1:1`).
- **Missing apparel & cutting archetypes:**
  - Tailored suit jacket (curved 2-piece sleeve + shawl/notched lapel + facings)
  - Raglan hoodie (curved 2-panel hood + kangaroo pocket + ribbed cuffs/hem)
  - Flared A-line / pleated / circle-panel skirt (deep concave arcs)
  - Industrial workwear / PPE coverall (very long continuous torso-leg panels)
  - Activewear leggings / swimwear (high aspect ratio + deep crotch/gusset curves)
  - Leather bag / footwear upper / sofa upholstery panels (huge main panels mixed with tiny gussets/straps, area ratio `20x–80x`)
  - Mixed **circle (`radius`) + polygon** cases (caps, bucket hats, circular yokes/pads) using official BTC circle format.
- **Balanced rotation modes (`"rotation": "Z" | "B" | "S"`):** deliberately include hard **Mode B (`0°/180°`)** and **Mode S (`0°/90°/180°/270°`)** cases with deep interlocking cavities (armholes, rises, collars) and long thin strips (waistbands, straps, plackets).

---

## 3. Mandatory 5-Gate Validation Loop (Fix Any Failure Before Committing)

1. **Gate 1 — Official `checker/checker.py` 100% Pass:**
   - Parse every single JSON through `checker/checker.py`.
   - `1 ≤ len(pieces) ≤ 30`, valid simple polygons (`shapely.is_valid` and `is_simple`), no duplicate/collinear junk vertices, all pieces fit strictly inside `L × W` under the file's declared `"rotation"` mode.
2. **Gate 2 — Benchmark Sensitivity & Realism:**
   - `100%` of cases have `5 ≤ ub ≤ 35` (`0` cases with `ub ≤ 3`).
   - Realistic physical piece sizes (`40–1400 mm`), zero NaN/negative/degenerate areas.
3. **Gate 3 — Visual CAD Proof Sheets:**
   - Render clean PNG contact sheets of all new/fixed garment sets into `bench/data/realgarment_v2/previews/`.
   - Visually inspect silhouettes & proportions (smooth armhole/neckline/crotch curves, zero spikes/self-crossings/collapsed edges, proportional sleeves vs bodices).
4. **Gate 4 — Fast Local Smoke Solve (`~5s/case`):**
   - Run a quick `5s` local smoke solve on 4 representative cases (`Z`, `B`, `S`, and 1 circle `radius` case) and score with official `checker/checker.py` (`0` crashes, `margin_audit ≥ 1.0001 mm`).
5. **Gate 5 — Automated Pytest Gate:**
   - Write `scripts/test_realgarment_v2.py` verifying Gates 1–2 across all cases in `bench/data/realgarment_v2/`.
   - Verify `pytest -q scripts/test_realgarment_v2.py` passes **100%**.

---

## 4. Deliverable

- Commit cleanly and push to **`origin/feat/realgarment-v2`** (do **NOT** merge to `main` yourself so Chat #1 stays conflict-free).
- Include `bench/data/realgarment_v2/README.md` with a concise comparison table: **`RealGarment-100` vs `Mini Garment v2` vs `RealGarment v2`**.
