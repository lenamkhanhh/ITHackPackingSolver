//! Prep probe: wall time of the shared lattice prep and the size / allocation time of the 2-level bit-grid.
//!
//! cargo run --release --example prep_probe -- <case.json> [Z|B|S] [tilt]
//!
//! Prints one JSON line: prep_ms, plans (big types with a lattice plan), lattice_ms per plan is not
//! separable here (one total), grid dimensions and bytes, grid alloc ms. `finals_smoke.py` calls it.
//! For W > L inputs the wrapper rotates the sheet first; this probe rotates the same way (swap L/W).

use lattice_bitgrid::bitgrid::TwoLevel;
use lattice_bitgrid::instance::{Instance, Mode};
use lattice_bitgrid::strat_lattice::prep;
use std::path::Path;
use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: prep_probe <case.json> [Z|B|S] [tilt]");
        std::process::exit(2);
    }
    let mode = args.get(2).and_then(|m| Mode::parse(m));
    let tilt: f64 = args.get(3).and_then(|t| t.parse().ok()).unwrap_or(0.0);
    let inst = match Instance::from_file(Path::new(&args[1]), mode, tilt) {
        Ok(i) => i,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    };
    let t = Instant::now();
    let pr = prep(&inst);
    let prep_ms = t.elapsed().as_secs_f64() * 1e3;
    let t = Instant::now();
    let tl = TwoLevel::auto(inst.l, inst.w);
    let alloc_ms = t.elapsed().as_secs_f64() * 1e3;
    let bytes = (tl.coarse.bits.len() + tl.fine.bits.len()) * 8;
    println!(
        "{}",
        serde_json::json!({
            "L": inst.l, "W": inst.w, "mode": inst.mode.as_str(), "types": inst.items.len(), "plans": pr.plans.len(),
            "prep_ms": prep_ms, "grid_alloc_ms": alloc_ms,
            "coarse_cell": tl.coarse.cell, "coarse_nx": tl.coarse.nx, "coarse_ny": tl.coarse.ny,
            "fine_nx": tl.fine.nx, "fine_ny": tl.fine.ny, "grid_mb": bytes as f64 / 1e6,
        })
    );
}
