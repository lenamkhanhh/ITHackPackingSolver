"""IO-only: package verified cloud-compressed evidence without recompressing it.

Full source blocks are verified locally first. Outer tar carries existing q.tgz
bytes; Kaggle verifies those bytes and all block manifests again after unpacking.
"""
import argparse
import json
from pathlib import Path
import tarfile
import bench
from report_step0 import load_blocks

def pack(root,phase,output):
    root=Path(root).resolve()
    blocks=load_blocks(root,phase)
    archives=sorted({folder.parents[3]/'q.tgz' for folder,_ in blocks.values()})
    manifest={source.relative_to(root).as_posix():dict(bytes=source.stat().st_size,sha256=bench.sha(source))
              for source in archives}
    output=Path(output)
    index=output.with_suffix('.index.json')
    bench.write(index,dict(phase=phase,blocks=len(blocks),archives=manifest))
    with tarfile.open(output,'w') as tar:
        for source in archives:tar.add(source,arcname=source.relative_to(root).as_posix())
        tar.add(index,arcname='index.json')
    print(json.dumps(dict(blocks=len(blocks),chunks=len(archives),bytes=output.stat().st_size,
                          sha256=bench.sha(output))))

def unpack(source,dest):
    if not Path('/kaggle/working').is_dir():
        raise RuntimeError('Evidence aggregation is Kaggle-only')
    source,dest=Path(source),Path(dest)
    dest.mkdir(parents=True,exist_ok=False)
    container=dest/'compressed';container.mkdir()
    with tarfile.open(source) as tar:tar.extractall(container,filter='data')
    index=json.loads((container/'index.json').read_text())
    for name,info in index['archives'].items():
        path=container/name
        if path.stat().st_size!=info['bytes'] or bench.sha(path)!=info['sha256']:
            raise ValueError('Transported evidence archive drift: '+name)
        target=dest/'blocks'/Path(name).parent
        target.mkdir(parents=True)
        with tarfile.open(path) as tar:tar.extractall(target,filter='data')
    blocks=load_blocks(dest/'blocks',index['phase'])
    if len(blocks)!=index['blocks']:raise ValueError('Evidence count drift')
    print(json.dumps(dict(blocks=len(blocks),all_manifests_verified=True)))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='action',required=True)
    packer=sub.add_parser('pack');packer.add_argument('--root',required=True)
    packer.add_argument('--phase',choices=['pilot','main'],required=True);packer.add_argument('--output',required=True)
    unpacker=sub.add_parser('unpack');unpacker.add_argument('--source',required=True);unpacker.add_argument('--dest',required=True)
    a=p.parse_args()
    if a.action=='pack':pack(a.root,a.phase,a.output)
    else:unpack(a.source,a.dest)
