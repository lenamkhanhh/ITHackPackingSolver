"""Copy only required source, audited checker and 40 inputs; no local computation."""
import hashlib
import argparse
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parent
RESEARCH=ROOT.parent
DEST=ROOT/'remote_bundle'

def copy(path):
    relative=path.relative_to(RESEARCH)
    out=DEST/'_research'/relative;out.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,out)

def main():
    global DEST
    parser=argparse.ArgumentParser();parser.add_argument('--destination',default='remote_bundle');args=parser.parse_args()
    DEST=ROOT/args.destination
    if not DEST.resolve().is_relative_to(ROOT):raise ValueError('Destination must stay in this experiment')
    if DEST.exists():raise FileExistsError('Bundle already exists; do not silently overwrite a shipped bundle')
    for name in ['warm.py','warm_runner.cpp','warm_target.cmake','experiment.py','test_warm.py','test_experiment.py','test_native_integration.py','remote_setup.sh']:
        copy(ROOT/name)
    deep=RESEARCH/'IT_Hackathon_2026_PS_DEEP_20261210'
    for name in ['native.py','solver.py','dataset_plan.json']:
        copy(deep/name)
    for p in (deep/'inputs').glob('*.json'):copy(p)
    copy(RESEARCH/'IT_Hackathon_2026_FIT_FIX_20261210/pipeline.py')
    judge=RESEARCH/'IT_Hackathon_2026_CHECKER_20261210'
    names={'checker.py','benchmark_fair.py','artifacts/qa_gate.json','artifacts/corpus_audit.json'}
    names.update(p.name for p in judge.glob('*.py'))
    for record in ['qa_gate.json','corpus_audit.json']:
        names.update(json.loads((judge/'artifacts'/record).read_text())['hashes'])
    for name in names:copy(judge/name)
    release=json.loads((deep/'sources/release.json').read_text())
    asset=next(a for a in release['assets'] if a['name']=='packingsolver-linux-x64.tar.gz')
    (DEST/'LINUX_RELEASE.json').write_text(json.dumps(dict(commit=release['target_commitish'],asset=asset),indent=2))
    manifest={str(p.relative_to(DEST)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in DEST.rglob('*') if p.is_file()}
    (DEST/'BUNDLE_SHA256.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(dict(files=len(manifest)+1,bytes=sum(p.stat().st_size for p in DEST.rglob('*') if p.is_file()),path=str(DEST))))

if __name__=='__main__':main()
