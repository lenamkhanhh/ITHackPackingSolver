"""Benchmark adapter for HYBRID V3 (same plan/in/out layout and row schema as frozen/compare.py).

Each case runs bolt.py in its own process. wall_s is the whole process time, from launch to exit,
which is stricter than V1's clock (V1 started its clock after its own imports). The harness kills
the process at the budget; grading happens after the process ended and is not timed.
"""
from pathlib import Path as P
import hashlib
import json
import os
import subprocess
import sys
import time

import runner

root = P.cwd()
sys.path[:0] = [str(root / "checker"), str(root / "solver")]
from checker import check_files, load_json_text  # noqa: E402
from safety import margin_audit  # noqa: E402

batch = sys.argv[1]
plan = json.loads(P("plan.json").read_bytes())
out = root / "out"
try:
    cores = sorted(os.sched_getaffinity(0))[:3]
except AttributeError:
    import psutil

    cores = sorted(psutil.Process().cpu_affinity())[:3]
budget = float(os.environ.get("BOLT_BUDGET", "120"))
with (out / "rows.jsonl").open("w") as fh:
    for m in plan[batch]:
        cid, seed = m["case_id"], m["seed"]
        inp = root / "in" / (cid + ".json")
        assert hashlib.sha256(inp.read_bytes()).hexdigest() == m["sha256"]
        data = load_json_text(inp.read_text(encoding="utf-8-sig"))
        dest = out / "H.json"
        os.environ["BOLT_METRICS"] = "1"  # runner._run_solver passes this environment on
        cmd = [sys.executable, "-B", str(root / "bolt.py"), "--input", str(inp), "--output", str(dest),
               "--seed", str(seed), "--budget", str(budget), "--workdir", str(root / "run")]
        z = runner._run_solver(cmd, budget, cores, root, out / "bolt.log")
        g = runner._grade(inp, data, dest, z, check_files, margin_audit)
        mt = dest.with_name("H.metrics.json")
        met = json.loads(mt.read_bytes()) if mt.exists() else {}
        pol = met.get("policy") or {}
        details = dict(winner={"block": "ultimate"}.get(met.get("winner"), met.get("winner")),
                       u_n=met.get("n_block"), tile_n=met.get("n_tile"), blf_n=met.get("n_blf"), blf=met.get("blf"),
                       u_cpu=len(pol.get("block_cpus") or []),
                       t_cpu=len(pol.get("tile_cpus") or []), rule=pol.get("rule"), t_out=met.get("t_out"),
                       tile_deadline=met.get("tile_deadline"), grade_pred_s=met.get("grade_pred_s"),
                       block=met.get("block"), tile=met.get("tile"), error=met.get("error"),
                       source=(met.get("block") or {}).get("source"))
        row = dict(**m, method="H", **z, **g, batch=batch, cpus=cores, budget=budget, run=os.environ.get("GITHUB_RUN_ID", "local"),
                   details=details, layout="H.json" if dest.exists() else None)
        fh.write(json.dumps(row, default=str) + "\n")
        fh.flush()
        print("H", g["n"], z["status"], z["wall_s"], flush=True)
