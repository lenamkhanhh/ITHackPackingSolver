"""Parallel portfolio: PackingSolver 'current' and Sparrow 'v2' run side by side on split CPUs."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
WARM = HERE.parent/"IT_Hackathon_2026_PS_WARM_20261210"/"warm.py"
SPARROW = HERE/"sparrow_warm.py"
CHECKER_DIR = HERE.parent/"IT_Hackathon_2026_CHECKER_20261210"
FIT_FIX_DIR = HERE.parent/"IT_Hackathon_2026_FIT_FIX_20261210"
RESERVE = 6.0      # child budget = total - RESERVE
KILL_GRACE = 2.0   # child killed at child budget + KILL_GRACE


def split_cpus(cpus):
    """Return (cpus_for_current, cpus_for_v2). 4 -> 2/2, 3 -> 1/2, 2 -> 1/1, 1 -> shared."""
    cpus = list(cpus)
    if len(cpus) <= 1:
        return cpus, cpus
    k = len(cpus)//2 if len(cpus) >= 4 else 1
    return cpus[:k], cpus[k:]


def default_commands(inp, out_cur, out_v2, child_budget, seed, n_v2_workers):
    py = sys.executable
    return {
        "current": [py, str(WARM), "--mode", "current", "--input", str(inp), "--output", str(out_cur),
                    "--budget", str(child_budget), "--seed", str(seed)],
        "v2": [py, str(SPARROW), "--input", str(inp), "--output", str(out_v2),
               "--budget", str(child_budget), "--seed", str(seed), "--workers", str(n_v2_workers)],
    }


def kill_tree(proc):
    try:
        parent = psutil.Process(proc.pid)
        procs = parent.children(recursive=True) + [parent]
    except psutil.NoSuchProcess:
        return
    for p in procs:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=5)


def run_children(cmds, affinities, deadline):
    """Start all children, pin them, wait until all exit or deadline (monotonic); kill stragglers."""
    procs, info = {}, {}
    t0 = time.monotonic()
    for name, cmd in cmds.items():
        procs[name] = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info[name] = {"cpus": affinities.get(name), "killed": False}
        if affinities.get(name):
            try:
                psutil.Process(procs[name].pid).cpu_affinity(affinities[name])
            except (psutil.Error, OSError, AttributeError) as exc:
                info[name]["affinity_error"] = repr(exc)
    done = {}
    while len(done) < len(procs):
        for name, p in procs.items():
            if name not in done and p.poll() is not None:
                done[name] = time.monotonic()-t0
        if len(done) == len(procs):
            break
        if time.monotonic() >= deadline:
            for name, p in procs.items():
                if name not in done:
                    kill_tree(p)
                    p.wait()
                    info[name]["killed"] = True
                    done[name] = time.monotonic()-t0
            break
        time.sleep(0.05)
    for name in procs:
        info[name]["wall"] = done[name]
        info[name]["returncode"] = procs[name].returncode
    return info


def default_check(inp, out):
    if str(CHECKER_DIR) not in sys.path:
        sys.path.insert(0, str(CHECKER_DIR))
    from checker import check_files
    return check_files(inp, out)


def default_fallback(inp):
    if str(FIT_FIX_DIR) not in sys.path:
        sys.path.insert(0, str(FIT_FIX_DIR))
    import pipeline
    out, _ = pipeline.baseline(json.loads(Path(inp).read_text(encoding="utf-8-sig")))
    return out


def evaluate(inp, path, check):
    res = {"path": str(path), "valid": False, "n": 0, "WA": None}
    if not Path(path).is_file():
        res["error"] = "missing output"
        return res
    try:
        v = check(inp, path)
        res.update(valid=bool(v.get("valid")), n=int(v.get("n") or 0), WA=v.get("WA"))
    except Exception as exc:  # unreadable/garbage output counts as invalid
        res["error"] = repr(exc)
    return res


def choose(results):
    """Valid result with most kits; tie -> lower WA (None counts as worst). None if none valid."""
    valid = [(k, r) for k, r in results.items() if r["valid"]]
    if not valid:
        return None
    inf = float("inf")
    return min(valid, key=lambda kr: (-kr[1]["n"], inf if kr[1]["WA"] is None else kr[1]["WA"]))[0]


def run_portfolio(inp, output, budget=120.0, seed=42, cmds=None, cpus=None,
                  check=default_check, fallback=default_fallback, kill_grace=KILL_GRACE, reserve=RESERVE):
    start = time.monotonic()
    inp, output = Path(inp), Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    work = output.parent/(output.stem+"_portfolio")
    dirs = {"current": work/"current", "v2": work/"v2"}
    for d in dirs.values():
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    outs = {k: d/"out.json" for k, d in dirs.items()}
    if cpus is None:
        try:
            cpus = psutil.Process().cpu_affinity()
        except (AttributeError, psutil.Error):
            cpus = list(range(os.cpu_count() or 1))
    cur_cpus, v2_cpus = split_cpus(cpus)
    child_budget = max(1.0, budget-reserve)
    if cmds is None:
        cmds = default_commands(inp, outs["current"], outs["v2"], child_budget, seed, max(1, len(v2_cpus)))
    deadline = start+child_budget+kill_grace
    info = run_children(cmds, {"current": cur_cpus, "v2": v2_cpus}, deadline)
    results = {k: evaluate(inp, outs[k], check) for k in cmds}
    for k in results:
        results[k].update(info[k])
    chosen = choose(results)
    fallback_used = False
    if chosen is not None:
        shutil.copyfile(results[chosen]["path"], output)
    else:
        fallback_used = True
        chosen = "baseline"
        output.write_text(json.dumps(fallback(inp), allow_nan=False), encoding="utf8")
        results["baseline"] = evaluate(inp, output, check)
    wall = time.monotonic()-start
    metrics = {"chosen": chosen, "fallback_used": fallback_used, "budget": budget, "child_budget": child_budget,
               "wall": wall, "cpus_total": list(cpus), "cpus_current": cur_cpus, "cpus_v2": v2_cpus,
               "results": results, "seed": seed}
    output.with_suffix(".metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding="utf8")
    return metrics


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--budget", type=float, default=120)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    m = run_portfolio(a.input, a.output, a.budget, a.seed)
    print(json.dumps({k: v for k, v in m.items() if k != "results"}))


if __name__ == "__main__":
    main()
