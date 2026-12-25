//! Exact f64 geometry for BOLT v3.
//!
//! Points, boxes, simple polygons and circles; exact distances; and exact translational sweeps: for a
//! shape moving along `t * d`, the parameter intervals where it comes within a gap of another shape.
//! The sweep is the primitive behind lattice periods (`last_exit`) and the exact snap (`first_contact`).
//!
//! Conventions: millimetres; sheet x along the roll (length L), y across (width W); polygons are simple
//! and counter-clockwise, exactly as given in the BTC input; a pose is (angle_deg, t) with
//! world = R(angle) * local + t, and cos/sin are exact at quarter turns so modes B/S stay exact.
//!
//! Sweep math: for a moving segment p0->p1 and a fixed segment q0->q1, the set of shifts x = -t d that
//! bring them within g is the convex set K = M (+) disk(g), where M is the parallelogram
//! {(p0-q0) + s(p1-p0) - u(q1-q0) : s, u in [0, 1]}. The line {-t d} meets K in one interval whose ends
//! lie on the 4 vertex circles or on the 4 edges of M shifted by +-g along their normals, so the interval
//! is the min/max over those (at most 12) intersections. Circles are segments of length 0 with g grown by
//! the radius. The union over element pairs is the set of t where the boundaries come within g; a shape
//! cannot enter another without its boundary passing within g first, so entry/exit times are exact.

use std::ops::{Add, Mul, Neg, Sub};

/// Gap at which pieces are put into contact. checker.py needs 1.0 mm, safety.margin_audit 1.0001 mm.
pub const GAP: f64 = 1.006;
/// Motion blocking threshold: a pair blocks a push only if it would come closer than this. It is a hair
/// below [`GAP`], so a piece resting at exactly GAP on another one can still slide along it.
pub const GAP_BLOCK: f64 = GAP - 2e-6;
/// Static validity threshold (`Layout::can_place`, final self-check).
pub const GAP_VALID: f64 = GAP - 1e-5;
/// Tolerance on sweep parameters (mm when the direction is a unit vector).
pub const EPS_T: f64 = 1e-9;

// ------------------------------------------------------------------------------------------------
// Vectors
// ------------------------------------------------------------------------------------------------

#[derive(Clone, Copy, Debug, PartialEq, Default)]
pub struct V2 {
    pub x: f64,
    pub y: f64,
}

impl V2 {
    #[inline]
    pub const fn new(x: f64, y: f64) -> V2 {
        V2 { x, y }
    }
    #[inline]
    pub fn dot(self, o: V2) -> f64 {
        self.x * o.x + self.y * o.y
    }
    #[inline]
    pub fn cross(self, o: V2) -> f64 {
        self.x * o.y - self.y * o.x
    }
    #[inline]
    pub fn norm2(self) -> f64 {
        self.x * self.x + self.y * self.y
    }
    #[inline]
    pub fn norm(self) -> f64 {
        self.norm2().sqrt()
    }
    /// Rotated by +90 degrees.
    #[inline]
    pub fn perp(self) -> V2 {
        V2::new(-self.y, self.x)
    }
    /// Rotated by (cos, sin).
    #[inline]
    pub fn rotate(self, cs: (f64, f64)) -> V2 {
        V2::new(self.x * cs.0 - self.y * cs.1, self.x * cs.1 + self.y * cs.0)
    }
}

impl Add for V2 {
    type Output = V2;
    #[inline]
    fn add(self, o: V2) -> V2 {
        V2::new(self.x + o.x, self.y + o.y)
    }
}
impl Sub for V2 {
    type Output = V2;
    #[inline]
    fn sub(self, o: V2) -> V2 {
        V2::new(self.x - o.x, self.y - o.y)
    }
}
impl Mul<f64> for V2 {
    type Output = V2;
    #[inline]
    fn mul(self, k: f64) -> V2 {
        V2::new(self.x * k, self.y * k)
    }
}
impl Neg for V2 {
    type Output = V2;
    #[inline]
    fn neg(self) -> V2 {
        V2::new(-self.x, -self.y)
    }
}

/// (cos, sin) of an angle in degrees; exact at multiples of 90 degrees.
pub fn cos_sin_deg(deg: f64) -> (f64, f64) {
    let r = deg.rem_euclid(360.0);
    let q = (r / 90.0).round();
    if (r - q * 90.0).abs() < 1e-12 {
        match (q as i64).rem_euclid(4) {
            0 => (1.0, 0.0),
            1 => (0.0, 1.0),
            2 => (-1.0, 0.0),
            _ => (0.0, -1.0),
        }
    } else {
        let t = r.to_radians();
        (t.cos(), t.sin())
    }
}

/// Angle in [0, 360).
pub fn norm_deg(deg: f64) -> f64 {
    let r = deg.rem_euclid(360.0);
    if r >= 360.0 {
        0.0
    } else {
        r
    }
}

// ------------------------------------------------------------------------------------------------
// Boxes
// ------------------------------------------------------------------------------------------------

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Aabb {
    pub x0: f64,
    pub y0: f64,
    pub x1: f64,
    pub y1: f64,
}

impl Aabb {
    pub const EMPTY: Aabb = Aabb {
        x0: f64::INFINITY,
        y0: f64::INFINITY,
        x1: f64::NEG_INFINITY,
        y1: f64::NEG_INFINITY,
    };

    pub fn of_points(pts: &[V2]) -> Aabb {
        let mut b = Aabb::EMPTY;
        for p in pts {
            b.add_point(*p);
        }
        b
    }
    #[inline]
    pub fn of_segment(a: V2, b: V2) -> Aabb {
        Aabb { x0: a.x.min(b.x), y0: a.y.min(b.y), x1: a.x.max(b.x), y1: a.y.max(b.y) }
    }
    #[inline]
    pub fn add_point(&mut self, p: V2) {
        self.x0 = self.x0.min(p.x);
        self.y0 = self.y0.min(p.y);
        self.x1 = self.x1.max(p.x);
        self.y1 = self.y1.max(p.y);
    }
    #[inline]
    pub fn width(&self) -> f64 {
        self.x1 - self.x0
    }
    #[inline]
    pub fn height(&self) -> f64 {
        self.y1 - self.y0
    }
    #[inline]
    pub fn expand(&self, d: f64) -> Aabb {
        Aabb { x0: self.x0 - d, y0: self.y0 - d, x1: self.x1 + d, y1: self.y1 + d }
    }
    #[inline]
    pub fn translate(&self, t: V2) -> Aabb {
        Aabb { x0: self.x0 + t.x, y0: self.y0 + t.y, x1: self.x1 + t.x, y1: self.y1 + t.y }
    }
    #[inline]
    pub fn union(&self, o: &Aabb) -> Aabb {
        Aabb { x0: self.x0.min(o.x0), y0: self.y0.min(o.y0), x1: self.x1.max(o.x1), y1: self.y1.max(o.y1) }
    }
    /// Closed-box overlap test.
    #[inline]
    pub fn overlaps(&self, o: &Aabb) -> bool {
        self.x0 <= o.x1 && o.x0 <= self.x1 && self.y0 <= o.y1 && o.y0 <= self.y1
    }
    /// Euclidean distance between the boxes (0 when they overlap).
    #[inline]
    pub fn dist(&self, o: &Aabb) -> f64 {
        let dx = (o.x0 - self.x1).max(self.x0 - o.x1).max(0.0);
        let dy = (o.y0 - self.y1).max(self.y0 - o.y1).max(0.0);
        (dx * dx + dy * dy).sqrt()
    }
    /// Box swept by translating `self` by t*d for t in [t0, t1].
    #[inline]
    pub fn swept(&self, d: V2, t0: f64, t1: f64) -> Aabb {
        self.translate(d * t0).union(&self.translate(d * t1))
    }
}

// ------------------------------------------------------------------------------------------------
// Polygons, circles, shapes
// ------------------------------------------------------------------------------------------------

#[derive(Clone, Debug)]
pub struct Polygon {
    pub pts: Vec<V2>,
    pub aabb: Aabb,
}

impl Polygon {
    pub fn new(pts: Vec<V2>) -> Polygon {
        let aabb = Aabb::of_points(&pts);
        Polygon { pts, aabb }
    }
    pub fn from_xy(xy: &[[f64; 2]]) -> Polygon {
        Polygon::new(xy.iter().map(|p| V2::new(p[0], p[1])).collect())
    }
    #[inline]
    pub fn len(&self) -> usize {
        self.pts.len()
    }
    #[inline]
    pub fn is_empty(&self) -> bool {
        self.pts.is_empty()
    }
    /// Edge i as (start, end).
    #[inline]
    pub fn edge(&self, i: usize) -> (V2, V2) {
        let n = self.pts.len();
        (self.pts[i], self.pts[(i + 1) % n])
    }
    pub fn signed_area(&self) -> f64 {
        let n = self.pts.len();
        let mut s = 0.0;
        for i in 0..n {
            s += self.pts[i].cross(self.pts[(i + 1) % n]);
        }
        0.5 * s
    }
    pub fn area(&self) -> f64 {
        self.signed_area().abs()
    }
    pub fn centroid(&self) -> V2 {
        let n = self.pts.len();
        let (mut cx, mut cy, mut a2) = (0.0, 0.0, 0.0);
        for i in 0..n {
            let p = self.pts[i];
            let q = self.pts[(i + 1) % n];
            let c = p.cross(q);
            a2 += c;
            cx += (p.x + q.x) * c;
            cy += (p.y + q.y) * c;
        }
        if a2.abs() < 1e-300 {
            return self.pts[0];
        }
        V2::new(cx / (3.0 * a2), cy / (3.0 * a2))
    }
    pub fn transformed(&self, cs: (f64, f64), t: V2) -> Polygon {
        Polygon::new(self.pts.iter().map(|p| p.rotate(cs) + t).collect())
    }
    pub fn rotated_deg(&self, deg: f64) -> Polygon {
        self.transformed(cos_sin_deg(deg), V2::default())
    }
    pub fn translated(&self, t: V2) -> Polygon {
        Polygon {
            pts: self.pts.iter().map(|p| *p + t).collect(),
            aabb: self.aabb.translate(t),
        }
    }
    /// Crossing-number point-in-polygon (points exactly on the boundary may go either way; callers that
    /// need boundary exactness use distances).
    pub fn contains(&self, p: V2) -> bool {
        let b = &self.aabb;
        if p.x < b.x0 || p.x > b.x1 || p.y < b.y0 || p.y > b.y1 {
            return false;
        }
        let n = self.pts.len();
        let mut inside = false;
        let mut j = n - 1;
        for i in 0..n {
            let pi = self.pts[i];
            let pj = self.pts[j];
            if (pi.y > p.y) != (pj.y > p.y) {
                let x = pi.x + (p.y - pi.y) * (pj.x - pi.x) / (pj.y - pi.y);
                if p.x < x {
                    inside = !inside;
                }
            }
            j = i;
        }
        inside
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Circle {
    pub c: V2,
    pub r: f64,
}

impl Circle {
    #[inline]
    pub fn aabb(&self) -> Aabb {
        Aabb { x0: self.c.x - self.r, y0: self.c.y - self.r, x1: self.c.x + self.r, y1: self.c.y + self.r }
    }
    #[inline]
    pub fn area(&self) -> f64 {
        std::f64::consts::PI * self.r * self.r
    }
}

#[derive(Clone, Debug)]
pub enum Shape {
    Poly(Polygon),
    Circle(Circle),
}

impl Shape {
    #[inline]
    pub fn aabb(&self) -> Aabb {
        match self {
            Shape::Poly(p) => p.aabb,
            Shape::Circle(c) => c.aabb(),
        }
    }
    pub fn area(&self) -> f64 {
        match self {
            Shape::Poly(p) => p.area(),
            Shape::Circle(c) => c.area(),
        }
    }
    #[inline]
    pub fn is_circle(&self) -> bool {
        matches!(self, Shape::Circle(_))
    }
    pub fn transformed(&self, cs: (f64, f64), t: V2) -> Shape {
        match self {
            Shape::Poly(p) => Shape::Poly(p.transformed(cs, t)),
            Shape::Circle(c) => Shape::Circle(Circle { c: c.c.rotate(cs) + t, r: c.r }),
        }
    }
    pub fn rotated_deg(&self, deg: f64) -> Shape {
        self.transformed(cos_sin_deg(deg), V2::default())
    }
    pub fn translated(&self, t: V2) -> Shape {
        match self {
            Shape::Poly(p) => Shape::Poly(p.translated(t)),
            Shape::Circle(c) => Shape::Circle(Circle { c: c.c + t, r: c.r }),
        }
    }
}

// ------------------------------------------------------------------------------------------------
// Exact static distances
// ------------------------------------------------------------------------------------------------

#[inline]
fn orient(a: V2, b: V2, c: V2) -> f64 {
    (b - a).cross(c - a)
}

#[inline]
pub fn point_seg_dist2(p: V2, a: V2, b: V2) -> f64 {
    let ab = b - a;
    let l2 = ab.norm2();
    if l2 <= 0.0 {
        return (p - a).norm2();
    }
    let t = ((p - a).dot(ab) / l2).clamp(0.0, 1.0);
    (p - (a + ab * t)).norm2()
}

/// Squared distance between two segments (0 when they properly cross; touching and collinear overlap
/// come out as 0 through the endpoint distances).
#[inline]
pub fn seg_seg_dist2(a0: V2, a1: V2, b0: V2, b1: V2) -> f64 {
    if orient(a0, a1, b0) * orient(a0, a1, b1) < 0.0 && orient(b0, b1, a0) * orient(b0, b1, a1) < 0.0 {
        return 0.0;
    }
    point_seg_dist2(a0, b0, b1)
        .min(point_seg_dist2(a1, b0, b1))
        .min(point_seg_dist2(b0, a0, a1))
        .min(point_seg_dist2(b1, a0, a1))
}

/// Exact distance between two filled simple polygons (0 when they intersect or one contains the other).
/// Once the distance is known to be >= `cap`, returns some value >= `cap` without finishing.
pub fn poly_poly_dist(a: &Polygon, b: &Polygon, cap: f64) -> f64 {
    let bd = a.aabb.dist(&b.aabb);
    if bd >= cap {
        return bd;
    }
    if b.contains(a.pts[0]) || a.contains(b.pts[0]) {
        return 0.0;
    }
    let na = a.pts.len();
    let nb = b.pts.len();
    let bbox = b.aabb.expand(cap);
    let mut best2 = cap * cap;
    for i in 0..na {
        let a0 = a.pts[i];
        let a1 = a.pts[(i + 1) % na];
        let ea = Aabb::of_segment(a0, a1);
        if !ea.overlaps(&bbox) {
            continue;
        }
        let eax = ea.expand(best2.sqrt());
        for j in 0..nb {
            let b0 = b.pts[j];
            let b1 = b.pts[(j + 1) % nb];
            if b0.x.max(b1.x) < eax.x0 || b0.x.min(b1.x) > eax.x1 || b0.y.max(b1.y) < eax.y0 || b0.y.min(b1.y) > eax.y1 {
                continue;
            }
            let d2 = seg_seg_dist2(a0, a1, b0, b1);
            if d2 < best2 {
                best2 = d2;
                if best2 == 0.0 {
                    return 0.0;
                }
            }
        }
    }
    best2.sqrt()
}

/// Exact distance between a filled polygon and a disk (0 on overlap or containment either way).
pub fn poly_circle_dist(p: &Polygon, c: &Circle, cap: f64) -> f64 {
    let bd = p.aabb.dist(&c.aabb());
    if bd >= cap {
        return bd;
    }
    if p.contains(c.c) {
        return 0.0;
    }
    let lim = cap + c.r;
    let mut best2 = lim * lim;
    let mut found = false;
    let n = p.pts.len();
    for i in 0..n {
        let d2 = point_seg_dist2(c.c, p.pts[i], p.pts[(i + 1) % n]);
        if d2 < best2 {
            best2 = d2;
            found = true;
        }
    }
    if !found {
        // nothing closer than cap: return cap itself, never sqrt((cap + r)^2) - r, which can round
        // just below cap and make `separated` reject a pair that is exactly at the gap
        return cap.max(bd);
    }
    (best2.sqrt() - c.r).max(0.0)
}

#[inline]
pub fn circle_circle_dist(a: &Circle, b: &Circle) -> f64 {
    ((a.c - b.c).norm() - a.r - b.r).max(0.0)
}

/// Exact distance between two shapes, with the early exit described in [`poly_poly_dist`].
pub fn shape_dist(a: &Shape, b: &Shape, cap: f64) -> f64 {
    match (a, b) {
        (Shape::Poly(p), Shape::Poly(q)) => poly_poly_dist(p, q, cap),
        (Shape::Poly(p), Shape::Circle(c)) | (Shape::Circle(c), Shape::Poly(p)) => poly_circle_dist(p, c, cap),
        (Shape::Circle(c), Shape::Circle(d)) => circle_circle_dist(c, d),
    }
}

/// True when the two shapes are at least `gap` apart.
#[inline]
pub fn separated(a: &Shape, b: &Shape, gap: f64) -> bool {
    shape_dist(a, b, gap) >= gap
}

// ------------------------------------------------------------------------------------------------
// Exact translational sweeps
// ------------------------------------------------------------------------------------------------

/// { t : dist(seg(p0,p1) + t*d, seg(q0,q1)) <= g } as a closed interval, or None. Segments may be points.
pub fn pair_interval(p0: V2, p1: V2, q0: V2, q1: V2, d: V2, g: f64) -> Option<(f64, f64)> {
    let dd = d.norm2();
    if dd <= 0.0 || g < 0.0 {
        return None;
    }
    let c = p0 - q0;
    let a = p1 - p0;
    let b = q1 - q0;
    let m = [c, c + a, c + a - b, c - b];
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    let g2 = g * g;
    for mk in m.iter() {
        // |t d + m_k|^2 = g^2
        let bq = 2.0 * d.dot(*mk);
        let cq = mk.norm2() - g2;
        let disc = bq * bq - 4.0 * dd * cq;
        if disc >= 0.0 {
            let s = disc.sqrt();
            let t1 = (-bq - s) / (2.0 * dd);
            let t2 = (-bq + s) / (2.0 * dd);
            lo = lo.min(t1);
            hi = hi.max(t2);
        }
    }
    let dn = dd.sqrt();
    for k in 0..4 {
        let e0 = m[k];
        let e = m[(k + 1) % 4] - e0;
        let el = e.norm();
        if el <= 1e-15 {
            continue;
        }
        let det = d.cross(e);
        if det.abs() <= 1e-14 * dn * el {
            continue; // parallel: the vertex circles already hold the extreme points
        }
        let n = e.perp() * (g / el);
        for s0 in [e0 + n, e0 - n] {
            let r = -s0; // t d + lam e = -s0
            let t = r.cross(e) / det;
            let lam = d.cross(r) / det;
            if (-1e-12..=1.0 + 1e-12).contains(&lam) {
                lo = lo.min(t);
                hi = hi.max(t);
            }
        }
    }
    if lo <= hi {
        Some((lo, hi))
    } else {
        None
    }
}

/// Calls `f(p0, p1, q0, q1, extra_radius)` for every element pair of `moving` x `fixed` whose swept
/// boxes over t in [t_lo, t_hi] come within `g` (+ radii). Circles are passed as points (p0 == p1).
fn for_each_pair<F: FnMut(V2, V2, V2, V2, f64)>(moving: &Shape, fixed: &Shape, d: V2, g: f64, t_lo: f64, t_hi: f64, mut f: F) {
    let fb = fixed.aabb();
    let msw = moving.aabb().swept(d, t_lo, t_hi);
    if !msw.expand(g).overlaps(&fb) {
        return;
    }
    match (moving, fixed) {
        (Shape::Poly(a), Shape::Poly(b)) => {
            let na = a.pts.len();
            let nb = b.pts.len();
            let fbx = fb.expand(g);
            for i in 0..na {
                let (a0, a1) = (a.pts[i], a.pts[(i + 1) % na]);
                let es = Aabb::of_segment(a0, a1).swept(d, t_lo, t_hi);
                if !es.overlaps(&fbx) {
                    continue;
                }
                let esx = es.expand(g);
                for j in 0..nb {
                    let (b0, b1) = (b.pts[j], b.pts[(j + 1) % nb]);
                    if Aabb::of_segment(b0, b1).overlaps(&esx) {
                        f(a0, a1, b0, b1, 0.0);
                    }
                }
            }
        }
        (Shape::Poly(a), Shape::Circle(c)) => {
            let na = a.pts.len();
            let cb = c.aabb().expand(g);
            for i in 0..na {
                let (a0, a1) = (a.pts[i], a.pts[(i + 1) % na]);
                if Aabb::of_segment(a0, a1).swept(d, t_lo, t_hi).overlaps(&cb) {
                    f(a0, a1, c.c, c.c, c.r);
                }
            }
        }
        (Shape::Circle(c), Shape::Poly(b)) => {
            let nb = b.pts.len();
            let cs = c.aabb().swept(d, t_lo, t_hi).expand(g);
            for j in 0..nb {
                let (b0, b1) = (b.pts[j], b.pts[(j + 1) % nb]);
                if Aabb::of_segment(b0, b1).overlaps(&cs) {
                    f(c.c, c.c, b0, b1, c.r);
                }
            }
        }
        (Shape::Circle(c), Shape::Circle(e)) => f(c.c, c.c, e.c, e.c, c.r + e.r),
    }
}

/// Appends the raw (unmerged, unclipped) intervals of t in which `moving + t*d` comes within `g` of
/// `fixed`. Only element pairs that can matter for t in [t_lo, t_hi] are evaluated.
pub fn sweep_intervals(moving: &Shape, fixed: &Shape, d: V2, g: f64, t_lo: f64, t_hi: f64, out: &mut Vec<(f64, f64)>) {
    for_each_pair(moving, fixed, d, g, t_lo, t_hi, |p0, p1, q0, q1, rr| {
        if let Some(iv) = pair_interval(p0, p1, q0, q1, d, g + rr) {
            out.push(iv);
        }
    });
}

/// Sorts and merges overlapping intervals in place.
pub fn merge_intervals(v: &mut Vec<(f64, f64)>) {
    if v.is_empty() {
        return;
    }
    v.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
    let mut out: Vec<(f64, f64)> = Vec::with_capacity(v.len());
    for &(a, b) in v.iter() {
        if let Some(last) = out.last_mut() {
            if a <= last.1 {
                last.1 = last.1.max(b);
                continue;
            }
        }
        out.push((a, b));
    }
    *v = out;
}

/// How far `moving` can slide along `d` (t in [0, t_max]) before it would come closer than
/// [`GAP_BLOCK`] to `fixed`. A blocking pair stops the motion where it reaches exactly [`GAP`], so
/// contacts are made at GAP; pairs that only stay at GAP (sliding) or move apart do not block.
/// Assumes the start position is valid. Returns `t_max` when nothing blocks.
pub fn first_contact(moving: &Shape, fixed: &Shape, d: V2, t_max: f64) -> f64 {
    let mut best = t_max;
    for_each_pair(moving, fixed, d, GAP, 0.0, t_max, |p0, p1, q0, q1, rr| {
        if let Some((f0, f1)) = pair_interval(p0, p1, q0, q1, d, GAP_BLOCK + rr) {
            if f1 > EPS_T && f0 < best {
                let stop = match pair_interval(p0, p1, q0, q1, d, GAP + rr) {
                    Some((c0, _)) => c0.max(0.0),
                    None => f0.max(0.0),
                };
                if stop < best {
                    best = stop;
                }
            }
        }
    });
    best.max(0.0)
}

/// Supremum of the t in [t_lo, t_hi] where `moving + t*d` comes within [`GAP`] of `fixed`
/// (`NEG_INFINITY` if it never does). For a lattice row, `last_exit(A, A, x_hat, 0, w)` is the
/// smallest period beyond which every shift keeps copies at least GAP apart.
pub fn last_exit(moving: &Shape, fixed: &Shape, d: V2, t_lo: f64, t_hi: f64) -> f64 {
    let mut hi = f64::NEG_INFINITY;
    for_each_pair(moving, fixed, d, GAP, t_lo, t_hi, |p0, p1, q0, q1, rr| {
        if let Some((_, b)) = pair_interval(p0, p1, q0, q1, d, GAP + rr) {
            if b > hi {
                hi = b;
            }
        }
    });
    hi
}

// ------------------------------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn rect(x0: f64, y0: f64, w: f64, h: f64) -> Shape {
        Shape::Poly(Polygon::from_xy(&[[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]]))
    }
    fn tri(s: f64) -> Shape {
        Shape::Poly(Polygon::from_xy(&[[0.0, 0.0], [s, 0.0], [0.0, s]]))
    }
    fn disk(x: f64, y: f64, r: f64) -> Shape {
        Shape::Circle(Circle { c: V2::new(x, y), r })
    }
    /// Concave "C" opening to +x (a classic case where boxes lie).
    fn c_shape() -> Shape {
        Shape::Poly(Polygon::from_xy(&[
            [0.0, 0.0],
            [100.0, 0.0],
            [100.0, 20.0],
            [20.0, 20.0],
            [20.0, 80.0],
            [100.0, 80.0],
            [100.0, 100.0],
            [0.0, 100.0],
        ]))
    }

    #[test]
    fn exact_quarter_turns() {
        assert_eq!(cos_sin_deg(0.0), (1.0, 0.0));
        assert_eq!(cos_sin_deg(90.0), (0.0, 1.0));
        assert_eq!(cos_sin_deg(180.0), (-1.0, 0.0));
        assert_eq!(cos_sin_deg(-90.0), (0.0, -1.0));
        assert_eq!(cos_sin_deg(720.0 + 180.0), (-1.0, 0.0));
        let (c, s) = cos_sin_deg(30.0);
        assert!((c - 3f64.sqrt() / 2.0).abs() < 1e-15 && (s - 0.5).abs() < 1e-15);
    }

    #[test]
    fn areas_and_orientation() {
        let r = rect(0.0, 0.0, 10.0, 5.0);
        assert!((r.area() - 50.0).abs() < 1e-12);
        if let Shape::Poly(p) = &r {
            assert!(p.signed_area() > 0.0);
            let c = p.centroid();
            assert!((c.x - 5.0).abs() < 1e-12 && (c.y - 2.5).abs() < 1e-12);
        }
        assert!((disk(0.0, 0.0, 2.0).area() - 4.0 * std::f64::consts::PI).abs() < 1e-12);
    }

    #[test]
    fn static_distances() {
        let a = rect(0.0, 0.0, 10.0, 10.0);
        let b = rect(13.0, 0.0, 10.0, 10.0);
        assert!((shape_dist(&a, &b, 1e9) - 3.0).abs() < 1e-12);
        let c = rect(13.0, 14.0, 5.0, 5.0); // corner to corner: (3, 4) -> 5
        assert!((shape_dist(&a, &c, 1e9) - 5.0).abs() < 1e-12);
        let inner = rect(2.0, 2.0, 1.0, 1.0); // containment
        assert_eq!(shape_dist(&a, &inner, 1e9), 0.0);
        assert_eq!(shape_dist(&inner, &a, 1e9), 0.0);
        let cross = rect(5.0, -5.0, 1.0, 20.0); // crossing, no vertex inside
        assert_eq!(shape_dist(&a, &cross, 1e9), 0.0);
        let d = disk(20.0, 5.0, 4.0);
        assert!((shape_dist(&a, &d, 1e9) - 6.0).abs() < 1e-12);
        let d2 = disk(5.0, 5.0, 1.0); // circle inside polygon
        assert_eq!(shape_dist(&a, &d2, 1e9), 0.0);
        let big = disk(5.0, 5.0, 100.0); // polygon inside circle
        assert_eq!(shape_dist(&a, &big, 1e9), 0.0);
        assert!((shape_dist(&disk(0.0, 0.0, 1.0), &disk(5.0, 0.0, 2.0), 1e9) - 2.0).abs() < 1e-12);
        // early exit returns something >= cap
        assert!(shape_dist(&a, &rect(500.0, 0.0, 1.0, 1.0), 2.0) >= 2.0);
        assert!(separated(&a, &b, GAP) && !separated(&a, &rect(10.5, 0.0, 1.0, 1.0), GAP));
    }

    #[test]
    fn push_right_into_square_stops_at_gap() {
        let a = rect(0.0, 0.0, 10.0, 10.0);
        let b = rect(50.0, 3.0, 10.0, 10.0);
        let t = first_contact(&a, &b, V2::new(1.0, 0.0), 1000.0);
        assert!((t - (40.0 - GAP)).abs() < 1e-9, "t = {t}");
        let moved = a.translated(V2::new(t, 0.0));
        assert!((shape_dist(&moved, &b, 1e9) - GAP).abs() < 1e-9);
    }

    #[test]
    fn diagonal_push_corner_contact() {
        let a = rect(0.0, 0.0, 10.0, 10.0);
        let b = rect(30.0, 30.0, 10.0, 10.0);
        let d = V2::new(1.0, 1.0) * (1.0 / 2f64.sqrt());
        let t = first_contact(&a, &b, d, 1000.0);
        let moved = a.translated(d * t);
        assert!((shape_dist(&moved, &b, 1e9) - GAP).abs() < 1e-9);
    }

    #[test]
    fn sliding_along_a_gap_contact_is_allowed() {
        let floor = rect(0.0, 0.0, 100.0, 10.0);
        let a = rect(50.0, 10.0 + GAP, 10.0, 10.0); // resting on the floor at exactly GAP
        let t = first_contact(&a, &floor, V2::new(-1.0, 0.0), 40.0);
        assert!((t - 40.0).abs() < 1e-12, "slide blocked at {t}");
        let t_down = first_contact(&a, &floor, V2::new(0.0, -1.0), 40.0);
        assert!(t_down < 1e-9, "pushing into the floor must block, got {t_down}");
        let t_up = first_contact(&a, &floor, V2::new(0.0, 1.0), 40.0);
        assert!((t_up - 40.0).abs() < 1e-12, "moving away must not block, got {t_up}");
    }

    #[test]
    fn circle_sweeps() {
        let a = disk(0.0, 0.0, 5.0);
        let b = disk(30.0, 0.0, 5.0);
        let t = first_contact(&a, &b, V2::new(1.0, 0.0), 100.0);
        assert!((t - (20.0 - GAP)).abs() < 1e-9, "t = {t}");
        let wall = rect(40.0, -50.0, 10.0, 100.0);
        let t2 = first_contact(&a, &wall, V2::new(1.0, 0.0), 100.0);
        assert!((t2 - (35.0 - GAP)).abs() < 1e-9, "t2 = {t2}");
        let t3 = first_contact(&wall, &a, V2::new(-1.0, 0.0), 100.0);
        assert!((t3 - (35.0 - GAP)).abs() < 1e-9, "t3 = {t3}");
    }

    #[test]
    fn row_period_of_square_and_c_shape() {
        let a = rect(0.0, 0.0, 10.0, 7.0);
        let dx = last_exit(&a, &a, V2::new(1.0, 0.0), 0.0, 20.0);
        assert!((dx - (10.0 + GAP)).abs() < 1e-9, "dx = {dx}");
        let dy = last_exit(&a, &a, V2::new(0.0, 1.0), 0.0, 20.0);
        assert!((dy - (7.0 + GAP)).abs() < 1e-9, "dy = {dy}");
        let c = c_shape();
        let cx = last_exit(&c, &c, V2::new(1.0, 0.0), 0.0, 200.0);
        assert!((cx - (100.0 + GAP)).abs() < 1e-9, "cx = {cx}");
    }

    #[test]
    fn nesting_into_concavity_is_detected() {
        // a small square slides into the mouth of the C from the right; it must stop at the back wall
        let c = c_shape();
        let s = rect(150.0, 40.0, 10.0, 20.0);
        let t = first_contact(&s, &c, V2::new(-1.0, 0.0), 1000.0);
        assert!((t - (150.0 - 20.0 - GAP)).abs() < 1e-9, "t = {t}");
    }

    #[test]
    fn sweep_agrees_with_bisection_on_random_triangles() {
        // deterministic LCG so the test needs no dependency
        let mut s: u64 = 0x9E3779B97F4A7C15;
        let mut rnd = || {
            s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            ((s >> 11) as f64) / ((1u64 << 53) as f64)
        };
        for _ in 0..200 {
            let a = tri(10.0 + 30.0 * rnd()).rotated_deg(360.0 * rnd());
            let b = tri(10.0 + 30.0 * rnd()).rotated_deg(360.0 * rnd()).translated(V2::new(60.0 + 20.0 * rnd(), 40.0 * rnd() - 20.0));
            let ang = (rnd() - 0.5) * 1.2;
            let d = V2::new(ang.cos(), ang.sin());
            if shape_dist(&a, &b, 1e9) < GAP {
                continue;
            }
            let t = first_contact(&a, &b, d, 200.0);
            // bisection reference: the first t where the distance drops below GAP_BLOCK
            let f = |t: f64| shape_dist(&a.translated(d * t), &b, 1e9);
            let mut steps = 0;
            let mut tt = 0.0;
            let mut blocked = None;
            while tt <= 200.0 {
                if f(tt) < GAP_BLOCK {
                    blocked = Some(tt);
                    break;
                }
                tt += 0.05;
                steps += 1;
            }
            let _ = steps;
            match blocked {
                None => assert!((t - 200.0).abs() < 1e-9 || f(t) >= GAP - 1e-7, "t={t} but no block found"),
                Some(tb) => {
                    assert!(t <= tb + 1e-9, "sweep {t} passed the blocking point {tb}");
                    assert!(t >= tb - 0.05 - 1e-6, "sweep {t} stopped too early vs {tb}");
                    assert!((f(t) - GAP).abs() < 1e-7, "contact gap {}", f(t));
                }
            }
        }
    }

    /// Regression from experiments/lattice_bitgrid/xval (failed 9596/24000 before the fix).
    #[test]
    fn circle_far_enough_is_never_rejected_by_rounding() {
        let wall = rect(0.0, -50.0, 10.0, 100.0);
        let mut bad = 0;
        for k in 0..2000 {
            let r = 1.0 + 0.137 * k as f64;
            for extra in [1e-5, 1e-3, 0.5, 3.0] {
                let o = (r + GAP + extra) / 2f64.sqrt();
                let c = disk(10.0 + o, 50.0 + o, r);
                for cap in [GAP_VALID, GAP, GAP_BLOCK] {
                    let d = shape_dist(&wall, &c, cap);
                    if d < cap || !separated(&c, &wall, cap) {
                        bad += 1;
                    }
                }
            }
        }
        assert_eq!(bad, 0, "separated rejected disks that are at least cap away");
    }

    #[test]
    fn circle_polygon_early_exit_never_rounds_below_cap() {
        // found by the solver task: a disk exactly GAP_VALID..GAP away from a polygon whose box is closer
        // than the cap must count as separated
        let poly = Shape::Poly(Polygon::from_xy(&[[0.0, 0.0], [100.0, 0.0], [0.0, 100.0]]));
        for k in 0..2000 {
            let r = 37.0 + (k as f64) * 0.013;
            let s = 2f64.sqrt() / 2.0;
            // centre on the hypotenuse's normal, distance r + GAP from it
            let c = V2::new(50.0 + (r + GAP) * s, 50.0 + (r + GAP) * s);
            let disk = Shape::Circle(Circle { c, r });
            assert!(separated(&poly, &disk, GAP_VALID), "k={k} r={r}");
            assert!(separated(&disk, &poly, GAP_VALID), "k={k} r={r}");
        }
    }

    #[test]
    fn merge() {
        let mut v = vec![(3.0, 4.0), (0.0, 1.0), (0.5, 2.0), (4.0, 5.0)];
        merge_intervals(&mut v);
        assert_eq!(v, vec![(0.0, 2.0), (3.0, 5.0)]);
    }
}
