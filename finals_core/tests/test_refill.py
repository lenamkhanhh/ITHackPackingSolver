"""refill: a small piece that holds the length jumps into an empty hole; everything else obeys the usual rules."""
import pytest

from finals_core.nesting import finisher
from finals_core.nesting.fallback import check_one_marker
from finals_core.schema import Marker, load_instance, make_placement, marker_length

U = [[0, 0], [600, 0], [600, 500], [400, 500], [400, 100], [200, 100], [200, 500], [0, 500]]      # a 200 x 400 pocket
BIT = [[0, 0], [150, 0], [150, 150], [60, 150]]


def pocket():
    """The bit stands to the right of the U, whose pocket is empty (the pocket opens to the edge of the fabric)."""
    inst = load_instance({"W": 500.0, "order": {"M": 1}, "pieces": [
        {"id": "U", "size": "M", "quantity": 1, "vertices": U}, {"id": "bit", "size": "M", "quantity": 1, "vertices": BIT}]}, "pocket")
    pl = [make_placement(inst.piece("M", "U"), 0, 0.0, 0.0, marker_id=1, set_id=1),
          make_placement(inst.piece("M", "bit"), 0, 601.0, 20.0, marker_id=1, set_id=1)]
    return inst, Marker(1, {"M": 1}, [1], pl)


@pytest.mark.parametrize("mode", ["one_way", "bundle_one_way", "free_180"])
def test_bit_jumps_into_the_pocket(monkeypatch, mode):
    inst, m = pocket()
    plain = finisher.finish_marker(inst, m, mode, time_s=3.0, workers=1, engine=False)
    assert marker_length(plain.placements) == pytest.approx(750.0, abs=0.1)
    monkeypatch.setattr(finisher, "REFILL", True)
    out = finisher.finish_marker(inst, m, mode, time_s=3.0, workers=1, engine=False)
    assert marker_length(out.placements) == pytest.approx(600.0, abs=0.1)
    assert check_one_marker(inst, m.ratio, out.placements, mode, None, marker_id=1, spreads=[1]).ok
    assert [(p.piece_id, p.set_id) for p in out.placements] == [("U", 1), ("bit", 1)]
    if mode == "one_way":
        assert {p.angle for p in out.placements} == {0}
