"""Seal reviewed publication paths without adding environments or changing archive bytes."""
import json
from pathlib import Path
from snapshot import ROOT,sha

def main():
    verification=json.loads((ROOT/'reports/publish_verification.json').read_text())
    runtime=json.loads((ROOT/'reports/runtime_validation.json').read_text())
    assert verification['status']=='PASS' and verification['rejudged_full120_runs']==116
    assert runtime['status']=='PASS' and runtime['tests']==26
    files={}
    for path in sorted(ROOT.rglob('*')):
        rel=path.relative_to(ROOT)
        if not path.is_file() or rel.as_posix()=='PUBLISH_MANIFEST.json':continue
        if rel.parts[0] in ('.git','runs'):continue
        if any(p in ('.venv','venv','__pycache__','.pytest_cache','.ruff_cache','.mypy_cache') or p.startswith(('.tmp','.coverage')) for p in rel.parts):continue
        if path.name=='.env' or path.name.startswith('.env.') or path.suffix.lower() in ('.pem','.key'):raise ValueError(f'Sensitive filename: {rel}')
        if path.stat().st_size>=100*1024*1024:raise ValueError(f'File exceeds normal GitHub limit: {rel}')
        files[rel.as_posix()]=dict(bytes=path.stat().st_size,sha256=sha(path))
    source=json.loads((ROOT/'SNAPSHOT_SOURCE_MANIFEST.json').read_text())
    assert all(files[k]==v for k,v in source['files'].items())
    result=dict(files=files,file_count=len(files),source_file_count=len(source['files']),total_bytes=sum(v['bytes'] for v in files.values()),
                source_folders=source['folders'],visibility='private',preserve_bytes=True,
                exclusions=['.git','.venv','venv','__pycache__','.pytest_cache','.ruff_cache','.mypy_cache','.tmp*','.coverage*','runs','manifest self-reference'])
    (ROOT/'PUBLISH_MANIFEST.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    paths=sorted(files)+['PUBLISH_MANIFEST.json']
    assert (ROOT/'.git').is_dir()
    (ROOT/'.git/publish-pathspec').write_bytes(b''.join(p.encode('utf8')+b'\0' for p in paths))
    print(json.dumps({k:v for k,v in result.items() if k!='files'},indent=2))

if __name__=='__main__':main()
