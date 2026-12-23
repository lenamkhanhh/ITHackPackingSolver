"""Trich `best_source` + event Phase 2-4 cua ca hai ben Mode B tu ket qua GHA (bs_pair_runner), vd wave mg18-v2.

Cau hoi no tra loi: vi sao Mode B ({0,180}, khoa 0 deg) `wp21_cleanfix` thua `wp21_flat_only`?
Lan nao thua thi lay duoc thang tu log: lop nguon cua loi giai cuoi (`done.best_source`: dp_p1a / p3_track_* / ...),
Phase 2 di nhanh nao, Track W co chay khong (vd set_000347 BTC60: 0 event Track W o ca 2 luot thua).

Dau vao: thu muc da giai nen artifact; moi cap la 1 thu muc co `pair.json` + `v1/events.jsonl` (base) +
`trial/events.jsonl` (variant). Quet de quy.
    python experiments/wp22_opus_r2/analysis/modeb_extract.py <results_dir> [--mode B] [--out modeB_extract.json]
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

PHASE_EVENTS = ("phase2_done", "phase3_track_wall", "phase3_track_b", "phase3_track_a", "phase3_deep_rescue", "phase4_slp_compact")


def read_events(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def side_summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    done = next((e for e in reversed(events) if e.get("event") == "done"), {})
    p2 = next((e for e in events if e.get("event") == "phase2_done"), {})
    adopts = [e.get("source") for e in events if e.get("event") == "incumbent" and e.get("source") != "empty_fallback"]
    phase = [
        {k: e.get(k) for k in ("t", "event", "src", "sym", "before", "after", "unroll_len", "pincap_len") if e.get(k) is not None}
        for e in events
        if e.get("event") in PHASE_EVENTS[1:]
    ]
    return {
        "variant": next((e.get("variant") for e in events if e.get("event") == "start"), None),
        "best_n": done.get("best_n"),
        "best_source": done.get("best_source"),
        "best_next_len": done.get("best_next_len"),
        "phase2_mode": p2.get("mode"),
        "adopt_sources": adopts,
        "n_track_wall": sum(1 for e in phase if e["event"] == "phase3_track_wall"),
        "phase3": phase,
    }


KNOWN_MODES = ("Z", "B", "S")


def extract(root: Path, mode: str = "B", unknown: list[str] | None = None) -> list[dict[str, Any]]:
    """Rows for pairs of `mode`. Pairs whose `mode` is not Z/B/S are appended to `unknown` (never dropped silently)."""
    rows = []
    for pj in sorted(root.rglob("pair.json")):
        pair = json.loads(pj.read_text(encoding="utf-8"))
        if pair.get("mode") not in KNOWN_MODES:
            if unknown is not None:
                unknown.append(f"{pj}: mode={pair.get('mode')!r}")
            continue
        if pair.get("mode") != mode:
            continue
        spec = pair.get("spec", {})
        rows.append({
            "job": pair.get("job"),
            "case": spec.get("case"),
            "seed": spec.get("seed"),
            "dn": pair.get("dn"),
            "base": side_summary(read_events(pj.parent / "v1" / "events.jsonl")),
            "trial": side_summary(read_events(pj.parent / "trial" / "events.jsonl")),
        })
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def cls(r):
        # A pair without `dn` (or without a `done` event on either side) is an error, never a tie.
        if not isinstance(r["dn"], int) or r["base"]["best_n"] is None or r["trial"]["best_n"] is None:
            return "error"
        return "loss" if r["dn"] < 0 else ("win" if r["dn"] > 0 else "tie")

    keys = ("loss", "tie", "win", "error")
    return {
        "pairs": len(rows),
        "by_result": dict(Counter(cls(r) for r in rows)),
        "errors": sorted(str(r["job"]) for r in rows if cls(r) == "error"),
        "trial_phase2_mode_by_result": {k: dict(Counter(r["trial"]["phase2_mode"] for r in rows if cls(r) == k)) for k in keys},
        "trial_best_source_by_result": {k: dict(Counter(r["trial"]["best_source"] for r in rows if cls(r) == k)) for k in keys},
        "base_best_source_by_result": {k: dict(Counter(r["base"]["best_source"] for r in rows if cls(r) == k)) for k in keys},
        "losses_wall_without_track_w": sorted(
            r["job"] for r in rows
            if cls(r) == "loss" and str(r["trial"]["phase2_mode"] or "").startswith("wallpaper") and r["trial"]["n_track_wall"] == 0
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results_dir")
    ap.add_argument("--mode", default="B")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    unknown: list[str] = []
    rows = extract(Path(a.results_dir), a.mode, unknown)
    doc = {"summary": {**summarize(rows), "unknown_mode_pairs": unknown}, "rows": rows}
    for u in unknown:
        print(f"[modeb_extract] WARNING unknown mode: {u}", file=sys.stderr)
    text = json.dumps(doc, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(json.dumps(doc["summary"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
