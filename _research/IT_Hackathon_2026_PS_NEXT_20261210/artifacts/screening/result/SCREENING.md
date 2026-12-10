# Exploratory offline algorithm-selection screen

**Not a fresh hard120 benchmark or evidence of generalization to unseen data.**

36 historical inputs, 432 archived full120 runs; all three seeds remain together.
Input-wise hindsight oracle: waste reduction 1.1565%.

| Policy | Mean WA reduction vs current | Min / max across repeated CV |
|---|---:|---:|
| training_best | 0.0000% | 0.0000% / 0.0000% |
| extra_trees | -0.2473% | -0.6182% / 0.0000% |
| extra_trees_margin_1pct | 0.0000% | 0.0000% / 0.0000% |

- All geometries are historical tuning/replication inputs, not a new holdout.
- Only 36 input-level samples; folds group all solver seeds by input, not audited shape families.
- Oracle sees true held-out outcomes and is a hindsight ceiling, never a deployable policy.
- Five repetitions reuse the same geometries; they are not 180 distinct inputs.
- No solver was rerun; feature/inference overhead is not charged against archived runs.
- The continuous candidate library was selected in earlier development; this replay is exploratory.
