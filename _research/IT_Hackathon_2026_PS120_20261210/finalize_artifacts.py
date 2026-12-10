"""Bounded SHA manifest, excluding caches/temporary files and manifest self-reference."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent.resolve()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    summary = json.loads((ROOT / 'artifacts/final_summary.json').read_text())
    assert summary['integrity'] == 'PASS' and summary['total_runs'] == 96
    for filename in ['FROZEN_MODEL.json', 'FROZEN_FRONTIER.json']:
        for path, expected in json.loads((ROOT / filename).read_text())['hashes'].items():
            assert sha(path) == expected, path
    files = {}
    for path in sorted(ROOT.rglob('*')):
        rel = path.relative_to(ROOT)
        if not path.is_file() or rel.as_posix() == 'artifacts_manifest.json':
            continue
        if any(part.startswith(('.tmp', '.coverage')) or part in ('__pycache__', '.pytest_cache') for part in rel.parts):
            continue
        files[rel.as_posix()] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    manifest = dict(scope=str(ROOT), files=files, file_count=len(files),
                    total_bytes=sum(x['bytes'] for x in files.values()),
                    checker_sha256=summary['checker_sha256'],
                    exclusions=['__pycache__', '.pytest_cache', '.tmp*', '.coverage*', 'artifacts_manifest.json'])
    (ROOT / 'artifacts_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'files'}, indent=2))


if __name__ == '__main__':
    main()
