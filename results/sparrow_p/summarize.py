"""Recompute paired results from the GitHub Actions log export. No solver needed."""
import csv
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean

def compare(suite, cases, labels, repeats):
    grouped = defaultdict(dict)
    with Path(__file__).with_name(suite + '.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            group = grouped[row['case_id']]
            key = row['variant']
            assert key not in group
            assert row['valid'] == 'true' and 0 < float(row['wall_s']) <= 110
            group[key] = row
    assert len(grouped) == cases
    rows = [grouped[k] for k in sorted(grouped)]
    for group in rows:
        assert set(group) == {b + r for b in labels for r in repeats}
        for r in repeats:
            assert len({group[b+r]['job_id'] for b in labels}) == 1
    print(suite)
    scores = {}
    for b in labels:
        ns = [[int(g[b+r]['n']) for r in repeats] for g in rows]
        wall = [float(g[b+r]['wall_s']) for g in rows for r in repeats]
        scores[b] = list(map(mean, ns))
        print(b, list(map(sum, zip(*ns))), sum(scores[b]), round(mean(wall),3), max(wall))
    for b in labels.replace('P', ''):
        d = [p-x for p,x in zip(scores['P'],scores[b])]
        rng = Random(0)
        samples = sorted(sum(rng.choices(d, k=cases)) for _ in range(10000))
        print('P vs', b, sum(d), sum(x>0 for x in d), d.count(0), sum(x<0 for x in d),
              samples[250], samples[9749])

if __name__ == '__main__':
    compare('thanh100', 100, 'GMP', ['0','1'])
    compare('smoke30', 30, 'MP', [''])
