# Execution record

All paths in this stage are under the separately published PackingSolver repo.
The original seven research stages and checker were not edited.

## Local work before remote-only steering

- Read scoped source, benchmark, checker gate and pinned upstream API files.
- Fetch upstream commit b8653b9db56aaf2193118f9ca7dedf0b52f0399c into sources/.
  Enable core.longpaths for the isolated downloaded source checkout after a
  Windows filename-length failure.
- Configure MinGW/Ninja Release build in ZaloAIC/_pswarm_build, CLP off, HiGHS
  on; add only a separate runner target through the CMake project include hook.
  Initial CMake TLS configuration used exported public trusted root certificates
  from the Windows certificate store. No certificate/token secrets were read.
- pytest test_warm.py: seven RED tests before implementation, seven GREEN
  afterward. A paired-plan test was separately run RED before experiment.py.
- Start local build, then stop verified Ninja PID 3568 and 12 descendants
  immediately on user steering. No local full120 benchmark ran.

## Remote-only continuation

- Search accessible filenames on C:, D:, G: for kaggle.md/KAGGLE.md. Only
  experiment-specific Gemma 4 runbooks were found; their scope was not imported.
- Check quota and live sessions on all four configured Kaggle connectors.
- Start CPU sessions, slots 1/2, on connectors account2/account3/account4/account5.
- Transfer a small source/checker/input bundle with fs_sync; verify SHA256.
  Correct the directory-wrapper placement before running any build.
- Use a Python venv without ensurepip; install pinned packages into it through
  the system pip --python option. Preserve the worker's global packages.
- Fetch the exact upstream commit with sparse checkout and a persisted promisor
  remote. A missing-blob checkout was repaired before CMake; test that the root
  CMakeLists exists. Verify the downloaded upstream worktree is unchanged.
- Build PackingSolver_warm_runner and PackingSolver_irregular_main with GCC13
  Release, -j3. Build flags are saved in BUILD_PROVENANCE.json.
- Download official Linux asset 852805707 and verify archive SHA256
  601808ce500adf4130a1430b81b0b0ec4798960b8f0203f9a328fee1c835f379.
- Remote unit suite: 13 pass, warm coverage 90%.
- Unchanged checker/harness suite: first 85 pass/one missing transfer helper;
  copy original build_corpus.py, rerun: 86/86 pass. Checker source unchanged.
- New resume test: one RED/five pass, exposing regrading of a timeout as valid;
  fix resume to rescore with saved execution status. Then 19 tests pass at 86%
  combined coverage. RED/GREEN XML and coverage JSON retained.
- Final suite including actual C++ warm/cold integration: 22 pass; repeat
  unchanged checker/harness suite: 86 pass. Freeze PLAN.json for 40 inputs,
  roots 42/314159/271828, external hard120.
- Package the same sources, inputs, Linux release, custom binary and frozen
  plan on Kaggle; transfer ps_runtime.tar.gz to other workers. Archive SHA256:
  251d7781b2342e9cad98a414a7be22d8a9d502227ef42179b9426d08c8080a10.

## Job log identifiers

Retain failed setup logs as operational evidence; they are not scored solver runs.

- job_1796898776_2b6ec2: initial wrong transfer directory; no build ran.
- job_1796898855_8df66e: venv ensurepip unavailable; no benchmark ran.
- job_1796898911_f5dd2d: environment installed, sparse promisor config missing.
- job_1796898980_a6cc12: repaired source checkout, build/integration PASS.
- job_1796899009_e10480: second-worker unit/environment qualification PASS.
- job_1796899449_0f9a98: development shard0, account2 slot1.

Git checkpoints on codex/packingsolver-full record RED and GREEN evidence.
No global Git settings, parent repository index, credentials, upstream engine,
checker, or old benchmark artifacts were modified.

## Compatibility correction and new account skill

- Actual baseline CLI preflight exposed GLIBC_2.43 requirements in the official
  Linux release; Kaggle has GLIBC2.39. Stop only the owned first development
  process tree, archive its plan/outputs under infrastructure_preflight_1 and
  exclude it. Matched custom cold/warm had worked, but that did not qualify the
  baseline executable. Two new CLI tests reproduced the startup failure.
- Switch current and continuous CLI calls to rebuilt_irregular from the same
  pinned source/build used by the custom runner. All24 tests pass. Refreeze the
  plan and restart all comparisons; no old scores are reused.
- Compatible runtime archive SHA256:
  5c214efdb4658d6733f87718660d4443acbee751ad322f6567fb80604e1c7eb5.
  All workers verify it, execute both native profile smoke tests and verify
  their planned input paths and hashes. The first distributed input-path check
  stopped three coordinator jobs before solver execution; copy the identical
  planned inputs, verify all40 on all8 workers, then resume whole blocks.
- Read the newly created kaggle-orchestrator-5acc skill and its commands/live
  references. Run owner-guard probes in separate processes. Acc1 is rejected,
  acc2–acc5 verified. Query paginated inventories and full worker metadata;
  worker notebooks are private CPU. Record unresolved historical status queries
  without declaring those kernels idle; do not allocate additional sessions.
- audit_results.py has four golden tests, all pass remotely: exact paired
  improvement, tamper/incomplete-schedule rejection and no timeout salvage.

Current development jobs and replacements are recorded in KAGGLE_JOBS.json.

## Completed evaluation and collection

- Four development shards: independent audit then full fs_sync pull and
  verify_collection.py inventory/size/SHA256 checks; 60/60 accepted. Relay only
  results/VERIFIED/manifest to coordinator, run development summary and select
  exactly once: continuous_prior. Freeze selection/source/auditor hashes in
  EVALUATION_FREEZE.json before any main output.
- job_list on all8 existing workers showed no active competing jobs. Push
  SELECTED and freeze; dispatch8 case shards, each preflight checks all source,
  binary, selected config and40 input hashes. All8 preflights pass. Main job IDs
  are in MAIN_JOBS.json; no settings changed during the432-run evaluation.
- Main completed432/432 accepted, no outer timeout, maximum111.475681618s.
  Independently audit each completed shard. Pull full raw artifacts and HOST
  metadata; verify every downloaded file against its remote seal. All12 dev/main
  shard inventories pass:10878 files,3730230293 bytes including their seal files.
- Relay compact main results/VERIFIED/manifest to coordinator; summarize all8
  shards and verify all seven downloaded aggregate/freeze/auditor hashes.
  None of the candidates passes the declared stability gate; recommend current.
- Copy only the43 exact task-owned job logs into per-worker log folders and
  verify their size/SHA manifests. Retain setup failures and excluded pilot;
  no rerun of a bad scored case or late-output salvage occurred.
- Check no active background jobs, then gracefully stop all8 owned workers
  after successful collection. Leave unrelated kernels untouched.
- Local post-steering activity is source/docs/API/fileIO/hash. No local solver,
  training, build or test run was launched.

Handwritten/edited files in this stage: warm.py, warm_runner.cpp,
warm_target.cmake, experiment.py, audit_results.py, capacity_check.py,
make_remote_bundle.py, verify_collection.py, remote_setup.sh, test_warm.py,
test_experiment.py, test_native_integration.py, test_audit.py, .gitignore,
README.md, RESULTS.md, COMMANDS.md, KAGGLE_HANDOFF.md, KAGGLE_JOBS.json,
WORK_IN_PROGRESS.md and MAIN_CONTINUATION.md. Generated frozen plans, selection,
recommendation, summaries, qualification and collection reports are retained.
Every raw artifact is enumerated by its shard artifact_manifest.json. Input
copies are byte-identical to the original40. Immutable upstream source and
local/remote build caches were downloaded/generated separately; no upstream
algorithm source was patched. The original seven research stages are unchanged.
