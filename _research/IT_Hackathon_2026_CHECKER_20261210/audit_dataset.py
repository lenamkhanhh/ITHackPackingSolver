"""Schema/geometry audit of all supplied inputs, separate from solver evaluation."""
import hashlib
import json
from pathlib import Path
import time

import psutil

from checker import VERSION, load_json_text, parse_instance


def main():
    root = Path(__file__).parent
    # Keep auditing off the CPU set reserved for the running fair benchmark.
    available = psutil.Process().cpu_affinity()
    if len(available) > 3:
        psutil.Process().cpu_affinity(available[3:])
    source = root.parent/"IT_Hackathon_2026_20261205/sources/ITHackathon/train"
    start, rows, errors = time.perf_counter(), [], []
    for path in sorted(source.glob("*.json")):
        try:
            instance = parse_instance(load_json_text(path.read_text(encoding="utf8")))
        except ValueError as exc:
            errors.append({"file": path.name, "error": str(exc)})
        else:
            rows.append({"file": path.name, "types": len(instance.pieces), "kit_area": instance.kit_area,
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    report = {"status": "PASS" if len(rows) == 1000 and not errors else "FAIL",
        "checker_version": VERSION, "checker_sha256": hashlib.sha256((root/"checker.py").read_bytes()).hexdigest(),
        "valid_inputs": len(rows), "invalid_inputs": errors, "seconds": time.perf_counter()-start,
        "files": rows, "scope": "Input data validity only, not solver runs or optimum labels"}
    (root/"artifacts/dataset_audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, indent=2))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
