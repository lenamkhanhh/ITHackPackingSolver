//! Solver driver (Stage 1 baseline + framework; owner: solver task; Stage 2 adds Target-(N+1)-First,
//! lattice blocks and Elastic Release as further strategies).
//!
//! CONTRACT (keep these names and signatures; add helpers freely; see `CONTRACTS.md`):
//!
//! * `solve` never panics on valid input, never runs past `t0 + budget_s - safety_s`, and whenever it
//!   finds a better layout (more complete sets, ties broken by smaller max x) it writes it atomically
//!   to `opts.output` (`instance::write_atomic` + `instance::solution_value`), after
//!   `Layout::self_check` passed. The returned layout is the best one and passed `self_check`.
//! * Threads: `opts.threads` (default 3) workers with different seeds / orders; std::thread only.
//! * Events: JSON lines appended to `opts.events` ({"t": seconds, "event": ..., ...}).

use crate::instance::Instance;
use crate::layout::Layout;
use std::path::PathBuf;
use std::time::Instant;

#[derive(Clone, Debug)]
pub struct SolveOptions {
    pub budget_s: f64,
    /// Seconds kept free before the budget ends (writes, process exit).
    pub safety_s: f64,
    pub seed: u64,
    pub threads: usize,
    pub output: Option<PathBuf>,
    pub events: Option<PathBuf>,
    pub t0: Instant,
}

impl SolveOptions {
    pub fn new(budget_s: f64) -> SolveOptions {
        SolveOptions { budget_s, safety_s: 6.0, seed: 42, threads: 3, output: None, events: None, t0: Instant::now() }
    }
}

#[derive(Clone, Debug)]
pub struct SolveResult {
    pub layout: Layout,
    pub n_sets: u32,
    pub stats: serde_json::Value,
}

/// Best layout found within the budget (stub: empty layout until the solver task lands).
pub fn solve(inst: &Instance, opts: &SolveOptions) -> SolveResult {
    let _ = opts;
    SolveResult { layout: Layout::new(inst.l, inst.w), n_sets: 0, stats: serde_json::json!({"stub": true}) }
}
