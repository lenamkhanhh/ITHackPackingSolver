# Matched initialization ablation · hard120

**Complete: 108/108 accepted and freshly rejudged indexed/exhaustive.** On twelve needles seeds, current/cold mean 63 kits, warm 66.583, random 66.500, geometry 67.250. Reusing a layout explains most of the observed gain; geometry−warm averages +0.667 kits but its paired bootstrap 95% interval [0,1.333] includes zero. Keep current as the real-input default. [Results, all seeds, mechanism and limitations](./RESULTS.md).

Experiment requested after stress v2 found needles 63→68 with the complete geometry variant. Checker, geometry operator, native binaries and previous data remain byte-identical. Geometry's mean gain is now +4.25 across twelve roots; the previous +5 was not universal.

## Treatments

| Method | Native engine | Initial layout |
|---|---|---|
| cold | Frozen Linux `warm_runner` | none |
| warm | Same `warm_runner` | entire same-run valid incumbent |
| random | Same `warm_runner` | remove min(40, ceil(15% items)), at least one, uniformly |
| geometry | Same `warm_runner` | same removal count, old geometry-selected subset |
| current, reference only | Previous current adapter/binary | previous current behavior |

The first four use the exact existing `warm.solve` controller and engine settings. Only initialization changes. `ablate.py` adds the missing cold treatment; other modes delegate to the original operator. Retained items stay movable, so this is not fixed-item LNS. No code modification to original solver/operator/checker/binary.

Same **time allocation rule**, not forced equal realized native seconds: up to eight calls, caps 24s/24s/48s thereafter, remaining-time clipping, eight-second reserve; external process tree hard120. Preparation/geometry/checking count inside wall budget. Early success can allow more targets; call counts/target sequences are recorded as part of the mechanism, not normalized away.

Telemetry `worker_seconds` includes native invocation/decode overhead, not pure C++ CPU time. Random/geometry report their initialization-hook time; zero/missing hook telemetry for warm/cold does not imply zero preparation cost. Total process wall time remains the budget metric.

## Predeclared data and comparisons

108 runs: needles × 12 roots × (four treatments + current reference) = 60; three controls (`mixed_curves`, `concave`, `max30_40`) × four roots × four treatments = 48. Inputs are byte-identical copies by reference from the reviewed stress v2 corpus. No augmentation or new optimum labels.

Roots: `42,314159,271828,7,19,73,101,2027,12345,65537,104729,999983`; controls use the first four. Four-treatment method order rotates, each occupies each position three times on needles; current is inserted at a rotating fifth position. Complete input/root blocks stay sequential on one VM and are never split across machines. Six predetermined shards, 18 runs each. One timed child per VM, three logical CPUs `[0,1,2]`; analysis/test work while benchmarking is pinned to spare CPU 3. No acc4, no local solver/test/build.

Contrasts: matched cold−current (runner/adapter bridge), warm−cold (reuse), random−warm (remove pieces), geometry−random (selection), geometry−warm and total geometry−current. Means telescope along this declared path, but adaptive trajectories/interactions prevent treating the path as a unique allocation of causal percentages. First-call native input/target/cap/seed/executable and initial item counts are audited to isolate the initial treatment.

Seed-bootstrap intervals use 10,000 joint paired root-seed resamples, analysis seed 20261211. They describe stochasticity on this already observed single needles input, not uncertainty across the train population. Three controls are descriptive checks; no tuning or post-result input/seed selection. Missing blocks prevent final analysis; invalid/timeout runs stay scored failures, never dropped.

## Gates / artifacts

Checker SHA256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`; old strict internal gate, not BTC certification. V2 reviews/precision gate and original source freeze are checked before every timed run. Each raw shard is rejudged/sealed; final collection verifies inventory/SHA and indexed/exhaustive agreement.

Kaggle RED→GREEN: **16 tests pass**, 74 statements / 9 uncovered (**87.84%**, rounded 88%); includes real native repair plus matched-controller/error/source-tamper/CLI/protocol checks. Analysis core separately: three tests pass at 100% statement coverage, with synthetic unit fixtures kept out of benchmark data. The third test covers an exploratory, posthoc audit of removed piece types, added after partial results; the predeclared contrasts/bootstrap and all solver code remain unchanged. Collector coverage is not included in that percentage; it verifies the actual complete collection at final execution. Evidence is under `remote_reports`; local activity is source editing, copies/hashes, API and Git only.

The two removal policies match item count, not removed type/area composition. The exploratory audit checks this from retained certificates. Therefore geometry−random estimates the whole selection policy (location, type and area), not a pure spatial-locality effect; a later type-matched random control would be needed to separate those attributes.

`DATA_PLAN.json` / `PROTOCOL.json` lock design; `SOURCE_FREEZE.json` locks solver path; `JOBS.json` records actual allocation; `bench.py` executes; `analysis.py` computes predeclared contrasts; `collect_analysis.py` verifies/rejudges the six collections before aggregation.

From this directory on the qualified Kaggle environment:

```bash
export PS_NATIVE_EXE="$PWD/../IT_Hackathon_2026_PS_WARM_20261210/bin/rebuilt_irregular"
export PS_WARM_EXE="$PWD/../IT_Hackathon_2026_PS_WARM_20261210/bin/warm_runner"
chmod +x "$PS_NATIVE_EXE" "$PS_WARM_EXE"
python bench.py --shard 0 --shards 6 --output /kaggle/working/ablation120_shard0
# Analogous shards 1–5; one timed child per VM.
python collect_analysis.py <all-six-artifacts> --output <fresh-analysis-directory>
```
