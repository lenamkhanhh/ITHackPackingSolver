import json
from pathlib import Path
import tempfile
import unittest
from plan import build, METHODS
from events import Events
from runner import preflight

class Phase0Tests(unittest.TestCase):
    def test_plan_covers_25_disjoint_strata(self):
        rows=[dict(case=f"case{i}_{j}",n=n,concavity=j/30)
              for i,n in enumerate([8,13,18,25,40]) for j in range(30)]
        plan=build(rows)
        self.assertEqual(plan,build(rows))
        self.assertEqual(len(plan["jobs"]),125)
        self.assertEqual(len({j["job"] for j in plan["jobs"]}),125)
        self.assertEqual({(c["group"],c["concavity_stratum"]) for c in plan["cases"]},
                         {(i,j) for i in range(5) for j in range(5)})
        self.assertAlmostEqual(sum(c["weight"] for c in plan["cases"]),.15)
        for c in plan["cases"]:
            self.assertEqual({j["method"] for j in plan["jobs"] if j["case_id"]==c["case_id"]},set(METHODS))

    def test_preflight_rejects_unimplemented_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,"qualified"):
                preflight(dict(methods={m:dict(qualified=False) for m in METHODS},files={}),Path(tmp))

    def test_strict_events_and_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Events(Path(tmp)/"events.jsonl")
            e.emit("c1","start",n=2)
            e.emit("c1","finish",n=3)
            with self.assertRaises(ValueError):
                e.emit("c1","invalid",loss=float("nan"))
            e.close()
            rows=list(map(json.loads,(Path(tmp)/"events.jsonl").read_text().splitlines()))
            self.assertEqual([r["sequence"] for r in rows],[0,1])
            with self.assertRaises(FileExistsError):
                Events(Path(tmp)/"events.jsonl")

if __name__=="__main__":
    unittest.main()
