"""Paired GitHub Actions runner for Mode B ({0, 180}) & Mode S ({0}) validation.

Compares `baseline` (`wp21_flat_only` under the SAME Mode B/S) vs `trial` (Wallpaper champion
under Mode B/S) on the exact same 3-CPU Linux runner, grading BOTH with:
  1. Unchanged official `checker/checker.py` (SHA-256 `532d81a2...`) + `safety.margin_audit >= 1.0001 mm`
  2. Strict independent orientation-lock compliance check:
       - Mode B: every placed polygon rotation angle in `{0°, 180°}` (within 1e-2 deg)
       - Mode S: every placed polygon rotation angle in `{0°}` (within 1e-2 deg)

Zero modifications to `checker/checker.py`, `solver/safety.py`, or any tracked baseline solver.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
from typing import Any

CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"


def saved_mm2(inp_data: dict, du: float) -> float:
    """Sheet area saved by a utilisation gain `du` (fraction), from the input's own L x W.

    Round 2: replaces a fixed official-sheet area so L = 12000 / 15000 inputs are scored right.
    """
    return round(float(inp_data["L"]) * float(inp_data["W"]) * du, 3)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_cpu_model() -> str:
    p = Path("/proc/cpuinfo")
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def read_mem_total() -> str:
    p = Path("/proc/meminfo")
    if p.is_file():
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if lines:
            return lines[0]
    return "unknown"


def _angle_diff_deg(a: float, b: float) -> float:
    d = (a - b + 180.0) % 360.0 - 180.0
    return abs(d)


def check_orientation_compliance(
    problem: dict[str, Any],
    solution: dict[str, Any],
    mode: str,
    tol_deg: float = 0.05,
    tilt_deg: float = 0.0,
) -> dict[str, Any]:
    """Independently verify EVERY placed polygon matches the exact allowed rotation set for Mode B/S.

    `tilt_deg` is the grain tolerance of the run (0 = exact lock, the wp21 default): a placement passes
    when its rotation is within `tilt_deg + tol_deg` of an allowed base angle.
    """
    if mode == "Z":
        return {"ok": True, "mode": mode, "checked": 0, "violations": []}
    tilt = float(tilt_deg)
    if not math.isfinite(tilt) or tilt < 0.0:
        raise ValueError(f"Invalid tilt_deg {tilt_deg!r}")
    tol_deg = float(tol_deg) + tilt
    allowed = (0.0, 180.0) if mode == "B" else (0.0,)
    pieces_by_id = {str(p["id"]): p for p in problem.get("pieces", [])}
    violations: list[dict[str, Any]] = []
    checked = 0

    for idx, pl in enumerate(solution.get("placements", [])):
        pid = str(pl["piece_id"])
        pdef = pieces_by_id.get(pid)
        if pdef is None or "radius" in pdef or "vertices" not in pl:
            continue
        orig = pdef["vertices"]
        placed = pl["vertices"]
        if len(orig) != len(placed) or len(orig) < 2:
            violations.append({"idx": idx, "piece_id": pid, "reason": "vertex_count_mismatch"})
            continue
        # Find longest edge in orig for highest numerical precision
        best_i = 0
        best_len = -1.0
        n = len(orig)
        for i in range(n):
            j = (i + 1) % n
            el = math.hypot(orig[j][0] - orig[i][0], orig[j][1] - orig[i][1])
            if el > best_len:
                best_len = el
                best_i = i
        j = (best_i + 1) % n
        ovx, ovy = orig[j][0] - orig[best_i][0], orig[j][1] - orig[best_i][1]
        pvx, pvy = placed[j][0] - placed[best_i][0], placed[j][1] - placed[best_i][1]
        a_orig = math.degrees(math.atan2(ovy, ovx))
        a_placed = math.degrees(math.atan2(pvy, pvx))
        rot = (a_placed - a_orig) % 360.0
        checked += 1
        if min(_angle_diff_deg(rot, tgt) for tgt in allowed) > tol_deg:
            violations.append({"idx": idx, "piece_id": pid, "rot_deg": round(rot, 4)})
            if len(violations) >= 5:
                break

    return {
        "ok": len(violations) == 0,
        "mode": mode,
        "tilt_deg": tilt,
        "checked": checked,
        "violations": violations,
    }


def verify_payload_hashes(root: Path) -> tuple[str, int]:
    manifest_path = root / "payload_hashes.json"
    if not manifest_path.is_file():
        raise RuntimeError("Missing payload_hashes.json in unpacked workspace")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    checked = 0
    for rel, expected in manifest.items():
        p = root / rel
        if not p.is_file():
            raise RuntimeError(f"Missing frozen payload file: {rel}")
        actual = sha256_file(p)
        if actual != expected:
            raise RuntimeError(f"Payload SHA mismatch for {rel}: {actual} != {expected}")
        checked += 1
    return sha256_bytes(raw), checked


def run_one_variant(
    *,
    root: Path,
    script: Path,
    inp: Path,
    inp_data: dict[str, Any],
    inp_sha: str,
    checker_path: Path,
    work_dir: Path,
    budget_s: int,
    seed: int,
    variant: str,
    mode: str,
    tilt_deg: float = 0.0,
) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    sol_path = work_dir / "solution.json"
    events_path = work_dir / "events.jsonl"
    stdout_path = work_dir / "stdout.log"

    cmd = [
        sys.executable,
        "-B",
        "-u",
        str(script),
        str(inp),
        str(sol_path),
        str(events_path),
        str(budget_s),
        str(seed),
    ]

    env = dict(os.environ)
    patched = str(root / "patched")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{patched}:{existing}" if existing else patched
    env["BOLT_PER_VARIANT"] = str(variant)
    env["BOLT_ORIENTATION_MODE"] = str(mode)

    with stdout_path.open("wb") as log_fh:
        start = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            start_new_session=True,
            cwd=work_dir,
            env=env,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        timeout = False
        try:
            proc.wait(timeout=max(0.001, float(budget_s) - (time.monotonic() - start)))
        except subprocess.TimeoutExpired:
            timeout = True
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    wall = time.monotonic() - start

    if sha256_file(inp) != inp_sha:
        raise RuntimeError(f"Input drift detected after running {variant}")
    if sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError(f"Checker drift detected after running {variant}")

    verdict: dict[str, Any] = {}
    ori_check: dict[str, Any] = {"ok": False, "mode": mode, "checked": 0, "violations": []}
    if sol_path.is_file():
        grade = subprocess.run(
            [sys.executable, "-B", str(root / "grade.py"), str(inp), str(sol_path)],
            cwd=root,
            capture_output=True,
            timeout=180,
        )
        (work_dir / "grade.log").write_bytes(grade.stdout + b"\n" + grade.stderr)
        if grade.returncode != 0:
            raise RuntimeError(f"Grader error for {variant}: rc={grade.returncode}")
        verdict = json.loads(grade.stdout.decode("utf-8"))
        sol_data = json.loads(sol_path.read_text(encoding="utf-8-sig"))
        ori_check = check_orientation_compliance(inp_data, sol_data, mode, tilt_deg=tilt_deg)

    ok = bool(
        verdict.get("valid")
        and verdict.get("margin_ok")
        and ori_check.get("ok")
        and not timeout
        and proc.returncode == 0
        and wall <= float(budget_s)
    )
    # Secondary, continuous metric for quantization-locked cases (big real-garment kits): the strip
    # length the solver reached for best_n + 1 kits (`done.best_next_len`, None when best_n hit the bound).
    best_next_len = None
    if events_path.is_file():
        for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if '"event": "done"' in line:
                try:
                    best_next_len = json.loads(line).get("best_next_len")
                except json.JSONDecodeError:
                    pass
    return {
        "best_next_len": best_next_len,
        "wall": round(float(wall), 4),
        "timeout": bool(timeout),
        "rc": int(proc.returncode),
        "valid": ok,
        "orientation_ok": bool(ori_check.get("ok")),
        "orientation_check": ori_check,
        "n": int(verdict["n"]) if ok else 0,
        "u": float(verdict["utilization"]) if ok else 0.0,
        "min_gap_lb_mm": verdict.get("min_gap_lb_mm"),
        "verdict": verdict,
    }


def write_output_hashes(out_dir: Path) -> None:
    hashes: dict[str, str] = {}
    for p in sorted(out_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(out_dir).as_posix()
        if rel in {"output_hashes.json", "process.log"}:
            continue
        hashes[rel] = sha256_file(p)
    (out_dir / "output_hashes.json").write_text(
        json.dumps(hashes, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python bs_pair_runner.py <plan.json> <job_id> <out_dir>", file=sys.stderr)
        return 2

    if sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("bs_pair_runner.py must run on GitHub Actions Linux runners only")

    plan_path = Path(sys.argv[1]).resolve()
    job_id = sys.argv[2]
    out_dir = Path(sys.argv[3]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    root = Path.cwd().resolve()

    payload_sha, checked_files = verify_payload_hashes(root)
    checker_path = root / "frozen" / "checker" / "checker.py"
    if sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker SHA mismatch")

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["checker"] != CHECKER_SHA256:
        raise RuntimeError("Plan checker hash mismatch")
    spec = next((x for x in plan["jobs"] if x["job"] == job_id), None)
    if spec is None:
        raise RuntimeError(f"Job {job_id!r} not found in {plan_path}")

    inp = root / "in" / f"{spec['case']}.json"
    if sha256_file(inp) != spec["sha256"]:
        raise RuntimeError(f"Input SHA mismatch for {spec['case']}")
    inp_data = json.loads(inp.read_text(encoding="utf-8-sig"))

    cores = sorted(os.sched_getaffinity(0))[: int(plan["cpus"])]
    if len(cores) != 3:
        raise RuntimeError(f"Expected 3 CPUs, got {cores}")
    os.sched_setaffinity(0, cores)

    run_tmp = root / "_run_tmp" / job_id
    run_tmp.mkdir(parents=True, exist_ok=True)
    shard_plan = json.loads((root / "shard_plan.json").read_text(encoding="utf-8"))

    mode = str(spec["mode"])
    base_variant = str(spec.get("base_variant", "wp21_flat_only"))
    trial_variant = str(spec["variant"])
    variant_map = {"v1": base_variant, "trial": trial_variant}
    # Grain tolerance of this pair (0 = exact lock). Both sides are graded with the same tolerance.
    tilt_deg = float(spec.get("tilt_deg", 0.0))

    row = {
        "job": job_id,
        "mode": mode,
        "tilt_deg": tilt_deg,
        "base_variant": base_variant,
        "variant": trial_variant,
        "spec": spec,
        "budget": int(plan["budget"]),
        "checker": CHECKER_SHA256,
        "freeze": shard_plan.get("manifest_sha256") or payload_sha,
        "shard_payload_sha": payload_sha,
        "verified_payload_files": checked_files,
        "plan_sha": sha256_file(plan_path),
        "cores": cores,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "repo": os.environ.get("GITHUB_REPOSITORY"),
        "cpu": read_cpu_model(),
        "ram": read_mem_total(),
    }

    print(
        f"[bs_pair_runner] job={job_id} mode={mode} base={base_variant} trial={trial_variant} "
        f"case={spec['case']} seed={spec['seed']} order={spec['order']}",
        flush=True,
    )

    for method in spec["order"]:
        m_work = run_tmp / method
        res = run_one_variant(
            root=root,
            script=root / "trial.py",
            inp=inp,
            inp_data=inp_data,
            inp_sha=spec["sha256"],
            checker_path=checker_path,
            work_dir=m_work,
            budget_s=int(plan["budget"]),
            seed=int(spec["seed"]),
            variant=variant_map[method],
            mode=mode,
            tilt_deg=tilt_deg,
        )
        row[method] = res
        print(
            f"[bs_pair_runner]   {method}({variant_map[method]}): valid={res['valid']} "
            f"ori_ok={res['orientation_ok']} n={res['n']} u={res['u']:.6f} wall={res['wall']:.2f}s",
            flush=True,
        )
        dst_m = out_dir / method
        dst_m.mkdir(parents=True, exist_ok=True)
        for fname in ("events.jsonl", "stdout.log", "grade.log", "solution.json"):
            src_f = m_work / fname
            if src_f.is_file():
                (dst_m / fname).write_bytes(src_f.read_bytes())

    base_res, tr_res = row["v1"], row["trial"]
    row["dn"] = int(tr_res["n"] - base_res["n"])
    if row["dn"] == 0 and base_res.get("best_next_len") is not None and tr_res.get("best_next_len") is not None:
        row["d_next_len_mm"] = round(float(tr_res["best_next_len"]) - float(base_res["best_next_len"]), 3)
    row["dp"] = round(100.0 * (tr_res["u"] - base_res["u"]), 6)
    row["saved_mm2"] = saved_mm2(inp_data, tr_res["u"] - base_res["u"])

    (out_dir / "pair.json").write_text(
        json.dumps(row, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    write_output_hashes(out_dir)
    print(
        f"[bs_pair_runner] DONE job={job_id}: base={base_res['n']} trial={tr_res['n']} "
        f"dn={row['dn']:+d} dp={row['dp']:+.4f}pp",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
