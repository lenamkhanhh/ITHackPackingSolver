//! Staggered-row lattices of ONE piece type (Stage 1; owner: lattice task).
//!
//! CONTRACT (keep these names and signatures; add helpers freely; see `CONTRACTS.md`):
//!
//! * Rows run along +x with row vector `u = (dx, 0)`.
//! * `P1`  : copy (row r, col k) = angle `angle_deg`, pos `k*u + r*v`. density = area / |u x v|.
//! * `P2`  : rows come in pairs. Row 2m   = angle `angle_deg`,       pos `k*u + m*v`;
//!           row 2m+1 = angle `angle_deg + 180`, pos `t + k*u + m*v`. density = 2 area / |u x v|.
//! * `Hex` : circles, centre distance 2r + GAP, u = (2r+GAP, 0), v = (u.x / 2, u.x * sqrt(3) / 2).
//! * Every pair of copies of a returned lattice is at least `geom::GAP` apart (exact f64, tested on a
//!   3 x 3 patch at least), and the angle set respects the mode: Z any angle; B {0, 180} (+-tilt);
//!   S {0} (+-tilt) and no P2 in S.
//! * Periods come from exact sweeps (`geom::last_exit`, `geom::first_contact`), never from a raster.
//!
//! IMPLEMENTATION NOTES
//!
//! * dx = `last_exit(A, A, +x)`: the smallest period beyond which every shift keeps copies >= GAP apart.
//! * Row stagger: for a row shifted by `s` (mod dx) the rise needed is
//!   `dy(s) = max_k last_exit(A + (s + k dx, 0), A, +y)`; each term is a function of the x offset only,
//!   so the sweep is tabulated once on an offset grid and `dy(s)` is a max over table entries.
//!   The minimum is then polished with a golden-section search on the exact function.
//! * P2 splits into two independent 1-D problems: the 180-degree row B over the A row (`t = (s1, dy1)`)
//!   and the next A row over the B row (`(s2, dy2)`), so `v = t + (s2, dy2)`.
//! * Mode B returns P1 at angle 0 only (the lattice at 180 is the same point set rotated, equal density).
//! * Every returned lattice is re-verified on a patch with exact `shape_dist`; a failing lattice has its
//!   row rise raised (and finally replaced by the always-valid bounding-box stacking).

use crate::geom::*;
use crate::instance::Mode;
use std::time::{Duration, Instant};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LatticeKind {
    P1,
    P2,
    Hex,
}

#[derive(Clone, Debug)]
pub struct Lattice {
    pub kind: LatticeKind,
    pub angle_deg: f64,
    /// Row vector, always (dx, 0).
    pub u: V2,
    /// Offset between consecutive rows (P1/Hex) or consecutive row pairs (P2).
    pub v: V2,
    /// P2 only: offset of the 180-degree row from its base row (zero otherwise).
    pub t: V2,
    /// Covered fraction of the plane.
    pub density: f64,
    /// Box of one copy at `angle_deg` with pose translation (0, 0).
    pub copy_aabb: Aabb,
}

#[derive(Clone, Debug)]
pub struct LatticeOpts {
    /// Z: coarse angle step over [0, 180) (P1 and P2 are 180-periodic in angle for density).
    pub coarse_step_deg: f64,
    /// Z: final refinement step around the best coarse angles.
    pub fine_step_deg: f64,
    /// How many lattices to return (best first).
    pub max_results: usize,
    /// Soft time limit for one call.
    pub time_limit_ms: u64,
}

impl Default for LatticeOpts {
    fn default() -> Self {
        LatticeOpts { coarse_step_deg: 3.0, fine_step_deg: 0.25, max_results: 8, time_limit_ms: 2000 }
    }
}

impl Lattice {
    /// Pose (angle_deg, translation) of copy (row, col) of the infinite lattice.
    pub fn pose(&self, row: i64, col: i64) -> (f64, V2) {
        let base = self.u * col as f64;
        match self.kind {
            LatticeKind::P1 | LatticeKind::Hex => (self.angle_deg, base + self.v * row as f64),
            LatticeKind::P2 => {
                let m = row.div_euclid(2);
                let p = base + self.v * m as f64;
                if row.rem_euclid(2) == 0 {
                    (self.angle_deg, p)
                } else {
                    (norm_deg(self.angle_deg + 180.0), p + self.t)
                }
            }
        }
    }

    /// World shape of copy (row, col) for the item's local shape.
    pub fn copy_shape(&self, local: &Shape, row: i64, col: i64) -> Shape {
        let (a, p) = self.pose(row, col);
        local.transformed(cos_sin_deg(a), p)
    }

    /// Row range used to verify a lattice (and in tests): P1/Hex -1..=2, P2 -2..=3.
    pub fn patch_rows(&self) -> std::ops::RangeInclusive<i64> {
        match self.kind {
            LatticeKind::P2 => -2..=3,
            _ => -1..=2,
        }
    }
}

/// Smallest distance between any two copies of the patch `rows` x `cols` (cap 10 mm: larger values
/// are reported as some value >= 10). Exact `shape_dist`.
pub fn patch_min_dist(
    lat: &Lattice,
    local: &Shape,
    rows: std::ops::RangeInclusive<i64>,
    cols: std::ops::RangeInclusive<i64>,
) -> f64 {
    let mut copies: Vec<Shape> = Vec::new();
    for r in rows {
        for c in cols.clone() {
            copies.push(lat.copy_shape(local, r, c));
        }
    }
    let mut best = 10.0f64;
    for i in 0..copies.len() {
        for j in (i + 1)..copies.len() {
            if copies[i].aabb().dist(&copies[j].aabb()) >= best {
                continue;
            }
            let d = shape_dist(&copies[i], &copies[j], best);
            if d < best {
                best = d;
            }
        }
    }
    best
}

/// True when every pair of the standard patch is at least GAP_VALID apart.
pub fn verify_lattice(lat: &Lattice, local: &Shape) -> bool {
    patch_min_dist(lat, local, lat.patch_rows(), -2..=2) >= GAP_VALID
}

// ------------------------------------------------------------------------------------------------
// Row stacking: dy(s) from exact sweeps
// ------------------------------------------------------------------------------------------------

/// Rise needed when a row of `mov` copies (period dx, shifted by s) sits above a row of `fix` copies.
struct Stack<'a> {
    mov: &'a Polygon,
    fix: &'a Shape,
    scratch: Shape,
    dx: f64,
    /// x offsets of `mov` relative to `fix` for which the boxes are within GAP in x.
    e_lo: f64,
    e_hi: f64,
    t_hi: f64,
}

const UP: V2 = V2 { x: 0.0, y: 1.0 };

impl<'a> Stack<'a> {
    fn new(mov: &'a Polygon, fix: &'a Shape, dx: f64) -> Stack<'a> {
        let fb = fix.aabb();
        let mb = mov.aabb;
        Stack {
            mov,
            fix,
            scratch: Shape::Poly(mov.clone()),
            dx,
            e_lo: fb.x0 - mb.x1 - GAP,
            e_hi: fb.x1 - mb.x0 + GAP,
            t_hi: fb.y1 - mb.y0 + GAP + 1.0,
        }
    }

    /// Last contact height of `mov` shifted by x against `fix` (NEG_INFINITY when it never touches).
    fn f(&mut self, x: f64) -> f64 {
        if let Shape::Poly(p) = &mut self.scratch {
            for (q, o) in p.pts.iter_mut().zip(self.mov.pts.iter()) {
                q.x = o.x + x;
                q.y = o.y;
            }
            p.aabb = self.mov.aabb.translate(V2::new(x, 0.0));
        }
        last_exit(&self.scratch, self.fix, UP, 0.0, self.t_hi)
    }

    /// Exact rise for stagger s: max over the row copies that can touch.
    fn dy(&mut self, s: f64) -> f64 {
        let k0 = ((self.e_lo - s) / self.dx).ceil() as i64;
        let k1 = ((self.e_hi - s) / self.dx).floor() as i64;
        let mut m = f64::NEG_INFINITY;
        for k in k0..=k1 {
            let v = self.f(s + k as f64 * self.dx);
            if v > m {
                m = v;
            }
        }
        m
    }

    /// dy at the n staggers s_i = i dx / n (None entries: no valid rise).
    fn grid(&mut self, n: usize) -> Vec<f64> {
        let h = self.dx / n as f64;
        let j_lo = (self.e_lo / h).ceil() as i64;
        let j_hi = (self.e_hi / h).floor() as i64;
        let fv: Vec<f64> = (j_lo..=j_hi).map(|j| self.f(j as f64 * h)).collect();
        let ni = n as i64;
        (0..ni)
            .map(|i| {
                let k0 = (j_lo - i + ni - 1).div_euclid(ni);
                let k1 = (j_hi - i).div_euclid(ni);
                let mut m = f64::NEG_INFINITY;
                for k in k0..=k1 {
                    let v = fv[(i + k * ni - j_lo) as usize];
                    if v > m {
                        m = v;
                    }
                }
                m
            })
            .collect()
    }

    /// Best (s, dy): minimum rise over the stagger. `n` grid samples; `polish` adds a golden search.
    fn best(&mut self, n: usize, polish: bool) -> Option<(f64, f64)> {
        let g = self.grid(n);
        let h = self.dx / n as f64;
        let mut bi = usize::MAX;
        let mut bv = f64::INFINITY;
        for (i, &v) in g.iter().enumerate() {
            if v.is_finite() && v > 1e-9 && v < bv {
                bv = v;
                bi = i;
            }
        }
        if bi == usize::MAX {
            return None;
        }
        let mut best = (bi as f64 * h, bv);
        if polish {
            let cost = |st: &mut Stack, s: f64| -> f64 {
                let v = st.dy(s);
                if v.is_finite() && v > 1e-9 {
                    v
                } else {
                    f64::INFINITY
                }
            };
            let gr = 0.618_033_988_749_894_9;
            let (mut a, mut b) = (best.0 - h, best.0 + h);
            let mut c = b - gr * (b - a);
            let mut d = a + gr * (b - a);
            let mut fc = cost(self, c);
            let mut fd = cost(self, d);
            for _ in 0..14 {
                if fc < best.1 {
                    best = (c, fc);
                }
                if fd < best.1 {
                    best = (d, fd);
                }
                if fc <= fd {
                    b = d;
                    d = c;
                    fd = fc;
                    c = b - gr * (b - a);
                    fc = cost(self, c);
                } else {
                    a = c;
                    c = d;
                    fc = fd;
                    d = a + gr * (b - a);
                    fd = cost(self, d);
                }
            }
        }
        Some(best)
    }
}

/// Period of a row of identical copies of `a`.
fn row_period(a: &Shape) -> Option<f64> {
    let dx = last_exit(a, a, V2::new(1.0, 0.0), 0.0, a.aabb().width() + GAP + 1.0);
    if dx.is_finite() && dx > 1e-6 {
        Some(dx)
    } else {
        None
    }
}

/// One evaluated lattice candidate (before verification).
#[derive(Clone, Debug)]
struct Cand {
    kind: LatticeKind,
    angle: f64,
    dx: f64,
    v: V2,
    t: V2,
    density: f64,
}

fn eval_p1(local: &Polygon, area: f64, theta: f64, n: usize, polish: bool) -> Option<Cand> {
    let a = local.rotated_deg(theta);
    let sa = Shape::Poly(a.clone());
    let dx = row_period(&sa)?;
    let (s, dy) = Stack::new(&a, &sa, dx).best(n, polish)?;
    Some(Cand { kind: LatticeKind::P1, angle: theta, dx, v: V2::new(s, dy), t: V2::default(), density: area / (dx * dy) })
}

fn eval_p2(local: &Polygon, area: f64, theta: f64, n: usize, polish: bool) -> Option<Cand> {
    let a = local.rotated_deg(theta);
    let b = local.rotated_deg(theta + 180.0);
    let sa = Shape::Poly(a.clone());
    let sb = Shape::Poly(b.clone());
    let dx = row_period(&sa)?;
    let (s1, dy1) = Stack::new(&b, &sa, dx).best(n, polish)?;
    let (s2, dy2) = Stack::new(&a, &sb, dx).best(n, polish)?;
    let vy = dy1 + dy2;
    Some(Cand {
        kind: LatticeKind::P2,
        angle: theta,
        dx,
        v: V2::new(s1 + s2, vy),
        t: V2::new(s1, dy1),
        density: 2.0 * area / (dx * vy),
    })
}

fn eval(kind: LatticeKind, local: &Polygon, area: f64, theta: f64, n: usize, polish: bool) -> Option<Cand> {
    match kind {
        LatticeKind::P2 => eval_p2(local, area, theta, n, polish),
        _ => eval_p1(local, area, theta, n, polish),
    }
}

/// Lattice from a candidate with the rise multiplied by `scale` (1.0 = as computed).
fn make_lattice(c: &Cand, area: f64, copy_aabb: Aabb, scale: f64) -> Lattice {
    let v = V2::new(c.v.x, c.v.y * scale);
    let t = V2::new(c.t.x, c.t.y * scale);
    let density = match c.kind {
        LatticeKind::P2 => 2.0 * area / (c.dx * v.y),
        _ => area / (c.dx * v.y),
    };
    Lattice { kind: c.kind, angle_deg: c.angle, u: V2::new(c.dx, 0.0), v, t, density, copy_aabb }
}

/// Always-valid stacking: rows separated by their bounding boxes (stagger 0).
fn aabb_lattice(c: &Cand, local: &Polygon, area: f64) -> Lattice {
    let a = local.rotated_deg(c.angle).aabb;
    let b = local.rotated_deg(c.angle + 180.0).aabb;
    let fallback = match c.kind {
        LatticeKind::P2 => {
            let ty = a.y1 - b.y0 + GAP;
            Cand { v: V2::new(0.0, ty + b.y1 - a.y0 + GAP), t: V2::new(0.0, ty), ..c.clone() }
        }
        _ => Cand { v: V2::new(0.0, a.height() + GAP), ..c.clone() },
    };
    make_lattice(&fallback, area, a, 1.0)
}

/// Verified lattice for a candidate: as computed, else with a larger rise, else bounding-box stacking.
fn build_verified(c: &Cand, local: &Polygon, shape: &Shape, area: f64) -> Lattice {
    let aabb = local.rotated_deg(c.angle).aabb;
    for scale in [1.0, 1.03, 1.06, 1.12, 1.25, 1.5] {
        let lat = make_lattice(c, area, aabb, scale);
        if verify_lattice(&lat, shape) {
            return lat;
        }
    }
    aabb_lattice(c, local, area)
}

// ------------------------------------------------------------------------------------------------
// Angle search
// ------------------------------------------------------------------------------------------------

const N_COARSE: usize = 20;
const N_MID: usize = 32;
const N_FINE: usize = 48;

/// Angles in [0, 180) that put one of the longest edges parallel to x or y, plus 0 and 90.
fn edge_angles(local: &Polygon) -> Vec<f64> {
    let n = local.len();
    let mut edges: Vec<(f64, f64)> = (0..n)
        .map(|i| {
            let (p, q) = local.edge(i);
            let d = q - p;
            (d.norm(), d.y.atan2(d.x).to_degrees())
        })
        .collect();
    edges.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
    let mut out = vec![0.0, 90.0];
    for &(_, phi) in edges.iter().take(4) {
        out.push((-phi).rem_euclid(180.0));
        out.push((90.0 - phi).rem_euclid(180.0));
    }
    out.iter_mut().for_each(|a| *a = (*a * 1e6).round() / 1e6);
    out.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    out.dedup_by(|a, b| (*a - *b).abs() < 0.01);
    out
}

fn ang_dist180(a: f64, b: f64) -> f64 {
    let d = (a - b).rem_euclid(180.0);
    d.min(180.0 - d)
}

/// The best `k` candidates by density that are at least `sep` degrees apart (mod 180).
fn top_distinct(c: &[Cand], k: usize, sep: f64) -> Vec<Cand> {
    let mut v: Vec<&Cand> = c.iter().collect();
    v.sort_by(|a, b| b.density.partial_cmp(&a.density).unwrap_or(std::cmp::Ordering::Equal));
    let mut out: Vec<Cand> = Vec::new();
    for x in v {
        if out.len() >= k {
            break;
        }
        if out.iter().all(|o| ang_dist180(o.angle, x.angle) >= sep) {
            out.push(x.clone());
        }
    }
    out
}

/// Z search for one kind: coarse sweep, refinement at the mid and fine steps, edge-aligned angles.
fn search_z(kind: LatticeKind, local: &Polygon, area: f64, opts: &LatticeOpts, t0: Instant, limit: Duration) -> Vec<Cand> {
    let coarse = opts.coarse_step_deg.max(0.05);
    let fine = opts.fine_step_deg.clamp(0.01, coarse);
    let mid = (2.0 * fine).min(coarse);
    let mut seen: Vec<f64> = Vec::new();
    let is_new = |a: f64, seen: &mut Vec<f64>| -> bool {
        let a = a.rem_euclid(180.0);
        if seen.iter().any(|&s| ang_dist180(s, a) < 1e-4) {
            false
        } else {
            seen.push(a);
            true
        }
    };
    // coarse sweep (low sample count)
    let mut coarse_c: Vec<Cand> = Vec::new();
    let n_coarse = (180.0 / coarse).ceil() as usize;
    for i in 0..n_coarse {
        let a = i as f64 * coarse;
        if a >= 180.0 {
            break;
        }
        if let Some(c) = eval(kind, local, area, a, N_COARSE, false) {
            coarse_c.push(c);
        }
    }
    // edge-aligned angles at mid quality (they join the seed pool)
    let mut edge_c: Vec<Cand> = Vec::new();
    for a in edge_angles(local) {
        if is_new(a, &mut seen) {
            if let Some(c) = eval(kind, local, area, a, N_MID, false) {
                edge_c.push(c);
            }
        }
    }
    let mut fine_c: Vec<Cand> = Vec::new();
    // mid refinement around the best coarse angles (and the best edge angles)
    let mut seeds = top_distinct(&coarse_c, 3, 1.0);
    seeds.extend(top_distinct(&edge_c, 1, 1.0));
    let mut mid_c: Vec<Cand> = Vec::new();
    if mid < coarse {
        // the seed beats its coarse neighbours, so its peak lies within about one step of it
        let m = ((coarse / mid).ceil() as i64 / 2).max(1);
        for s in &seeds {
            for j in -m..=m {
                let a = (s.angle + j as f64 * mid).rem_euclid(180.0);
                if is_new(a, &mut seen) {
                    if let Some(c) = eval(kind, local, area, a, N_MID, false) {
                        mid_c.push(c);
                    }
                }
            }
        }
    }
    // fine refinement around the best mid angles
    let mut pool: Vec<Cand> = mid_c.clone();
    pool.extend(coarse_c.iter().cloned());
    pool.extend(edge_c.iter().cloned());
    let mut seeds2 = top_distinct(&pool, 3, 1.0);
    // edge-aligned angles are sharp peaks: the best two always get the fine pass
    for e in top_distinct(&edge_c, 2, 1.0) {
        if seeds2.iter().all(|s| ang_dist180(s.angle, e.angle) >= 1.0) {
            seeds2.push(e);
        }
    }
    if fine < mid {
        let m = (mid / fine).ceil() as i64;
        for (si, s) in seeds2.iter().enumerate() {
            if si > 0 && t0.elapsed() > limit {
                break;
            }
            for j in -m..=m {
                let a = (s.angle + j as f64 * fine).rem_euclid(180.0);
                if is_new(a, &mut seen) {
                    if let Some(c) = eval(kind, local, area, a, N_FINE, true) {
                        fine_c.push(c);
                    }
                }
            }
        }
    }
    // the seeds themselves at fine quality (they were only sampled coarsely)
    for s in &seeds2 {
        if fine_c.iter().all(|c| ang_dist180(c.angle, s.angle) > 1e-4) {
            if let Some(c) = eval(kind, local, area, s.angle, N_FINE, true) {
                fine_c.push(c);
            }
        }
    }
    fine_c
}

/// B / S search: the base angle 0 (+- tilt grid), fine quality only.
fn search_locked(kind: LatticeKind, local: &Polygon, area: f64, mode: Mode, tilt: f64) -> Vec<Cand> {
    let mut angles = vec![0.0];
    if tilt > 0.0 {
        for i in -4..=4 {
            if i != 0 {
                angles.push(tilt * i as f64 / 4.0);
            }
        }
    }
    let mut out = Vec::new();
    for a in angles {
        let ok = mode.allows(a, tilt) && (kind != LatticeKind::P2 || mode.allows(a + 180.0, tilt));
        if !ok {
            continue;
        }
        if let Some(c) = eval(kind, local, area, a, N_FINE, true) {
            out.push(c);
        }
    }
    out
}

/// Best lattices of `local` (the item's local polygon, input coordinates) under `mode`/`tilt`, best
/// density first. Returns at least the best legal P1 and, when legal (Z, B), the best P2.
pub fn best_lattices(local: &Polygon, mode: Mode, tilt: f64, opts: &LatticeOpts) -> Vec<Lattice> {
    let t0 = Instant::now();
    let limit = Duration::from_millis(opts.time_limit_ms);
    let area = local.area();
    let shape = Shape::Poly(local.clone());
    let tilt = tilt.max(0.0);
    let mut kinds = vec![LatticeKind::P1];
    if mode.allows_180() {
        kinds.push(LatticeKind::P2);
    }
    let per_kind = (opts.max_results / kinds.len()).max(1);
    let mut out: Vec<Lattice> = Vec::new();
    for kind in kinds {
        let cands = match mode {
            Mode::Z => search_z(kind, local, area, opts, t0, limit),
            _ => search_locked(kind, local, area, mode, tilt),
        };
        let sep = if mode == Mode::Z { 1.0 } else { 0.0 };
        let mut n_kind = 0;
        for c in top_distinct(&cands, per_kind, sep) {
            out.push(build_verified(&c, local, &shape, area));
            n_kind += 1;
        }
        if n_kind == 0 {
            // never expected (every polygon has a bounding-box stacking); keep the contract anyway
            let a = local.rotated_deg(0.0).aabb;
            let c = Cand { kind, angle: 0.0, dx: a.width() + GAP, v: V2::default(), t: V2::default(), density: 0.0 };
            out.push(aabb_lattice(&c, local, area));
        }
    }
    out.sort_by(|a, b| b.density.partial_cmp(&a.density).unwrap_or(std::cmp::Ordering::Equal));
    out
}

/// Hexagonal lattice for circles of radius `r`.
pub fn hex_lattice(r: f64) -> Lattice {
    let dx = 2.0 * r + GAP;
    let v = V2::new(dx / 2.0, dx * 3f64.sqrt() / 2.0);
    let c = Circle { c: V2::new(0.0, 0.0), r };
    Lattice {
        kind: LatticeKind::Hex,
        angle_deg: 0.0,
        u: V2::new(dx, 0.0),
        v,
        t: V2::default(),
        density: c.area() / (dx * v.y),
        copy_aabb: c.aabb(),
    }
}

/// A horizontal band of `rows` lattice rows that fits in the strip height.
#[derive(Clone, Debug)]
pub struct Band {
    pub rows: u32,
    /// Height from the lowest to the highest point of all copies in the band.
    pub height: f64,
    /// Copies per unit length along x (rows / dx for P1).
    pub copies_per_mm: f64,
    /// Area covered / (height x length) inside the band, long-run.
    pub density_in_band: f64,
}

/// y extent (min, max) of the copies of lattice rows 0..rows (any column: the y of a row is the same).
fn rows_y_extent(lat: &Lattice, local: &Shape, rows: u32) -> (f64, f64) {
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    for r in 0..rows as i64 {
        let b = lat.copy_shape(local, r, 0).aabb();
        lo = lo.min(b.y0);
        hi = hi.max(b.y1);
    }
    (lo, hi)
}

/// Every row count r = 1, 2, ... whose band height fits in `w`. A band starts with row 0 (for P2 the
/// base-angle row), so an odd P2 band ends on a base-angle row.
pub fn bands(lat: &Lattice, local: &Shape, w: f64) -> Vec<Band> {
    let area = local.area();
    let mut out = Vec::new();
    let mut r = 1u32;
    loop {
        let (lo, hi) = rows_y_extent(lat, local, r);
        let height = hi - lo;
        if height > w + 1e-9 || r > 100_000 {
            break;
        }
        out.push(Band {
            rows: r,
            height,
            copies_per_mm: r as f64 / lat.u.x,
            density_in_band: if height > 0.0 { r as f64 * area / (lat.u.x * height) } else { 0.0 },
        });
        r += 1;
    }
    out
}

/// Poses of a finite block of `rows` x `cols` copies whose overall box has its minimum corner at
/// (x0, y0). All copies are pairwise at least GAP apart. For staggered rows the stagger is wrapped
/// modulo dx so the block stays compact. Order: row-major (row 0 first, then col 0..cols).
pub fn block_poses(lat: &Lattice, local: &Shape, rows: u32, cols: u32, x0: f64, y0: f64) -> Vec<(f64, V2)> {
    block_poses_opt(lat, local, rows, cols, x0, y0, false)
}

/// Per-row wrap (multiple of dx) that puts the min x of every row's first copy into the smallest
/// possible window `[phi, phi + dx)`: the straightest left edge the lattice allows.
fn aligned_wraps(lat: &Lattice, local: &Shape, rows: u32) -> Vec<f64> {
    let dx = lat.u.x;
    let mx: Vec<f64> = (0..rows as i64)
        .map(|r| {
            let (a, p) = lat.pose(r, 0);
            local.transformed(cos_sin_deg(a), p).aabb().x0
        })
        .collect();
    let mut ph: Vec<f64> = mx.iter().map(|m| m.rem_euclid(dx)).collect();
    ph.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    // start of the smallest circular arc containing every phase = the phase after the largest gap
    let mut best_gap = ph[0] + dx - ph[ph.len() - 1];
    let mut phi = ph[0];
    for k in 1..ph.len() {
        let g = ph[k] - ph[k - 1];
        if g > best_gap {
            best_gap = g;
            phi = ph[k];
        }
    }
    mx.iter()
        .map(|&m| {
            let k = ((phi - m) / dx - 1e-9).ceil();
            k * dx
        })
        .collect()
}

/// [`block_poses`] with an optional per-row wrap by the real shape (`aligned`): see [`aligned_wraps`].
pub fn block_poses_opt(lat: &Lattice, local: &Shape, rows: u32, cols: u32, x0: f64, y0: f64, aligned: bool) -> Vec<(f64, V2)> {
    let dx = lat.u.x;
    let mut poses: Vec<(f64, V2)> = Vec::with_capacity((rows * cols) as usize);
    let mut bb = Aabb::EMPTY;
    let wraps = if aligned && rows > 0 { Some(aligned_wraps(lat, local, rows)) } else { None };
    for r in 0..rows as i64 {
        // wrapping a row by a multiple of dx maps the lattice row onto itself
        let (_, p0) = lat.pose(r, 0);
        let wrap = match &wraps {
            Some(w) => w[r as usize],
            None => p0.x.rem_euclid(dx) - p0.x,
        };
        for c in 0..cols as i64 {
            let (a, p) = lat.pose(r, c);
            let p = V2::new(p.x + wrap, p.y);
            bb = bb.union(&local.transformed(cos_sin_deg(a), p).aabb());
            poses.push((a, p));
        }
    }
    let shift = V2::new(x0 - bb.x0, y0 - bb.y0);
    for (_, p) in poses.iter_mut() {
        *p = *p + shift;
    }
    poses
}

// ------------------------------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;
    use crate::layout::{Layout, Placed};

    fn rect_poly(w: f64, h: f64) -> Polygon {
        Polygon::from_xy(&[[0.0, 0.0], [w, 0.0], [w, h], [0.0, h]])
    }
    fn best_of(v: &[Lattice], kind: LatticeKind) -> &Lattice {
        v.iter().filter(|l| l.kind == kind).max_by(|a, b| a.density.partial_cmp(&b.density).unwrap()).unwrap()
    }
    fn dev_pieces(file: &str) -> Vec<crate::instance::Item> {
        let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(file);
        crate::instance::Instance::from_file(&p, None, 0.0).unwrap().items
    }

    #[test]
    fn rectangle_p1_density_is_exact() {
        let (w, h) = (40.0, 25.0);
        let poly = rect_poly(w, h);
        let want = w * h / ((w + GAP) * (h + GAP));
        let shape = Shape::Poly(poly.clone());
        for mode in [Mode::S, Mode::B, Mode::Z] {
            let lats = best_lattices(&poly, mode, 0.0, &LatticeOpts::default());
            let p1 = best_of(&lats, LatticeKind::P1);
            if mode == Mode::Z {
                // a slightly tilted rectangle row can beat the axis-aligned value; never worse
                assert!(p1.density >= want - 1e-6 && p1.density < want * 1.01, "Z: {} vs {want}", p1.density);
            } else {
                assert!((p1.density - want).abs() < 1e-6, "{mode:?}: {} vs {want}", p1.density);
                assert!((p1.u.x - (w + GAP)).abs() < 1e-9);
            }
            assert!(verify_lattice(p1, &shape));
        }
    }

    #[test]
    fn right_triangle_p2_is_close_to_its_rectangle() {
        let (a, b) = (60.0, 40.0);
        let tri = Polygon::from_xy(&[[0.0, 0.0], [a, 0.0], [0.0, b]]);
        let shape = Shape::Poly(tri.clone());
        let lats = best_lattices(&tri, Mode::B, 0.0, &LatticeOpts::default());
        let p2 = best_of(&lats, LatticeKind::P2);
        let p1 = best_of(&lats, LatticeKind::P1);
        let rect = a * b / ((a + GAP) * (b + GAP));
        assert!(p2.density > 0.97 * rect, "P2 {} vs rectangle {rect}", p2.density);
        assert!(p2.density > p1.density);
        assert!(p2.density < 1.0 && verify_lattice(p2, &shape));
        // Z can only do at least as well
        let z = best_lattices(&tri, Mode::Z, 0.0, &LatticeOpts::default());
        assert!(best_of(&z, LatticeKind::P2).density >= p2.density - 1e-9);
    }

    #[test]
    fn hex_density_formula() {
        let r = 12.5;
        let h = hex_lattice(r);
        let d = 2.0 * r + GAP;
        let want = std::f64::consts::PI * r * r / (d * d * 3f64.sqrt() / 2.0);
        assert!((h.density - want).abs() < 1e-12);
        let circ = Shape::Circle(Circle { c: V2::new(0.0, 0.0), r });
        let md = patch_min_dist(&h, &circ, -2..=2, -2..=2);
        assert!((md - GAP).abs() < 1e-9, "min dist {md}");
        let (a, p) = h.pose(3, -1);
        assert_eq!(a, 0.0);
        assert!((p.x - (-d + 1.5 * d)).abs() < 1e-9 && (p.y - 3.0 * d * 3f64.sqrt() / 2.0).abs() < 1e-9);
    }

    #[test]
    fn mode_s_is_p1_at_zero_only() {
        let tri = Polygon::from_xy(&[[0.0, 0.0], [30.0, 0.0], [0.0, 20.0]]);
        let lats = best_lattices(&tri, Mode::S, 0.0, &LatticeOpts::default());
        assert!(!lats.is_empty());
        assert!(lats.iter().all(|l| l.kind == LatticeKind::P1 && l.angle_deg == 0.0));
        let tilted = best_lattices(&tri, Mode::S, 2.0, &LatticeOpts::default());
        assert!(tilted.iter().all(|l| l.kind == LatticeKind::P1 && Mode::S.allows(l.angle_deg, 2.0)));
        assert!(tilted.iter().any(|l| l.angle_deg != 0.0) || tilted.len() == 1);
    }

    #[test]
    fn mode_b_angles_are_grain_angles() {
        let tri = Polygon::from_xy(&[[0.0, 0.0], [30.0, 0.0], [5.0, 20.0]]);
        let shape = Shape::Poly(tri.clone());
        for tilt in [0.0, 3.0] {
            let lats = best_lattices(&tri, Mode::B, tilt, &LatticeOpts::default());
            assert!(lats.iter().any(|l| l.kind == LatticeKind::P2));
            for l in &lats {
                assert!(Mode::B.allows(l.angle_deg, tilt), "angle {}", l.angle_deg);
                if l.kind == LatticeKind::P2 {
                    assert!(Mode::B.allows(l.angle_deg + 180.0, tilt));
                }
                if tilt == 0.0 {
                    assert!(l.angle_deg == 0.0 || l.angle_deg == 180.0);
                }
                assert!(verify_lattice(l, &shape));
            }
        }
    }

    #[test]
    fn real_piece_gives_verified_p1_and_p2() {
        let items = dev_pieces("set_000018.json");
        let mut types: Vec<_> = items.iter().filter(|i| !i.is_circle()).collect();
        types.sort_by(|a, b| b.area.partial_cmp(&a.area).unwrap());
        let it = types[0];
        let Shape::Poly(poly) = &it.shape else { panic!("polygon expected") };
        let lats = best_lattices(poly, Mode::Z, 0.0, &LatticeOpts::default());
        let p1 = best_of(&lats, LatticeKind::P1);
        let p2 = best_of(&lats, LatticeKind::P2);
        assert!(p1.density > 0.3 && p1.density < 1.0, "P1 {}", p1.density);
        assert!(p2.density > 0.3 && p2.density < 1.0, "P2 {}", p2.density);
        for l in &lats {
            assert!(verify_lattice(l, &it.shape), "{:?} at {} not verified", l.kind, l.angle_deg);
            let min = patch_min_dist(l, &it.shape, -3..=3, -3..=3);
            assert!(min >= GAP_VALID, "wide patch min {min}");
        }
        assert!(lats.windows(2).all(|w| w[0].density >= w[1].density));
    }

    #[test]
    fn blocks_pass_layout_self_check() {
        let tri = Polygon::from_xy(&[[0.0, 0.0], [30.0, 0.0], [5.0, 20.0]]);
        let shape = Shape::Poly(tri.clone());
        let mut lats = best_lattices(&tri, Mode::Z, 0.0, &LatticeOpts::default());
        lats.push(hex_lattice(7.0));
        for lat in &lats {
            let local = if lat.kind == LatticeKind::Hex { Shape::Circle(Circle { c: V2::default(), r: 7.0 }) } else { shape.clone() };
            let (rows, cols) = (5u32, 6u32);
            let (x0, y0) = (3.0, 4.0);
            let poses = block_poses(lat, &local, rows, cols, x0, y0);
            assert_eq!(poses.len(), (rows * cols) as usize);
            let mut lay = Layout::new(2000.0, 2000.0);
            let mut bb = Aabb::EMPTY;
            for (i, (a, p)) in poses.iter().enumerate() {
                let pl = Placed::new(0, i as u32, &local, *a, *p);
                bb = bb.union(&pl.shape.aabb());
                lay.add(pl);
            }
            let md = lay.self_check().unwrap_or_else(|e| panic!("{:?}: {e}", lat.kind));
            assert!(md >= GAP_VALID, "{:?} min dist {md}", lat.kind);
            assert!((bb.x0 - x0).abs() < 1e-9 && (bb.y0 - y0).abs() < 1e-9, "{:?} corner {:?}", lat.kind, bb);
            // stagger is wrapped: the block is at most one period wider than cols copies
            assert!(bb.width() <= cols as f64 * lat.u.x + lat.copy_aabb.width() + lat.u.x);
        }
    }

    #[test]
    fn bands_rows_and_heights() {
        let poly = rect_poly(30.0, 10.0);
        let shape = Shape::Poly(poly.clone());
        let lats = best_lattices(&poly, Mode::S, 0.0, &LatticeOpts::default());
        let p1 = &lats[0];
        let w = 100.0;
        let bs = bands(p1, &shape, w);
        assert!(!bs.is_empty());
        for (i, b) in bs.iter().enumerate() {
            assert_eq!(b.rows as usize, i + 1);
            let want = i as f64 * (10.0 + GAP) + 10.0;
            assert!((b.height - want).abs() < 1e-9, "height {} vs {want}", b.height);
            assert!(b.height <= w);
            assert!((b.density_in_band - (b.rows as f64 * 300.0) / ((30.0 + GAP) * b.height)).abs() < 1e-9);
            assert!((b.copies_per_mm - b.rows as f64 / (30.0 + GAP)).abs() < 1e-12);
        }
        let n = bs.len() as f64;
        assert!((n - 1.0) * (10.0 + GAP) + 10.0 <= w && n * (10.0 + GAP) + 10.0 > w);
    }

    #[test]
    #[ignore = "slow in debug: run with --release -- --ignored"]
    fn wide_patch_all_pieces_of_several_cases() {
        for file in ["set_000018.json", "set_000046.json", "set_000056.json"] {
            for it in dev_pieces(file) {
                let Shape::Poly(poly) = &it.shape else { continue };
                for (mode, tilt) in [(Mode::Z, 0.0), (Mode::B, 0.0), (Mode::B, 2.0), (Mode::S, 0.0)] {
                    let lats = best_lattices(poly, mode, tilt, &LatticeOpts::default());
                    assert!(lats.iter().any(|l| l.kind == LatticeKind::P1));
                    for l in &lats {
                        let min = patch_min_dist(l, &it.shape, -4..=4, -3..=3);
                        assert!(min >= GAP_VALID, "{file} {} {mode:?} {:?} min {min}", it.id, l.kind);
                        assert!(mode.allows(l.angle_deg, tilt));
                    }
                }
            }
        }
    }

    #[test]
    #[ignore = "timing: run with --release -- --ignored --nocapture"]
    fn timing_real_piece() {
        let items = dev_pieces("set_000018.json");
        let it = items.iter().filter(|i| !i.is_circle()).max_by(|a, b| a.area.partial_cmp(&b.area).unwrap()).unwrap();
        let Shape::Poly(poly) = &it.shape else { panic!() };
        let t = Instant::now();
        let lats = best_lattices(poly, Mode::Z, 0.0, &LatticeOpts::default());
        eprintln!("{} verts, {} lattices in {:?}", poly.len(), lats.len(), t.elapsed());
    }
}
