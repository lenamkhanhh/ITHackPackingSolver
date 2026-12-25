//! Two-level u64 bit-grid occupancy for fast candidate search (Stage 1; owner: bitgrid task).
//!
//! CONTRACT (keep these names and signatures; add helpers freely; see `CONTRACTS.md`):
//!
//! * Bit (ix, iy) covers world [ix*cell, (ix+1)*cell) x [iy*cell, (iy+1)*cell); rows are `words`
//!   u64 long, bit b of word k is ix = 64k + b.
//! * Obstacles are marked CONSERVATIVELY: every cell that meets (shape (+) disk(dilate)) is set.
//!   Piece masks are conservative too: every cell the shape meets is set. So a zero AND at a shift
//!   proves the shifted piece is at least `dilate` from every marked obstacle (sound, never optimistic).
//! * A mask is built for the shape translated so that its box minimum is at (0, 0); placing mask cell
//!   (0, 0) at grid cell (ix, iy) means the translation `(ix*cell, iy*cell) - shape.aabb().min`.
//! * Positions whose exact box would leave [0, L] x [0, W] are never returned.
//! * The grid only proposes; exact f64 validity and snapping are done by `layout`/`snap`.
//!
//! Implementation notes (this file):
//!
//! * `nx = ceil(L / cell)`, `ny = ceil(W / cell)`, `words = nx / 64 + 1`. The bits of every row at
//!   x >= nx (padding, at least one bit) are set, so a ring or mask that leaves the grid reads as blocked.
//!   Rows are stored for iy in 0..ny only.
//! * Cells are treated as CLOSED boxes: a cell that merely touches a shape counts as meeting it. Every
//!   raster adds [`RASTER_EPS`] to the dilation, which also absorbs f64 rounding in the translations.
//! * `fits` is a word-level AND of shifted mask rows. `candidates` scans one grid row of positions at a
//!   time: for every run of set bits of a mask row, the bad x positions are the grid row dilated by the
//!   run length (log-step shift-or), and the free positions are what is left after all mask rows; the
//!   mask rows are visited in a coarse-to-fine order and the scan of a grid row stops as soon as no
//!   position is left. BottomLeft additionally bounds x by the worst candidate kept so far.
//! * A position has contact > 0 exactly when one of its 8 neighbouring positions (or the border) does
//!   not fit, so `Score::Contact` evaluates the ring only on the boundary of the free region.
//! * `TwoLevel::find` only returns positions that fit the FINE grid and the exact sheet box, so its
//!   soundness never depends on the coarse grid.

use crate::geom::*;

/// Extra dilation in every raster (mm): makes touching cells count and absorbs f64 noise.
pub const RASTER_EPS: f64 = 1e-6;

#[derive(Clone, Debug)]
pub struct BitGrid {
    pub cell: f64,
    pub nx: usize,
    pub ny: usize,
    pub words: usize,
    pub bits: Vec<u64>,
}

#[derive(Clone, Debug)]
pub struct Mask {
    /// Width / height in cells.
    pub w: usize,
    pub h: usize,
    /// Bit rows (row 0 = lowest y), each `ceil(w / 64)` words.
    pub rows: Vec<Vec<u64>>,
    /// Exact box of the shape the mask was built from (before the shift to (0, 0)).
    pub src_aabb: Aabb,
    pub cell: f64,
}

/// Candidate position: grid cell of the mask origin, world translation for the shape, and a score
/// (lower is better).
#[derive(Clone, Copy, Debug)]
pub struct Cand {
    pub ix: usize,
    pub iy: usize,
    pub t: V2,
    pub score: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Score {
    /// Smallest x, then smallest y.
    BottomLeft,
    /// Most occupied cells in the 1-cell ring around the mask, then smallest x.
    Contact,
}

// ------------------------------------------------------------------------------------------------
// Bit helpers
// ------------------------------------------------------------------------------------------------

/// Sets bits i0..=i1 of a row (i1 must be inside the row).
#[inline]
fn set_range(row: &mut [u64], i0: usize, i1: usize) {
    let (w0, w1) = (i0 >> 6, i1 >> 6);
    let m0 = !0u64 << (i0 & 63);
    let m1 = !0u64 >> (63 - (i1 & 63));
    if w0 == w1 {
        row[w0] |= m0 & m1;
    } else {
        row[w0] |= m0;
        for w in &mut row[w0 + 1..w1] {
            *w = !0;
        }
        row[w1] |= m1;
    }
}

/// 64 bits of `row` starting at bit position `bit` (zero past the end).
#[inline]
fn word_at(row: &[u64], bit: usize) -> u64 {
    let q = bit >> 6;
    let s = (bit & 63) as u32;
    let lo = if q < row.len() { row[q] } else { 0 };
    if s == 0 {
        lo
    } else {
        let hi = if q + 1 < row.len() { row[q + 1] } else { 0 };
        (lo >> s) | (hi << (64 - s))
    }
}

/// `tmp |= tmp >> sh` (bit shift towards bit 0 across words), in place.
#[inline]
fn shr_or(tmp: &mut [u64], sh: usize) {
    let q = sh >> 6;
    let s = (sh & 63) as u32;
    let n = tmp.len();
    for i in 0..n {
        let a = if i + q < n { tmp[i + q] } else { 0 };
        let v = if s == 0 {
            a
        } else {
            let b = if i + q + 1 < n { tmp[i + q + 1] } else { 0 };
            (a >> s) | (b << (64 - s))
        };
        tmp[i] |= v;
    }
}

/// First bit index >= `from` whose value equals `want_set`, or `limit` when there is none below it.
fn next_bit(row: &[u64], from: usize, want_set: bool, limit: usize) -> usize {
    let mut q = from >> 6;
    if q >= row.len() {
        return limit;
    }
    let get = |w: u64| if want_set { w } else { !w };
    let mut v = get(row[q]) & (!0u64 << (from & 63));
    loop {
        if v != 0 {
            return ((q << 6) + v.trailing_zeros() as usize).min(limit);
        }
        q += 1;
        if q >= row.len() {
            return limit;
        }
        v = get(row[q]);
    }
}

/// Runs of set bits (start, length) of a row of `w` cells.
fn row_runs(row: &[u64], w: usize) -> Vec<(u32, u32)> {
    let mut out = Vec::new();
    let mut x = 0;
    while x < w {
        let s = next_bit(row, x, true, w);
        if s >= w {
            break;
        }
        let e = next_bit(row, s, false, w);
        out.push((s as u32, (e - s) as u32));
        x = e;
    }
    out
}

// ------------------------------------------------------------------------------------------------
// Conservative rasterisation
// ------------------------------------------------------------------------------------------------

/// x extent of the segment a-b clipped to the strip ya <= y <= yb.
#[inline]
fn seg_strip(a: V2, b: V2, ya: f64, yb: f64) -> Option<(f64, f64)> {
    let dy = b.y - a.y;
    if dy == 0.0 {
        if a.y >= ya && a.y <= yb {
            return Some((a.x.min(b.x), a.x.max(b.x)));
        }
        return None;
    }
    let t0 = (ya - a.y) / dy;
    let t1 = (yb - a.y) / dy;
    let (lo, hi) = if t0 < t1 { (t0, t1) } else { (t1, t0) };
    let lo = lo.max(0.0);
    let hi = hi.min(1.0);
    if lo > hi {
        return None;
    }
    let dx = b.x - a.x;
    let x0 = a.x + dx * lo;
    let x1 = a.x + dx * hi;
    Some((x0.min(x1), x0.max(x1)))
}

/// x extent of the disk (c, r) clipped to the strip.
#[inline]
fn disk_strip(c: V2, r: f64, ya: f64, yb: f64) -> Option<(f64, f64)> {
    let dy = if c.y < ya {
        ya - c.y
    } else if c.y > yb {
        c.y - yb
    } else {
        0.0
    };
    if dy > r {
        return None;
    }
    let h = (r * r - dy * dy).max(0.0).sqrt();
    Some((c.x - h, c.x + h))
}

#[inline]
fn merge(lo: &mut f64, hi: &mut f64, e: Option<(f64, f64)>) {
    if let Some((a, b)) = e {
        if a < *lo {
            *lo = a;
        }
        if b > *hi {
            *hi = b;
        }
    }
}

/// x extent of the capsule (segment p-q grown by d) inside the strip. The capsule is convex, so the
/// extent of its union decomposition (two disks, one rectangle) is exact.
fn capsule_strip(p: V2, q: V2, d: f64, ya: f64, yb: f64) -> Option<(f64, f64)> {
    let (mut lo, mut hi) = (f64::INFINITY, f64::NEG_INFINITY);
    merge(&mut lo, &mut hi, disk_strip(p, d, ya, yb));
    merge(&mut lo, &mut hi, disk_strip(q, d, ya, yb));
    let e = q - p;
    let l = e.norm();
    if l > 0.0 {
        let n = V2::new(-e.y / l * d, e.x / l * d);
        let (a1, a2, b1, b2) = (p + n, q + n, p - n, q - n);
        merge(&mut lo, &mut hi, seg_strip(a1, a2, ya, yb));
        merge(&mut lo, &mut hi, seg_strip(b1, b2, ya, yb));
        merge(&mut lo, &mut hi, seg_strip(a1, b1, ya, yb));
        merge(&mut lo, &mut hi, seg_strip(a2, b2, ya, yb));
    }
    if lo <= hi {
        Some((lo, hi))
    } else {
        None
    }
}

/// Target of a rasterisation: `ny` rows of `words` u64, `nx` valid cells per row.
struct Raster<'a> {
    bits: &'a mut [u64],
    words: usize,
    nx: usize,
    ny: usize,
    cell: f64,
}

impl Raster<'_> {
    #[inline]
    fn row_range(&self, ylo: f64, yhi: f64) -> Option<(usize, usize)> {
        let i0 = (ylo / self.cell).floor().max(0.0);
        let i1 = (yhi / self.cell).floor();
        if i1 < 0.0 || i0 >= self.ny as f64 {
            return None;
        }
        let i1 = i1.min((self.ny - 1) as f64);
        if i0 > i1 {
            return None;
        }
        Some((i0 as usize, i1 as usize))
    }

    #[inline]
    fn fill_x(&mut self, iy: usize, xlo: f64, xhi: f64) {
        let a = (xlo / self.cell).floor().max(0.0);
        let b = (xhi / self.cell).floor();
        if b < 0.0 || a >= self.nx as f64 {
            return;
        }
        let b = b.min((self.nx - 1) as f64);
        if a > b {
            return;
        }
        let row = &mut self.bits[iy * self.words..(iy + 1) * self.words];
        set_range(row, a as usize, b as usize);
    }

    /// Marks every cell meeting the capsule (p, q, d).
    fn capsule(&mut self, p: V2, q: V2, d: f64) {
        let Some((r0, r1)) = self.row_range(p.y.min(q.y) - d, p.y.max(q.y) + d) else { return };
        for iy in r0..=r1 {
            let ya = iy as f64 * self.cell;
            let yb = ya + self.cell;
            if let Some((xl, xh)) = capsule_strip(p, q, d, ya, yb) {
                self.fill_x(iy, xl, xh);
            }
        }
    }

    fn disk(&mut self, c: V2, r: f64) {
        let Some((r0, r1)) = self.row_range(c.y - r, c.y + r) else { return };
        for iy in r0..=r1 {
            let ya = iy as f64 * self.cell;
            if let Some((xl, xh)) = disk_strip(c, r, ya, ya + self.cell) {
                self.fill_x(iy, xl, xh);
            }
        }
    }

    /// Marks every cell meeting `s` grown by `d` (d already includes [`RASTER_EPS`]).
    fn shape(&mut self, s: &Shape, d: f64) {
        match s {
            Shape::Circle(c) => self.disk(c.c, c.r + d),
            Shape::Poly(poly) => {
                let n = poly.pts.len();
                if n == 0 {
                    return;
                }
                // boundary band: every cell within d of an edge
                for i in 0..n {
                    let (p, q) = poly.edge(i);
                    self.capsule(p, q, d);
                }
                // interior: a cell that meets the polygon but no edge band lies entirely inside, so
                // its centre is inside
                let b = poly.aabb;
                let Some((r0, r1)) = self.row_range(b.y0, b.y1) else { return };
                let mut xs: Vec<f64> = Vec::with_capacity(16);
                for iy in r0..=r1 {
                    let yc = (iy as f64 + 0.5) * self.cell;
                    xs.clear();
                    let mut j = n - 1;
                    for i in 0..n {
                        let (pi, pj) = (poly.pts[i], poly.pts[j]);
                        if (pi.y > yc) != (pj.y > yc) {
                            xs.push(pi.x + (yc - pi.y) * (pj.x - pi.x) / (pj.y - pi.y));
                        }
                        j = i;
                    }
                    xs.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
                    for pair in xs.chunks_exact(2) {
                        let a = (pair[0] / self.cell - 0.5).ceil().max(0.0);
                        let b = (pair[1] / self.cell - 0.5).floor().min((self.nx - 1) as f64);
                        if a <= b {
                            let row = &mut self.bits[iy * self.words..(iy + 1) * self.words];
                            set_range(row, a as usize, b as usize);
                        }
                    }
                }
            }
        }
    }
}

/// Conservative raster of `s` shifted so that its box minimum is at (0, 0).
pub fn rasterize(s: &Shape, cell: f64) -> Mask {
    let b = s.aabb();
    let shifted = s.translated(V2::new(-b.x0, -b.y0));
    let w = ((b.width() + RASTER_EPS) / cell).floor() as usize + 1;
    let h = ((b.height() + RASTER_EPS) / cell).floor() as usize + 1;
    let words = (w + 63) / 64;
    let mut buf = vec![0u64; words * h];
    Raster { bits: &mut buf, words, nx: w, ny: h, cell }.shape(&shifted, RASTER_EPS);
    let rows = buf.chunks(words).map(|r| r.to_vec()).collect();
    Mask { w, h, rows, src_aabb: b, cell }
}

/// Ring mask: the cells within Chebyshev distance 1 of the mask but not in it. Its frame is the mask
/// frame shifted by (+1, +1), so it is (w + 2) x (h + 2) cells and its origin cell is mask cell (-1, -1).
fn ring_of(m: &Mask) -> Mask {
    let (w, h) = (m.w + 2, m.h + 2);
    let words = (w + 63) / 64;
    // dilated rows (in ring frame) of every mask row, and the mask rows themselves in ring frame
    let mut base: Vec<Vec<u64>> = Vec::with_capacity(m.h);
    let mut dil: Vec<Vec<u64>> = Vec::with_capacity(m.h);
    for row in &m.rows {
        let mut b = vec![0u64; words];
        for (k, &v) in row.iter().enumerate() {
            // shift left by one bit into the ring frame
            b[k] |= v << 1;
            if k + 1 < words {
                b[k + 1] |= v >> 63;
            }
        }
        let mut d = b.clone();
        for k in 0..words {
            d[k] |= b[k] << 1;
            if k > 0 {
                d[k] |= b[k - 1] >> 63;
            }
            d[k] |= b[k] >> 1;
            if k + 1 < words {
                d[k] |= b[k + 1] << 63;
            }
        }
        base.push(b);
        dil.push(d);
    }
    let mut rows = Vec::with_capacity(h);
    for r in 0..h {
        let mut out = vec![0u64; words];
        for b in r.saturating_sub(2)..=r {
            if b < m.h {
                for k in 0..words {
                    out[k] |= dil[b][k];
                }
            }
        }
        if r >= 1 && r - 1 < m.h {
            for k in 0..words {
                out[k] &= !base[r - 1][k];
            }
        }
        rows.push(out);
    }
    Mask { w, h, rows, src_aabb: m.src_aabb, cell: m.cell }
}

// ------------------------------------------------------------------------------------------------
// Mask runs (scan structure)
// ------------------------------------------------------------------------------------------------

struct RunMask {
    /// Runs per mask row.
    runs: Vec<Vec<(u32, u32)>>,
    /// Rows with at least one run, in the order they are tested (ends first, then bisection).
    order: Vec<usize>,
}

impl RunMask {
    fn new(m: &Mask) -> RunMask {
        let runs: Vec<Vec<(u32, u32)>> = m.rows.iter().map(|r| row_runs(r, m.w)).collect();
        let mut order = Vec::with_capacity(m.h);
        if m.h > 0 {
            order.push(0);
            if m.h > 1 {
                order.push(m.h - 1);
            }
            let mut q = std::collections::VecDeque::new();
            q.push_back((0usize, m.h - 1));
            while let Some((lo, hi)) = q.pop_front() {
                if hi - lo > 1 {
                    let mid = (lo + hi) / 2;
                    order.push(mid);
                    q.push_back((lo, mid));
                    q.push_back((mid, hi));
                }
            }
        }
        order.retain(|&r| !runs[r].is_empty());
        RunMask { runs, order }
    }
}

// ------------------------------------------------------------------------------------------------
// BitGrid
// ------------------------------------------------------------------------------------------------

/// Largest index i with i * cell <= room, or None when room < 0.
fn max_index(room: f64, cell: f64) -> Option<usize> {
    if room < 0.0 {
        return None;
    }
    let mut i = (room / cell).floor() as usize;
    while i > 0 && i as f64 * cell > room {
        i -= 1;
    }
    Some(i)
}

impl BitGrid {
    pub fn new(l: f64, w: f64, cell: f64) -> BitGrid {
        let nx = ((l / cell).ceil() as usize).max(1);
        let ny = ((w / cell).ceil() as usize).max(1);
        let words = nx / 64 + 1;
        let mut bits = vec![0u64; ny * words];
        // padding bits (x >= nx) read as blocked
        for row in bits.chunks_mut(words) {
            set_range(row, nx, words * 64 - 1);
        }
        BitGrid { cell, nx, ny, words, bits }
    }

    #[inline]
    fn row(&self, iy: usize) -> &[u64] {
        &self.bits[iy * self.words..(iy + 1) * self.words]
    }

    /// Marks every cell that meets `s` grown by `dilate` (conservative).
    pub fn mark_shape(&mut self, s: &Shape, dilate: f64) {
        let (words, nx, ny, cell) = (self.words, self.nx, self.ny, self.cell);
        Raster { bits: &mut self.bits, words, nx, ny, cell }.shape(s, dilate.max(0.0) + RASTER_EPS);
    }

    /// True when the mask with its origin at (ix, iy) hits no set cell and stays on the grid.
    pub fn fits(&self, m: &Mask, ix: usize, iy: usize) -> bool {
        if ix + m.w > self.nx || iy + m.h > self.ny {
            return false;
        }
        let q = ix >> 6;
        let s = (ix & 63) as u32;
        for r in 0..m.h {
            let g = self.row(iy + r);
            for (k, &mw) in m.rows[r].iter().enumerate() {
                if mw == 0 {
                    continue;
                }
                let j = q + k;
                let mut hit = g[j] & (mw << s);
                if s > 0 {
                    let c = mw >> (64 - s);
                    if c != 0 {
                        hit |= g[j + 1] & c;
                    }
                }
                if hit != 0 {
                    return false;
                }
            }
        }
        true
    }

    /// Free positions ix <= `lim` of grid row `iy` (mask origin row) as bits in `cand`; returns the
    /// word range [wlo, whi) that may still hold set bits (words outside it are not valid).
    fn scan_row(&self, rm: &RunMask, iy: usize, lim: usize, cand: &mut [u64], tmp: &mut Vec<u64>) -> (usize, usize) {
        let nwp = lim / 64 + 1;
        for c in cand[..nwp].iter_mut() {
            *c = !0;
        }
        if lim & 63 != 63 {
            cand[nwp - 1] = !0u64 >> (63 - (lim & 63));
        }
        self.scan_core(rm, iy, cand, 0, nwp, tmp)
    }

    /// Core of [`BitGrid::scan_row`]: `cand[wlo..whi]` holds the positions still to be tested (words
    /// outside the window are ignored); on return the surviving positions are the set bits of the
    /// returned window (words outside it are not valid).
    fn scan_core(&self, rm: &RunMask, iy: usize, cand: &mut [u64], wlo: usize, whi: usize, tmp: &mut Vec<u64>) -> (usize, usize) {
        let (mut wlo, mut whi) = (wlo, whi);
        for &r in &rm.order {
            let g = self.row(iy + r);
            for &(a0, len) in &rm.runs[r] {
                let (a0, len) = (a0 as usize, len as usize);
                let span = whi - wlo;
                let n = span + ((len - 1) >> 6) + 1;
                tmp.clear();
                let b0 = 64 * wlo + a0;
                for j in 0..n {
                    tmp.push(word_at(g, b0 + 64 * j));
                }
                // tmp = OR over j in 0..len of (window >> j)
                let mut cover = 1usize;
                while cover * 2 <= len {
                    shr_or(tmp, cover);
                    cover *= 2;
                }
                if cover < len {
                    shr_or(tmp, len - cover);
                }
                for i in 0..span {
                    cand[wlo + i] &= !tmp[i];
                }
                while whi > wlo && cand[whi - 1] == 0 {
                    whi -= 1;
                }
                while wlo < whi && cand[wlo] == 0 {
                    wlo += 1;
                }
                if wlo >= whi {
                    return (0, 0);
                }
            }
        }
        (wlo, whi)
    }

    /// Number of set cells in the ring mask when its origin is at (ix, iy) (the ring's own frame
    /// starts one cell below/left of the mask origin). Cells off the grid count as set.
    fn contact_count(&self, ring: &Mask, ix: usize, iy: usize) -> usize {
        let mut cnt = 0usize;
        for r in 0..ring.h {
            let gy = iy as isize - 1 + r as isize;
            let row = &ring.rows[r];
            if gy < 0 || gy >= self.ny as isize {
                cnt += row.iter().map(|w| w.count_ones() as usize).sum::<usize>();
                continue;
            }
            let g = self.row(gy as usize);
            let (gx0, skip) = if ix == 0 { (0usize, true) } else { (ix - 1, false) };
            if skip {
                cnt += (row[0] & 1) as usize;
            }
            for k in 0..row.len() {
                let mw = if skip {
                    let hi = if k + 1 < row.len() { row[k + 1] } else { 0 };
                    (row[k] >> 1) | (hi << 63)
                } else {
                    row[k]
                };
                if mw != 0 {
                    cnt += (word_at(g, gx0 + 64 * k) & mw).count_ones() as usize;
                }
            }
        }
        cnt
    }

    fn make_cand(&self, m: &Mask, ix: usize, iy: usize, score: f64) -> Cand {
        let x = ix as f64 * self.cell;
        let y = iy as f64 * self.cell;
        Cand { ix, iy, t: V2::new(x - m.src_aabb.x0, y - m.src_aabb.y0), score }
    }

    /// Up to `k` best free positions for the mask (exact sheet bounds respected), best first.
    pub fn candidates(&self, m: &Mask, sheet_l: f64, sheet_w: f64, k: usize, score: Score) -> Vec<Cand> {
        if k == 0 || m.w == 0 || m.h == 0 || m.w > self.nx || m.h > self.ny {
            return Vec::new();
        }
        debug_assert!((m.cell - self.cell).abs() < 1e-12);
        let dom_x = self.nx - m.w;
        let dom_y = self.ny - m.h;
        let Some(ex_x) = max_index(sheet_l - m.src_aabb.width(), self.cell) else { return Vec::new() };
        let Some(ex_y) = max_index(sheet_w - m.src_aabb.height(), self.cell) else { return Vec::new() };
        let lim_x = dom_x.min(ex_x);
        let lim_y = dom_y.min(ex_y);
        let rm = RunMask::new(m);
        match score {
            Score::BottomLeft => self.candidates_bl(m, &rm, lim_x, lim_y, k),
            Score::Contact => self.candidates_contact(m, &rm, dom_x, dom_y, lim_x, lim_y, k, sheet_l),
        }
    }

    fn candidates_bl(&self, m: &Mask, rm: &RunMask, lim_x: usize, lim_y: usize, k: usize) -> Vec<Cand> {
        let mut best: Vec<(usize, usize)> = Vec::with_capacity(k + 1);
        let mut cand = vec![0u64; lim_x / 64 + 1];
        let mut tmp = Vec::new();
        for iy in 0..=lim_y {
            let mut lim = lim_x;
            if best.len() >= k {
                let worst = best[k - 1].0;
                if worst == 0 {
                    break;
                }
                lim = lim.min(worst - 1);
            }
            let (wlo, whi) = self.scan_row(rm, iy, lim, &mut cand, &mut tmp);
            'row: for p in wlo..whi {
                let mut v = cand[p];
                while v != 0 {
                    let ix = p * 64 + v.trailing_zeros() as usize;
                    v &= v - 1;
                    if best.len() >= k && ix >= best[k - 1].0 {
                        break 'row;
                    }
                    let pos = best.partition_point(|e| *e < (ix, iy));
                    best.insert(pos, (ix, iy));
                    best.truncate(k);
                }
            }
        }
        best.into_iter()
            .map(|(ix, iy)| {
                let sc = ix as f64 * self.cell + iy as f64 * self.cell * 1e-7;
                self.make_cand(m, ix, iy, sc)
            })
            .collect()
    }

    #[allow(clippy::too_many_arguments)]
    fn candidates_contact(
        &self,
        m: &Mask,
        rm: &RunMask,
        dom_x: usize,
        dom_y: usize,
        lim_x: usize,
        lim_y: usize,
        k: usize,
        sheet_l: f64,
    ) -> Vec<Cand> {
        // F[iy] = positions that fit the grid (ignoring the exact sheet box), bits above dom_x clear
        let nwp = dom_x / 64 + 1;
        let mut free = vec![0u64; (dom_y + 1) * nwp];
        let mut cand = vec![0u64; nwp];
        let mut tmp = Vec::new();
        // Pre-filter: V[iy] = OR of the grid rows iy..iy+h (van Herk blocks of h rows). A position whose
        // w x h box holds no set cell is free without looking at the mask rows.
        let (w, h, words, ny) = (m.w, m.h, self.words, self.ny);
        let mut pre = vec![0u64; ny * words];
        let mut suf = vec![0u64; ny * words];
        for i in 0..ny {
            let src = self.row(i);
            for k in 0..words {
                pre[i * words + k] = if i % h == 0 { src[k] } else { pre[(i - 1) * words + k] | src[k] };
            }
        }
        for i in (0..ny).rev() {
            let src = self.row(i);
            for k in 0..words {
                suf[i * words + k] =
                    if i + 1 == ny || (i + 1) % h == 0 { src[k] } else { suf[(i + 1) * words + k] | src[k] };
            }
        }
        let mut dom_mask = vec![!0u64; nwp];
        if dom_x & 63 != 63 {
            dom_mask[nwp - 1] = !0u64 >> (63 - (dom_x & 63));
        }
        let mut vd = vec![0u64; words];
        let mut unknown = vec![0u64; nwp];
        for iy in 0..=dom_y {
            let (s, p) = (&suf[iy * words..(iy + 1) * words], &pre[(iy + h - 1) * words..(iy + h) * words]);
            for k in 0..words {
                vd[k] = s[k] | p[k];
            }
            // bit x of vd := any set cell in columns x..x+w of the window
            let mut cover = 1usize;
            while cover * 2 <= w {
                shr_or(&mut vd, cover);
                cover *= 2;
            }
            if cover < w {
                shr_or(&mut vd, w - cover);
            }
            let frow = &mut free[iy * nwp..(iy + 1) * nwp];
            let mut any_unknown = false;
            for k in 0..nwp {
                frow[k] = !vd[k] & dom_mask[k];
                unknown[k] = vd[k] & dom_mask[k];
                any_unknown |= unknown[k] != 0;
            }
            if !any_unknown {
                continue;
            }
            let mut k = 0;
            while k < nwp {
                if unknown[k] == 0 {
                    k += 1;
                    continue;
                }
                let s = k;
                while k < nwp && unknown[k] != 0 {
                    k += 1;
                }
                cand[s..k].copy_from_slice(&unknown[s..k]);
                let (wlo, whi) = self.scan_core(rm, iy, &mut cand, s, k, &mut tmp);
                for q in wlo..whi {
                    frow[q] |= cand[q];
                }
            }
        }
        let ring = ring_of(m);
        let zero = vec![0u64; nwp];
        // best: (count, ix, iy), sorted by (-count, ix, iy)
        let mut best: Vec<(usize, usize, usize)> = Vec::with_capacity(k + 1);
        let row_of = |iy: isize| -> &[u64] {
            if iy < 0 || iy > dom_y as isize {
                &zero
            } else {
                &free[iy as usize * nwp..(iy as usize + 1) * nwp]
            }
        };
        let left = |r: &[u64], p: usize| -> u64 { (r[p] << 1) | if p > 0 { r[p - 1] >> 63 } else { 0 } };
        let right = |r: &[u64], p: usize| -> u64 { (r[p] >> 1) | if p + 1 < nwp { r[p + 1] << 63 } else { 0 } };
        for iy in 0..=lim_y {
            let (a, b, c) = (row_of(iy as isize - 1), row_of(iy as isize), row_of(iy as isize + 1));
            for p in 0..nwp {
                let bw = b[p];
                if bw == 0 {
                    continue;
                }
                let r3 = |r: &[u64]| r[p] & left(r, p) & right(r, p);
                let all_free = r3(a) & r3(c) & left(b, p) & right(b, p);
                let mut v = bw & !all_free;
                while v != 0 {
                    let ix = p * 64 + v.trailing_zeros() as usize;
                    v &= v - 1;
                    if ix > lim_x {
                        break;
                    }
                    let cnt = self.contact_count(&ring, ix, iy);
                    let key = (usize::MAX - cnt, ix, iy);
                    if best.len() >= k {
                        let w = best[k - 1];
                        if key >= (usize::MAX - w.0, w.1, w.2) {
                            continue;
                        }
                    }
                    let pos = best.partition_point(|e| (usize::MAX - e.0, e.1, e.2) < key);
                    best.insert(pos, (cnt, ix, iy));
                    best.truncate(k);
                }
            }
        }
        best.into_iter()
            .map(|(cnt, ix, iy)| {
                let sc = contact_score(cnt, ix as f64 * self.cell, sheet_l);
                self.make_cand(m, ix, iy, sc)
            })
            .collect()
    }
}

/// Lower is better: more contact cells first, then smaller x (the x term stays below 0.5).
fn contact_score(count: usize, left: f64, sheet_l: f64) -> f64 {
    -(count as f64) + 0.5 * left / (sheet_l + 1.0)
}

// ------------------------------------------------------------------------------------------------
// TwoLevel
// ------------------------------------------------------------------------------------------------

/// Coarse grid (about 4 mm) for scanning plus fine grid (about 1 mm) to re-check and refine the best
/// coarse candidates near their position.
#[derive(Clone, Debug)]
pub struct TwoLevel {
    pub coarse: BitGrid,
    pub fine: BitGrid,
    pub l: f64,
    pub w: f64,
}

impl TwoLevel {
    pub fn new(l: f64, w: f64, coarse_cell: f64, fine_cell: f64) -> TwoLevel {
        TwoLevel { coarse: BitGrid::new(l, w, coarse_cell), fine: BitGrid::new(l, w, fine_cell), l, w }
    }

    /// Coarse cell max(4, ceil(sqrt(L*W/2.2e6))) mm (about 2.2 M coarse cells at most), fine cell 1 mm.
    pub fn auto(l: f64, w: f64) -> TwoLevel {
        let c = (l * w / 2.2e6).sqrt().ceil().max(4.0);
        TwoLevel::new(l, w, c, 1.0)
    }

    /// Marks a placed (world) shape in both grids with dilation `geom::GAP`.
    pub fn mark(&mut self, s: &Shape) {
        self.coarse.mark_shape(s, GAP);
        self.fine.mark_shape(s, GAP);
    }

    /// Up to `k` world translations for the shape `s` (rotated local shape, pose translation (0,0)),
    /// best first: coarse scan, then fine re-check / refinement around each coarse hit.
    ///
    /// Every returned position fits the fine grid and keeps the exact box inside [0, L] x [0, W].
    pub fn find(&self, s: &Shape, k: usize, score: Score) -> Vec<Cand> {
        if k == 0 {
            return Vec::new();
        }
        let mc = rasterize(s, self.coarse.cell);
        let coarse = self.coarse.candidates(&mc, self.l, self.w, 2 * k, score);
        self.refine(s, &coarse, k, score)
    }

    /// Fine re-check and local slide of coarse candidates (see [`TwoLevel::find`]).
    fn refine(&self, s: &Shape, coarse: &[Cand], k: usize, score: Score) -> Vec<Cand> {
        if coarse.is_empty() {
            return Vec::new();
        }
        let fc = self.fine.cell;
        let cc = self.coarse.cell;
        let mf = rasterize(s, fc);
        let b = s.aabb();
        let (bw, bh) = (b.width(), b.height());
        let ok = |ix: usize, iy: usize| -> bool {
            ix as f64 * fc + bw <= self.l && iy as f64 * fc + bh <= self.w && self.fine.fits(&mf, ix, iy)
        };
        // shortcut: the slide is limited to ~2 coarse cells per step run and 4 rounds (a staircase of
        // free fine cells longer than that is left to the exact snap); raise it if the raster tax matters
        let max_slide = (2.0 * cc / fc).ceil() as usize + 4;
        let ring = if score == Score::Contact { Some(ring_of(&mf)) } else { None };
        let mut out: Vec<Cand> = Vec::with_capacity(coarse.len());
        let mut seen: Vec<(usize, usize)> = Vec::with_capacity(coarse.len());
        for c in coarse {
            let mut fx = (c.ix as f64 * cc / fc).round() as usize;
            let mut fy = (c.iy as f64 * cc / fc).round() as usize;
            if !ok(fx, fy) {
                continue;
            }
            // local slide: the coarse hit is only conservative by about one coarse cell on each side
            for _ in 0..4 {
                let mut moved = false;
                let mut n = 0;
                while n < max_slide && fx > 0 && ok(fx - 1, fy) {
                    fx -= 1;
                    n += 1;
                    moved = true;
                }
                n = 0;
                while n < max_slide && fy > 0 && ok(fx, fy - 1) {
                    fy -= 1;
                    n += 1;
                    moved = true;
                }
                if !moved {
                    break;
                }
            }
            if seen.contains(&(fx, fy)) {
                continue;
            }
            seen.push((fx, fy));
            let sc = match &ring {
                Some(r) => contact_score(self.fine.contact_count(r, fx, fy), fx as f64 * fc, self.l),
                None => fx as f64 * fc + fy as f64 * fc * 1e-7,
            };
            out.push(self.fine.make_cand(&mf, fx, fy, sc));
        }
        out.sort_by(|a, b| a.score.partial_cmp(&b.score).unwrap_or(std::cmp::Ordering::Equal));
        out.truncate(k);
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::Instance;
    use crate::layout::{Layout, Placed};
    use std::path::Path;

    struct Rng(u64);
    impl Rng {
        fn next(&mut self) -> u64 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            self.0.wrapping_mul(0x2545F4914F6CDD1D)
        }
        fn f(&mut self) -> f64 {
            (self.next() >> 11) as f64 / (1u64 << 53) as f64
        }
        fn range(&mut self, a: f64, b: f64) -> f64 {
            a + (b - a) * self.f()
        }
        fn idx(&mut self, n: usize) -> usize {
            (self.next() % n as u64) as usize
        }
    }

    fn poly(xy: &[[f64; 2]]) -> Shape {
        Shape::Poly(Polygon::from_xy(xy))
    }

    fn dist_to_shape(p: V2, s: &Shape) -> f64 {
        match s {
            Shape::Circle(c) => ((p - c.c).norm() - c.r).max(0.0),
            Shape::Poly(pg) => {
                if pg.contains(p) {
                    return 0.0;
                }
                (0..pg.len()).map(|i| {
                    let (a, b) = pg.edge(i);
                    point_seg_dist2(p, a, b).sqrt()
                })
                .fold(f64::INFINITY, f64::min)
            }
        }
    }

    fn get(g: &BitGrid, ix: usize, iy: usize) -> bool {
        (g.bits[iy * g.words + (ix >> 6)] >> (ix & 63)) & 1 == 1
    }

    fn mget(m: &Mask, x: usize, y: usize) -> bool {
        (m.rows[y][x >> 6] >> (x & 63)) & 1 == 1
    }

    fn test_shapes() -> Vec<Shape> {
        vec![
            poly(&[[0.0, 0.0], [20.3, 0.0], [20.3, 13.7], [0.0, 13.7]]),
            poly(&[[0.0, 0.0], [31.7, 4.1], [9.9, 25.3]]),
            Shape::Circle(Circle { c: V2::new(0.0, 0.0), r: 11.37 }),
            // concave L with a thin spike
            poly(&[[0.0, 0.0], [30.0, 0.0], [30.0, 6.0], [6.0, 6.0], [6.0, 30.0], [0.0, 30.0], [3.0, 45.0]]),
        ]
    }

    #[test]
    fn raster_contains_every_cell_the_shape_meets() {
        let mut rng = Rng(0x1234_5678_9abc_def1);
        for cell in [1.0, 3.0, 4.0] {
            for dilate in [0.0, GAP] {
                for (si, s0) in test_shapes().iter().enumerate() {
                    let s = s0.translated(V2::new(40.123, 37.456));
                    let mut g = BitGrid::new(120.0, 120.0, cell);
                    g.mark_shape(&s, dilate);
                    let b = s.aabb().expand(dilate + 1.0);
                    let mut checked = 0usize;
                    for _ in 0..40_000 {
                        let p = V2::new(rng.range(b.x0, b.x1), rng.range(b.y0, b.y1));
                        if dist_to_shape(p, &s) <= dilate {
                            let (ix, iy) = ((p.x / cell).floor() as usize, (p.y / cell).floor() as usize);
                            assert!(get(&g, ix, iy), "shape {si} cell {cell} dilate {dilate}: point {p:?} cell ({ix},{iy}) unmarked");
                            checked += 1;
                        }
                    }
                    assert!(checked > 100);
                    // the raster is not absurdly fat: every set cell is within dilate + cell*sqrt(2) of the shape
                    for iy in 0..g.ny {
                        for ix in 0..g.nx {
                            if get(&g, ix, iy) && ix < g.nx && (ix as f64) * cell < 120.0 {
                                let c = V2::new((ix as f64 + 0.5) * cell, (iy as f64 + 0.5) * cell);
                                assert!(dist_to_shape(c, &s) <= dilate + cell * 0.7072 + 1e-6, "fat cell ({ix},{iy})");
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn mask_contains_every_cell_the_shape_meets() {
        let mut rng = Rng(77);
        for cell in [1.0, 4.0] {
            for (si, s) in test_shapes().iter().enumerate() {
                let m = rasterize(s, cell);
                let b = s.aabb();
                let sh = s.translated(V2::new(-b.x0, -b.y0));
                for _ in 0..20_000 {
                    let p = V2::new(rng.range(0.0, b.width()), rng.range(0.0, b.height()));
                    if dist_to_shape(p, &sh) <= 0.0 {
                        let (ix, iy) = ((p.x / cell).floor() as usize, (p.y / cell).floor() as usize);
                        assert!(ix < m.w && iy < m.h && mget(&m, ix, iy), "shape {si}: mask misses ({ix},{iy})");
                    }
                }
                // the first mask row and column are not empty (box minimum is touched)
                assert!(m.rows[0].iter().any(|&w| w != 0));
                assert!((0..m.h).any(|y| mget(&m, 0, y)));
            }
        }
    }

    fn random_grid(rng: &mut Rng, l: f64, w: f64, cell: f64, n_obst: usize) -> BitGrid {
        let mut g = BitGrid::new(l, w, cell);
        for _ in 0..n_obst {
            let (x, y) = (rng.range(0.0, l), rng.range(0.0, w));
            let s = if rng.idx(2) == 0 {
                Shape::Circle(Circle { c: V2::new(x, y), r: rng.range(2.0, 20.0) })
            } else {
                let (a, b) = (rng.range(3.0, 40.0), rng.range(3.0, 30.0));
                poly(&[[x, y], [x + a, y], [x + a, y + b], [x, y + b]])
            };
            g.mark_shape(&s, rng.range(0.0, 2.0));
        }
        g
    }

    fn naive_fits(g: &BitGrid, m: &Mask, ix: usize, iy: usize) -> bool {
        if ix + m.w > g.nx || iy + m.h > g.ny {
            return false;
        }
        for y in 0..m.h {
            for x in 0..m.w {
                if mget(m, x, y) && get(g, ix + x, iy + y) {
                    return false;
                }
            }
        }
        true
    }

    fn naive_contact(g: &BitGrid, m: &Mask, ix: usize, iy: usize) -> usize {
        let mut cnt = 0;
        for cy in -1..=(m.h as isize) {
            for cx in -1..=(m.w as isize) {
                let inside = cx >= 0 && cy >= 0 && (cx as usize) < m.w && (cy as usize) < m.h;
                if inside && mget(m, cx as usize, cy as usize) {
                    continue;
                }
                let near = (-1..=1).any(|dy| {
                    (-1..=1).any(|dx| {
                        let (x, y) = (cx + dx, cy + dy);
                        x >= 0 && y >= 0 && (x as usize) < m.w && (y as usize) < m.h && mget(m, x as usize, y as usize)
                    })
                });
                if !near {
                    continue;
                }
                let (gx, gy) = (ix as isize + cx, iy as isize + cy);
                if gx < 0 || gy < 0 || gx as usize >= g.nx || gy as usize >= g.ny || get(g, gx as usize, gy as usize) {
                    cnt += 1;
                }
            }
        }
        cnt
    }

    #[test]
    fn fits_and_candidates_match_brute_force() {
        let mut rng = Rng(2024);
        let shapes = test_shapes();
        for round in 0..24 {
            let (l, w, cell) = [(300.0, 200.0, 4.0), (420.0, 90.0, 3.0), (150.0, 150.0, 1.0)][round % 3];
            let g = random_grid(&mut rng, l, w, cell, 10 + round * 3);
            let s = shapes[rng.idx(shapes.len())].rotated_deg(rng.range(0.0, 360.0));
            let s = if rng.idx(3) == 0 { s.translated(V2::new(0.0, 0.0)) } else { s };
            let m = rasterize(&s, cell);
            let b = s.aabb();
            // fits vs naive at random and at free positions
            for _ in 0..300 {
                let (ix, iy) = (rng.idx(g.nx + 2), rng.idx(g.ny + 2));
                assert_eq!(g.fits(&m, ix, iy), naive_fits(&g, &m, ix, iy), "fits at ({ix},{iy})");
            }
            // brute-force list of all free positions inside the exact sheet box
            let mut all = Vec::new();
            for iy in 0..g.ny {
                for ix in 0..g.nx {
                    let (x, y) = (ix as f64 * cell, iy as f64 * cell);
                    if x + b.width() <= l && y + b.height() <= w && naive_fits(&g, &m, ix, iy) {
                        all.push((ix, iy));
                    }
                }
            }
            for k in [1usize, 3, 9] {
                let got = g.candidates(&m, l, w, k, Score::BottomLeft);
                let mut want = all.clone();
                want.sort();
                want.truncate(k);
                let got_pos: Vec<(usize, usize)> = got.iter().map(|c| (c.ix, c.iy)).collect();
                assert_eq!(got_pos, want, "round {round} BL k={k}");
                for c in &got {
                    assert!((c.t.x - (c.ix as f64 * cell - b.x0)).abs() < 1e-9);
                }

                let got = g.candidates(&m, l, w, k, Score::Contact);
                let mut want: Vec<(usize, usize, usize)> =
                    all.iter().map(|&(ix, iy)| (usize::MAX - naive_contact(&g, &m, ix, iy), ix, iy)).collect();
                want.sort();
                want.truncate(k);
                let want_pos: Vec<(usize, usize, usize)> = want.iter().map(|&(c, ix, iy)| (usize::MAX - c, ix, iy)).collect();
                // only positions with contact > 0 are proposed by the boundary scan: skip the zero-contact tail
                let want_pos: Vec<_> = want_pos.into_iter().filter(|e| e.0 > 0).collect();
                let got_pos: Vec<(usize, usize, usize)> =
                    got.iter().map(|c| (naive_contact(&g, &m, c.ix, c.iy), c.ix, c.iy)).collect();
                assert_eq!(got_pos, want_pos, "round {round} Contact k={k}");
            }
        }
    }

    #[test]
    fn empty_sheet_and_borders() {
        let g = BitGrid::new(100.0, 60.0, 4.0);
        let s = poly(&[[5.0, 5.0], [25.0, 5.0], [25.0, 25.0], [5.0, 25.0]]);
        let m = rasterize(&s, 4.0);
        let c = g.candidates(&m, 100.0, 60.0, 1, Score::BottomLeft);
        assert_eq!((c[0].ix, c[0].iy), (0, 0));
        assert!((c[0].t.x + 5.0).abs() < 1e-12);
        // a piece wider than the sheet has no position
        let big = poly(&[[0.0, 0.0], [101.0, 0.0], [101.0, 5.0], [0.0, 5.0]]);
        assert!(g.candidates(&rasterize(&big, 4.0), 100.0, 60.0, 3, Score::BottomLeft).is_empty());
        // contact: the best position hugs a corner
        let c = g.candidates(&m, 100.0, 60.0, 1, Score::Contact);
        assert_eq!((c[0].ix, c[0].iy), (0, 0));
    }

    fn dev_instance(name: &str) -> Instance {
        let p = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(name);
        Instance::from_file(&p, None, 0.0).expect("dev instance")
    }

    /// Places up to `target` real pieces at random valid positions (x < x_max) and marks them.
    fn crowd(items: &[Shape], lay: &mut Layout, tl: &mut TwoLevel, rng: &mut Rng, target: usize, x_max: f64) -> usize {
        let mut n = 0;
        for _ in 0..200_000 {
            if n >= target {
                break;
            }
            let ii = rng.idx(items.len());
            let rot = items[ii].rotated_deg(rng.range(0.0, 360.0));
            let b = rot.aabb();
            let (hx, hy) = (x_max.min(lay.l) - b.width(), lay.w - b.height());
            if hx <= 0.0 || hy <= 0.0 {
                continue;
            }
            let t = V2::new(rng.range(0.0, hx) - b.x0, rng.range(0.0, hy) - b.y0);
            let placed = rot.translated(t);
            if lay.can_place(&placed) {
                tl.mark(&placed);
                lay.add(Placed { item: ii, set_id: n as u32, angle_deg: 0.0, pos: t, shape: placed });
                n += 1;
            }
        }
        n
    }

    #[test]
    fn twolevel_is_sound_on_real_pieces() {
        let mut rng = Rng(0xC0FFEE);
        let mut items: Vec<Shape> = Vec::new();
        for f in ["set_000018.json", "set_000046.json"] {
            items.extend(dev_instance(f).items.iter().map(|it| it.shape.clone()));
        }
        let (l, w) = (6000.0, 1500.0);
        let mut lay = Layout::new(l, w);
        let mut tl = TwoLevel::auto(l, w);
        assert_eq!(tl.coarse.cell, 4.0);
        let n = crowd(&items, &mut lay, &mut tl, &mut rng, 150, 3500.0);
        assert!(n >= 120, "only {n} pieces placed");
        assert!(lay.self_check().is_ok());
        let (mut total, mut valid, mut empty) = (0usize, 0usize, 0usize);
        let (mut tax_l, mut tax_d, mut tax_c) = (Vec::new(), Vec::new(), Vec::new());
        for q in 0..300 {
            let s = items[rng.idx(items.len())].rotated_deg(rng.range(0.0, 360.0));
            let score = if q % 2 == 0 { Score::BottomLeft } else { Score::Contact };
            let cands = tl.find(&s, 4, score);
            if cands.is_empty() {
                empty += 1;
            }
            for c in cands {
                total += 1;
                let placed = s.translated(c.t);
                if lay.can_place(&placed) {
                    valid += 1;
                    let pl = |dx: f64, dy: f64| lay.push_limit(&placed, V2::new(dx, dy), 100.0);
                    if score == Score::BottomLeft {
                        tax_l.push(pl(-1.0, 0.0));
                        tax_d.push(pl(0.0, -1.0));
                    } else {
                        // a contact candidate sits against something: its tax is the smallest push
                        tax_c.push(pl(-1.0, 0.0).min(pl(0.0, -1.0)).min(pl(1.0, 0.0)).min(pl(0.0, 1.0)));
                    }
                }
            }
        }
        let stat = |v: &mut Vec<f64>| {
            v.sort_by(|a, b| a.partial_cmp(b).unwrap());
            (v.iter().sum::<f64>() / v.len() as f64, v[v.len() / 2], v[v.len() * 95 / 100], v[v.len() - 1])
        };
        let (ml, pl, ql, xl) = stat(&mut tax_l);
        let (md, pd, qd, xd) = stat(&mut tax_d);
        let (mc, pc, qc, xc) = stat(&mut tax_c);
        println!(
            "SOUNDNESS: placed {n} pieces; {valid}/{total} candidates exactly valid; {empty}/300 queries without candidate\n\
             RASTER TAX BottomLeft (mm, push limit capped at 100): left mean {ml:.2} p50 {pl:.2} p95 {ql:.2} max {xl:.2}; \
             down mean {md:.2} p50 {pd:.2} p95 {qd:.2} max {xd:.2}\n\
             RASTER TAX Contact (min over 4 directions): mean {mc:.2} p50 {pc:.2} p95 {qc:.2} max {xc:.2}"
        );
        assert!(total > 300);
        assert_eq!(valid, total, "every candidate must be exactly valid");
    }

    #[test]
    fn twolevel_handles_circles_and_big_sheets() {
        let mut tl = TwoLevel::auto(15000.0, 1800.0);
        assert_eq!(tl.coarse.cell, 4.0);
        let mut lay = Layout::new(15000.0, 1800.0);
        let c1 = Shape::Circle(Circle { c: V2::new(50.0, 50.0), r: 50.0 });
        let r1 = c1.translated(V2::new(0.0, 0.0));
        assert!(lay.can_place(&r1));
        tl.mark(&r1);
        lay.add(Placed { item: 0, set_id: 0, angle_deg: 0.0, pos: V2::default(), shape: r1 });
        let q = Shape::Circle(Circle { c: V2::new(0.0, 0.0), r: 30.0 });
        for score in [Score::BottomLeft, Score::Contact] {
            let cs = tl.find(&q, 5, score);
            assert!(!cs.is_empty());
            for c in cs {
                assert!(lay.can_place(&q.translated(c.t)), "{score:?} {c:?}");
            }
        }
        // BL puts the second disc just above the first one (x = 0 column), not to the right
        let bl = tl.find(&q, 1, Score::BottomLeft);
        assert!((bl[0].t.x - 30.0).abs() < 1e-9);
    }
}

