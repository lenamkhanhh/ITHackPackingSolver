import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from finals_core.benchmark import run_case
from finals_core.schema import Limits

case = os.environ["BENCH_CASE"]
output = Path("bench-output")
row = run_case(
    Path("experiments/vinh5/tests") / f"{case}.json",
    "free_180",
    profile="max",
    limits=Limits(max_plies=80, max_table_len=8000),
    seed=0,
    time_budget_s=290,
    timeout_s=298,
    workdir=output,
)
(output / "result.json").write_text(json.dumps(row, indent=2), encoding="utf-8")
print(json.dumps(row, indent=2))
sys.exit(0 if row["valid"] and not row["timeout"] and row["wall_s"] <= 300 else 1)
