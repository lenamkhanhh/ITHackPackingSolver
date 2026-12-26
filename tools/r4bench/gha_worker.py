"""Runner-side worker of tools/r4bench/gha_ab.py (runs inside the encrypted GitHub Actions pack, ubuntu, 4 vCPU).

    python -u gha_worker.py <batch_id>

Reads shard_plan.json -> jobs[batch_id].params = {"runs": [{arm, case, mode, seed, env, options, limits}, ...],
"budget", "workers", "profile", "git"}; runs each pipeline run sequentially, grades the written OUT.json with
finals_core.checker (strict and --official), and writes ONLY into out/ (sealed by the workflow):
    out/rows.jsonl  one JSON row per run (same fields as tools/r4bench/ab.py + cpu_model, ncpu, runner_run_s)
    out/files/      <stem>.out.json, <stem>.report.json, <stem>.log (pipeline stdout+stderr)
    out/output_hashes.json
The public job log gets only counters (no case names, no metrics, no pipeline output).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "out"


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def sh(cmd: list[str], env: dict, log: Path | None, timeout: float) -> tuple[int | None, str]:
    """Run, send stdout+stderr to `log` (or capture), never print them. Returns (returncode or None on timeout, tail)."""
    try:
        if log is not None:
            with open(log, "w", encoding="utf-8") as fh:
                p = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
            return p.returncode, ""
        p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)[-400:]
    except subprocess.TimeoutExpired:
        return None, "timeout"


def run_one(r: dict, p: dict, idx: int, files: Path) -> dict:
    stem = f"{idx:02d}_{r['arm']}__{r['case']}__{r['mode']}__s{r['seed']}"
    out, rep, log = files / f"{stem}.out.json", files / f"{stem}.report.json", files / f"{stem}.log"
    inp = ROOT / "finals_data" / f"{r['case']}.json"
    budget, workers = float(p.get("budget", 240)), int(p.get("workers", 4))
    cmd = [sys.executable, "-m", "finals_core.pipeline", str(inp), "--mode", r["mode"], "--profile",
           p.get("profile", "max"), "--out", str(out), "--report", str(rep), "--seed", str(r["seed"]),
           "--theta", "0", "--workers", str(workers), "--time-budget", str(budget)]
    if r.get("options"):
        cmd += ["--options", json.dumps(r["options"], sort_keys=True)]
    for flag, val in (r.get("limits") or {}).items():
        cmd += [f"--{flag.replace('_', '-')}", str(val)]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    env.pop("FINALS_SPYRROW_DIR", None)
    env.update({k: str(v) for k, v in (r.get("env") or {}).items()})
    row = {k: r[k] for k in ("arm", "case", "mode", "seed")}
    row.update(cpus=f"0-{workers - 1}", budget=budget, profile=p.get("profile", "max"), git=p.get("git"),
               cpu_model=cpu_model(), ncpu=os.cpu_count(), runner="gha")
    t0 = time.perf_counter()
    rc, _ = sh(cmd, env, log, budget + float(p.get("margin", 150)))
    row["wall"] = round(time.perf_counter() - t0, 2)
    row["exit"] = rc
    if rc is None:
        row["timeout"] = True
    try:
        rj = json.loads(rep.read_text(encoding="utf-8"))
        m = rj.get("metrics", {})
        row.update(eta=m.get("order_efficiency_pct"), fabric_m=m.get("total_fabric_m"), markers=m.get("n_markers"),
                   total_s=(rj.get("timings") or {}).get("total_s"), status=rj.get("status"),
                   engine=(rj.get("engine") or {}).get("module"), n_plans=len(rj.get("plans") or []))
    except Exception as exc:  # noqa: BLE001
        row["report_error"] = repr(exc)[:200]
    for level, extra in (("strict", []), ("official", ["--official"])):
        if not out.is_file():
            row[f"{level}_ok"] = False
            continue
        lim = []
        for flag, val in (r.get("limits") or {}).items():
            lim += [f"--{flag.replace('_', '-')}", str(val)]
        crc, tail = sh([sys.executable, "-m", "finals_core.checker", str(inp), str(out), "--mode", r["mode"], *lim,
                        *extra], env, None, 900)
        row[f"{level}_ok"] = crc == 0
        if crc != 0:
            row[f"{level}_msg"] = tail
    return row


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: gha_worker.py <batch_id>", file=sys.stderr)
        return 2
    batch = sys.argv[1]
    plan = json.loads((ROOT / "shard_plan.json").read_text(encoding="utf-8"))
    params = plan["jobs"][batch]["params"]
    files = OUT / "files"
    files.mkdir(parents=True, exist_ok=True)
    runs = params["runs"]
    rows_path = OUT / "rows.jsonl"
    t0 = time.monotonic()
    print(f"batch {batch}: {len(runs)} run(s), {os.cpu_count()} cpu", flush=True)
    failures = 0
    try:
        for i, r in enumerate(runs):
            try:
                row = run_one(r, params, i, files)
            except Exception as exc:  # noqa: BLE001  (no traceback to the public log)
                row = dict(r, error=repr(exc)[:300], strict_ok=False, official_ok=False)
                (files / f"{i:02d}_exception.txt").write_text(traceback.format_exc(), encoding="utf-8")
            row.update(batch=batch)
            with open(rows_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            ok = bool(row.get("strict_ok") and row.get("official_ok"))
            failures += not ok
            print(f"  run {i + 1}/{len(runs)} done, valid={ok}, wall={row.get('wall')}s", flush=True)
    finally:
        hashes = {str(f.relative_to(OUT)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                  for f in sorted(OUT.rglob("*")) if f.is_file() and f.name != "output_hashes.json"}
        (OUT / "output_hashes.json").write_text(json.dumps(hashes, indent=1, sort_keys=True), encoding="utf-8")
    print(f"batch {batch} finished in {time.monotonic() - t0:.0f}s, invalid={failures}", flush=True)
    return 0   # an invalid layout is a result, not a job failure


if __name__ == "__main__":
    raise SystemExit(main())
