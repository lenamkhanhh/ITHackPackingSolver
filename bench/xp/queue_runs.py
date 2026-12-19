"""Run benchmark jobs one after another (each job is a batch.py argument list in a JSON file).

    python bench/xp/queue_runs.py jobs.json [--after-pid PID]

jobs.json: [{"name": "...", "args": ["--variant", "v3", "--plan", "...", "--out", "...", ...]}, ...]
A job is skipped when its out folder already has a DONE marker. Delete a job's folder to rerun it.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[2]
jobs = json.loads(Path(sys.argv[1]).read_text())
if "--after-pid" in sys.argv:
    pid = int(sys.argv[sys.argv.index("--after-pid") + 1])
    while psutil.pid_exists(pid):
        time.sleep(20)
for job in jobs:
    out = REPO / job["args"][job["args"].index("--out") + 1]
    if (out / "DONE").exists():
        continue
    if (REPO / "bench/work/QUEUE_STOP").exists():
        break
    out.mkdir(parents=True, exist_ok=True)
    print(time.strftime("%H:%M:%S"), "start", job["name"], flush=True)
    script = "ext_batch.py" if job.get("kind") == "ext" else "batch.py"
    with open(out / "batch.log", "a") as log:
        rc = subprocess.call([sys.executable, "-B", "-u", str(REPO / "bench/xp" / script), *job["args"]], cwd=REPO,
                             stdout=log, stderr=subprocess.STDOUT)
    if rc == 0 and not (out / "STOP").exists():
        (out / "DONE").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
    print(time.strftime("%H:%M:%S"), "end", job["name"], rc, flush=True)
