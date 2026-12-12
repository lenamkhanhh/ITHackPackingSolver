import math
from pathlib import Path

import pytest

from bounds import kit_bounds, load_input


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def data(pieces, L=6000, W=1500):
    return dict(L=L, W=W, pieces=[dict(id=f'p{i}', vertices=v, quantity=q) for i, (v, q) in enumerate(pieces)])


# (case, known feasible kit count): grids with pitch 100, 1 mm gap.
CASES = [
    ('squares99', data([(rect(99, 99), 1)]), 900),                 # 60 x 15 grid
    ('rect199x99', data([(rect(199, 99), 1)]), 450),               # 30 x 15 grid
    ('mixed', data([(rect(99, 99), 2), (rect(199, 99), 1)]), 225),  # 4 cells per kit, 900 cells
]


@pytest.mark.parametrize('name,d,feasible', CASES)
def test_bound_not_below_feasible(name, d, feasible):
    b = kit_bounds(d)
    for key in ('plain', 'buf', 'per_type', 'tight'):
        assert b[key] >= feasible, (name, key, b)


@pytest.mark.parametrize('name,d,feasible', CASES)
def test_buffer_bound_not_above_plain(name, d, feasible):
    b = kit_bounds(d)
    assert b['buf'] <= b['plain']
    assert b['tight'] <= b['buf'] and b['tight'] <= b['per_type']


def test_buffer_bound_strictly_tighter_when_gap_matters():
    # 100x100 squares: plain says 900 but they would need 0 gap; buffered bound must be < 900.
    b = kit_bounds(data([(rect(100, 100), 1)]))
    assert b['plain'] == 900 and b['buf'] < 900


def test_thick_pieces_bound_valid():
    # 800x800 squares on W=1500: single row, 7 fit (7*800+6 <= 6000). Bound must be >= 7 and <= plain.
    b = kit_bounds(data([(rect(800, 800), 1)]))
    assert 7 <= b['per_type'] <= b['plain']


def test_real_input_if_present():
    p = Path('D:/Code/Code/AIO/Code/ZaloAIC/_research/IT_Hackathon_2026_20261205/sources/ITHackathon/train/set_000376.json')
    if not p.exists():
        pytest.skip('train data missing')
    b = kit_bounds(load_input(p))
    assert b['tight'] <= b['buf'] <= b['plain']
    assert b['tight'] >= 36  # 'current' achieved 36 kits there
