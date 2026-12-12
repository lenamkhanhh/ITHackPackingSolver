# Bounds, features and density prior (1000 train inputs, 40 labels)

Reproduce: `python features.py` (about 3 min, one core), `python predict_n.py`, `pytest test_bounds.py`.
All inputs are 6000 x 1500; no circle pieces occur (11593 polygon types in total).

## Input distribution (features.csv)
- Types per input 6..16 (median 12); pieces per kit 9..40 (median 25); kit area 0.20e6..1.35e6 mm2, i.e. 2.2%..15% of the sheet (median 4.7%).
- Plain bound floor(L*W/kit_area): 6..44 kits, median 21, mean 22.5.
- Area-weighted convexity 0.81..0.95 (median 0.89); min convexity median 0.83 (25% quantile 0.417, so a quarter of inputs have a strongly concave type).
- Rectangularity (area / min rotated rectangle) area-weighted 0.66..0.90, median 0.73.
- Max elongation of a type: 2.2..28 (median 19); 71% of inputs contain at least one strip-like type (aspect >= 8, rectangularity >= 0.8), up to 6.
- Largest type's share of kit area 0.12..0.87 (median 0.33); top-3 share median 0.73.
- Max min-dimension / W: 0.07..0.17, so no type is thicker than a quarter of the sheet height.

## Bound tightness
- (a) gap-inflated area bound (pieces buffered by 0.5 mm in an (L+1)x(W+1) sheet): reduces the plain bound in 361/1000 inputs, always by exactly 1 kit (mean 0.36 kits, 1.5% relative on average). Never more than 1.
- (b) per-type bounds (buffered area per type, inscribed-disc/Oler bound with strip refinement): reduce the plain bound in 0/1000 inputs. They are valid but never bind here because no type is thicker than W/4, so the thickness argument has nothing to say. Combined min(a, b) = (a): 361/1000 reduced by 1.
- On the 40 labelled inputs the tight bound exceeds the kits found by 'current' by 4.2 kits on average (range 1.0..7.7, seed-averaged); no input reaches the bound. The bound is therefore not what limits the solver; the bound-vs-achieved gap (about 18% of the tight bound in utilization terms, efficiency 0.815 +/- 0.025) is.

## Labels ('current', 40 inputs x 3 seeds)
- Utilization 0.743..0.812, mean 0.780, sd across inputs 0.019. Mean absolute deviation of one seed from its input mean is 0.0020, so seed noise is small relative to the input-to-input spread. Kits 5..36.
- Spearman correlation with utilization (n=40): conv_wmean +0.65, rect_wmean +0.57, rect_min +0.44, conv_min +0.43, nv_max -0.39, elong_mean -0.26, max_mindim_over_W -0.22, elong_max -0.22, largest_share +0.18, bound_plain +0.17. Inputs with strip-like types: mean util 0.777 (25 inputs) vs 0.786 (15 inputs), a small difference. With 40 points, |rho| below about 0.3 is not distinguishable from noise.

## Predicted density (predict_n.py, analysis/predicted_density.json)
Leave-one-input-out CV (the 3 seeds of an input held out together; ridge alpha chosen by inner LOO, i.e. nested), MAE:

| model | MAE utilization | MAE kits |
|---|---|---|
| predict training mean | 0.0163 | 0.36 |
| ridge on 15 standardized features | 0.0121 | 0.26 |
| gradient boosting (60 trees, depth 2) | 0.0122 | 0.24 |
| ridge on efficiency vs tight bound | 0.0172 | 0.34 |
| mean efficiency x tight bound | 0.0199 | 0.43 |

The ridge model (alpha 30, strongly regularized) is saved; it improves on the constant by about 26% in MAE (CV correlation 0.54). The model was chosen among 5 candidates on the same 40 labels, so the reported 0.0121 is mildly optimistic.

Honest reading: 40 labels, utilization has sd 0.019, so the whole achievable gain over predicting about 0.78 everywhere is about 0.004 in utilization (about 0.1 kit). Predicted density over all 1000 inputs spans 0.746..0.810 (mean 0.781), clipped to [0.3, tight-bound utilization]. Treat it as a prior for the ladder's initial target, not a precise forecast; extrapolation to inputs outside the labelled feature range (labelled bound range 6..43 matches the full set) is untested. The kits-MAE is small only because kit counts are small (median 21).
