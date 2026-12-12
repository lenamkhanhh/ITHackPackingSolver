"""Paired hard-120 benchmark: current (PackingSolver controller) vs Sparrow long-run ladder.

Same inputs/seeds/checker as the PS_WARM evaluation; full case blocks stay on one VM,
method order rotates per block, one timed solver at a time, 3 pinned logical CPUs.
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
from benchmark_fair import ensure_gate, run_process, scored_verdict, save_rows  # noqa: E402
from checker import check_files, parse_instance, load_json_text  # noqa: E402

WARM = RES/'IT_Hackathon_2026_PS_WARM_20261210'
SIMPLE = {'stile': 'sparrow_tile.py', 'spairs': 'sparrow_pairs.py', 'sslab': 'sparrow_slab.py', 'slanes': 'sparrow_lanes.py',
          'hybrid': 'hybrid_ps_sparrow.py', 'srestart': 'sparrow_restart.py', 'sknap': 'rust_knapsack/sparrow_knap.py',
          'skick': 'sparrow_kick.py', 'slattice': 'sparrow_lattice.py', 'current_r90': 'current_r90.py', 'current_r45': 'current_r45.py',
          'current_r180': 'current_r180.py'}
SEEDS = [42, 314159, 271828]
PHASES = {
    'dev': dict(case_phase='development', seeds=[42], methods=['sparrow_d78', 'sparrow_d84']),
    'dev2': dict(case_phase='development', seeds=[42], methods=['swarm_d74_s1000', 'swarm_d74_s10']),
    'dev3': dict(case_phase='development', seeds=[42], methods=['swarm_d74_s1000', 'swarm_d74_s10', 'swarm_d74_s1000_w4',
                 'swarm_d74_s1000_r90', 'swarm3_c8_g0', 'swarm3_c0_g1', 'swarm3_c8_g1', 'stile', 'spairs', 'portfolio']),
    'dev4': dict(case_phase='development', seeds=[42], methods=['sslab', 'slanes', 'hybrid', 'srestart', 'swarm_d74_s1000_r45',
                 'swarm_d74_s1000_r180', 'swarm_d74_s1000_r90_w4']),
    'main': dict(case_phase='evaluation', seeds=SEEDS, methods=None),  # methods from SELECTED.json
    'strip': dict(case_phase='evaluation', seeds=[42], methods=['strip_ps', 'strip_sp90', 'strip_sp', 'strip_ps90', 'strip_ps45', 'strip_ps180']),  # strip length for N = n_current+1
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False), encoding='utf8')


def cases(phase):
    plan = json.loads((WARM/'remote_reports/PLAN.json').read_text())
    out = []
    for c in plan['cases']:
        if c['phase'] != PHASES[phase]['case_phase']:
            continue
        path = WARM/'inputs'/f"{c['id']}.json"
        if sha(path) != c['sha256']:
            raise ValueError(f'Input drift {c["id"]}')
        out.append(dict(id=c['id'], path=str(path), sha256=c['sha256'], group=c['group']))
    return out


def methods(phase, override=None):
    if override:
        return override
    if PHASES[phase]['methods']:
        return PHASES[phase]['methods']
    return json.loads((ROOT/'SELECTED.json').read_text())['methods']


def command(method, case, output, seed):
    if method == 'current':
        return [sys.executable, str(WARM/'warm.py'), '--input', case['path'], '--output', str(output),
                '--mode', 'current', '--budget', '120', '--seed', str(seed)]
    if method.startswith('sparrow_d'):
        density = int(method[len('sparrow_d'):])/100
        return [sys.executable, str(ROOT/'sparrow_ladder.py'), 'solve', '--input', case['path'],
                '--output', str(output), '--budget', '120', '--seed', str(seed), '--density', str(density)]
    if method.startswith('swarm_d'):  # swarm_d{density%}_s{shrink/1000}[_w4][_r{rot step}], e.g. swarm_d74_s1000_w4
        parts = method[len('swarm_d'):].split('_')
        d, s = int(parts[0]), int(parts[1][1:])
        cmd = [sys.executable, str(ROOT/'sparrow_warm.py'), '--input', case['path'], '--output', str(output),
               '--budget', '120', '--seed', str(seed), '--density', str(d/100), '--shrink-step', str(s/1000)]
        for extra in parts[2:]:
            if extra == 'w4':
                cmd += ['--workers', '4']
            elif extra.startswith('r'):
                cmd += ['--rot-step', extra[1:]]
            else:
                raise ValueError(method)
        return cmd
    if method.startswith('swarm3_c'):  # swarm3_c{compress seconds}_g{0|1}: v3 compress / gap-insert ablation
        c, g = method[len('swarm3_c'):].split('_g')
        cmd = [sys.executable, str(ROOT/'sparrow_warm3.py'), '--input', case['path'], '--output', str(output),
               '--budget', '120', '--seed', str(seed), '--compress-seconds', c]
        return cmd+(['--gap-insert'] if g == '1' else [])
    if method in SIMPLE:  # engine variants sharing the --input --output --budget --seed CLI
        return [sys.executable, str(ROOT/SIMPLE[method]), '--input', case['path'], '--output', str(output),
                '--budget', '120', '--seed', str(seed)]
    if method.startswith('strip_'):  # continuous-density benchmark, strip_{ps|sp|sp90}
        return [sys.executable, str(ROOT/'strip_bench.py'), '--input', case['path'], '--output', str(output),
                '--budget', '120', '--seed', str(seed), '--engine', method[len('strip_'):]]
    if method == 'portfolio':  # PackingSolver || Sparrow v2, 2+2 cores, keep the better checked output
        return [sys.executable, str(ROOT/'portfolio.py'), '--input', case['path'], '--output', str(output),
                '--budget', '120', '--seed', str(seed)]
    raise ValueError(method)


def run(phase, shard, shards, output_root, override=None):
    ensure_gate()
    os.environ.setdefault('PS_NATIVE_EXE', str(WARM/'bin/rebuilt_irregular'))
    os.environ.setdefault('PS_WARM_EXE', str(WARM/'bin/warm_runner'))
    ms = methods(phase, override)
    selected = [c for i, c in enumerate(cases(phase)) if i % shards == shard]
    folder = Path(output_root)/phase/f'shard_{shard}'
    folder.mkdir(parents=True, exist_ok=True)
    available = sorted(psutil.Process().cpu_affinity())
    if len(available) < 3:
        raise RuntimeError(f'Need >=3 logical CPUs; got {available}')
    cpus = available[:3]
    write(folder/'schedule.json', dict(phase=phase, shard=shard, shards=shards, methods=ms, cpus=cpus,
          cases=[c['id'] for c in selected], seeds=PHASES[phase]['seeds'], platform=platform.platform(),
          python=sys.version, sources={p.name: sha(p) for p in [ROOT/'sparrow_ladder.py', ROOT/'bench.py', WARM/'warm.py']}))
    rows = []
    total = len(selected)*len(PHASES[phase]['seeds'])*len(ms)
    for ci, case in enumerate(selected):
        for si, seed in enumerate(PHASES[phase]['seeds']):
            block = folder/case['id']/f'seed_{seed}'
            if (block/'COMPLETED.json').exists():
                rows.extend(json.loads((block/'rows.json').read_text()))
                continue
            if block.exists():
                block.rename(folder/f'interrupted_{case["id"]}_{seed}_{time.time_ns()}')
            block.mkdir(parents=True)
            shift = (ci+si+case['group']) % len(ms)
            block_rows = []
            for method in ms[shift:]+ms[:shift]:
                target = block/method
                target.mkdir()
                output = target/'output.json'
                cmd = command(method, case, output, seed)
                use = available[:4] if method.endswith('_w4') or '_w4_' in method or method == 'portfolio' else cpus  # 4-core ablation
                execution = run_process(cmd, 120, use, target/'process.log')
                write(target/'execution.json', execution)
                t = time.perf_counter()
                verdict = check_files(case['path'], output)
                judge_seconds = time.perf_counter()-t
                instance = parse_instance(load_json_text(Path(case['path']).read_text()))
                scored = scored_verdict(instance, verdict, execution)
                write(target/'judge.json', verdict)
                row = dict(case_id=case['id'], phase=phase, seed=seed, method=method, shard=shard, cpus=cpus,
                           **scored, wall_seconds=execution['wall_seconds'], execution_status=execution['status'],
                           judge_seconds=judge_seconds, budget_seconds=120, input_sha256=case['sha256'],
                           output_sha256=sha(output) if output.exists() else None, command=cmd,
                           checker_errors=verdict['errors'][:5])
                block_rows.append(row)
                write(block/'partial_rows.json', block_rows)
                print(json.dumps(dict(progress=f'{len(rows)+len(block_rows)}/{total}',
                                      **{k: row[k] for k in ['case_id', 'seed', 'method', 'n', 'accepted', 'wall_seconds']})), flush=True)
            write(block/'rows.json', block_rows)
            write(block/'COMPLETED.json', dict(rows_sha256=sha(block/'rows.json')))
            rows.extend(block_rows)
            save_rows(folder, rows)
    save_rows(folder, rows)
    write(folder/'COMPLETED.json', dict(runs=len(rows), results_sha256=sha(folder/'results.json')))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=list(PHASES), required=True)
    p.add_argument('--shard', type=int, default=0)
    p.add_argument('--shards', type=int, default=1)
    p.add_argument('--output', default=str(ROOT/'artifacts'))
    p.add_argument('--methods', nargs='+', help='run only these methods (same shard->VM mapping keeps pairs on one VM)')
    a = p.parse_args()
    run(a.phase, a.shard, a.shards, a.output, a.methods)


if __name__ == '__main__':
    main()
