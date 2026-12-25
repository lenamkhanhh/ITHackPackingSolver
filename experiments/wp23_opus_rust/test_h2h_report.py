"""Unit test for gha/h2h_report.py on a tiny fake collected wave (no network, no solver)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CHECKER = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"


def _row(variant: str, case: str, seed: int, v1_n: int, n: int, fam: str) -> dict:
    res = lambda k: {"wall": 280.0, "timeout": False, "rc": 0, "valid": True, "n": k, "u": 0.8 + k / 1000.0,  # noqa: E731
                     "min_gap_lb_mm": 1.0078, "verdict": {}}
    return {"job": f"{variant}__{case}_{seed}", "variant": variant, "checker": CHECKER,
            "spec": {"case": case, "seed": seed, "family": fam}, "budget": 300,
            "v1": res(v1_n), "trial": res(n), "dn": n - v1_n, "dp": round(100.0 * (n - v1_n) / 1000.0, 6), "saved_mm2": 0.0}


class TestH2HReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "run"
            rows = [
                _row("wp22_final_z", "set_a", 1, 10, 10, "fa"), _row("wp23_cc_p33", "set_a", 1, 10, 11, "fa"),
                _row("wp22_final_z", "set_b", 1, 20, 21, "fb"), _row("wp23_cc_p33", "set_b", 1, 20, 21, "fb"),
            ]
            for i, r in enumerate(rows):
                # `collect` writes batches/<b>/pair.json; an extra out/ level is accepted too
                out = run / "batches" / f"b{i}" / ("out" if i in (0, 3) else "")
                (out / "trial").mkdir(parents=True)
                (out / "pair.json").write_text(json.dumps(r), encoding="utf-8")
                if r["variant"] == "wp23_cc_p33":
                    evs = [{"event": "wp23_cc", "stage": "step33", "before": 6010.0, "after": 5998.0},
                           {"event": "done", "best_source": "p3_cc_0" if r["spec"]["case"] == "set_a" else "dp_p1a"}]
                    (out / "trial" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in evs) + "\n", encoding="utf-8")
            dst = Path(td) / "report.json"
            subprocess.run([sys.executable, str(HERE / "gha" / "h2h_report.py"), "--run-dir", str(run), "--base", "wp22_final_z",
                            "--new", "wp23_cc_p33", "--out", str(dst)], check=True, capture_output=True)
            rep = json.loads(dst.read_text(encoding="utf-8"))
            hh = rep["h2h_wp23_cc_p33_vs_wp22_final_z"]
            self.assertEqual((hh["n"], hh["wins"], hh["ties"], hh["losses"], hh["dn"]), (2, 1, 1, 0, 1))
            self.assertEqual(rep["wp23_cc_p33_vs_v1"]["wins"], 2)
            self.assertEqual(rep["wp22_final_z_vs_v1"]["wins"], 1)
            tel = rep["cc_telemetry"]
            self.assertEqual((tel["total_calls"], tel["improved_gt_0_5mm"], tel["mean_gain_mm"]), (2, 2, 12.0))
            self.assertEqual([d["case"] for d in tel["direct_p3_cc_wins"]], ["set_a"])


if __name__ == "__main__":
    unittest.main()
