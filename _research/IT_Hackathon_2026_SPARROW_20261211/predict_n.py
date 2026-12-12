"""Predict achieved utilization of the 'current' solver from input features.

Only 40 labelled inputs (3 seeds each, averaged) -> tiny; everything is evaluated with
leave-one-input-out CV (all seeds of an input held out together), alpha selection nested.
Output: analysis/predicted_density.json (all 1000 inputs; meta holds CV report and label stats).
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
ART = HERE.parent / 'IT_Hackathon_2026_PS_WARM_20261210' / 'artifacts'
SHEET = 6000 * 1500
FEATS = ['types', 'pieces_per_kit', 'kit_area_frac', 'conv_wmean', 'conv_min', 'elong_max', 'elong_mean',
         'rect_wmean', 'rect_min', 'largest_share', 'top3_share', 'max_mindim_over_W', 'nv_mean',
         'strip_types', 'bound_gap']  # bound_gap = (plain-tight)/plain
ALPHAS = [0.1, 0.3, 1, 3, 10, 30, 100]


def load_labels():
    rows = []
    for f in glob.glob(str(ART / '*' / 'shard_*' / 'results.json')):
        for r in json.load(open(f)):
            if r.get('method') == 'current' and r.get('utilization') is not None:
                rows.append(dict(case_id=r['case_id'], seed=r['seed'], n=r['n'], util=r['utilization']))
    df = pd.DataFrame(rows)
    return df, df.groupby('case_id').agg(util=('util', 'mean'), n=('n', 'mean'), seeds=('seed', 'count'),
                                          util_sd=('util', 'std')).reset_index()


def design(feat):
    X = feat.copy()
    X['bound_gap'] = (X.bound_plain - X.bound_tight) / X.bound_plain
    for c in ('types', 'pieces_per_kit', 'elong_max', 'elong_mean', 'nv_mean', 'strip_types'):
        X[c] = np.log1p(X[c])
    return X[FEATS].to_numpy(float)


def ridge_fit(X, y, a):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    ym = y.mean()
    w = np.linalg.solve(Z.T @ Z + a * np.eye(Z.shape[1]), Z.T @ (y - ym))
    return lambda Xn: ym + ((Xn - mu) / sd) @ w


def ridge_auto(X, y):
    """Pick alpha by inner leave-one-out (closed-form loops are cheap at n=39)."""
    best, ba = 1e18, ALPHAS[0]
    for a in ALPHAS:
        e = 0.0
        for i in range(len(y)):
            m = np.arange(len(y)) != i
            e += abs(ridge_fit(X[m], y[m], a)(X[i:i + 1])[0] - y[i])
        if e < best:
            best, ba = e, a
    return ridge_fit(X, y, ba), ba


def gbr_fit(X, y):
    from sklearn.ensemble import GradientBoostingRegressor
    m = GradientBoostingRegressor(n_estimators=60, max_depth=2, learning_rate=0.05, subsample=0.8,
                                  random_state=0).fit(X, y)
    return m.predict


def mean_fit(X, y):
    mu = y.mean()
    return lambda Xn: np.full(len(Xn), mu)


def loo(fitter, X, y, extra=None):
    pred = np.zeros(len(y))
    alphas = []
    for i in range(len(y)):
        m = np.arange(len(y)) != i
        out = fitter(X[m], y[m])
        if isinstance(out, tuple):
            out, a = out
            alphas.append(a)
        pred[i] = out(X[i:i + 1])[0]
    return pred, alphas


def main():
    feat = pd.read_csv(HERE / 'analysis' / 'features.csv')
    raw, lab = load_labels()
    d = lab.merge(feat, on='case_id')
    print(f'labelled inputs {len(d)} (rows {len(raw)}), seeds/input {d.seeds.value_counts().to_dict()}')
    X, y = design(d), d.util.to_numpy()
    kit_per_util = SHEET / d.kit_area.to_numpy()  # kits = util * SHEET / kit_area
    ub_util = d.bound_tight.to_numpy() * d.kit_area.to_numpy() / SHEET
    ratio = y / ub_util  # efficiency vs tight bound

    res = {}

    def rec(name, pred):
        err = np.abs(pred - y)
        res[name] = dict(mae_util=float(err.mean()), mae_kits=float((err * kit_per_util).mean()),
                         rmse_util=float(np.sqrt(((pred - y) ** 2).mean())),
                         corr=float(np.corrcoef(pred, y)[0, 1]) if pred.std() > 0 else 0.0)
        print(f'{name:26s} MAE util {res[name]["mae_util"]:.4f}  MAE kits {res[name]["mae_kits"]:.2f}  '
              f'RMSE {res[name]["rmse_util"]:.4f}  corr {res[name]["corr"]:.2f}')

    # per-seed noise floor: mean abs deviation of a seed from the input mean
    sd = raw.merge(lab[['case_id', 'util']], on='case_id', suffixes=('', '_m'))
    noise = float((sd.util - sd.util_m).abs().mean())
    print(f'seed noise (mean |seed - input mean|): {noise:.4f}')
    res['seed_noise_util'] = noise

    p, _ = loo(mean_fit, X, y); rec('baseline_mean', p)
    p, al = loo(ridge_auto, X, y); rec('ridge_util', p); res['ridge_util_alphas'] = al
    # ridge on efficiency ratio y/bound
    pr = np.zeros(len(y))
    for i in range(len(y)):
        m = np.arange(len(y)) != i
        f, _ = ridge_auto(X[m], ratio[m])
        pr[i] = f(X[i:i + 1])[0] * ub_util[i]
    rec('ridge_ratio_to_bound', pr)
    pb = np.array([ratio[np.arange(len(y)) != i].mean() * ub_util[i] for i in range(len(y))])
    rec('mean_ratio_x_bound', pb)
    try:
        p, _ = loo(lambda A, b: gbr_fit(A, b), X, y); rec('gbr_util', p)
    except Exception as e:
        print('sklearn unavailable', e)

    cands = [k for k in res if isinstance(res[k], dict) and k not in ('baseline_mean',)]
    best = min(cands, key=lambda k: res[k]['mae_util'])
    print('best by LOO MAE (selected on the same 40, mildly optimistic):', best)
    res['selected'] = best

    # final fit on all 40 and predict all 1000
    XA = design(feat)
    ubA = feat.bound_tight.to_numpy() * feat.kit_area.to_numpy() / SHEET
    if best == 'ridge_util':
        f, a = ridge_auto(X, y); pa = f(XA); res['final_alpha'] = a
    elif best == 'ridge_ratio_to_bound':
        f, a = ridge_auto(X, ratio); pa = f(XA) * ubA; res['final_alpha'] = a
    elif best == 'mean_ratio_x_bound':
        pa = ratio.mean() * ubA
    elif best == 'gbr_util':
        pa = gbr_fit(X, y)(XA)
    else:
        pa = np.full(len(XA), y.mean())
    pa = np.clip(pa, 0.3, ubA)
    # simple feature correlations with util (Spearman) on the 40
    from scipy.stats import spearmanr
    corr = {c: float(spearmanr(d[c], d.util)[0]) for c in feat.columns if c != 'case_id' and d[c].nunique() > 1}
    corr['bound_gap'] = float(spearmanr(X[:, FEATS.index('bound_gap')], y)[0])
    corr['ub_util(tight bound util)'] = float(spearmanr(ub_util, y)[0])
    res['label_stats'] = dict(spearman_vs_util=corr, util_mean=float(y.mean()), util_sd=float(y.std()),
                              ratio_to_tight_mean=float(ratio.mean()), ratio_sd=float(ratio.std()))
    out = {r.case_id: dict(density=round(float(d_), 4), n_pred=round(float(d_ * SHEET / r.kit_area), 2),
                           n_bound_tight=int(r.bound_tight), n_bound_plain=int(r.bound_plain))
           for r, d_ in zip(feat.itertuples(), pa)}
    meta = dict(model=best, n_labelled_inputs=len(d), cv=res,
                note='density = predicted utilization (kits*kit_area/(L*W)) of the current solver; '
                     'clipped to [0.3, tight bound]; 40 labels only, treat as a rough prior.')
    json.dump(dict(meta=meta, predictions=out), open(HERE / 'analysis' / 'predicted_density.json', 'w'), indent=1)
    print('pred density over 1000: min %.3f mean %.3f max %.3f' % (pa.min(), pa.mean(), pa.max()))
    for c, v in sorted(corr.items(), key=lambda kv: -abs(kv[1]))[:10]:
        print(f'  spearman {c:28s} {v:+.2f}')
    print('util mean %.3f sd %.3f; efficiency vs tight bound mean %.3f sd %.3f' % (y.mean(), y.std(), ratio.mean(), ratio.std()))


if __name__ == '__main__':
    main()
