"""Unit test cho analysis/modeb_extract.py tren 1 fixture nho dung cau truc out_dir cua bs_pair_runner."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / "analysis"))
import modeb_extract as mx  # noqa: E402


def _write(d: Path, pair: dict, v1: list[dict], trial: list[dict]) -> None:
    (d / "v1").mkdir(parents=True)
    (d / "trial").mkdir(parents=True)
    (d / "pair.json").write_text(json.dumps(pair), encoding="utf-8")
    (d / "v1" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in v1) + "\nnot-json\n", encoding="utf-8")
    (d / "trial" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in trial), encoding="utf-8")


class TestModeBExtract(unittest.TestCase):
    def test_extract_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root / "a" / "out",
                {"job": "modeB_wp21_cleanfix__mg_C01_42", "mode": "B", "dn": -1, "spec": {"case": "mg_C01", "seed": 42}},
                [{"event": "start", "variant": "wp21_flat_only"}, {"event": "incumbent", "source": "dp_p1a"},
                 {"event": "phase2_done", "mode": "flat_champion"}, {"event": "phase3_track_b", "t": 200, "src": "all_p2", "before": 12010.0, "after": 11990.0},
                 {"event": "done", "best_n": 10, "best_source": "p3_track_b_1", "best_next_len": 12400.0}],
                [{"event": "start", "variant": "wp21_cleanfix"}, {"event": "phase2_done", "mode": "wallpaper_champion_p2"},
                 {"event": "done", "best_n": 9, "best_source": "dp_p1a", "best_next_len": 12020.0}],
            )
            _write(
                root / "b",
                {"job": "modeB_wp21_cleanfix__mg_C02_42", "mode": "B", "dn": 0, "spec": {"case": "mg_C02", "seed": 42}},
                [{"event": "done", "best_n": 10, "best_source": "dp_p2"}],
                [{"event": "phase2_done", "mode": "wallpaper_champion_p1"}, {"event": "phase3_track_wall", "t": 220, "sym": "p1", "unroll_len": 12100.0, "pincap_len": 12010.0},
                 {"event": "done", "best_n": 10, "best_source": "p3_track_p1_1"}],
            )
            _write(root / "c", {"job": "modeS_x", "mode": "S", "dn": 0, "spec": {}}, [], [])
            # no `done` on the trial side and no `dn`: must be an error, not a tie
            _write(
                root / "d",
                {"job": "modeB_wp21_cleanfix__mg_C03_42", "mode": "B", "spec": {"case": "mg_C03", "seed": 42}},
                [{"event": "done", "best_n": 10, "best_source": "dp_p1a"}],
                [{"event": "phase2_done", "mode": "flat_champion"}],
            )
            _write(root / "e", {"job": "weird", "mode": 2, "dn": 0, "spec": {}}, [], [])
            unknown: list = []
            rows = mx.extract(root, "B", unknown)
            self.assertEqual(len(unknown), 1)
            self.assertIn("mode=2", unknown[0])
            self.assertEqual([r["case"] for r in rows], ["mg_C01", "mg_C02", "mg_C03"])
            self.assertIsNone(rows[2]["trial"]["best_n"])
            s_err = mx.summarize(rows)
            self.assertEqual(s_err["by_result"], {"loss": 1, "tie": 1, "error": 1})
            self.assertEqual(s_err["errors"], ["modeB_wp21_cleanfix__mg_C03_42"])
            rows = rows[:2]
            r0 = rows[0]
            self.assertEqual(r0["base"]["best_source"], "p3_track_b_1")
            self.assertEqual(r0["base"]["adopt_sources"], ["dp_p1a"])
            self.assertEqual(r0["base"]["phase3"][0]["event"], "phase3_track_b")
            self.assertEqual(r0["trial"]["phase2_mode"], "wallpaper_champion_p2")
            self.assertEqual(rows[1]["trial"]["n_track_wall"], 1)
            s = mx.summarize(rows)
            self.assertEqual(s["by_result"], {"loss": 1, "tie": 1})
            self.assertEqual(s["losses_wall_without_track_w"], ["modeB_wp21_cleanfix__mg_C01_42"])
            self.assertEqual(s["base_best_source_by_result"]["loss"], {"p3_track_b_1": 1})


if __name__ == "__main__":
    unittest.main()
