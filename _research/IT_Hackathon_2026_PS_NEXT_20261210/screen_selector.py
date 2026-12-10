"""Input-only ML screening by case; offline replay, not a fresh solver benchmark."""
import argparse
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
from shapely.geometry import Polygon
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.model_selection import KFold

METHODS = ['current', 'continuous_prior', 'ladder_cold', 'ladder_warm']
SEEDS = [42, 314159, 271828]

def labels(rows):
    ids = sorted({r['case_id'] for r in rows})
    if not ids:
        raise ValueError('Empty paired experiment')
    wanted = {(c, seed, m) for c in ids for seed in SEEDS for m in METHODS}
    keys = [(r['case_id'], r['seed'], r['method']) for r in rows]
    if len(set(keys)) != len(keys) or set(keys) != wanted:
        raise ValueError('Incomplete or duplicate case/seed/method blocks')
    for c in ids:
        if len({r['input_sha256'] for r in rows if r['case_id'] == c}) != 1:
            raise ValueError('Input hash drift within paired block')
    for r in rows:
        if r['budget_seconds'] != 120 or not math.isfinite(r['WA']) or not 0 <= r['WA'] <= 9_000_000:
            raise ValueError('Invalid score or budget')
        if r['accepted']:
            if r['execution_status'] != 'OK' or not 0 <= r['wall_seconds'] <= 120:
                raise ValueError('Late/nonzero output incorrectly accepted')
        elif r['n'] != 0 or r['WA'] != 9_000_000:
            raise ValueError('Failed output salvaged')
    lookup = {(r['case_id'], r['seed'], r['method']): r['WA'] for r in rows}
    y = np.array([[sum(lookup[c, seed, m] for seed in SEEDS)/len(SEEDS)
                   for m in METHODS] for c in ids], dtype=float)
    return ids, y

def choose(predictions, margin):
    scores = np.asarray(predictions, dtype=float)
    if scores.shape != (len(METHODS),) or not np.isfinite(scores).all() or margin < 0:
        raise ValueError('Invalid predicted scores or margin')
    best = int(np.argmin(scores))
    return best if scores[best] < scores[0] - margin else 0

def features(data):
    if data['L'] <= 0 or data['W'] <= 0 or not data['pieces']:
        raise ValueError('Invalid sheet')
    sheet = data['L'] * data['W']
    areas, weights, convexity, fill, aspect, complexity, vertices = ([] for _ in range(7))
    for piece in data['pieces']:
        q = piece['quantity']
        if not isinstance(q, int) or q <= 0:
            raise ValueError('Invalid quantity')
        if 'radius' in piece:
            radius = piece['radius']
            if radius <= 0:
                raise ValueError('Invalid circle')
            a, perimeter, hull, box, ratio, nv = math.pi*radius**2, 2*math.pi*radius, math.pi*radius**2, 4*radius**2, 1., 0
        else:
            p = Polygon(piece['vertices'])
            if not p.is_valid or p.area <= 0:
                raise ValueError('Invalid polygon')
            lo_x, lo_y, hi_x, hi_y = p.bounds
            w, h = hi_x-lo_x, hi_y-lo_y
            a, perimeter, hull, box = p.area, p.length, p.convex_hull.area, w*h
            ratio, nv = max(w/h, h/w), len(piece['vertices'])
        areas.append(a); weights.append(q); convexity.append(a/hull)
        fill.append(a/box); aspect.append(ratio); complexity.append(perimeter**2/(4*math.pi*a)); vertices.append(nv)
    a, q = np.array(areas), np.array(weights)
    mean = lambda x: float(np.average(x, weights=q))
    result = [float(np.dot(a,q)/sheet), len(a), int(q.sum()), mean(convexity),
              mean(fill), mean(aspect), max(aspect), mean(complexity), mean(vertices),
              float(a.max()/sheet), float(a.std()/a.mean()), float(np.dot(a/np.array(fill),q)/sheet)]
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite input features')
    return result

def screen(payload, out_dir, repeats=5, folds=6):
    """Fit only training cases; all three solver seeds stay together in one case."""
    ids, y = labels(payload['rows'])
    if set(ids) != set(payload['inputs']) or folds < 2 or folds > len(ids) or repeats < 1:
        raise ValueError('Input membership or split configuration invalid')
    start = time.perf_counter()
    x = np.asarray([features(payload['inputs'][c]) for c in ids])
    feature_seconds = time.perf_counter()-start
    current = float(y[:,0].sum()*len(SEEDS))
    oracle_choice = np.argmin(y, axis=1)
    oracle = float(y[np.arange(len(ids)),oracle_choice].sum()*len(SEEDS))
    relative = (y-y[:,[0]]) / np.maximum(y[:,[0]],1.)
    repetitions = []
    prediction_seconds = 0.
    for repeat in range(repeats):
        selections = {n: np.zeros(len(ids), dtype=int) for n in ['training_best', 'extra_trees', 'extra_trees_margin_1pct']}
        splits = []
        for fold, (train, test) in enumerate(KFold(folds, shuffle=True, random_state=20261210+repeat).split(x)):
            assert set(train).isdisjoint(test)
            static = int(np.argmin(y[train].sum(axis=0)))
            model = ExtraTreesRegressor(n_estimators=128, max_depth=4, min_samples_leaf=3,
                                       random_state=20261210+repeat*100+fold, n_jobs=1)
            model.fit(x[train], relative[train])
            t = time.perf_counter(); predictions = model.predict(x[test]); prediction_seconds += time.perf_counter()-t
            for i, pred in zip(test, predictions):
                selections['training_best'][i] = static
                selections['extra_trees'][i] = choose(pred, 0.)
                selections['extra_trees_margin_1pct'][i] = choose(pred, .01)
            splits.append(dict(train=[ids[i] for i in train], test=[ids[i] for i in test]))
        metrics = {}
        for name, selected in selections.items():
            waste = float(y[np.arange(len(ids)),selected].sum()*len(SEEDS))
            delta = y[np.arange(len(ids)),selected]-y[:,0]
            metrics[name] = dict(WA=waste, reduction_percent=100*(current-waste)/current,
                                 input_wins_ties_losses=[int((delta<-.000001).sum()),int((abs(delta)<=.000001).sum()),int((delta>.000001).sum())],
                                 selected={c:METHODS[int(v)] for c,v in zip(ids,selected)})
        repetitions.append(dict(repeat=repeat,splits=splits,metrics=metrics))
    summary = {}
    for name in repetitions[0]['metrics']:
        values=[r['metrics'][name]['reduction_percent'] for r in repetitions]
        summary[name]=dict(mean_reduction_percent=float(np.mean(values)),min_reduction_percent=min(values),max_reduction_percent=max(values),per_repeat=values)
    import sklearn, shapely
    report = dict(status='PASS',kind='EXPLORATORY_OFFLINE_REPLAY_NOT_FRESH_BENCHMARK',
                  inputs=len(ids),solver_seeds=SEEDS,archived_runs=len(payload['rows']),methods=METHODS,
                  current_WA=current,case_mean_oracle_WA=oracle,case_mean_oracle_reduction_percent=100*(current-oracle)/current,
                  case_mean_oracle_choices={c:METHODS[int(v)] for c,v in zip(ids,oracle_choice)},
                  replay=summary,repetitions=repetitions,feature_seconds=feature_seconds,prediction_seconds_all_folds=prediction_seconds,
                  model_parameters=dict(n_estimators=128,max_depth=4,min_samples_leaf=3,n_jobs=1),
                  versions=dict(python=platform.python_version(),numpy=np.__version__,shapely=shapely.__version__,sklearn=sklearn.__version__),
                  limitations=['All geometries are historical tuning/replication inputs, not a new holdout.',
                               'Only 36 input-level samples; folds group all solver seeds by input, not audited shape families.',
                               'Oracle sees true held-out outcomes and is a hindsight ceiling, never a deployable policy.',
                               'Five repetitions reuse the same geometries; they are not 180 distinct inputs.',
                               'No solver was rerun; feature/inference overhead is not charged against archived runs.',
                               'The continuous candidate library was selected in earlier development; this replay is exploratory.'])
    out_dir=Path(out_dir);out_dir.mkdir(parents=True,exist_ok=False)
    (out_dir/'SCREENING.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    lines=['# Exploratory offline algorithm-selection screen','',
           '**Not a fresh hard120 benchmark or evidence of generalization to unseen data.**','',
           f'{len(ids)} historical inputs, {len(payload["rows"])} archived full120 runs; all three seeds remain together.',
           f'Input-wise hindsight oracle: waste reduction {report["case_mean_oracle_reduction_percent"]:.4f}%.','',
           '| Policy | Mean WA reduction vs current | Min / max across repeated CV |',
           '|---|---:|---:|']
    for name,v in summary.items():lines.append(f'| {name} | {v["mean_reduction_percent"]:.4f}% | {v["min_reduction_percent"]:.4f}% / {v["max_reduction_percent"]:.4f}% |')
    lines += ['',*['- '+s for s in report['limitations']]]
    (out_dir/'SCREENING.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    source=Path(a.data);result=screen(json.loads(source.read_text()),a.out)
    print(json.dumps({k:result[k] for k in ['kind','inputs','archived_runs','case_mean_oracle_reduction_percent','replay']},indent=2),flush=True)

if __name__=='__main__':main()
