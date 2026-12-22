"""Linux per-job runner. Freeze manifests and require all five real adapters."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

METHODS = ("hybrid", "continuous_tile", "coarse_to_fine", "columns", "periodic")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def preflight(config, root):
    if set(config["methods"]) != set(METHODS):
        raise ValueError("Exactly five methods required")
    for name, expected in config["files"].items():
        if sha(root/name) != expected:
            raise ValueError("Hash mismatch: "+name)
    for method, entry in config["methods"].items():
        if not entry.get("qualified"):
            raise ValueError("Missing qualified implementation: "+method)
        if not (root/entry["entrypoint"]).is_file():
            raise ValueError("Missing entrypoint: "+method)
    sources = [config["methods"][m]["implementation_sha256"] for m in METHODS]
    if len(set(sources)) != 5:
        raise ValueError("Distinct implementation fingerprints required")

def execute(command, cwd, logfile, budget, affinity):
    started = time.monotonic()
    with logfile.open("wb") as log:
        child = subprocess.Popen(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True,
                                 preexec_fn=lambda: os.sched_setaffinity(0, affinity))
        try:
            code = child.wait(timeout=max(.01, budget-(time.monotonic()-started)))
            timeout = False
        except subprocess.TimeoutExpired:
            timeout = True
            os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
        finally:
            # Solver children must not survive a case, including a normal parent exit.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return dict(wall_s=time.monotonic()-started, returncode=code, timeout=timeout)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    root = args.root.resolve()
    cfg = json.loads(args.config.read_bytes())
    preflight(cfg, root)
    job = next(j for j in json.loads(args.plan.read_bytes())["jobs"] if j["job"]==args.job)
    args.out.mkdir(exist_ok=False, parents=True)
    cores = sorted(os.sched_getaffinity(0))[:3]
    if len(cores)!=3:
        raise SystemExit("Three assigned CPUs required")
    entry = cfg["methods"][job["method"]]
    inp = root/"in"/(job["case_id"]+".json")
    if sha(inp) != cfg["inputs"][job["case_id"]]:
        raise ValueError("Input hash mismatch")
    values = dict(input=str(inp), output=str(args.out.resolve()/"solution.json"),
                  events=str(args.out.resolve()/"events.jsonl"), budget=1800, seed=42)
    command = [s.format(**values) for s in entry["command"]]
    row = dict(**job, input_sha256=sha(inp), command=command,
               checker_sha256=sha(root/cfg["checker"]),
               cpus_actual=cores, run_id=os.environ.get("GITHUB_RUN_ID"),
               machine=dict(cpu=Path("/proc/cpuinfo").read_text().split("model name")[1].splitlines()[0],
                            memory=Path("/proc/meminfo").read_text().splitlines()[0],
                            platform=os.uname().release))
    row.update(execute(command, root, args.out/"stdout.log", 1800, cores))
    # Rejudge separately after the solver deadline using unchanged checker + margin audit.
    grade_cmd=[s.format(**values) for s in cfg["grade_command"]]
    grade=subprocess.run(grade_cmd,cwd=root,capture_output=True,text=True,timeout=180)
    (args.out/"checker.log").write_text(grade.stdout+"\n"+grade.stderr,encoding="utf8")
    verdict=json.loads(grade.stdout)
    row.update(verdict=verdict, valid=bool(verdict["valid"] and verdict["margin_ok"]
                                         and not row["timeout"] and row["returncode"]==0
                                         and row["wall_s"]<=1800))
    row["n"]=int(verdict["n"]) if row["valid"] else 0
    row["utilization"]=float(verdict["utilization"]) if row["valid"] else 0
    (args.out/"rows.jsonl").write_text(json.dumps(row)+"\n",encoding="utf8")

if __name__ == "__main__":
    main()
