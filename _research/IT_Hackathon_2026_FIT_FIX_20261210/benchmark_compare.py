"""Replay the frozen 48-run protocol with the boundary/gap-fixed candidate only."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).parent.resolve()
JUDGE = ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
ASSETS = ROOT.parent/"IT_Hackathon_2026_E2E_20261210"
REFERENCE = JUDGE/"artifacts/fair_40s_v2"
sys.path.insert(0, str(JUDGE))
from benchmark_fair import ensure_gate, run_process, save_rows, scored_verdict, sha
from checker import check_files, load_json_text, parse_instance


def verify_candidate_gate():
    gate = json.loads((ROOT/"artifacts/candidate_gate.json").read_text())
    assert gate["status"] == "PASS"
    for path, expected in gate["hashes"].items():
        assert sha(ROOT/path) == expected, f"Candidate changed: {path}"
    return gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="fit_fixed_40s")
    args = parser.parse_args()
    ensure_gate(JUDGE)
    verify_candidate_gate()
    ref = json.loads((REFERENCE/"plan.json").read_text())
    old_rows = json.loads((REFERENCE/"results.json").read_text())
    assert sha(ref["source_solver"]) == ref["solver_sha256"]
    assert sha(JUDGE/"checker.py") == ref["checker_sha256"]
    folder = ROOT/"artifacts"/args.name
    folder.mkdir(exist_ok=False)
    plan = dict(ref, source_solver=str(ROOT/"pipeline.py"), solver_sha256=sha(ROOT/"pipeline.py"),
        driver_sha256=sha(ROOT/"benchmark_compare.py"), reference_solver_sha256=ref["solver_sha256"],
        reference_plan_sha256=sha(REFERENCE/"plan.json"), reference_results_sha256=sha(REFERENCE/"results.json"),
        candidate_gate_sha256=sha(ROOT/"artifacts/candidate_gate.json"),
        changes={"baseline_gap_mm":1.0,"packingsolver_gap_mm":1.0,"sparrow_gap_mm":1.001,
            "strip_height":"W", "crop_width":"L", "edge_inset_mm":0,
            "circles":"exact AABB in baseline; fixed-orientation tangent 64-gon in Sparrow",
            "quarter_turns":"exact integer rotation matrices", "seeds_controller_budget":"unchanged"})
    (folder/"plan.json").write_text(json.dumps(plan, indent=2), encoding="utf8")
    cases={c["id"]:c for c in plan["cases"]}
    rows=[]
    for index, task in enumerate(plan["schedule"]):
        ensure_gate(JUDGE)
        verify_candidate_gate()
        case=cases[task["case_id"]]
        assert sha(case["path"])==case["sha256"]
        case_dir=folder/task["case_id"]/f"{task['method']}_seed{task['seed']}"
        case_dir.mkdir(parents=True)
        output=case_dir/"output.json"
        command=[str(ASSETS/".venv/Scripts/python.exe"), str(ROOT/"pipeline.py"), "solve", "--input",case["path"],
            "--output",str(output),"--backend",task["method"],"--budget",str(plan["budget_seconds"]),
            "--seed",str(task["seed"]),"--workers",str(plan["sparrow_workers"])]
        execution=run_process(command,plan["budget_seconds"],plan["cpu_affinity"],case_dir/"process.log")
        instance=parse_instance(load_json_text(Path(case["path"]).read_text()))
        start=time.perf_counter()
        verdict=check_files(case["path"],output)
        judge_seconds=time.perf_counter()-start
        if not output.exists() and execution["status"]=="OK":execution["status"]="MISSING_OUTPUT"
        score=scored_verdict(instance,verdict,execution)
        (case_dir/"judge.json").write_text(json.dumps(verdict,indent=2,allow_nan=False),encoding="utf8")
        row=dict(case_id=task["case_id"],kind=case["kind"],method=task["method"],seed=task["seed"],**score,
            execution_status=execution["status"],output_valid=verdict["valid"],wall_seconds=execution["wall_seconds"],
            budget_seconds=plan["budget_seconds"],judge_seconds=judge_seconds,checker_errors=verdict["errors"],
            optimal_n=case["optimal_n"],input_sha256=case["sha256"],output_sha256=sha(output) if output.exists() else None,
            command=command,reference_n=old_rows[index]["n"],delta_n=score["n"]-old_rows[index]["n"])
        assert all(row[k]==old_rows[index][k] for k in ["case_id","method","seed","input_sha256","budget_seconds"])
        rows.append(row);save_rows(folder,rows)
        print(json.dumps({k:row[k] for k in ["case_id","method","seed","accepted","reference_n","n","delta_n","wall_seconds"]}),flush=True)
    (folder/"COMPLETED.json").write_text(json.dumps({"runs":len(rows),"plan_sha256":sha(folder/"plan.json"),
        "results_sha256":sha(folder/"results.json")},indent=2))


if __name__=="__main__":main()
