"""Read additional verified public source URLs; no solver is executed."""
import concurrent.futures
import hashlib
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ('santa_second', 'https://raw.githubusercontent.com/terry-u16/santa2025/master/README.md', 'txt'),
    ('santa_cost', 'https://raw.githubusercontent.com/jcottaar/packing/main/core/pack_cost.py', 'py'),
    ('santa_dynamics', 'https://raw.githubusercontent.com/jcottaar/packing/main/core/pack_dynamics.py', 'py'),
    ('santa_ga', 'https://raw.githubusercontent.com/jcottaar/packing/main/core/pack_ga3.py', 'py'),
    ('rko_paper', 'https://optimization-online.org/wp-content/uploads/2026/07/Int-Trans-Operational-Res-2026-Roberto-Random%E2%80%90key-optimization-for-2D-irregular-packing-with-reusable-area-evaluation.pdf', 'pdf'),
    ('or_datasets_readme', 'https://raw.githubusercontent.com/Oscar-Oliveira/OR-Datasets/master/README.md', 'txt'),
    ('roadef_problem', 'https://www.roadef.org/challenge/2018/files/Challenge_ROADEF_EURO_SG_Description.pdf', 'pdf'),
]

def fetch(item):
    name, url, ext = item
    response = requests.get(url, timeout=45)
    result = {'name': name, 'url': url, 'status': response.status_code, 'bytes': len(response.content)}
    if response.status_code != 200:
        return result
    if ext == 'pdf' and not response.content.startswith(b'%PDF'):
        result['error'] = 'Response is not PDF'
        return result
    target = ROOT / 'sources' / (name + '.' + ext)
    target.write_bytes(response.content)
    result['sha256'] = hashlib.sha256(response.content).hexdigest()
    if ext == 'pdf':
        import fitz
        with fitz.open(stream=response.content, filetype='pdf') as doc:
            text = '\n\n'.join(f'PAGE {i+1}\n' + page.get_text() for i, page in enumerate(doc))
        target.with_suffix('.txt').write_text(text, encoding='utf-8')
    return result

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(fetch, SOURCES))
(ROOT / 'additional_manifest.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(results, ensure_ascii=False, indent=2))
