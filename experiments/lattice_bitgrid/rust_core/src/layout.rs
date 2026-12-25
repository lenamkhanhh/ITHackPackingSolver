//! Placed pieces on one sheet, a uniform-grid spatial index, and exact validity / push queries.
//!
//! Every validity decision here is exact f64 geometry from [`crate::geom`]; bit-grids and lattices only
//! propose positions. A layout that passes [`Layout::self_check`] has every pair at least
//! [`GAP_VALID`] apart and every piece inside [0, L] x [0, W].

use crate::geom::*;

#[derive(Clone, Debug)]
pub struct Placed {
    /// Index into `Instance::items`.
    pub item: usize,
    pub set_id: u32,
    /// Pose angle in degrees (CCW). World shape = R(angle) * local + pos.
    pub angle_deg: f64,
    pub pos: V2,
    /// World-coordinate shape.
    pub shape: Shape,
}

impl Placed {
    /// Builds a placement from the item's local shape (as given in the input) and a pose.
    pub fn new(item: usize, set_id: u32, local: &Shape, angle_deg: f64, pos: V2) -> Placed {
        Placed { item, set_id, angle_deg, pos, shape: local.transformed(cos_sin_deg(angle_deg), pos) }
    }
    /// Builds a placement from an already rotated local shape (R(angle) * local) and a translation.
    pub fn from_rotated(item: usize, set_id: u32, rotated: &Shape, angle_deg: f64, pos: V2) -> Placed {
        Placed { item, set_id, angle_deg, pos, shape: rotated.translated(pos) }
    }
}

#[derive(Clone, Debug)]
pub struct Layout {
    pub l: f64,
    pub w: f64,
    pub placed: Vec<Placed>,
    cell: f64,
    nx: usize,
    ny: usize,
    buckets: Vec<Vec<u32>>,
}

impl Layout {
    pub fn new(l: f64, w: f64) -> Layout {
        Layout::with_cell(l, w, 100.0)
    }

    pub fn with_cell(l: f64, w: f64, cell: f64) -> Layout {
        let nx = ((l / cell).ceil() as usize).max(1) + 1;
        let ny = ((w / cell).ceil() as usize).max(1) + 1;
        Layout { l, w, placed: Vec::new(), cell, nx, ny, buckets: vec![Vec::new(); nx * ny] }
    }

    #[inline]
    pub fn len(&self) -> usize {
        self.placed.len()
    }
    #[inline]
    pub fn is_empty(&self) -> bool {
        self.placed.is_empty()
    }

    fn cell_range(&self, b: &Aabb) -> (usize, usize, usize, usize) {
        let cx = |x: f64| -> usize { ((x / self.cell).floor().max(0.0) as usize).min(self.nx - 1) };
        let cy = |y: f64| -> usize { ((y / self.cell).floor().max(0.0) as usize).min(self.ny - 1) };
        (cx(b.x0), cy(b.y0), cx(b.x1), cy(b.y1))
    }

    fn bucket_insert(&mut self, idx: u32, b: &Aabb) {
        let (i0, j0, i1, j1) = self.cell_range(b);
        for j in j0..=j1 {
            for i in i0..=i1 {
                self.buckets[j * self.nx + i].push(idx);
            }
        }
    }

    fn bucket_remove(&mut self, idx: u32, b: &Aabb) {
        let (i0, j0, i1, j1) = self.cell_range(b);
        for j in j0..=j1 {
            for i in i0..=i1 {
                let v = &mut self.buckets[j * self.nx + i];
                if let Some(k) = v.iter().position(|&e| e == idx) {
                    v.swap_remove(k);
                }
            }
        }
    }

    /// Adds a placement (no validity check) and returns its index.
    pub fn add(&mut self, p: Placed) -> usize {
        let idx = self.placed.len();
        let b = p.shape.aabb();
        self.bucket_insert(idx as u32, &b);
        self.placed.push(p);
        idx
    }

    /// Removes placement `idx` (swap-remove: the last placement takes index `idx`).
    pub fn remove(&mut self, idx: usize) -> Placed {
        let last = self.placed.len() - 1;
        let b = self.placed[idx].shape.aabb();
        self.bucket_remove(idx as u32, &b);
        if idx != last {
            let bl = self.placed[last].shape.aabb();
            self.bucket_remove(last as u32, &bl);
            self.bucket_insert(idx as u32, &bl);
        }
        self.placed.swap_remove(idx)
    }

    /// Removes placements until `n` remain (from the end, so earlier indices are unchanged).
    pub fn truncate(&mut self, n: usize) {
        while self.placed.len() > n {
            let idx = self.placed.len() - 1;
            self.remove(idx);
        }
    }

    /// Indices of placements whose boxes overlap `b` (sorted, unique).
    pub fn query(&self, b: &Aabb, out: &mut Vec<u32>) {
        out.clear();
        let (i0, j0, i1, j1) = self.cell_range(b);
        for j in j0..=j1 {
            for i in i0..=i1 {
                out.extend_from_slice(&self.buckets[j * self.nx + i]);
            }
        }
        out.sort_unstable();
        out.dedup();
        out.retain(|&k| self.placed[k as usize].shape.aabb().overlaps(b));
    }

    /// Inside [0, L] x [0, W] (1e-9 mm tolerance; checker.py allows 1e-6).
    pub fn inside_sheet(&self, s: &Shape) -> bool {
        let b = s.aabb();
        b.x0 >= -1e-9 && b.y0 >= -1e-9 && b.x1 <= self.l + 1e-9 && b.y1 <= self.w + 1e-9
    }

    /// Smallest distance from `s` to any placed piece, or some value >= `cap` if none is closer.
    pub fn min_gap(&self, s: &Shape, cap: f64) -> f64 {
        let mut near = Vec::new();
        self.query(&s.aabb().expand(cap), &mut near);
        let mut best = cap;
        for k in near {
            let d = shape_dist(s, &self.placed[k as usize].shape, best);
            if d < best {
                best = d;
            }
        }
        best
    }

    /// Exact test: inside the sheet and at least [`GAP_VALID`] from every placed piece.
    pub fn can_place(&self, s: &Shape) -> bool {
        if !self.inside_sheet(s) {
            return false;
        }
        let mut near = Vec::new();
        self.query(&s.aabb().expand(GAP), &mut near);
        near.iter().all(|&k| separated(s, &self.placed[k as usize].shape, GAP_VALID))
    }

    /// How far `s` can move along the unit direction `d` (up to `t_max`) before it touches the sheet
    /// border or comes within [`GAP`] of a placed piece (see [`first_contact`]). `s` must be valid.
    pub fn push_limit(&self, s: &Shape, d: V2, t_max: f64) -> f64 {
        let b = s.aabb();
        let mut t = t_max;
        if d.x < 0.0 {
            t = t.min(b.x0 / -d.x);
        } else if d.x > 0.0 {
            t = t.min((self.l - b.x1) / d.x);
        }
        if d.y < 0.0 {
            t = t.min(b.y0 / -d.y);
        } else if d.y > 0.0 {
            t = t.min((self.w - b.y1) / d.y);
        }
        let mut t = t.max(0.0);
        if t <= 0.0 {
            return 0.0;
        }
        let mut near = Vec::new();
        self.query(&b.swept(d, 0.0, t).expand(GAP), &mut near);
        for k in near {
            let tk = first_contact(s, &self.placed[k as usize].shape, d, t);
            if tk < t {
                t = tk;
                if t <= 0.0 {
                    return 0.0;
                }
            }
        }
        t
    }

    /// Right-most x of all placed pieces (0 when empty).
    pub fn max_x(&self) -> f64 {
        self.placed.iter().map(|p| p.shape.aabb().x1).fold(0.0, f64::max)
    }

    /// Full exact check of the whole layout: every piece inside the sheet and every nearby pair at
    /// least [`GAP_VALID`] apart. Returns the smallest pair distance found (or `f64::INFINITY`).
    pub fn self_check(&self) -> Result<f64, String> {
        let mut min_d = f64::INFINITY;
        let mut near = Vec::new();
        for (i, p) in self.placed.iter().enumerate() {
            if !self.inside_sheet(&p.shape) {
                return Err(format!("piece {i} (item {}) is outside the sheet: {:?}", p.item, p.shape.aabb()));
            }
            // a wider query than GAP so the reported minimum also covers pairs just above GAP
            self.query(&p.shape.aabb().expand(2.0 * GAP), &mut near);
            for &k in &near {
                let k = k as usize;
                if k <= i {
                    continue;
                }
                let d = shape_dist(&p.shape, &self.placed[k].shape, 10.0);
                if d < min_d {
                    min_d = d;
                }
                if d < GAP_VALID {
                    return Err(format!("pieces {i} and {k} are {d:.9} mm apart (< {GAP_VALID})"));
                }
            }
        }
        Ok(min_d)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sq(s: f64) -> Shape {
        Shape::Poly(Polygon::from_xy(&[[0.0, 0.0], [s, 0.0], [s, s], [0.0, s]]))
    }

    #[test]
    fn add_query_remove() {
        let mut lay = Layout::with_cell(1000.0, 500.0, 50.0);
        let a = Placed::new(0, 0, &sq(10.0), 0.0, V2::new(10.0, 10.0));
        let b = Placed::new(0, 1, &sq(10.0), 0.0, V2::new(300.0, 200.0));
        let c = Placed::new(0, 2, &sq(10.0), 90.0, V2::new(600.0, 100.0));
        lay.add(a);
        lay.add(b);
        lay.add(c);
        let mut out = Vec::new();
        lay.query(&Aabb { x0: 0.0, y0: 0.0, x1: 400.0, y1: 400.0 }, &mut out);
        assert_eq!(out, vec![0, 1]);
        lay.remove(0); // c moves to index 0
        lay.query(&Aabb { x0: 500.0, y0: 0.0, x1: 700.0, y1: 400.0 }, &mut out);
        assert_eq!(out, vec![0]);
        assert_eq!(lay.placed[0].set_id, 2);
        lay.truncate(1);
        assert_eq!(lay.len(), 1);
        assert!(lay.self_check().is_ok());
    }

    #[test]
    fn can_place_and_push_bottom_left() {
        let mut lay = Layout::new(200.0, 100.0);
        let s = sq(20.0);
        // first square pushed into the bottom-left corner
        let mut p = s.translated(V2::new(100.0, 50.0));
        let t = lay.push_limit(&p, V2::new(-1.0, 0.0), 1e9);
        p = p.translated(V2::new(-t, 0.0));
        let t = lay.push_limit(&p, V2::new(0.0, -1.0), 1e9);
        p = p.translated(V2::new(0.0, -t));
        assert!((p.aabb().x0).abs() < 1e-12 && (p.aabb().y0).abs() < 1e-12);
        lay.add(Placed { item: 0, set_id: 0, angle_deg: 0.0, pos: V2::new(0.0, 0.0), shape: p });
        // second square pushed left stops at GAP from the first one
        let mut q = s.translated(V2::new(150.0, 0.0));
        assert!(lay.can_place(&q));
        let t = lay.push_limit(&q, V2::new(-1.0, 0.0), 1e9);
        q = q.translated(V2::new(-t, 0.0));
        assert!((q.aabb().x0 - (20.0 + GAP)).abs() < 1e-9);
        assert!(lay.can_place(&q));
        lay.add(Placed { item: 0, set_id: 1, angle_deg: 0.0, pos: V2::new(20.0 + GAP, 0.0), shape: q });
        let d = lay.self_check().unwrap();
        assert!((d - GAP).abs() < 1e-9);
        // overlapping or outside placements are refused
        assert!(!lay.can_place(&s.translated(V2::new(5.0, 5.0))));
        assert!(!lay.can_place(&s.translated(V2::new(190.0, 0.0))));
    }
}
