"""Sequential CLI E2E benchmark; selection saved before evaluating any case."""
import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path
import subprocess
import sys
import time

import numpy
import shapely
import spyrrow

from pipeline import check


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--budget", type=int, default=40)
    parser.add_argument("--name", default="paired_40s")
    args = parser.parse_args()
    root = Path(__file__).parent.resolve()
    data_root = root.parent/"IT_Hackathon_2026_20261205/sources/ITHackathon/train"
    audit = json.loads((root.parent/"IT_Hackathon_2026_20261205/dataset_per_file.json").read_text())
    ordered = sorted(audit, key=lambda r: r["area_per_set_mm2"])
    # Quantiles by kit area, including the extremes and the already-used smoke case.
    selected = [ordered[k] for k in (0, 249, 499, 749, 999)]
    selected.append(next(r for r in audit if r["file"] == "set_000000.json"))
    outdir = root/"artifacts"/args.name
    outdir.mkdir(parents=True, exist_ok=True)
    plan = {"selection": "kit-area quantiles 0/25/50/75/100% plus disclosed smoke case",
        "cases": selected, "backends": ["sparrow", "portfolio"], "budget_seconds": args.budget,
        "seed": 42, "workers": 3, "sequential": True, "python": sys.version,
        "platform": platform.platform(), "processor": platform.processor(),
        "versions": {"numpy": numpy.__version__, "shapely": shapely.__version__, "spyrrow": spyrrow.__version__},
        "pipeline_sha256": hashlib.sha256((root/"pipeline.py").read_bytes()).hexdigest()}
    (outdir/"plan.json").write_text(json.dumps(plan, indent=2), encoding="utf8")
    rows = []
    for case in selected:
        for backend in plan["backends"]:
            inp = data_root/case["file"]
            output = outdir/backend/case["file"]
            output.parent.mkdir(parents=True, exist_ok=True)
            command = [sys.executable, str(root/"pipeline.py"), "solve", "--input", str(inp),
                "--output", str(output), "--backend", backend, "--budget", str(args.budget),
                "--seed", "42", "--workers", "3"]
            start = time.perf_counter()
            process = subprocess.run(command, capture_output=True, text=True, timeout=args.budget+5)
            wall = time.perf_counter()-start
            output.with_suffix(".cli.log").write_text(process.stdout+process.stderr, encoding="utf8")
            if process.returncode:
                raise RuntimeError(f"CLI failed: {case['file']}/{backend}: {process.stderr}")
            meta = json.loads(output.with_suffix(".metrics.json").read_text())
            # Re-open both files and validate after CLI process has exited.
            result = check(json.loads(inp.read_text()), json.loads(output.read_text()))
            row = {"case": case["file"], "backend": backend, "valid": result["valid"],
                "n": result["n"], "baseline_n": meta["baseline_n"], "utilization": result["utilization"],
                "WA": result["WA"], "area_upper_bound": meta["area_upper_bound"],
                "placed_count": result["placed_count"], "wall_seconds": wall,
                "solver_seconds": meta["elapsed_seconds"],
                "worker_errors": sum("error" in a for a in meta["attempts"]),
                "attempts": len(meta["attempts"]), "input_sha256": hashlib.sha256(inp.read_bytes()).hexdigest(),
                "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}
            rows.append(row)
            (outdir/"results.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
            with (outdir/"results.csv").open("w", newline="", encoding="utf8") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
