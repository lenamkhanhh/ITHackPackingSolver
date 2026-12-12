"""IO only: restore the exact private reproducibility archive; never rebuild."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parent
source=ROOT/'repro/step0_r2.tar.gz'
expected=json.loads((ROOT/'BUNDLE_PIN.json').read_text())['sha256']
if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
    raise ValueError('Reproducibility archive drift')
target=ROOT/'bundle/arch_bundle.tar.gz'
target.parent.mkdir(exist_ok=True)
if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()!=expected:
    raise ValueError('Existing bundle differs; preserve and investigate it')
if not target.exists():shutil.copyfile(source,target)
print(json.dumps(dict(path=str(target),sha256=expected)))
