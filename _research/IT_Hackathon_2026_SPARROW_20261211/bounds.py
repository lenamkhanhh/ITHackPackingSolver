"""Valid upper bounds on the number of complete kits that fit on one sheet.

Notation: sheet L x W, pieces must lie inside [0,L]x[0,W], pairwise distance
>= 1 mm (touching the sheet edge is allowed), rotation free, no mirroring.
A kit is one copy of every type, type t having quantity q_t.

(plain)  floor(L*W / kit_area).  Valid: pieces are interior-disjoint in the sheet.

(a) gap-inflated area bound.  Let B(P) = P buffered by 0.5 mm (Minkowski sum
    with a disc of radius 0.5).  If two pieces are >= 1 mm apart, their
    0.5-buffers have disjoint interiors (a common interior point would be
    within 0.5 of both pieces, so the pieces would be < 1 apart).  Every piece
    lies in [0,L]x[0,W], so every buffer lies in [-0.5,L+0.5]x[-0.5,W+0.5],
    an (L+1)x(W+1) rectangle.  Disjoint sets inside a region have total
    area <= region area, so k * sum_t q_t*area(B(P_t)) <= (L+1)(W+1).
    Rotation/translation do not change area(B(P)).  We compute area(B(P)) with a
    polygonal buffer (quad_segs=16); that polygon is inscribed in the true
    buffer, so its area is <= the true one, the denominator is only
    underestimated and the bound stays valid.  Bound = floor((L+1)(W+1)/D).

(b) per-type bounds.  If a type can be placed at most m_t times on the sheet,
    then k * q_t <= m_t, i.e. k <= floor(m_t / q_t).  m_t is the min of
      (b1) the buffered-area bound for that type alone, floor((L+1)(W+1)/area(B(P_t)));
      (b2) a thickness (inscribed-disc) bound.  Let r be the radius of a
           disc contained in P_t (we use a lower bound of the maximum
           inscribed radius; any smaller radius is also contained).  A disc
           is rotation invariant, so for every placement its centre lies in
           [r, L-r] x [r, W-r] (the piece is inside the sheet) and two
           centres are >= 2r+1 apart (pieces are >= 1 apart).  Oler's theorem
           (1961): N points with mutual distances >= d in a convex region of
           area A and perimeter P satisfy N <= (2/sqrt3)*A/d^2 + P/(2d) + 1.
           Hence m_t <= that quantity with A=(L-2r)(W-2r), d=2r+1.
           This is what limits "thick" pieces (e.g. inradius near W/2 allows
           only one row, so the count is governed by the length L).
           In addition (strip refinement), if the centre strip is thinner than d
           (b' = W-2r < d) any two centres differ by |dy| <= b', so they need
           |dx| >= sqrt(d^2-b'^2) =: s; sorting by x, N <= floor((L-2r)/s)+1.
           (Same with the roles of L and W swapped when L-2r < d; irrelevant here.)
    If 2r > W the piece cannot be placed at all and the input is infeasible;
    we then clamp A,P at 0 (bound 1 point, harmless for valid inputs).

bound_tight = min(plain, (a), min_t (b)).  All values are valid upper bounds.
"""
import json
import math
from pathlib import Path

from shapely.geometry import Polygon, Point

GAP_HALF = 0.5


def load_input(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def piece_geom(p):
    if 'radius' in p:
        return Point(0, 0).buffer(p['radius'], quad_segs=64)
    g = Polygon(p['vertices'])
    if not g.is_valid:
        g = g.buffer(0)
    return g


def buffered_area(g, half=GAP_HALF):
    return g.buffer(half, quad_segs=16).area


def inscribed_radius(g):
    from shapely import maximum_inscribed_circle
    line = maximum_inscribed_circle(g, tolerance=max(0.01, 1e-4 * math.sqrt(g.area)))
    return line.length


def oler_max_points(L, W, r):
    a = max(L - 2 * r, 0.0)
    b = max(W - 2 * r, 0.0)
    d = 2 * r + 1.0
    m = (2 / math.sqrt(3)) * a * b / d ** 2 + (a + b) / d + 1.0
    for lo, hi in ((b, a), (a, b)):
        if lo < d:
            s = math.sqrt(d * d - lo * lo)
            m = min(m, math.floor(hi / s) + 1)
    return m


def type_info(data):
    out = []
    for p in data['pieces']:
        g = piece_geom(p)
        out.append(dict(q=int(p['quantity']), g=g, area=g.area, barea=buffered_area(g)))
    return out


def kit_bounds(data, types=None):
    L, W = data['L'], data['W']
    types = types or type_info(data)
    kit_area = sum(t['q'] * t['area'] for t in types)
    plain = math.floor(L * W / kit_area)
    kit_barea = sum(t['q'] * t['barea'] for t in types)
    b_a = math.floor((L + 1) * (W + 1) / kit_barea)
    b_b = None
    for t in types:
        m_area = (L + 1) * (W + 1) / t['barea']
        if 'r' not in t:
            t['r'] = inscribed_radius(t['g'])
        m = min(m_area, oler_max_points(L, W, t['r']))
        v = math.floor(m / t['q'])
        b_b = v if b_b is None else min(b_b, v)
    return dict(plain=plain, buf=min(plain, b_a), per_type=min(plain, b_b),
                tight=min(plain, b_a, b_b), kit_area=kit_area, kit_barea=kit_barea)


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        print(f, kit_bounds(load_input(f)))
