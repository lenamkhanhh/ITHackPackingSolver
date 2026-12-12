"""IO-only export of existing sealed outputs for approved website diagnostics.

Copies original bytes, no data generation, augmentation or solver execution.
"""
import argparse
import json
from pathlib import Path
import shutil
import tarfile
import bench
from report_step0 import load_blocks

def stage(root, phase, dest):
    blocks=load_blocks(root,phase)
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=False)
    inputs=dest/'inputs';inputs.mkdir()
    cases={c['id']:c for c in bench.cases(phase)}
    records=[]
    for jid,(folder,block) in sorted(blocks.items()):
        case=cases[block['case_id']]
        inp=inputs/(case['id']+'.json')
        if not inp.exists():shutil.copyfile(case['path'],inp)
        for row in block['rows']:
            method=row['method']
            original=folder/method
            choices={'final':original/'output.json'}
            if method.startswith('gap'):choices['pre_jitter']=original/'work/pre_jitter.json'
            for label,source in choices.items():
                if not source.exists():
                    records.append(dict(job_id=jid,method=method,label=label,missing_output=True,
                                        internal_accepted=row['accepted']))
                    continue
                target=dest/'outputs'/jid/method/(label+'.json')
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,target)
                records.append(dict(job_id=jid,case_id=case['id'],method=method,label=label,
                    internal_accepted=row['accepted'],internal_n=row['n'],
                    input='/kaggle/working/arch_site_payload/'+inp.relative_to(dest).as_posix(),
                    solution='/kaggle/working/arch_site_payload/'+target.relative_to(dest).as_posix(),
                    input_sha256=bench.sha(inp),solution_sha256=bench.sha(target)))
    bench.write(dest/'cases.json',[r for r in records if not r.get('missing_output')])
    bench.write(dest/'inventory.json',records)
    manifest={p.relative_to(dest).as_posix():dict(bytes=p.stat().st_size,sha256=bench.sha(p))
              for p in dest.rglob('*') if p.is_file()}
    bench.write(dest/'manifest.json',manifest)
    archive=dest.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz',compresslevel=1) as tar:
        for p in dest.rglob('*'):
            if p.is_file():tar.add(p,arcname=p.relative_to(dest).as_posix())
    print(json.dumps(dict(phase=phase,records=len(records),archive=str(archive),sha256=bench.sha(archive))))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',required=True)
    p.add_argument('--phase',choices=['pilot','main'],required=True)
    p.add_argument('--dest',required=True)
    a=p.parse_args();stage(a.root,a.phase,a.dest)
