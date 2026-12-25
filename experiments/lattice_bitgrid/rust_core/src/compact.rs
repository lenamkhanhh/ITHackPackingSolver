//! Ruin-and-recreate (R&R) tail compaction.
//!
//! A layout built in a strip longer than the sheet (`lay.l = L_ext >= target_l`) is shortened step by
//! step: the right limit moves from the current `max_x` toward `target_l` by an adaptive 2..50 mm, the
//! pieces right of the limit plus some extra pieces are removed (ruin) and put back largest first at the
//! best bit-grid + exact-snap spot that ends left of the limit (recreate). A step is kept only when every
//! removed piece found such a spot; otherwise the layout is left untouched.
//!
//! The 2-level bit-grid has no unmark and a bit-grid scan of the whole strip costs about 3.4 ms per
//! piece (set_000532, 8 orientations; a full rebuild of 357 pieces 16 ms, clearing and re-marking only
//! the removed x range 1 ms). So a step does not touch a long-lived grid: it builds a small window
//! problem instead. The window is the strip [x_lo, limit] (x_lo = 250 mm left of the left-most removed
//! piece), shifted to the origin, holding every kept piece that reaches into it as an obstacle. Its sheet
//! border at `limit - x_lo` enforces "x1 <= limit". The recreated poses are shifted back and every one is
//! re-checked with `Layout::can_place` on the real layout before the step is committed.

use crate::bitgrid::TwoLevel;
use crate::fill::{best_spot, K_CANDS};
use crate::geom::*;
use crate::instance::Instance;
use crate::layout::{Layout, Placed};
use crate::snap::SnapOpts;
use crate::solver::{Ctx, Rng};

const STEP_MIN: f64 = 2.0;
const STEP_MAX: f64 = 50.0;
/// Most extra pieces a ruin move removes on top of the pieces right of the limit.
const MAX_EXTRA: usize = 20;
/// The window starts this far (mm) left of the left-most removed piece.
const WINDOW_PAD: f64 = 250.0;
/// Rejected steps in a row after which the compaction gives up.
/// shortcut: a fixed cap, not tuned per instance; raise it if long slices keep finding steps late.
const MAX_STALL: usize = 600;

/// Counters of one [`rr_compact`] call (for the ablation log).
#[derive(Clone, Copy, Debug, Default)]
pub struct RrStats {
    pub iters: u64,
    pub accepted: u64,
    pub start_max_x: f64,
    pub end_max_x: f64,
}

/// Up to `k` distinct picks from `cands` (partial Fisher-Yates).
fn sample(cands: &mut [usize], k: usize, rng: &mut Rng) -> Vec<usize> {
    let k = k.min(cands.len());
    for i in 0..k {
        let j = i + (rng.next_u64() % (cands.len() - i) as u64) as usize;
        cands.swap(i, j);
    }
    cands[..k].to_vec()
}

/// Indices (descending) of the pieces to remove for the step to `limit`: every piece right of the limit
/// plus the extras of one random ruin move.
fn pick_removal(inst: &Instance, lay: &Layout, limit: f64, rng: &mut Rng) -> Vec<usize> {
    let n = lay.placed.len();
    let boxes: Vec<Aabb> = lay.placed.iter().map(|p| p.shape.aabb()).collect();
    let mut sel: Vec<bool> = boxes.iter().map(|b| b.x1 > limit + 1e-9).collect();
    let extra: Vec<usize> = match rng.next_u64() % 3 {
        // (a) a few random neighbours of the pieces right of the limit
        0 => {
            let mut c: Vec<usize> = (0..n).filter(|&i| !sel[i] && boxes[i].x1 > limit - 250.0).collect();
            let k = 1 + (rng.next_u64() % 4) as usize;
            sample(&mut c, k, rng)
        }
        // (b) every piece in a random window near the right end
        1 => {
            let w = 100.0 + 400.0 * rng.f64();
            let x = limit - w + 150.0 - 750.0 * rng.f64();
            let mut c: Vec<usize> = (0..n).filter(|&i| !sel[i] && boxes[i].x1 > x && boxes[i].x0 < x + w).collect();
            sample(&mut c, MAX_EXTRA, rng)
        }
        // (c) k random small pieces (area at most the median) to open space
        _ => {
            let mut areas: Vec<f64> = lay.placed.iter().map(|p| inst.items[p.item].area).collect();
            areas.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
            let med = areas.get(n / 2).copied().unwrap_or(0.0);
            let mut c: Vec<usize> =
                (0..n).filter(|&i| !sel[i] && inst.items[lay.placed[i].item].area <= med && boxes[i].x1 > limit - 800.0).collect();
            let k = 2 + (rng.next_u64() % 5) as usize;
            sample(&mut c, k, rng)
        }
    };
    for i in extra {
        sel[i] = true;
    }
    (0..n).rev().filter(|&i| sel[i]).collect()
}

/// One ruin-and-recreate step to `limit`. True (and `lay` changed) when every removed piece found a spot
/// ending left of the limit; false (and `lay` unchanged) otherwise or when the context expired.
fn step_to(inst: &Instance, ctx: &Ctx, orients: &[Vec<(f64, Shape)>], lay: &mut Layout, limit: f64, rng: &mut Rng) -> bool {
    let idx = pick_removal(inst, lay, limit, rng);
    let mut removed = vec![false; lay.placed.len()];
    let mut min_x0 = f64::INFINITY;
    for &i in &idx {
        removed[i] = true;
        min_x0 = min_x0.min(lay.placed[i].shape.aabb().x0);
    }
    let x_lo = (min_x0 - WINDOW_PAD).max(0.0);
    let sub_l = limit - x_lo;
    if sub_l <= 0.0 {
        return false;
    }
    // window problem: kept pieces that reach into [x_lo, ..) as obstacles, shifted to the origin
    let back = V2::new(-x_lo, 0.0);
    let fwd = V2::new(x_lo, 0.0);
    let mut sub = Layout::new(sub_l, lay.w);
    let mut tl = TwoLevel::auto(sub_l, lay.w);
    for (i, p) in lay.placed.iter().enumerate() {
        if removed[i] || p.shape.aabb().x1 < x_lo - 3.0 * GAP {
            continue;
        }
        let s = p.shape.translated(back);
        tl.mark(&s);
        sub.add(Placed { item: p.item, set_id: p.set_id, angle_deg: p.angle_deg, pos: p.pos + back, shape: s });
    }
    let mut keyed: Vec<(f64, usize)> =
        idx.iter().map(|&i| (inst.items[lay.placed[i].item].area * (1.0 + 0.3 * (rng.f64() - 0.5)), i)).collect();
    keyed.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.cmp(&b.1)));
    let sopts = SnapOpts::left_down();
    let mut fresh: Vec<Placed> = Vec::with_capacity(keyed.len());
    for (_, i) in keyed {
        if ctx.expired() {
            return false;
        }
        let (item, set_id) = (lay.placed[i].item, lay.placed[i].set_id);
        let Some(sp) = best_spot(&sub, &tl, &orients[item], K_CANDS, &sopts) else { return false };
        if !sub.can_place(&sp.shape) {
            return false;
        }
        tl.mark(&sp.shape);
        fresh.push(Placed { item, set_id, angle_deg: sp.angle, pos: sp.t + fwd, shape: sp.shape.translated(fwd) });
        sub.add(Placed { item, set_id, angle_deg: sp.angle, pos: sp.t, shape: sp.shape });
    }
    // commit on the real layout; restore it if a shifted pose fails the exact check
    let old: Vec<Placed> = idx.iter().map(|&i| lay.placed[i].clone()).collect();
    for &i in &idx {
        lay.remove(i); // descending: swap-remove never moves a piece still to be removed
    }
    let base = lay.len();
    let mut ok = true;
    for p in fresh {
        if p.shape.aabb().x1 > limit + 1e-9 || !lay.can_place(&p.shape) {
            ok = false;
            break;
        }
        lay.add(p);
    }
    if !ok {
        lay.truncate(base);
        for p in old {
            lay.add(p);
        }
    }
    ok
}

/// Shortens `lay` (strip length `lay.l >= target_l`) until every piece has x1 <= `target_l` (true) or the
/// context expires / the search stalls (false). The layout is valid and holds the same pieces (item and
/// set id) on return in both cases.
pub fn rr_compact(inst: &Instance, ctx: &Ctx, orients: &[Vec<(f64, Shape)>], lay: &mut Layout, target_l: f64, rng: &mut Rng) -> bool {
    rr_compact_stats(inst, ctx, orients, lay, target_l, rng).0
}

/// [`rr_compact`] plus the counters of the call.
pub fn rr_compact_stats(
    inst: &Instance,
    ctx: &Ctx,
    orients: &[Vec<(f64, Shape)>],
    lay: &mut Layout,
    target_l: f64,
    rng: &mut Rng,
) -> (bool, RrStats) {
    let mut st = RrStats { start_max_x: lay.max_x(), ..Default::default() };
    st.end_max_x = st.start_max_x;
    let mut step = 20.0f64;
    let mut stall = 0usize;
    let mut cur = st.start_max_x;
    while cur > target_l + 1e-9 {
        if ctx.expired() || stall >= MAX_STALL {
            return (false, st);
        }
        st.iters += 1;
        let limit = (cur - step).max(target_l);
        if step_to(inst, ctx, orients, lay, limit, rng) {
            cur = lay.max_x();
            st.end_max_x = cur;
            st.accepted += 1;
            stall = 0;
            step = (step * 1.3 + 1.0).min(STEP_MAX);
        } else {
            stall += 1;
            step = (step * 0.7).max(STEP_MIN);
        }
    }
    (true, st)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fill::{fill_queue, Copy};
    use crate::strat_lattice::prep;
    use std::sync::atomic::AtomicBool;
    use std::sync::Arc;
    use std::time::{Duration, Instant};

    fn ctx(secs: f64) -> Ctx {
        Ctx { deadline: Instant::now() + Duration::from_secs_f64(secs), cancel: Arc::new(AtomicBool::new(false)) }
    }

    const TXT: &str = r#"{"L": 1500, "W": 400, "pieces": [
        {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
        {"id": "mid", "quantity": 3, "vertices": [[0,0],[80,0],[40,70]]},
        {"id": "c", "quantity": 2, "radius": 30}]}"#;

    /// `n` kits in a strip of length `ext`, bit-grid fill only.
    fn filled(inst: &Instance, n: u32, ext: f64, seed: u64) -> Layout {
        let pr = prep(inst);
        let mut lay = Layout::new(ext, inst.w);
        let mut tl = TwoLevel::auto(ext, inst.w);
        let mut q = Vec::new();
        for (i, it) in inst.items.iter().enumerate() {
            for j in 0..n * it.qty {
                q.push(Copy { item: i, set: j / it.qty });
            }
        }
        fill_queue(inst, &ctx(20.0), &pr.orients, &mut lay, &mut tl, q, &mut Rng::new(seed)).expect("fits the extended strip");
        lay
    }

    fn sig(lay: &Layout) -> Vec<(usize, u32)> {
        let mut v: Vec<(usize, u32)> = lay.placed.iter().map(|p| (p.item, p.set_id)).collect();
        v.sort();
        v
    }

    #[test]
    fn rr_compact_keeps_layout_valid_and_pieces_unchanged() {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let pr = prep(&inst);
        let mut closed = 0;
        for seed in 0..4u64 {
            let mut lay = filled(&inst, 6, 2500.0, seed);
            let before = sig(&lay);
            let m0 = lay.max_x();
            let target = m0 - 40.0;
            let ok = rr_compact(&inst, &ctx(3.0), &pr.orients, &mut lay, target, &mut Rng::new(seed));
            assert!(lay.self_check().is_ok());
            assert_eq!(sig(&lay), before);
            assert!(lay.max_x() <= m0 + 1e-9);
            if ok {
                closed += 1;
                assert!(lay.max_x() <= target + 1e-9);
            }
        }
        eprintln!("closed {closed}/4");
    }

    #[test]
    fn a_failed_step_leaves_the_layout_unchanged() {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let pr = prep(&inst);
        let mut lay = filled(&inst, 6, 2500.0, 3);
        let before: Vec<(usize, u32, [f64; 4])> = {
            let mut v: Vec<_> = lay
                .placed
                .iter()
                .map(|p| {
                    let b = p.shape.aabb();
                    (p.item, p.set_id, [b.x0, b.y0, b.x1, b.y1])
                })
                .collect();
            v.sort_by(|a, b| a.partial_cmp(b).unwrap());
            v
        };
        // a limit far below what the pieces need: no step can succeed
        for s in 0..5 {
            assert!(!step_to(&inst, &ctx(5.0), &pr.orients, &mut lay, 100.0, &mut Rng::new(s)));
        }
        let mut after: Vec<_> = lay
            .placed
            .iter()
            .map(|p| {
                let b = p.shape.aabb();
                (p.item, p.set_id, [b.x0, b.y0, b.x1, b.y1])
            })
            .collect();
        after.sort_by(|a, b| a.partial_cmp(b).unwrap());
        assert_eq!(before, after);
        assert!(lay.self_check().is_ok());
    }

    /// Cost of one step on a real case: `cargo test --release --lib rr_cost -- --ignored --nocapture`.
    #[test]
    #[ignore]
    fn rr_cost_profile() {
        let case = std::env::var("RR_CASE").unwrap_or("set_000532".into());
        let frac: f64 = std::env::var("RR_FRAC").ok().and_then(|s| s.parse().ok()).unwrap_or(0.82);
        let secs: f64 = std::env::var("RR_SECS").ok().and_then(|s| s.parse().ok()).unwrap_or(2.0);
        let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("../../../bench/data/dev/{case}.json"));
        let inst = Instance::from_file(&p, None, 0.0).unwrap();
        let pr = prep(&inst);
        let n = (inst.ub() as f64 * frac).floor() as u32;
        let (mut nc, mut sg, mut eg, mut ns) = (0, 0.0, 0.0, 0);
        for seed in 0..12u64 {
            let mut rng = Rng::new(seed);
            let nb = 1 + (seed as usize % pr.plans.len().max(1)).min(2);
            let Some(mut lay) = crate::strat_lattice::build_in(&inst, &ctx(60.0), n, &pr, nb, seed % 2 == 1, [0, 3, 7][seed as usize % 3], &mut rng, inst.l * 1.12) else {
                eprintln!("seed {seed}: build failed");
                continue;
            };
            let t = Instant::now();
            let (ok, st) = rr_compact_stats(&inst, &ctx(secs), &pr.orients, &mut lay, inst.l, &mut rng);
            nc += ok as u32;
            ns += 1;
            sg += st.start_max_x - inst.l;
            eg += st.end_max_x - inst.l;
            eprintln!(
                "{case} n={n} seed {seed}: closed={ok} gap {:.0} -> {:.0} iters {} acc {} in {:.1?}",
                st.start_max_x - inst.l,
                st.end_max_x - inst.l,
                st.iters,
                st.accepted,
                t.elapsed()
            );
        }
        eprintln!("SUM {case} closed {nc}/{ns} mean gap {:.0} -> {:.0}", sg / ns as f64, eg / ns as f64);
    }

    #[test]
    fn rr_compact_already_short_returns_true_and_expired_ctx_returns_false() {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let pr = prep(&inst);
        let mut lay = filled(&inst, 6, 2500.0, 9);
        let m0 = lay.max_x();
        assert!(rr_compact(&inst, &ctx(1.0), &pr.orients, &mut lay, m0 + 5.0, &mut Rng::new(1)));
        let dead = Ctx { deadline: Instant::now(), cancel: Arc::new(AtomicBool::new(false)) };
        let t = Instant::now();
        assert!(!rr_compact(&inst, &dead, &pr.orients, &mut lay, m0 - 100.0, &mut Rng::new(1)));
        assert!(t.elapsed().as_secs_f64() < 1.0);
        assert!(lay.self_check().is_ok());
        let cancelled = ctx(30.0);
        cancelled.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
        assert!(!rr_compact(&inst, &cancelled, &pr.orients, &mut lay, m0 - 100.0, &mut Rng::new(2)));
        assert!(lay.self_check().is_ok());
    }
}
