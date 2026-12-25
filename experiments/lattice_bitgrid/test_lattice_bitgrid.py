"""Fast tests for the v3 wrapper (`v3_wrapper.py`). Run: python -m pytest experiments/lattice_bitgrid/test_lattice_bitgrid.py"""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import stat
import sys

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import v3_wrapper as w  # noqa: E402

RECT = [[0.0, 0.0], [100.0, 0.0], [100.0, 50.0], [0.0, 50.0]]
ORIG_W_GT_L = {
    "L": 1000, "W": 3000, "rotation": "B",
    "pieces": [{"id": "a", "quantity": 1, "vertices": RECT}, {"id": "c", "quantity": 1, "radius": 20}],
}


@pytest.fixture(scope="module")
def graders():
    return w.load_graders()


def place_rect(local, angle_deg, tx, ty):
    """World vertices = R(angle) * local + t, in the solver frame (same convention as the Rust core)."""
    c, s = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    c, s = (round(c, 12), round(s, 12))
    return [[c * x - s * y + tx, s * x + c * y + ty] for x, y in local]


def solver_frame_solution(angle_deg):
    """Hand-built solution of ORIG_W_GT_L in the rotated (solver) frame, one kit, rect at `angle_deg`."""
    rot = w.rotate_instance_w_gt_l(ORIG_W_GT_L)
    local = rot["pieces"][0]["vertices"]
    return rot, {"placements": [
        {"set_id": 0, "piece_id": "a", "vertices": place_rect(local, angle_deg, 500.0, 500.0)},
        {"set_id": 0, "piece_id": "c", "center": [1000.0, 500.0]},
    ]}


# --------------------------------------------------------------------------- W > L rotation
def test_rotate_then_inverse_transform_is_exact():
    # finals_smoke_runner.make_w_gt_l_problem is the exact inverse of rotate_instance_w_gt_l
    rot = w.rotate_instance_w_gt_l(ORIG_W_GT_L)
    assert (rot["L"], rot["W"]) == (3000, 1000)
    back = copy.deepcopy(rot)
    back["L"], back["W"] = rot["W"], rot["L"]
    for p in back["pieces"]:
        if "vertices" in p:
            p["vertices"] = [[-float(y), float(x)] for x, y in p["vertices"]]
    assert (back["L"], back["W"]) == (1000, 3000)
    assert back["pieces"][0]["vertices"] == RECT and back["pieces"][1] == ORIG_W_GT_L["pieces"][1]


@pytest.mark.parametrize("angle", [0.0, 180.0])
def test_unrotate_round_trip_keeps_mode_b_angles(graders, angle):
    rot, sol = solver_frame_solution(angle)
    assert graders["check"](rot, sol)["valid"]  # valid in the solver frame
    out = w.unrotate_output_w_gt_l(sol, ORIG_W_GT_L["L"])
    verdict = graders["check"](ORIG_W_GT_L, out)  # and in the original frame
    assert verdict["valid"] and verdict["n"] == 1
    assert graders["orientation"](ORIG_W_GT_L, out, "B")["ok"]
    # unrotate must not change the input solution and rounds to 9 decimals
    assert sol["placements"][1]["center"] == [1000.0, 500.0]
    assert out["placements"][1]["center"] == [round(1000 - 500.0, 9), 1000.0]


def test_unrotate_keeps_mode_s_angle_and_flags_180(graders):
    _, sol0 = solver_frame_solution(0.0)
    _, sol180 = solver_frame_solution(180.0)
    out0 = w.unrotate_output_w_gt_l(sol0, 1000)
    out180 = w.unrotate_output_w_gt_l(sol180, 1000)
    assert graders["orientation"](ORIG_W_GT_L, out0, "S")["ok"]
    assert not graders["orientation"](ORIG_W_GT_L, out180, "S")["ok"]


# --------------------------------------------------------------------------- mode resolution
def test_mode_resolution_order(monkeypatch):
    monkeypatch.delenv("BOLT_ORIENTATION_MODE", raising=False)
    assert w.resolve_mode({"rotation": "B"}, "S") == "S"  # CLI beats file
    assert w.resolve_mode({"rotation": "b"}, "auto") == "B"  # file beats env
    monkeypatch.setenv("BOLT_ORIENTATION_MODE", "S")
    assert w.resolve_mode({"rotation": "B"}, "auto") == "B"
    assert w.resolve_mode({}, "auto") == "S"  # env beats default
    assert w.resolve_mode({"rotation": "nonsense"}, "auto") == "S"
    monkeypatch.delenv("BOLT_ORIENTATION_MODE")
    assert w.resolve_mode({}, "auto") == "Z"
    assert w.resolve_mode({}, "z") == "Z"
    with pytest.raises(ValueError):
        w.resolve_mode({}, "X")
    monkeypatch.setenv("BOLT_ORIENTATION_MODE", "Q")
    with pytest.raises(ValueError):
        w.resolve_mode({}, "auto")


# --------------------------------------------------------------------------- circles
def test_circle_output_is_center_only(graders):
    _, sol = solver_frame_solution(0.0)
    out = w.unrotate_output_w_gt_l(sol, 1000)
    circle = out["placements"][1]
    assert set(circle) == {"set_id", "piece_id", "center"}
    bad = copy.deepcopy(out)
    bad["placements"][1]["vertices"] = [[0, 0], [1, 0], [1, 1]]
    assert graders["check"](ORIG_W_GT_L, out)["valid"]
    assert not graders["check"](ORIG_W_GT_L, bad)["valid"]  # checker rejects vertices on a circle


# --------------------------------------------------------------------------- orientation check
def test_orientation_check_mode_s_and_b(graders):
    inst = {"L": 1000, "W": 500, "rotation": "S", "pieces": [{"id": "a", "quantity": 1, "vertices": RECT}]}

    def sol(angle):
        return {"placements": [{"set_id": 0, "piece_id": "a", "vertices": place_rect(RECT, angle, 400.0, 250.0)}]}

    assert graders["orientation"](inst, sol(0.0), "S")["ok"]
    assert graders["orientation"](inst, sol(0.0), "B")["ok"]
    assert graders["orientation"](inst, sol(180.0), "B")["ok"]
    assert not graders["orientation"](inst, sol(180.0), "S")["ok"]
    res90 = graders["orientation"](inst, sol(90.0), "S")
    assert not res90["ok"] and res90["violations"][0]["rot_deg"] == pytest.approx(90.0, abs=1e-3)
    assert not graders["orientation"](inst, sol(90.0), "B")["ok"]
    assert graders["orientation"](inst, sol(90.0), "Z")["ok"]  # Mode Z: nothing to check
    assert graders["orientation"](inst, sol(0.0), "S")["checked"] == 1


# --------------------------------------------------------------------------- wrapper fallbacks
TINY = {"L": 600, "W": 300, "rotation": "Z", "pieces": [{"id": "a", "quantity": 1, "vertices": RECT}]}


def write_instance(tmp_path, data=TINY):
    p = tmp_path / "in.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def make_fake_binary(tmp_path, body):
    """Executable that runs python `body` (argv[1] = input, argv[2] = output)."""
    script = tmp_path / "fake_solver.py"
    script.write_text(body, encoding="utf-8")
    if os.name == "nt":
        exe = tmp_path / "fake_solver.bat"
        exe.write_text(f'@echo off\r\n"{sys.executable}" "{script}" %*\r\nexit /b %ERRORLEVEL%\r\n', encoding="utf-8")
    else:
        exe = tmp_path / "fake_solver.sh"
        exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


def assert_empty_valid_output(out_path, summary):
    assert json.loads(out_path.read_text(encoding="utf-8")) == {"placements": []}
    assert summary["valid"] and summary["margin_ok"] and summary["ori_ok"] and summary["n"] == 0


def test_missing_binary_writes_empty_valid_solution(tmp_path):
    out = tmp_path / "out.json"
    s = w.solve_file(write_instance(tmp_path), out, budget=5, binary=tmp_path / "no_such_binary")
    assert_empty_valid_output(out, s)
    assert "binary not found" in s["solver_error"]
    assert s["binary_sha256"] is None and s["ub"] == 36  # 600 * 300 / 5000


def test_crashing_binary_writes_empty_valid_solution(tmp_path):
    out = tmp_path / "out.json"
    exe = make_fake_binary(tmp_path, "import sys\nsys.stderr.write('boom\\n')\nsys.exit(3)\n")
    s = w.solve_file(write_instance(tmp_path), out, budget=5, binary=exe, margin_s=1)
    assert_empty_valid_output(out, s)
    assert s["solver_stats"]["exit_code"] == 3 and "exit code 3" in s["solver_error"]


def test_invalid_solver_output_is_replaced_by_empty(tmp_path):
    body = (
        "import json, sys\n"
        "v = [[10, 10], [110, 10], [110, 60], [10, 60]]\n"
        "doc = {'placements': [{'set_id': 0, 'piece_id': 'a', 'vertices': v}, {'set_id': 1, 'piece_id': 'a', 'vertices': v}]}\n"
        "open(sys.argv[2], 'w').write(json.dumps(doc))\n"
    )
    out = tmp_path / "out.json"
    exe = make_fake_binary(tmp_path, body)
    s = w.solve_file(write_instance(tmp_path), out, budget=5, binary=exe, margin_s=1)
    assert_empty_valid_output(out, s)
    assert s["output_replaced_with_empty"] and s["rejected"]["valid"] is False


def test_valid_solver_output_is_kept_and_graded(tmp_path):
    body = (
        "import json, sys\n"
        "v = [[10, 10], [110, 10], [110, 60], [10, 60]]\n"
        "open(sys.argv[2], 'w').write(json.dumps({'placements': [{'set_id': 0, 'piece_id': 'a', 'vertices': v}]}))\n"
    )
    out = tmp_path / "out.json"
    exe = make_fake_binary(tmp_path, body)
    s = w.solve_file(write_instance(tmp_path), out, budget=5, binary=exe, margin_s=1)
    assert s["valid"] and s["n"] == 1 and s["utilization"] > 0
    assert len(json.loads(out.read_text(encoding="utf-8"))["placements"]) == 1


def test_wrapper_cli_exit_code_and_summary_keys(tmp_path, capsys):
    out = tmp_path / "out.json"
    rc = w.main([str(write_instance(tmp_path)), str(out), "--budget", "5", "--binary", str(tmp_path / "nope")])
    line = capsys.readouterr().out.strip().splitlines()[-1]
    summary = json.loads(line)
    assert rc == 0
    for key in ("input", "output", "mode", "tilt_deg", "rotated_w_gt_l", "valid", "margin_ok", "ori_ok", "ori_checked",
                "n", "ub", "utilization", "min_gap_lb_mm", "elapsed_s", "binary_sha256", "solver_stats"):
        assert key in summary


def test_run_binary_hard_timeout(tmp_path):
    script = tmp_path / "sleeper.py"
    script.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    # `python sleeper.py OUT --budget ...`: the interpreter plays the binary, the script plays its first argument
    info = w.run_binary(Path(sys.executable), script, tmp_path / "o.json", budget_s=1, seed=1, mode="Z", tilt=0.0,
                        threads=1, events=None, timeout_s=1.5)
    assert info["timed_out"] and "hard timeout" in info["error"]


def test_compute_ub():
    assert w.compute_ub(TINY)["ub"] == math.floor(600 * 300 / 5000)


# --------------------------------------------------------------------------- real binary (skipped when not built)
@pytest.mark.skipif(not w.DEFAULT_BINARY.is_file(), reason="Rust binary not built")
def test_end_to_end_five_second_run(tmp_path):
    out = tmp_path / "out.json"
    s = w.solve_file(write_instance(tmp_path), out, budget=5, margin_s=1.0, threads=1)
    assert s["valid"] and s["margin_ok"] and s["ori_ok"], s
    assert s["binary_sha256"] and s["ub"] == 36
    assert s["elapsed_s"] < 12
