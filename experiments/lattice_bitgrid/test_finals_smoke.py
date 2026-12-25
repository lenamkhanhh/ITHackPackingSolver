"""Cheap checks of the finals smoke harness (no solver run): job list, batches, event parsing."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_v3_gha_config as cfg  # noqa: E402
import finals_smoke as fs  # noqa: E402


def test_jobs_exist_and_cover_the_required_families():
    jobs = fs.job_list()
    ids = [j["id"] for j in jobs]
    assert len(ids) == len(set(ids))
    for j in jobs:
        assert Path(j["input"]).is_file(), j["input"]
    assert [j["id"] for j in jobs[:10]] == cfg.THANH10_CASES
    data = {j["id"]: json.loads(Path(j["input"]).read_text(encoding="utf-8-sig")) for j in jobs}
    assert any(d["W"] > d["L"] for d in data.values())
    assert any(d["L"] >= 15000 for d in data.values())
    assert any(p.get("radius") for d in data.values() for p in d["pieces"])
    assert {j["tilt"] for j in jobs} >= {0.0, 1.0, 2.0}
    modes = {str(d.get("rotation")) for d in data.values()}
    assert {"Z", "B", "S"} <= modes


def test_batches_are_small_enough_for_three_minutes():
    # one job takes about 21 s of wall time (30 s budget = 20 s of solver time + grading)
    for b in fs.batches(fs.job_list()):
        assert len(b) * 30 <= 3 * 60 + 1


def test_read_events_reports_deadline_and_last_improve(tmp_path):
    p = tmp_path / "ev.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in [
        {"event": "start", "deadline_s": 20.0, "t": 0.0},
        {"event": "improve", "n": 3, "t": 1.5},
        {"event": "improve", "n": 4, "t": 7.0},
        {"event": "done", "t": 20.0, "stats": {"attempts": 9, "successes": 4}},
    ]), encoding="utf-8")
    ev = fs.read_events(p)
    assert ev["deadline_s"] == 20.0 and ev["improves"] == 2 and ev["last_improve_n"] == 4
    assert ev["done_t"] == 20.0 and ev["attempts"] == 9
    assert fs.read_events(tmp_path / "missing.jsonl") == {"improves": 0}
