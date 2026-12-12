"""Local IO-only staging: copy the frozen sources/inputs needed on Kaggle into one tar.gz with SHA256 manifest."""
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
RES = ROOT.parent
FILES = {
    'IT_Hackathon_2026_CHECKER_20261210': ['checker.py', 'benchmark_fair.py', 'audit_corpus.py', 'qualify.py',
                                           'test_checker.py', 'test_benchmark.py', 'corpus/cases.json',
                                           'corpus/reviewed_cases.json', 'artifacts/corpus_audit.json', 'artifacts/qa_gate.json'],
    'IT_Hackathon_2026_FIT_FIX_20261210': ['pipeline.py'],
    'IT_Hackathon_2026_PS_DEEP_20261210': ['native.py', 'solver.py'],
    'IT_Hackathon_2026_PS_WARM_20261210': ['warm.py', 'bin/rebuilt_irregular', 'bin/warm_runner', 'remote_reports/PLAN.json']
                                          + [f'inputs/{p.name}' for p in sorted((RES/'IT_Hackathon_2026_PS_WARM_20261210/inputs').glob('*.json'))],
    'IT_Hackathon_2026_SPARROW_20261211': sorted([q.relative_to(ROOT).as_posix() for q in ROOT.rglob('*')
                                                  if q.is_file() and (q.suffix in ('.py', '.sh', '.patch') or q.parent.name == 'bin' or q.name in ('SELECTED.json', 'strip_targets.json'))
                                                  and not any(x in q.parts for x in ('bundle', 'collected', 'artifacts', '__pycache__', 'analysis'))]),
}


def main():
    manifest = {}
    out = ROOT/'bundle'/'sparrow_bundle.tar.gz'
    out.parent.mkdir(exist_ok=True)
    with tarfile.open(out, 'w:gz') as tar:
        for stage, names in FILES.items():
            for name in names:
                path = RES/stage/name
                if not path.exists():
                    if name == 'SELECTED.json':
                        continue
                    raise FileNotFoundError(path)
                arc = f'_research/{stage}/{name}'
                manifest[arc] = hashlib.sha256(path.read_bytes()).hexdigest()
                tar.add(path, arcname=arc)
        data = json.dumps(manifest, indent=1).encode()
        (ROOT/'bundle'/'BUNDLE_SHA256.json').write_bytes(data)
        tar.add(ROOT/'bundle'/'BUNDLE_SHA256.json', arcname='BUNDLE_SHA256.json')
    print(json.dumps(dict(files=len(manifest), bundle=str(out), bundle_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
                          size=out.stat().st_size)))


if __name__ == '__main__':
    main()
