"""Linux GHA end-to-end packaging smoke runner for `finals_solve.py`.

Verifies that invoking the exact unified Finals CLI entrypoint (`finals_solve.py`) on a
Linux 3-CPU runner exits 0 within `budget_s`, passes unchanged `checker/checker.py`
(`SHA-256: 532d81a2...`), passes `safety.margin_audit >= 1.0001 mm`, and passes strict
independent orientation-lock compliance (`bs_pair_runner.check_orientation_compliance`).

Supports `swap_lw=true` jobs to synthesize a real `W > L` rotated-sheet problem on the
fly so `rotate_instance_w_gt_l` / `unrotate_output_w_gt_l` are verified E2E.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

from bs_pair_runner import (
    CHECKER_SHA256,
    check_orientation_compliance,
    read_cpu_model,
    read_mem_total,
    sha256_file,
    verify_payload_hashes,
    write_output_hashes,
)


def make_w_gt_l_problem(orig: dict[str, Any]) -> dict[str, Any]:
    """Rotate an L >= W problem 90 deg so W > L (exact inverse of rotate_instance_w_gt_l)."""
    out = copy.deepcopy(orig)
    out["L"], out["W"] = orig["W"], orig["L"]
    for p in out.get("pieces", []):
        if "vertices" in p:
            p["vertices"] = [[-float(y), float(x)] for x, y in p["vertices"]]
    return out


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python finals_smoke_runner.py <plan.json> <job_id> <out_dir>", file=sys.stderr)
        return 2
    if sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("finals_smoke_runner.py must run on GitHub Actions Linux runners only")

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

    inp_src = root / "in" / f"{spec['case']}.json"
    if sha256_file(inp_src) != spec["sha256"]:
        raise RuntimeError(f"Input SHA mismatch for {spec['case']}")
    inp_data = json.loads(inp_src.read_text(encoding="utf-8-sig"))

    work_dir = root / "_run_tmp" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    if spec.get("swap_lw"):
        inp_data = make_w_gt_l_problem(inp_data)
        inp_run = work_dir / f"{spec['case']}_w_gt_l.json"
        inp_run.write_text(json.dumps(inp_data, allow_nan=False), encoding="utf-8")
    else:
        inp_run = inp_src

    cores = sorted(os.sched_getaffinity(0))[: int(plan["cpus"])]
    if len(cores) != 3:
        raise RuntimeError(f"Expected 3 CPUs, got {cores}")
    os.sched_setaffinity(0, cores)

    budget_s = int(plan["budget"])
    seed = int(spec["seed"])
    tilt_deg = float(spec.get("tilt_deg", 0.0))
    sol_path = out_dir / "solution.json"
    events_path = out_dir / "events.jsonl"
    stdout_path = out_dir / "stdout.log"

    env = dict(os.environ)
    patched = str(root / "patched")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{patched}:{existing}" if existing else patched

    cmd = [
        sys.executable,
        "-B",
        "-u",
        str(root / "finals_solve.py"),
        str(inp_run),
        str(sol_path),
        "--budget",
        str(budget_s),
        "--seed",
        str(seed),
        "--mode",
        "auto",
        "--tilt",
        str(tilt_deg),
        "--events",
        str(events_path),
    ]

    t0 = time.monotonic()
    with stdout_path.open("wb") as log_fh:
        proc = subprocess.run(
            cmd,
            cwd=work_dir,
            env=env,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            timeout=budget_s + 60,
        )
    wall = time.monotonic() - t0

    summary: dict[str, Any] = {}
    if stdout_path.is_file():
        for line in reversed(stdout_path.read_text(encoding="utf-8", errors="replace").splitlines()):
            line = line.strip()
            if line.startswith("{") and '"checker_sha256"' in line:
                try:
                    summary = json.loads(line)
                    break
                except json.JSONDecodeError:
                    pass

    mode = str(spec["mode"])
    ori_check: dict[str, Any] = {"ok": False, "mode": mode, "checked": 0, "violations": []}
    grade_verdict: dict[str, Any] = {}
    if sol_path.is_file():
        grade = subprocess.run(
            [sys.executable, "-B", str(root / "grade.py"), str(inp_run), str(sol_path)],
            cwd=root,
            capture_output=True,
            timeout=180,
        )
        (out_dir / "grade.log").write_bytes(grade.stdout + b"\n" + grade.stderr)
        if grade.returncode == 0:
            grade_verdict = json.loads(grade.stdout.decode("utf-8"))
        sol_data = json.loads(sol_path.read_text(encoding="utf-8-sig"))
        ori_check = check_orientation_compliance(inp_data, sol_data, mode, tilt_deg=tilt_deg)

    if sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker drift detected after finals_solve.py")

    w_gt_l_ok = (not spec.get("swap_lw")) or (float(inp_data["W"]) > float(inp_data["L"]))
    passed = bool(
        proc.returncode == 0
        and summary.get("valid") is True
        and summary.get("margin_ok") is True
        and grade_verdict.get("valid") is True
        and grade_verdict.get("margin_ok") is True
        and ori_check.get("ok") is True
        and summary.get("checker_sha256") == CHECKER_SHA256
        and wall <= float(budget_s)
        and w_gt_l_ok
    )

    row = {
        "job": job_id,
        "label": spec.get("label", job_id),
        "case": spec["case"],
        "mode": mode,
        "swap_lw": bool(spec.get("swap_lw", False)),
        "L": float(inp_data["L"]),
        "W": float(inp_data["W"]),
        "passed": passed,
        "rc": int(proc.returncode),
        "wall_s": round(float(wall), 4),
        "budget_s": budget_s,
        "variant": summary.get("variant"),
        "n": int(grade_verdict.get("n", summary.get("n", 0))),
        "utilization": float(grade_verdict.get("utilization", summary.get("utilization", 0.0))),
        "min_gap_lb_mm": grade_verdict.get("min_gap_lb_mm", summary.get("min_gap_lb_mm")),
        "orientation_ok": bool(ori_check.get("ok")),
        "orientation_check": ori_check,
        "checker_sha256": CHECKER_SHA256,
        "payload_sha": payload_sha,
        "verified_payload_files": checked_files,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "repo": os.environ.get("GITHUB_REPOSITORY"),
        "cpu": read_cpu_model(),
        "ram": read_mem_total(),
    }
    (out_dir / "smoke.json").write_text(json.dumps(row, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_output_hashes(out_dir)
    print(
        f"[finals_smoke] job={job_id} label={row['label']} passed={passed} variant={row['variant']} "
        f"n={row['n']} u={row['utilization']:.6f} ori_ok={row['orientation_ok']} wall={row['wall_s']:.2f}s",
        flush=True,
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
