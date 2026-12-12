"""Architecture G-only benchmark contracts; original scoring/harness unchanged."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
RES = ROOT.parent
sys.path.insert(0, str(RES/'IT_Hackathon_2026_CHECKER_20261210'))
from benchmark_fair import ensure_gate, run_process, scored_verdict
from checker import check_files, parse_instance, load_json_text

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False), encoding='utf8')

def cases(phase):
    wanted = {'pilot':'development', 'main':'evaluation'}[phase]
    result = []
    for case in json.loads((ROOT/'DATA_PLAN.json').read_text())['cases']:
        if case['phase'] != wanted:
            continue
        path = (ROOT/case['path']).resolve()
        if sha(path) != case['sha256']:
            raise ValueError('Input drift: '+case['id'])
        result.append(dict(case, path=str(path)))
    return result

def command(method, case, output, seed):
    budget = 120 if method == 'reference120' else 105
    return [sys.executable, str(ROOT/'solver_v2.py'), '--input', case['path'],
            '--output', str(output), '--profile', method, '--budget', str(budget),
            '--seed', str(seed), '--threads', '3']

def jobs(phase):
    protocol = json.loads((ROOT/'STEP_0_PROTOCOL.json').read_text())
    spec = protocol['noise_pilot' if phase == 'pilot' else 'main']
    result = []
    for ci, case in enumerate(cases(phase)):
        for repeat in range(spec.get('identical_seed_repeats', 1)):
            profiles = spec['profiles']
            shift = (ci+repeat) % len(profiles)
            result.append(dict(job_id=f'r2_{phase}_{case["id"]}_s42_r{repeat}', phase=phase,
                               case_id=case['id'], seed=42, repeat=repeat,
                               profiles=profiles[shift:]+profiles[:shift]))
    return result

if __name__ == '__main__':
    phase = sys.argv[1]
    dest = ROOT/'orch_r2'/f'{phase}_jobs.json'
    dest.parent.mkdir(exist_ok=True)
    write(dest, jobs(phase))
    print(json.dumps({'phase':phase, 'blocks':len(jobs(phase)), 'path':str(dest)}))
