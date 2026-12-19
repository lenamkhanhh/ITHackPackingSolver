"""Local, resumable paired benchmark for frozen HYBRID V1 and its variants (Linux or Windows).

Each case runs in a fresh copy of the variant tree, exactly like frozen/hvmini_batch.py, then the
variant's compare.py is called with plan seed 42, three CPUs and 120 s. Slots are disjoint CPU sets,
so several cases run at the same time without sharing cores.

    python bench/xp/batch.py --variant v1 --plan plan.jsonl --out bench/work/runs/v1_x --slots 0,1,2:3,4,5

Rows are appended to <out>/rows.jsonl as each case finishes; a rerun skips finished cases.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[2]
WORK = REPO / "bench" / "work"
RUNTIME = WORK / "runtime"
SHIM = Path(__file__).resolve().parent / "winshim" / "sitecustomize.py"
# A Windows venv python.exe is a launcher that starts the real interpreter as a child, so CPU
# affinity set on the launcher pid would miss the real process. Always launch the base interpreter;
# on Windows all dependencies live in RUNTIME/patched (put on PYTHONPATH).
PY = getattr(sys, "_base_executable", sys.executable) or sys.executable

VARIANTS = {
    "v1": REPO / "experiments" / "hybrid_v1" / "frozen",
    "v3": REPO / "experiments" / "hybrid_v3",
}
EXTRA_ENV: dict = {}
VARIANT_NAME = ""
_ASSEMBLERS: dict = {}


def _assembler(tree: Path):
    if tree not in _ASSEMBLERS:
        import importlib.util

        spec = importlib.util.spec_from_file_location(f"assemble_{len(_ASSEMBLERS)}", tree / "assemble.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _ASSEMBLERS[tree] = mod
    return _ASSEMBLERS[tree]


def variant_root(name: str) -> Path:
    if name in VARIANTS:
        return VARIANTS[name]
    p = Path(name)
    if not p.is_absolute():
        p = REPO / p
    return p


def snapshot(tree: Path, out: Path) -> Path:
    """Assemble an assemble.py variant once per run, so later source edits cannot leak into it."""
    snap = out / "_tree"
    if not (snap / "assembled.json").exists():
        if snap.exists():
            shutil.rmtree(snap)
        _assembler(tree).assemble(snap, skip_binaries=True)
    return snap


def prepare(tree: Path, work: Path, case: dict, plan_seed: int) -> None:
    if (tree / "assembled.json").exists():
        for name in json.loads((tree / "assembled.json").read_bytes()):
            dst = work / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tree / name, dst)
    else:
        hashes = json.loads((tree / "hashes.json").read_bytes())
        names = list(hashes) + ["hashes.json"]
        for name in names:
            src = tree / name
            dst = work / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    (work / "in").mkdir(exist_ok=True)
    (work / "out").mkdir(exist_ok=True)
    raw = Path(case["path"]).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if case.get("sha256") and case["sha256"] != sha:
        raise ValueError(f"input hash mismatch {case['case_id']}")
    (work / "in" / (case["case_id"] + ".json")).write_bytes(raw)
    row = dict(case_id=case["case_id"], seed=plan_seed, order=["H"], sha256=sha,
               group=case.get("group"), part=case.get("part"))
    (work / "plan.json").write_text(json.dumps({"job": [row]}))
    patched = work / "patched"
    if os.name == "nt":
        import _winapi

        shim = RUNTIME / "patched" / "sitecustomize.py"
        if not shim.exists() or shim.read_bytes() != SHIM.read_bytes():
            shutil.copy2(SHIM, shim)
        _winapi.CreateJunction(str((RUNTIME / "patched").resolve()), str(patched))
    else:
        os.symlink((RUNTIME / "patched").resolve(), patched, target_is_directory=True)


def cleanup(work: Path) -> None:
    """Remove a case folder. Unlink the shared runtime link first so it is never followed."""
    link = work / "patched"
    try:
        if os.name == "nt":
            os.rmdir(link)  # removes the junction itself, not its target
        else:
            os.unlink(link)
    except OSError:
        pass
    shutil.rmtree(work, ignore_errors=True)


def env_for(work: Path, cpus: list[int]) -> dict:
    env = dict(os.environ)
    for name in ("PYTHONPATH", "SPARROW_I1_EXE", "SPARROW_PARITY_EXE", "SPARROW_BLOCK_EXE",
                 "SPARROW_GROW_EXE", "PS_NATIVE_EXE", "SBLOCK_SHRINK", "GEO53_METHOD"):
        env.pop(name, None)
    env.update(GITHUB_RUN_ID="local", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    env.update(EXTRA_ENV)
    if os.name == "nt":
        exe = str(RUNTIME / "sparrow_i1.exe")
        env.update(SPARROW_I1_EXE=exe, SPARROW_PARITY_EXE=exe, SPARROW_BLOCK_EXE=exe, SPARROW_GROW_EXE=exe,
                   XP_LIBFAST=str(RUNTIME / "libfast.dll"), XP_AFFINITY=",".join(map(str, cpus)),
                   PYTHONPATH=str(work / "patched"))
    return env


def kill_tree(pid: int) -> None:
    try:
        parent = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return
    procs = parent.children(recursive=True) + [parent]
    for p in procs:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=5)


def run_case(tree: Path, case: dict, cpus: list[int], out: Path, tmp_root: Path, plan_seed: int, keep_logs: bool) -> dict:
    cid = case["case_id"]
    work = tmp_root / f"{cid}_{os.getpid()}_{cpus[0]}"
    if work.exists():
        cleanup(work)
    work.mkdir(parents=True)
    t_prep = time.perf_counter()
    prepare(tree, work, case, plan_seed)
    prep_s = time.perf_counter() - t_prep
    env = env_for(work, cpus)
    started = time.time()
    t0 = time.perf_counter()
    peak_rss = 0
    with open(work / "compare.log", "w", encoding="utf-8", errors="replace") as log:
        proc = subprocess.Popen([PY, "-B", "compare.py", "job"], cwd=work, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            psutil.Process(proc.pid).cpu_affinity(cpus)
        except psutil.NoSuchProcess:
            pass
        hard = False
        aff_probe = None
        while True:
            try:
                proc.wait(timeout=1.0)
                break
            except subprocess.TimeoutExpired:
                try:
                    p = psutil.Process(proc.pid)
                    kids = p.children(recursive=True)
                    rss = p.memory_info().rss + sum(c.memory_info().rss for c in kids)
                    peak_rss = max(peak_rss, rss)
                    if aff_probe is None and time.perf_counter() - t0 > 20:
                        aff_probe = []
                        for c in kids:
                            try:
                                tag = " ".join(c.cmdline()[1:3])[-40:]
                                aff_probe.append([c.name(), tag, c.cpu_affinity(), c.num_threads()])
                            except psutil.Error:
                                pass
                except psutil.Error:
                    pass
                if time.perf_counter() - t0 > 240:
                    hard = True
                    kill_tree(proc.pid)
                    proc.wait()
                    break
    proc_wall = time.perf_counter() - t0
    rows_file = work / "out" / "rows.jsonl"
    if rows_file.exists() and rows_file.read_text().strip():
        row = json.loads(rows_file.read_text().splitlines()[-1])
    else:
        row = dict(case_id=cid, method="H", status="CRASH", n=0, valid=False, wall_s=round(proc_wall, 4),
                   error=(work / "compare.log").read_text(errors="replace")[-1500:])
    row.update(proc_wall_s=round(proc_wall, 3), prep_s=round(prep_s, 3), rc=proc.returncode, hard_kill=hard,
               aff_probe=aff_probe,
               cpus=cpus, started=started, peak_rss_mb=round(peak_rss / 2**20, 1), host=os.environ.get("COMPUTERNAME", ""),
               part=case.get("part"), group=case.get("group"), variant=VARIANT_NAME, env=dict(EXTRA_ENV))
    # Keep the final layout and the small logs for visual inspection.
    dest = out / "layouts"
    dest.mkdir(parents=True, exist_ok=True)
    lay = work / "out" / "H.json"
    if lay.exists():
        shutil.copy2(lay, dest / f"{cid}.json")
    if keep_logs:
        logs = out / "logs" / cid
        logs.mkdir(parents=True, exist_ok=True)
        for p in list((work / "out").glob("*.log")) + [work / "compare.log"]:
            if p.is_file():
                shutil.copy2(p, logs / p.name)
        for p in (work / "out").glob("*.json"):
            if p.name != "H.json" and p.stat().st_size < 2_000_000:
                shutil.copy2(p, logs / p.name)
    cleanup(work)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="v1")
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--slots", default="0,1,2", help="CPU sets separated by ':'")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keep-logs", action="store_true")
    ap.add_argument("--stop-file", type=Path, default=None)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE passed to every case process")
    args = ap.parse_args()
    for kv in args.env:
        k, v = kv.split("=", 1)
        EXTRA_ENV[k] = v

    global VARIANT_NAME
    VARIANT_NAME = args.variant
    tree = variant_root(args.variant)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if (tree / "assemble.py").exists():
        tree = snapshot(tree, out)
    rows_path = out / "rows.jsonl"
    done = set()
    if rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done.add(json.loads(line)["case_id"])
    cases = [json.loads(l) for l in args.plan.read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [c for c in cases if c["case_id"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    slots = [[int(x) for x in s.split(",")] for s in args.slots.split(":")]
    print(f"variant={tree} cases={len(cases)} done={len(done)} todo={len(todo)} slots={slots}", flush=True)
    q: queue.Queue = queue.Queue()
    for c in todo:
        q.put(c)
    lock = threading.Lock()
    tmp_root = WORK / "tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    stop = args.stop_file or (out / "STOP")

    def worker(cpus):
        while not stop.exists():
            try:
                c = q.get_nowait()
            except queue.Empty:
                return
            try:
                row = run_case(tree, c, cpus, out, tmp_root, args.seed, args.keep_logs)
            except Exception as exc:  # harness failure, not a solver result
                row = dict(case_id=c["case_id"], status="HARNESS_ERROR", n=0, valid=False, error=repr(exc)[:500],
                           cpus=cpus, part=c.get("part"), group=c.get("group"))
            with lock:
                with rows_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, default=str) + "\n")
                print(f"{time.strftime('%H:%M:%S')} {row['case_id']} n={row.get('n')} valid={row.get('valid')} "
                      f"wall={row.get('wall_s')} proc={row.get('proc_wall_s')} status={row.get('status')} "
                      f"win={(row.get('details') or {}).get('winner')} cpus={cpus}", flush=True)

    threads = [threading.Thread(target=worker, args=(s,), daemon=True) for s in slots]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
