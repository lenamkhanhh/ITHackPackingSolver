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

use crate::geom::*;
use crate::instance::Mode;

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
        let _ = (row, col);
        todo!("lattice task: Lattice::pose")
    }
}

/// Best lattices of `local` (the item's local polygon, input coordinates) under `mode`/`tilt`, best
/// density first. Returns at least the best legal P1 and, when legal (Z, B), the best P2.
pub fn best_lattices(local: &Polygon, mode: Mode, tilt: f64, opts: &LatticeOpts) -> Vec<Lattice> {
    let _ = (local, mode, tilt, opts);
    todo!("lattice task: best_lattices")
}

/// Hexagonal lattice for circles of radius `r`.
pub fn hex_lattice(r: f64) -> Lattice {
    let _ = r;
    todo!("lattice task: hex_lattice")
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

/// Every row count r = 1, 2, ... whose band height fits in `w`.
pub fn bands(lat: &Lattice, local: &Shape, w: f64) -> Vec<Band> {
    let _ = (lat, local, w);
    todo!("lattice task: bands")
}

/// Poses of a finite block of `rows` x `cols` copies whose overall box has its minimum corner at
/// (x0, y0). All copies are pairwise at least GAP apart. For staggered rows the stagger is wrapped
/// modulo dx so the block stays compact.
pub fn block_poses(lat: &Lattice, local: &Shape, rows: u32, cols: u32, x0: f64, y0: f64) -> Vec<(f64, V2)> {
    let _ = (lat, local, rows, cols, x0, y0);
    todo!("lattice task: block_poses")
}
