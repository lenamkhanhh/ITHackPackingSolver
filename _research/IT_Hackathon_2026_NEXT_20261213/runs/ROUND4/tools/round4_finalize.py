"""Final evidence/guard checks and scoped private publication; never benchmarks."""
import argparse,concurrent.futures,datetime,hashlib,json,subprocess
import round4_manage as m


def verify():
    state=m.read(m.R/'STATE.json');assert state['current']=='quality_stopped_VAL' and state['VAL_passed'] is False
    assert state['dev_used'] and state['val_used'] and not state['large_used'] and not state['locked_used'] and not state['default_changed']
    assert state['smoke_completed'] and state['smoke_passed'] and state['native_ISA_completed']
    runtime_proof={}
    for epoch,count in [('V4_DEV1',280),('V4_VAL',98)]:
        rows=[json.loads(s) for s in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
        plan=m.read(m.R/(epoch+'_PLAN.json'));assert len(rows)==count
        assert {(r['case_id'],r['method']) for r in rows}=={(c['id'],name) for c in plan['cases'] for name in plan['methods']}
        assert all(r['accepted'] and r['margin']['margin_ok'] and r['budget_seconds']==120 and r['seed']==42 and len(r['cpus'])==3 for r in rows)
        assert all(r['execution']['wall_seconds']<=110 for r in rows)
        receipts=m.read(m.R/(epoch+'_RECEIPTS.json'));assert len(receipts)==6 and sum(v['rows'] for v in receipts)==count and all(v['independently_rejudged'] for v in receipts)
        commit=state['epochs'][epoch]['source']['public_commit']
        evaluated=json.loads(subprocess.check_output(['git','show',commit+':e2e26/SOURCES.json'],cwd=m.B))
        selected=['lib/m_arch/round4_solver.py','lib/m_arch/e2e_solver.py','lib/m_check/checker.py','budget31v2/native/sparrow_deadline',
            'lib/m_warm/bin/rebuilt_irregular','e2e26/tune_configs/selected.json','e2e26/tuned-native/sparrow_tuned_plain']
        assert all(hashlib.sha256(subprocess.check_output(['git','show','HEAD:'+name],cwd=m.B)).hexdigest()==evaluated[name] and
            hashlib.sha256((m.N/'e2e_engine'/name).read_bytes()).hexdigest()==evaluated[name] for name in selected)
        runtime_proof[epoch]=dict(evaluated_commit=commit,unchanged_runtime_files={name:evaluated[name] for name in selected})
    m.write(m.R/'FINAL_RUNTIME_SHA_PROOF.json',runtime_proof)
    runs=[]
    for p in [(m.c.RUNS/'ROUND3/V3_DEV1_RUNS.json'),m.R/'V4_DEV1_RUNS.json',m.R/'V4_VAL_RUNS.json']:
        runs.extend(m.read(p))
    runs.extend([m.read(m.R/'SMOKE_INITIAL_PREFLIGHT_FAILURE.json')['run'],m.read(m.R/'SMOKE_RUNS.json'),
        m.read(m.R/'SMOKE_ISA_INITIAL_HARNESS_FAILURE.json')['run'],m.read(m.R/'SMOKE_ISA_RUNS.json')])
    def one(run):
        info=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha,url']))
        assert info['status']=='completed'
        failures={m.read(m.R/f)['run']['databaseId'] for f in ['SMOKE_INITIAL_PREFLIGHT_FAILURE.json','SMOKE_ISA_INITIAL_HARNESS_FAILURE.json']}
        expected='failure' if run['databaseId'] in failures else 'success'
        assert info['conclusion']==expected
        return dict(repository=run['repository'],run_id=run['databaseId'],**info)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:statuses=list(pool.map(one,runs))
    m.write(m.R/'FINAL_ACTIONS_STATUS.json',statuses)
    for path,digest in state['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    assert hashlib.sha256((m.B/'lib/m_check/checker.py').read_bytes()).hexdigest()==state['checker']
    assert hashlib.sha256((m.N/'e2e_engine/lib/m_check/checker.py').read_bytes()).hexdigest()==state['checker']
    metadata=json.loads(subprocess.check_output(['gh','repo','view','lenamkhanhh/ITHackPackingSolver','--json','isPrivate,defaultBranchRef,url']))
    assert metadata['isPrivate'] and metadata['defaultBranchRef']['name']=='main'
    state.update(current='stopped_round4_complete',completed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),no_round5=True)
    m.write(m.R/'STATE.json',state)
    m.write(m.R/'FINAL_VERIFICATION.json',dict(quality_rows=378,independent_quality_receipts=12,quality_DEV_pass=False,quality_VAL_pass=False,
        quality_large_runs=0,synthetic_cases=8,native_ISA_supplement=1,original_fixture_failure_solver_executions=0,
        all_owned_workflows_terminal=True,default_unchanged=True,checker_unchanged=True,locked_used=False,
        native_ISA_pass=state['native_ISA_passed'],smoke_all_pass=m.read(m.R/'SMOKE_SUMMARY.json')['all_passed'],private_repo=metadata))
    print(json.dumps(dict(verified=True,workflows=len(statuses),private_repo=metadata['url'])),flush=True)


def publish():
    state=m.read(m.R/'STATE.json');assert state['current']=='stopped_round4_complete'
    paths=[m.R,m.c.RUNS/'ROUND3',m.N/'e2e_engine',m.N/'CODEX_E2E.md',m.c.RUNS/'E2E_SOURCE.json',m.c.RUNS/'E2E_SYNC.json',
        m.c.RUNS/'PROPOSAL_NOTES.md',m.c.PRIVATE/'README.md',m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND3_REPORT.md',
        m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND4_REPORT.md']
    relative=[p.relative_to(m.c.PRIVATE).as_posix() for p in paths]
    existing=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=m.c.PRIVATE,text=True).splitlines();assert not existing,existing
    subprocess.run(['git','add','--',*relative],cwd=m.c.PRIVATE,check=True,capture_output=True)
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=m.c.PRIVATE,text=True).splitlines()
    assert all(any(s==p or s.startswith(p+'/') for p in relative) for s in staged)
    check=subprocess.run(['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check'],cwd=m.c.PRIVATE,capture_output=True,text=True)
    assert check.returncode==0,check.stdout[:1500]
    key=(m.c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip()
    scan=subprocess.run(['git','grep','--cached','-l','--fixed-strings','-f','-','--',*relative],cwd=m.c.PRIVATE,input=key+b'\n',capture_output=True)
    assert scan.returncode==1,'Private artifact key found in staged content'
    subprocess.run(['git','commit','-m','research: close Round4 with failed VAL gate and verified synthetic edge cases'],cwd=m.c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=m.c.PRIVATE,check=True)
    local=subprocess.check_output(['git','rev-parse','HEAD'],cwd=m.c.PRIVATE,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=m.c.PRIVATE,text=True).split()[0];assert local==remote
    print(json.dumps(dict(private_commit=local,pushed=True,staged_files=len(staged))),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['verify','publish']);a=p.parse_args();globals()[a.action]()
