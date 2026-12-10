"""Record current public repository versions; no training or solver execution."""
import concurrent.futures
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
REPOS = ['JeroenGar/sparrow', 'JeroenGar/jagua-rs', 'fontanf/packingsolver',
         'jcottaar/packing', 'alehuger/rl_nester', 'TimHsue/GFPack-pp',
         'gfonsecabr/shadoks-CGSHOP2024', 'Oscar-Oliveira/OR-Datasets']

def inspect(repo):
    headers = {'Accept': 'application/vnd.github+json'}
    base = 'https://api.github.com/repos/' + repo
    response = requests.get(base, headers=headers, timeout=30)
    response.raise_for_status()
    meta = response.json()
    response = requests.get(base + '/commits', params={'per_page': 1}, headers=headers, timeout=30)
    response.raise_for_status()
    head = response.json()[0]
    record = {'repo': repo, 'default_branch': meta['default_branch'], 'sha': head['sha'],
              'head_commit_date': head['commit']['committer']['date'],
              'license': (meta.get('license') or {}).get('spdx_id'), 'archived': meta['archived']}
    if repo == 'jcottaar/packing':
        response = requests.get(base + '/git/trees/' + head['sha'], params={'recursive': '1'}, headers=headers, timeout=30)
        response.raise_for_status()
        paths = [x['path'] for x in response.json()['tree'] if x['type'] == 'blob']
        (ROOT / 'sources' / 'santa_winner_paths.json').write_text(json.dumps(paths, indent=2), encoding='utf-8')
    return record

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(inspect, REPOS))
(ROOT / 'repository_versions.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
print(json.dumps(results, indent=2))
