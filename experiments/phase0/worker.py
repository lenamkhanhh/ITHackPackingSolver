"""One encrypted Actions shard, one case and one explicitly named method."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import signal
import resource

root=Path.cwd()
job=json.loads((root/"phase_plan.json").read_bytes())[sys.argv[1]]
for name,expected in json.loads(Path("payload_hashes.json").read_bytes()).items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected,name
cores=sorted(os.sched_getaffinity(0))[:3]
assert len(cores)==3
os.sched_setaffinity(0,cores)
out=root/"out"
inp=root/"in"/(job["case_id"]+".json")
assert hashlib.sha256(inp.read_bytes()).hexdigest()==job["sha256"]
budget=job["budget_s"]
method=job["method"]
if method=="hybrid":
    Path("plan.json").write_text(json.dumps({"b":[dict(case_id=job["case_id"],seed=42,
        sha256=job["sha256"],order=["H"],group="BTC",part="Phase0",split="exploratory")]}))
    cmd=[sys.executable,"-u","compare.py","b"]
    solution=out/"H.json"
else:
    name=dict(continuous_tile="continuous",coarse_to_fine="coarse",columns="columns",periodic="periodic")[method]
    solution=out/"solution.json"
    cmd=[sys.executable,"-u","methods.py",name,str(inp),str(solution),
         str(out/"events.jsonl"),str(budget),"42"]
started=time.monotonic()
with (out/"process.log").open("wb") as f:
    child=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,
                           env=dict(os.environ,PYTHONPATH=str(root/"patched"),TILE_DEBUG="1"))
    timeout=False
    try:code=child.wait(timeout=budget)
    except subprocess.TimeoutExpired:
        timeout=True
        os.killpg(child.pid,signal.SIGKILL);code=child.wait()
    finally:
        try:os.killpg(child.pid,signal.SIGKILL)
        except ProcessLookupError:pass
elapsed=time.monotonic()-started
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
row=dict(**job,wall_s=elapsed,exit_code=code,timeout=timeout,cpus_actual=cores,
         cpu_user_s=usage.ru_utime,cpu_system_s=usage.ru_stime,max_rss_kib=usage.ru_maxrss,
         run_id=os.environ.get("GITHUB_RUN_ID"),python=sys.version,
         cpu_model=next(l for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),
         ram=Path("/proc/meminfo").read_text().splitlines()[0],
         checker_sha256=hashlib.sha256(Path("checker/checker.py").read_bytes()).hexdigest())
if method=="hybrid" and (out/"rows.jsonl").exists():
    row["baseline_details"]=json.loads((out/"rows.jsonl").read_text().splitlines()[-1])
if solution.exists():
    grade=subprocess.run([sys.executable,"grade.py",str(inp),str(solution)],capture_output=True,text=True,timeout=180)
    (out/"grade.log").write_text(grade.stdout+"\n"+grade.stderr)
    try:verdict=json.loads(grade.stdout)
    except ValueError:verdict=dict(valid=False,margin_ok=False,n=0,utilization=0,error="grade failed")
else:verdict=dict(valid=False,margin_ok=False,n=0,utilization=0,error="missing output")
row["verdict"]=verdict
row["valid"]=bool(verdict["valid"] and verdict["margin_ok"] and not timeout and code==0 and elapsed<=budget)
row["n"]=int(verdict["n"]) if row["valid"] else 0
row["utilization"]=float(verdict["utilization"]) if row["valid"] else 0.
(out/"rows.jsonl").write_text(json.dumps(row,allow_nan=False)+"\n")
print(json.dumps({k:row[k] for k in ["method","n","valid","wall_s"]}),flush=True)
