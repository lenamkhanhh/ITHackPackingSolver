"""Final bounded SHA checkpoint and immutable-source verification."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).parent.resolve()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    summary=json.loads((ROOT/'artifacts/final_summary.json').read_text())
    assert summary['integrity']=='PASS' and summary['full120_runs']==108+summary['conditional_confirmation_runs'] and summary['probe_runs']==72
    frozen=json.loads((ROOT/'FROZEN.json').read_text())
    for path,want in frozen['hashes'].items():assert sha(path)==want,path
    source=json.loads((ROOT/'sources/source_manifest.json').read_text())
    for item in source['files']:assert sha(ROOT/'sources/packingsolver'/item['path'])==item['sha256'],item['path']
    provenance=json.loads((ROOT/'sources/binary_provenance.json').read_text())
    assert provenance['existing_binary_sha256']==provenance['release_binary_sha256']
    files={}
    for path in sorted(ROOT.rglob('*')):
        rel=path.relative_to(ROOT)
        if not path.is_file() or rel.as_posix()=='artifacts_manifest.json':continue
        if any(s.startswith(('.tmp','.coverage')) or s in ('__pycache__','.pytest_cache') for s in rel.parts):continue
        files[rel.as_posix()]=dict(bytes=path.stat().st_size,sha256=sha(path))
    result=dict(root=str(ROOT),files=files,file_count=len(files),total_bytes=sum(r['bytes'] for r in files.values()),
                checker_sha256=summary['checker_sha256'],exclusions=['__pycache__','.pytest_cache','.tmp*','.coverage*','artifacts_manifest.json'])
    (ROOT/'artifacts_manifest.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k!='files'},indent=2))

if __name__=='__main__':main()
