"""Export every reviewed case into directly runnable input/output/expectation files."""
import hashlib
import json
from pathlib import Path

import psutil

from checker import check_files


def main():
    root = Path(__file__).parent
    cpus = psutil.Process().cpu_affinity()
    if len(cpus) > 3:
        psutil.Process().cpu_affinity(cpus[3:])
    source = root/"corpus/reviewed_cases.json"
    cases = json.loads(source.read_text(encoding="utf8"))
    rows = []
    for case in cases:
        if case["review"]["status"] != "REVIEWED_ANALYTIC_AND_DIFFERENTIAL":
            raise ValueError("Unreviewed case")
        folder = root/"corpus/files"/case["id"]
        folder.mkdir(parents=True, exist_ok=True)
        inp, out = folder/"input.json", folder/"output.json"
        inp.write_text(json.dumps(case["input"], indent=2, allow_nan=False), encoding="utf8")
        out.write_text(case["raw_output"] if "raw_output" in case else json.dumps(case["output"], indent=2, allow_nan=False), encoding="utf8")
        expectation = dict(case["expected"], review=case["review"])
        (folder/"expected.json").write_text(json.dumps(expectation, indent=2), encoding="utf8")
        verdict = check_files(inp, out)
        assert verdict["valid"] == case["expected"]["valid"] and verdict["n"] == case["expected"]["n"]
        code = case["expected"]["required_error"]
        if code:
            assert code in [e["code"] for e in verdict["errors"]]
        rows.append({"id": case["id"], "input": str(inp.relative_to(root)), "output": str(out.relative_to(root)),
                     "valid": verdict["valid"], "n": verdict["n"], "output_sha256": hashlib.sha256(out.read_bytes()).hexdigest()})
    index = {"status": "PASS", "exported_and_rechecked": len(rows),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "cases": rows}
    (root/"corpus/file_index.json").write_text(json.dumps(index, indent=2), encoding="utf8")
    print(f"PASS: {len(rows)} reviewed cases exported and rechecked through file I/O.")


if __name__ == "__main__":
    main()
