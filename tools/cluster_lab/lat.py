"""Raster NFP / lattice-packing lab for rigid clusters (gate for cross-size cluster bands). 0 deg only."""
import os, sys, json, time, itertools
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import numpy as np
from scipy.signal import fftconvolve
from scipy import ndimage as ndi

RES = 4.0


def raster(verts, res=RES, pad=0):
    v = np.array(verts, float)
    x0, y0 = v.min(0)
    w = int(np.ceil((v[:, 0].max() - x0) / res)) + 1 + pad
    h = int(np.ceil((v[:, 1].max() - y0) / res)) + 1 + pad
    import shapely
    from shapely.geometry import Polygon
    poly = Polygon(v)
    xs = x0 + (np.arange(w) + 0.5) * res
    ys = y0 + (np.arange(h) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    m = shapely.contains_xy(poly, X, Y).astype(np.uint8)   # [row=y, col=x], pixel centre sampling
    return m, (x0, y0)


def overlap_map(A, B):
    """ov[j,i] = overlap pixels when B is shifted by (dy=j-(hB-1), dx=i-(wB-1)) relative to A (B origin at A origin + shift)."""
    return fftconvolve(A.astype(np.float32), B[::-1, ::-1].astype(np.float32), mode='full')


def paste(A, B, dy, dx):
    """union mask of A at origin and B shifted by (dy,dx) (ints); returns mask and origin offset (oy,ox) of the union relative to A origin."""
    y0 = min(0, dy); x0 = min(0, dx)
    y1 = max(A.shape[0], dy + B.shape[0]); x1 = max(A.shape[1], dx + B.shape[1])
    U = np.zeros((y1 - y0, x1 - x0), np.uint8)
    U[-y0:-y0 + A.shape[0], -x0:-x0 + A.shape[1]] |= A
    U[dy - y0:dy - y0 + B.shape[0], dx - x0:dx - x0 + B.shape[1]] |= B
    return U


def trim(U):
    ys, xs = np.nonzero(U)
    return U[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def lattice_density(C, area_px, maxv=900, tol=0.5, rng=None, W_px=None):
    """Densest lattice packing of mask C in the plane (upper bound for a band). Returns (density, u, v) in pixels.
    Feasible shifts F = overlap < tol. Candidate basis vectors: boundary pixels of F (contact positions)."""
    ov = overlap_map(C, C)
    h, w = C.shape
    F = ov < tol                                # index [j,i] -> shift (dy=j-(h-1), dx=i-(w-1))
    dyg, dxg = np.mgrid[0:F.shape[0], 0:F.shape[1]]
    dyg = dyg - (h - 1); dxg = dxg - (w - 1)
    er = ndi.binary_erosion(F, border_value=0)
    bd = F & ~er
    sel = bd & ((dyg > 0) | ((dyg == 0) & (dxg > 0)))
    ys = dyg[sel]; xs = dxg[sel]
    if len(ys) == 0:
        return 0, None, None
    # keep short-ish vectors only: |u| below 1.3 x bbox diag
    n = len(ys)
    if n > maxv:
        idx = np.linspace(0, n - 1, maxv).astype(int)
        # prefer shorter vectors: sort by norm then thin
        order = np.argsort(ys.astype(float) ** 2 + xs.astype(float) ** 2)
        idx = order[np.linspace(0, n - 1, maxv).astype(int)]
        ys = ys[idx]; xs = xs[idx]
    U = np.stack([ys, xs], 1)                   # (dy,dx)
    # all pairs
    uy = U[:, 0][:, None]; ux = U[:, 1][:, None]
    vy = U[:, 0][None, :]; vx = U[:, 1][None, :]
    det = np.abs(ux * vy - uy * vx)
    ok = det > 0
    best = (np.inf, None, None)
    # check neighbour combos
    def feas(py, px):
        j = py + (h - 1); i = px + (w - 1)
        inb = (j >= 0) & (j < F.shape[0]) & (i >= 0) & (i < F.shape[1])
        res = np.ones(py.shape, bool)
        jj = np.clip(j, 0, F.shape[0] - 1); ii = np.clip(i, 0, F.shape[1] - 1)
        res = np.where(inb, F[jj, ii], True)
        return res
    combos = [(1, 1), (1, -1), (2, 1), (1, 2), (2, -1), (1, -2)]
    cand = ok & (det < (best[0] if np.isfinite(best[0]) else 1e18))
    # sort candidates by det ascending and check progressively
    ii, jj = np.nonzero(ok)
    dets = det[ii, jj]
    order = np.argsort(dets)
    chunk = 20000
    for s in range(0, len(order), chunk):
        o = order[s:s + chunk]
        a = ii[o]; b = jj[o]
        good = np.ones(len(o), bool)
        for (p, q) in combos:
            py = p * U[a, 0] + q * U[b, 0]; px = p * U[a, 1] + q * U[b, 1]
            good &= feas(py, px)
        if good.any():
            k = np.argmax(good)
            d = dets[o[k]]
            return area_px / d, tuple(U[a[k]]), tuple(U[b[k]])
    return 0, None, None


def piece_mask(verts):
    m, o = raster(verts)
    return m


if __name__ == '__main__':
    import time
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    doc = json.load(open(os.path.join(ROOT, 'finals_data', '9968.json')))
    P = {(p['size'], p['id']): p for p in doc['pieces']}
    for key in [('XL', 'BK'), ('XL', 'FRT'), ('S', 'BK'), ('L', 'FRT-DX')]:
        t = time.time()
        m = piece_mask(P[key]['vertices'])
        a = int(m.sum())
        d, u, v = lattice_density(m, a)
        print(key, m.shape, 'density %.4f' % d, u, v, '%.1fs' % (time.time() - t))


def strip_density(C, area_px, W_px, tol=0.5, maxu=1500):
    """Column lattice in a strip of height W_px: k copies stacked with step u=(uy,ux) (k fit in W), next column
    shifted by (0, vx) (n*v for n<=4 checked), vx minimal. density = k*area/(W*vx). F = raster overlap map."""
    h, w = C.shape
    F = overlap_map(C, C) < tol
    nJ, nI = F.shape
    er = ndi.binary_erosion(F, border_value=0)
    Jy, Ix = np.nonzero(F & ~er)
    dy = Jy - (h - 1); dx = Ix - (w - 1)
    m = dy > 0
    dy = dy[m]; dx = dx[m]
    if len(dy) > maxu:
        o = np.argsort(dy ** 2 + dx ** 2)
        sel = o[np.linspace(0, len(o) - 1, maxu).astype(int)]
        dy = dy[sel]; dx = dx[sel]
    best = (0.0, None)
    vxs = np.arange(1, 2 * w + 2)
    for uy, ux in zip(dy.tolist(), dx.tolist()):
        k = (W_px - h) // uy + 1
        if k < 1:
            continue
        ok = np.ones(len(vxs), bool)
        for n in (1, 2, 3, 4):
            for t in range(-(k - 1), k):
                if n == 1 and t == 0:
                    pass
                j = t * uy + (h - 1)
                ii = n * vxs + t * ux + (w - 1)
                inb = (ii >= 0) & (ii < nI) & (j >= 0) & (j < nJ)
                val = np.ones(len(vxs), bool)
                if inb.any():
                    val[inb] = F[j, ii[inb]]
                ok &= val
            if not ok.any():
                break
        if not ok.any():
            continue
        vx = vxs[np.argmax(ok)]
        dens = k * area_px / (W_px * vx)
        if dens > best[0]:
            best = (dens, (uy, ux, k, int(vx)))
    return best

def single_table(case='9968', ids=('BK', 'FRT')):
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    doc = json.load(open(os.path.join(ROOT, 'finals_data', case + '.json')))
    Wpx = int(doc['W'] // RES)
    for p in doc['pieces']:
        if p['id'] in ids:
            m = piece_mask(p['vertices'])
            a = int(m.sum())
            t = time.time()
            dl, u, v = lattice_density(m, a)
            ds, info = strip_density(m, a, Wpx)
            print(p['size'], p['id'], 'plane %.3f strip %.3f' % (dl, ds), info, '%.1fs' % (time.time() - t), flush=True)




from scipy.spatial import ConvexHull


def pair_candidates(mA, vA, mB, vB, K=12, min_sep=12, Wpx=None):
    """Contact offsets (dy,dx) of B relative to A (feasible, on the boundary of F), best by hull solidity of the union."""
    ov = overlap_map(mA, mB)
    hA, wA = mA.shape; hB, wB = mB.shape
    F = ov < 0.5
    er = ndi.binary_erosion(F, border_value=0)
    Jy, Ix = np.nonzero(F & ~er)
    dy = Jy - (hB - 1); dx = Ix - (wB - 1)
    # B must overlap A's bbox region (touching), skip far-away boundary of the map
    keep = (dy > -hB) & (dy < hA) & (dx > -wB) & (dx < wA)
    dy = dy[keep]; dx = dx[keep]
    pa = np.array(vA) / RES; pb = np.array(vB) / RES
    pa = pa - pa.min(0); pb = pb - pb.min(0)
    areaS = mA.sum() + mB.sum()
    sc = np.zeros(len(dy))
    for n in range(len(dy)):
        pts = np.vstack([pa, pb + [dx[n], dy[n]]])
        hull = ConvexHull(pts)
        H = pts[:, 1].max() - pts[:, 1].min()
        sc[n] = areaS / hull.volume if (Wpx is None or H + 4 <= Wpx) else 0
    order = np.argsort(-sc)
    out = []
    for o in order:
        if sc[o] <= 0:
            break
        if all((abs(dy[o] - a) + abs(dx[o] - b)) >= min_sep for a, b, _ in out):
            out.append((int(dy[o]), int(dx[o]), float(sc[o])))
        if len(out) >= K:
            break
    return out


def cluster_mask(mA, mB, dy, dx):
    return trim(paste(mA, mB, dy, dx))


def pair_table(case='9968', ids=('BK', 'BK4', 'FRT', 'FRT-DX'), K=10, out=None):
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    doc = json.load(open(os.path.join(ROOT, 'finals_data', case + '.json')))
    Wpx = int(doc['W'] // RES)
    P = [p for p in doc['pieces'] if p['id'] in ids]
    M = {(p['size'], p['id']): piece_mask(p['vertices']) for p in P}
    V = {(p['size'], p['id']): p['vertices'] for p in P}
    keys = sorted(M)
    res = []
    for i, ka in enumerate(keys):
        for kb in keys[i:]:
            t = time.time()
            cands = pair_candidates(M[ka], V[ka], M[kb], V[kb], K=K, Wpx=Wpx)
            best = (0, None)
            for dy, dx, sc in cands:
                C = cluster_mask(M[ka], M[kb], dy, dx)
                a = int(M[ka].sum() + M[kb].sum())
                d, info = strip_density(C, a, Wpx, maxu=500)
                if d > best[0]:
                    best = (d, (dy, dx, info))
            res.append(dict(a=ka, b=kb, dens=best[0], info=best[1]))
            print(ka, kb, '%.3f' % best[0], best[1], '%.1fs' % (time.time() - t), flush=True)
            if out:
                json.dump(res, open(out, 'w'), default=str)
    return res

