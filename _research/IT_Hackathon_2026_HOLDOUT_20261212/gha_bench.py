"""Run final_solver on one shard of the holdout plan under the hard 120 s harness and the unchanged checker.

python gha_bench.py --data <dir with set_*.json> --shard K --shards N --out rows_K.jsonl
Each row: case_id, stratum, n, WA, utilization, accepted, wall_seconds, execution_status, cpus, platform.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import psutil

ROOT = Path(__file__).resolve().parent
RES = ROOT.parent
sys.path.insert(0, str(RES/'IT_Hackathon_2026_CHECKER_20261210'))
from benchmark_fair import run_process, scored_verdict  # noqa: E402
from checker import check_files, parse_instance, load_json_text  # noqa: E402

SOLVER = RES/'IT_Hackathon_2026_SPARROW_20261211'/'final_solver.py'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', required=True)
    p.add_argument('--shard', type=int, required=True)
    p.add_argument('--shards', type=int, required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--work', default='work')
    a = p.parse_args()
    os.environ.setdefault('PS_NATIVE_EXE', str(RES/'IT_Hackathon_2026_PS_WARM_20261210'/'bin'/'rebuilt_irregular'))
    plan = json.loads((ROOT/'PLAN.json').read_text())
    cases = [c for i, c in enumerate(plan['cases']) if i % a.shards == a.shard]
    cpus = sorted(psutil.Process().cpu_affinity())
    out = Path(a.out)
    for case in cases:
        path = Path(a.data)/f"{case['id']}.json"
        if hashlib.sha256(path.read_bytes()).hexdigest() != case['sha256']:
            raise ValueError(f'input drift {case["id"]}')
        target = Path(a.work)/case['id']
        target.mkdir(parents=True, exist_ok=True)
        output = target/'output.json'
        cmd = [sys.executable, str(SOLVER), '--input', str(path), '--output', str(output),
               '--budget', '120', '--seed', str(plan['seed'])]
        execution = run_process(cmd, 120, cpus, target/'process.log')
        t = time.perf_counter()
        verdict = check_files(str(path), output)
        judge_seconds = time.perf_counter()-t
        instance = parse_instance(load_json_text(path.read_text()))
        row = dict(case_id=case['id'], stratum=case['stratum'], **scored_verdict(instance, verdict, execution),
                   wall_seconds=execution['wall_seconds'], execution_status=execution['status'], judge_seconds=judge_seconds,
                   cpus=cpus, platform=platform.platform(), checker_errors=verdict['errors'][:3])
        with out.open('a', encoding='utf8') as f:
            f.write(json.dumps(row)+'\n')
        print(json.dumps({k: row[k] for k in ('case_id', 'n', 'accepted', 'wall_seconds')}), flush=True)


if __name__ == '__main__':
    main()
