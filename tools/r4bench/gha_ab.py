"""R4 A/B benchmark of the `max` profile on GitHub Actions (10 geo-sweeps accounts x 20 concurrent jobs).

Generates an orchestrator config (tools/gha_orchestrator), seals code + inputs into per-run orphan branches
(pack.enc, AES-256-CBC, key only via a key FILE PATH), dispatches, watches, decrypts the results and merges them into
one JSONL that `tools/r4bench/ab.py summary FILE --base <arm>` reads.

    python tools/r4bench/gha_ab.py run --tag r4ab0 --out finals_core/results/r4_gha_ab0.jsonl \
        --arms "pypi={\"env\":{\"FINALS_SPYRROW_DIR\":\"pypi\"}}" "native={}" --seeds 0 1 --key-file <KEYFILE>
    python tools/r4bench/gha_ab.py plan  ...same args...   # prepare + dispatch --dry-run, nothing is pushed
    python tools/r4bench/gha_ab.py watch   --tag r4ab0 --key-file <KEYFILE>      # poll + collect until done
    python tools/r4bench/gha_ab.py collect --tag r4ab0 --out FILE --key-file <KEYFILE>   # merge rows into FILE
    python tools/r4bench/gha_ab.py status|cancel --tag r4ab0

Arms: name=JSON with optional "env", "options" (passed as --options), "limits" (--max-plies etc.), exactly like ab.py.
`--group cell` (default) puts all arms of one (case, mode, seed) cell into ONE job, run one after the other on the same
runner (same CPU model, order rotated per cell), so paired deltas are not confounded by Intel/AMD runner hardware.
`--group run` = one run per job (arms of a cell land on different runners; cpu_model is recorded in every row).

Security: the repos are PUBLIC. Only the generic workflow and pack.enc are pushed; the worker prints counters only.
The key file is never read here (only its path is handed to the orchestrator via MVP_ARTIFACT_KEY_FILE).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES10 = ["228", "232161", "282626", "44720", "54304", "9968", "IN51", "PPJ-QJM-002-100CT", "V3207-BLUE", "Z80252"]
MODES = ["one_way", "bundle_one_way", "free_180"]

OWNERS10 = ["lenamkhanhh", "KenGieth", "lenamkhanh070820072-cloud", "thegayaic-cpu", "user07080403-lab", "wibulord2k7",
            "khanhdz36667", "Nhan-cpp", "huypham1042007-alt", "KhangCloudOps"]
STATE_ROOT = ROOT / "finals_core" / "results" / "work" / "gha"
GIT_BIN = Path(r"C:\Program Files\Git\usr\bin")        # openssl.exe on Windows when it is not on PATH


def git_rev() -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "finals_core", "engine"],
                           capture_output=True, text=True).stdout.strip()
    return r.stdout.strip() + ("+dirty" if dirty else "")


def parse_arms(specs: list[str]) -> dict[str, dict]:
    arms = {}
    for a in specs:
        name, _, spec = a.partition("=")
        arms[name] = json.loads(spec) if spec else {}
    return arms


def build_jobs(arms: dict[str, dict], cases, modes, seeds, group: str, args) -> list[dict]:
    """Each job: {batch_id, params{runs, budget, workers, profile, git}, inputs}."""
    cells = [(s, c, m) for s in seeds for c in cases for m in modes]
    jobs: list[dict] = []
    names = list(arms)

    def mk(arm: str, c: str, m: str, s: int) -> dict:
        a = arms[arm]
        return {"arm": arm, "case": c, "mode": m, "seed": s, "env": a.get("env") or {},
                "options": a.get("options") or {}, "limits": a.get("limits") or {}}

    def wants(n: str, m: str) -> bool:                       # an arm may name its own modes ("modes": [...])
        return m in (arms[n].get("modes") or modes)

    if group == "cell":
        for i, (s, c, m) in enumerate(cells):
            rot = i % len(names)                                  # rotate the arm order so order effects cancel
            order = [n for n in names[rot:] + names[:rot] if wants(n, m)]
            if order:
                jobs.append({"cases": [c], "runs": [mk(n, c, m, s) for n in order]})
    else:
        for (s, c, m) in cells:
            for n in names:
                if wants(n, m):
                    jobs.append({"cases": [c], "runs": [mk(n, c, m, s)]})
    out = []
    for i, j in enumerate(jobs):
        out.append({"batch_id": f"j{i:03d}", "runs_per_job": len(j["runs"]), "solver_budget_s": int(args.budget + args.pad),
                    "estimated_s": len(j["runs"]) * (args.budget + args.pad), "inputs": [f"{c}.json" for c in j["cases"]],
                    "params": {"runs": j["runs"], "budget": args.budget, "workers": args.workers,
                               "profile": args.profile, "git": args.git, "margin": args.margin}})
    return out


def stage_payload(stage: Path) -> None:
    """Copy exactly what the runner needs: finals_core (no results/tests), engine wheels, worker. No data, no keys."""
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(ROOT / "finals_core", stage / "finals_core",
                    ignore=shutil.ignore_patterns("results", "tests", "__pycache__", "*.pyc", "*.md"))
    shutil.copytree(ROOT / "engine" / "wheels", stage / "engine" / "wheels")
    shutil.copy2(ROOT / "tools" / "r4bench" / "gha_worker.py", stage / "gha_worker.py")


def write_config(args, state: Path, jobs: list[dict]) -> Path:
    stage = state / "stage"
    stage_payload(stage)
    pins = [ln.strip() for ln in (ROOT / "requirements.lock.txt").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]
    repos = [{"owner": o, "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}}
             for o in args.owners]
    solver = int(args.budget + args.pad)
    max_runs = max(j["runs_per_job"] for j in jobs)
    overhead = int(args.overhead)
    cfg = {
        "run_tag": args.tag, "branch_prefix": "codex/", "state_dir": str(state / "orch"),
        "artifact_prefix": "multi-", "artifact_retention_days": 3,
        "command": "python -u gha_worker.py ${{ matrix.batch }}",
        "compute": {"cpus": args.workers, "solver_budget_s": solver, "runs_per_job": max_runs,
                    "overhead_minutes": overhead, "workflow_timeout_minutes": math.ceil(max_runs * solver / 60) + overhead,
                    "runs_on": "ubuntu-24.04", "python_version": "3.12", "pip_packages": pins},
        # --secret-name: the Actions secret the runner decrypts with (MVP_ARTIFACT_KEY = the team's 10 repos; a repo we
        # administer may carry our own, e.g. R4_ARTIFACT_KEY, matching --key-file). The local key never leaves the file.
        "encryption": {"secret_name": args.secret_name, "key_env": args.secret_name,
                       "key_file_env": "MVP_ARTIFACT_KEY_FILE",
                       "auto_discover_git_key": args.secret_name == "MVP_ARTIFACT_KEY",
                       "cipher": "aes-256-cbc", "pbkdf2_iter": 200000},
        "repos": repos,
        "input_dir": str(ROOT / "finals_data"), "input_target_prefix": "finals_data",
        "payload_files": [{"source": str(stage / "finals_core"), "target": "finals_core"},
                          {"source": str(stage / "engine" / "wheels"), "target": "engine/wheels"},
                          {"source": str(stage / "gha_worker.py"), "target": "gha_worker.py"}],
        "jobs": jobs,
    }
    p = state / "config.json"
    p.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    return p


def orch(args, cfg: Path | None, sub: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if GIT_BIN.is_dir() and not shutil.which("openssl"):
        env["PATH"] = str(GIT_BIN) + os.pathsep + env["PATH"]
    if getattr(args, "key_file", None):
        env["MVP_ARTIFACT_KEY_FILE"] = str(Path(args.key_file).resolve())
    cmd = [sys.executable, "-B", "-m", "tools.gha_orchestrator", sub[0], "--config", str(cfg), *sub[1:]]
    return subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=capture, text=True)


def cfg_path(args) -> Path:
    return STATE_ROOT / args.tag / "config.json"


def cmd_plan(args, dispatch: bool) -> int:
    args.git = git_rev()
    arms = (json.loads(Path(args.arms_file).read_text(encoding="utf-8-sig")) if args.arms_file
            else parse_arms(args.arms or ["base={}"]))
    jobs = build_jobs(arms, args.cases, args.modes, args.seeds, args.group, args)
    state = STATE_ROOT / args.tag
    state.mkdir(parents=True, exist_ok=True)
    cfg = write_config(args, state, jobs)
    n_runs = sum(j["runs_per_job"] for j in jobs)
    print(f"tag={args.tag} git={args.git} arms={list(arms)} jobs={len(jobs)} runs={n_runs} group={args.group} "
          f"timeout={math.ceil(max(j['runs_per_job'] for j in jobs) * (args.budget + args.pad) / 60) + args.overhead} min")
    if len(jobs) > 20 * len(args.owners):
        print(f"WARNING: {len(jobs)} jobs > {20 * len(args.owners)} concurrent slots: later jobs queue in each matrix")
    for sub in (["prepare"], ["dispatch", "--dry-run"] if not dispatch else ["dispatch"]):
        r = orch(args, cfg, sub)
        if r.returncode != 0:
            return r.returncode
    if dispatch:
        print("dispatched. Next: gha_ab.py watch --tag", args.tag, "--key-file <KEYFILE>; then collect")
    return 0


def merge(args) -> int:
    """Collect batches/*/rows.jsonl into --out (dedupe by arm,case,mode,seed; later rows win)."""
    state = STATE_ROOT / args.tag / "orch" / args.tag / "batches"
    rows: dict[tuple, dict] = {}
    out = Path(args.out)
    if out.is_file():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                rows[(r["arm"], r["case"], r["mode"], r["seed"])] = r
    n_new = 0
    for bd in sorted(state.glob("*")):
        rp, done = bd / "rows.jsonl", bd / "done.json"
        if not rp.is_file() or not done.is_file():
            continue
        meta = json.loads(done.read_text(encoding="utf-8"))
        for ln in rp.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                r.update(owner=meta.get("owner"), run_id=meta.get("run_id"), tag=args.tag)
                n_new += (r["arm"], r["case"], r["mode"], r["seed"]) not in rows
                rows[(r["arm"], r["case"], r["mode"], r["seed"])] = r
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows.values()), encoding="utf-8")
    plan = json.loads((STATE_ROOT / args.tag / "orch" / args.tag / "plan.json").read_text(encoding="utf-8"))
    want = sum(len(j["params"]["runs"]) for j in plan["jobs"].values())
    bad = [r for r in rows.values() if r.get("tag") == args.tag and not (r.get("strict_ok") and r.get("official_ok"))]
    print(f"merged {n_new} new rows into {out} ({len(rows)} total); this tag expects {want} runs; invalid={len(bad)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "launch", "run", "watch", "collect", "status", "cancel", "doctor"])
    ap.add_argument("--tag", required=True, help="unique run tag (orphan branch codex/<tag> on every repo)")
    ap.add_argument("--out", default=None, help="merged JSONL (ab.py summary format)")
    ap.add_argument("--arms", nargs="+", default=None, help='name=JSON (PowerShell 5.1 eats the inner quotes: use --arms-file)')
    ap.add_argument("--arms-file", default=None, help='JSON file {"name": {"env":{}, "options":{}, "limits":{}}, ...}')
    ap.add_argument("--cases", nargs="+", default=CASES10)
    ap.add_argument("--modes", nargs="+", default=MODES)
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    ap.add_argument("--group", choices=["cell", "run"], default="cell")
    ap.add_argument("--budget", type=float, default=240.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--profile", default="max")
    ap.add_argument("--pad", type=float, default=90.0, help="seconds per run on top of --budget for the workflow timeout")
    ap.add_argument("--margin", type=float, default=150.0, help="worker kills a pipeline at budget+margin")
    ap.add_argument("--overhead", type=int, default=15, help="workflow timeout overhead, minutes")
    ap.add_argument("--owners", nargs="+", default=OWNERS10)
    ap.add_argument("--secret-name", default="MVP_ARTIFACT_KEY", help="Actions secret holding the --key-file value")
    ap.add_argument("--key-file", default=os.environ.get("MVP_ARTIFACT_KEY_FILE"))
    ap.add_argument("--interval", type=float, default=30.0)
    args = ap.parse_args()
    if args.cmd in ("plan", "launch", "run") and args.owners and "SkyHappyyy" in args.owners:
        print("SkyHappyyy is excluded (queued forever on 26/12)")
        return 2
    cfg = cfg_path(args)
    if args.cmd == "plan":
        return cmd_plan(args, dispatch=False)
    if args.cmd in ("launch", "run"):
        if not args.key_file:
            print("need --key-file (path of the MVP_ARTIFACT_KEY file; its content is never read here)")
            return 2
        rc = cmd_plan(args, dispatch=True)
        if rc or args.cmd == "launch":
            return rc
    if args.cmd in ("run", "watch"):
        r = orch(args, cfg, ["watch", "--interval", str(args.interval)])
        if args.out:
            merge(args)
        return r.returncode
    if args.cmd == "collect":
        r = orch(args, cfg, ["collect"])
        return merge(args) if args.out else r.returncode
    return orch(args, cfg, [args.cmd]).returncode


if __name__ == "__main__":
    sys.exit(main())
