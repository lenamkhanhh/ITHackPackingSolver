"""G1: pair super-piece potential at continuous relative angles. Approximations documented in G1.md."""
from common import *
import time, sys, numpy as np, pyclipper, statistics as st
from shapely import affinity
from orientation import OrientationPolicy
S = 100.0; TOL = 0.5
DIRS = np.deg2rad(np.arange(360)); U = np.stack([np.cos(DIRS), np.sin(DIRS)], 1)  # 360 x 2
TH = np.arange(90)  # candidate bbox orientations (deg), 1 deg step
pol = OrientationPolicy("Z")

def rot(pts, d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return pts @ np.array([[c, s], [-s, c]])

def support(pts):  # 360 support values
    return (pts @ U.T).max(0)

def nfp_ring(a_int, Bd_pts):
    b = [(int(round(-x * S)), int(round(-y * S))) for x, y in Bd_pts]
    r = pyclipper.MinkowskiSum(a_int, b, True)
    pc = pyclipper.Pyclipper(); pc.AddPaths(r, pyclipper.PT_SUBJECT, True)
    u = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    ring = max(u, key=lambda p: abs(pyclipper.Area(p)))
    ring = np.array(ring, float) / S
    mid = (ring + np.roll(ring, -1, 0)) / 2
    return np.vstack([ring, mid])

def best_density(hA, Bd_pts, T, areasum):
    hB = support(Bd_pts)
    tu = T @ U.T                      # T x 360
    ext = np.maximum(hA[None, :], hB[None, :] + tu)   # support of union in each dir
    w = ext[:, TH] + ext[:, TH + 180]
    w2 = ext[:, TH + 90] + ext[:, (TH + 270) % 360]
    area = (w * w2).min(1)
    i = int(area.argmin())
    return areasum / area[i], i, area

def exact(A, Bd, t, areasum):
    U_ = A.union(affinity.translate(Bd, t[0], t[1]))
    return areasum / U_.minimum_rotated_rectangle.area, areasum / U_.convex_hull.area

def pair_eval(A, B, a_pts, a_int, hA, grid_rel, areasum):
    Bs = Polygon(B.vertices).simplify(TOL)
    Bv = np.array(B.vertices, float)
    Bs_pts = np.array(Bs.exterior.coords[:-1], float)
    cache = {}
    def ev(d):
        key = round(d % 360, 4)
        if key in cache: return cache[key]
        Bp = rot(Bs_pts, key); T = nfp_ring(a_int, Bp)
        dens, i, area = best_density(hA, rot(Bv, key), T, areasum)
        cache[key] = (dens, T[i]); return cache[key]
    coarse = {d: ev(d)[0] for d in range(0, 360, 2)}
    gr = sorted({round(x % 360, 4) for x in grid_rel})
    for d in gr: ev(d)
    top = sorted(coarse, key=lambda d: -coarse[d])[:3]
    for c in top:
        for k in np.arange(-2, 2.01, 0.25): ev(c + k)
    allv = {d: v[0] for d, v in cache.items()}
    bg_d = max(gr, key=lambda d: allv[d]); bc_d = max(allv, key=lambda d: allv[d])
    # exact check of the two winners
    out = {}
    for tag, d in (("grid", bg_d), ("cont", bc_d)):
        dens, t = cache[d]
        Bd = affinity.rotate(Polygon(B.vertices), d, origin=(0, 0))
        e_mrr, e_hull = exact(Polygon(A.vertices), Bd, t, areasum)
        out[tag] = dict(d=d, approx=dens, mrr=e_mrr, hull=e_hull)
    return out, len(cache)

def main():
    fams = dev_files()
    if len(sys.argv) > 1: fams = fams[:int(sys.argv[1])]
    res = {}; t00 = time.time()
    for f in fams:
        fid, data, L, W, pieces = load(f); t0 = time.time()
        ts = sorted([p for p in pieces.values() if not p.radius], key=lambda p: -p.area)[:3]
        if len(ts) < 3: ts = ts + ts[-1:] * (3 - len(ts))
        ang = [pol.discrete_angles_for_polygon(p.vertices) for p in ts]
        prs = {}
        for i, j in [(0,0),(1,1),(2,2),(0,1),(0,2),(1,2)]:
            A, B = ts[i], ts[j]
            As = Polygon(A.vertices).simplify(TOL)
            a_pts = np.array(As.exterior.coords[:-1], float)
            a_int = [(int(round(x * S)), int(round(y * S))) for x, y in a_pts]
            hA = support(np.array(A.vertices, float))
            grid_rel = [(a - b) % 360 for a in ang[i] for b in ang[j]]
            # B angle b' and A angle a': relative = a'-b'?  B rotated by d relative to A: d = b' - a'
            grid_rel = [(-x) % 360 for x in grid_rel]
            r, n = pair_eval(A, B, a_pts, a_int, hA, grid_rel, A.area + B.area)
            r['gain_pp_mrr'] = 100 * (r['cont']['mrr'] - r['grid']['mrr']); r['gain_pp_approx'] = 100 * (r['cont']['approx'] - r['grid']['approx'])
            r['n_angles'] = n; r['area_A'] = A.area; r['area_B'] = B.area
            prs[f"{i+1}{j+1}"] = r
        res[fid] = prs
        print(fid, round(time.time() - t0, 1), "s", max(v['gain_pp_approx'] for v in prs.values()), flush=True)
        json.dump(res, open(os.path.join(OUT, "G1.json"), "w"), indent=1)
    print("total", time.time() - t00)
main()
