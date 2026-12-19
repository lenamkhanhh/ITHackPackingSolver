"""Run another team's solver binary on a plan with the same slots and grading as batch.py.

    python bench/xp/ext_batch.py --name dpvinh --plan plan.jsonl --out bench/work/runs/dpvinh_x \
        --cmd "{exe} {inp} {out} --time 100 --threads 3 --seed 1" --exe path/to/nest.exe

The process is killed at 120 s. Output is graded afterwards with the frozen checker and the
1.0001 mm margin audit (other teams use their own margins; we report both).
Only the binary is run; no code of theirs is copied into this repo.
"""
import argparse
import json
import os
import queue
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "experiments/hybrid_v1/frozen"
sys.path[:0] = [str(FROZEN / "checker"), str(FROZEN / "solver")]
from checker import check  # noqa: E402
from safety import margin_audit  # noqa: E402


def kill_tree(pid):
    try:
        p = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return
    procs = p.children(recursive=True) + [p]
    for q in procs:
        try:
            q.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cmd", required=True)
    ap.add_argument("--exe", required=True)
    ap.add_argument("--slots", default="0,2,4:6,8,10:1,3,5:7,9,11")
    ap.add_argument("--budget", type=float, default=120.0)
    args = ap.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "rows.jsonl"
    done = set()
    if rows_path.exists():
        done = {json.loads(l)["case_id"] for l in rows_path.read_text().splitlines() if l.strip()}
    cases = [json.loads(l) for l in args.plan.read_text().splitlines() if l.strip()]
    q = queue.Queue()
    for c in cases:
        if c["case_id"] not in done:
            q.put(c)
    lock = threading.Lock()
    slots = [[int(x) for x in s.split(",")] for s in args.slots.split(":")]
    args.exe = str(Path(args.exe).resolve())
    exe_dir = str(Path(args.exe).parent)

    def worker(cpus):
        while True:
            try:
                c = q.get_nowait()
            except queue.Empty:
                return
            work = out / "tmp" / c["case_id"]
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            inp = work / "input.json"
            shutil.copy2(c["path"], inp)
            dest = work / "out.json"
            cmd = [x.format(exe=args.exe, inp=str(inp), out=str(dest)) for x in shlex.split(args.cmd, posix=False)]
            env = dict(os.environ, PATH=exe_dir + os.pathsep + os.environ.get("PATH", ""))
            t0 = time.perf_counter()
            with open(work / "log.txt", "w", encoding="utf-8", errors="replace") as log:
                p = subprocess.Popen(cmd, cwd=work, stdout=log, stderr=subprocess.STDOUT, env=env)
                try:
                    psutil.Process(p.pid).cpu_affinity(cpus)
                except psutil.Error:
                    pass
                try:
                    p.wait(timeout=args.budget)
                    status = "OK" if p.returncode == 0 else "CRASH"
                except subprocess.TimeoutExpired:
                    kill_tree(p.pid)
                    status = "TIMEOUT"
            wall = time.perf_counter() - t0
            row = dict(case_id=c["case_id"], group=c.get("group"), part=c.get("part"), solver=args.name, status=status,
                       wall_s=round(wall, 3), cpus=cpus, n=0, raw_n=0, valid=False)
            if dest.exists():
                try:
                    data = json.loads(inp.read_text(encoding="utf-8-sig"))
                    doc = json.loads(dest.read_text(encoding="utf-8-sig"))
                    v = check(data, doc)
                    row["raw_n"] = int(v.get("n", 0)) if v.get("valid") else 0
                    a = margin_audit(data, doc, required=1.0001) if v.get("valid") else {}
                    row["checker_valid"] = bool(v.get("valid"))
                    row["margin_ok"] = bool(a.get("margin_ok"))
                    row["min_gap_lb_mm"] = a.get("minimum_gap_lower_bound_mm")
                    row["valid"] = status == "OK" and row["checker_valid"]
                    row["n"] = row["raw_n"] if row["valid"] else 0
                    lay = out / "layouts"
                    lay.mkdir(exist_ok=True)
                    shutil.copy2(dest, lay / f"{c['case_id']}.json")
                except Exception as exc:  # noqa: BLE001
                    row["error"] = repr(exc)[:300]
            row["rc"] = p.returncode
            if status != "OK" or not row["valid"]:
                row["log_tail"] = (work / "log.txt").read_text(encoding="utf-8", errors="replace")[-600:]
            shutil.rmtree(work, ignore_errors=True)
            with lock:
                with rows_path.open("a") as fh:
                    fh.write(json.dumps(row) + "\n")
                print(time.strftime("%H:%M:%S"), row["case_id"], row["n"], row["status"], row["wall_s"], flush=True)

    ts = [threading.Thread(target=worker, args=(s,)) for s in slots]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    main()
