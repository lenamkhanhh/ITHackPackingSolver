"""Round 3.2 P1: dual-plan polish (successive halving over the two best plans), all engines faked.

Reuses the `env` fixture of test_pipeline_e2e.py (fake planner, nester, selection, polish). `spy` wraps the faked
polish_slots to record, per call, the target keys and the absolute deadline."""
from __future__ import annotations

import time

import pytest

from finals_core import cop, nesting, pipeline
from finals_core import polish as polish_mod
from finals_core.pipeline import solve_order
from finals_core.schema import Limits, ratio_key
from finals_core.tests.test_pipeline_e2e import (Env, bbox_layout, env, fake_plan, marker_length,  # noqa: F401
                                                 strict_ok)

OPTS = {"workers": 2, "slp": False}


@pytest.fixture
def spy(env, monkeypatch):
    """Records every polish_slots call: target keys / plies / incumbent lengths and the deadlines."""
    calls = []
    inner = polish_mod.polish_slots

    def wrapped(instance, targets, target_mode, *, deadline, time_budget_s, **kw):
        calls.append({"keys": [t.key for t in targets], "plies": {t.key: t.plies for t in targets},
                      "inc": {t.key: t.incumbent.length for t in targets}, "weights": {t.key: t.weight for t in targets},
                      "deadline": deadline, "budget": time_budget_s, "now": time.monotonic()})
        return pipeline._call_flex(inner, instance, targets, target_mode, deadline=deadline,
                                   time_budget_s=time_budget_s, **kw)

    monkeypatch.setattr(polish_mod, "polish_slots", wrapped)
    return calls


def two_close_plans(monkeypatch, ex_inst, names=("min_markers", "balanced_factory")):
    """The planner returns exactly these two (different heaviest markers); feedback adds replans of the same."""
    def build_plans(instance, limits, surrogate, strategies=cop.STRATEGY_NAMES, *, k_caps=None):
        return [fake_plan(instance, s, limits) for s in names]
    monkeypatch.setattr(cop, "build_plans", build_plans)


def run(inst, mode="free_180", budget=40, **opt):
    events = []
    options = dict(OPTS, **opt)
    res = solve_order(inst, mode, Limits(max_sets=4), time_budget_s=budget, progress=events.append, options=options)
    return res, events


def test_option_off_is_one_single_stage_call(env, ex2, spy):
    inst, _ = ex2
    res, _ = run(inst, polish_dual=False)
    assert len(spy) == 1
    d = res.phases["polish"]["dual"]
    assert d["used"] is False and d["reason"] == "off"
    assert pipeline._Opts().polish_dual is False and pipeline._Opts().dual_gap == 0.03 \
        and pipeline._Opts().dual_frac == 0.4


def test_default_options_are_single_stage(env, ex2, spy):
    inst, _ = ex2
    run(inst)
    assert len(spy) == 1


def test_close_runner_up_gives_two_calls_with_growing_deadline(env, ex2, spy, monkeypatch):
    inst, _ = ex2
    two_close_plans(monkeypatch, inst)
    nest_end_cap = time.monotonic() + 40 * (1 - 0.06) + 0.5          # slp off: polish may run to nest_end - allow
    res, ev = run(inst, polish_dual=True, dual_gap=10.0)
    ph = res.phases["polish"]
    d = ph["dual"]
    assert d["used"] is True, d
    assert len(spy) == 2
    a, b = spy
    assert b["deadline"] > a["deadline"]
    assert a["deadline"] <= b["deadline"] <= nest_end_cap
    # stage A takes dual_frac of the window
    win = ph["end_s"] - ph["start_s"]
    assert a["budget"] == pytest.approx(0.4 * win, abs=1e-3)
    assert b["budget"] < win and b["budget"] > 0.4 * win - 0.5
    # stage A = union of the two plans' markers; stage B = markers of the re-ranked leader only
    assert d["stage_a"]["targets"] and d["stage_b"]["targets"]
    assert len(a["keys"]) > len(b["keys"])
    assert set(b["keys"]) <= set(a["keys"]) or d["switched"]
    assert d["leader_before"] != d["runner_up"]
    assert [e["name"] for e in ev if e["event"] == "phase"][:5] == ["scout", "feedback", "polish", "polish_dual_a",
                                                                    "polish_dual_b"]


def test_union_weight_is_max_plies_times_length(env, ex2, spy, monkeypatch):
    inst, _ = ex2
    two_close_plans(monkeypatch, inst)
    run(inst, polish_dual=True, dual_gap=10.0)
    a = spy[0]
    for k, w in a["weights"].items():
        assert w == pytest.approx(a["plies"][k] * a["inc"][k])
    # a marker in both plans (the one-size singles cannot be: min_markers and balanced_factory share none here)
    assert len(set(a["keys"])) == len(a["keys"])


def test_far_runner_up_is_a_single_call(env, ex2, spy, monkeypatch):
    inst, _ = ex2
    two_close_plans(monkeypatch, inst)
    res, _ = run(inst, polish_dual=True, dual_gap=-1.0)         # no runner-up can be within a negative gap
    assert len(spy) == 1
    d = res.phases["polish"]["dual"]
    assert d["used"] is False and d["reason"] in ("runner-up too far", "no runner-up with a different heaviest marker")


def test_short_window_is_a_single_call(env, ex2, spy, monkeypatch):
    inst, _ = ex2
    two_close_plans(monkeypatch, inst)
    res, _ = run(inst, polish_dual=True, dual_gap=10.0, dual_min_stage_s=100.0)
    assert len(spy) == 1 and res.phases["polish"]["dual"]["reason"] == "window too short"


def test_dual_phase_record_fields(env, ex2, spy, monkeypatch):
    inst, _ = ex2
    two_close_plans(monkeypatch, inst)
    res, _ = run(inst, polish_dual=True, dual_gap=10.0)
    ph = res.phases["polish"]
    for k in ("adopted", "gains_mm", "targets", "log", "impl", "rejected"):
        assert k in ph, k
    d = ph["dual"]
    for k in ("used", "leader_before", "runner_up", "gap", "stage_a", "leader_after", "stage_b"):
        assert k in d, k
    for st in ("stage_a", "stage_b"):
        for k in ("start_s", "end_s", "targets", "adopted", "gains_mm"):
            assert k in d[st], (st, k)
    assert d["stage_a"]["start_s"] <= d["stage_b"]["start_s"] < d["stage_b"]["end_s"]   # fakes return at once
    assert d["stage_b"]["end_s"] == ph["end_s"]
    assert d["gap"] >= 0


@pytest.mark.parametrize("mode", ["longer", "invalid_shorter", "raise"])
def test_incumbent_never_lost_when_stage_a_is_worse_or_broken(env, datasets, spy, monkeypatch, mode):
    inst = datasets["228"]
    env.nest_sep = 80.0
    two_close_plans(monkeypatch, inst)
    base = solve_order(inst, "free_180", Limits(max_sets=4), time_budget_s=40, options=dict(OPTS, polish=False))
    n0 = len(spy)
    env.polish_mode = mode
    res = solve_order(inst, "free_180", Limits(max_sets=4), time_budget_s=40,
                      options=dict(OPTS, polish_dual=True, dual_gap=10.0))
    strict_ok(inst, res, "free_180", Limits(max_sets=4))
    assert len(spy) - n0 >= 1
    assert res.phases["polish"]["adopted"] == []
    assert res.best.fabric_mm <= base.best.fabric_mm + 1e-6


def test_stage_a_gain_is_adopted_and_stage_b_warm_starts_from_it(env, datasets, spy, monkeypatch):
    inst = datasets["228"]
    env.nest_sep = 80.0
    two_close_plans(monkeypatch, inst)
    env.polish_mode = "better"
    res = solve_order(inst, "free_180", Limits(max_sets=4), time_budget_s=40,
                      options=dict(OPTS, polish_dual=True, dual_gap=10.0))
    strict_ok(inst, res, "free_180", Limits(max_sets=4))
    d = res.phases["polish"]["dual"]
    if d["used"]:
        assert d["stage_a"]["adopted"]
        a, b = spy[0], spy[1]
        for k in b["keys"]:
            if k in a["keys"]:                       # stage B's incumbent is the stage-A layout, not the scout one
                assert b["inc"][k] <= a["inc"][k] + 1e-9
        assert any(b["inc"][k] < a["inc"][k] - 1e-6 for k in b["keys"] if k in a["keys"])
