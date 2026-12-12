"""Paired analysis: rows from artifacts/<root>/main/shard_*/results.json (current and candidate on the same VM shard)."""
import argparse
import collections
import glob
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent


def load(patterns):
    rows = []
    for pattern in patterns:
        for f in sorted(glob.glob(str(ROOT/pattern))):
            rows += json.loads(Path(f).read_text())
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--candidate', required=True)
    p.add_argument('--baseline', default='current')
    p.add_argument('--globs', nargs='+', default=['artifacts/main_*/main/shard_*/results.json'])
    p.add_argument('--out', default=None)
    a = p.parse_args()
    rows = load(a.globs)
    by = collections.defaultdict(dict)
    for r in rows:
        by[(r['case_id'], r['seed'])][r['method']] = r
    pairs = [(k, v[a.baseline], v[a.candidate]) for k, v in sorted(by.items()) if a.baseline in v and a.candidate in v]
    wa_b = sum(b['WA'] for _, b, _ in pairs)
    wa_c = sum(c['WA'] for _, _, c in pairs)
    wins = sum(c['n'] > b['n'] for _, b, c in pairs)
    ties = sum(c['n'] == b['n'] for _, b, c in pairs)
    losses = sum(c['n'] < b['n'] for _, b, c in pairs)
    per_case = collections.defaultdict(list)
    for (case, _), b, c in pairs:
        per_case[case].append((b['WA'], c['WA'], c['n']-b['n']))
    cases = sorted(per_case)
    rng = random.Random(20261211)
    boot = []
    for _ in range(10000):
        sample = [rng.choice(cases) for _ in cases]
        sb = sum(x[0] for c in sample for x in per_case[c])
        sc = sum(x[1] for c in sample for x in per_case[c])
        boot.append((sc-sb)/sb*100)
    boot.sort()
    util = lambda rs: sum(r['utilization'] for r in rs)/len(rs)*100
    summary = dict(pairs=len(pairs), unique_inputs=len(cases), baseline=a.baseline, candidate=a.candidate,
                   accepted_baseline=sum(b['accepted'] for _, b, _ in pairs), accepted_candidate=sum(c['accepted'] for _, _, c in pairs),
                   WA_baseline=wa_b, WA_candidate=wa_c, WA_change_percent=(wa_c-wa_b)/wa_b*100,
                   WA_change_CI95_case_bootstrap=[boot[249], boot[9749]],
                   mean_util_baseline=util([b for _, b, _ in pairs]), mean_util_candidate=util([c for _, _, c in pairs]),
                   kits_baseline=sum(b['n'] for _, b, _ in pairs), kits_candidate=sum(c['n'] for _, _, c in pairs),
                   wins=wins, ties=ties, losses=losses,
                   max_wall_baseline=max(b['wall_seconds'] for _, b, _ in pairs), max_wall_candidate=max(c['wall_seconds'] for _, _, c in pairs),
                   per_case={c: dict(delta_kits=[x[2] for x in per_case[c]]) for c in cases})
    text = json.dumps(summary, indent=2)
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding='utf8')


if __name__ == '__main__':
    main()
