# Execution record

All tests, geometric audits, solver runs and result analysis execute on Kaggle.
Local Python is used only for file IO, SHA256 verification, Git publication,
metadata parsing and owner-guarded API calls. No local solver/build/test run.

## Qualification and data

Remote initial bundle verified every SHA256 entry and all 1,000 original files.
Single-file `fs_sync` pushes use the destination directory, not a destination
filename; an initial wrong destination left the old stubs in place. Tests
detected this and the files were pushed correctly before qualification.

```bash
python -m coverage run --source=destroy -m pytest test_destroy.py -q --junitxml=green.xml
python -m coverage json -o green_coverage.json
python -m coverage report --fail-under=80
# 9 passed, geometry coverage 88%.
python -m pytest test_protocol.py -q --junitxml=protocol_red.xml
# 6 intended NotImplementedError failures; checkpoint b0e35ea.
python -m coverage run --source=destroy,pilot,audit_data -m pytest test_destroy.py test_protocol.py -q --junitxml=protocol_green.xml
python -m coverage report --fail-under=80
python -m coverage json -o protocol_green_coverage.json
# Final: 17 passed in 11.67s, coverage 94%.
python audit_data.py
# 1,000 original inputs pass, eight cohort files copied without modifications.
python -c 'import pilot; pilot.write(pilot.ROOT/"SOURCE_FREEZE.json",pilot.freeze())'
```

During integration, one concrete failure identified a wrong directory name in
the freeze list (`PS_FIT` versus actual `FIT_FIX`). Corrected before the final
17-test qualification and source freeze. No solver parameters changed.

Worker 1 used its existing qualified virtual environment. Worker 2's plain
`python -m venv /kaggle/working/geomenv` could not bootstrap pip. The existing
venv was completed with the installed official-registry `uv pip install`:

```bash
uv pip install --python /kaggle/working/geomenv/bin/python numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 pytest==9.1.1 coverage==7.15.2 wrapt==1.17.3
chmod +x _research/IT_Hackathon_2026_PS_WARM_20261210/bin/*
```

## Paired runs

Per worker, set `PS_NATIVE_EXE` to `WARM/bin/rebuilt_irregular` and
`PS_WARM_EXE` to `WARM/bin/warm_runner` within the verified bundle. Actual jobs
use absolute paths; `JOBS.json` records account, owner, slot, job and output.

```bash
python pilot.py --budget 20 --shard 0 --output /kaggle/working/geom20_shard0
python pilot.py --budget 20 --shard 1 --output /kaggle/working/geom20_shard1
python pilot.py --budget 60 --shard 0 --output /kaggle/working/geom60_shard0
python pilot.py --budget 60 --shard 1 --output /kaggle/working/geom60_shard1
# 120s launch only after both 60s shards pass the declared validity gate.
python pilot.py --budget 120 --shard 0 --output /kaggle/working/geom120_shard0
python pilot.py --budget 120 --shard 1 --output /kaggle/working/geom120_shard1
python /kaggle/working/summarize.py /kaggle/working/geom_analysis/artifacts --output /kaggle/working/geom_summary
```

Collection uses `fs_sync pull` only after `VERIFIED.json` exists; local
`WARM/verify_collection.py <shard> --plan GEOM/DATA_PLAN.json --report <outside>`
checks exact file inventory and every SHA256 without executing solver code.

## Accounts and source update

Read-only capacity/quota/identity checks used the owner guard. Acc1 token was
replaced manually by the user, then successfully authenticated. Its T4 batch
was accepted but stayed QUEUED for about 30 minutes. Cancelled the exact batch
in its own Kaggle version menu, verified `Cancelled after 0 seconds`; notebook
was preserved. No pilot assigned to acc1.

Two acc4 T4 workers connected; GPU stays unused by the solver. An earlier
acc3 pending-worker cleanup exposed a library fallback deleting ephemeral
notebook refs despite `force=False`; disclosed immediately. No pilot ran on
those sessions, and historical research evidence remains archived. Connected
workers must be stopped through direct in-band `WorkerClient.shutdown()` only,
without the library's destructive fallback.

Drive metadata, raw files and current revision listings fetched through the
connected Drive tool. Office XML and registration Word read-only extraction
were compared against the local 05/12 snapshot. `drive_update/SOURCE_MANIFEST`
pins source bytes; comparison and revision limitations are in `CHANGES.md`.
No Drive document, sharing setting or registration was edited/submitted.

Read-only GitHub checks:

```text
gh api repos/miqua2308/ITHackathon/commits -f per_page=1 --method GET
gh api repos/miqua2308/ITHackathon/commits -f path=train -f per_page=1 --method GET
gh api repos/miqua2308/ITHackathon/git/trees/74dc598ba24ae50e4b483cc6d452a932927db66c?recursive=1
```

The untruncated tree has exactly 1,000 train blobs. Local IO-only verification
computes SHA1 of `blob <byte_length>\0<original_bytes>` and compares every blob
against that pinned current tree. All match; `UPSTREAM_DATA_CHECK.json` records
the heads, dates, counts and tree-metadata SHA256. No data was regenerated.

## Final collection and shutdown

All six shards passed `verify_collection.py`. Analysis ran on Kaggle only,
then `geom_summary` was copied with a SHA256 manifest. Local verification
matched every summary file and the analysis source; 52/52 accepted, no native
errors. Frozen sources and binaries still match after the full pilot.

After collection, direct owner-guarded `WorkerClient.shutdown()` was called
for each exact acc4 session ID. An initial identity assertion refused to act
because local state stores the unversioned kernel ref and version separately;
verified those fields and retried the same two sessions. No deletion fallback
was used. API subsequently confirms both refs COMPLETE, private, version 2.
Receipts are `remote_reports/STOP.json` and `FINAL_RUNTIME_STATUS.json`.

Only new GEOM files, root README and publishing scope are changed. Stage those
paths explicitly, update the package manifest incrementally from the prior
verified snapshot, check the complete Git path set and all changed blobs,
commit/push main, then fetch into the independent bare mirror and verify the
new commit/path set/changed blob hashes. This is IO-only publication, not a
new local solver or test execution. `CHANGED_PATHS.txt` enumerates every path.
