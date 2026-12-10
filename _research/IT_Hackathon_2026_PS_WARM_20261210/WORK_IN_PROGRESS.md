# Continuation checkpoint

FINAL: COMPLETE. All492 runs finished; all12 shards rejudged and received with
matching inventory/size/SHA256. Main432/432 accepted; max111.475681618s.
No candidate passes the predeclared stability gate; keep current. Warm increases
WA1.6485886355%, cold0.3164617705%, continuous_prior18.0279686677%.
All8 owned workers received graceful shutdown after verified collection.
RESULTS.md, MAIN_RESULTS.md, FINAL_VERIFICATION.json and RECOMMENDED_SOLVER.json
are authoritative. Instructions below are execution history, not pending work.

Task: compare strong continuous native baselines and partial-layout warm start against unchanged current controller. Keep checker, same40 data and hard120; three roots42/314159/271828. User then required remote-only computation and explicitly requested the new Kaggle five-account skill.

Local repo: D:/Code/Code/AIO/Code/ZaloAIC/_publish/packingsolver. New stage: _research/IT_Hackathon_2026_PS_WARM_20261210. Current local commit f598262, branch codex/packingsolver-full. No new-stage GitHub push yet. Do not edit frozen warm.py/experiment.py/native.cpp or previous checker/core files during the benchmark.

Kaggle skill: C:/Users/HP/.codex/skills/kaggle-orchestrator-5acc/SKILL.md, already read commands and live references. Acc1 owner-guard rejects token; use existing acc2–5 two CPU slots each. All eight workers authenticated metadata-confirmed private CPU; owner guards match. Historical unresolved status queries are retained in remote_reports/capacity; do not declare those idle or allocate more sessions. KAGGLE_JOBS.json holds allocation/hashes but update its development job rows from the table below if stale.

Remote root everywhere /kaggle/working/ps; Python /kaggle/working/psenv/bin/python. Source native_env.sh sets PS_NATIVE_EXE=newstage/bin/rebuilt_irregular, PS_WARM_EXE=newstage/bin/warm_runner. All share exactly one compatible GCC13 build of upstream b8653b9db56aaf2193118f9ca7dedf0b52f0399c. Official Linux release required GLIBC2.43 while Kaggle has2.39; failed startup pilot archived/excluded under artifacts/infrastructure_preflight_1 (already pulled locally). Two CLI tests exposed it; after switch24 tests pass +86 unchanged checker/harness +4 auditor tests. Baseline source/current Python unchanged; do not merge Linux measurements with old Windows scores.

Compatible archive transfer/ps_runtime_v2.tar.gz SHA256 5c214efdb4658d6733f87718660d4443acbee751ad322f6567fb80604e1c7eb5. Runtime bundle omitted newly copied experiment/inputs initially; all40 planned paths and SHA were then copied from identical deep/inputs and verified on all8 workers. Three failed coordinator jobs stopped before solver execution; replacements below. Source freeze unchanged. BUNDLE_SHA manifest inside runtime predates compatibility patch; RUNTIME_SHA is authoritative for that runtime. Fix final packaging metadata without changing frozen algorithm/code.

Development jobs (15 runs each, 60 total, four original dev cases, all5 methods, all3 seeds):

- acc2 slot1 shard0: job_1796899746_4b1b88
- acc2 slot2 shard1: job_1796900291_3ff788
- acc3 slot1 shard2: job_1796900292_825fcd
- acc3 slot2 shard3: job_1796900292_662d41

Development is COMPLETE: 60/60 accepted, independently rejudged, all4 full shard folders pulled and inventory/size/SHA verified locally. Compact results/VERIFIED/manifest for shards1/2/3 were relayed to acc2s1 coordinator. Summarize and select completed exactly once: continuous_prior selected over continuous_upper. It was worse than current on development; cold and warm tied current in all12 repeats. See DEVELOPMENT_RESULTS.md and SELECTED.json. Do not reselect or tune.

MAIN IS RUNNING on all8 existing private CPU workers. SELECTED.json and EVALUATION_FREEZE.json were distributed unchanged, all8 job lists showed no active jobs before dispatch, all8 main jobs printed EVALUATION_PREFLIGHT_PASS. Main source/audit freeze was written before any evaluation output. Each36evaluation x3seeds x4methods gives432 runs total; shard by case, not method. Four or five cases per worker; maximum60 runs (~110minutes). Methods sequential in same three-CPU group per case/seed, rotated order. No second benchmark job on the same worker concurrently. Source/helper paths are fixed by plan; restart preserves completed blocks and archives/reruns interrupted whole blocks. Do not restart completed main blocks or alter any frozen code.

After main: independently audit each immutable shard, manifest-verify collection locally, relay compact results/VERIFIED/manifest to coordinator for summary. auditor must have identical source hash across workers (already pushed audit_results.py everywhere); test_audit.py ran4PASS on acc4s1. Final aggregate expects all36 cases x3 roots x4 methods and predeclared gates. No claims from selected winners or three seeds as extra unique inputs. Do not tune after reading main. If no candidate passes every-root gate, keep current recommendation; compare warm directly with matched ladder_cold before attribution.

Collect all task-owned artifacts/logs/provenance before stopping workers; leave unrelated kernels alone. Preserve failed infrastructure pilots and startup logs but exclude from quality totals. Return exact improvement or regression and limits. Update README/COMMANDS/KAGGLE_JOBS/recommendation. Reconcile root PUBLISH_MANIFEST if committing new files so existing root verifier does not misrepresent HEAD; original seven-stage snapshot remains byte-identical. Do not run local benchmarks/tests/builds. Source/docs/API/fileIO/hash are permitted locally; main computation and auditing on Kaggle.

