# Continuous native baselines and partial-layout warm start

Status: COMPLETE. All492 planned runs passed the unchanged checker and external
hard120 deadline; all12 immutable shards were rejudged, collected and SHA256
verified. Keep current (research_search/local_feasible). Warm-start increased
primary waste by1.6486%; no candidate passed the three-root stability gates.
Read RESULTS.md and FINAL_VERIFICATION.json for the final verdict.

This stage keeps the original checker, geometry conversion, input bytes, 1 mm
spacing, 1e-6 mm checker epsilon, no mirroring, and external 120 second budget.
All computation moved to Kaggle CPU workers after the user requested that the
laptop stop doing builds/tests/benchmarks. The local build was stopped before
any full120 benchmark started. Final publication guidance is in
../../docs/REPRODUCIBILITY.md; temporary handoff notes were removed after completion.

## Methods

| Method | Native execution | Search policy |
|---|---|---|
| current | Compatible CLI build of pinned upstream source | Unchanged research_search/local_feasible controller |
| continuous_prior | Same CLI binary, automatic engines, open-dimension-x | One uninterrupted call, target density prior 0.82 |
| continuous_upper | Same CLI binary, automatic engines, open-dimension-x | One uninterrupted call, area upper-bound target |
| ladder_cold | New thin C++ runner calling upstream local_search directly | Same 24/48 second target ladder, null initial layout |
| ladder_warm | Exact same C++ runner and parameters as ladder_cold | Pass the best valid layout from this run as a partial initial solution |

All controllers retain a checked valid incumbent and reserve eight seconds.
Continuous calls request the remaining time minus an additional two-second
subprocess allowance. The outer unchanged harness includes interpreter startup,
input conversion, search, internal checking, and output writes in hard120.
Independent scoring occurs after the timed run. Late or invalid output is not
salvaged. Three logical CPUs are pinned per run.

The C++ runner adds no new geometry or search algorithm. It uses upstream
SolutionBuilder and local_search(initial_solution) at commit
b8653b9db56aaf2193118f9ca7dedf0b52f0399c. Warm/cold therefore share build flags,
preprocessing and API path. Their difference tests layout reuse; comparison to
the current controller also includes the direct API path/preprocessing differences.

The downloaded official Linux release requires GLIBC 2.43; Kaggle provides
GLIBC 2.39. Its failed startup pilot is archived and excluded from performance
comparisons. All scored CLI runs use rebuilt_irregular from the same pinned
source and GCC13 library used by the warm/cold runner. All 24 integration/unit
tests pass, including actual CLI runs for both native objectives.

## Frozen comparison

Exactly the same 40 historical input JSONs: four development and 36 evaluation.
Root seeds 42, 314159 and 271828 have disjoint native attempt ranges.

- Development: 4 x 3 x 5 methods = 60 runs. Choose continuous_prior or
  continuous_upper by summed scored WA, then mean wall time.
- Evaluation: 36 x 3 x 4 methods = 432 runs. Always include current, the chosen
  continuous baseline, ladder_cold and ladder_warm, even if warm looked weak
  in development.
- Every complete case/seed block stays on one worker; methods run sequentially
  with rotated ordering. Shard by case, never by method. Eight workers are
  available for evaluation. No two methods share a VM concurrently.
- Preserve completed blocks on resume. Archive an interrupted block and rerun
  its whole method set. Keep timeout/failure scoring even when a late output
  would otherwise pass geometric checks.
- A candidate is recommended only if every primary output is accepted, pooled
  WA decreases, wins exceed losses at every root seed, and losses are at most
  three per seed. Compare warm against matched cold before attributing gains
  to warm start.

These are tuning/replication results on historical inputs, not unseen test
performance. Three seeds are repetitions, not three times as many unique data.
Linux measurements are not merged with earlier Windows measurements.

## Evidence and reproduction

remote_reports/ contains qualification and frozen plan copies. Initial remote
qualification: 24 new tests pass, 86% statement coverage (warm 90%, experiment
83%); unchanged checker/harness tests 86/86 pass. Actual-native integration
tests verify partial initial item counts, insertion of missing items, matched
cold initialization, and full-layout reuse. Sources are kept separate from
artifacts/. Duplicate transfer bundles and temporary coordination notes were
removed after collection; the measured Linux binaries are retained in bin/.

`remote_setup.sh` documents the pinned source build and Linux release digest
verification. The same binary/runtime package is distributed to all workers;
RUNTIME_SHA256.json and BUILD_PROVENANCE.json accompany it. The Linux release
archive is pinned by asset ID and SHA256, not only the mutable latest URL.

On a configured worker:

```bash
cd /kaggle/working/ps
source native_env.sh
P=/kaggle/working/psenv/bin/python
E=_research/IT_Hackathon_2026_PS_WARM_20261210
$P $E/experiment.py run --phase development --shard 0 --shards 4
# Gather all four development shards, then freeze selection once:
$P $E/experiment.py select
# Distribute SELECTED.json unchanged to every worker:
$P $E/experiment.py run --phase main --shard 0 --shards 8
```

Do not execute the long jobs locally. Read COMMANDS.md for the execution log.
