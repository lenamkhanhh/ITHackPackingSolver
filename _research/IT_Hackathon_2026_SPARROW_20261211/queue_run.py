"""Worker-side job queue: run each {job_id, phase, case_id, seed, method} exactly like bench.run, one timed solver at a time.

Writes <output>/<job_id>/{output.json, output.metrics.json, execution.json, judge.json, row.json}; row.json last.
Jobs that already have row.json are skipped; <output>/DONE is written when the list is finished.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
import psutil

import bench
from bench import WARM, check_files, command, ensure_gate, load_json_text, parse_instance, run_process, scored_verdict, sha, write


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--jobs', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    ensure_gate()
    os.environ.setdefault('PS_NATIVE_EXE', str(WARM/'bin/rebuilt_irregular'))
    os.environ.setdefault('PS_WARM_EXE', str(WARM/'bin/warm_runner'))
    jobs = json.loads(Path(a.jobs).read_text())
    root = Path(a.output)
    root.mkdir(parents=True, exist_ok=True)
    available = sorted(psutil.Process().cpu_affinity())
    if len(available) < 3:
        raise RuntimeError(f'Need >=3 logical CPUs; got {available}')
    cpus = available[:3]
    by_phase = {}
    for i, job in enumerate(jobs):
        target = root/job['job_id']
        if (target/'row.json').exists():
            continue
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        phase = job['phase']
        if phase not in by_phase:
            by_phase[phase] = {c['id']: c for c in bench.cases(phase)}
        case = by_phase[phase][job['case_id']]
        method, seed = job['method'], int(job['seed'])
        output = target/'output.json'
        cmd = command(method, case, output, seed)
        use = available[:4] if method.endswith('_w4') or '_w4_' in method or method == 'portfolio' else cpus
        execution = run_process(cmd, 120, use, target/'process.log')
        write(target/'execution.json', execution)
        t = time.perf_counter()
        verdict = check_files(case['path'], output)
        judge_seconds = time.perf_counter()-t
        instance = parse_instance(load_json_text(Path(case['path']).read_text()))
        scored = scored_verdict(instance, verdict, execution)
        write(target/'judge.json', verdict)
        row = dict(job_id=job['job_id'], case_id=case['id'], phase=phase, seed=seed, method=method, shard=None, cpus=cpus,
                   **scored, wall_seconds=execution['wall_seconds'], execution_status=execution['status'],
                   judge_seconds=judge_seconds, budget_seconds=120, input_sha256=case['sha256'],
                   output_sha256=sha(output) if output.exists() else None, command=cmd,
                   checker_errors=verdict['errors'][:5])
        write(target/'row.json.tmp', row)
        (target/'row.json.tmp').replace(target/'row.json')
        print(json.dumps(dict(progress=f'{i+1}/{len(jobs)}', **{k: row[k] for k in ['job_id', 'method', 'n', 'accepted', 'wall_seconds']})), flush=True)
    write(root/'DONE', dict(jobs=len(jobs), finished_at=time.time()))


if __name__ == '__main__':
    sys.exit(main())
