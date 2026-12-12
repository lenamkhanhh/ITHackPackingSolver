"""Windows-side contracts for the PS-then-sparrow hybrid (no native binaries: PS + CLI mocked)."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import hybrid_ps_sparrow as hy  # noqa: E402

core = hy.core


def tiny(L=60.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2)])


def test_conversion_roundtrip_reproduces_vertices():
    poly = [[1, 2], [12, 2], [14, 7], [6, 11], [0, 6]]
    data = dict(L=200.0, W=100.0, pieces=[dict(id='p', vertices=poly, quantity=4),
                                          dict(id='c', radius=3.5, quantity=1)])
    rots = [0.0, 37.0, 90.0, 180.0]
    shifts = [[20, 10], [60, 30], [100, 50], [150, 70]]
    placements = [dict(piece_id='p', set_id=1, vertices=core.transform(poly, r, t).tolist())
                  for r, t in zip(rots, shifts)]
    placements.append(dict(piece_id='c', set_id=1, center=[180.0, 20.0]))
    doc, info = hy.ps_to_doc(data, dict(placements=placements), 1)
    assert info['residual'] <= 1e-6 and not info['strip_clamped']
    assert [it['demand'] for it in doc['items']] == [4, 1]
    assert doc['min_item_separation'] == hy.sw.SEP
    assert doc['solution']['strip_width'] <= data['L']
    back = hy.sw.placements_from_doc(data, doc)
    for q, r in zip(back[:4], placements[:4]):
        assert np.allclose(q['vertices'], r['vertices'], rtol=0, atol=1e-6)
    assert back[4]['center'] == [180.0, 20.0]
    got = [it['transformation']['rotation'] for it in doc['solution']['layout']['placed_items']]
    assert got == pytest.approx(rots+[0.0])


def _ps_mock(output, calls):
    def run(cmd, **kw):
        calls.append(dict(cmd=cmd, timeout=kw.get('timeout')))
        out = Path(cmd[cmd.index('--output')+1])
        out.write_text(json.dumps(output))
        return type('P', (), dict(returncode=0, stdout='', stderr=''))()
    return run


def _setup(monkeypatch, data, ps_n, probe_ok=True):
    full, base = core.baseline(data)
    nfull = hy.judge(data, full)['n']
    assert nfull >= 2
    weaker = core.shelf_pack(data, ps_n, 0)
    assert hy.judge(data, weaker)['valid']
    full_doc, _ = hy.ps_to_doc(data, full, nfull)
    ps_calls, cli_calls = [], []
    monkeypatch.setattr(hy.subprocess, 'run', _ps_mock(weaker, ps_calls))

    def cli(doc, folder, seconds, seed, target, workers, shrink):
        n = doc['items'][0]['demand']//data['pieces'][0]['quantity']
        cli_calls.append(dict(n=n, seconds=seconds, has_solution='solution' in doc))
        if 'solution' in doc and n == ps_n and not probe_ok:
            return None, dict(cli_seconds=0.0, returncode=101)
        if n < nfull:
            return hy.ps_to_doc(data, full, n)[0], dict(cli_seconds=0.0, returncode=0)
        if n == nfull:
            return full_doc, dict(cli_seconds=0.0, returncode=0)
        bad = json.loads(json.dumps(doc))
        bad['solution']['strip_width'] = data['L']+25  # insertion failed: strip not back to L
        return bad, dict(cli_seconds=0.0, returncode=0)
    monkeypatch.setattr(hy.sw, 'run_cli', cli)
    return nfull, ps_calls, cli_calls


def test_controller_keeps_better_sparrow_result_within_budget(tmp_path, monkeypatch):
    data, budget = tiny(), 40.0
    nfull, ps_calls, cli_calls = _setup(monkeypatch, data, 1)
    best, meta = hy.solve(data, budget=budget, seed=3, workdir=tmp_path/'w', ps_share=0.55)
    assert ps_calls and ps_calls[0]['cmd'][ps_calls[0]['cmd'].index('--budget')+1] == repr(0.55*budget)
    assert ps_calls[0]['timeout'] <= budget-hy.RESERVE
    assert '--mode' in ps_calls[0]['cmd'] and 'current' in ps_calls[0]['cmd']
    assert meta['ps_n'] == 1 and meta['sparrow_path'] == 'ps_warm'
    assert cli_calls[0]['seconds'] <= hy.PROBE_SECONDS
    assert all(c['seconds'] <= budget-hy.RESERVE for c in cli_calls)
    assert hy.judge(data, best)['valid'] and meta['n'] == nfull > 1
    assert meta['incumbent_source'] == 'sparrow'
    assert meta['attempts'][-1]['target_n'] == nfull+1 and 'error' not in meta['attempts'][0]
    assert meta['elapsed_seconds'] <= budget and meta['conversion']['residual'] <= 1e-6


def test_controller_keeps_ps_when_sparrow_fails_and_records_fallback(tmp_path, monkeypatch):
    data, budget = tiny(), 30.0
    nfull, _, cli_calls = _setup(monkeypatch, data, 2, probe_ok=False)

    def fail_all(doc, folder, seconds, seed, target, workers, shrink):
        cli_calls.append(dict(seconds=seconds, has_solution='solution' in doc))
        return None, dict(cli_seconds=0.0, returncode=101)
    monkeypatch.setattr(hy.sw, 'run_cli', fail_all)
    best, meta = hy.solve(data, budget=budget, seed=3, workdir=tmp_path/'w')
    assert [a['mode'] for a in meta['attempts']] == ['ps_warm', 'sparrow_cold']
    assert meta['sparrow_path'] is None and meta['incumbent_source'] == 'ps'
    assert meta['n'] == 2 and hy.judge(data, best)['valid']
    assert all(c['seconds'] <= budget-hy.RESERVE for c in cli_calls)


def test_fallback_cold_path_used_when_probe_has_no_output(tmp_path, monkeypatch):
    data = tiny()
    nfull, _, cli_calls = _setup(monkeypatch, data, 1, probe_ok=False)
    best, meta = hy.solve(data, budget=30.0, seed=3, workdir=tmp_path/'w')
    assert meta['sparrow_path'] == 'sparrow_cold'
    assert meta['attempts'][0]['error'] == 'no output' and not cli_calls[1]['has_solution']
    assert meta['n'] == nfull
