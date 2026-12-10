"""Seal only reviewed Git-index paths; never traverse ignored workspaces."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def record(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}

def main():
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode('utf8').split('\0')
    files = {}
    for name in sorted(set(names) - {'', 'PUBLISH_MANIFEST.json'}):
        path = ROOT / name
        parts = Path(name).parts
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
            raise ValueError(f'Unsafe publication path: {name}')
        if any(p in ('.git', '.venv', 'venv', '__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache') or p.startswith(('.tmp', '.coverage')) for p in parts):
            raise ValueError(f'Transient path staged: {name}')
        if path.name == '.env' or path.name.startswith('.env.') or path.suffix.lower() in ('.pem', '.key'):
            raise ValueError(f'Sensitive filename staged: {name}')
        if path.stat().st_size >= 100 * 1024 * 1024:
            raise ValueError(f'File exceeds normal GitHub limit: {name}')
        files[name] = record(path)
    source = json.loads((ROOT / 'SNAPSHOT_SOURCE_MANIFEST.json').read_text())
    for name, expected in source['files'].items():
        if files.get(name) != expected:
            raise ValueError(f'Historical source bytes changed or missing: {name}')
    final = json.loads((ROOT / '_research/IT_Hackathon_2026_PS_WARM_20261210/FINAL_VERIFICATION.json').read_text())
    if final['status'] != 'PASS' or final['full_budget_runs'] != 492:
        raise ValueError('Latest benchmark verification is incomplete')
    stage = '_research/IT_Hackathon_2026_PS_WARM_20261210'
    shard_count = 0
    raw_count = 0
    raw_bytes = 0
    for phase in ('development', 'main'):
        for folder in sorted((ROOT / stage / 'artifacts' / phase).glob('shard_*')):
            prefix = folder.relative_to(ROOT).as_posix() + '/'
            inventory = json.loads((folder / 'artifact_manifest.json').read_text())
            verified = json.loads((folder / 'VERIFIED.json').read_text())
            actual = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)}
            if set(actual) != set(inventory) | {'artifact_manifest.json', 'VERIFIED.json'}:
                raise ValueError(f'Shard inventory differs: {folder.name}')
            if any(actual[k] != v for k, v in inventory.items()):
                raise ValueError(f'Shard bytes differ: {folder.name}')
            if verified['status'] != 'PASS' or verified['manifest_sha256'] != actual['artifact_manifest.json']['sha256']:
                raise ValueError(f'Shard seal differs: {folder.name}')
            if verified['plan_sha256'] != files[stage + '/remote_reports/PLAN.json']['sha256']:
                raise ValueError(f'Shard plan differs: {folder.name}')
            shard_count += 1
            raw_count += len(actual)
            raw_bytes += sum(v['bytes'] for v in actual.values())
    if (shard_count, raw_count, raw_bytes) != (12, 10878, 3730230293):
        raise ValueError('Latest raw collection incomplete')
    result = dict(schema_version=2, files=files, file_count=len(files),
                  total_bytes=sum(v['bytes'] for v in files.values()),
                  source_file_count=len(source['files']), source_folders=source['folders'],
                  visibility='private', preserve_bytes=True,
                  latest_shards_verified=shard_count, latest_raw_files=raw_count, latest_raw_bytes=raw_bytes,
                  scope='Reviewed indexed paths; original seven-stage snapshot plus verified warm-start stage and documentation.',
                  exclusions=['manifest self-reference', 'ignored caches/environments', 'duplicate transfer bundles', 'nested upstream checkout', 'temporary coordination reports'])
    (ROOT / 'PUBLISH_MANIFEST.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    (ROOT / '.git/publish-pathspec').write_bytes(b''.join(p.encode('utf8') + b'\0' for p in sorted(files) + ['PUBLISH_MANIFEST.json']))
    print(json.dumps({k: v for k, v in result.items() if k != 'files'}, indent=2))

if __name__ == '__main__':
    main()
