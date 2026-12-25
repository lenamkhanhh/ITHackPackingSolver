//! `rr_next`: keep improving the shortest layout of `best_n + 1` kits instead of restarting.
//!
//! A layout of `n` kits built in the extended strip (`L * EXT`, see `strat_rr`) is a near miss when its
//! `max_x` is a little above `L`. This module keeps, per instance (keyed by `strat_lattice::fingerprint`)
//! and target `n`, the shortest such layout any strategy has produced ([`publish`]; `lattice_rr` and
//! `rr_next` publish). The driver reads it for the `best_next_len` telemetry ([`best_len`],
//! [`drain_events`]). [`rr_next`] continues the ruin-and-recreate walk on it for one time slice per call
//! ([`crate::compact::rr_improve`]) and returns the layout, re-checked in a true-L `Layout`, once
//! `max_x <= L`.
//!
//! Threads: one worker improves a state at a time (`busy` flag); a worker that finds it busy, or a target
//! that is not `best_n + 1`, runs `lattice_rr` instead.

use crate::compact::rr_improve;
use crate::instance::Instance;
use crate::layout::Layout;
use crate::solver::{Ctx, Rng};
use crate::strat_lattice::{fingerprint, prep};
use crate::strat_rr::{build_ext, lattice_rr, true_l_layout};
use std::collections::HashMap;
use std::sync::{Mutex, MutexGuard, OnceLock};
use std::time::{Duration, Instant};

/// Seconds without a new `best_n` after which a call takes a long slice.
const STAGNANT_S: f64 = 8.0;
/// Slice before that (seconds).
const SHORT_SLICE_S: f64 = 3.0;
/// A new best shorter by less than this (mm) than the last one reported is not queued as an event.
const EVENT_MIN_MM: f64 = 10.0;
/// A continue-slice that shortens the kept layout by less than this (mm) counts as stalled.
const STALL_MM: f64 = 15.0;

struct Slot {
    lay: Option<Layout>,
    len: f64,
    busy: bool,
    reported: f64,
    /// Consecutive continue-slices that gained less than STALL_MM.
    stale: u32,
}

#[derive(Default)]
struct Store {
    slots: HashMap<(u64, u32), Slot>,
    best_n: HashMap<u64, (u32, Instant)>,
    events: Vec<(Instant, u64, u32, f64)>,
}

fn store() -> MutexGuard<'static, Store> {
    static S: OnceLock<Mutex<Store>> = OnceLock::new();
    S.get_or_init(|| Mutex::new(Store::default())).lock().unwrap_or_else(|e| e.into_inner())
}

/// Forgets everything kept for instance `fp` (start of a solve).
pub fn reset(fp: u64) {
    let mut s = store();
    s.slots.retain(|k, _| k.0 != fp);
    s.best_n.remove(&fp);
    s.events.retain(|e| e.1 != fp);
}

/// The driver's best complete-set count for `fp` (only raises; the time of the last raise is kept).
pub fn note_best_n(fp: u64, n: u32) {
    let mut s = store();
    let e = s.best_n.entry(fp).or_insert((0, Instant::now()));
    if n > e.0 {
        *e = (n, Instant::now());
    }
}

/// Keeps `lay` (an extended-strip layout of exactly the `n` kits, valid in its own strip) when it is
/// shorter than the one kept. Returns true when it was kept.
pub fn publish(fp: u64, n: u32, lay: &Layout) -> bool {
    let len = lay.max_x();
    let mut s = store();
    let slot = s.slots.entry((fp, n)).or_insert(Slot { lay: None, len: f64::INFINITY, busy: false, reported: f64::INFINITY, stale: 0 });
    if len >= slot.len - 1e-9 {
        return false;
    }
    slot.lay = Some(lay.clone());
    slot.len = len;
    let queue = slot.reported - len >= EVENT_MIN_MM || slot.reported.is_infinite();
    if queue {
        slot.reported = len;
        s.events.push((Instant::now(), fp, n, len));
    }
    true
}

/// Length (max x, mm) of the shortest extended layout kept for `n` kits.
pub fn best_len(fp: u64, n: u32) -> Option<f64> {
    store().slots.get(&(fp, n)).filter(|s| s.lay.is_some()).map(|s| s.len)
}

/// Queued "got shorter" events of `fp` (time, n, length), oldest first.
pub fn drain_events(fp: u64) -> Vec<(Instant, u32, f64)> {
    let mut s = store();
    let mut out = Vec::new();
    s.events.retain(|e| {
        if e.1 == fp {
            out.push((e.0, e.2, e.3));
            false
        } else {
            true
        }
    });
    out
}

/// Marks a slot busy; the flag is cleared on drop (also when the strategy panics).
struct Claim {
    key: (u64, u32),
}

impl Drop for Claim {
    fn drop(&mut self) {
        if let Some(s) = store().slots.get_mut(&self.key) {
            s.busy = false;
        }
    }
}

fn set_stale(fp: u64, n: u32, v: u32) {
    if let Some(s) = store().slots.get_mut(&(fp, n)) {
        s.stale = v;
    }
}

fn claim(fp: u64, n: u32) -> Option<(Claim, Option<Layout>, u32)> {
    let mut s = store();
    let slot = s.slots.entry((fp, n)).or_insert(Slot { lay: None, len: f64::INFINITY, busy: false, reported: f64::INFINITY, stale: 0 });
    if slot.busy {
        return None;
    }
    slot.busy = true;
    let (lay, stale) = (slot.lay.clone(), slot.stale);
    Some((Claim { key: (fp, n) }, lay, stale))
}

/// See the module docs.
pub fn rr_next(inst: &Instance, ctx: &Ctx, target_n: u32, seed: u64) -> Option<Layout> {
    if target_n == 0 {
        return Some(Layout::new(inst.l, inst.w));
    }
    let fp = fingerprint(inst);
    let best = store().best_n.get(&fp).copied();
    let Some((best_n, since)) = best else { return lattice_rr(inst, ctx, target_n, seed) };
    if best_n == 0 || target_n != best_n + 1 {
        return lattice_rr(inst, ctx, target_n, seed);
    }
    let Some((_claim, kept, stale)) = claim(fp, target_n) else { return lattice_rr(inst, ctx, target_n, seed) };
    let pr = prep(inst);
    let mut rng = Rng::new(seed ^ 0x4E58_5431);
    // continue the kept layout; with nothing kept, or after a slice that gained < STALL_MM, walk a fresh
    // build for one short slice instead (another basin; it only replaces the kept layout when shorter)
    let fresh = kept.is_none() || stale >= 1;
    let (mut lay, before) = match kept {
        Some(l) if !fresh => {
            let b = l.max_x();
            (l, b)
        }
        _ => {
            let l = build_ext(inst, ctx, target_n, &pr, &mut rng)?;
            publish(fp, target_n, &l);
            (l, f64::INFINITY)
        }
    };
    if ctx.expired() {
        return None;
    }
    let now = Instant::now();
    let left = ctx.deadline.saturating_duration_since(now).as_secs_f64();
    let long = !fresh && since.elapsed().as_secs_f64() >= STAGNANT_S;
    let slice = if long { left.min((0.25 * left).max(SHORT_SLICE_S)) } else { left.min(SHORT_SLICE_S) };
    let child = Ctx { deadline: ctx.deadline.min(now + Duration::from_secs_f64(slice)), cancel: ctx.cancel.clone() };
    let (ok, st) = rr_improve(inst, &child, &pr.orients, &mut lay, inst.l, &mut rng, &mut |l| {
        publish(fp, target_n, l);
    });
    set_stale(fp, target_n, if fresh || before - st.end_max_x >= STALL_MM { 0 } else { stale + 1 });
    if std::env::var_os("V3_RR_LOG").is_some() {
        eprintln!(
            "rr_next n={target_n} fresh={fresh} {:.0} -> {:.0} mm (L {:.0}) iters {} acc {} slice {:.1}s",
            st.start_max_x, st.end_max_x, inst.l, st.iters, st.accepted, slice
        );
    }
    if !ok {
        return None;
    }
    true_l_layout(inst, lay)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::instance::complete_sets;
    use std::sync::atomic::AtomicBool;
    use std::sync::Arc;

    const TXT: &str = r#"{"L": 2000, "W": 500, "pieces": [
        {"id": "big", "quantity": 2, "vertices": [[0,0],[200,0],[200,120],[60,120],[0,60]]},
        {"id": "mid", "quantity": 1, "vertices": [[0,0],[80,0],[40,70]]},
        {"id": "c", "quantity": 1, "radius": 30}]}"#;

    fn ctx(secs: f64) -> Ctx {
        Ctx { deadline: Instant::now() + Duration::from_secs_f64(secs), cancel: Arc::new(AtomicBool::new(false)) }
    }

    #[test]
    fn publish_keeps_the_shorter_layout_and_queues_events() {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let fp = fingerprint(&inst) ^ 0x7E57_0001;
        let mut a = Layout::new(3000.0, 500.0);
        let sq = crate::geom::Shape::Poly(crate::geom::Polygon::from_xy(&[[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]]));
        a.add(crate::layout::Placed::new(0, 0, &sq, 0.0, crate::geom::V2::new(1000.0, 0.0)));
        let mut b = Layout::new(3000.0, 500.0);
        b.add(crate::layout::Placed::new(0, 0, &sq, 0.0, crate::geom::V2::new(900.0, 0.0)));
        assert!(best_len(fp, 5).is_none());
        assert!(publish(fp, 5, &a));
        assert!(!publish(fp, 5, &a));
        assert!(publish(fp, 5, &b));
        assert!((best_len(fp, 5).unwrap() - 1000.0).abs() < 1e-6);
        let ev = drain_events(fp);
        assert_eq!(ev.len(), 2);
        assert!(drain_events(fp).is_empty());
        reset(fp);
        assert!(best_len(fp, 5).is_none());
    }

    #[test]
    fn rr_next_without_state_matches_lattice_rr_contract_and_with_state_is_valid() {
        let inst = Instance::from_str(TXT, None, 0.0).unwrap();
        let fp = fingerprint(&inst);
        reset(fp);
        // target is not best_n + 1: falls back to lattice_rr
        let l0 = rr_next(&inst, &ctx(10.0), 6, 7).expect("6 kits fit");
        assert!(l0.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &l0).len(), 6);
        // best_n = 5: target 6 uses the state
        note_best_n(fp, 5);
        let l = rr_next(&inst, &ctx(10.0), 6, 8).expect("6 kits fit");
        assert!(l.self_check().is_ok());
        assert_eq!(complete_sets(&inst, &l).len(), 6);
        assert!(l.max_x() <= inst.l + 1e-9);
        assert!(best_len(fp, 6).is_some());
        reset(fp);
    }
}
