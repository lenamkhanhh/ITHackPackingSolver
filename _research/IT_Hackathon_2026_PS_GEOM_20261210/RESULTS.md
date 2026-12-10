# Geometry destroy/repair: keep current

**No quality improvement from the geometric operator in this pilot.** At
120s it ties current on all eight case/seed pairs: WA change **0%**. Random
destruction has one loss and seven ties, increasing aggregate WA **1.4174%**.
The release solver remains `research_search / local_feasible`.

All **52/52 runs accepted**; zero native errors. Each shard was independently
rejudged on Kaggle, sealed, downloaded and verified file-for-file with SHA256.
No local solver/test/build ran. Checker, original inputs, baseline sources and
both native binaries are unchanged.

## Paired results

WA change = `100 * (sum(candidate WA) / sum(current WA) - 1)` on matched
case/seed pairs. Negative is better. W/T/L compares complete-kit count.

| Budget / cohort | Candidate | Pairs | W / T / L vs current | WA change |
|---|---|---:|---:|---:|
| 20s / development | warm | 4 | 0 / 4 / 0 | 0% |
| 20s / development | random | 4 | 0 / 4 / 0 | 0% |
| 20s / development | geometry | 4 | 0 / 4 / 0 | 0% |
| 60s / same development | random | 4 | 1 / 3 / 0 | **−3.5418%** |
| 60s / same development | geometry | 4 | 0 / 4 / 0 | 0% |
| 120s / confirmation | random | 8 | 0 / 7 / 1 | **+1.4174%** |
| 120s / confirmation | geometry | 8 | 0 / 8 / 0 | 0% |

The 60s random win was `set_000880`, seed 42: 26 vs 25 kits. Its 120s loss
was on a different input, `set_000926`, seed 42: 30 vs 31. Both budget and
cohort change, so this does not isolate a budget effect. A development win
cannot establish a confirmation win. Candidates were never retuned mid-pilot.

| 120s method | Mean kits | Mean WA, mm² | Mean wall time | Maximum wall time |
|---|---:|---:|---:|---:|
| current | 19.500 | 2,031,522.47 | 110.120s | 110.605s |
| random | 19.375 | 2,060,317.00 | 110.260s | 110.616s |
| geometry | 19.500 | 2,031,522.47 | 110.390s | 111.200s |

Budget is an external hard cap. The unchanged controller reserves time for
validation/output. Timing includes startup, preprocessing, search and writing
output; independent judging is separate. Small runtime differences are not a
proven speed ranking.

## What was exercised

At 120s each destruction method made 33 initialization calls and removed
1,196 items across eight runs. Geometry sampled 4,356 poses. Mean total
destruction/encoding cost per run: geometry 1.289s, random 0.911s. Retained
items remained movable. Sampled poses guide removal but are not injected.
This tests geometric initialization, not fixed-item LNS.

Eight inputs were selected before measuring performance: four kit-area strata,
four development and four separate confirmation inputs, excluding historical
40 IDs. Kit/family fingerprints are disjoint under the quarter-turn test.
Confirmation roots: 42 and 314159. Every case/seed block stays sequential on
one VM, with rotating method order. Two acc4 VMs: Xeon @ 2.00GHz, four logical
CPUs; solver affinity `[0,1,2]`. Python 3.13.16, glibc 2.39, numpy 2.3.5,
shapely 2.1.2, psutil 7.2.2. Allocated T4s provide no solver acceleration.
Acc1 authentication passed; its unused queued batch was cancelled after zero
execution seconds, preserving the notebook.

## Evidence and limits

- [Frozen plan](DATA_PLAN.json), [source/binary hashes](SOURCE_FREEZE.json),
  [data audit](DATA_AUDIT.json), [current upstream data check](UPSTREAM_DATA_CHECK.json).
- [52 scored rows](remote_reports/geom_summary/ROWS.json),
  [Kaggle analysis and diagnostics](remote_reports/geom_summary/SUMMARY.json).
- Six `artifacts/geom{20,60,120}_shard{0,1}` folders retain output, certificates,
  initial layouts, native statistics, logs, execution, judge/rejudge and seals.
  Collection reports are in `remote_reports`.
- [17 passing tests](remote_reports/geom_protocol_green/protocol_green.xml),
  [94% statement coverage](remote_reports/geom_protocol_green/protocol_green_coverage.json),
  [commands](COMMANDS.md), [job ledger](JOBS.json).

Four confirmation inputs / two seeds do not establish a stable distribution-wide
win. Fingerprints miss arbitrary-angle/near duplicates. Data has no circles,
>96-vertex examples or optimum labels. This is not BTC hidden data/hardware
or an official evaluator. The unchanged all-valid checker is stricter than
the new ambiguous per-set violation policy; fully valid counts here are
unaffected. Next investigate [pose injection/localized native repair](NEXT.md)
as separate qualified candidates. No ML/DL/RL was trained by this pilot.
