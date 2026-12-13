"""Read cache records only after selecting allowed nonlocked IDs from metadata."""
import base64,hashlib,json,re,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;N=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs';B=P/'benchpub'
F=P/'packingsolver/_research/IT_Hackathon_2026_FINAL_20261213'


def selected(raw,ids):
    out=[]
    for line in raw.decode('utf-8-sig').splitlines():
        if not line.strip():continue
        names=re.findall(r'"case_id"\s*:\s*"([^"]+)"',line)
        if not names:names=re.findall(r'"id"\s*:\s*"(set_\d+)"',line)
        assert len(names)==1,'Need one case ID per cache line before parsing its values'
        if names[0] in ids:out.append(json.loads(line))
    return out


def main():
    state=json.loads((R/'E2E_STATE.json').read_text());assert state['current_step']==7 and state['step6_qualified']
    sources={}
    for cohort,name in [('holdout','confirm100_rows.jsonl'),('btc','full1000_rows.jsonl')]:
        plan=json.loads((B/f'e2e26/large/{cohort}.json').read_text());ids={c['id'] for c in plan['cases']}
        raw=(F/name).read_bytes();rows=selected(raw,ids)
        if cohort=='holdout':rows=[r for r in rows if r['variant']=='gap102+hybrid']
        assert len(rows)==len(ids) and {r['case_id'] for r in rows}==ids
        assert all(r['accepted'] for r in rows)
        (R/f'STEP7_{cohort.upper()}_CACHED_ROWS.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
        sources[cohort]=dict(file=name,whole_file_sha256=hashlib.sha256(raw).hexdigest(),
            selected_cases=len(ids),selected_kits=sum(r['n'] for r in rows),variants=sorted({r['variant'] for r in rows}),
            forbidden_records_not_json_decoded=True)
    repo='VinhTg/xep-rap-song-song';path='docs/khanh/so-voi-minhkoytech-40ca.jsonl'
    parent=json.loads(subprocess.check_output(['gh','api','repos/'+repo+'/commits/main']))['sha']
    content=json.loads(subprocess.check_output(['gh','api','repos/'+repo+'/contents/'+path+'?ref='+parent]))
    raw=base64.b64decode(content['content'])
    ids={c['id'] for c in json.loads((B/'e2e26/large/reference.json').read_text())['cases']}
    rows=selected(raw,ids)
    variants=sorted({r.get('variant',r.get('method')) for r in rows})
    (R/'STEP7_REFERENCE_CACHED_ALLOWED_ROWS.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    sources['reference']=dict(repository=repo,path=path,commit=parent,git_blob_sha=content['sha'],
        whole_file_sha256=hashlib.sha256(raw).hexdigest(),allowed_cases=len(ids),rows=len(rows),variants=variants,
        locked_reference_values_not_json_decoded=True)
    (R/'STEP7_CACHED_SOURCES.json').write_text(json.dumps(sources,indent=2),encoding='utf8')
    print(json.dumps(sources,indent=2))


if __name__=='__main__':main()
