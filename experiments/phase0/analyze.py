"""Require all 125 results, report paired and stratified coverage without rerun."""
import argparse
import json
from pathlib import Path
import statistics
from plan import METHODS

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--plan",required=True,type=Path)
    ap.add_argument("--results",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    args=ap.parse_args()
    plan=json.loads(args.plan.read_bytes())
    rows=[json.loads(l) for f in args.results.rglob("rows.jsonl")
          for l in f.read_text().splitlines() if l.strip()]
    by={r["job"]:r for r in rows}
    if len(rows)!=125 or set(by)!={j["job"] for j in plan["jobs"]}:
        raise SystemExit("Incomplete or duplicate results. No final ranking produced.")
    baseline={r["case_id"]:r for r in rows if r["method"]=="hybrid"}
    summary={}
    for method in METHODS:
        a=[r for r in rows if r["method"]==method]
        summary[method]=dict(cases=len(a),valid=sum(r["valid"] for r in a),
                            kits=sum(r["n"] for r in a),
                            coverage_pct=100*statistics.mean(r["utilization"] for r in a),
                            weighted_coverage_pct=100*sum(r["weight"]*r["utilization"] for r in a),
                            wins=sum(r["n"]>baseline[r["case_id"]]["n"] for r in a),
                            ties=sum(r["n"]==baseline[r["case_id"]]["n"] for r in a),
                            losses=sum(r["n"]<baseline[r["case_id"]]["n"] for r in a),
                            wall_max=max(r["wall_s"] for r in a))
    args.output.write_text(json.dumps(summary,indent=2),encoding="utf8")

if __name__=="__main__":
    main()
