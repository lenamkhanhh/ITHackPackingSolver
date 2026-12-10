"""File IO only: verify a downloaded immutable shard against its remote seal."""
import argparse
import hashlib
import json
from pathlib import Path

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('--plan',required=True);p.add_argument('--report',required=True);a=p.parse_args()
    root=Path(a.folder).resolve();manifest_path=root/'artifact_manifest.json';verified=json.loads((root/'VERIFIED.json').read_text())
    assert verified['status']=='PASS' and verified['manifest_sha256']==sha(manifest_path)
    assert verified['plan_sha256']==sha(a.plan)
    assert verified['checker_sha256']=='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
    manifest=json.loads(manifest_path.read_text())
    actual={str(p.relative_to(root)).replace('\\','/') for p in root.rglob('*') if p.is_file()}
    assert actual==set(manifest)|{'artifact_manifest.json','VERIFIED.json'},'Missing/extra collected files'
    for name,want in manifest.items():
        path=root/name;assert path.resolve().is_relative_to(root) and not path.is_symlink()
        assert path.stat().st_size==want['bytes'] and sha(path)==want['sha256'],name
    result=dict(status='PASS',phase=verified['phase'],shard=verified['shard'],runs=verified['runs'],
                files=len(actual),bytes=sum((root/name).stat().st_size for name in actual),
                manifest_sha256=sha(manifest_path),plan_sha256=sha(a.plan))
    report=Path(a.report);assert not report.resolve().is_relative_to(root),'Keep collection report outside sealed shard'
    report.parent.mkdir(parents=True,exist_ok=True);report.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result))

if __name__=='__main__':main()
