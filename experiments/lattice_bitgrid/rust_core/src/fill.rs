//! Bit-grid + exact-snap fill of a queue of copies (shared by the lattice strategies).
//!
//! The 2-level bit-grid only proposes positions; every placement is pushed by the exact `snap` and
//! accepted only after `Layout::can_place` (exact f64). `tl` must always mirror `lay` (mark every
//! placed shape).

use crate::bitgrid::{Score, TwoLevel};
use crate::geom::*;
use crate::instance::Instance;
use crate::layout::{Layout, Placed};
use crate::snap::{self, SnapOpts};
use crate::solver::{Ctx, Rng};

/// Bit-grid candidates tried per orientation.
pub const K_CANDS: usize = 3;

/// One copy of an item still to be placed.
#[derive(Clone, Copy, Debug)]
pub struct Copy {
    pub item: usize,
    pub set: u32,
}

/// A chosen position: angle, translation of the rotated local shape, world shape.
pub struct Spot {
    pub angle: f64,
    pub t: V2,
    pub shape: Shape,
}

/// Best position for one copy over its allowed orientations: the candidate with the smallest right end
/// x1, ties by the smallest y0. `None` when no candidate fits.
pub fn best_spot(lay: &Layout, tl: &TwoLevel, orients: &[(f64, Shape)], k: usize, sopts: &SnapOpts) -> Option<Spot> {
    let mut best: Option<(f64, f64, Spot)> = None;
    for (a, s) in orients {
        for cand in tl.find(s, k, Score::BottomLeft) {
            let Some(t) = snap::snap(lay, s, cand.t, sopts) else { continue };
            let w = s.translated(t);
            let b = w.aabb();
            let better = match &best {
                None => true,
                Some((x1, y0, _)) => b.x1 < *x1 - 1e-9 || ((b.x1 - *x1).abs() <= 1e-9 && b.y0 < *y0),
            };
            if better {
                best = Some((b.x1, b.y0, Spot { angle: *a, t, shape: w }));
            }
        }
    }
    best.map(|(_, _, s)| s)
}

/// Places every copy of `queue`, largest first (area perturbed by a seed-dependent factor), each at
/// [`best_spot`]. Returns `None` when a copy finds no position or the deadline passed; `lay` and `tl`
/// then hold a partial layout.
pub fn fill_queue(
    inst: &Instance,
    ctx: &Ctx,
    orients: &[Vec<(f64, Shape)>],
    lay: &mut Layout,
    tl: &mut TwoLevel,
    queue: Vec<Copy>,
    rng: &mut Rng,
) -> Option<()> {
    let eps = [0.0, 0.0, 0.1, 0.25][(rng.next_u64() % 4) as usize];
    let mut keyed: Vec<(f64, Copy)> =
        queue.into_iter().map(|c| (inst.items[c.item].area * (1.0 + eps * (rng.f64() - 0.5)), c)).collect();
    keyed.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.item.cmp(&b.1.item)));
    let sopts = SnapOpts::left_down();
    for (_, c) in keyed {
        if ctx.expired() {
            return None;
        }
        let sp = best_spot(lay, tl, &orients[c.item], K_CANDS, &sopts)?;
        if !lay.can_place(&sp.shape) {
            return None;
        }
        tl.mark(&sp.shape);
        lay.add(Placed { item: c.item, set_id: c.set, angle_deg: sp.angle, pos: sp.t, shape: sp.shape });
    }
    Some(())
}
