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

use crate::geom::*;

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

impl BitGrid {
    pub fn new(l: f64, w: f64, cell: f64) -> BitGrid {
        let _ = (l, w, cell);
        todo!("bitgrid task: BitGrid::new")
    }
    /// Marks every cell that meets `s` grown by `dilate` (conservative).
    pub fn mark_shape(&mut self, s: &Shape, dilate: f64) {
        let _ = (s, dilate);
        todo!("bitgrid task: mark_shape")
    }
    /// True when the mask with its origin at (ix, iy) hits no set cell and stays on the grid.
    pub fn fits(&self, m: &Mask, ix: usize, iy: usize) -> bool {
        let _ = (m, ix, iy);
        todo!("bitgrid task: fits")
    }
    /// Up to `k` best free positions for the mask (exact sheet bounds respected), best first.
    pub fn candidates(&self, m: &Mask, sheet_l: f64, sheet_w: f64, k: usize, score: Score) -> Vec<Cand> {
        let _ = (m, sheet_l, sheet_w, k, score);
        todo!("bitgrid task: candidates")
    }
}

/// Conservative raster of `s` shifted so that its box minimum is at (0, 0).
pub fn rasterize(s: &Shape, cell: f64) -> Mask {
    let _ = (s, cell);
    todo!("bitgrid task: rasterize")
}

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
        let _ = (l, w, coarse_cell, fine_cell);
        todo!("bitgrid task: TwoLevel::new")
    }
    /// Marks a placed (world) shape in both grids with dilation `geom::GAP`.
    pub fn mark(&mut self, s: &Shape) {
        let _ = s;
        todo!("bitgrid task: TwoLevel::mark")
    }
    /// Up to `k` world translations for the shape `s` (rotated local shape, pose translation (0,0)),
    /// best first: coarse scan, then fine re-check / refinement around each coarse hit.
    pub fn find(&self, s: &Shape, k: usize, score: Score) -> Vec<Cand> {
        let _ = (s, k, score);
        todo!("bitgrid task: TwoLevel::find")
    }
}
