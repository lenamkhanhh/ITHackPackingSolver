"""Compare every Git blob against the sealed SHA256 manifest, locally or after clone."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--git-dir',default=str(ROOT/'.git'))
    p.add_argument('--revision',default='HEAD');p.add_argument('--report');args=p.parse_args()
    prefix=['git','--git-dir',str(Path(args.git_dir).resolve())]
    manifest_path=ROOT/'PUBLISH_MANIFEST.json';manifest_bytes=manifest_path.read_bytes();manifest=json.loads(manifest_bytes)
    expected=dict(manifest['files']);expected['PUBLISH_MANIFEST.json']=dict(bytes=len(manifest_bytes),sha256=hashlib.sha256(manifest_bytes).hexdigest())
    entries=subprocess.check_output(prefix+['ls-tree','-r','-z',args.revision]).split(b'\0');objects={}
    for entry in entries:
        if not entry:continue
        header,name=entry.split(b'\t',1);fields=header.split();assert fields[1]==b'blob','Unexpected gitlink/submodule'
        objects[name.decode('utf8')]=fields[2].decode('ascii')
    assert set(objects)==set(expected),'Git tree omits or adds paths relative to manifest'
    process=subprocess.Popen(prefix+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        for i,(name,oid) in enumerate(objects.items(),1):
            process.stdin.write((oid+'\n').encode());process.stdin.flush()
            header=process.stdout.readline().split();assert header[1]==b'blob'
            size=int(header[2]);assert size==expected[name]['bytes'],name
            digest=hashlib.sha256();left=size
            while left:
                chunk=process.stdout.read(min(left,1024*1024))
                if not chunk:raise EOFError(name)
                digest.update(chunk);left-=len(chunk)
            assert process.stdout.read(1)==b'\n'
            assert digest.hexdigest()==expected[name]['sha256'],name
            if i%1000==0:print(f'Git blobs verified: {i}/{len(objects)}',flush=True)
        process.stdin.close();assert process.wait(timeout=10)==0
    finally:
        if process.poll() is None:process.kill();process.wait()
    result=dict(status='PASS',revision=subprocess.check_output(prefix+['rev-parse',args.revision],text=True).strip(),
                verified_files=len(objects),verified_bytes=sum(v['bytes'] for v in expected.values()),
                manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest())
    if args.report:Path(args.report).write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
