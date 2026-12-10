"""Resolve historical absolute paths without changing any frozen bytes."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
RESEARCH=ROOT/'_research'
LATEST=RESEARCH/'IT_Hackathon_2026_PS_DEEP_20261210'
CHECKER=RESEARCH/'IT_Hackathon_2026_CHECKER_20261210'
REFERENCE=RESEARCH/'IT_Hackathon_2026_FIT_FIX_20261210'
ASSETS=RESEARCH/'IT_Hackathon_2026_E2E_20261210'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def relocate(path):
    value=str(path).replace('\\','/')
    current=str(ROOT).replace('\\','/').rstrip('/')
    if value==current or value.startswith(current+'/'):return Path(path)
    original=json.loads((ROOT/'SNAPSHOT_SOURCE_MANIFEST.json').read_text())['source_root'].replace('\\','/').rstrip('/')
    if value.startswith(original+'/'):return ROOT/value[len(original)+1:]
    candidate=Path(path)
    if candidate.is_absolute():raise ValueError(f'Historical path outside snapshot: {path}')
    actual=(ROOT/candidate).resolve()
    if not actual.is_relative_to(ROOT):raise ValueError('Path escapes snapshot')
    return actual

def verify_frozen():
    freeze=json.loads((LATEST/'FROZEN.json').read_text())
    for path,want in freeze['hashes'].items():
        actual=relocate(path)
        if sha(actual)!=want:raise ValueError(f'Frozen file changed: {actual}')
    sys.path.insert(0,str(CHECKER))
    from benchmark_fair import ensure_gate
    ensure_gate(CHECKER)
    return freeze
