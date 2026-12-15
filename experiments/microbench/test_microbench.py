"""Unit tests for experiments/microbench (no Sparrow binary calls)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from experiments.microbench.make_instance import (
    MIN_ITEM_SEPARATION,
    build_sparrow_instance,
    compute_kit_area,
    piece_area,
)
from experiments.microbench.measure import measure_solution, transform_vertices
from experiments.microbench.pair_init import build_pair_init_solution, find_best_pair
from experiments.microbench.run_shard import select_shard_cases, split_time
from experiments.microbench.m1m2_run import split_ec
from experiments.microbench.m1m2_summarize import compute_m1m2_summary, enrich_rows, render_m1m2_markdown
from experiments.microbench.summarize import compute_summary, paired_bootstrap_ci, render_markdown

REPO_ROOT = Path(__file__).resolve().parents[2]


def _rect_vertices(w: float, h: float) -> list[list[float]]:
    return [[0.0, 0.0], [w, 0.0], [w, h], [0.0, h]]


def test_rectangle_area_and_density_exact():
    """Known rectangle example: verify exact kit_area, Lk, density, and valid=True."""
    # Single rectangle 100 x 50, quantity=2, W=200, k=2 => 4 copies total
    # Kit area = 2 * (100 * 50) = 10000; 2 kits area = 20000.
    case = {
        "L": 6000,
        "W": 200,
        "pieces": [
            {"id": "r0", "quantity": 2, "vertices": _rect_vertices(100.0, 50.0)},
        ],
    }
    assert math.isclose(compute_kit_area(case), 10000.0, rel_tol=1e-12)

    # Place 4 rectangles in a 2x2 grid with 2.0 mm gap (> 1.0 mm) inside y in [0, 200]:
    # x in [10, 110] and [112, 212] => Lk = 212 - 10 = 202.0
    # y in [10, 60] and [62, 112]   => inside [0, 200]
    solution = {
        "solution": {
            "strip_width": 220.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [10.0, 10.0]}},
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [112.0, 10.0]}},
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [10.0, 62.0]}},
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [112.0, 62.0]}},
                ],
                "density": 0.0,
            },
            "density": 0.0,
            "run_time_sec": 1,
        }
    }

    res = measure_solution(case, solution, k=2)
    assert res["valid"] is True
    assert math.isclose(res["kit_area"], 10000.0, rel_tol=1e-12)
    assert math.isclose(res["Lk"], 202.0, rel_tol=1e-9)
    expected_density = (2 * 10000.0) / (202.0 * 200.0)
    assert math.isclose(res["density"], expected_density, rel_tol=1e-9)
    assert res["min_pair_gap"] is None or res["min_pair_gap"] >= 1.0


def test_measure_rejects_half_mm_gap():
    """measure.py must report valid=False when two pieces are separated by only 0.5 mm."""
    case = {
        "L": 6000,
        "W": 200,
        "pieces": [
            {"id": "r0", "quantity": 2, "vertices": _rect_vertices(100.0, 50.0)},
        ],
    }
    solution = {
        "solution": {
            "strip_width": 250.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [5.0, 10.0]}},
                    # Gap is 105.5 - 105.0 = 0.5 mm < 1.0 mm
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [105.5, 10.0]}},
                ],
                "density": 0.0,
            },
            "density": 0.0,
            "run_time_sec": 1,
        }
    }
    res = measure_solution(case, solution, k=1)
    assert res["valid"] is False
    assert res["min_pair_gap"] is not None
    assert math.isclose(res["min_pair_gap"], 0.5, abs_tol=1e-6)


def test_measure_rejects_y_out_of_bounds_and_wrong_count():
    """measure.py rejects pieces extending outside [0, W] or missing copies."""
    case = {
        "L": 6000,
        "W": 100,
        "pieces": [
            {"id": "r0", "quantity": 1, "vertices": _rect_vertices(50.0, 50.0)},
        ],
    }
    # Piece extends to y=105 > W=100
    bad_y = {
        "solution": {
            "strip_width": 100.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [10.0, 55.0]}},
                ],
                "density": 0.0,
            },
        }
    }
    res_y = measure_solution(case, bad_y, k=1)
    assert res_y["valid"] is False

    # Missing piece for k=2
    good_k1 = {
        "solution": {
            "strip_width": 100.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [10.0, 10.0]}},
                ],
                "density": 0.0,
            },
        }
    }
    res_cnt = measure_solution(case, good_k1, k=2)
    assert res_cnt["valid"] is False


def test_circle_instance_and_area_and_gap():
    """Circles use pi*r^2 area, discrete [0] orientation, and exact gap checks."""
    case = {
        "L": 6000,
        "W": 300,
        "pieces": [
            {"id": "c0", "quantity": 2, "radius": 20},
        ],
    }
    assert math.isclose(piece_area(case["pieces"][0]), math.pi * 400.0, rel_tol=1e-12)
    assert math.isclose(compute_kit_area(case), 2.0 * math.pi * 400.0, rel_tol=1e-12)

    inst = build_sparrow_instance(case, k=3, name="circle_test")
    assert inst["min_item_separation"] == MIN_ITEM_SEPARATION
    assert inst["strip_height"] == 300.0
    assert inst["items"][0]["demand"] == 6
    assert inst["items"][0]["orientation"] == {"rotation": {"mode": "discrete", "angles": [0.0]}}

    # Two circles radius 20 at (30, 50) and (71.5, 50): center dist 41.5 => gap 1.5 >= 1.0
    sol_ok = {
        "solution": {
            "strip_width": 100.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [30.0, 50.0]}},
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [71.5, 50.0]}},
                ],
                "density": 0.0,
            },
        }
    }
    res_ok = measure_solution(case, sol_ok, k=1)
    assert res_ok["valid"] is True
    assert math.isclose(res_ok["Lk"], (71.5 + 20.0) - (30.0 - 20.0), rel_tol=1e-9)

    # Centers 40.5 apart => gap 0.5 < 1.0
    sol_bad = {
        "solution": {
            "strip_width": 100.0,
            "layout": {
                "container_id": 0,
                "placed_items": [
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [30.0, 50.0]}},
                    {"item_id": 0, "transformation": {"rotation": 0.0, "translation": [70.5, 50.0]}},
                ],
                "density": 0.0,
            },
        }
    }
    assert measure_solution(case, sol_bad, k=1)["valid"] is False


def test_pair_init_gap_and_bbox_triangle_and_rectangle():
    """pair_init produces pairs separated by >= 1.02 mm with bbox <= side-by-side placement."""
    # Right triangle: nests tightly with its 180-deg copy!
    tri = {"id": "tri", "quantity": 2, "vertices": [[0.0, 0.0], [100.0, 0.0], [0.0, 60.0]]}
    pair_tri = find_best_pair(tri, gap=1.02, strip_height=1500.0)

    poly_a = Polygon(transform_vertices(tri["vertices"], pair_tri.rot_a_deg, pair_tri.trans_a))
    poly_b = Polygon(transform_vertices(tri["vertices"], pair_tri.rot_b_deg, pair_tri.trans_b))
    actual_gap = poly_a.distance(poly_b)
    assert actual_gap >= 1.02 - 1e-6

    # Side-by-side bbox area of two axis-aligned 100x60 triangles is min((201.02)*60, 100*(121.02)) = 12061.2
    side_by_side_area = min((200.0 + 1.02) * 60.0, 100.0 * (120.0 + 1.02))
    assert pair_tri.bbox_area <= side_by_side_area + 1e-6
    # Triangle + 180-deg copy should beat side-by-side significantly (nearly half the area!)
    assert pair_tri.bbox_area < 0.75 * side_by_side_area

    # Rectangle: pair bbox must be <= side-by-side and gap >= 1.02 mm
    rect = {"id": "rect", "quantity": 2, "vertices": _rect_vertices(80.0, 40.0)}
    pair_rect = find_best_pair(rect, gap=1.02, strip_height=1500.0)
    ra = Polygon(transform_vertices(rect["vertices"], pair_rect.rot_a_deg, pair_rect.trans_a))
    rb = Polygon(transform_vertices(rect["vertices"], pair_rect.rot_b_deg, pair_rect.trans_b))
    assert ra.distance(rb) >= 1.02 - 1e-6
    rect_sbs = min((160.0 + 1.02) * 40.0, 80.0 * (80.0 + 1.02))
    assert pair_rect.bbox_area <= rect_sbs + 1e-4

    # Full warm-start solution JSON validates cleanly under measure_solution
    case = {"L": 6000, "W": 1500, "pieces": [tri, rect]}
    warm = build_pair_init_solution(case, k=4, name="test_warm")
    assert warm["name"] == "test_warm"
    assert warm["min_item_separation"] == 1.02
    assert warm["strip_height"] == 1500.0
    assert len(warm["solution"]["layout"]["placed_items"]) == 4 * (2 + 2)
    measured = measure_solution(case, warm, k=4)
    assert measured["valid"] is True
    assert measured["min_pair_gap"] >= 1.02 - 1e-5


def test_split_time_and_sharding():
    assert split_time(30) == (24, 6)
    assert split_time(8) == (6, 2)
    assert split_time(16) == (13, 3)
    assert split_time(32) == (26, 6)
    assert split_time(64) == (51, 13)

    cases = [f"set_{i:06d}" for i in range(40)]
    seen = []
    for s in range(20):
        part = select_shard_cases(cases, s, 20)
        assert len(part) == 2
        seen.extend(part)
    assert sorted(seen) == cases


def test_cases_file_and_locked_exclusion():
    cases_path = REPO_ROOT / "experiments" / "microbench" / "CASES.txt"
    cases = [line.strip() for line in cases_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(cases) == 40
    assert len(set(cases)) == 40
    assert cases == sorted(cases)

    # Verify all exist in bench/data/btc/
    btc_dir = REPO_ROOT / "bench" / "data" / "btc"
    for c in cases:
        assert (btc_dir / f"{c}.json").exists(), f"Missing BTC file {c}"

    # Verify zero overlap with locked cases in bench/splits and locked plans (never touching test_locked dir)
    locked: set[str] = set()
    for mf in [
        REPO_ROOT / "bench" / "splits" / "manifest.jsonl",
        REPO_ROOT / "bench" / "splits" / "manifest_certified.jsonl",
    ]:
        if mf.exists():
            for line in mf.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                if "locked" in str(r.get("split", "")).lower() or "locked" in str(r.get("input_path", "")).lower():
                    locked.add(str(r.get("id", "")).split("__")[0])
    for pf in [
        REPO_ROOT / "bench" / "plans" / "E2E" / "STEP8_LOCKED_PLAN.json",
        REPO_ROOT / "bench" / "plans" / "E2E" / "STEP8_LOCKED_REFERENCE_PLAN.json",
    ]:
        if pf.exists():
            d = json.loads(pf.read_text(encoding="utf-8"))
            for item in d.get("cases", []):
                cid = item.get("id") if isinstance(item, dict) else item
                if cid:
                    locked.add(str(cid).split("__")[0])

    overlap = set(cases) & locked
    assert not overlap, f"CASES.txt contains locked cases: {overlap}"


def test_summarize_deterministic_and_excludes_invalid():
    """summarize.py excludes valid=False rows and produces deterministic bootstrap CI."""
    rows = []
    for i in range(4):
        case = f"set_{i:06d}"
        for k, d_base in ((1, 0.70), (2, 0.72), (4, 0.74), (8, 0.77)):
            for seed, jitter in ((1, 0.0), (2, 0.01)):
                rows.append(
                    {
                        "case": case,
                        "exp": "E1-fixed",
                        "k": k,
                        "T": 30,
                        "seed": seed,
                        "valid": True,
                        "Lk": 1000.0,
                        "density": d_base + jitter + 0.005 * i,
                        "kit_area": 100000.0,
                        "sparrow_exit": 0,
                        "wall_s": 30.1,
                    }
                )
                rows.append(
                    {
                        "case": case,
                        "exp": "E1-scaled",
                        "k": k,
                        "T": 8 * k,
                        "seed": seed,
                        "valid": True,
                        "Lk": 1000.0,
                        "density": d_base + jitter + 0.005 * i,
                        "kit_area": 100000.0,
                        "sparrow_exit": 0,
                        "wall_s": 8 * k + 0.1,
                    }
                )
        for seed, jitter in ((1, 0.0), (2, 0.01)):
            rows.append(
                {
                    "case": case,
                    "exp": "E2-pair",
                    "k": 4,
                    "T": 30,
                    "seed": seed,
                    "valid": True,
                    "Lk": 990.0,
                    "density": 0.75 + jitter + 0.005 * i,
                    "kit_area": 100000.0,
                    "sparrow_exit": 0,
                    "wall_s": 30.1,
                }
            )
    # Add an invalid row with bogus huge density 9.99; must be excluded from means!
    rows[0]["valid"] = False
    rows[0]["density"] = 9.99

    s1 = compute_summary(rows, expected_cases=4)
    s2 = compute_summary(rows, expected_cases=4)
    assert s1["e1_table"]["E1-fixed"][1]["n_valid"] == 7
    assert s1["e1_table"]["E1-fixed"][1]["mean"] < 1.0
    assert math.isclose(s1["e1_deltas"]["E1-fixed"]["ci_low"], s2["e1_deltas"]["E1-fixed"]["ci_low"], rel_tol=0.0)
    assert math.isclose(s1["e2"]["mean"], 0.01, abs_tol=1e-9)
    assert s1["validity"]["E1-fixed"]["invalid_geom"] == 1
    assert s1["validity"]["TOTAL"]["valid"] == len(rows) - 1

    md = render_markdown(s1)
    assert "## 1. E1:" in md
    assert "## 2. E1:" in md
    assert "## 3. Nhiễu theo seed:" in md
    assert "## 4. E2:" in md
    assert "## 5. Số lượt hợp lệ" in md

    ci = paired_bootstrap_ci([0.01, 0.02, 0.03, 0.04], n_resamples=10_000, seed=0)
    assert ci["ci_low"] <= ci["mean"] <= ci["ci_high"]


def test_m1m2_split_and_selection_rule():
    """Verify M1/M2 time split, excess_n1/flip computation, and 0.5% CI selection rule."""
    assert split_ec(23) == (18, 5)
    assert split_ec(70) == (56, 14)
    assert split_ec(8) == (6, 2)
    assert split_ec(15, compress_only=True) == (0, 15)

    # Construct 10 cases where C beats A by ~1% consistently (and B beats A by 0.2%)
    default_n = {f"set_{i:06d}": 29 for i in range(10)}
    raw = []
    for i in range(10):
        cid = f"set_{i:06d}"
        # (n+1) = 30 => 6000 / 30 = 200.0 mm/kit threshold for flip
        raw.extend(
            [
                {"case": cid, "config": "A", "best_len_per_kit": 201.0 + 0.1 * i, "best_k": 3, "valid": True},
                {"case": cid, "config": "B", "best_len_per_kit": 200.6 + 0.1 * i, "best_k": 3, "valid": True},
                {"case": cid, "config": "C", "best_len_per_kit": 198.5 + 0.1 * i, "best_k": 3, "valid": True},
                {"case": cid, "config": "D", "best_len_per_kit": 200.8 + 0.1 * i, "best_k": 3, "valid": True},
            ]
        )
    enriched = enrich_rows(raw, default_n)
    # For case 0, C has lpk=198.5 => (30*198.5/6000)-1 = -0.0075 <= 0 => flip=1
    c0 = [r for r in enriched if r["case"] == "set_000000" and r["config"] == "C"][0]
    assert math.isclose(c0["excess_n1"], 30 * 198.5 / 6000.0 - 1.0, abs_tol=1e-7)
    assert c0["flip"] == 1

    s = compute_m1m2_summary(enriched)
    assert s["selected_c1"] == "C"
    assert s["deltas_vs_a"]["C"]["qualifies"] is True
    assert s["deltas_vs_a"]["B"]["qualifies"] is False
    md = render_m1m2_markdown(s)
    assert "Cấu hình chọn cho C1:" in md

    # If no config reaches 0.5%, must fall back to B
    raw_flat = []
    for i in range(10):
        cid = f"set_{i:06d}"
        for cfg in ("A", "B", "C", "D"):
            raw_flat.append({"case": cid, "config": cfg, "best_len_per_kit": 200.0, "best_k": 2, "valid": True})
    s_flat = compute_m1m2_summary(enrich_rows(raw_flat, default_n))
    assert s_flat["selected_c1"] == "B"

