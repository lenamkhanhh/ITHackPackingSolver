"""IO-only schedule checks: no native solver or remote activity."""
import importlib.util
from pathlib import Path

def module():
    path = Path(__file__).resolve().parents[1]/'bench.py'
    spec = importlib.util.spec_from_file_location('architecture_bench_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_schedule_keeps_complete_paired_blocks_and_repeat_counts():
    bench = module()
    pilot, main = bench.jobs('pilot'), bench.jobs('main')
    assert len(pilot) == 8 and sum(len(j['profiles']) for j in pilot) == 16
    assert len(main) == 36 and sum(len(j['profiles']) for j in main) == 180
    assert all(j['seed'] == 42 for j in pilot+main)
    assert len({j['job_id'] for j in pilot+main}) == 44
    assert all(set(j['profiles']) == {'reference105','gap101'} for j in pilot)

def test_reference_bridge_retains_original_budget():
    bench = module()
    case = {'path':'input.json'}
    for method, budget in [('reference120','120'), ('reference105','105'), ('gap101','105')]:
        cmd = bench.command(method, case, Path('output.json'), 42)
        assert cmd[cmd.index('--budget')+1] == budget
        assert cmd[cmd.index('--threads')+1] == '3'
