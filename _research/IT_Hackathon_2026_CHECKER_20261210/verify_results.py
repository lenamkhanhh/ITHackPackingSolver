"""After-run evidence check: hashes, execution scoring and fresh independent judging."""
import json
import math
from pathlib import Path

from benchmark_fair import SOURCE, ensure_gate, sha
from checker import check_files


def main():
    root = Path(__file__).parent
    folder = root/"artifacts/fair_40s_v2"
    ensure_gate(root)
    plan = json.loads((folder/"plan.json").read_text())
    complete = json.loads((folder/"COMPLETED.json").read_text())
    rows = json.loads((folder/"results.json").read_text())
    assert complete["plan_sha256"] == sha(folder/"plan.json")
    assert complete["results_sha256"] == sha(folder/"results.json")
    assert len(rows) == len(plan["schedule"]) == complete["runs"]
    assert [(r["case_id"], r["method"], r["seed"]) for r in rows] == [
        (t["case_id"], t["method"], t["seed"]) for t in plan["schedule"]]
    assert sha(plan["source_solver"]) == plan["solver_sha256"]
    assert sha(SOURCE/"external/packingsolver/packingsolver-windows-x64/packingsolver_irregular.exe") == plan["native_binary_sha256"]
    assert sha(root/"checker.py") == plan["checker_sha256"]
    assert sha(root/"benchmark_fair.py") == plan["harness_sha256"]
    cases = {c["id"]: c for c in plan["cases"]}
    dataset = json.loads((root/"artifacts/dataset_audit.json").read_text())
    assert dataset["status"] == "PASS" and dataset["checker_sha256"] == plan["checker_sha256"]
    source_inputs = {r["file"]: r["sha256"] for r in dataset["files"]}
    for case in plan["cases"]:
        if case["kind"] == "real_development":
            assert source_inputs[case["id"]+".json"] == case["sha256"]
    judgments = []
    for row in rows:
        case = cases[row["case_id"]]
        output = folder/row["case_id"]/f"{row['method']}_seed{row['seed']}"/"output.json"
        assert sha(case["path"]) == row["input_sha256"] == case["sha256"]
        if row["output_sha256"] is not None:
            assert sha(output) == row["output_sha256"]
        verdict = check_files(case["path"], output)
        accepted = row["execution_status"] == "OK" and verdict["valid"]
        assert row["accepted"] == accepted
        assert row["n"] == (verdict["n"] if accepted else 0)
        if accepted:
            assert row["wall_seconds"] <= row["budget_seconds"]
            assert math.isclose(row["WA"], verdict["WA"], abs_tol=1e-7)
        else:
            data = json.loads(Path(case["path"]).read_text())
            assert row["WA"] == data["L"]*data["W"]
        judgments.append({"case": row["case_id"], "method": row["method"], "seed": row["seed"],
                          "accepted": accepted, "n": row["n"]})
    report = {"status": "PASS", "rejudged_runs": len(judgments), "hashes_match": True, "judgments": judgments}
    (folder/"integrity_review.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(f"PASS: {len(judgments)} outputs rejudged; all hashes and scores match.")


if __name__ == "__main__":
    main()
