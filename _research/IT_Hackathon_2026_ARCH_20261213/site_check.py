"""Approved diagnostic ONLY: pinned public site worker, subprocess timeout, no submission.

Harness is a separately staged research tool; never bundled or redistributed here.
Worker execution is allowed only on Kaggle after exact hash verification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.request

PIN = '707eb94db130da8a1c61be21bbfdb58a635995837cc1f74e9ec36fbf0e9707a2'
URL = 'https://it-hackathon-2026.vercel.app/assets/layoutAnalysis.worker-ClhI_8TV.js'

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--cases', required=True, help='JSON list of input/solution paths')
    p.add_argument('--harness', required=True)
    p.add_argument('--harness-sha256', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if not Path('/kaggle/working').is_dir():
        raise RuntimeError('Third-party execution is Kaggle-only')
    harness = Path(a.harness).resolve()
    if hashlib.sha256(harness.read_bytes()).hexdigest() != a.harness_sha256:
        raise ValueError('Harness drift')
    worker = harness.parent/'website_worker.js'
    if not worker.exists():
        with urllib.request.urlopen(URL, timeout=30) as response:
            worker.write_bytes(response.read())
    if hashlib.sha256(worker.read_bytes()).hexdigest() != PIN:
        raise ValueError('Website worker changed; refusing execution')
    output = Path(a.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf8') as stream:
        for case in json.loads(Path(a.cases).read_text()):
            for key in ('input', 'solution'):
                path = Path(case[key]).resolve()
                if not path.is_relative_to('/kaggle/working'):
                    raise ValueError('Research file scope violation')
                case[key] = str(path)
            try:
                proc = subprocess.run(['node', str(harness), str(worker), json.dumps([case])],
                    capture_output=True, text=True, timeout=30,
                    env={'PATH':os.environ['PATH'], 'LANG':'C.UTF-8'}, cwd=harness.parent)
                result = dict(case=case, returncode=proc.returncode,
                              result=json.loads(proc.stdout) if proc.returncode == 0 else None,
                              stderr=proc.stderr[-1000:])
            except (subprocess.TimeoutExpired, ValueError) as error:
                result = dict(case=case, error=type(error).__name__)
            stream.write(json.dumps(result)+'\n')
            stream.flush()

if __name__ == '__main__':
    main()
