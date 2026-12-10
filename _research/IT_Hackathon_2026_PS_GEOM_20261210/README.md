# Geometry-directed destroy / repair pilot

Completed: **52/52 runs accepted**. At 120s geometry ties current on all eight
pairs (WA improvement 0%); random increases WA 1.4174%. Keep current.
[Results and limits](RESULTS.md).

## What changes

`current` delegates to the unchanged `research_search / local_feasible` solver.
`warm` delegates to the previously benchmarked `ladder_warm` runner. Two new
methods alter only the initial certificate passed to that same warm runner:

- `random`: remove `min(40, ceil(15% * placed_items))`, at least one item,
  using a seeded random sample.
- `geometry`: sample poses of the type with largest convex-hull area times
  demand. Use a spatial index to identify blocking items; prefer poses with
  at most the removal allowance, then less blocking area and fewer blockers.
  Remove blockers first and nearby items to fill the same allowance.

Both start from this run's independently validated incumbent, preserve rigid
transforms, and allow native search to move every retained item. This is a
partial warm initialization, **not fixed-item LNS**. The sampled pose guides
removal only; it is not injected as a new placement. The engine implementation,
target controller, 24/48s caps, reserve, checker and binaries are unchanged.
Sampling uses four quarter-turns; native repair still supports arbitrary
rotation. Circle approximations and buffers affect selection only, never the
final checker or output geometry. Geometric sampling has a 0.75s elapsed
cutoff; certificate encoding and initial spatial-index setup can exceed it.
All of this work is included in the external solver wall deadline.

Operator seed is root seed + 1,000,000 + repair attempt index. Search and timing
cutoffs can still produce variation with the same seed across machines.

## Predeclared experiment

Original data stays byte-for-byte unchanged. `DATA_AUDIT.json` validates all
1,000 inputs and fingerprints geometry; `DATA_PLAN.json` selects eight fresh
inputs in four kit-area strata without consulting performance. Four are
development and four confirmation. All eight are distinct from the historical
40 by file and the implemented geometry-family fingerprint.

| Budget | Inputs | Methods | Root seeds | Runs |
|---|---:|---|---|---:|
| 20s | 4 development | current, warm, random, geometry | 42 | 16 |
| 60s | same 4 development | current, random, geometry | 42 | 12 |
| 120s | 4 confirmation | current, random, geometry | 42, 314159 | 24 |

Total: 52 runs, 3,920 seconds of aggregate solver budget before judging and
overheads. Advance after the entire preceding tier is accepted; keep candidate
parameters fixed, including negative results. Twenty/sixty-second outcomes
cannot establish the outcome at 120 seconds. Four confirmation inputs are a
pilot, not evidence of a stable win across the contest distribution.

Two independent Kaggle VMs process case shards. Every method/root-seed block
stays sequential on the same VM, each solver pinned to the same three logical
CPUs. Method order rotates across cases/seeds. GPU provision is only runtime
allocation: the C++ solver uses CPU and receives no GPU speedup.

## Data quality limits

All 1,000 inputs pass the unchanged parser. Raw files, canonical kits and
families are each unique under this fingerprint. Canonicalization covers
translation and proper quarter-turns at 1e-6 mm quantization, cyclic vertex
start, but not arbitrary rotation, redundant collinear vertices or near
duplicates. Family identity ignores quantity; kit identity includes it.
No circles, no polygons above 96 vertices, no optimum labels. Suitable for
this pilot; insufficient to guarantee hidden-test coverage or DL training
labels. No augmentation or source repairs were performed.

`UPSTREAM_DATA_CHECK.json` also compares every original file's Git blob hash
against the current public repository tree at `74dc598…`, checked 10/12.
All 1,000 still match; the latest train commit is `7eab067…` on 03/12.
The recent Drive statement/rules update did not replace these train files.

## Verification and reproduction

`test_destroy.py` and `test_protocol.py`: 17 passing tests on Kaggle, including
actual native repair with a reduced certificate, full original-data audit,
deadline-failure scoring and the complete harness/rejudge/seal path with toy
process fixtures. Statement coverage 94% overall (geometry 88%, pilot 100%,
audit 98%). Evidence in `remote_reports/geom_protocol_green`.

Set `PS_NATIVE_EXE` and `PS_WARM_EXE` to the pinned Linux binaries in the WARM
stage. Use Python 3.13, numpy 2.3.5, shapely 2.1.2, psutil 7.2.2. Qualification:

```bash
python -m coverage run --source=destroy,pilot,audit_data -m pytest test_destroy.py test_protocol.py -q
python -m coverage report --fail-under=80
# DATA_PLAN and SOURCE_FREEZE are already frozen. Use a new output directory.
python pilot.py --budget 20 --shard 0 --shards 2 --output /path/new-shard
```

The committed `SOURCE_FREEZE.json` pins both binaries, old/new sources,
checker, harness and cohort. Source and input hashes are checked before every
run. The unchanged hard-deadline harness scores late valid output as failure.
Independent post-run rejudging and SHA256 manifests seal every completed shard.
Existing output folders are never overwritten. Interrupted case/seed blocks
must be preserved separately and rerun in full; there is no automatic resume
or selective reuse of the best failed attempt.

The [Drive comparison](drive_update/CHANGES.md) records the 7–8 December BTC
updates. The unchanged checker is a strict internal all-valid gate, not a
new official evaluator for the revised per-set violation policy.
