"""Verify and publish only the explicitly authorized frozen5C validation/audits."""
import concurrent.futures,datetime,hashlib,json,subprocess
import round5_manage as m


def finish():
    s=m.read(m.R/'STATE.json');cs=s['components']['5C'];val=m.read(m.R/'V5_5C_VAL_SUMMARY.json')
    assert s['5C_VAL_exception']['authorized'] and cs['val_used'] and not s['locked_used'] and not s['default_changed']
    cohorts=['val','reference','btc'] if val['passed'] else ['val']
    assert s['stop_required']
    if not val['passed']:assert not cs['audits']
    else:assert all(cs['audits'][cohort]['completed'] for cohort in ['reference','btc'])
    proof={};runs=[];total_rows=0
    frozen=m.assert_frozen_5C()
    for cohort in cohorts:
        epoch='V5_5C_'+cohort.upper();p=m.read(m.R/(epoch+'_PLAN.json'))
        rows=[json.loads(t) for t in (m.R/(epoch+'_ROWS.jsonl')).read_text().splitlines()]
        assert len(rows)==len(p['cases'])*len(p['methods'])
        assert {(r['case_id'],r['method']) for r in rows}=={(case['id'],name) for case in p['cases'] for name in p['methods']}
        assert p['candidate_components']==['dense'] and p['frozen_DEV_source']=='8ebda977861c3098f3f4cdca06cf7b3696e1bf9b'
        assert all(case['split']!='test_locked' for case in p['cases'])
        assert all(r['seed']==42 and r['budget_seconds']==120 and len(r['cpus'])==3 for r in rows)
        assert all(len({(r['hostname'],tuple(r['cpus'])) for r in rows if r['case_id']==case['id']})==1 for case in p['cases'])
        receipts=m.read(m.R/(epoch+'_RECEIPTS.json'));assert sum(r['rows'] for r in receipts)==len(rows) and all(r['independently_rejudged'] for r in receipts)
        pinned=s['epochs'][epoch]['source']['public_commit']
        manifest=json.loads(subprocess.check_output(['git','show',pinned+':e2e26/SOURCES.json'],cwd=m.B))
        assert all(manifest.get(k)==v for k,v in frozen.items())
        proof[cohort]=dict(cases=len(p['cases']),rows=len(rows),receipts=len(receipts),runtime_unchanged=True,source=pinned,
            independently_regraded=True,kit_CI=m.read(m.R/f'5C_EXCEPTION_{cohort.upper()}_INTERPRETATION.json')['kit_delta_sum_CI95'])
        runs+=m.read(m.R/(epoch+'_RUNS.json'));total_rows+=len(rows)
    def status(run):
        x=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha,url']))
        assert x['status']=='completed' and x['conclusion']=='success'
        return dict(repository=run['repository'],run_id=run['databaseId'],**x)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:statuses=list(pool.map(status,runs))
    for path,digest in s['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    assert hashlib.sha256((m.B/'lib/m_check/checker.py').read_bytes()).hexdigest()==s['checker']
    assert not s['components']['5B']['val_used']
    s.update(exception_completed=True,stop_required=True,next_decision_required=False,
        current='completed_5C_exception_stopped',completed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),new_direction_allowed=False)
    s['unconditional_win_claim']=False;m.write(m.R/'STATE.json',s)
    m.write(m.R/'5C_EXCEPTION_FINAL_VERIFICATION.json',dict(cohorts=proof,rows=total_rows,runtime_frozen=True,checker_unchanged=True,production_default_unchanged=True,
        locked_used=False,local_repair_implemented=False,public_repositories_created=0,owned_workflows_terminal=statuses,unconditional_win_claim=False,
        effective_VAL_gate='Explicituser totaldelta>0,worstloss<=2,valid/margin/wall110; CIreported, notusedtoclaimwin',finished=True))
    path=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md';text=path.read_text(encoding='utf8')
    text+='\nĐã hoàn tất ngoại lệ đúng số lượt được duyệt và dừng; không triển khai phá–sửa cục bộ hoặc mở hướng mới.\n'
    assert len(text.splitlines())<60;path.write_text(text,encoding='utf8',newline='\n')
    readme=m.c.PRIVATE/'README.md';raw=readme.read_bytes();old=next(line for line in raw.splitlines() if line.startswith('**Vòng 5'.encode()))
    label='VAL không qua điều kiện ngoại lệ, đã dừng' if not val['passed'] else 'đã chạy xong VAL và hai tập đối chiếu, đã dừng'
    new=('**Vòng 5 (14/12): '+label+'.** [Báo cáo và CI](./docs/khanh/CODEX_E2E_ROUND5_REPORT.md). Bản 5C giữ nguyên từ DEV; checker/mặc định không đổi, locked chưa mở.').encode()
    readme.write_bytes(raw.replace(old,new,1))
    log=dict(commands=['plan5Cval/package/dispatch/watch/collect/analyze','IfVALqualifies:planreference/package/dispatch/watch/collect/analyze;thenplanbtc/package/dispatch/watch/collect/analyze',
        'round5_exception_report.py val/reference/btc ascompleted','frozenruntime Gitblob equality against8ebda97 beforedispatch and afterresults','Independentregrade, exact canonical case/methodsets, samehostpairs, seed42,CPU3,budget120; fullnative work onActions only',
        'Finalscopedwhitespace/keyscan,privatevisibility,commit/push andremotemainSHA'],
        changed=['Evaluation plan/gate metadata','case-sharding runner/workflow and operator tools','private report/README/rows/receipts'],
        not_changed=['Packing algorithm,config andnative binaries fromDEV','checker/margin threshold','default solve.py','locked data'],additional_design=False)
    m.write(m.R/'5C_EXCEPTION_EXECUTION_LOG.json',log)
    for name in ['round5_manage.py','round5_analyze.py','round5_watch.py','round5_exception_report.py','round5_exception_finish.py']:
        (m.R/'tools'/name).write_bytes((m.B.parent/name).read_bytes())
    repo=json.loads(subprocess.check_output(['gh','repo','view','lenamkhanhh/ITHackPackingSolver','--json','isPrivate,defaultBranchRef']));assert repo['isPrivate'] and repo['defaultBranchRef']['name']=='main'
    paths=[m.R,m.N/'e2e_engine',m.c.RUNS/'E2E_SOURCE.json',m.c.RUNS/'E2E_SYNC.json',path,readme]
    rel=[p.relative_to(m.c.PRIVATE).as_posix() for p in paths]
    assert not subprocess.check_output(['git','diff','--cached','--name-only'],cwd=m.c.PRIVATE).strip()
    subprocess.run(['git','add','--',*rel],cwd=m.c.PRIVATE,check=True,capture_output=True)
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=m.c.PRIVATE,text=True).splitlines();assert all(any(k==p or k.startswith(p+'/') for p in rel) for k in staged)
    check=subprocess.run(['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check'],cwd=m.c.PRIVATE,capture_output=True);assert check.returncode==0,check.stdout[:1000]
    key=(m.c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip()
    scan=subprocess.run(['git','grep','--cached','-l','--fixed-strings','-f','-','--',*rel],cwd=m.c.PRIVATE,input=key+b'\n',capture_output=True);assert scan.returncode==1
    subprocess.run(['git','commit','-m','research: finish frozen5C exception evaluation and stop without promotion'],cwd=m.c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.version=HTTP/1.1','push','origin','main'],cwd=m.c.PRIVATE,check=True)
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=m.c.PRIVATE,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=m.c.PRIVATE,text=True).split()[0];assert sha==remote
    print(json.dumps(dict(commit=sha,pushed=True,stopped=True,cohorts=proof,rows=total_rows)),flush=True)


if __name__=='__main__':finish()
