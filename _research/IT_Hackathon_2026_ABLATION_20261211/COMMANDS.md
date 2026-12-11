# Execution and changes

All tests/native calls/benchmark/statistics run on Kaggle. Local commands are
source/doc editing, file copies/SHA256, owner-guarded read-only capacity/API
checks, notebook allocation and Git. No local solver, test or build.

## Design / source

`PROTOCOL.json` and `DATA_PLAN.json`: 108 hard120 runs, roots and four unchanged
stress-v2 inputs predeclared. Four treatments share the existing `warm.solve`
native runner and schedule rule; current is a separate twelve-run bridge.
No edits to existing checker/controller/geometry/native source or binaries.

## RED / GREEN on acc5 CPU

```bash
uv venv --python 3.13.16 /kaggle/working/abenv
uv pip install --python /kaggle/working/abenv/bin/python numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 pytest==9.1.1 coverage==7.15.2 wrapt==1.17.3
chmod +x ../IT_Hackathon_2026_PS_WARM_20261210/bin/*
python -m pytest test_ablate.py test_protocol.py -q --junitxml=ablation_red_final.xml
python -m coverage run --source=ablate,bench -m pytest test_ablate.py test_protocol.py ../IT_Hackathon_2026_PS_GEOM_20261210/test_destroy.py -q --junitxml=ablation_green_final.xml
python -m coverage report --fail-under=80
python -m coverage json -o ablation_coverage_final.json
```

Explicit `PS_NATIVE_EXE`/`PS_WARM_EXE` point to frozen Linux binaries in the
bundle. Final RED: seven intended NotImplementedError failures; collected XML
and source checkpoint before implementing. An initial harness attempt lacked
the source-freeze fixture; retained its XML, created the actual frozen manifest,
then reran the same relevant tests. Final **16 passed in 6.06s**, 74 statements,
nine uncovered (87.84%). GREEN source/XML/coverage SHA verified after download
and committed before benchmark launch (`091cb9a`).

Separate analysis test fixtures never enter solver data. Two runtime RED tests,
then two GREEN tests / 100% statement coverage on spare logical CPU 3:

```bash
taskset -c 3 python -m pytest test_analysis.py -q --junitxml=analysis_red.xml
taskset -c 3 python -m coverage run --source=analysis -m pytest test_analysis.py -q --junitxml=analysis_green.xml
```

## Workers / capacity

Owner/remaining allowance checked for acc1/2/3/5; acc4 excluded from every call.
Paginated inventories retained outside published scope because they include
unrelated notebooks. Initial scanner failed after listing when an absent helper
metadata request returned 403; a contained read-only recovery retained that
metadata failure separately rather than discarding the completed inventory.
Historical unresolved statuses remain unknown; no claim that all notebooks are
idle. Managed refs/privacy and their own current status checked separately.

Acc5 slots 1/2 are CPU VMs, four logical CPUs, Xeon @2.20GHz, Python3.13.16,
glibc2.39. One timed solver per VM, affinity `[0,1,2]`. Slot2's complete 83-file
GREEN transfer bundle and old/new source/corpus gates passed before assignment.
Slot1 was qualified in place; final source freeze checked before every run.
Auxiliary analysis QA/metadata reads use `taskset -c 3` while timed work runs.

Acc1/2/3 requested one independent CPU worker each after preflight; currently
QUEUED and unassigned. No duplicate retry, GPU allocation, quota rotation or
acc4 operation. The acc1 CLI printed UnicodeEncodeError *after submission*;
queried existing state with `python -X utf8 ... status -s 1` and identified the
already queued v2/session, without resubmitting. Browser-assisted optional
acc1 CPU allocation was blocked by another Chrome extension UI; the two healthy
VMs continued. Exact latest ownership/assignment/status is in `JOBS.json`.

## Timed execution

After partial outputs, added a descriptive removal-type audit. New synthetic
composition contract first failed on Kaggle, then **three analysis-core tests
passed / 40 statements at 100% coverage**. This posthoc metadata audit does not
change any predeclared contrast/bootstrap, solver, seed, data, timing or selection.
It recovers removed counts by type from `initial_n × quantity − retained items`.
Do not interpret equal deletion counts as matched type/area or pure spatial effect.

Sealed shards are archived on spare CPU3 and downloaded as already compressed
files; local extraction validates every target path stays inside this stage's
artifact folder and rejects links. Archive SHA plus every raw file/manifest/seal
is checked locally. Checkpoint archives stay ignored; raw verified files publish.

```bash
python bench.py --shard 0 --shards 6 --output /kaggle/working/ablation120_shard0
# Analogous shards 1..5; always hard120 and pinned source/data.
```

Slot1 runs shard0 then2 then4; slot2 runs shard1 then3 then5. Successor jobs wait
for predecessor's PASS/18-run seal before starting another timed child. Each
case/root's full four-treatment block plus applicable current reference stays
sequential on one host. Method order was fixed before outputs were observed.

## Collection / final analysis

```text
python _research/IT_Hackathon_2026_PS_WARM_20261210/verify_collection.py <raw-shard> --plan _research/IT_Hackathon_2026_ABLATION_20261211/DATA_PLAN.json --report <outside-raw>
```

The above local command is only inventory/bytes/SHA verification. On Kaggle,
after collecting all six sealed shards:

```bash
python collect_analysis.py <all-six-artifacts> --output <fresh-directory>
```

This verifies exact planned task keys, source/input identities, 120s/three-CPU
settings, raw inventory and seals; fresh indexed/exhaustive scoring must match
the original deadline-preserving rows. First native input/target/cap/seed/
executable and initial item count are audited per block. Complete data required;
invalid/timeout rows score zero and remain included. Bootstrap and contrasts
were declared/tested before completion, not chosen after seeing winners.

Publication uses explicit paths and incremental SHA seals against the prior
published `7a22a0f`; unchanged historical solver/checker/binary blobs are checked
against that base. Only private/main is used; no notebook deletion fallback.

Final execution: 108/108 accepted; six raw collections / 3,674 files /
59,103,441 bytes. `verify_collected.py` performs only local file-IO validation:
all raw hashes, analysis collection manifest, original per-run rows, declared
block metadata, fresh verdicts and old/new source identities. Block ID is added
by the driver after the original per-run row file is written, so it is checked
against the immutable schedule instead of assumed present in that earlier file.

Both acc5 workers acknowledged direct shutdown after verified collection.
Acc1 queued v2 was cancelled in its authenticated Active Events menu; UI showed
Cancelled and zero Active Events, notebook preserved. Acc2/3 remain unassigned
QUEUED pending cleanup. Acc4 excluded throughout. Review of upstream current
v1.2.0 commit `5a4fbfc` found non-deleting cancellation for new `direct` sessions,
while queued commit workers still fall back to `kernels_delete`; the installed
runtime is 1.0.1. No global runtime upgrade or deletion performed in this task.
