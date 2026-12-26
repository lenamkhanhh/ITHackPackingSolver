"""Offline tests for the v3 GHA config builder and runner (no GitHub, no cargo, no solver)."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
GHA = HERE / "gha"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))

import build_v3_gha_config as B  # noqa: E402
import v3_gha_runner as R  # noqa: E402
from tools.gha_orchestrator.config import load_config  # noqa: E402

EXPECTED = {
    "dev30_v3": (30, "single"),
    "dev30_v3_h2h": (30, "pair"),
    "btc60_v3_h2h": (120, "pair"),
    "rg2_v3_h2h": (93, "pair"),
}
COMMITTED = ["dev30_v3", "dev30_v3_h2h"]
WRAPPER_TARGET = "experiments/lattice_bitgrid/v3_wrapper.py"


@pytest.fixture(scope="module", params=sorted(EXPECTED))
def suite(request):
    name = request.param
    plan, cfg = B.build_suite(name)
    return name, plan, cfg


def test_counts_ids_budget_cpus(suite):
    name, plan, cfg = suite
    n, kind = EXPECTED[name]
    jobs = plan["jobs"]
    assert len(jobs) == n and len(cfg["jobs"]) == n
    assert len({j["job"] for j in jobs}) == n
    assert {j["kind"] for j in jobs} == {kind}
    assert plan["budget"] == 300 and plan["cpus"] == 3
    assert cfg["compute"]["solver_budget_s"] == 300 and cfg["compute"]["cpus"] == 3
    assert cfg["compute"]["runs_per_job"] == (2 if kind == "pair" else 1)
    assert all(j["solver_budget_s"] == 300 for j in cfg["jobs"])
    assert [j["batch_id"] for j in cfg["jobs"]] == [j["job"] for j in jobs]


def test_pair_order_alternates(suite):
    name, plan, _ = suite
    if EXPECTED[name][1] != "pair":
        pytest.skip("single suite")
    firsts = [j["order"][0] for j in plan["jobs"]]
    assert set(firsts) == {"v1", "trial"}
    assert abs(firsts.count("v1") - firsts.count("trial")) <= 2


def test_accounts_caps(suite):
    name, plan, cfg = suite
    owners = [r["owner"] for r in cfg["repos"]]
    assert not set(owners) & B.FORBIDDEN_ACCOUNTS
    assert owners[:6] == B.CORE_ACCOUNTS
    slots = sum(r["max_parallel"] for r in cfg["repos"])
    assert len(plan["jobs"]) <= slots
    assert all(r["max_parallel"] <= 20 for r in cfg["repos"])
    assert len(cfg["repos"]) == 6  # <= 120 jobs: core accounts only


def test_ramp_accounts_only_for_121_to_142():
    assert [r["owner"] for r in B.pick_accounts(120)] == B.CORE_ACCOUNTS
    r = B.pick_accounts(121)
    assert [x["owner"] for x in r[6:]] == ["khanhdz36667", "Nhan-cpp"]
    assert sum(x["max_parallel"] for x in r) == 142
    assert len(B.pick_accounts(142)) == 8
    with pytest.raises(SystemExit):
        B.pick_accounts(143)


def test_inputs_exist_sha_and_no_val_locked(suite):
    name, plan, cfg = suite
    base = (GHA / cfg["input_dir"]).resolve()
    assert "val" not in base.parts and "locked" not in base.parts
    for j in plan["jobs"]:
        f = base / f"{j['case']}.json"
        assert f.is_file(), f
        assert B.bc.sha256_file(f) == j["sha256"]
    blob = json.dumps(cfg) + json.dumps(plan)
    assert "data/val" not in blob and "data/locked" not in blob and "/locked" not in blob


def test_payload_sources_exist(suite):
    _, _, cfg = suite
    missing = []
    for e in cfg["payload_files"]:
        if e["target"] == WRAPPER_TARGET:
            continue  # written by the wrapper task; checked in test_wrapper_present
        if not (GHA / e["source"]).resolve().exists() and e["source"] != f"plan_{suite[0]}.json":
            missing.append(e["source"])
    assert not missing
    targets = [e["target"] for e in cfg["payload_files"]]
    assert len(targets) == len(set(targets))
    for need in ("v3_gha_runner.py", "frozen", "grade.py", "bs_pair_runner.py", "plan.json", WRAPPER_TARGET,
                 "experiments/lattice_bitgrid/rust_core/Cargo.toml",
                 "experiments/lattice_bitgrid/rust_core/Cargo.lock",
                 "experiments/lattice_bitgrid/rust_core/src"):
        assert need in targets
    if EXPECTED[suite[0]][1] == "pair":
        for need in ("trial.py", "finals_solve.py", "trial_wallpaper.py", "wallpaper_lib.py",
                     "build_spyrrow_bigjump.sh", "patch_spyrrow.py"):
            assert need in targets
    assert not any("target/" in e["source"].replace("\\", "/") for e in cfg["payload_files"])


def test_wrapper_present():
    if not (HERE / "v3_wrapper.py").is_file():
        pytest.skip("v3_wrapper.py is not merged yet; regenerate and rerun before firing a wave")


def test_encryption_block_matches_existing_builders(suite):
    _, _, cfg = suite
    assert cfg["encryption"] == B.wp21.encryption_block()
    assert cfg["encryption"] == {
        "secret_name": "MVP_ARTIFACT_KEY", "key_env": "MVP_ARTIFACT_KEY", "key_file_env": "MVP_ARTIFACT_KEY_FILE",
        "auto_discover_git_key": True, "cipher": "aes-256-cbc", "pbkdf2_iter": 200000,
    }
    assert "MVP_ARTIFACT_KEY" in json.dumps(cfg)  # name only, never a value
    assert cfg["compute"]["runs_on"] == "ubuntu-24.04"


def test_command_shape(suite):
    name, _, cfg = suite
    cmd = cfg["command"]
    assert "v3_gha_runner.py plan.json ${{ matrix.batch }} out" in cmd
    assert ("build_spyrrow_bigjump.sh" in cmd) == (EXPECTED[name][1] == "pair")


@pytest.mark.parametrize("name", COMMITTED)
def test_committed_files_load_in_orchestrator_and_match_builder(name):
    cfg_path, plan_path = GHA / f"config_{name}.json", GHA / f"plan_{name}.json"
    assert cfg_path.is_file() and plan_path.is_file()
    loaded = load_config(cfg_path)  # strict schema + timeout validation, offline
    committed_plan = json.loads(plan_path.read_text("utf-8"))
    # ablation / hybrid waves record their build options in the plan
    plan, cfg = B.build_suite(name, variants=committed_plan.get("variants"), v3_entry=committed_plan.get("v3_entry"),
                              v3_env=committed_plan.get("v3_env"))
    assert committed_plan == plan
    committed = json.loads(cfg_path.read_text("utf-8"))
    assert committed["jobs"] == cfg["jobs"] and committed["repos"] == cfg["repos"]
    assert loaded.compute.resolved_timeout_minutes(loaded.max_job_sequential_budget_s()) >= \
        (11 if EXPECTED[name][1] == "pair" else 5)


def test_btc60_is_dev30_plus_unseen_times_two_seeds():
    plan, _ = B.build_suite("btc60_v3_h2h")
    cases = {j["case"] for j in plan["jobs"]}
    assert len(cases) == 60
    assert sum(1 for j in plan["jobs"] if j["in_dev30"]) == 60  # 30 dev30 cases x 2 seeds
    assert {j["seed"] for j in plan["jobs"]} == {42, 662607}


def test_rg2_per_case_mode_and_finals_baseline():
    plan, _ = B.build_suite("rg2_v3_h2h")
    assert {j["mode"] for j in plan["jobs"]} == {"Z", "B", "S"}
    assert {j["baseline"] for j in plan["jobs"]} == {"finals"}
    assert all(j["case"].endswith("rot" + j["mode"]) for j in plan["jobs"])


def test_thanh10_uses_the_protocol_list():
    # sync/PROTOCOL.md section 4: 10 RealGarment-100 cases, 4 Z / 3 B / 3 S
    assert len(B.THANH10_CASES) == 10 and len(set(B.THANH10_CASES)) == 10
    jobs, input_dir, _ = B.build_suite_jobs("thanh10_v3", None, 300)
    assert len(jobs) == 10
    assert input_dir.endswith("RealGarment-100")
    modes = sorted(j["case"][-1] for j in jobs)
    assert modes == sorted("ZZZZBBBSSS")


# ------------------------------------------------------------------ real wrapper inside the flat GHA payload
PROBE_GRADERS = '''
import sys
sys.path.insert(0, sys.argv[1])
import v3_wrapper as w
g = w.load_graders()
print(",".join(sorted(g)))
print(w.find_bs_pair_runner())
'''

TINY_CASE = {"L": 400, "W": 200, "pieces": [
    {"id": "r1", "quantity": 1, "vertices": [[0, 0], [80, 0], [80, 40], [0, 40]]},
    {"id": "r2", "quantity": 1, "vertices": [[0, 0], [50, 0], [50, 60], [0, 60]]},
    {"id": "c", "quantity": 1, "radius": 20}]}


def _stage_payload(tmp_path: Path) -> Path:
    """The payload layout build_v3_gha_config.v3_payload ships: graders under frozen/, bs_pair_runner.py at
    the root, the wrapper mirrored under experiments/lattice_bitgrid/ (no experiments/wallpaper_router/)."""
    root = tmp_path / "payload"
    frozen = REPO / "experiments" / "hybrid_v1" / "frozen"
    for sub, name in (("checker", "checker.py"), ("solver", "safety.py")):
        (root / "frozen" / sub).mkdir(parents=True)
        shutil.copy(frozen / sub / name, root / "frozen" / sub / name)
    shutil.copy(REPO / "experiments" / "wallpaper_router" / "bs_pair_runner.py", root / "bs_pair_runner.py")
    wr = root / "experiments" / "lattice_bitgrid"
    wr.mkdir(parents=True)
    shutil.copy(HERE / "v3_wrapper.py", wr / "v3_wrapper.py")
    return root


def _payload_env(root: Path) -> dict:
    import os
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "V3_RUST_BIN", "BOLT_ORIENTATION_MODE")}
    env["PYTHONPATH"] = str(root)
    env["V3_FROZEN_DIR"] = str(root / "frozen")
    return env


def test_wrapper_loads_graders_from_flat_payload(tmp_path):
    """Regression for GHA seq 1 (30/30 rc=1): load_graders looked only at experiments/wallpaper_router/."""
    import subprocess
    root = _stage_payload(tmp_path)
    probe = tmp_path / "probe_graders.py"
    probe.write_text(PROBE_GRADERS, encoding="utf-8")
    p = subprocess.run([sys.executable, str(probe), str(root / "experiments" / "lattice_bitgrid")], cwd=str(tmp_path),
                       env=_payload_env(root), capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-2000:]
    lines = p.stdout.strip().splitlines()
    assert lines[0] == "check,load_json_text,margin_audit,orientation"
    assert Path(lines[1]).resolve() == (root / "bs_pair_runner.py").resolve()


def test_wrapper_end_to_end_in_flat_payload(tmp_path):
    """The real wrapper + the real release binary (via V3_RUST_BIN), run from the staged payload."""
    import subprocess
    name = "lattice_bitgrid.exe" if sys.platform.startswith("win") else "lattice_bitgrid"
    exe = HERE / "rust_core" / "target" / "release" / name
    if not exe.is_file():
        pytest.skip("release binary not built")
    root = _stage_payload(tmp_path)
    inp = tmp_path / "tiny.json"
    inp.write_text(json.dumps(TINY_CASE), encoding="utf-8")
    out = tmp_path / "out.json"
    env = _payload_env(root)
    env["V3_RUST_BIN"] = str(exe)
    p = subprocess.run([sys.executable, str(root / WRAPPER_TARGET), str(inp), str(out), "--budget", "8", "--seed", "1",
                        "--mode", "auto"], cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, (p.stdout + p.stderr)[-2000:]
    s = json.loads(p.stdout.strip().splitlines()[-1])
    assert s["valid"] and s["margin_ok"] and s["ori_ok"] and s["n"] >= 1, s


# ------------------------------------------------------------------ runner (fake wrapper, no cargo)
FAKE_WRAPPER = '''
import json, os, sys, time
a = sys.argv[1:]
inp, out = a[0], a[1]
opt = dict(zip(a[2::2], a[3::2]))
if opt.get("--seed") == "999":
    time.sleep(30)
json.dump({"placements": []}, open(out, "w"))
print("noise")
print(json.dumps({"valid": True, "margin_ok": True, "ori_ok": True, "n": 0, "ub": 1, "utilization": 0.0,
                  "min_gap_lb_mm": None, "elapsed_s": 0.1, "mode_arg": opt.get("--mode"),
                  "v3_strategies": os.environ.get("V3_STRATEGIES"), "v3_rust_bin": os.environ.get("V3_RUST_BIN")}))
'''
FAKE_FINALS = FAKE_WRAPPER  # same CLI shape


@pytest.fixture()
def fake_root(tmp_path, monkeypatch):
    root = tmp_path / "root"
    frozen = REPO / "experiments" / "hybrid_v1" / "frozen"
    for sub, name in (("checker", "checker.py"), ("solver", "safety.py")):
        (root / "frozen" / sub).mkdir(parents=True)
        shutil.copy(frozen / sub / name, root / "frozen" / sub / name)
    shutil.copy(REPO / "experiments" / "bolt_z300" / "grade.py", root / "grade.py")
    plan = json.loads((GHA / "plan_dev30_v3.json").read_text("utf-8"))
    spec = plan["jobs"][0]
    (root / "in").mkdir()
    shutil.copy(REPO / "bench" / "data" / "dev" / f"{spec['case']}.json", root / "in" / f"{spec['case']}.json")
    wr = root / R.WRAPPER_REL
    wr.parent.mkdir(parents=True)
    wr.write_text(FAKE_WRAPPER, encoding="utf-8")
    (root / "finals_solve.py").write_text(FAKE_FINALS, encoding="utf-8")
    monkeypatch.setattr(R, "LOCAL", True)
    monkeypatch.setattr(R, "build_rust", lambda r, o: {
        "build_s": 1.5, "cargo_version": "cargo test", "rustup_installed": False, "bin": "fake-bin",
        "bin_sha256": "0" * 64, "cargo_lock_sha256": None})
    return root, plan, spec


def _write_plan(root: Path, plan: dict, spec: dict, **over) -> Path:
    s = {**spec, **over}
    p = {**plan, "jobs": [s]}
    path = root / "plan.json"
    path.write_text(json.dumps(p), encoding="utf-8")
    return path


def test_runner_single_job_row(fake_root, tmp_path):
    root, plan, spec = fake_root
    path = _write_plan(root, plan, spec)
    out = tmp_path / "out"
    row = R.run_job(root, path, spec["job"], out)
    assert (out / "single.json").is_file() and not (out / "pair.json").exists()
    assert (out / "trial" / "solution.json").is_file() and (out / "output_hashes.json").is_file()
    t = row["trial"]
    assert t["valid"] is True and t["timeout"] is False and t["n"] == 0 and t["rc"] == 0
    assert t["wrapper_summary"]["mode_arg"] == "auto" and t["wrapper_claim_matches_grader"] is True
    assert t["within_budget"] is True and row["build"]["build_s"] == 1.5
    saved = json.loads((out / "single.json").read_text("utf-8"))
    assert {"job", "mode", "tilt_deg", "spec", "budget", "checker", "trial", "build"} <= set(saved)


def test_runner_passes_variant_env_to_wrapper(fake_root, tmp_path):
    root, plan, spec = fake_root
    path = _write_plan(root, plan, spec, variant="v3s:stack_fill+grid_fill",
                       v3_env={"V3_STRATEGIES": "stack_fill,grid_fill", "V3_RUST_BIN": "evil", "PATH": "x"})
    row = R.run_job(root, path, spec["job"], tmp_path / "out")
    ws = row["trial"]["wrapper_summary"]
    assert ws["v3_strategies"] == "stack_fill,grid_fill"
    assert ws["v3_rust_bin"] == "fake-bin"  # paths set by the runner are never overridden by a variant
    assert row["variant"] == "v3s:stack_fill+grid_fill"


def test_variant_env_names():
    assert B.variant_env(B.V3_VARIANT) == {}
    assert B.variant_env("v3s:stack_fill+lattice_fill") == {"V3_STRATEGIES": "stack_fill,lattice_fill"}
    for bad in ("nope", "v3s:", "v3s:a;b", "v3s:a b"):
        with pytest.raises(SystemExit):
            B.variant_env(bad)


def test_dev30_variants_multiply_jobs_and_keep_default_ids():
    plan, cfg = B.build_suite("dev30_v3", run_tag="t", variants=[B.V3_VARIANT, "v3s:stack_fill+grid_fill"])
    jobs = plan["jobs"]
    assert len(jobs) == 60 and len({j["job"] for j in jobs}) == 60
    base = [j for j in jobs if j["variant"] == B.V3_VARIANT]
    other = [j for j in jobs if j["variant"] != B.V3_VARIANT]
    assert len(base) == len(other) == 30
    assert all(j["job"].startswith("v3__") and "v3_env" not in j for j in base)
    assert all(j["job"].startswith("v3x1__") and j["v3_env"] == {"V3_STRATEGIES": "stack_fill,grid_fill"}
               for j in other)
    assert plan["variants"] == [B.V3_VARIANT, "v3s:stack_fill+grid_fill"]
    assert [j["params"]["variant"] for j in cfg["jobs"]].count("v3s:stack_fill+grid_fill") == 30
    with pytest.raises(SystemExit):
        B.build_suite("dev30_v3_h2h", run_tag="t", variants=[B.V3_VARIANT, "v3s:a+b"])


def test_payload_ships_only_the_entry_scripts():
    plan, cfg = B.build_suite("dev30_v3", run_tag="t")
    py = sorted(f["target"] for f in cfg["payload_files"] if f["target"].startswith("experiments/lattice_bitgrid/")
                and f["target"].endswith(".py"))
    assert py == ["experiments/lattice_bitgrid/finals_v3.py", "experiments/lattice_bitgrid/v3_hybrid.py", "experiments/lattice_bitgrid/v3_wrapper.py"]


def test_hybrid_entry_only_for_pair_suites_and_env_keys_checked():
    plan, cfg = B.build_suite("dev30_v3_h2h", run_tag="t", v3_entry="v3_hybrid.py",
                              v3_env={"V3_STRATEGIES": "stack_fill,lattice_fill,grid_fill"})
    assert all(j["v3_entry"] == "v3_hybrid.py" for j in plan["jobs"])
    assert all(j["v3_env"] == {"V3_STRATEGIES": "stack_fill,lattice_fill,grid_fill"} for j in plan["jobs"])
    assert plan["v3_entry"] == "v3_hybrid.py"
    targets = {f["target"] for f in cfg["payload_files"]}
    assert {"tile_v2.py", "wallpaper_lib.py", "experiments/lattice_bitgrid/v3_hybrid.py"} <= targets
    with pytest.raises(SystemExit):
        B.build_suite("dev30_v3_h2h", run_tag="t", v3_env={"PATH": "x"})


def test_hybrid_singles_ship_spyrrow_and_btc60_variants():
    plan, cfg = B.build_suite("btc60_v3", run_tag="t", v3_entry="v3_hybrid.py", variants=["hy_base", "hy_bold1"])
    jobs = plan["jobs"]
    assert len(jobs) == 120 and len({j["job"] for j in jobs}) == 120
    assert all(j["kind"] == "single" and j["v3_entry"] == "v3_hybrid.py" for j in jobs)
    assert {j["variant"] for j in jobs} == {"hy_base", "hy_bold1"}
    assert all(j.get("v3_env", {}) == {"V3_HY_SQUEEZE": "bold1"} for j in jobs if j["variant"] == "hy_bold1")
    assert "build_spyrrow_bigjump.sh" in cfg["command"]
    targets = {f["target"] for f in cfg["payload_files"]}
    assert {"tile_v2.py", "wallpaper_lib.py", "slp_compact.py"} <= targets
    plain, pcfg = B.build_suite("dev30_v3", run_tag="t")
    assert "build_spyrrow_bigjump.sh" not in pcfg["command"]


def test_runner_runs_the_named_entry(fake_root, tmp_path):
    root, plan, spec = fake_root
    hy = root / "experiments" / "lattice_bitgrid" / "v3_hybrid.py"
    hy.write_text(FAKE_WRAPPER.replace('"mode_arg"', '"entry": "hybrid", "mode_arg"'), encoding="utf-8")
    path = _write_plan(root, plan, spec, v3_entry="v3_hybrid.py")
    row = R.run_job(root, path, spec["job"], tmp_path / "out")
    assert row["trial"]["wrapper_summary"]["entry"] == "hybrid"
    bad = _write_plan(root, plan, spec, v3_entry="../../evil.py")
    with pytest.raises(RuntimeError):
        R.run_job(root, bad, spec["job"], tmp_path / "out2")


def test_runner_pair_job_row_shape_and_order(fake_root, tmp_path):
    root, plan, spec = fake_root
    path = _write_plan(root, plan, spec, kind="pair", baseline="finals", base_variant="finals_v2.6",
                       order=["trial", "v1"])
    out = tmp_path / "out"
    row = R.run_job(root, path, spec["job"], out)
    assert row["order"] == ["trial", "v1"]
    pair = json.loads((out / "pair.json").read_text("utf-8"))
    for k in ("v1", "trial", "dn", "dp", "saved_mm2", "spec", "budget", "mode", "base_variant", "variant"):
        assert k in pair
    for arm in ("v1", "trial"):
        for k in ("wall", "timeout", "rc", "valid", "orientation_ok", "n", "u", "min_gap_lb_mm", "verdict"):
            assert k in pair[arm]
    assert pair["dn"] == 0 and pair["v1"]["valid"] and (out / "v1" / "solution.json").is_file()


def test_runner_timeout_kills_and_marks_to(fake_root, tmp_path, monkeypatch):
    root, plan, spec = fake_root
    monkeypatch.setattr(R, "GRACE_S", 0.5)
    path = _write_plan(root, plan, spec, seed=999)
    path.write_text(json.dumps({**plan, "budget": 1, "jobs": [{**spec, "seed": 999}]}), encoding="utf-8")
    row = R.run_job(root, path, spec["job"], tmp_path / "out")
    t = row["trial"]
    assert t["timeout"] is True and t["valid"] is False and t["n"] == 0
    assert t["wall"] < 5


def test_arm_result_grace_rules():
    ok_verdict = {"valid": True, "margin_ok": True, "n": 7, "utilization": 0.8, "min_gap_lb_mm": 1.006}
    ori = {"ok": True}
    kw = dict(proc_rc=0, budget_s=300, verdict=ok_verdict, ori=ori, events_path=Path("none.jsonl"))
    r = R.make_arm_result(wall=301.0, timeout=False, grace_s=2.0, **kw)  # inside grace: valid, flagged
    assert r["valid"] and not r["within_budget"] and r["n"] == 7
    assert not R.make_arm_result(wall=302.5, timeout=False, grace_s=2.0, **kw)["valid"]
    assert not R.make_arm_result(wall=100.0, timeout=True, grace_s=2.0, **kw)["valid"]
    assert not R.make_arm_result(wall=301.0, timeout=False, grace_s=None, **kw)["valid"]  # champion: strict
    bad = {**ok_verdict, "margin_ok": False}
    assert not R.make_arm_result(wall=1.0, timeout=False, grace_s=2.0, **{**kw, "verdict": bad})["valid"]


def test_report_single_summarize():
    sys.path.insert(0, str(GHA))
    import report_single as RS

    row = {"job": "j", "build": {"build_s": 12.0}, "trial": {
        "valid": True, "timeout": False, "within_budget": True, "orientation_ok": True, "u": 0.8, "n": 10,
        "wall": 301.0, "min_gap_lb_mm": 1.006}}
    s = RS.summarize([row, {**row, "trial": {**row["trial"], "valid": False, "timeout": True, "u": 0.0, "n": 0}}])
    assert s["jobs"] == 2 and s["valid"] == 1 and s["timeouts"] == 1 and s["mean_u_pct"] == 40.0
    assert RS.summarize([]) == {"jobs": 0}


def test_parse_summary_and_order():
    txt = 'log\n{"valid": true, "n": 3}\ntrailing text'
    assert R.parse_summary_line(txt) == {"valid": True, "n": 3}
    assert R.parse_summary_line("nothing") == {}
    plan = {"jobs": [{"job": "a"}, {"job": "b"}]}
    assert R.resolve_order({"job": "a"}, plan) == ["v1", "trial"]
    assert R.resolve_order({"job": "b"}, plan) == ["trial", "v1"]
    assert R.resolve_order({"job": "b", "order": ["v1", "trial"]}, plan) == ["v1", "trial"]
    with pytest.raises(RuntimeError):
        R.resolve_order({"job": "a", "order": ["x"]}, plan)
