# PackingSolver: remote-only continuation

User steering: stop local CPU build/tests/benchmarks because the laptop is hot;
continue baseline + warm-start work on Kaggle, parallel where available.

Local Ninja PID 3568 was verified by its working directory
`D:\Code\Code\AIO\Code\ZaloAIC\_pswarm_build`, then it and its 12 child
processes were stopped. No other project processes were targeted. No full120
benchmark had started locally. After that point, local work is source editing,
small file copies/hashes, remote control, and reports only.

Four CPU workers were provisioned through the configured account2/account3
connectors, two slots per account. Each initially reports four logical CPUs;
evaluation reserves exactly three. Account quota and session state were checked
before provisioning. GPU is unnecessary for this native CPU solver.

Build on one worker, verify cold/warm actual-native tests, then distribute the
same compiled artifacts. Every case/seed block includes every compared method
on the same worker. Keep the original checker bytes and original 40 input
bytes, and use the unchanged external hard120 harness. Run current controller
again on Linux; do not combine its new scores/times with old Windows runs.

Three root seeds: 42, 314159, 271828 (disjoint native attempt ranges).
Development: 4 cases x 3 seeds x 5 methods. Freeze the better continuous native
baseline by summed scored WA, then mean wall. Evaluation: the other 36 cases x
3 seeds x current, chosen continuous baseline, matched cold ladder, warm ladder.
Report all methods and failures; do not discard a weak warm-start result.

Filename search covered accessible files on C:, D: and G:, including hidden
files. Several `KAGGLE.md` files were found under Gemma 4 experiment folders,
but no general `kaggle.md` runbook was found. The latest Gemma runbook is scoped
to that experiment (account1-only, no more jobs) and is not applied to this
separately authorized PackingSolver benchmark. No credentials were opened.

The new `kaggle-orchestrator-5acc` skill was found under
`C:/Users/HP/.codex/skills/kaggle-orchestrator-5acc/SKILL.md` and applied.
Owner-guard probes verified acc2 through acc5. Acc1's current token was rejected;
no session was allocated there. `KAGGLE_JOBS.json` records the live allocation,
job IDs, source/input hashes, private-worker metadata and collection policy.
Authenticated full worker metadata confirms privacy; list results omit privacy
fields and must not have their default false values interpreted as public.

The new C++ runner calls the pinned upstream `local_search` API with a partial
`Solution`; it does not patch the upstream search or geometry. The matched
cold runner calls the same API with a null initial solution. The official
Linux release requires newer GLIBC than Kaggle. Its initial failed startup
pilot is excluded; current/continuous use the compatible CLI build of the same
pinned source and library. The unchanged checker, data and budget are retained.
Upstream commit: b8653b9db56aaf2193118f9ca7dedf0b52f0399c.
