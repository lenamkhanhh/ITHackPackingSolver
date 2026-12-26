"""0 %-invalid gate: short runs of the solver on many orders x modes, every OUT.json re-read and graded (round 4).

    python tools/r4bench/validity.py run OUT.jsonl --sets cohort odd [--cases NAME_OR_PATH ...] \
        [--modes one_way bundle_one_way free_180] [--profiles max demo_fast] \
        [--variants normal stress custom stress+custom] [--budget 30] [--workers 4] [--slots 8-11] [--seeds 0] \
        [--jobs CASE:MODE:VARIANT[:PROFILE] ...] [--resume] [--python .venv313/Scripts/python.exe]
    python tools/r4bench/validity.py summary OUT.jsonl

Cases: `--sets` picks `official` (finals_data/*.json without dev3-105-pcs), `cohort` / `odd` (finals_data_ext, see
make_validity_set.py) or `all`; `--cases` takes a stem or a path. `--jobs` lists explicit cells and replaces the cross
product (a profile defaults to the first of --profiles).

Variants (a '+' joins flags):
  normal   no limits
  stress   --max-plies 50 --max-sets 6 --max-table-len 8000 for the solver AND the checker
  custom   free_180 only: custom_piece_angles for two pieces of the largest size present, picked deterministically
           (first piece of the largest size -> 180, its largest-area piece -> 0), passed with --custom-angles
Each run is pinned to one CPU set (psutil affinity, BelowNormal priority, OPENBLAS/OMP/MKL threads = 1). Afterwards the
written OUT.json is graded by `python -m finals_core.checker IN OUT --mode M` strict and with `--official` (same
limits). The checker CLI has no custom-angle option, so a custom run is graded by `validity.py grade`, which calls
`finals_core.checker.check_solution(..., custom_piece_angles=...)` exactly as the CLI does (the pipeline re-checks with
the same angles inside). One JSONL line per run; `summary` prints n runs, invalid runs with the violation text, and eta.
A run is invalid when OUT.json is missing, a grade fails, or the process exits non-zero / times out.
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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODES = ["one_way", "bundle_one_way", "free_180"]
STRESS = {"max_plies": 50, "max_sets": 6, "max_table_len": 8000}
ALL_VARIANTS = ["normal", "stress", "custom", "stress+custom"]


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


def resolve_case(name: str) -> Path:
    p = Path(name)
    if p.is_file():
        return p.resolve()
    for d in (ROOT / "finals_data", ROOT / "finals_data_ext" / "cohort", ROOT / "finals_data_ext" / "odd"):
        q = d / (name if name.endswith(".json") else name + ".json")
        if q.is_file():
            return q
    raise FileNotFoundError(name)


def set_cases(sets: list[str]) -> list[Path]:
    out: list[Path] = []
    for s in sets:
        if s in ("official", "all"):
            out += sorted(p for p in (ROOT / "finals_data").glob("*.json") if not p.stem.startswith("dev3"))
        if s in ("cohort", "all"):
            out += sorted((ROOT / "finals_data_ext" / "cohort").glob("*.json"))
        if s in ("odd", "all"):
            out += sorted((ROOT / "finals_data_ext" / "odd").glob("*.json"))
    return out


def custom_angles(inp: Path) -> dict[str, int]:
    """Two pieces of the largest size present, deterministic: first piece -> 180, largest-area piece -> 0."""
    sys.path.insert(0, str(ROOT))
    from finals_core.schema import load_instance
    inst = load_instance(inp)
    size = inst.sizes()[-1]
    ps = inst.pieces_of(size)
    out = {ps[0].key: 180}
    big = max(ps, key=lambda p: (p.area, -ps.index(p)))
    if big.key not in out:
        out[big.key] = 0
    elif len(ps) > 1:
        out[ps[1].key] = 0
    return out


def start_pinned(cmd: list[str], cpus: list[int], env: dict, stdout, priority: bool) -> subprocess.Popen:
    import psutil
    p = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=stdout, stderr=subprocess.STDOUT)
    try:
        ps = psutil.Process(p.pid)
        ps.cpu_affinity(cpus)
        if priority and os.name == "nt":
            ps.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        elif priority:
            ps.nice(10)
    except Exception:  # noqa: BLE001
        pass
    return p


def limit_flags(variant: str) -> list[str]:
    if "stress" not in variant.split("+"):
        return []
    return [x for k, v in STRESS.items() for x in (f"--{k.replace('_', '-')}", str(v))]


def grade(args: argparse.Namespace, inp: Path, out: Path, mode: str, variant: str, custom: dict | None,
          cpus: list[int], env: dict, official: bool) -> tuple[bool, str]:
    flags = limit_flags(variant) + (["--official"] if official else [])
    if custom:
        cmd = [args.python, str(Path(__file__).resolve()), "grade", str(inp), str(out), "--mode", mode, *flags,
               "--custom", json.dumps(custom)]
    else:
        cmd = [args.python, "-m", "finals_core.checker", str(inp), str(out), "--mode", mode, *flags]
    tmp = Path(str(out) + (".official" if official else ".strict") + ".chk")
    with open(tmp, "w", encoding="utf-8") as fh:
        p = start_pinned(cmd, cpus, env, fh, True)
        try:
            p.wait(timeout=600)
        except subprocess.TimeoutExpired:
            p.kill()
            return False, "checker timeout"
    text = tmp.read_text(encoding="utf-8", errors="replace")
    if p.returncode == 0:
        return True, ""
    try:
        d = json.loads(text)
        msgs = [f"{v.get('code')}: {v.get('message') or v.get('msg') or v}" for v in d.get("violations", [])[:5]]
        return False, f"{len(d.get('violations', []))} violations; " + " | ".join(msgs)
    except Exception:  # noqa: BLE001
        return False, text[-400:]


def run_one(job: dict, cpus: list[int], args: argparse.Namespace, lock: threading.Lock) -> dict:
    inp = resolve_case(job["case"])
    work = Path(args.workdir)
    work.mkdir(parents=True, exist_ok=True)
    stem = f"{inp.stem}__{job['mode']}__{job['profile']}__{job['variant'].replace('+', '-')}__s{job['seed']}"
    out, rep, log = work / f"{stem}.out.json", work / f"{stem}.report.json", work / f"{stem}.log"
    for p in (out, rep):
        p.unlink(missing_ok=True)
    flags = limit_flags(job["variant"])
    custom = custom_angles(inp) if ("custom" in job["variant"].split("+") and job["mode"] == "free_180") else None
    workers = args.workers or len(cpus)
    cmd = [args.python, "-m", "finals_core.pipeline", str(inp), "--mode", job["mode"], "--profile", job["profile"],
           "--out", str(out), "--report", str(rep), "--seed", str(job["seed"]), "--theta", "0",
           "--workers", str(workers), "--time-budget", str(args.budget), *flags]
    if custom:
        cmd += ["--custom-angles", json.dumps(custom)]
    if args.options:
        cmd += ["--options", args.options]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    row = dict(job, file=str(inp.relative_to(ROOT)) if inp.is_relative_to(ROOT) else str(inp),
               cpus=f"{cpus[0]}-{cpus[-1]}", budget=args.budget, workers=workers, git=args.git, custom=custom,
               limits=STRESS if flags else None)
    t0 = time.perf_counter()
    with open(log, "w", encoding="utf-8") as fh:
        p = start_pinned(cmd, cpus, env, fh, True)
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
    for level, official in (("strict", False), ("official", True)):
        if not out.is_file():
            row[f"{level}_ok"], row[f"{level}_msg"] = False, "no OUT.json"
            continue
        ok, msg = grade(args, inp, out, job["mode"], job["variant"], custom, cpus, env, official)
        row[f"{level}_ok"] = ok
        if not ok:
            row[f"{level}_msg"] = msg
    row["valid"] = bool(row.get("strict_ok") and row.get("official_ok") and row["exit"] == 0 and not row.get("timeout"))
    with lock:
        with open(args.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f"{Path(row['file']).stem:34s} {row['mode']:15s} {row['profile']:9s} {row['variant']:13s} "
              f"eta={row.get('eta')} strict={row.get('strict_ok')} official={row.get('official_ok')} "
              f"exit={row['exit']} wall={row['wall']} cpus={row['cpus']}", flush=True)
        if not row["valid"]:
            print(f"INVALID {row['file']} {row['mode']} {row['profile']} {row['variant']} -> out {out}\n"
                  f"   strict: {row.get('strict_msg')}\n   official: {row.get('official_msg')}", flush=True)
    return row


def main_run(args: argparse.Namespace) -> None:
    args.git = git_rev()
    done = set()
    if args.resume and Path(args.out).is_file():
        for line in Path(args.out).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["case"], r["mode"], r["profile"], r["variant"], r["seed"]))
    jobs: list[dict] = []
    if args.jobs:
        for spec in args.jobs:
            c, m, v, *pr = spec.split(":")
            for s in args.seeds:
                jobs.append(dict(case=c, mode=m, profile=(pr[0] if pr else args.profiles[0]), variant=v, seed=s))
    else:
        cases = [str(p) for p in set_cases(args.sets)] + [str(resolve_case(c)) for c in args.cases]
        for s in args.seeds:
            for c in cases:
                for m in args.modes:
                    for pr in args.profiles:
                        for v in args.variants:
                            if "custom" in v.split("+") and m != "free_180":
                                continue
                            jobs.append(dict(case=c, mode=m, profile=pr, variant=v, seed=s))
    jobs = [j for j in jobs if (j["case"], j["mode"], j["profile"], j["variant"], j["seed"]) not in done]
    print(f"{len(jobs)} runs, slots {args.slots}, budget {args.budget} s, git {args.git}", flush=True)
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
                    print("run failed", j, repr(exc), flush=True)

    ts = [threading.Thread(target=worker, args=(s,)) for s in args.slots]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    summary(args.out)


def summary(path: str) -> None:
    rows = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    bad = [r for r in rows if not r.get("valid")]
    print(f"{len(rows)} runs, {len(bad)} invalid")
    for r in bad:
        print(f"  INVALID {r['file']} {r['mode']} {r['profile']} {r['variant']} s{r['seed']} exit={r.get('exit')} "
              f"timeout={r.get('timeout', False)}\n     strict: {r.get('strict_msg')}\n     official: {r.get('official_msg')}")
    print("| case | mode | profile | variant | eta % | fabric m | markers | wall s | strict | official |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        eta = f"{r['eta']:.2f}" if r.get("eta") is not None else "-"
        fab = f"{r['fabric_m']:.2f}" if r.get("fabric_m") is not None else "-"
        print(f"| {Path(r['file']).stem} | {r['mode']} | {r['profile']} | {r['variant']} | {eta} | {fab} | "
              f"{r.get('markers', '-')} | {r['wall']} | {'ok' if r.get('strict_ok') else 'FAIL'} | "
              f"{'ok' if r.get('official_ok') else 'FAIL'} |")
    etas = [r["eta"] for r in rows if r.get("eta") is not None]
    if etas:
        print(f"eta: n={len(etas)} mean {statistics.fmean(etas):.3f} min {min(etas):.3f} max {max(etas):.3f}")


def grade_main(argv: list[str]) -> int:
    """Same as `python -m finals_core.checker`, plus --custom JSON (piece_id or size:piece_id -> 0|180)."""
    sys.path.insert(0, str(ROOT))
    from finals_core.checker import check_solution
    from finals_core.schema import Limits, load_instance, read_json, rotate_instance
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--max-plies", type=int, default=None)
    ap.add_argument("--max-sets", type=int, default=None)
    ap.add_argument("--max-table-len", type=float, default=None)
    ap.add_argument("--theta", type=float, default=0.0)
    ap.add_argument("--official", action="store_true")
    ap.add_argument("--custom", default=None)
    a = ap.parse_args(argv)
    inst = rotate_instance(load_instance(a.input), a.theta)
    rep = check_solution(inst, read_json(a.output), a.mode, Limits(a.max_plies, a.max_sets, a.max_table_len),
                         json.loads(a.custom) if a.custom else None, strict=not a.official)
    print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=1, default=str))
    return 0 if rep.ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "grade":
        raise SystemExit(grade_main(sys.argv[2:]))
    if len(sys.argv) > 2 and sys.argv[1] == "summary":
        summary(sys.argv[2])
        raise SystemExit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        sys.argv.pop(1)
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--sets", nargs="*", default=[], choices=["official", "cohort", "odd", "all"])
    ap.add_argument("--cases", nargs="*", default=[])
    ap.add_argument("--modes", nargs="+", default=MODES, choices=MODES)
    ap.add_argument("--profiles", nargs="+", default=["max"], choices=["max", "demo_fast"])
    ap.add_argument("--variants", nargs="+", default=ALL_VARIANTS)
    ap.add_argument("--jobs", nargs="*", default=[])
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--slots", nargs="+", default=["8-11"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--budget", type=float, default=30.0)
    ap.add_argument("--margin", type=float, default=120.0)
    ap.add_argument("--options", default=None, help="JSON for solve_order(options=...)")
    venv = ROOT / ".venv313" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    ap.add_argument("--python", default=str(venv if venv.is_file() else sys.executable))
    ap.add_argument("--workdir", default=str(ROOT / "finals_core" / "results" / "work" / "r4valid"))
    ap.add_argument("--resume", action="store_true")
    main_run(ap.parse_args())
