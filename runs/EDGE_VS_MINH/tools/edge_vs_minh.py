"""One-use edge robustness operator; no solver changes, no quality datasets."""
import argparse,hashlib,importlib.util,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path
import manage_e2e as c
B=c.ROOT;P=c.PRIVATE;R=P/'runs/EDGE_VS_MINH';N=c.RUNS.parent
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8',newline='\n')
def env():return dict(os.environ,MVP_ARTIFACT_KEY=(P/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
def crypt(src,dst,decrypt=False):subprocess.run(['openssl','enc',*(['-d'] if decrypt else []),'-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(src),'-out',str(dst),'-pass','env:MVP_ARTIFACT_KEY'],env=env(),check=True,capture_output=True)
def guard():
    plan=read(R/'PLAN.json')
    for path,digest in plan['own_manifest'].items():assert sha(P/'_research'/path)==digest,path
    assert sha(B/'lib/m_check/checker.py')==plan['checker_sha256']
    assert sha(P/'_research/IT_Hackathon_2026_FINAL_20261213/solve.py')==plan['own_default_sha256']

def prepare():
    assert not (R/'PLAN.json').exists()
    R.mkdir(parents=True,exist_ok=True)
    source=B/'e2e26/round4/smoke.py';spec=importlib.util.spec_from_file_location('old_edge_fixtures',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    fixtures=module.fixtures();old=[json.loads(x) for x in (c.RUNS/'ROUND4/SMOKE_ROWS.jsonl').read_text().splitlines()];oldhash={x['case_id']:x['input_sha256'] for x in old}
    payload=B/'edge_payload';payload.mkdir();inputs=payload/'inputs';inputs.mkdir();cases=[]
    for i,case in enumerate(fixtures):
        raw=json.dumps(case['data'],allow_nan=False).encode()
        if hashlib.sha256(raw).hexdigest()!=oldhash[case['id']]:
            dest=B.parent/'edge_downloads'/f'old-{i}';dest.mkdir(parents=True,exist_ok=True)
            subprocess.run(['gh','run','download','49159003394','-R','lenamkhanhh/geo-sweeps','-n',f'smoke-{i}','-D',str(dest)],check=True,capture_output=True)
            crypt(dest/'smoke-evidence.tar.enc',dest/'evidence.tar.gz',True)
            with tarfile.open(dest/'evidence.tar.gz') as tar:raw=tar.extractfile('smoke_out/input.json').read()
        assert hashlib.sha256(raw).hexdigest()==oldhash[case['id']]
        path=inputs/(case['id']+'.json');path.write_bytes(raw)
        cases.append(dict({k:v for k,v in case.items() if k not in ['data','budget']},file=path.name,input_sha256=sha(path),origin='Exact archived Round4 4G input, verified against original row hash',original_run=49159003394))
    rectangle=lambda w,h:dict(id='only',quantity=1,vertices=[[0,0],[w,0],[w,h],[0,h]])
    extra=[('many_circles',dict(L=240,W=160,pieces=[dict(id='round',quantity=8,radius=7)])),('very_narrow',dict(L=500,W=12,pieces=[rectangle(8,5)])),('one_piece_type',dict(L=180,W=120,pieces=[rectangle(17.25,11.125)]))]
    for name,data in extra:
        module.parse_instance(data);path=inputs/(name+'.json');path.write_text(json.dumps(data,allow_nan=False),encoding='utf8')
        cases.append(dict(id=name,group='extra',file=path.name,cpus=3,input_sha256=sha(path),origin='New lightweight synthetic case, not a quality benchmark'))
    chosen={
        'IT_Hackathon_2026_FINAL_20261213':['solve.py','solver_v2.py','safety.py'],
        'IT_Hackathon_2026_SPARROW_20261211':['final_solver.py','ps_rot.py'],
        'IT_Hackathon_2026_PS_WARM_20261210':['warm.py','bin/rebuilt_irregular','bin/warm_runner'],
        'IT_Hackathon_2026_PS_DEEP_20261210':['native.py','solver.py'],
        'IT_Hackathon_2026_FIT_FIX_20261210':['pipeline.py'],
        'IT_Hackathon_2026_CHECKER_20261210':['checker.py']}
    manifest={}
    for folder,names in chosen.items():
        for name in names:
            relative=folder+'/'+name;src=P/'_research'/relative;dst=payload/'own'/relative;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);manifest[relative]=sha(src)
    checker=manifest['IT_Hackathon_2026_CHECKER_20261210/checker.py'];assert checker==sha(B/'lib/m_check/checker.py')
    plan=dict(cases=cases,budgets=[20,120],own_default_sha256=manifest['IT_Hackathon_2026_FINAL_20261213/solve.py'],checker_sha256=checker,own_manifest=manifest,
        own_source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=P,text=True).strip(),fixture_source_sha256=sha(source),repository='lenamkhanhh/geo-sweeps',
        minh_repository='minhkoytech/it-hackathon-2026-nesting',minh_source_policy='Clone at Actions build start; record commit, README build only; every worker clones same commit. No source or patch copied/committed.',
        measurement='22 paired jobs,11 synthetic inputs x20/120s; same machine/CPU affinity within each pair; alternate method order. Own production solve.py and original dependency bytes, no research control90 wrapper.',
        ISA='Group5 twoCPU case emulates installed native ELF artifacts with QEMU Nehalem, no source edits/forced branch; host Python and /proc/cpuinfo unchanged. Report incomplete if no native invocation.',
        early_output='Observe solver output directly, no manufactured baseline. Group7 hard stop115s for nominal120s,20s for nominal20s; only kill if still running. Record not exercised if solver exits before cut. No sleeping launcher.',
        policies=dict(locked=False,default_change=False,solver_changes=False,new_public_repo=False,additional_quality_bench=False,stop_after_report=True))
    write(payload/'PLAN.json',plan);write(R/'PLAN.json',plan)
    for inp in inputs.iterdir():dest=R/'inputs'/inp.name;dest.parent.mkdir(exist_ok=True);shutil.copyfile(inp,dest)
    with tarfile.open(B.parent/'edge-payload.tar.gz','w:gz') as tar:tar.add(payload,arcname='edge_payload')
    crypt(B.parent/'edge-payload.tar.gz',B/'e2e26/edge_payload.enc')
    write(R/'SOURCE_INPUT_GUARDS.json',dict(checker=checker,original_inputs_matched=8,added_inputs=3,native_executions_local=0,own_manifest=manifest))
    print(json.dumps(dict(inputs=len(cases),original_hashes_matched=8,default_sha=plan['own_default_sha256'])))

def persist(message):
    (R/'tools').mkdir(exist_ok=True)
    for src in [Path(__file__),B/'e2e26/edge_compare.py',B/'.github/workflows/e2e26-edge-vs-minh.yml']:shutil.copyfile(src,R/'tools'/src.name)
    paths=['runs/EDGE_VS_MINH','docs/khanh/EDGE_VS_MINH.md']
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=P,text=True).splitlines();assert all(any(k==p or k.startswith(p+'/') for p in paths) for k in staged)
    subprocess.run(['git','add','-f','--',*paths],cwd=P,check=True,capture_output=True)
    subprocess.run(['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check'],cwd=P,check=True,capture_output=True)
    key=(P/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip();scan=subprocess.run(['git','grep','--cached','-l','-F','-f','-','--',*paths],cwd=P,input=key+b'\n',capture_output=True);assert scan.returncode==1
    subprocess.run(['git','commit','-m',message],cwd=P,check=True);subprocess.run(['git','-c','http.version=HTTP/1.1','push','origin','main'],cwd=P,check=True)

def package():
    guard();paths=['e2e26/edge_compare.py','e2e26/edge_payload.enc','.github/workflows/e2e26-edge-vs-minh.yml']
    c.git('add','--',*paths);c.git('diff','--cached','--check');c.git('commit','-m','qa: one-use paired synthetic edge measurement, author sources cloned only in Actions');c.git('push','origin','main')
    write(R/'RUNTIME.json',dict(commit=c.git('rev-parse','HEAD'),files={n:sha(B/n) for n in paths},no_minhs_code_committed=True))
    (P/'docs/khanh/EDGE_VS_MINH.md').write_text('# Edge smoke: mặc định của mình và Minh\n\nĐã đăng ký11 input tổng hợp (8 input4G đúng hash +3 ca nhẹ),22 cặp20/120s. Chưa có kết quả.\nKhông sửa solver/checker, không mở locked; code Minh chỉ clone trên Actions và build theo README, không commit.\n',encoding='utf8')
    persist('qa: preregister one-use 4G edge comparison with author solver')

def dispatch():
    guard();assert not (R/'RUN.json').exists();source=read(R/'RUNTIME.json')['commit'];assert c.git('rev-parse','HEAD')==source
    prior=json.loads(c.gh_read('run','list','-R','lenamkhanhh/geo-sweeps','--workflow','e2e26-edge-vs-minh.yml','--json','databaseId,headSha,url','--limit','10'));assert not any(r['headSha']==source for r in prior)
    result=subprocess.check_output(['gh','workflow','run','e2e26-edge-vs-minh.yml','-R','lenamkhanhh/geo-sweeps'],text=True);match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',result);assert match,result
    write(R/'RUN.json',dict(run_id=int(match[1]),url=match[0],source=source));print(match[0])

def status():
    run=read(R/'RUN.json');data=json.loads(c.gh_read('run','view',str(run['run_id']),'-R','lenamkhanhh/geo-sweeps','--json','status,conclusion,jobs,headSha'))
    assert data['headSha']==run['source'];write(R/'STATUS.json',data)
    print(json.dumps(dict(status=data['status'],conclusion=data['conclusion'],jobs={s:sum(j['status']==s for j in data['jobs']) for s in ['completed','in_progress','queued']},failed=[j['name'] for j in data['jobs'] if j['conclusion']=='failure'])))

def collect():
    guard();run=read(R/'RUN.json');data=json.loads(c.gh_read('run','view',str(run['run_id']),'-R','lenamkhanhh/geo-sweeps','--json','status,conclusion'));assert data['conclusion']=='success'
    dest=B.parent/'edge_downloads/new';dest.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','run','download',str(run['run_id']),'-R','lenamkhanhh/geo-sweeps','-n','edge-verified','-D',str(dest)],check=True,capture_output=True)
    crypt(dest/'edge-verified.enc',dest/'verified.tar.gz',True)
    with tarfile.open(dest/'verified.tar.gz') as tar:tar.extractall(dest,filter='data')
    for name in ['rows.jsonl','receipt.json']:shutil.copyfile(dest/'edge_verified'/name,R/name)
    rows=[json.loads(x) for x in (R/'rows.jsonl').read_text().splitlines()];assert len(rows)==44 and read(R/'receipt.json')['independently_rejudged']
    print(json.dumps(dict(rows=44,minh_commit=rows[0]['minh_commit'])))

def report():
    guard();plan=read(R/'PLAN.json');rows=[json.loads(x) for x in (R/'rows.jsonl').read_text().splitlines()];lookup={(r['case_id'],r['budget_seconds'],r['method']):r for r in rows}
    def cell(row):
        errors=','.join(sorted({e['code'] for e in row['errors']})) or '—'
        status=row['execution']['status'];suffix='' if status=='OK' else '; '+status
        if row.get('native_ISA') and row['native_ISA']['invocations']==0:suffix+='; ISA chưa chạy native'
        if row.get('native_ISA') and 132 in row['native_ISA']['exit_codes']:suffix+='; native SIGILL'
        if row['valid'] and not row['expected_count_ok']:suffix+='; rỗng dù input xếp được'
        return f"{row['n']}, {'Đ' if row['valid'] else 'S'}, {errors}{suffix}"
    lines=['# Edge smoke: mặc định của mình và Minh','',f"Minh commit `{rows[0]['minh_commit']}`; clone trên Actions, build `bash scripts/build_sparrow.sh` theo [README](https://github.com/minhkoytech/it-hackathon-2026-nesting/blob/{rows[0]['minh_commit']}/README.md) (rc={rows[0]['minh_build_returncode']}); không sửa/commit mã Minh.",f"Mình: production solve.py `{plan['own_default_sha256'][:12]}`; giữ nguyên dependency/checker.11 input (8 ca4G đúng SHA +3 ca nhẹ), mỗi ca20/120s, cùng runner và affinity1–3 CPU cho từng cặp.",'Bảng: mỗi ô là `n, hợp lệ Đ/S, lỗi`; n vẫn ghi theo checker nếu process crash/timeout; đó không phải nghiệm được chấp nhận hoàn tất.','','| Ca / giây | Mình (n, hợp lệ, lỗi) | Minh (n, hợp lệ, lỗi) |','|---|---|---|']
    for case in plan['cases']:
        for budget in [20,120]:lines.append('| '+case['id']+f' / {budget} | '+cell(lookup[(case['id'],budget,'own')])+' | '+cell(lookup[(case['id'],budget,'minh')])+' |')
    lines.append('')
    for method in ['own','minh']:
        selected=[r for r in rows if r['method']==method]
        lines.append(f"- {method}: hợp lệ{sum(r['valid'] for r in selected)}/22; kết thúcOK{sum(r['execution']['status']=='OK' for r in selected)}/22; đạt cả process/checker/số bộ mong đợi{sum(r['passed'] for r in selected)}/22.")
    lines.append('')
    partial=[f"{r['method']}:{r['case_id']}:{r['budget_seconds']}s" for r in rows if any(not o['json_parse_ok'] for o in r['observations'])]
    residual={m:max((r['max_rigid_residual_mm'] for r in rows if r['method']==m and r['valid']),default=None) for m in ['own','minh']}
    lines.append(f"Đọc lại file: sai số rigid lớn nhất (mm)={residual}; bắt JSON dở dang ở{len(partial)} lượt: {', '.join(partial)}; các file cuối đều đúng. Không chứng nhận an toàn nếu kill lúc đang ghi.")
    early={m:lookup[('early_atomic_kill115',120,m)] for m in ['own','minh']}
    early_text=', '.join(f"{m}={r['first_output_seconds']:.2f}s" for m,r in early.items())
    lines+=['ISA: QEMU Nehalem chỉ cho ELF native, CPUID AVX/AVX2=0; Python và /proc/cpuinfo vẫn của host, không ép chọn binary. Minh có rc132 (SIGILL) ở cả20/120s rồi native rc0; top-level vẫn rc0, file đúng. Mình native rc0. Đây chưa phải giả lập toàn bộ host.',
        f'Nhóm7: quan sát trực tiếp, không dựng checkpoint hộ;120s cắt tại115s nếu còn chạy. Lần đầu thấy JSON: {early_text}; cả2 đã thoát trước115s nên CHƯA kiểm ngắt giữa chừng, không chứng minh atomic. Null quan sát ở ca khác có thể do polling50ms bỏ lỡ lúc solver thoát.',
        'Kết luận: chưa thấy top-level crash/timeout hoặc file sai checker; Minh heavy120s trả0 dù20s trả14 (mình12 ở cả2 mốc): hợp lệ rỗng, FAIL kỳ vọng có nghiệm. Chỉ báo hiện tượng, không sửa hoặc suy đoán nguyên nhân từ số bộ.',
        'Rows/receipt/input/hash/source harness: `runs/EDGE_VS_MINH/`. Chỉ smoke độ bền, không kết luận thắng chất lượng; không chạy tập khác/locked, không đổi mặc định. Xong và dừng.']
    assert len(lines)<40,len(lines);(P/'docs/khanh/EDGE_VS_MINH.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    runtime=read(R/'RUNTIME.json');assert all(sha(B/k)==v for k,v in runtime['files'].items())
    run=read(R/'RUN.json');status=json.loads(c.gh_read('run','view',str(run['run_id']),'-R','lenamkhanhh/geo-sweeps','--json','status,conclusion,headSha'));assert status['status']=='completed' and status['conclusion']=='success' and status['headSha']==runtime['commit']==run['source']
    assert len(rows)==44 and read(R/'receipt.json')['independently_rejudged']
    write(R/'FINAL_VERIFICATION.json',dict(rows=44,inputs=11,budgets=[20,120],independently_rejudged=True,runtime=runtime,workflow=run,workflow_completed=True,default_unchanged=True,checker_unchanged=True,no_minhs_code_committed=True,locked_used=False,solver_changes=False,additional_quality_bench=False,interruption_test_exercised=False,transient_invalid_JSON_observed=partial,stopped=True))
    persist('qa: report paired 4G edge comparison, stop without solver changes')
    local=subprocess.check_output(['git','rev-parse','HEAD'],cwd=P,text=True).strip();remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=P,text=True).split()[0];assert local==remote;print(json.dumps(dict(pushed=True,commit=local,stopped=True)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','package','dispatch','status','collect','report']);a=p.parse_args();globals()[a.action]()
