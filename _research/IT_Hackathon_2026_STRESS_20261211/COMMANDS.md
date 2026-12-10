# Execution record

All tests, corpus generation, geometric review, solver runs and statistical
analysis run on Kaggle. Local work is source editing, file copies, hashes,
read-only API inspection and Git. Full kernel inventories and remaining quota
were checked for acc4/acc5 before requesting at most two slots per account.
Inventories include unresolved historical statuses; they are not proof that
every unrelated notebook is idle. Known managed worker refs were private and
complete before allocation.

## RED then GREEN

`pytest test_stress.py -q --junitxml=red.xml` on acc5/slot1: five intended
NotImplementedError failures. Source/XML/SHA were collected and committed on
main before implementing the corpus and runner.

```bash
uv venv /kaggle/working/stressenv
uv pip install --python /kaggle/working/stressenv/bin/python numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 pytest==9.1.1 coverage==7.15.2 wrapt==1.17.3
chmod +x ../IT_Hackathon_2026_PS_WARM_20261210/bin/*
# Explicit PS_NATIVE_EXE/PS_WARM_EXE point to the frozen Linux binaries.
python -m coverage run --source=corpus,stress_run -m pytest test_stress.py -q --junitxml=green.xml
python -m coverage report --fail-under=80
python -m coverage json -o green_coverage.json
```

Six pass, 221 statements / three uncovered. Corpus built and reviewed during
qualification, then source/corpus hashes sealed. Source, witnesses, negatives,
QA and test evidence downloaded and verified before benchmark launch.

The qualification worker verifies the frozen solver/checker identities and
entire corpus QA hash list before every run. Fresh workers also verify the
complete qualified transfer bundle SHA256 list before launch. No benchmark
uses old train files incidentally present in the transfer bundle.

## Benchmark

```bash
python stress_run.py --shard 0 --shards 4 --output /kaggle/working/stress120_shard0
# Analogous commands for shards 1, 2, 3 on the worker assigned in JOBS.json.
```

Budget is always 120, roots always 42/314159, methods always current/geometry.
The old `benchmark_fair.run_process` and `scored_verdict` enforce timeout and
failure scoring. Old GEOM `execute` and `seal` perform timed calls and fresh
independent rejudging. The new runner changes source/input roots only, not
the geometry engine, checker or controller parameters.

## Allocation observations

acc5 slot1 initially reported RUNNING before its tunnel accepted connections;
after handshake propagation a real terminal worked and qualification began.
acc4 slots1/2 and acc5 slot2 initially QUEUED; no duplicate restart was pushed.
The running worker is not oversubscribed while awaiting independent workers.
The T4 allocation runs CPU algorithms; no GPU speedup is claimed.

One read-only SDK log-stream lookup on each acc4 queued version returned 404;
it yielded no explicit numeric session ID. No guessed ID, notebook deletion,
or destructive `kaggle_down` fallback is used for cancellation.

## Independent CPU draft worker

acc1/khanhss had no active-event badge before start, token owner/quota verified.
Its existing cancelled version-1 helper was opened as an interactive draft,
accelerator None selected, and the existing script executed. This is a new
CPU case-shard assignment, not a retry of the waiting acc4/acc5 GPU jobs.
UI confirmed Running and the worker's boot/tunnel/state markers. The committed
batch status remains cancelled and does not describe this live draft.

The client initially cleared its old local session because it consulted the
cancelled batch. Restored the exact existing RPC session using the authenticated
private helper configuration in memory and the freshly published owner state;
verified its live ping and terminal before persisting the equivalent client
state. Used public `WorkerClient(session_override=...)`, never restarted the
batch. Credential values and raw bootstrap source are not written to project
files or Git. One automatic full-page tool observation exposed bootstrap text
in this private tool transcript; later UI observations are scoped to controls.

CPU image defaults to Python 3.13.18; the experiment environment explicitly
uses 3.13.16 and identical package pins. Verified all 1,134 qualified bundle
hashes, nine previous GEOM tests including native repair, and source/corpus
gates before assigning shard 2. CPU host reports Xeon @ 2.20GHz, GPU VM's CPU
reports Xeon @ 2.00GHz; every input's four runs stay on its assigned host.
No cross-host absolute speed comparison is claimed.

## Six-decimal correction: RED then GREEN

The statement's INPUT-coordinate maximum of six decimal places was found
missing from v1 qualification. Parser-only review accepted those inputs.
Preserved frozen v1 and all raw runs. Commits `82e473f` / `23b5077` contain
failing precision and corrective-runner contracts; `03a5c02` contains GREEN
implementation, v2 corpus, fresh QA and hashes before corrective benchmarking.

```bash
python -m pytest test_format_v2.py -q --junitxml=precision_red.xml
# Second RED locks corrective case-block behavior before run_v2 exists.
python -m coverage run --source=corpus,stress_run,format_v2,run_v2 -m pytest test_stress.py test_format_v2.py -q --junitxml=precision_green.xml
python -m coverage report --fail-under=80
python -m coverage json -o precision_green_coverage.json
```

Final qualification: 10 passed in 3.51s, 303 statements / 4 uncovered (98.68%).
Exact XML/coverage/source snapshots are in `remote_reports/precision_*`.
Three corrected inputs are rerun as entire method/seed blocks on their
original hosts; no outcome-based selection. All other nine input hashes match.

```bash
# acc5 slot1, existing frozen bundle_red; explicit native binary paths as before
python run_v2.py --case rotated_chiral --output /kaggle/working/stress_v2_rotated_chiral
python run_v2.py --case star128 --output /kaggle/working/stress_v2_star128
# acc1 CPU draft, existing bundle_green, same experiment Python 3.13.16
python run_v2.py --case star256 --output /kaggle/working/stress_v2_star256
```

All three collection seals are PASS, four accepted runs each. Corrective job
IDs and output folders are in JOBS.json. Old raw data is never overwritten.

## Final verification and analysis

After timed execution completed, uploaded all seven collected raw folders to
`/kaggle/working/stress_analysis/artifacts` on acc5. SHA/seal/source membership
verified before any aggregation. These commands call no solver:

```bash
python finalize_v2.py /kaggle/working/stress_analysis/artifacts --output /kaggle/working/stress_final
python analyze.py /kaggle/working/stress_final --plan v2/DATA_PLAN.json --output /kaggle/working/stress_final_summary
```

First command PASS: 36 unchanged-input v1 + 12 fresh v2, 12 quarantined v1;
fresh indexed/exhaustive rejudge for all 48. Second command: 48/48 accepted,
2 wins/22 ties/0 losses, aggregate WA -1.4280512873%. No native attempt
`error` fields among the primary rows. Kept thin reports plus canonical
manifests/lineage and all raw actual executions; omitted duplicated canonical
raw copies because the finalizer reconstructs them exactly in content.

Local commands are file-IO/hash verification only (not tests):

```text
python _research/IT_Hackathon_2026_PS_WARM_20261210/verify_collection.py <each raw folder> --plan <v1 or v2 DATA_PLAN.json> --report <outside raw folder>
python _research/IT_Hackathon_2026_STRESS_20261211/verify_primary_collection.py
git status/diff/log/ls-files/ls-tree/cat-file/write-tree/commit/push/fetch
gh repo view; gh api repos/lenamkhanhh/ITHackPackingSolver/branches
```

Seven raw collections: 1,764 files / 16,230,566 bytes. Thin analysis collection:
165 files with its own collection SHA manifest. Environment acc5 collected;
standalone CPU metadata packaging encountered a local directory issue and was
not retained. CPU preflight remains documented by console-derived
CPU_QUALIFICATION.json and frozen source/run records; do not call that a JUnit
artifact or a round-trip-verified standalone CPU metadata file.

Both completed workers acknowledged direct `WorkerClient.shutdown()` after
required raw results were verified. acc5 slot1 API subsequently COMPLETE.
The acc1 interactive CPU VM still needs UI Stop Session; worker process shutdown
alone does not prove VM termination. Chrome's other extension UI blocks further
automation. acc4 two queued helpers and unreachable acc5 slot2 remain unassigned;
no guessed cancellation identifier, duplicate submission, or notebook-deletion
fallback. Latest sanitized states: remote_reports/CLEANUP.json.

Publication changes are listed individually in CHANGED_PATHS.txt relative to
the prior published commit e7941e2; historical source/engine/checker blobs must
match that base exactly. Index-only manifest updated incrementally, changed
Git blobs verified by SHA256, unchanged blobs by their base OIDs; private/main
rechecked and pushed tree verified through an independent bare fetch.
