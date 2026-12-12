"""Light tests for portfolio.py: mocked children (tiny python scripts), mocked checker. Run with pytest."""
import json
import sys
import tempfile
import time
from pathlib import Path

import portfolio

PY = sys.executable
SLEEPER = ("import sys,time,pathlib;t=float(sys.argv[1]);time.sleep(t);"
           "pathlib.Path(sys.argv[2]).write_text(sys.argv[3])")
HANG = "import time;time.sleep(300)"


def fake_check(inp, out):
    d = json.loads(Path(out).read_text())  # raises on garbage -> invalid
    return {"valid": d["valid"], "n": d["n"], "WA": d["WA"]}


def payload(valid=True, n=5, wa=1.0):
    return json.dumps({"valid": valid, "n": n, "WA": wa, "placements": []})


def sleeper(out, text, t=0.1):
    return [PY, "-c", SLEEPER, str(t), str(out), text]


def run(tmp, cur, v2, budget=10.0, fallback=None, **kw):
    tmp = Path(tmp)
    inp = tmp/"in.json"
    inp.write_text("{}")
    outs = {"current": tmp/"o_portfolio"/"current"/"out.json", "v2": tmp/"o_portfolio"/"v2"/"out.json"}
    cmds = {"current": cur(outs["current"]), "v2": v2(outs["v2"])}
    fb = fallback or (lambda i: {"placements": [], "valid": True, "n": 1, "WA": 9.0})
    return portfolio.run_portfolio(inp, tmp/"o.json", budget, 1, cmds=cmds, cpus=[0, 1, 2, 3],
                                   check=fake_check, fallback=fb, reserve=0.0, kill_grace=kw.get("grace", 0.5))


def test_split_cpus():
    assert portfolio.split_cpus([0, 1, 2, 3]) == ([0, 1], [2, 3])
    assert portfolio.split_cpus([0, 1]) == ([0], [1])
    assert portfolio.split_cpus([0, 1, 2]) == ([0], [1, 2])
    assert portfolio.split_cpus([0]) == ([0], [0])


def test_choose_more_kits():
    with tempfile.TemporaryDirectory() as t:
        m = run(t, lambda o: sleeper(o, payload(n=5)), lambda o: sleeper(o, payload(n=7)))
        assert m["chosen"] == "v2"
        assert json.loads((Path(t)/"o.json").read_text())["n"] == 7
        assert (Path(t)/"o.metrics.json").is_file()


def test_tie_lower_wa():
    with tempfile.TemporaryDirectory() as t:
        m = run(t, lambda o: sleeper(o, payload(n=6, wa=2.0)), lambda o: sleeper(o, payload(n=6, wa=1.0)))
        assert m["chosen"] == "v2"
        m = run(t, lambda o: sleeper(o, payload(n=6, wa=0.5)), lambda o: sleeper(o, payload(n=6, wa=1.0)))
        assert m["chosen"] == "current"


def test_invalid_ignored():
    with tempfile.TemporaryDirectory() as t:
        m = run(t, lambda o: sleeper(o, payload(valid=False, n=99)), lambda o: sleeper(o, payload(n=3)))
        assert m["chosen"] == "v2"


def test_garbage_and_missing_fall_back():
    with tempfile.TemporaryDirectory() as t:
        m = run(t, lambda o: sleeper(o, "not json"), lambda o: [PY, "-c", "pass"])
        assert m["chosen"] == "baseline" and m["fallback_used"]
        assert json.loads((Path(t)/"o.json").read_text())["valid"] is True


def test_hanging_child_killed_and_budget_kept():
    with tempfile.TemporaryDirectory() as t:
        t0 = time.monotonic()
        m = run(t, lambda o: [PY, "-c", HANG], lambda o: sleeper(o, payload(n=4)), budget=1.5, grace=0.5)
        wall = time.monotonic()-t0
        assert m["results"]["current"]["killed"] is True
        assert m["chosen"] == "v2"
        assert wall < 1.5+0.5+3, wall
        assert m["wall"] < 1.5+0.5+3


def test_all_hang_still_writes_output_within_budget():
    with tempfile.TemporaryDirectory() as t:
        t0 = time.monotonic()
        m = run(t, lambda o: [PY, "-c", HANG], lambda o: [PY, "-c", HANG], budget=1.0, grace=0.5)
        assert time.monotonic()-t0 < 4
        assert m["chosen"] == "baseline"
        assert (Path(t)/"o.json").is_file()


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
