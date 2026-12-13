"""Final evidence audit only; no native solver/build, no locked input access."""
import concurrent.futures,hashlib,json,subprocess
import round2_manage as m
import round2_report


def main():
    state=m.read(m.R/'STATE.json')
    assert state['current']=='complete_failed_gates' and not state['large_passed']
    assert not state['locked_used'] and not state['default_changed']
    assert all(not value['accepted'] for value in state['accepted'].values())
    assert state['dev_used']==dict(R1=1,R2=1,R3=1) and state['val_used']==dict(R1=False,R2=True,R3=False)
    assert not state['confirm46_used']
    for path,digest in state['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    manifest=m.read(m.N/'e2e_engine/e2e26/SOURCES.json')
    assert all(hashlib.sha256((m.N/'e2e_engine'/path).read_bytes()).hexdigest()==digest for path,digest in manifest.items())
    pinned=m.read(m.R/'FIXED_SOLVER.json')['files'];assert all(manifest.get(path)==digest for path,digest in pinned.items())
    counts=dict(R1_DEV1=160,R2_DEV1=160,R2_VAL=98,R3_DEV1=120,LARGE_HOLDOUT=100,LARGE_REFERENCE=66,LARGE_BTC=790)
    rows=[];totals={};runs={}
    for epoch,count in counts.items():
        plan=m.read(m.R/(epoch+'_PLAN.json'))
        current=[json.loads(line) for line in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
        assert len(current)==count and len({(r['case_id'],r['method']) for r in current})==count
        assert {(r['case_id'],r['method']) for r in current}=={(c['id'],method) for c in plan['cases'] for method in plan['methods']}
        assert all(r['seed']==42 and r['budget_seconds']==120 and len(r['cpus'])==3 for r in current)
        assert all(r['split']!='test_locked' for r in current)
        receipts=m.read(m.R/(epoch+'_RECEIPTS.json'))
        assert sum(r['rows'] for r in receipts)==count and all(r['independently_rejudged'] and r['checker_sha256']==state['checker'] for r in receipts)
        totals[epoch]=dict(rows=count,accepted=sum(r['accepted'] for r in current),margin_ok=sum(r['margin']['margin_ok'] for r in current),
            maxwall=max(r['execution']['wall_seconds'] for r in current))
        rows.extend(current)
        for run in m.read(m.R/(epoch+'_RUNS.json')):runs[(run['repository'],run['databaseId'])]=run
    assert len(rows)==1494 and len(runs)==39
    def status(item):
        repo,runid=item
        result=json.loads(m.c.gh_read('run','view',str(runid),'-R',repo,'--json','status,conclusion,attempt,headSha'))
        return dict(repository=repo,run_id=runid,**result)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:statuses=list(pool.map(status,runs))
    assert all(r['status']=='completed' and r['conclusion']=='success' for r in statuses)
    m.write(m.R/'FINAL_RUN_STATUS.json',statuses)
    recovery=m.read(m.R/'LARGE_REFERENCE_HARDWARE_RECOVERY.json')
    assert recovery['recovery_complete'] and recovery['native_executions_before_retry']==0
    assert recovery['original_10_artifact_ids_and_digests_preserved'] and recovery['original_10_start_end_timestamps_preserved']
    round2_report.main()
    for name in ['R1.md','R2.md','R3.md','ROUND2_LARGE.md']:
        assert len((m.N/name).read_text(encoding='utf8').splitlines())<60
    own=[r for r in rows if r['method']!='minh:3']
    audit=dict(evaluation_rows=1494,unique_case_ids=len({r['case_id'] for r in rows}),own_rows=len(own),external_blackbox_rows=33,independently_regraded=True,
        own_valid=sum(r['accepted'] for r in own),own_margin_ok=sum(r['margin']['margin_ok'] for r in own),
        own_empty=sum(r['n']==0 for r in own),own_maxwall=max(r['execution']['wall_seconds'] for r in own),
        phase_totals=totals,runtime_pins_preserved=True,all39_workflows_finished=True,one_setup_only_IO_recovery=True,
        default_unchanged=True,checker_unchanged=True,locked_not_opened=True,large_failed_gates=True,
        no_native_solver_or_build_on_laptop=True)
    m.write(m.R/'FINAL_AUDIT.json',audit)
    print(json.dumps(audit,indent=2))


if __name__=='__main__':main()
