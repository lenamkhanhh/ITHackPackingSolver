//! `lattice_rr`: Target-N in an extended strip, then ruin-and-recreate compaction.
//!
//! The `target_n` kits are built with the `lattice_fill` construction in a virtual strip of length
//! `L * EXT`, so a copy that finds no position inside `L` still gets one. [`rr_compact`] then pulls every
//! piece back left of `L` within a time slice. The result is re-added piece by piece to a layout of the
//! real length with `Layout::can_place`.
//!
//! Ablation log: when env `V3_RR_LOG` names a file, one JSON line per call is appended to it (gap before,
//! mm closed, closed yes/no, iterations, time).

use crate::compact::rr_compact_stats;
use crate::instance::Instance;
use crate::layout::Layout;
use crate::solver::{Ctx, Rng};
use crate::strat_lattice::{build_in, fingerprint, prep, Prep};
use crate::strat_next;
use std::io::Write;
use std::time::{Duration, Instant};

/// Length of the virtual strip relative to the sheet length.
pub const EXT: f64 = 1.12;
/// Compaction slice: at least this many seconds ...
const SLICE_MIN_S: f64 = 2.0;
/// ... or this share of the time left, whichever is larger (never past the parent deadline).
const SLICE_FRAC: f64 = 0.08;

fn log_line(v: serde_json::Value) {
    if let Ok(path) = std::env::var("V3_RR_LOG") {
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(path) {
            let _ = writeln!(f, "{v}");
        }
    }
}

/// `target_n` kits built with the `lattice_fill` construction (random block count, top alternation and
/// release) in the extended strip of length `L * EXT`.
pub(crate) fn build_ext(inst: &Instance, ctx: &Ctx, target_n: u32, pr: &Prep, rng: &mut Rng) -> Option<Layout> {
    let mut nb = if pr.plans.is_empty() { 0 } else { 1 + (rng.next_u64() % pr.plans.len().min(3) as u64) as usize };
    let mut top_alt = rng.next_u64() % 2 == 1;
    let release = [0usize, 3, 7][(rng.next_u64() % 3) as usize];
    // ablation knobs shared with lattice_fill (unset in production)
    if let Some(v) = std::env::var("V3_NB").ok().and_then(|s| s.parse::<usize>().ok()) {
        nb = v.min(pr.plans.len());
    }
    if let Some(v) = std::env::var("V3_TOPALT").ok().and_then(|s| s.parse::<u8>().ok()) {
        top_alt = v == 1;
    }
    build_in(inst, ctx, target_n, pr, nb, top_alt, release, rng, inst.l * EXT)
}

/// See the module docs.
pub fn lattice_rr(inst: &Instance, ctx: &Ctx, target_n: u32, seed: u64) -> Option<Layout> {
    if target_n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let pr = prep(inst);
    let mut rng = Rng::new(seed ^ 0x5252_C0DE);
    let mut lay = build_ext(inst, ctx, target_n, &pr, &mut rng)?;
    if ctx.expired() {
        return None;
    }
    let now = Instant::now();
    let left = ctx.deadline.saturating_duration_since(now).as_secs_f64();
    let slice = Duration::from_secs_f64(SLICE_MIN_S.max(SLICE_FRAC * left));
    let child = Ctx { deadline: ctx.deadline.min(now + slice), cancel: ctx.cancel.clone() };
    let t0 = Instant::now();
    let (ok, st) = rr_compact_stats(inst, &child, &pr.orients, &mut lay, inst.l, &mut rng);
    log_line(serde_json::json!({
        "n": target_n, "ext_gap_mm": (st.start_max_x - inst.l).max(0.0), "closed": ok,
        "closed_mm": st.start_max_x - st.end_max_x, "iters": st.iters, "accepted": st.accepted,
        "ms": t0.elapsed().as_secs_f64() * 1e3,
    }));
    strat_next::publish(fingerprint(inst), target_n, &lay);
    if !ok {
        return None;
    }
    true_l_layout(inst, lay)
}

/// Re-adds every piece of an extended-strip layout (all with x1 <= L) to a layout of the real length,
/// each through `Layout::can_place`.
pub(crate) fn true_l_layout(inst: &Instance, lay: Layout) -> Option<Layout> {
    let mut out = Layout::new(inst.l, inst.w);
    for p in lay.placed {
        if !out.can_place(&p.shape) {
            return None;
        }
        out.add(p);
    }
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::complete_sets;
    use std::sync::atomic::AtomicBool;
    use std::sync::Arc;

    #[test]
    fn small_instance_lattice_rr_is_valid_and_complete() {
        let text = r#"{"L": 2000, "W": 500, "pieces": [
            {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
            {"id": "mid", "quantity": 1, "vertices": [[0,0],[80,0],[40,70]]},
            {"id": "c", "quantity": 1, "radius": 30}]}"#;
        let inst = Instance::from_str(text, None, 0.0).unwrap();
        let ctx = Ctx { deadline: Instant::now() + Duration::from_secs(10), cancel: Arc::new(AtomicBool::new(false)) };
        let lay = lattice_rr(&inst, &ctx, 6, 7).expect("6 kits must fit");
        assert!(lay.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &lay).len(), 6);
        assert!(lay.max_x() <= inst.l + 1e-9);
    }
}
