# Kaggle job-queue orchestrator

`../orchestrate.py` (local) keeps up to 6 CPU workers busy (acc1/acc2/acc3, slots 1 and 2). Each worker runs
`../queue_run.py` on a chunk of up to 10 jobs. Each job is one bench-identical timed run (120 s, 3 pinned CPUs,
or 4 for `*_w4*` and `portfolio`) followed by the checker. Interactive workers die after about 40-46 min. The
orchestrator therefore collects results every 4 min (every 90 s near the end of a worker's life). When a worker
dies, its uncollected jobs go back to the queue (max 3 attempts, then `failed`), and the worker is relaunched
through `up` with a fresh capacity check (cached for 20 min).

## Files
- `jobs.json`: the full job list, in priority order. Each entry is `{job_id, phase, case_id, seed, method}`.
- `add_jobs.json`: drop box for new jobs, picked up every loop. It is merged into `jobs.json` (unknown job_ids only)
  and then renamed to `add_jobs.<ts>.merged.json`.
- `state.json`: resumable state (jobs, chunks, workers, capacity cache).
- `status.json`: current summary (`jobs_done/jobs_total`, `by_status`, per-worker state/age/chunk).
- `rows.jsonl`: one bench row per finished job (deduped by job_id, plus `worker` and `chunk`).
- `orch.log`: every action. `stdout.log`: interpreter crashes only.
- `collected/<worker>/<chunk>/q.tgz` and `x/`: the raw pulled outputs (output.json, metrics, execution, judge, row, process.log).
- `chunks/<chunk>.json`: the job file pushed to the worker (remote: `qjobs/`, output in `qout/<chunk>/`).

## Add jobs (no restart needed)
Write a JSON list to `orch/add_jobs.json` (write it to a temp name first, then rename it, so it is never read half-written):
```json
[{"job_id": "dev4__set_000181__42__slattice", "phase": "dev4", "case_id": "set_000181", "seed": 42, "method": "slattice"}]
```
`phase` must be a key of `bench.PHASES` (it selects the case list). `method` must be accepted by `bench.command`.
Jobs from `add_jobs.json` go to the end of the queue. The order of `jobs.json` sets the priority for pending jobs,
and it is re-read every loop. To put jobs earlier, insert or move them in `jobs.json`: write the new list to a temp
file, then rename it over `jobs.json`. Jobs that are already assigned or done are not affected.

Code changes reach the workers automatically. Before every worker setup, and before every chunk assignment, the
orchestrator rebuilds `bundle/sparrow_bundle.tar.gz` (`stage_bundle.py`) when any staged source is newer than the
bundle. A worker whose bundle is older is set up again (push, then a sha256 check) before it gets its next chunk.

## Status
`cat orch/status.json`, `tail orch/orch.log`, `wc -l orch/rows.jsonl`.

## Stop
`touch orch/STOP`. Threads exit after their current step, and remote chunks keep running until those workers die.
To resume, delete `STOP` and start the orchestrator again. Busy chunks are picked up from `state.json`.
Start it detached (it survives the launching shell) with:
```
powershell -NoProfile -Command "Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='cmd /c \"\"C:\Users\HP\AppData\Local\Programs\Python\Python314\python.exe\" orchestrate.py >> orch\stdout.log 2>&1\"'; CurrentDirectory='D:\Code\Code\AIO\Code\ZaloAIC\_publish\packingsolver\_research\IT_Hackathon_2026_SPARROW_20261211'}"
```
The PID is written to `orch.log` ("orchestrator start pid=..."). The orchestrator exits by itself once every job is `done` or `failed`.
