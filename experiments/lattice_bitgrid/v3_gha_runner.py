"""BOLT v3 GitHub Actions runner (ubuntu-24.04, 3 pinned CPUs).

Usage (inside the unpacked payload, like bs_pair_runner.py):
    python -B -u v3_gha_runner.py <plan.json> <job_id> <out_dir>

Per job (plan job field `kind`):
  - "single": v3 only                       -> out/single.json   (+ out/trial/...)
  - "pair":   v3 vs the champion, 2 arms    -> out/pair.json     (+ out/v1/..., out/trial/...)
    `v1`    = champion (`baseline`: "trial" = trial.py variant `base_variant` as bs_pair_runner runs it, e.g.
              wp22_final_z; "finals" = finals_solve.py, i.e. Finals v2.6 per-case routing)
    `trial` = v3 (experiments/lattice_bitgrid/v3_wrapper.py)
    The arm order is `spec["order"]` (builder alternates it by job parity).
  pair.json has the exact shape bs_pair_runner writes (v1/trial dicts, dn, dp, saved_mm2, ...), so
  report_h2h_btc60.py / report_rg2.py / report_pairs.py read it unchanged.

Steps: ensure Rust toolchain -> `cargo build --release` once (seconds recorded, outside every solver budget) ->
pin 3 CPUs -> run the arm(s) -> grade each output independently (grade.py = unchanged checker.py +
safety.margin_audit(required=1.0001), plus the B/S orientation check).

Timeout rule (v3 arm): the process is killed at budget + GRACE_S; `timeout` is true when it had to be killed
or wall > budget + GRACE_S. `valid` needs rc == 0 and no timeout. `within_budget` records wall <= budget.
The champion arm keeps bs_pair_runner's own strict rule (wall <= budget).

Local dry runs (no GitHub, any OS): set V3_GHA_LOCAL=1 (skips the Linux/Actions check, payload hash check and
CPU pinning).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
for _cand in (HERE, HERE.parent / "wallpaper_router"):
    if (_cand / "bs_pair_runner.py").is_file() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

import bs_pair_runner as bpr  # noqa: E402

CHECKER_SHA256 = bpr.CHECKER_SHA256
GRACE_S = float(os.environ.get("V3_TO_GRACE_S", "2.0"))
LOCAL = os.environ.get("V3_GHA_LOCAL") == "1"
RUST_REL = Path("experiments") / "lattice_bitgrid" / "rust_core"
WRAPPER_REL = Path("experiments") / "lattice_bitgrid" / "v3_wrapper.py"
# Entry scripts a plan job may name in "v3_entry" (same CLI and summary line as v3_wrapper.py).
V3_ENTRIES = ("v3_wrapper.py", "v3_hybrid.py", "finals_v3.py")
BIN_NAME = "lattice_bitgrid"
V3_VARIANT = "v3_lattice_bitgrid"


# ---------------------------------------------------------------- toolchain / build
def find_cargo() -> str | None:
    found = shutil.which("cargo")
    if found:
        return found
    cand = Path.home() / ".cargo" / "bin" / ("cargo.exe" if os.name == "nt" else "cargo")
    return str(cand) if cand.is_file() else None


def ensure_rust() -> dict[str, Any]:
    """Return {cargo, version, installed}; installs rustup minimal stable when cargo is missing."""
    cargo = find_cargo()
    installed = False
    if cargo is None:
        if os.name == "nt":
            raise RuntimeError("cargo not found (rustup auto-install is Linux-only)")
        script = Path.cwd() / "_rustup-init.sh"
        subprocess.run(
            ["curl", "--proto", "=https", "--tlsv1.2", "-sSf", "https://sh.rustup.rs", "-o", str(script)],
            check=True, timeout=120,
        )
        subprocess.run(
            ["sh", str(script), "-y", "--profile", "minimal", "--default-toolchain", "stable"],
            check=True, timeout=600,
        )
        installed = True
        cargo = find_cargo()
        if cargo is None:
            raise RuntimeError("rustup install finished but cargo is still missing")
    cargo_bin = str(Path(cargo).parent)
    if cargo_bin not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = cargo_bin + os.pathsep + os.environ.get("PATH", "")
    ver = subprocess.run([cargo, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    return {"cargo": cargo, "version": ver, "installed": installed}


def build_rust(root: Path, out_dir: Path) -> dict[str, Any]:
    """`cargo build --release` in rust_core; log goes to out/cargo_build.log. Raises on failure."""
    tool = ensure_rust()
    crate = root / RUST_REL
    if not (crate / "Cargo.toml").is_file():
        raise RuntimeError(f"Missing Rust crate at {crate}")
    env = dict(os.environ)
    env["CARGO_INCREMENTAL"] = "0"
    t0 = time.monotonic()
    with (out_dir / "cargo_build.log").open("wb") as log_fh:
        proc = subprocess.run(
            [tool["cargo"], "build", "--release"], cwd=crate, env=env, stdout=log_fh,
            stderr=subprocess.STDOUT, timeout=1200,
        )
    build_s = time.monotonic() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"cargo build --release failed rc={proc.returncode} (see cargo_build.log)")
    exe = crate / "target" / "release" / (BIN_NAME + (".exe" if os.name == "nt" else ""))
    if not exe.is_file():
        raise RuntimeError(f"Built binary not found: {exe}")
    lock = crate / "Cargo.lock"
    return {
        "build_s": round(build_s, 3),
        "cargo_version": tool["version"],
        "rustup_installed": tool["installed"],
        "bin": str(exe),
        "bin_sha256": bpr.sha256_file(exe),
        "cargo_lock_sha256": bpr.sha256_file(lock) if lock.is_file() else None,
    }


def ensure_layout(root: Path) -> None:
    """Make the repo-relative paths the wrapper may use resolve inside the flat payload (symlinks, idempotent).

    <root>/frozen/{checker,solver}  ->  <root>/checker, <root>/solver, experiments/hybrid_v1/frozen
    """
    frozen = root / "frozen"
    links = {
        root / "checker": frozen / "checker",
        root / "solver": frozen / "solver",
        root / "experiments" / "hybrid_v1" / "frozen": frozen,
    }
    for link, target in links.items():
        if link.exists() or link.is_symlink() or not target.exists():
            continue
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(target, link, target_is_directory=True)
        except OSError:
            pass  # local Windows runs without symlink rights; the wrapper then uses its own lookup


# ---------------------------------------------------------------- helpers
def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if hasattr(os, "killpg"):
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (ProcessLookupError, OSError):
        pass


def parse_summary_line(text: str) -> dict[str, Any]:
    """Last stdout line that is a JSON object (the wrapper prints one summary line)."""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                doc = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(doc, dict):
                return doc
    return {}


def read_best_next_len(events_path: Path) -> float | None:
    if not events_path.is_file():
        return None
    out = None
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if '"event": "done"' in line or '"event":"done"' in line:
            try:
                out = json.loads(line).get("best_next_len")
            except json.JSONDecodeError:
                pass
    return out


def grade_solution(root: Path, inp: Path, inp_data: dict, sol_path: Path, work_dir: Path, mode: str,
                   tilt_deg: float) -> tuple[dict[str, Any], dict[str, Any]]:
    """Independent grading: grade.py (checker + margin_audit 1.0001) and the orientation check."""
    verdict: dict[str, Any] = {}
    ori: dict[str, Any] = {"ok": False, "mode": mode, "checked": 0, "violations": []}
    if not sol_path.is_file():
        return verdict, ori
    grade = subprocess.run(
        [sys.executable, "-B", str(root / "grade.py"), str(inp), str(sol_path)],
        cwd=root, capture_output=True, timeout=180,
    )
    (work_dir / "grade.log").write_bytes(grade.stdout + b"\n" + grade.stderr)
    if grade.returncode != 0:
        raise RuntimeError(f"Grader error: rc={grade.returncode}")
    verdict = json.loads(grade.stdout.decode("utf-8"))
    sol_data = json.loads(sol_path.read_text(encoding="utf-8-sig"))
    ori = bpr.check_orientation_compliance(inp_data, sol_data, mode, tilt_deg=tilt_deg)
    return verdict, ori


def make_arm_result(*, proc_rc: int, wall: float, timeout: bool, budget_s: int, grace_s: float | None,
                    verdict: dict, ori: dict, events_path: Path, extra: dict | None = None) -> dict[str, Any]:
    """Arm result in bs_pair_runner's shape. grace_s None = strict (wall <= budget), as bs_pair_runner."""
    limit = float(budget_s) + (grace_s or 0.0)
    ok = bool(
        verdict.get("valid") and verdict.get("margin_ok") and ori.get("ok")
        and not timeout and proc_rc == 0 and wall <= limit
    )
    res = {
        "best_next_len": read_best_next_len(events_path),
        "wall": round(float(wall), 4),
        "timeout": bool(timeout),
        "rc": int(proc_rc),
        "valid": ok,
        "orientation_ok": bool(ori.get("ok")),
        "orientation_check": ori,
        "n": int(verdict["n"]) if ok else 0,
        "u": float(verdict["utilization"]) if ok else 0.0,
        "min_gap_lb_mm": verdict.get("min_gap_lb_mm"),
        "verdict": verdict,
        "within_budget": bool(wall <= float(budget_s)),
    }
    if extra:
        res.update(extra)
    return res


# ---------------------------------------------------------------- arms
def run_v3_arm(*, root: Path, wrapper: Path, rust_bin: str | None, inp: Path, inp_data: dict, inp_sha: str,
               checker_path: Path, work_dir: Path, budget_s: int, seed: int, mode: str, wrapper_mode: str,
               tilt_deg: float, v3_env: dict | None = None) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    sol_path = work_dir / "solution.json"
    events_path = work_dir / "events.jsonl"
    stdout_path = work_dir / "stdout.log"
    cmd = [
        sys.executable, "-B", "-u", str(wrapper), str(inp), str(sol_path),
        "--budget", str(budget_s), "--seed", str(seed), "--mode", wrapper_mode,
        "--tilt", str(tilt_deg), "--events", str(events_path),
    ]
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{root}{os.pathsep}{existing}" if existing else str(root)
    env["V3_FROZEN_DIR"] = str(root / "frozen")
    if rust_bin:
        env["V3_RUST_BIN"] = rust_bin
    # ablation variant (plan job "v3_env"): only V3_* knobs of the Rust driver, never paths set above
    for k, v in (v3_env or {}).items():
        if str(k).startswith("V3_") and k not in ("V3_FROZEN_DIR", "V3_RUST_BIN"):
            env[str(k)] = str(v)
    with stdout_path.open("wb") as log_fh:
        start = time.monotonic()
        proc = subprocess.Popen(cmd, start_new_session=True, cwd=work_dir, env=env, stdout=log_fh,
                                stderr=subprocess.STDOUT)
        timeout = False
        try:
            proc.wait(timeout=float(budget_s) + GRACE_S)
        except subprocess.TimeoutExpired:
            timeout = True
        finally:
            _kill_tree(proc)
            proc.wait()
    wall = time.monotonic() - start

    if bpr.sha256_file(inp) != inp_sha:
        raise RuntimeError("Input drift detected after running v3")
    if bpr.sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker drift detected after running v3")
    summary = parse_summary_line(stdout_path.read_text(encoding="utf-8", errors="replace"))
    verdict, ori = grade_solution(root, inp, inp_data, sol_path, work_dir, mode, tilt_deg)
    # The wrapper's own claim is kept for diagnosis only; validity comes from the independent grader.
    return make_arm_result(
        proc_rc=proc.returncode, wall=wall, timeout=timeout, budget_s=budget_s, grace_s=GRACE_S,
        verdict=verdict, ori=ori, events_path=events_path,
        extra={"wrapper_summary": summary,
               "wrapper_claim_matches_grader": bool(
                   summary.get("valid") == bool(verdict.get("valid") and verdict.get("margin_ok")))
               if summary else None},
    )


def run_champion_trial_arm(*, root: Path, inp: Path, inp_data: dict, inp_sha: str, checker_path: Path,
                           work_dir: Path, budget_s: int, seed: int, variant: str, mode: str,
                           tilt_deg: float) -> dict[str, Any]:
    """Champion exactly as bs_pair_runner runs a variant (trial.py + BOLT_PER_VARIANT), same code path."""
    return bpr.run_one_variant(
        root=root, script=root / "trial.py", inp=inp, inp_data=inp_data, inp_sha=inp_sha,
        checker_path=checker_path, work_dir=work_dir, budget_s=budget_s, seed=seed, variant=variant,
        mode=mode, tilt_deg=tilt_deg,
    )


def run_champion_finals_arm(*, root: Path, inp: Path, inp_data: dict, inp_sha: str, checker_path: Path,
                            work_dir: Path, budget_s: int, seed: int, mode: str,
                            tilt_deg: float) -> dict[str, Any]:
    """Finals v2.6 router (finals_solve.py --mode auto|<mode>), graded like every other arm (strict budget)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    sol_path = work_dir / "solution.json"
    events_path = work_dir / "events.jsonl"
    stdout_path = work_dir / "stdout.log"
    cmd = [
        sys.executable, "-B", "-u", str(root / "finals_solve.py"), str(inp), str(sol_path),
        "--budget", str(budget_s), "--seed", str(seed), "--mode", "auto", "--tilt", str(tilt_deg),
        "--events", str(events_path),
    ]
    env = dict(os.environ)
    patched = str(root / "patched")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{patched}{os.pathsep}{existing}" if existing else patched
    with stdout_path.open("wb") as log_fh:
        start = time.monotonic()
        proc = subprocess.Popen(cmd, start_new_session=True, cwd=work_dir, env=env, stdout=log_fh,
                                stderr=subprocess.STDOUT)
        timeout = False
        try:
            proc.wait(timeout=max(0.001, float(budget_s) - (time.monotonic() - start)))
        except subprocess.TimeoutExpired:
            timeout = True
        finally:
            _kill_tree(proc)
            proc.wait()
    wall = time.monotonic() - start
    if bpr.sha256_file(inp) != inp_sha:
        raise RuntimeError("Input drift detected after running finals_solve")
    if bpr.sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker drift detected after running finals_solve")
    summary = parse_summary_line(stdout_path.read_text(encoding="utf-8", errors="replace"))
    verdict, ori = grade_solution(root, inp, inp_data, sol_path, work_dir, mode, tilt_deg)
    return make_arm_result(
        proc_rc=proc.returncode, wall=wall, timeout=timeout, budget_s=budget_s, grace_s=None,
        verdict=verdict, ori=ori, events_path=events_path,
        extra={"finals_variant": summary.get("variant")},
    )


# ---------------------------------------------------------------- job
def resolve_order(spec: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    """Arm order: spec["order"], else alternating by the job's index parity in the plan."""
    order = spec.get("order")
    if order:
        if sorted(order) != ["trial", "v1"]:
            raise RuntimeError(f"Bad order {order!r}")
        return list(order)
    idx = [j["job"] for j in plan["jobs"]].index(spec["job"])
    return ["v1", "trial"] if idx % 2 == 0 else ["trial", "v1"]


def check_mode_consistency(spec: dict[str, Any], inp_data: dict[str, Any]) -> None:
    """`--mode auto` resolves the input's own `rotation`; it must agree with the plan's mode."""
    rot = inp_data.get("rotation")
    if isinstance(rot, str) and rot.strip().upper() in ("Z", "B", "S") and rot.strip().upper() != spec["mode"]:
        raise RuntimeError(f"Plan mode {spec['mode']} != input rotation {rot} for {spec['case']}")


def copy_arm_files(work_dir: Path, dst: Path, names: tuple[str, ...]) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for fname in names:
        src = work_dir / fname
        if src.is_file():
            (dst / fname).write_bytes(src.read_bytes())


def run_job(root: Path, plan_path: Path, job_id: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    if LOCAL:
        payload_sha, checked_files = None, 0
    else:
        payload_sha, checked_files = bpr.verify_payload_hashes(root)
    checker_path = root / "frozen" / "checker" / "checker.py"
    if bpr.sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker SHA mismatch")

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["checker"] != CHECKER_SHA256:
        raise RuntimeError("Plan checker hash mismatch")
    spec = next((x for x in plan["jobs"] if x["job"] == job_id), None)
    if spec is None:
        raise RuntimeError(f"Job {job_id!r} not found in {plan_path}")
    kind = spec.get("kind", "single")
    if kind not in ("single", "pair"):
        raise RuntimeError(f"Unknown job kind {kind!r}")

    inp = root / "in" / f"{spec['case']}.json"
    if bpr.sha256_file(inp) != spec["sha256"]:
        raise RuntimeError(f"Input SHA mismatch for {spec['case']}")
    inp_data = json.loads(inp.read_text(encoding="utf-8-sig"))
    check_mode_consistency(spec, inp_data)

    ensure_layout(root)
    entry = str(spec.get("v3_entry") or WRAPPER_REL.name)
    if entry not in V3_ENTRIES:
        raise RuntimeError(f"v3_entry {entry!r} not allowed (allowed: {V3_ENTRIES})")
    wrapper = root / WRAPPER_REL.parent / entry
    if not wrapper.is_file():
        raise RuntimeError(f"Missing v3 wrapper: {wrapper}")

    # Build once per job, before pinning (uses every runner core; the build is outside every solver budget).
    build = build_rust(root, out_dir)
    print(f"[v3_gha_runner] cargo build --release ok in {build['build_s']}s ({build['cargo_version']})", flush=True)

    cores: list[int] = []
    if not LOCAL:
        cores = sorted(os.sched_getaffinity(0))[: int(plan["cpus"])]
        if len(cores) != 3:
            raise RuntimeError(f"Expected 3 CPUs, got {cores}")
        os.sched_setaffinity(0, cores)

    run_tmp = root / "_run_tmp" / job_id
    run_tmp.mkdir(parents=True, exist_ok=True)
    shard_path = root / "shard_plan.json"
    shard_plan = json.loads(shard_path.read_text(encoding="utf-8")) if shard_path.is_file() else {}

    mode = str(spec["mode"])
    tilt_deg = float(spec.get("tilt_deg", 0.0))
    budget_s = int(plan["budget"])
    seed = int(spec["seed"])
    base_variant = str(spec.get("base_variant", "wp22_final_z"))
    baseline = spec.get("baseline")  # "trial" | "finals" | None (single)
    order = resolve_order(spec, plan) if kind == "pair" else ["trial"]

    row: dict[str, Any] = {
        "job": job_id,
        "kind": kind,
        "mode": mode,
        "tilt_deg": tilt_deg,
        "base_variant": base_variant if kind == "pair" else None,
        "variant": str(spec.get("variant", V3_VARIANT)),
        "spec": spec,
        "budget": budget_s,
        "checker": CHECKER_SHA256,
        "freeze": shard_plan.get("manifest_sha256") or payload_sha,
        "shard_payload_sha": payload_sha,
        "verified_payload_files": checked_files,
        "plan_sha": bpr.sha256_file(plan_path),
        "cores": cores,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "repo": os.environ.get("GITHUB_REPOSITORY"),
        "cpu": bpr.read_cpu_model(),
        "ram": bpr.read_mem_total(),
        "build": {k: v for k, v in build.items() if k != "bin"},
        "order": order,
        "grace_s": GRACE_S,
    }
    print(f"[v3_gha_runner] job={job_id} kind={kind} mode={mode} case={spec['case']} seed={seed} order={order}",
          flush=True)

    for method in order:
        m_work = run_tmp / method
        if method == "trial":
            res = run_v3_arm(
                root=root, wrapper=wrapper, rust_bin=build["bin"], inp=inp, inp_data=inp_data,
                inp_sha=spec["sha256"], checker_path=checker_path, work_dir=m_work, budget_s=budget_s,
                seed=seed, mode=mode, wrapper_mode="auto", tilt_deg=tilt_deg, v3_env=spec.get("v3_env"),
            )
            label = str(spec.get("variant") or V3_VARIANT)
        elif baseline == "finals":
            res = run_champion_finals_arm(
                root=root, inp=inp, inp_data=inp_data, inp_sha=spec["sha256"], checker_path=checker_path,
                work_dir=m_work, budget_s=budget_s, seed=seed, mode=mode, tilt_deg=tilt_deg,
            )
            label = base_variant
        elif baseline == "trial":
            res = run_champion_trial_arm(
                root=root, inp=inp, inp_data=inp_data, inp_sha=spec["sha256"], checker_path=checker_path,
                work_dir=m_work, budget_s=budget_s, seed=seed, variant=base_variant, mode=mode,
                tilt_deg=tilt_deg,
            )
            label = base_variant
        else:
            raise RuntimeError(f"Pair job {job_id} has no valid baseline {baseline!r}")
        row[method] = res
        print(f"[v3_gha_runner]   {method}({label}): valid={res['valid']} ori_ok={res['orientation_ok']} "
              f"n={res['n']} u={res['u']:.6f} wall={res['wall']:.2f}s timeout={res['timeout']}", flush=True)
        copy_arm_files(m_work, out_dir / method, ("events.jsonl", "stdout.log", "grade.log", "solution.json"))

    if kind == "pair":
        base_res, tr_res = row["v1"], row["trial"]
        row["dn"] = int(tr_res["n"] - base_res["n"])
        if row["dn"] == 0 and base_res.get("best_next_len") is not None and tr_res.get("best_next_len") is not None:
            row["d_next_len_mm"] = round(float(tr_res["best_next_len"]) - float(base_res["best_next_len"]), 3)
        row["dp"] = round(100.0 * (tr_res["u"] - base_res["u"]), 6)
        row["saved_mm2"] = bpr.saved_mm2(inp_data, tr_res["u"] - base_res["u"])
        name = "pair.json"
        done = f"base={base_res['n']} v3={tr_res['n']} dn={row['dn']:+d} dp={row['dp']:+.4f}pp"
    else:
        name = "single.json"
        done = f"v3 n={row['trial']['n']} u={row['trial']['u']:.6f}"
    (out_dir / name).write_text(json.dumps(row, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    bpr.write_output_hashes(out_dir)
    print(f"[v3_gha_runner] DONE job={job_id}: {done}", flush=True)
    return row


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python v3_gha_runner.py <plan.json> <job_id> <out_dir>", file=sys.stderr)
        return 2
    if not LOCAL and (sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true"):
        raise RuntimeError("v3_gha_runner.py must run on GitHub Actions Linux runners (V3_GHA_LOCAL=1 for dry runs)")
    run_job(Path.cwd().resolve(), Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
