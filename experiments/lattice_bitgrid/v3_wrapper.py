"""BOLT v3 wrapper: Python front end of the Rust `lattice_bitgrid` solver.

CLI is identical to `experiments/wallpaper_router/finals_solve.py`:

    python experiments/lattice_bitgrid/v3_wrapper.py INPUT OUTPUT --budget 300 --seed 42 \
        --mode auto|Z|B|S --tilt 0 --events PATH [--threads 3] [--binary PATH] [--margin-s 4]

Steps: resolve the orientation mode, rotate W > L sheets (same transform as
`trial_wallpaper.rotate_instance_w_gt_l`), run the Rust binary under a hard timeout, unrotate, then grade the
result on the ORIGINAL input with `checker/checker.py`, `solver/safety.margin_audit(required=1.0001)` and, for
Modes B/S, `bs_pair_runner.check_orientation_compliance`. A result that is not fully valid is replaced by the
empty solution `{"placements": []}` so that OUTPUT is never an invalid file.

Prints one JSON summary line. Exit code 0 iff valid and margin_ok and ori_ok.

The pure helpers (`resolve_mode`, `rotate_instance_w_gt_l`, `unrotate_output_w_gt_l`, `compute_ub`) import only
the standard library; checker / safety / bs_pair_runner are loaded lazily by `load_graders`.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BIN_NAME = "lattice_bitgrid.exe" if os.name == "nt" else "lattice_bitgrid"
DEFAULT_BINARY = REPO_ROOT / "experiments" / "lattice_bitgrid" / "rust_core" / "target" / "release" / BIN_NAME
EMPTY_SOLUTION: dict[str, Any] = {"placements": []}


# --------------------------------------------------------------------------- pure helpers
def resolve_mode(inp_data: dict[str, Any], cli_mode: str = "auto") -> str:
    """Copy of finals_solve.resolve_mode: explicit CLI > input JSON `rotation` > env BOLT_ORIENTATION_MODE > Z."""
    cm = str(cli_mode).strip()
    if cm.upper() in ("Z", "B", "S"):
        return cm.upper()
    if cm.lower() != "auto":
        raise ValueError(f"Unsupported --mode {cli_mode!r}; expected auto, Z, B, or S")
    raw_rot = inp_data.get("rotation")
    if isinstance(raw_rot, str) and raw_rot.strip().upper() in ("Z", "B", "S"):
        return raw_rot.strip().upper()
    env_m = os.environ.get("BOLT_ORIENTATION_MODE", "Z").strip().upper()
    if env_m in ("Z", "B", "S"):
        return env_m
    raise ValueError(f"Invalid BOLT_ORIENTATION_MODE={env_m!r}; expected Z, B, or S")


def rotate_instance_w_gt_l(data: dict[str, Any]) -> dict[str, Any]:
    """Copy of trial_wallpaper.rotate_instance_w_gt_l: swap L/W, vertices (x, y) -> (y, -x)."""
    out = copy.deepcopy(data)
    out["L"], out["W"] = data["W"], data["L"]
    for p in out["pieces"]:
        if "vertices" in p:
            p["vertices"] = [[float(y), -float(x)] for x, y in p["vertices"]]
    return out


def unrotate_output_w_gt_l(output: dict[str, Any], orig_l: float) -> dict[str, Any]:
    """Copy of trial_wallpaper.unrotate_output_w_gt_l: placed point (u, v) -> (L - v, u), 9 decimals."""
    L = float(orig_l)
    out = copy.deepcopy(output)
    for pl in out.get("placements", []):
        if "center" in pl:
            u, v = float(pl["center"][0]), float(pl["center"][1])
            pl["center"] = [round(L - v, 9), round(u, 9)]
        elif "vertices" in pl:
            pl["vertices"] = [[round(L - float(v), 9), round(float(u), 9)] for u, v in pl["vertices"]]
    return out


def compute_ub(inp_data: dict[str, Any]) -> dict[str, Any] | None:
    """`ub = floor(L*W / kit_area)` (kit area = sum of quantity * piece area), plus kit_area and pieces per kit."""
    try:
        length, width = float(inp_data["L"]), float(inp_data["W"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (length > 0.0 and width > 0.0 and math.isfinite(length) and math.isfinite(width)):
        return None
    kit_area, per_set = 0.0, 0
    for p in inp_data.get("pieces", []):
        qty = int(p.get("quantity", 1))
        if qty <= 0:
            continue
        if p.get("radius"):
            area = math.pi * float(p["radius"]) ** 2
        else:
            v = p.get("vertices") or []
            if len(v) < 3:
                return None
            acc = 0.0
            for i in range(len(v)):
                x0, y0 = float(v[i][0]), float(v[i][1])
                x1, y1 = float(v[(i + 1) % len(v)][0]), float(v[(i + 1) % len(v)][1])
                acc += x0 * y1 - x1 * y0
            area = 0.5 * abs(acc)
        if not (area > 0.0 and math.isfinite(area)):
            return None
        kit_area += area * qty
        per_set += qty
    if kit_area <= 0.0:
        return None
    return {"ub": int(math.floor(length * width / kit_area + 1e-6)), "kit_area": kit_area, "per_set": per_set}


def sha256_file(path: Path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- graders (lazy, heavy imports)
def _frozen_dirs() -> list[Path]:
    """Directories that may hold the frozen `checker/` and `solver/` trees: the repo root, then the GHA flat
    payload (`$V3_FROZEN_DIR`, `<root>/frozen`)."""
    out = [REPO_ROOT]
    env = os.environ.get("V3_FROZEN_DIR", "").strip()
    if env:
        out.append(Path(env))
    out.append(REPO_ROOT / "frozen")
    return out


def find_grader_file(rel: str) -> Path | None:
    """First existing `<dir>/<rel>` over `_frozen_dirs()`."""
    for d in _frozen_dirs():
        p = d / rel
        if p.is_file():
            return p
    return None


def find_bs_pair_runner() -> Path | None:
    """bs_pair_runner.py in the repo layout or at the GHA payload root (also any PYTHONPATH / sys.path entry)."""
    cands = [REPO_ROOT / "experiments" / "wallpaper_router" / "bs_pair_runner.py", REPO_ROOT / "bs_pair_runner.py"]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep) + list(sys.path):
        if entry:
            cands.append(Path(entry) / "bs_pair_runner.py")
    for c in cands:
        if c.is_file():
            return c
    return None


def load_graders() -> dict[str, Any]:
    """Import checker, safety and bs_pair_runner.check_orientation_compliance (numpy + shapely, read-only).

    Works in the repo layout and in the flat GHA payload (`frozen/{checker,solver}`, `bs_pair_runner.py` at the
    payload root)."""
    checker_py = find_grader_file("checker/checker.py")
    safety_py = find_grader_file("solver/safety.py")
    if checker_py is None or safety_py is None:
        raise FileNotFoundError(f"checker/checker.py or solver/safety.py not found under {_frozen_dirs()}")
    for p in (checker_py.parent, safety_py.parent):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    from checker import check as checker_check, load_json_text  # noqa: E402
    import safety  # noqa: E402

    # bs_pair_runner imports only the standard library at module level, so it is loaded by file path.
    path = find_bs_pair_runner()
    if path is None:
        raise FileNotFoundError("bs_pair_runner.py not found (repo experiments/wallpaper_router/ or payload root)")
    spec = importlib.util.spec_from_file_location("bs_pair_runner_v3lb", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return {
        "check": checker_check,
        "load_json_text": load_json_text,
        "margin_audit": safety.margin_audit,
        "orientation": mod.check_orientation_compliance,
    }


def grade(g: dict[str, Any], inp_data: dict[str, Any], doc: Any, mode: str, tilt: float) -> dict[str, Any]:
    """Grade `doc` on the original input. Never raises: a grader crash counts as not valid."""
    res: dict[str, Any] = {"valid": False, "margin_ok": False, "ori_ok": False, "ori_checked": 0, "n": 0,
                           "utilization": 0.0, "min_gap_lb_mm": None, "errors": []}
    try:
        verdict = g["check"](inp_data, doc)
        res["valid"] = bool(verdict.get("valid"))
        res["n"] = int(verdict.get("n", 0))
        res["utilization"] = round(float(verdict.get("utilization", 0.0)), 6)
        res["errors"] = [str(e.get("code")) + ": " + str(e.get("message")) for e in verdict.get("errors", [])[:3]]
        if res["valid"]:
            audit = g["margin_audit"](inp_data, doc, required=1.0001)
            res["margin_ok"] = bool(audit.get("margin_ok"))
            res["min_gap_lb_mm"] = audit.get("minimum_gap_lower_bound_mm")
            ori = g["orientation"](inp_data, doc, mode, tilt_deg=tilt)
            res["ori_ok"] = bool(ori.get("ok"))
            res["ori_checked"] = int(ori.get("checked", 0))
            if not res["ori_ok"]:
                res["errors"].append("ORIENTATION: " + json.dumps(ori.get("violations", [])[:2]))
    except Exception as exc:  # noqa: BLE001 - a broken solution must fall back to the empty one
        res["valid"] = res["margin_ok"] = res["ori_ok"] = False
        res["errors"].append(f"GRADER_EXCEPTION: {type(exc).__name__}: {exc}")
    return res


# --------------------------------------------------------------------------- solver run
def run_binary(binary: Path, inp_path: Path, out_path: Path, *, budget_s: float, seed: int, mode: str, tilt: float,
               threads: int, events: Path | None, timeout_s: float) -> dict[str, Any]:
    """Run the Rust binary under a hard timeout. Returns stats; never raises."""
    info: dict[str, Any] = {"ran": False, "exit_code": None, "timed_out": False, "error": None}
    cmd = [str(binary), str(inp_path), str(out_path), "--budget", f"{budget_s:.3f}", "--seed", str(int(seed)),
           "--mode", mode, "--tilt", str(float(tilt)), "--threads", str(int(threads))]
    if events is not None:
        cmd += ["--events", str(events)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout_s, check=False)
    except subprocess.TimeoutExpired as exc:
        info.update(ran=True, timed_out=True, error=f"binary exceeded hard timeout {timeout_s:.1f}s")
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        _merge_stdout(info, out)
        return info
    except OSError as exc:
        info["error"] = f"cannot start binary: {exc}"
        return info
    info.update(ran=True, exit_code=proc.returncode)
    _merge_stdout(info, proc.stdout or "")
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-1:] or [""]
        info["error"] = f"binary exit code {proc.returncode}: {tail[0][:300]}"
    return info


def _merge_stdout(info: dict[str, Any], stdout: str) -> None:
    lines = [ln for ln in stdout.splitlines() if ln.strip()]
    if not lines:
        return
    try:
        parsed = json.loads(lines[-1])
    except ValueError:
        return
    if isinstance(parsed, dict):
        stats = parsed.get("stats")
        info["stats"] = stats if isinstance(stats, dict) else {}
        for k in ("n_sets", "self_check", "elapsed_s"):
            if k in parsed:
                info[k] = parsed[k]


def solve_file(inp_path: Path, out_path: Path, *, budget: float = 300.0, seed: int = 42, mode: str = "auto",
               tilt: float = 0.0, events: Path | None = None, threads: int = 3, binary: Path | None = None,
               margin_s: float = 4.0) -> dict[str, Any]:
    """Full wrapper pipeline. Always leaves a valid OUTPUT file behind (empty solution on any failure)."""
    t0 = time.monotonic()
    inp_path, out_path = Path(inp_path), Path(out_path)
    env_bin = os.environ.get("V3_RUST_BIN", "").strip()
    binary = Path(binary) if binary else (Path(env_bin) if env_bin else DEFAULT_BINARY)
    summary: dict[str, Any] = {"input": str(inp_path), "output": str(out_path), "mode": None, "tilt_deg": float(tilt),
                               "rotated_w_gt_l": False, "valid": False, "margin_ok": False, "ori_ok": False,
                               "ori_checked": 0, "n": 0, "ub": None, "utilization": 0.0, "min_gap_lb_mm": None,
                               "elapsed_s": 0.0, "binary_sha256": sha256_file(binary), "solver_stats": None}
    g = load_graders()
    try:
        inp_data = g["load_json_text"](inp_path.resolve().read_text(encoding="utf-8-sig"))
        mode_r = resolve_mode(inp_data, mode)
    except Exception as exc:  # noqa: BLE001
        atomic_write_json(out_path, EMPTY_SOLUTION)
        summary.update(error=f"unreadable input: {type(exc).__name__}: {exc}", elapsed_s=round(time.monotonic() - t0, 3),
                       output_replaced_with_empty=True)
        print(f"WARNING: {summary['error']}: wrote the empty solution to {out_path}", file=sys.stderr)
        return summary
    summary["mode"] = mode_r
    ub_info = compute_ub(inp_data)
    summary["ub"] = ub_info["ub"] if ub_info else None

    rotated = float(inp_data["W"]) > float(inp_data["L"])
    summary["rotated_w_gt_l"] = rotated
    solver_in = rotate_instance_w_gt_l(inp_data) if rotated else inp_data
    bin_budget = max(1.0, float(budget) - float(margin_s))
    timeout_s = bin_budget + max(2.0, float(margin_s) * 0.5)

    doc: Any = EMPTY_SOLUTION
    solver_error: str | None = None
    with tempfile.TemporaryDirectory(prefix="v3lb_") as tmp:
        tmp_in, tmp_out = Path(tmp) / "solver_input.json", Path(tmp) / "solver_output.json"
        tmp_in.write_text(json.dumps(solver_in, allow_nan=False), encoding="utf-8")
        if not binary.is_file():
            info: dict[str, Any] = {"ran": False, "error": f"binary not found: {binary}"}
        else:
            info = run_binary(binary, tmp_in, tmp_out, budget_s=bin_budget, seed=seed, mode=mode_r, tilt=tilt,
                              threads=threads, events=Path(events) if events else None, timeout_s=timeout_s)
        solver_error = info.get("error")
        stats = dict(info.get("stats") or {})
        for k in ("ran", "exit_code", "timed_out", "n_sets", "self_check", "elapsed_s"):
            if k in info:
                stats[k] = info[k]
        summary["solver_stats"] = stats
        if tmp_out.is_file():
            try:
                raw = g["load_json_text"](tmp_out.read_text(encoding="utf-8-sig"))
                doc = unrotate_output_w_gt_l(raw, float(inp_data["L"])) if rotated else raw
            except Exception as exc:  # noqa: BLE001
                solver_error = (solver_error or "") + f" unreadable solver output: {type(exc).__name__}: {exc}"
                doc = EMPTY_SOLUTION

    res = grade(g, inp_data, doc, mode_r, float(tilt))
    ok = res["valid"] and res["margin_ok"] and res["ori_ok"]
    if not ok:
        print(f"WARNING: solver result is NOT fully valid ({res['errors']}); OVERWRITING {out_path} with the empty "
              f"solution", file=sys.stderr)
        summary["rejected"] = {k: res[k] for k in ("valid", "margin_ok", "ori_ok", "errors")}
        doc = EMPTY_SOLUTION
        res = grade(g, inp_data, doc, mode_r, float(tilt))
        summary["output_replaced_with_empty"] = True
    atomic_write_json(out_path, doc)
    if solver_error:
        summary["solver_error"] = solver_error.strip()
        print(f"WARNING: solver problem: {summary['solver_error']}", file=sys.stderr)
    summary.update(valid=res["valid"], margin_ok=res["margin_ok"], ori_ok=res["ori_ok"], ori_checked=res["ori_checked"],
                   n=res["n"], utilization=res["utilization"], min_gap_lb_mm=res["min_gap_lb_mm"],
                   elapsed_s=round(time.monotonic() - t0, 3))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="BOLT v3 wrapper around the Rust lattice_bitgrid solver")
    ap.add_argument("input", type=Path, help="Input BTC-format JSON file")
    ap.add_argument("output", type=Path, help="Output solution JSON path")
    ap.add_argument("--budget", type=float, default=300.0, help="Wall-clock budget in seconds (default: 300)")
    ap.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    ap.add_argument("--mode", default="auto", choices=["auto", "Z", "B", "S"], help="Orientation mode (default: auto)")
    ap.add_argument("--tilt", type=float, default=0.0, help="Allowed grainline tilt in degrees for B/S (0, 1, or 2)")
    ap.add_argument("--events", type=Path, default=None, help="Optional JSONL events log path (forwarded to the binary)")
    ap.add_argument("--threads", type=int, default=3, help="Solver threads (default: 3)")
    ap.add_argument("--binary", type=Path, default=None, help=f"Rust binary (default: {DEFAULT_BINARY})")
    ap.add_argument("--margin-s", type=float, default=4.0, help="Wrapper time reserve in seconds (default: 4)")
    args = ap.parse_args(argv)
    summary = solve_file(args.input, args.output, budget=args.budget, seed=args.seed, mode=args.mode, tilt=args.tilt,
                         events=args.events, threads=args.threads, binary=args.binary, margin_s=args.margin_s)
    print(json.dumps(summary), flush=True)
    return 0 if (summary["valid"] and summary["margin_ok"] and summary["ori_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
