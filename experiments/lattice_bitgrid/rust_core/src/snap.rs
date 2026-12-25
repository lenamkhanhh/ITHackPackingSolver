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

/// Final translation for the rotated local shape `s`, or None when `start` is not valid.
pub fn snap(layout: &Layout, s: &Shape, start: V2, opts: &SnapOpts) -> Option<V2> {
    let _ = (layout, s, start, opts);
    todo!("snap task: snap")
}

/// Mode Z micro-rotation: tries `angle_deg + d` for d in `deltas` (plus 0) on the item's `local` shape,
/// snaps each valid one, keeps the best (smallest final x, then y). Returns (angle_deg, translation).
pub fn snap_rotate(layout: &Layout, local: &Shape, angle_deg: f64, start: V2, deltas: &[f64], opts: &SnapOpts) -> Option<(f64, V2)> {
    let _ = (layout, local, angle_deg, start, deltas, opts);
    todo!("snap task: snap_rotate")
}

/// Nearest valid translation to `start` within `radius` for the rotated local shape `s`.
pub fn resolve(layout: &Layout, s: &Shape, start: V2, radius: f64) -> Option<V2> {
    let _ = (layout, s, start, radius);
    todo!("snap task: resolve")
}
