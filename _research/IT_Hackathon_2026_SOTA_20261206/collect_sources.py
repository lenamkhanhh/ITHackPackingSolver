"""Archive public primary sources for a read-only literature/contest review."""
import concurrent.futures
import hashlib
import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ('sparrow_paper', 'https://arxiv.org/html/2509.13329v4', 'html'),
    ('rl_paper', 'https://arxiv.org/html/2606.10611v3', 'html'),
    ('gfpack_paper', 'https://openaccess.thecvf.com/content/ICCV2025/papers/Xue_GFPack_Attention-Driven_Gradient_Fields_for_Optimizing_2D_Irregular_Packing_ICCV_2025_paper.pdf', 'pdf'),
    ('gfpack_supp', 'https://openaccess.thecvf.com/content/ICCV2025/supplemental/Xue_GFPack_Attention-Driven_Gradient_ICCV_2025_supplemental.pdf', 'pdf'),
    ('cg_winner', 'https://drops.dagstuhl.de/storage/00lipics/lipics-vol293-socg2024/LIPIcs.SoCG.2024.84/LIPIcs.SoCG.2024.84.pdf', 'pdf'),
    ('cg_official', 'https://arxiv.org/html/2403.16203v1', 'html'),
    ('rl_vision', 'https://link.springer.com/article/10.1007/s10845-025-02620-6', 'html'),
    ('santa_winner_readme', 'https://raw.githubusercontent.com/jcottaar/packing/main/readme.md', 'txt'),
    ('santa_winner_notebook', 'https://raw.githubusercontent.com/jcottaar/packing/main/santa-2025-1st-place-solution.ipynb', 'ipynb'),
    ('sparrow_readme', 'https://raw.githubusercontent.com/JeroenGar/sparrow/main/README.md', 'txt'),
    ('jagua_readme', 'https://raw.githubusercontent.com/JeroenGar/jagua-rs/main/README.md', 'txt'),
    ('packingsolver_readme', 'https://raw.githubusercontent.com/fontanf/packingsolver/master/README.md', 'txt'),
    ('packingsolver_docs', 'https://fontanf.github.io/packingsolver/irregular.html', 'html'),
    ('esicup_datasets', 'https://www.euro-online.org/websites/esicup/data-sets/', 'html'),
    ('or_datasets', 'https://raw.githubusercontent.com/Realife-Brahmin/OR-Datasets/main/README.md', 'txt'),
]
(ROOT / 'sources').mkdir(parents=True, exist_ok=True)

def fetch(source):
    name, url, ext = source
    try:
        response = requests.get(url, timeout=45)
        record = {'name': name, 'url': url, 'http_status': response.status_code,
                  'content_type': response.headers.get('content-type'), 'bytes': len(response.content)}
        if response.status_code != 200:
            return record
        data = response.content
        if ext == 'pdf' and not data.startswith(b'%PDF'):
            record['error'] = 'Response is not a PDF; not treated as paper text'
            return record
        target = ROOT / 'sources' / (name + '.' + ext)
        target.write_bytes(data)
        record.update(file=target.name, sha256=hashlib.sha256(data).hexdigest())
        if ext == 'html':
            text = BeautifulSoup(data, 'html.parser').get_text('\n', strip=True)
            target.with_suffix('.txt').write_text(text, encoding='utf-8')
        elif ext == 'ipynb':
            notebook = response.json()
            text = '\n\n'.join('CELL ' + c['cell_type'] + '\n' + ''.join(c.get('source', []))
                               for c in notebook['cells'])
            target.with_suffix('.txt').write_text(text, encoding='utf-8')
        elif ext == 'pdf':
            import fitz
            with fitz.open(stream=data, filetype='pdf') as document:
                text = '\n\n'.join(f'PAGE {i+1}\n' + page.get_text() for i, page in enumerate(document))
            target.with_suffix('.txt').write_text(text, encoding='utf-8')
        return record
    except Exception as error:
        return {'name': name, 'url': url, 'error': str(error)}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(fetch, SOURCES))
(ROOT / 'sources_manifest.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps([{k:v for k,v in row.items() if k in ['name','http_status','bytes','error']}
                  for row in results], ensure_ascii=False, indent=2))
