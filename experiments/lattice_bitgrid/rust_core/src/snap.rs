//! Exact f64 continuous snap (Stage 1; owner: snap task).
//!
//! CONTRACT (keep these names and signatures; add helpers freely; see `CONTRACTS.md`):
//!
//! * `snap` starts from a VALID translation (exactly checked with `Layout::can_place`) and slides the
//!   piece along each direction of `opts.dirs` in turn (default -x, -y), using
//!   `Layout::push_limit` (exact sweeps, contacts at exactly `geom::GAP`), until a full round moves
//!   less than `opts.min_move` or `opts.max_rounds` is reached. The result is always valid.
//! * `snap_rotate` (Mode Z only) tries small angle offsets around a pose and keeps the best snapped one.
//! * `resolve` turns a slightly invalid start (e.g. a bit-grid hit that is valid on the grid but whose
//!   rounding put it a hair too close) into the nearest valid translation within `radius`, or None.
//!
//! Implementation notes
//!
//! * Every returned translation has been tested with `Layout::can_place` (the exact check); a slide whose
//!   end point fails the check (f64 round-off on a curved contact) is shortened by a few tiny steps, or
//!   skipped, never returned.
//! * `snap` normalises the directions it is given. A zero direction is ignored.
//! * `snap_rotate` keeps the plain-`snap` result for delta 0 and replaces it only by a strictly better
//!   score, so it is never worse than `snap` at the same angle. Score = (right edge x1, then top edge y1)
//!   of the snapped bounding box: with the default -x, -y gravity a smaller x1 shortens the used strip,
//!   and y1 breaks ties toward flatter rows.
//! * `resolve` is a ray search: separating directions of the overlapping neighbours first, then axis
//!   and evenly spaced directions, on rings of growing radius; the first ring with a valid hit wins and
//!   the hit is pulled back toward the start by bisection, so the result is close to the minimal move.
//!   The result is the first exact-valid point found (not snapped).

use crate::geom::*;
use crate::layout::Layout;

#[derive(Clone, Debug)]
pub struct SnapOpts {
    pub dirs: Vec<V2>,
    pub max_rounds: usize,
    pub min_move: f64,
}

impl Default for SnapOpts {
    fn default() -> Self {
        SnapOpts { dirs: vec![V2::new(-1.0, 0.0), V2::new(0.0, -1.0)], max_rounds: 12, min_move: 1e-4 }
    }
}

/// Sheet corner used as the gravity target by [`SnapOpts::toward`] and [`snap_to_corner`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Corner {
    BottomLeft,
    BottomRight,
    TopLeft,
    TopRight,
}

impl SnapOpts {
    fn with_dirs(dirs: Vec<V2>) -> SnapOpts {
        SnapOpts { dirs, ..SnapOpts::default() }
    }
    /// -x then -y (same as `default()`).
    pub fn left_down() -> SnapOpts {
        SnapOpts::default()
    }
    /// -y then -x.
    pub fn down_left() -> SnapOpts {
        SnapOpts::with_dirs(vec![V2::new(0.0, -1.0), V2::new(-1.0, 0.0)])
    }
    /// Staircase gravity: -x, -y, -x, then -y, -x.
    /// A piece wedged between a left neighbour and the floor ends in the same place as with `default()`,
    /// the longer sequence just takes fewer rounds when a slope links the two walls.
    pub fn staircase() -> SnapOpts {
        let (x, y) = (V2::new(-1.0, 0.0), V2::new(0.0, -1.0));
        SnapOpts::with_dirs(vec![x, y, x, y, x])
    }
    /// -x, the diagonal (-1,-1)/sqrt(2), then -y: lets a piece slide down a sloped contact in one sweep.
    pub fn with_diagonal() -> SnapOpts {
        let h = std::f64::consts::FRAC_1_SQRT_2;
        SnapOpts::with_dirs(vec![V2::new(-1.0, 0.0), V2::new(-h, -h), V2::new(0.0, -1.0)])
    }
    /// Gravity toward a sheet corner (x first, then y).
    pub fn toward(c: Corner) -> SnapOpts {
        let (sx, sy) = match c {
            Corner::BottomLeft => (-1.0, -1.0),
            Corner::BottomRight => (1.0, -1.0),
            Corner::TopLeft => (-1.0, 1.0),
            Corner::TopRight => (1.0, 1.0),
        };
        SnapOpts::with_dirs(vec![V2::new(sx, 0.0), V2::new(0.0, sy)])
    }
}

/// First sweep length of a slide (mm); later chunks grow by 4x.
const CHUNK0: f64 = 200.0;

/// Longest useful slide: the sheet diagonal (push_limit also stops at the sheet border).
fn t_max(layout: &Layout) -> f64 {
    (layout.l * layout.l + layout.w * layout.w).sqrt() + 1.0
}

/// Unit direction, or None for a zero / non-finite vector.
fn unit(d: V2) -> Option<V2> {
    let n = d.norm();
    if n.is_finite() && n > 0.0 {
        Some(d * (1.0 / n))
    } else {
        None
    }
}

/// One exact slide of `s` (currently at `pos`) along unit `d`. Returns the new position and the moved
/// distance; the new position always passes `can_place` (`pos` is assumed valid).
fn slide(layout: &Layout, s: &Shape, pos: V2, d: V2, tmax: f64) -> (V2, f64) {
    // Sweep in growing chunks: a short sweep queries few neighbours, and most slides end in a contact
    // within a piece size or two. Each chunk is an exact push_limit, so the total is the exact limit.
    let mut t = 0.0;
    let mut chunk = CHUNK0;
    while t < tmax {
        let c = chunk.min(tmax - t);
        let step = layout.push_limit(&s.translated(pos + d * t), d, c);
        t += step;
        if step < c {
            break;
        }
        chunk *= 4.0;
    }
    if !(t > 0.0) {
        return (pos, 0.0);
    }
    // f64 round-off on a curved contact can land a hair inside GAP_VALID; shorten by tiny steps
    let mut back = 0.0;
    for _ in 0..4 {
        let tt = t - back;
        if tt <= 0.0 {
            break;
        }
        let cand = pos + d * tt;
        if layout.can_place(&s.translated(cand)) {
            return (cand, tt);
        }
        back = if back == 0.0 { 1e-7 } else { back * 10.0 };
    }
    (pos, 0.0)
}

/// Like [`snap`], also returning the number of rounds executed (>= 1).
pub fn snap_counted(layout: &Layout, s: &Shape, start: V2, opts: &SnapOpts) -> Option<(V2, usize)> {
    if !start.x.is_finite() || !start.y.is_finite() || !layout.can_place(&s.translated(start)) {
        return None;
    }
    let dirs: Vec<V2> = opts.dirs.iter().filter_map(|&d| unit(d)).collect();
    let tmax = t_max(layout);
    let mut pos = start;
    let mut rounds = 0;
    for _ in 0..opts.max_rounds.max(1) {
        rounds += 1;
        let mut moved = 0.0;
        for &d in &dirs {
            let (p, m) = slide(layout, s, pos, d, tmax);
            pos = p;
            moved += m;
        }
        if moved < opts.min_move {
            break;
        }
    }
    Some((pos, rounds))
}

/// Final translation for the rotated local shape `s`, or None when `start` is not valid.
pub fn snap(layout: &Layout, s: &Shape, start: V2, opts: &SnapOpts) -> Option<V2> {
    snap_counted(layout, s, start, opts).map(|(p, _)| p)
}

/// [`snap`] with gravity toward a sheet corner; `opts` supplies `max_rounds` and `min_move` only.
pub fn snap_to_corner(layout: &Layout, s: &Shape, start: V2, corner: Corner, opts: &SnapOpts) -> Option<V2> {
    let o = SnapOpts { dirs: SnapOpts::toward(corner).dirs, max_rounds: opts.max_rounds, min_move: opts.min_move };
    snap(layout, s, start, &o)
}

/// Radius used by `snap_rotate` to rescue a rotated start that overlaps a neighbour.
const ROTATE_RESOLVE_RADIUS: f64 = 3.0 * GAP;

/// Mode Z micro-rotation: tries `angle_deg + d` for d in `deltas` (plus 0) on the item's `local` shape,
/// snaps each valid one, keeps the best (smallest final x, then y). Returns (angle_deg, translation).
pub fn snap_rotate(layout: &Layout, local: &Shape, angle_deg: f64, start: V2, deltas: &[f64], opts: &SnapOpts) -> Option<(f64, V2)> {
    let mut best: Option<(f64, V2, f64, f64)> = None; // angle, pos, x1, y1
    let zero = [0.0];
    for &d in zero.iter().chain(deltas.iter()) {
        if d != 0.0 && !d.is_finite() {
            continue;
        }
        let angle = angle_deg + d;
        let s = local.rotated_deg(angle);
        let st = if layout.can_place(&s.translated(start)) {
            start
        } else {
            match resolve(layout, &s, start, ROTATE_RESOLVE_RADIUS) {
                Some(p) => p,
                None => continue,
            }
        };
        let Some(p) = snap(layout, &s, st, opts) else { continue };
        let b = s.aabb().translate(p);
        let better = match best {
            None => true,
            Some((_, _, bx, by)) => b.x1 < bx - 1e-7 || (b.x1 <= bx + 1e-7 && b.y1 < by - 1e-7),
        };
        if better {
            best = Some((angle, p, b.x1, b.y1));
        }
    }
    best.map(|(a, p, _, _)| (a, p))
}

/// Unit vectors from overlapping / near neighbours toward `s` at `start` (centre to centre), nearest
/// neighbours first. These are the likely escape directions.
fn separating_dirs(layout: &Layout, s: &Shape, start: V2) -> Vec<V2> {
    let w = s.translated(start);
    let b = w.aabb();
    let cb = V2::new(0.5 * (b.x0 + b.x1), 0.5 * (b.y0 + b.y1));
    let mut near = Vec::new();
    layout.query(&b.expand(GAP), &mut near);
    let mut cand: Vec<(f64, V2)> = Vec::new();
    for k in near {
        let o = &layout.placed[k as usize].shape;
        if separated(&w, o, GAP_VALID) {
            continue;
        }
        let ob = o.aabb();
        let co = V2::new(0.5 * (ob.x0 + ob.x1), 0.5 * (ob.y0 + ob.y1));
        let v = cb - co;
        if let Some(u) = unit(v) {
            cand.push((v.norm2(), u));
        }
    }
    cand.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
    cand.into_iter().take(3).map(|c| c.1).collect()
}

/// Nearest valid translation to `start` within `radius` for the rotated local shape `s`.
pub fn resolve(layout: &Layout, s: &Shape, start: V2, radius: f64) -> Option<V2> {
    if !start.x.is_finite() || !start.y.is_finite() {
        return None;
    }
    if layout.can_place(&s.translated(start)) {
        return Some(start);
    }
    if !(radius > 0.0) {
        return None;
    }
    // directions: separating ones first, then 4 axis and 12 more evenly spaced (30 degree steps)
    let mut dirs = separating_dirs(layout, s, start);
    for k in 0..12 {
        let a = std::f64::consts::TAU * (k as f64) / 12.0;
        dirs.push(V2::new(a.cos(), a.sin()));
    }
    const RINGS: usize = 16;
    let mut prev = 0.0;
    for k in 1..=RINGS {
        let r = radius * (k as f64) / (RINGS as f64);
        for &d in &dirs {
            if layout.can_place(&s.translated(start + d * r)) {
                // pull back toward the start along the ray: lo is invalid (ring k-1 or start), hi is valid
                let (mut lo, mut hi) = (prev, r);
                for _ in 0..24 {
                    let mid = 0.5 * (lo + hi);
                    if layout.can_place(&s.translated(start + d * mid)) {
                        hi = mid;
                    } else {
                        lo = mid;
                    }
                }
                return Some(start + d * hi);
            }
        }
        prev = r;
    }
    None
}

/// What a placed shape touches: neighbours within `GAP + tol` and the sheet borders within `tol`.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Contacts {
    /// Indices into `layout.placed`.
    pub pieces: Vec<usize>,
    pub left: bool,
    pub bottom: bool,
    pub right: bool,
    pub top: bool,
}

impl Contacts {
    /// Neighbour contacts plus sheet-border contacts.
    pub fn count(&self) -> usize {
        self.pieces.len() + self.left as usize + self.bottom as usize + self.right as usize + self.top as usize
    }
}

/// Contact report for the world-coordinate shape `world` (e.g. after a snap).
pub fn contacts(layout: &Layout, world: &Shape, tol: f64) -> Contacts {
    let b = world.aabb();
    let mut near = Vec::new();
    layout.query(&b.expand(GAP + tol), &mut near);
    let mut c = Contacts::default();
    for k in near {
        if shape_dist(world, &layout.placed[k as usize].shape, GAP + tol) <= GAP + tol {
            c.pieces.push(k as usize);
        }
    }
    c.left = b.x0 <= tol;
    c.bottom = b.y0 <= tol;
    c.right = layout.l - b.x1 <= tol;
    c.top = layout.w - b.y1 <= tol;
    c
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::Instance;
    use crate::layout::Placed;
    use std::path::PathBuf;

    fn rect(x0: f64, y0: f64, w: f64, h: f64) -> Shape {
        Shape::Poly(Polygon::from_xy(&[[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]]))
    }
    fn sq(s: f64) -> Shape {
        rect(0.0, 0.0, s, s)
    }
    fn circ(r: f64) -> Shape {
        Shape::Circle(Circle { c: V2::new(0.0, 0.0), r })
    }
    fn put(lay: &mut Layout, s: &Shape, p: V2) {
        let i = lay.len();
        lay.add(Placed::from_rotated(0, i as u32, s, 0.0, p));
    }
    fn gap_between(a: &Shape, b: &Shape) -> f64 {
        shape_dist(a, b, 100.0)
    }

    struct Rng(u64);
    impl Rng {
        fn next(&mut self) -> f64 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            (self.0 >> 11) as f64 / (1u64 << 53) as f64
        }
    }

    fn dev(name: &str) -> Instance {
        let p = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(name);
        Instance::from_file(&p, None, 0.0).expect("dev instance")
    }

    #[test]
    fn square_into_empty_corner() {
        let lay = Layout::new(200.0, 100.0);
        let s = sq(20.0);
        let p = snap(&lay, &s, V2::new(120.0, 60.0), &SnapOpts::default()).unwrap();
        assert!(p.x.abs() < 1e-9 && p.y.abs() < 1e-9, "{p:?}");
        // a shape whose local box does not start at the origin still ends with its box at the corner
        let t = rect(-5.0, 3.0, 20.0, 10.0);
        let p = snap(&lay, &t, V2::new(100.0, 50.0), &SnapOpts::default()).unwrap();
        let b = t.aabb().translate(p);
        assert!(b.x0.abs() < 1e-9 && b.y0.abs() < 1e-9);
    }

    #[test]
    fn invalid_start_is_none() {
        let mut lay = Layout::new(200.0, 100.0);
        put(&mut lay, &sq(20.0), V2::new(50.0, 0.0));
        let s = sq(20.0);
        assert!(snap(&lay, &s, V2::new(55.0, 5.0), &SnapOpts::default()).is_none());
        assert!(snap(&lay, &s, V2::new(-1.0, 0.0), &SnapOpts::default()).is_none());
        assert!(snap(&lay, &s, V2::new(f64::NAN, 0.0), &SnapOpts::default()).is_none());
    }

    #[test]
    fn push_against_placed_pieces_ends_at_gap() {
        let mut lay = Layout::new(300.0, 200.0);
        let s = sq(20.0);
        put(&mut lay, &s, V2::new(0.0, 0.0));
        put(&mut lay, &s, V2::new(20.0 + GAP, 0.0));
        put(&mut lay, &s, V2::new(0.0, 20.0 + GAP));
        // lands in the pocket at (2*(20+GAP)... along the floor
        let p = snap(&lay, &s, V2::new(200.0, 100.0), &SnapOpts::default()).unwrap();
        let w = s.translated(p);
        // x chases the left wall first: stops at the right of piece 2 only if it hits it; at y=100 it
        // reaches x=0, then falls on piece 3 (stack on the left column)
        assert!(p.x.abs() < 1e-9);
        let below = &lay.placed[2].shape;
        assert!((gap_between(&w, below) - GAP).abs() < 1e-9);
        assert!((p.y - (2.0 * (20.0 + GAP))).abs() < 1e-9);
        // y first then x: falls to the floor to the right of piece 2, then slides left to GAP
        let p = snap(&lay, &s, V2::new(200.0, 100.0), &SnapOpts::down_left()).unwrap();
        assert!(p.y.abs() < 1e-9);
        assert!((p.x - 2.0 * (20.0 + GAP)).abs() < 1e-9);
        assert!((gap_between(&s.translated(p), &lay.placed[1].shape) - GAP).abs() < 1e-9);
        assert!(lay.can_place(&s.translated(p)));
    }

    #[test]
    fn zigzag_staircase_converges() {
        // a staircase of steps going up to the right; the piece drops into the corner step by step
        let mut lay = Layout::new(400.0, 200.0);
        let blk = sq(30.0);
        for i in 0..4 {
            // column i is i+1 blocks tall; the staircase rises to the right so -x then -y zig-zags
            for j in 0..(i + 1) {
                put(&mut lay, &blk, V2::new(100.0 + i as f64 * (30.0 + GAP), j as f64 * (30.0 + GAP)));
            }
        }
        let s = sq(25.0);
        // start on the far side above the top step, then it must go left over the stairs to the wall
        let start = V2::new(300.0, 150.0);
        let (p, rounds) = snap_counted(&lay, &s, start, &SnapOpts::default()).unwrap();
        assert!(lay.can_place(&s.translated(p)));
        assert!(rounds <= 12);
        // left of the staircase, on the floor against the wall
        let p2 = snap(&lay, &s, V2::new(20.0, 150.0), &SnapOpts::default()).unwrap();
        assert!(p2.x.abs() < 1e-9 && p2.y.abs() < 1e-9);
        // a second pass from the result must not move it (fixed point)
        let again = snap(&lay, &s, p, &SnapOpts::default()).unwrap();
        assert!((again - p).norm() < 1e-6);
        // stairs rising to the right: columns 20, 40, ..., 120 high. With -y first the piece falls on the
        // top column, slides off its left edge, falls on the next one, and so on: one stair per round.
        let mut lay = Layout::new(400.0, 200.0);
        for i in 0..6 {
            let h = 20.0 * (i + 1) as f64;
            put(&mut lay, &rect(0.0, 0.0, 30.0, h), V2::new(60.0 + i as f64 * (30.0 + GAP), 0.0));
        }
        let s = sq(10.0);
        // (it first falls onto the top column, runs off the left side and falls down to the floor)
        let top = V2::new(225.0, 180.0);
        let (p, rounds) = snap_counted(&lay, &s, top, &SnapOpts::down_left()).unwrap();
        assert!(p.x.abs() < 1e-9 && p.y.abs() < 1e-9, "{p:?} after {rounds} rounds");
        assert!((2..=4).contains(&rounds), "{rounds}");
        // x-first order crosses over the top to the wall, then falls
        let q = snap(&lay, &s, top, &SnapOpts::default()).unwrap();
        assert!(q.x.abs() < 1e-9 && q.y.abs() < 1e-9);
        // from the right side the piece ends against the tallest riser (zig-zag blocked by the stairs)
        let r = snap(&lay, &s, V2::new(350.0, 180.0), &SnapOpts::down_left()).unwrap();
        assert!((r.x - (60.0 + 5.0 * (30.0 + GAP) + 30.0 + GAP)).abs() < 1e-9 && r.y.abs() < 1e-9, "{r:?}");
        // too few rounds: still valid, not converged
        let few = SnapOpts { max_rounds: 1, ..SnapOpts::down_left() };
        let f = snap(&lay, &s, top, &few).unwrap();
        assert!(lay.can_place(&s.translated(f)));
    }

    #[test]
    fn wedge_zigzag_reaches_exact_slope_contact() {
        // ceiling edge from (0,60) to (300,200); an 80 mm tall piece wedges under it: x blocked, y falls, x again
        let mut lay = Layout::new(400.0, 300.0);
        let roof = Shape::Poly(Polygon::from_xy(&[[0.0, 60.0], [300.0, 200.0], [300.0, 280.0], [0.0, 280.0]]));
        put(&mut lay, &roof, V2::new(0.0, 0.0));
        let s = rect(0.0, 0.0, 20.0, 80.0);
        let (p, rounds) = snap_counted(&lay, &s, V2::new(250.0, 90.0), &SnapOpts::default()).unwrap();
        let slope = 140.0 / 300.0;
        let cos_a = 300.0 / (140.0f64 * 140.0 + 300.0 * 300.0).sqrt();
        let x = (20.0 + GAP / cos_a) / slope;
        assert!((p.x - x).abs() < 1e-6 && p.y.abs() < 1e-9, "{p:?} vs x={x}");
        assert!(rounds >= 2);
        let g = lay.min_gap(&s.translated(p), 50.0);
        assert!((g - GAP).abs() < 1e-6, "{g}");
    }

    #[test]
    fn staircase_sequences_fixed_point() {
        let mut lay = Layout::new(300.0, 200.0);
        put(&mut lay, &sq(30.0), V2::new(0.0, 0.0));
        put(&mut lay, &sq(30.0), V2::new(30.0 + GAP, 0.0));
        let s = sq(15.0);
        for o in [SnapOpts::default(), SnapOpts::down_left(), SnapOpts::staircase(), SnapOpts::with_diagonal()] {
            let p = snap(&lay, &s, V2::new(250.0, 120.0), &o).unwrap();
            assert!(lay.can_place(&s.translated(p)));
            let q = snap(&lay, &s, p, &o).unwrap();
            assert!((q - p).norm() < 1e-3, "{o:?} {p:?} {q:?}");
        }
    }

    #[test]
    fn corner_gravity_and_contacts() {
        let mut lay = Layout::new(200.0, 100.0);
        let s = sq(20.0);
        let p = snap_to_corner(&lay, &s, V2::new(50.0, 30.0), Corner::TopRight, &SnapOpts::default()).unwrap();
        assert!((p.x - 180.0).abs() < 1e-9 && (p.y - 80.0).abs() < 1e-9);
        let c = contacts(&lay, &s.translated(p), 1e-6);
        assert!(c.right && c.top && !c.left && !c.bottom && c.pieces.is_empty());
        assert_eq!(c.count(), 2);
        lay.add(Placed::from_rotated(0, 0, &s, 0.0, p));
        let q = snap_to_corner(&lay, &s, V2::new(50.0, 30.0), Corner::TopRight, &SnapOpts::default()).unwrap();
        // x first: slides right to GAP of the first square? it is below the top row only if y lets it
        let w = s.translated(q);
        let c = contacts(&lay, &w, 1e-6);
        assert!(c.count() >= 2, "{c:?}");
        // bottom-left snap of a piece next to a neighbour touches the wall, the floor and... the neighbour
        let mut lay = Layout::new(200.0, 100.0);
        put(&mut lay, &s, V2::new(0.0, 0.0));
        let p = snap(&lay, &s, V2::new(100.0, 0.0), &SnapOpts::default()).unwrap();
        let c = contacts(&lay, &s.translated(p), 1e-6);
        assert_eq!(c.pieces, vec![0]);
        assert!(c.bottom && !c.left);
    }

    #[test]
    fn circles_against_polygons_and_circles() {
        let mut lay = Layout::new(300.0, 200.0);
        let r = 10.0;
        let c = circ(r);
        // circle in the corner: centre at (r, r)
        let p = snap(&lay, &c, V2::new(150.0, 100.0), &SnapOpts::default()).unwrap();
        assert!((p.x - r).abs() < 1e-9 && (p.y - r).abs() < 1e-9, "{p:?}");
        lay.add(Placed::from_rotated(0, 0, &c, 0.0, p));
        // second circle slides left on the floor and stops at GAP from the first: centre distance 2r+GAP
        let p2 = snap(&lay, &c, V2::new(150.0, r), &SnapOpts::default()).unwrap();
        assert!((p2.x - (r + 2.0 * r + GAP)).abs() < 1e-9, "{p2:?}");
        assert!((gap_between(&c.translated(p2), &lay.placed[0].shape) - GAP).abs() < 1e-9);
        lay.add(Placed::from_rotated(0, 1, &c, 0.0, p2));
        // a square dropped from above stops on the circles at exact GAP (polygon vs circle)
        let sqr = sq(15.0);
        let p3 = snap(&lay, &sqr, V2::new(5.0, 100.0), &SnapOpts::down_left()).unwrap();
        let w = sqr.translated(p3);
        assert!(lay.can_place(&w));
        let g = lay.min_gap(&w, 50.0);
        assert!((g - GAP).abs() < 1e-9, "gap {g}");
        // a circle against a polygon
        let mut lay = Layout::new(300.0, 200.0);
        put(&mut lay, &rect(0.0, 0.0, 40.0, 40.0), V2::new(0.0, 0.0));
        let p = snap(&lay, &c, V2::new(200.0, 10.0), &SnapOpts::default()).unwrap();
        assert!((p.x - (40.0 + GAP + r)).abs() < 1e-9 && (p.y - r).abs() < 1e-9, "{p:?}");
        // and onto a polygon corner from above-right: the diagonal contact is exactly GAP
        let p = snap(&lay, &c, V2::new(60.0, 80.0), &SnapOpts::default()).unwrap();
        assert!((p.x - r).abs() < 1e-9 && (p.y - (40.0 + GAP + r)).abs() < 1e-9, "{p:?}");
        // a circle placed beside the polygon's top-right corner: the diagonal contact is exactly GAP
        let q = snap(&lay, &c, V2::new(60.0, 45.0), &SnapOpts::default()).unwrap();
        let cx = 40.0 + ((r + GAP).powi(2) - 25.0).sqrt();
        assert!((q.x - cx).abs() < 1e-6 && (q.y - 45.0).abs() < 1e-6, "{q:?} vs {cx}");
        let g = lay.min_gap(&c.translated(q), 50.0);
        assert!((g - GAP).abs() < 1e-6, "gap {g}");
    }

    #[test]
    fn rotated_polygon_slides_along_slope() {
        // a triangle ramp; a square pushed -x then -y slides down its hypotenuse in several rounds
        let mut lay = Layout::new(300.0, 200.0);
        let ramp = Shape::Poly(Polygon::from_xy(&[[0.0, 0.0], [100.0, 0.0], [0.0, 100.0]]));
        put(&mut lay, &ramp, V2::new(0.0, 0.0));
        let s = sq(10.0);
        let (p, rounds) = snap_counted(&lay, &s, V2::new(200.0, 120.0), &SnapOpts::default()).unwrap();
        assert!(lay.can_place(&s.translated(p)));
        assert!(rounds >= 1 && rounds <= 12);
        let g = lay.min_gap(&s.translated(p), 50.0);
        assert!(g >= GAP_VALID);
    }

    fn fill(inst: &Instance, seed: u64, n: usize, opts: &SnapOpts) -> (Layout, usize, usize) {
        let mut rng = Rng(seed);
        let mut lay = Layout::new(inst.l, inst.w);
        let mut rounds_total = 0;
        let mut snaps = 0;
        let mut k = 0;
        while lay.len() < n && k < n * 12 {
            let it = k % inst.items.len();
            k += 1;
            let ang = (rng.next() * 360.0).floor();
            let s = inst.items[it].shape.rotated_deg(ang);
            let b = s.aabb();
            let mut ok = None;
            for _ in 0..40 {
                let x = rng.next() * (inst.l - b.width()) - b.x0;
                let y = rng.next() * (inst.w - b.height()) - b.y0;
                if lay.can_place(&s.translated(V2::new(x, y))) {
                    ok = Some(V2::new(x, y));
                    break;
                }
            }
            let Some(st) = ok else { continue };
            let (p, r) = snap_counted(&lay, &s, st, opts).expect("valid start snaps");
            rounds_total += r;
            snaps += 1;
            assert!(lay.can_place(&s.translated(p)));
            lay.add(Placed::from_rotated(it, snaps as u32, &s, ang, p));
        }
        (lay, rounds_total, snaps)
    }

    #[test]
    fn hundred_piece_fill_real_pieces() {
        for name in ["set_000018.json", "set_000046.json"] {
            let inst = dev(name);
            let (lay, rounds, snaps) = fill(&inst, 12345, 100, &SnapOpts::default());
            assert!(lay.len() >= 30, "{name}: only {} placed", lay.len());
            let d = lay.self_check().unwrap_or_else(|e| panic!("{name}: {e}"));
            assert!(d >= GAP_VALID, "{name}: min gap {d}");
            assert!(rounds >= snaps);
            println!("{name}: placed {} of 100, min gap {d:.9}, avg rounds {:.2}", lay.len(), rounds as f64 / snaps as f64);
        }
    }

    #[test]
    fn snap_rotate_never_worse_than_snap() {
        let inst = dev("set_000018.json");
        let (lay, _, _) = fill(&inst, 777, 40, &SnapOpts::default());
        let mut rng = Rng(99);
        let deltas = [-3.0, -1.5, -0.5, 0.5, 1.5, 3.0];
        let mut tested = 0;
        let mut improved = 0;
        for k in 0..200 {
            let it = k % inst.items.len();
            let local = &inst.items[it].shape;
            let ang = (rng.next() * 360.0).floor();
            let s = local.rotated_deg(ang);
            let b = s.aabb();
            let st = V2::new(rng.next() * (inst.l - b.width()) - b.x0, rng.next() * (inst.w - b.height()) - b.y0);
            if !lay.can_place(&s.translated(st)) {
                continue;
            }
            let plain = snap(&lay, &s, st, &SnapOpts::default()).unwrap();
            let (a, p) = snap_rotate(&lay, local, ang, st, &deltas, &SnapOpts::default()).expect("start valid at delta 0");
            let w = local.rotated_deg(a).translated(p);
            assert!(lay.can_place(&w));
            let x_plain = s.aabb().translate(plain).x1;
            assert!(w.aabb().x1 <= x_plain + 1e-7, "worse: {} vs {}", w.aabb().x1, x_plain);
            if w.aabb().x1 < x_plain - 1e-3 {
                improved += 1;
            }
            tested += 1;
        }
        assert!(tested > 20);
        println!("snap_rotate: {tested} tested, {improved} strictly improved");
    }

    #[test]
    fn snap_rotate_rescues_blocked_start_and_reports_none() {
        let mut lay = Layout::new(200.0, 100.0);
        put(&mut lay, &sq(20.0), V2::new(50.0, 0.0));
        let s = rect(0.0, 0.0, 20.0, 20.0);
        // start overlapping the neighbour by 0.5: delta 0 is rescued by resolve then snapped
        let st = V2::new(50.0 + 20.0 + GAP - 0.5, 0.0);
        let (a, p) = snap_rotate(&lay, &s, 0.0, st, &[], &SnapOpts::default()).unwrap();
        assert_eq!(a, 0.0);
        assert!(lay.can_place(&s.translated(p)));
        // nothing fits anywhere near: None
        let mut full = Layout::new(30.0, 30.0);
        put(&mut full, &sq(20.0), V2::new(5.0, 5.0));
        assert!(snap_rotate(&full, &s, 0.0, V2::new(5.0, 5.0), &[1.0], &SnapOpts::default()).is_none());
    }

    #[test]
    fn resolve_fixes_half_mm_overlap_and_fails_when_boxed_in() {
        let mut lay = Layout::new(300.0, 200.0);
        let s = sq(20.0);
        put(&mut lay, &s, V2::new(100.0, 100.0));
        // valid start returns unchanged
        let ok = V2::new(200.0, 100.0);
        assert_eq!(resolve(&lay, &s, ok, 5.0), Some(ok));
        // overlaps the neighbour's right edge by 0.5 mm (centre distance gives 20 + GAP - 0.5 along x)
        let bad = V2::new(100.0 + 20.0 + GAP - 0.5, 100.0);
        assert!(!lay.can_place(&s.translated(bad)));
        let p = resolve(&lay, &s, bad, 5.0).expect("fixable");
        assert!(lay.can_place(&s.translated(p)));
        assert!((p - bad).norm() <= 5.0 + 1e-9);
        // the nearest fix is about 0.5 mm away (not a big jump)
        assert!((p - bad).norm() < 0.7, "moved {}", (p - bad).norm());
        // a circle overlapping a circle
        let c = circ(10.0);
        let mut lay2 = Layout::new(100.0, 100.0);
        put(&mut lay2, &c, V2::new(30.0, 50.0));
        let bad = V2::new(30.0 + 20.0 + GAP - 0.5, 50.0);
        let p = resolve(&lay2, &c, bad, 3.0).unwrap();
        assert!(lay2.can_place(&c.translated(p)));
        assert!((p - bad).norm() < 0.7);
        // boxed in: sheet 30 x 30 holds one 20 mm square; a second can't fit within any radius
        let mut tiny = Layout::new(30.0, 30.0);
        put(&mut tiny, &s, V2::new(5.0, 5.0));
        assert!(resolve(&tiny, &s, V2::new(6.0, 6.0), 8.0).is_none());
        // radius 0 on an invalid start
        assert!(resolve(&lay, &s, bad_start(), 0.0).is_none());
    }

    fn bad_start() -> V2 {
        V2::new(105.0, 105.0)
    }

    #[test]
    fn resolve_far_start_needs_radius() {
        let mut lay = Layout::new(300.0, 200.0);
        let s = sq(20.0);
        put(&mut lay, &s, V2::new(100.0, 100.0));
        let st = V2::new(105.0, 105.0); // deep overlap, needs ~15+ mm
        assert!(resolve(&lay, &s, st, 3.0).is_none());
        let p = resolve(&lay, &s, st, 40.0).unwrap();
        assert!(lay.can_place(&s.translated(p)));
    }

    #[test]
    fn timing_crowded_sheet() {
        let inst = dev("set_000046.json");
        let (lay, _, _) = fill(&inst, 4242, 400, &SnapOpts::default());
        let cover: f64 = lay.placed.iter().map(|p| p.shape.area()).sum::<f64>() / (inst.l * inst.w);
        println!("crowded sheet: {} pieces, area coverage {:.1}%, max x {:.0}", lay.len(), 100.0 * cover, lay.max_x());
        let mut rng = Rng(5);
        let mut times = Vec::new();
        let mut rounds = 0usize;
        let mut n = 0usize;
        for k in 0..2000 {
            let it = k % inst.items.len();
            let ang = (rng.next() * 360.0).floor();
            let s = inst.items[it].shape.rotated_deg(ang);
            let b = s.aabb();
            let st = V2::new(rng.next() * (inst.l - b.width()) - b.x0, rng.next() * (inst.w - b.height()) - b.y0);
            if !lay.can_place(&s.translated(st)) {
                continue;
            }
            let t0 = std::time::Instant::now();
            let (_, r) = snap_counted(&lay, &s, st, &SnapOpts::default()).unwrap();
            times.push(t0.elapsed().as_secs_f64() * 1e6);
            rounds += r;
            n += 1;
        }
        if n > 0 {
            let mean = times.iter().sum::<f64>() / n as f64;
            let max = times.iter().cloned().fold(0.0, f64::max);
            println!("snap timing: n={n} placed={} mean={mean:.1}us max={max:.1}us avg_rounds={:.2}", lay.len(), rounds as f64 / n as f64);
        }
    }
}
