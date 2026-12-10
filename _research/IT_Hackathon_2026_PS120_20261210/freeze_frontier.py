"""Lock qualified V2 after development and before any fresh-B evaluation."""
from datetime import datetime, timezone
import json
from pathlib import Path
from benchmark_final import snapshot, verify_hashes, sha, ensure_gate, JUDGE

ROOT = Path(__file__).parent.resolve()


def main():
    destination = ROOT / 'FROZEN_FRONTIER.json'
    if destination.exists():
        raise FileExistsError('V2 freeze already exists')
    assert not (ROOT / 'artifacts/final_evaluation_frontier').exists()
    ensure_gate(JUDGE)
    previous = json.loads((ROOT / 'FROZEN_MODEL.json').read_text())
    verify_hashes(previous['hashes'])
    folder = ROOT / 'artifacts/development_frontier'
    completed = json.loads((folder / 'COMPLETED.json').read_text())
    assert completed['results_sha256'] == sha(folder / 'results.json')
    rows = json.loads((folder / 'results.json').read_text())
    assert len(rows) == completed['runs'] == 4
    assert all(r['accepted'] and r['wall_seconds'] <= 120 and r['method'] == 'frontier' for r in rows)
    qualification = json.loads((ROOT / 'artifacts/frontier_qualification.json').read_text())
    assert qualification['status'] == 'PASS'
    assert qualification['solver_sha256'] == sha(ROOT / 'solver_frontier.py')
    assert qualification['test_sha256'] == sha(ROOT / 'test_frontier.py')
    record = dict(solver_sha256=sha(ROOT / 'solver_frontier.py'),
                  final_plan_sha256=sha(ROOT / 'final_plan.json'),
                  development_results_sha256=sha(folder / 'results.json'),
                  qualification=qualification, hashes=snapshot(),
                  frozen_utc=datetime.now(timezone.utc).isoformat(),
                  rule='No V2 tuning after observing fresh evaluation B; keep complete V1 negative results')
    destination.write_text(json.dumps(record, indent=2), encoding='utf8')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
