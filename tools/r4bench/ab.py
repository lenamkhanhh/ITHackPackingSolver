"""Paired A/B runs of the `max` profile on one machine, each run pinned to its own CPU set (round 4).

    python tools/r4bench/ab.py OUT.jsonl --arms "pypi={\"env\":{\"FINALS_SPYRROW_DIR\":\"pypi\"}}" "native={}" \
        --cases 9968 228 V3207-BLUE PPJ-QJM-002-100CT 44720 --modes one_way bundle_one_way free_180 --seeds 0 \
        --slots 0-3 4-7 [--budget 240] [--workers 4] [--python .venv313/Scripts/python.exe]

Every (seed, case, mode) is run once per arm; arms of one cell are queued next to each other so machine noise hits them
alike. A slot is a CPU set (Windows / Linux affinity via psutil); a run gets `--workers` = the size of its set. After
each run the written OUT.json is read back and graded by `finals_core.checker` in strict mode and at the official
0.01 mm tolerance (separate processes). One JSON line per run: arm, case, mode, seed, eta, fabric, both checks, wall,
engine module, git revision. `--resume` skips runs already in OUT.jsonl. `summary` prints paired deltas:

    python tools/r4bench/ab.py summary OUT.jsonl --base pypi
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import statistics
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
CASES10 = ["228", "232161", "282626", "44720", "54304", "9968", "IN51", "PPJ-QJM-002-100CT", "V3207-BLUE", "Z80252"]
MODES = ["one_way", "bundle_one_way", "free_180"]


def cpu_set(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def git_rev() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        return "?"


def run_one(job: dict, cpus: list[int], args: argparse.Namespace, lock: threading.Lock) -> dict:
    arm = args.arm_defs[job["arm"]]
    work = Path(args.workdir) / job["arm"]
    work.mkdir(parents=True, exist_ok=True)
    stem = f"{job['case']}__{job['mode']}__s{job['seed']}"
    out, rep, log = work / f"{stem}.out.json", work / f"{stem}.report.json", work / f"{stem}.log"
    for p in (out, rep):
        p.unlink(missing_ok=True)
    inp = ROOT / "finals_data" / f"{job['case']}.json"
    cmd = [args.python, "-m", "finals_core.pipeline", str(inp), "--mode", job["mode"], "--profile", args.profile,
           "--out", str(out), "--report", str(rep), "--seed", str(job["seed"]), "--theta", "0",
           "--workers", str(len(cpus)), "--time-budget", str(args.budget)]
    if arm.get("options"):
        cmd += ["--options", json.dumps(arm["options"], sort_keys=True)]
    for flag, val in (arm.get("limits") or {}).items():
        cmd += [f"--{flag.replace('_', '-')}", str(val)]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    env.pop("FINALS_SPYRROW_DIR", None)
    env.update({k: str(v) for k, v in (arm.get("env") or {}).items()})
    t0 = time.perf_counter()
    row = dict(job, cpus=f"{cpus[0]}-{cpus[-1]}", budget=args.budget, profile=args.profile, git=args.git)
    with open(log, "w", encoding="utf-8") as fh:
        p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=fh, stderr=subprocess.STDOUT)
        try:
            psutil.Process(p.pid).cpu_affinity(cpus)
        except Exception as exc:  # noqa: BLE001
            row["affinity_error"] = repr(exc)
        try:
            p.wait(timeout=args.budget + args.margin)
        except subprocess.TimeoutExpired:
            p.kill()
            row["timeout"] = True
    row["wall"] = round(time.perf_counter() - t0, 2)
    row["exit"] = p.returncode
    try:
        r = json.loads(rep.read_text(encoding="utf-8"))
        m = r.get("metrics", {})
        row.update(eta=m.get("order_efficiency_pct"), fabric_m=m.get("total_fabric_m"), markers=m.get("n_markers"),
                   total_s=(r.get("timings") or {}).get("total_s"), status=r.get("status"),
                   engine=(r.get("engine") or {}).get("module"), n_plans=len(r.get("plans") or []))
    except Exception as exc:  # noqa: BLE001
        row["report_error"] = repr(exc)[:200]
    for level, extra in (("strict", []), ("official", ["--official"])):
        if not out.is_file():
            row[f"{level}_ok"] = False
            continue
        lim = []
        for flag, val in (arm.get("limits") or {}).items():
            lim += [f"--{flag.replace('_', '-')}", str(val)]
        c = subprocess.run([args.python, "-m", "finals_core.checker", str(inp), str(out), "--mode", job["mode"],
                            *lim, *extra], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=600)
        row[f"{level}_ok"] = c.returncode == 0
        if c.returncode != 0:
            row[f"{level}_msg"] = (c.stdout + c.stderr)[-400:]
    with lock:
        with open(args.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f"[{row['arm']:>10}] {row['case']:18s} {row['mode']:15s} s{row['seed']} eta={row.get('eta')} "
              f"strict={row.get('strict_ok')} official={row.get('official_ok')} wall={row['wall']} cpus={row['cpus']}",
              flush=True)
    return row


def main_run(args: argparse.Namespace) -> None:
    args.arm_defs = {}
    if args.arms_file:                                       # {name: {env, options, limits, modes}} (no shell quoting)
        args.arm_defs.update(json.loads(Path(args.arms_file).read_text(encoding="utf-8")))
    for a in args.arms or []:
        name, _, spec = a.partition("=")
        args.arm_defs[name] = json.loads(spec) if spec else {}
    args.git = git_rev()
    done = set()
    if args.resume and Path(args.out).is_file():
        for line in Path(args.out).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["arm"], r["case"], r["mode"], r["seed"]))
    jobs = [dict(arm=arm, case=c, mode=m, seed=s) for s in args.seeds for c in args.cases for m in args.modes
            for arm in args.arm_defs if (arm, c, m, s) not in done
            and m in (args.arm_defs[arm].get("modes") or args.modes)]       # an arm may name its own modes
    print(f"{len(jobs)} runs, {len(args.slots)} slots, budget {args.budget} s, git {args.git}", flush=True)
    q: queue.Queue = queue.Queue()
    for j in jobs:
        q.put(j)
    lock = threading.Lock()

    def worker(spec: str) -> None:
        cpus = cpu_set(spec)
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                return
            try:
                run_one(j, cpus, args, lock)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    print("run failed", j, exc, flush=True)

    ts = [threading.Thread(target=worker, args=(s,)) for s in args.slots]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def summary(path: str, base: str) -> None:
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    by = {(r["arm"], r["case"], r["mode"], r["seed"]): r for r in rows}
    arms = sorted({r["arm"] for r in rows})
    bad = [r for r in rows if not (r.get("strict_ok") and r.get("official_ok"))]
    print(f"{len(rows)} runs, {len(bad)} not valid")
    for r in bad:
        print("  INVALID", r["arm"], r["case"], r["mode"], r["seed"], r.get("strict_msg", "")[:200])
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm and r.get("eta") is not None]
        # eta_all per arm over the cells it has: sum area / sum W x F (all orders have ~ the same area -> mean is close)
        print(f"{arm}: n={len(rs)} mean eta={statistics.fmean(r['eta'] for r in rs):.3f}" if rs else f"{arm}: n=0")
        if arm == base:
            continue
        d = defaultdict(list)
        for r in rs:
            b = by.get((base, r["case"], r["mode"], r["seed"]))
            if b and b.get("eta") is not None:
                d[r["mode"]].append(r["eta"] - b["eta"])
                d["ALL"].append(r["eta"] - b["eta"])
        for k, v in sorted(d.items()):
            se = statistics.stdev(v) / len(v) ** 0.5 if len(v) > 1 else 0.0
            print(f"   vs {base} {k:15s} n={len(v):3d} mean {statistics.fmean(v):+.3f} pp (se {se:.3f}) "
                  f"wins {sum(x > 0 for x in v)}/{len(v)}")
    cells = sorted({(r["case"], r["mode"]) for r in rows})
    print("| case | mode | " + " | ".join(arms) + " |")
    print("|---|---|" + "---|" * len(arms))
    for c, m in cells:
        vals = []
        for a in arms:
            e = [r["eta"] for r in rows if r["arm"] == a and r["case"] == c and r["mode"] == m and r.get("eta")]
            vals.append(f"{statistics.fmean(e):.2f}" if e else "-")
        print(f"| {c} | {m} | " + " | ".join(vals) + " |")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("path")
        ap.add_argument("--base", default="base")
        a = ap.parse_args()
        summary(a.path, a.base)
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--arms", nargs="+", default=None, help='name=JSON with optional "env", "options", "limits", "modes"')
    ap.add_argument("--arms-file", default=None, help="JSON file {name: arm} (avoids shell quoting)")
    ap.add_argument("--cases", nargs="+", default=CASES10)
    ap.add_argument("--modes", nargs="+", default=MODES)
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--slots", nargs="+", default=["0-3", "4-7"])
    ap.add_argument("--budget", type=float, default=240.0)
    ap.add_argument("--margin", type=float, default=120.0)
    ap.add_argument("--profile", default="max")
    ap.add_argument("--python", default=str(ROOT / ".venv313" / "Scripts" / "python.exe"))
    ap.add_argument("--workdir", default=str(ROOT / "finals_core" / "results" / "work" / "r4ab"))
    ap.add_argument("--resume", action="store_true")
    main_run(ap.parse_args())
