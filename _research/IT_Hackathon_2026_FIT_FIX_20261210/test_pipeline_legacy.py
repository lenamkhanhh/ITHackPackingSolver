import copy
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import baseline, check, solve, sparrow_worker


def fixture():
    return {"L": 30, "W": 20, "pieces": [
        {"id": "p", "quantity": 1, "vertices": [[0, 0], [8, 0], [7, 5], [0, 4]]},
        {"id": "c", "quantity": 1, "radius": 2}]}


def valid():
    return {"placements": [
        {"set_id": 1, "piece_id": "p", "vertices": [[0, 0], [8, 0], [7, 5], [0, 4]]},
        {"set_id": 1, "piece_id": "c", "center": [15, 3]}]}


def test_empty_is_valid():
    assert check(fixture(), {"placements": []})["n"] == 0
    assert check(fixture(), {"placements": []})["valid"]


def test_valid_exact_and_rotated():
    assert check(fixture(), valid())["valid"]
    out = valid()
    angle = math.radians(37)
    out["placements"][0]["vertices"] = [
        [5 + x * math.cos(angle) - y * math.sin(angle),
         2 + x * math.sin(angle) + y * math.cos(angle)]
        for x, y in fixture()["pieces"][0]["vertices"]]
    assert check(fixture(), out)["valid"]


@pytest.mark.parametrize("mutation", ["missing", "extra", "unknown", "reflection", "scale",
    "order", "vertices", "outside", "overlap", "gap", "nan", "set_id", "bad_center"])
def test_reject_bad_outputs(mutation):
    out = copy.deepcopy(valid())
    p, c = out["placements"]
    if mutation == "missing": out["placements"].pop()
    if mutation == "extra": out["placements"].append(copy.deepcopy(c))
    if mutation == "unknown": p["piece_id"] = "unknown"
    if mutation == "reflection": p["vertices"] = [[10 - x, y] for x, y in p["vertices"]]
    if mutation == "scale": p["vertices"] = [[x * 1.01, y] for x, y in p["vertices"]]
    if mutation == "order": p["vertices"].reverse()
    if mutation == "vertices": p["vertices"].pop()
    if mutation == "outside": c["center"] = [29, 3]
    if mutation == "overlap": c["center"] = [3, 3]
    if mutation == "gap": c["center"] = [10.5, 0]
    if mutation == "nan": c["center"] = [float("nan"), 4]
    if mutation == "set_id": p["set_id"] = 1.5
    if mutation == "bad_center": c["center"] = [4]
    result = check(fixture(), out)
    assert not result["valid"]
    assert result["n"] == 0


def test_circle_exact_gap_and_contact():
    data = {"L": 10, "W": 4, "pieces": [{"id": "c", "quantity": 2, "radius": 2}]}
    out = {"placements": [{"set_id": 1, "piece_id": "c", "center": [2, 2]},
                          {"set_id": 1, "piece_id": "c", "center": [7, 2]}]}
    assert check(data, out)["valid"]
    out["placements"][1]["center"] = [6, 2]
    assert not check(data, out)["valid"]


def test_concave_hollow_is_usable():
    data = {"L": 15, "W": 15, "pieces": [
        {"id": "L", "quantity": 1, "vertices": [[0, 0], [12, 0], [12, 2], [2, 2], [2, 12], [0, 12]]},
        {"id": "c", "quantity": 1, "radius": 2}]}
    out = {"placements": [dict(set_id=1, piece_id="L", vertices=data["pieces"][0]["vertices"]),
                          dict(set_id=1, piece_id="c", center=[6, 6])]}
    assert check(data, out)["valid"]


def test_baseline_and_impossible():
    out, meta = baseline(fixture())
    assert check(fixture(), out)["valid"]
    assert meta["n"] > 0
    data = fixture()
    data["W"] = 1
    out, meta = baseline(data)
    assert meta["n"] == 0
    assert check(data, out)["valid"]


def test_solve_keeps_incumbent():
    out, meta = solve(fixture(), budget=3, backend="baseline", seed=17)
    assert check(fixture(), out)["valid"]
    assert meta["n"] > 0


def test_cli_e2e(tmp_path):
    inp, out = tmp_path / "in.json", tmp_path / "out.json"
    inp.write_text(json.dumps(fixture()))
    subprocess.run([sys.executable, str(Path(__file__).with_name("pipeline.py")), "solve",
                    "--input", str(inp), "--output", str(out), "--backend", "baseline",
                    "--budget", "3"], check=True, capture_output=True, timeout=10)
    assert check(fixture(), json.loads(out.read_text()))["valid"]


@pytest.mark.parametrize("data", [{"L": -1, "W": 5, "pieces": []},
    {"L": 5, "W": 5, "pieces": [{"id": "p", "quantity": 0, "radius": 2}]}])
def test_bad_input(data):
    with pytest.raises(ValueError):
        baseline(data)


def test_real_sparrow_adapter(tmp_path):
    out = tmp_path / "worker.json"
    sparrow_worker(fixture(), 1, 1, 42, 1, out)
    payload = json.loads(out.read_text())
    assert check(fixture(), payload["output"])["valid"]
    assert check(fixture(), payload["output"])["n"] == 1


def test_packingsolver_adapter(tmp_path):
    from pipeline import packing_solver
    payload = packing_solver(fixture(), 1, 2, 42, tmp_path)
    result = check(fixture(), payload["output"])
    assert result["valid"] and result["n"] == 1


def test_crop_selects_complete_kits():
    from pipeline import crop_layout
    data = fixture()
    # A useless polygon on the left must not force loss of the complete kit on the right.
    placed = [dict(piece_id="p", vertices=data["pieces"][0]["vertices"]),
        dict(piece_id="p", vertices=[[x+40, y] for x, y in data["pieces"][0]["vertices"]]),
        dict(piece_id="c", center=[55, 3])]
    result = check(data, crop_layout(data, placed))
    assert result["valid"] and result["n"] == 1


def test_packingsolver_null_certificate(tmp_path, monkeypatch):
    import pipeline
    def no_solution(cmd, **kwargs):
        Path(cmd[cmd.index("--certificate")+1]).write_text("null")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(pipeline.subprocess, "run", no_solution)
    payload = pipeline.packing_solver(fixture(), 1, 2, 42, tmp_path)
    assert payload["output"] == {"placements": []}


@pytest.mark.parametrize("failure", ["error", "timeout", "bad_output", "valid"])
def test_portfolio_preserves_valid_incumbent(tmp_path, monkeypatch, failure):
    import pipeline
    base, _ = baseline(fixture())
    def fake_run(cmd, **kwargs):
        if failure == "timeout":
            raise subprocess.TimeoutExpired(cmd, 1)
        if failure == "error":
            return subprocess.CompletedProcess(cmd, 1, "", "failed")
        value = valid() if failure == "valid" else {"placements": [{"set_id": 1, "piece_id": "p"}]}
        Path(cmd[cmd.index("--output")+1]).write_text(json.dumps({"output": value, "worker_seconds": 0}))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    def fake_ps(*a, **kw):
        raise RuntimeError("no feasible certificate")
    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)
    monkeypatch.setattr(pipeline, "packing_solver", fake_ps)
    out, meta = solve(fixture(), budget=20, backend="portfolio", workdir=tmp_path)
    assert check(fixture(), out)["valid"]
    assert meta["n"] >= check(fixture(), base)["n"]
    assert len(meta["attempts"]) == 4


@pytest.mark.parametrize("mutation", ["id", "radius", "shape", "clockwise", "empty"])
def test_input_rejects_bad_shapes(mutation):
    data = fixture()
    if mutation == "id": data["pieces"][1]["id"] = "p"
    if mutation == "radius": data["pieces"][1]["radius"] = -1
    if mutation == "shape": data["pieces"][0]["vertices"] = [[0, 0], [1, 1]]
    if mutation == "clockwise": data["pieces"][0]["vertices"].reverse()
    if mutation == "empty": data["pieces"] = []
    with pytest.raises(ValueError):
        baseline(data)


def test_invalid_backend_and_output_schema():
    assert not check(fixture(), {"placements": {}})["valid"]
    with pytest.raises(ValueError):
        solve(fixture(), backend="invalid")
