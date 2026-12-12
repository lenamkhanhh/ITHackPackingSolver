"""One VM, sequential complete case blocks; seal full artifacts before row.json."""
import argparse
import json
import platform
from pathlib import Path
import sys
import time
import psutil
import bench
from orchestrate import verify_frozen, verify_block

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    bench.ensure_gate()
    frozen = json.loads((bench.ROOT/'SOURCE_FREEZE.json').read_text())
    base = bench.ROOT.parents[1]
    verify_frozen(base, frozen)
    cpus = sorted(psutil.Process().cpu_affinity())[:3]
    if len(cpus) != 3:
        raise RuntimeError('Need three logical CPUs')
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(Path(args.jobs).read_text())
    for job in jobs:
        target = root/job['job_id']
        if (target/'row.json').exists():
            verify_block(target, json.loads((target/'row.json').read_text()))
            continue
        if target.exists():
            target.rename(root/f'interrupted_{job["job_id"]}_{time.time_ns()}')
        target.mkdir()
        case = next(c for c in bench.cases(job['phase']) if c['id'] == job['case_id'])
        instance = bench.parse_instance(bench.load_json_text(Path(case['path']).read_text()))
        rows = []
        bench.write(target/'environment.json', dict(platform=platform.platform(), python=sys.version,
            hostname=platform.node(), cpus=cpus, source_freeze_sha256=bench.sha(bench.ROOT/'SOURCE_FREEZE.json')))
        for method in job['profiles']:
            verify_frozen(base, frozen)
            out = target/method
            out.mkdir()
            output = out/'output.json'
            command = bench.command(method, case, output, job['seed'])
            execution = bench.run_process(command, 120, cpus, out/'process.log')
            verdict = bench.check_files(case['path'], output)
            bench.write(out/'execution.json', execution)
            bench.write(out/'judge.json', verdict)
            row = dict(case_id=case['id'], phase=job['phase'], seed=job['seed'], repeat=job['repeat'],
                method=method, cpus=cpus, budget_seconds=120, input_sha256=case['sha256'],
                **bench.scored_verdict(instance, verdict, execution),
                execution_status=execution['status'], wall_seconds=execution['wall_seconds'],
                output_sha256=bench.sha(output) if output.exists() else None,
                checker_errors=verdict['errors'][:5], command=command)
            rows.append(row)
            bench.write(out/'row.json', row)
            print(json.dumps(dict(job_id=job['job_id'], method=method, n=row['n'], accepted=row['accepted'])), flush=True)
        manifest = {p.relative_to(target).as_posix():dict(bytes=p.stat().st_size, sha256=bench.sha(p))
                    for p in target.rglob('*') if p.is_file()}
        bench.write(target/'block_manifest.json', manifest)
        parent = dict(job, rows=rows, block_manifest_sha256=bench.sha(target/'block_manifest.json'))
        verify_block(target, parent)
        bench.write(target/'row.json.tmp', parent)
        (target/'row.json.tmp').replace(target/'row.json')
    bench.write(root/'DONE', dict(blocks=len(jobs), finished_at=time.time()))

if __name__ == '__main__':
    main()
