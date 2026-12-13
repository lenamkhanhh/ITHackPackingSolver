"""Narrow final audit of source hashes, report links and already rejudged rows."""
import hashlib,json,re,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;PRIVATE=P/'packingsolver';N=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
read=lambda path:json.loads(path.read_text(encoding='utf8'))
runtime=N/'e2e_engine';manifest=read(runtime/'e2e26/SOURCES.json')
bad=[name for name,digest in manifest.items() if hashlib.sha256((runtime/name).read_bytes()).hexdigest()!=digest]
assert not bad,bad
docs=[N/'STEP7.md',PRIVATE/'docs/khanh/CODEX_E2E_REPORT.md']
missing=[]
for file in docs:
    text=file.read_text(encoding='utf8');assert len(text.splitlines())<60
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',text):
        if target.startswith(('http','#')):continue
        if not (file.parent/target).exists():missing.append(target)
assert not missing,missing
rows=[json.loads(s) for s in (R/'STEP7_BTC_ROWS.jsonl').read_text(encoding='utf8').splitlines()]
assert len(rows)==len({r['case_id'] for r in rows})==790
assert all(r['budget_seconds']==120 and len(r['cpus'])==3 and r['accepted'] and r['margin']['margin_ok'] for r in rows)
state=read(R/'E2E_STATE.json');assert not state['test_locked_used'] and not state['default_changed']
for path,digest in state['guards'].items():assert hashlib.sha256((PRIVATE/path).read_bytes()).hexdigest()==digest
checker='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
assert hashlib.sha256((runtime/'lib/m_check/checker.py').read_bytes()).hexdigest()==checker
key=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip()
scan=subprocess.run(['git','grep','-l','--fixed-strings','-f','-','HEAD','--','README.md','docs/khanh',
    '_research/IT_Hackathon_2026_NEXT_20261213'],cwd=PRIVATE,input=key+b'\n',capture_output=True)
assert scan.returncode==1,'Key match or scan error; do not publish'
inventory=read(R/'TOUCHED_FILES.json')
actual=subprocess.check_output(['git','diff','--name-only',inventory['baseline_commit'],'HEAD','--',
    '_research/IT_Hackathon_2026_NEXT_20261213','README.md','docs/khanh'],cwd=PRIVATE,text=True).splitlines()
assert set(actual)<=set(inventory['files']),'Touched-file inventory incomplete'
result=dict(runtime_hashes_verified=len(manifest),report_lines=[len(f.read_text(encoding='utf8').splitlines()) for f in docs],
    report_links_valid=True,BTC_unique_cases=790,BTC_all_valid_margin=True,locked_used=False,default_changed=False,
    artifact_key_not_in_committed_content=True,touched_file_inventory_complete=True,
    current_solver_signature=read(R/'STEP7_FIXED_SOLVER.json')['sha256'])
(R/'DELIVERY_CHECK.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))
