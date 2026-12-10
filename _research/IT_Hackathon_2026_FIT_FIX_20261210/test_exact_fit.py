import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).parent.resolve()
CHECKER_ROOT = ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
sys.path.insert(0, str(CHECKER_ROOT))
from checker import check as judge
from pipeline import baseline, crop_layout, packing_solver, shape_polygon, sparrow_worker, transform

CASES = json.loads((CHECKER_ROOT/"corpus/reviewed_cases.json").read_text())
OPTIMAL = [c for c in CASES if c["review"]["optimal_n"] is not None]


@pytest.mark.parametrize("case", OPTIMAL, ids=lambda c:c["id"])
def test_baseline_matches_proved_optimum(case):
    out, _ = baseline(case["input"])
    result = judge(case["input"], out)
    assert result["valid"] and result["n"] == case["review"]["optimal_n"]


@pytest.mark.parametrize("case", [c for c in OPTIMAL if c["expected"]["n"] > 0], ids=lambda c:c["id"])
def test_crop_preserves_exact_fit(case):
    out = crop_layout(case["input"], case["output"]["placements"])
    result = judge(case["input"], out)
    assert result["valid"] and result["n"] == case["expected"]["n"]


def test_circle_proxy_has_exact_bounding_box_and_contains_circle():
    from shapely.geometry import Point, Polygon
    shape = np.asarray(shape_polygon({"radius": 1}))
    assert np.allclose(shape.min(axis=0), [-1, -1], atol=1e-12, rtol=0)
    assert np.allclose(shape.max(axis=0), [1, 1], atol=1e-12, rtol=0)
    poly = Polygon(shape)
    assert poly.exterior.distance(Point(0, 0)) >= 1-1e-12


def test_quarter_turn_rectangle_exact_fit():
    data = {"L":3,"W":4,"pieces":[{"id":"r","quantity":1,"vertices":[[0,0],[4,0],[4,3],[0,3]]}]}
    out, _ = baseline(data)
    result = judge(data, out)
    assert result["valid"] and result["n"] == 1
    assert np.array_equal(transform([[4,3]],90,[0,0]), [[-3,4]])


@pytest.mark.parametrize("name", ["opt_one_circle","opt_one_square","opt_two_squares"])
def test_native_packingsolver_exact_fit(tmp_path,name):
    case = next(c for c in OPTIMAL if c["id"] == name)
    payload = packing_solver(case["input"], case["expected"]["n"], 2, 42, tmp_path)
    result = judge(case["input"], payload["output"])
    assert result["valid"] and result["n"] == case["expected"]["n"]


@pytest.mark.parametrize("name", ["opt_one_circle","opt_one_square"])
def test_sparrow_adapter_retains_exact_fit_on_engine_rejection(tmp_path,name):
    case = next(c for c in OPTIMAL if c["id"] == name)
    path=tmp_path/"worker.json"
    sparrow_worker(case["input"], 1, 1, 42, 1, path)
    payload = json.loads(path.read_text())
    assert payload["origin"] in ("sparrow", "baseline_on_engine_rejection")
    result = judge(case["input"], payload["output"])
    assert result["valid"] and result["n"] == 1


def test_row_and_column_gaps_are_exact():
    data={"L":5,"W":2,"pieces":[{"id":"c","quantity":1,"radius":1}]}
    out,_=baseline(data)
    result=judge(data,out)
    assert result["valid"] and result["n"]==2


def test_small_float_boundary_drift_is_recovered_rigidly():
    case=next(c for c in OPTIMAL if c["id"]=="opt_one_square")
    placed=[dict(piece_id='p',vertices=(np.array(case['output']['placements'][0]['vertices'])+[0.0002,-0.0003]).tolist())]
    result=judge(case['input'],crop_layout(case['input'],placed))
    assert result['valid'] and result['n']==1
