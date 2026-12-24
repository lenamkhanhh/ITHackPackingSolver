"""Gate 5 for RealGarment v2: Gates 1-2 on every case + manifest integrity (fast, no solver, no network).

    pytest -q scripts/test_realgarment_v2.py
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "bench" / "data" / "realgarment_v2" / "tools"
sys.path.insert(0, str(TOOLS))
import rg2_common as C  # noqa: E402

MANIFEST = C.load_manifest()
ROWS = MANIFEST["rows"]
IDS = [r["id"] for r in ROWS]


@pytest.fixture(scope="module", params=ROWS, ids=IDS)
def row_case(request):
    row = request.param
    return row, C.load_case(row)


# ------------------------------------------------------------------------------------------------
# Suite level
# ------------------------------------------------------------------------------------------------


def test_case_count_and_unique_ids():
    assert 60 <= len(ROWS) <= 100
    assert MANIFEST["count"] == len(ROWS)
    assert len(set(IDS)) == len(IDS)
    files = sorted(p.name for p in C.DATA_DIR.glob("rg2_*.json"))
    assert files == sorted(Path(r["file"]).name for r in ROWS), "case files on disk differ from the manifest"


def test_files_inside_dataset_and_sha256():
    for r in ROWS:
        rel = Path(r["file"]).as_posix()
        assert rel.startswith("bench/data/realgarment_v2/rg2_"), rel
        assert C.sha256_file(C.ROOT / rel) == r["sha256"], r["id"]


def test_checker_is_the_frozen_one():
    assert C.sha256_file(C.ROOT / "checker" / "checker.py") == C.CHECKER_SHA


def test_rotation_modes_balanced():
    n = Counter(r["rotation"] for r in ROWS)
    assert set(n) == {"Z", "B", "S"}
    assert min(n.values()) >= 0.28 * len(ROWS), n


def test_ub_window_for_every_case():
    ubs = [r["ub"] for r in ROWS]
    assert min(ubs) >= C.UB_MIN and max(ubs) <= C.UB_MAX
    assert sum(1 for u in ubs if u <= 3) == 0


def test_circle_cases_present():
    assert sum(1 for r in ROWS if r["features"]["circles"] > 0) >= 5


def test_families_and_sources():
    fam = Counter(r["family"] for r in ROWS)
    assert set(fam) == {"rg", "fs", "up"}
    for r in ROWS:
        src = r["source"]
        if r["family"] == "rg":
            assert (C.ROOT / src["base"]).exists()
            assert src["base"].startswith("RealGarment-100/Individual-18/")
        elif r["family"] == "fs":
            exports = src.get("exports") or [src["export"]]
            for e in exports:
                rec = json.loads((C.ROOT / e).read_text(encoding="utf-8"))
                assert rec["version"] == "4.10.2" and not rec["errors"], e


def test_no_holdout_paths_referenced():
    text = C.MANIFEST.read_text(encoding="utf-8")
    for bad in C.FORBIDDEN_PARTS:
        assert bad not in text


def test_rg100_bug1_real_073_fixed():
    """real_073 (denim_jacket_full S+M, 32 types) crashed checker.py; its v2 successor must load."""
    rows = [r for r in ROWS if r["source"].get("rg100_case", "").endswith("real_073_denim_jacket_full_S_M_rotS.json")]
    assert len(rows) == 1
    case = C.load_case(rows[0])
    assert len(case["pieces"]) <= 30
    assert C.gate1_errors(case) == []


def test_rg100_bug2_sheet_sizes_fixed():
    """Every case taken from a RealGarment-100 bundle now sits on a factory roll with 5 <= ub <= 35."""
    rg = [r for r in ROWS if r["family"] == "rg"]
    assert any(len(r["sizes"]) > 1 for r in rg)
    for r in rg:
        assert r["W"] in C.ALLOWED_W and r["L"] in C.ALLOWED_L
        assert C.UB_MIN <= r["ub"] <= C.UB_MAX, r["id"]


def test_ratio_markers_present():
    ratios = [r for r in ROWS if r.get("ratio")]
    assert len(ratios) >= 8
    assert any(":2" in r["ratio"] for r in ratios)


def test_gate4_smoke_results_recorded():
    g4 = json.loads((C.DATA_DIR / "validation" / "gate4_smoke.json").read_text(encoding="utf-8"))
    assert set(g4) == {"Z", "B", "S", "circle"}
    for slot, r in g4.items():
        assert r["ok"] and r["valid"] and not r["crash"], slot
        assert r["n"] >= 1 and r["gap_lower_bound_mm"] >= 1.0001, slot
        assert r["budget_s"] <= 5.0
        row = next(x for x in ROWS if x["id"] == r["case"])
        if slot in ("Z", "B", "S"):
            assert row["rotation"] == slot
        else:
            assert row["features"]["circles"] > 0


def test_previews_rendered():
    for r in ROWS:
        assert (C.PREVIEW_DIR / f"{r['id']}.png").exists(), r["id"]


# ------------------------------------------------------------------------------------------------
# Per case: Gate 1 (checker + geometry) and Gate 2 (ub, roll, piece sizes)
# ------------------------------------------------------------------------------------------------


def test_gate1_checker_and_geometry(row_case):
    row, case = row_case
    assert C.gate1_errors(case) == []


def test_gate2_sensitivity_and_realism(row_case):
    row, case = row_case
    assert C.gate2_errors(case, row) == []


def test_manifest_features_match_file(row_case):
    row, case = row_case
    f = C.case_features(case)
    assert f["types"] == row["features"]["types"]
    assert f["pieces_per_kit"] == row["features"]["pieces_per_kit"]
    assert math.isclose(f["kit_area_mm2"], row["features"]["kit_area_mm2"], abs_tol=0.11)
    assert f["ub"] == row["ub"]


def test_mirror_pairs_are_true_mirrors(row_case):
    """Left/right types (suffix _L/_R) are reflections of each other across the grain axis."""
    from shapely.geometry import Polygon

    row, case = row_case
    by_id = {p["id"]: p for p in case["pieces"]}
    for pid, p in by_id.items():
        if not pid.endswith("_L") or pid[:-2] + "_R" not in by_id:
            continue
        q = by_id[pid[:-2] + "_R"]
        a, b = Polygon(p["vertices"]), Polygon(q["vertices"])
        assert math.isclose(a.area, b.area, rel_tol=1e-4), pid
        mirrored = Polygon([(x, -y) for x, y in p["vertices"]])
        dy = b.bounds[1] - mirrored.bounds[1]
        dx = b.bounds[0] - mirrored.bounds[0]
        moved = Polygon([(x + dx, -y + dy) for x, y in p["vertices"]])
        assert moved.symmetric_difference(b).area <= 1e-3 * a.area, pid
