"""Kaggle-side qualification for the patched-CLI add-a-kit controller."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_warm as sw  # noqa: E402
import bench  # noqa: E402


def tiny(L=60.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2)])


def test_cold_cli_reaches_target_and_stops(tmp_path):
    data = tiny()
    result, info = sw.run_cli(sw.instance_doc(data, 3), tmp_path/'a', 20, 1, data['L'], 2, 1.0)
    assert info['returncode'] == 0 and result is not None
    if 'instance' in result:
        result = dict(result['instance'], solution=result['solution'])
    assert result['solution']['strip_width'] <= data['L']
    assert info['cli_seconds'] < 15  # stops on reaching the target, not at the time limit
    out = sw.core.crop_layout(data, sw.placements_from_doc(data, result))
    v = sw.judge(data, out)
    assert v['valid'] and v['n'] == 3


def test_appended_kit_is_feasible_and_warm_start_accepted(tmp_path):
    data = tiny()
    result, _ = sw.run_cli(sw.instance_doc(data, 2), tmp_path/'a', 10, 1, data['L'], 2, 1.0)
    if 'instance' in result:
        result = dict(result['instance'], solution=result['solution'])
    warm = sw.append_kit(data, result)
    wide = dict(data, L=int(warm['solution']['strip_width'])+2)
    placed = sw.placements_from_doc(data, warm)
    v = sw.judge(wide, sw.core.relabel(data, placed))  # appended layout is itself feasible on a wider sheet
    assert v['valid'] and v['n'] == 3
    result2, info2 = sw.run_cli(warm, tmp_path/'b', 20, 2, data['L'], 2, 1.0)
    assert info2['returncode'] == 0 and result2 is not None


def test_solve_valid_and_not_below_baseline(tmp_path):
    data = tiny()
    best, meta = sw.solve(data, budget=25, seed=3, workdir=tmp_path/'w')
    v = sw.judge(data, best)
    assert v['valid'] and v['n'] >= meta['baseline_n'] and meta['elapsed_seconds'] <= 25
    assert meta['attempts'] and meta['attempts'][0]['mode'] == 'cold'


def test_real_input_short(tmp_path):
    case = bench.cases('dev')[0]
    data = json.loads(Path(case['path']).read_text())
    best, meta = sw.solve(data, budget=45, seed=42, workdir=tmp_path/'w')
    v = sw.judge(data, best)
    assert v['valid'] and v['n'] >= meta['baseline_n']
    (ROOT/'qualification').mkdir(exist_ok=True)
    (ROOT/'qualification'/'warm_real_short.json').write_text(json.dumps(meta, indent=2, default=str))
