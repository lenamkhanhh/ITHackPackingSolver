"""Summarise the 'strip' phase: per-engine density for N = n_current+1 kits, paired against strip_ps.

Reads orch/rows.jsonl (finished strip jobs) and the collected output.metrics.json of each job
(orch/collected/<worker>/<chunk>/.../<job_id>/output.metrics.json). A run counts only if valid_on_Lprime.
Expected kit gain per case = N*(d_engine/d_ps - 1); CIs are 95% bootstrap over cases.
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
ORCH = ROOT/'orch'
BASE = 'strip_ps'


def load():
    rows = [json.loads(x) for x in (ORCH/'rows.jsonl').read_text(encoding='utf8').splitlines() if x.strip()]
    rows = {r['job_id']: r for r in rows if r.get('phase') == 'strip'}
    found = {}
    for path in (ORCH/'collected').rglob('output.metrics.json'):
        if path.parent.name in rows:
            found[path.parent.name] = path
    table = {}  # method -> case -> metrics
    missing = []
    for jid, row in rows.items():
        if jid not in found:
            missing.append(jid)
            continue
        m = json.loads(found[jid].read_text(encoding='utf8'))
        table.setdefault(row['method'], {})[row['case_id']] = m
    return table, missing


def boot(values, reps=10000, seed=0):
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return float('nan'), float('nan')
    idx = np.random.default_rng(seed).integers(0, len(v), size=(reps, len(v)))
    means = v[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def ok(m):
    return m is not None and m.get('valid_on_Lprime') and m.get('density')


def main():
    table, missing = load()
    print(f'strip rows with metrics: {sum(len(v) for v in table.values())}; rows without metrics: {len(missing)}')
    methods = sorted(table, key=lambda m: (m != BASE, m))
    print(f"{'method':<12}{'runs':>6}{'valid':>7}{'mean density':>14}{'mean length':>13}")
    for method in methods:
        valid = [m for m in table[method].values() if ok(m)]
        dens = np.mean([m['density'] for m in valid]) if valid else float('nan')
        length = np.mean([m['length'] for m in valid]) if valid else float('nan')
        print(f'{method:<12}{len(table[method]):>6}{len(valid):>7}{dens:>14.4f}{length:>13.1f}')
    base = table.get(BASE, {})
    print(f'\npaired vs {BASE} (cases where both are valid)')
    print(f"{'method':<12}{'cases':>6}{'d diff':>10}{'95% CI':>22}{'kit gain':>10}{'95% CI':>20}{'wins':>6}")
    for method in methods:
        if method == BASE:
            continue
        cases = sorted(c for c in table[method] if ok(table[method][c]) and ok(base.get(c)))
        if not cases:
            print(f'{method:<12}{0:>6}')
            continue
        diff = [table[method][c]['density']-base[c]['density'] for c in cases]
        gain = [base[c]['N']*(table[method][c]['density']/base[c]['density']-1) for c in cases]
        lo, hi = boot(diff)
        glo, ghi = boot(gain)
        wins = sum(d > 0 for d in diff)
        print(f'{method:<12}{len(cases):>6}{np.mean(diff):>+10.4f}  [{lo:+.4f}, {hi:+.4f}]'
              f'{np.mean(gain):>+10.3f}  [{glo:+.3f}, {ghi:+.3f}]{wins:>6}')


if __name__ == '__main__':
    main()
