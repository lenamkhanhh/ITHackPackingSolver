//! Fill probe (Stage 3 S3-B): runs grid_fill / lattice_fill at fixed kit counts over several seeds and
//! prints success rate, mean max_x of the successes and time per call. Not a benchmark of the driver.
//!
//! cargo run --release --example fill_probe -- <strategy> <seeds> <delta> [case ...]
//!   strategy: grid_fill | lattice_fill; target N = baseline n (30 s quick bench) + delta.
//! Ablation switches are read from env V3_FILL (see fill.rs `FillOpts::from_env`).
//! PROBE_OUT=<dir> writes <dir>/<case>_<N>.json (best max_x layout) for render_png.py.

use lattice_bitgrid::instance::{solution_value, Instance};
use lattice_bitgrid::layout::Layout;
use lattice_bitgrid::solver::Ctx;
use lattice_bitgrid::strat_lattice::{grid_fill, lattice_fill};
use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::sync::Arc;
use std::time::{Duration, Instant};

const BASE: &[(&str, u32)] = &[
    ("set_000598", 6),
    ("set_000673", 8),
    ("set_000771", 16),
    ("set_000532", 19),
    ("set_000432", 28),
    ("set_000836", 32),
    ("set_000153", 26),
    ("set_000056", 6),
];

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let strat = a.get(1).cloned().unwrap_or("grid_fill".into());
    let seeds: u64 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(6);
    let delta: i32 = a.get(3).and_then(|s| s.parse().ok()).unwrap_or(0);
    let only: Vec<&String> = a.iter().skip(4).collect();
    let f: fn(&Instance, &Ctx, u32, u64) -> Option<Layout> = if strat == "lattice_fill" { lattice_fill } else { grid_fill };
    let out_dir = std::env::var("PROBE_OUT").ok();
    let (mut tot_ok, mut tot_all, mut tot_mx, mut tot_t) = (0usize, 0usize, 0.0f64, 0.0f64);
    for (case, base) in BASE {
        if !only.is_empty() && !only.iter().any(|c| c.as_str() == *case) {
            continue;
        }
        let p = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../bench/data/dev").join(format!("{case}.json"));
        let mut inst = Instance::from_file(&p, None, 0.0).unwrap();
        // PROBE_LEN=1.5 lengthens the sheet so every call succeeds and max_x is a continuous measure
        inst.l *= std::env::var("PROBE_LEN").ok().and_then(|s| s.parse::<f64>().ok()).unwrap_or(1.0);
        let n = (*base as i32 + delta).max(1) as u32;
        let (mut ok, mut sum, mut best_mx, mut best_l) = (0usize, 0.0f64, f64::INFINITY, None);
        let t0 = Instant::now();
        for s in 0..seeds {
            let ctx = Ctx { deadline: Instant::now() + Duration::from_secs(20), cancel: Arc::new(AtomicBool::new(false)) };
            if let Some(l) = f(&inst, &ctx, n, 1000 + s) {
                if l.self_check().is_ok() {
                    ok += 1;
                    let mx = l.max_x();
                    sum += mx;
                    if mx < best_mx {
                        best_mx = mx;
                        best_l = Some(l);
                    }
                }
            }
        }
        let dt = t0.elapsed().as_secs_f64() / seeds as f64;
        println!(
            "{case} N={n} ok {ok}/{seeds} mean_max_x {:.0} best {:.0} ({:.2} s/call)",
            if ok > 0 { sum / ok as f64 } else { f64::NAN },
            best_mx,
            dt
        );
        tot_ok += ok;
        tot_all += seeds as usize;
        tot_t += dt;
        if ok > 0 {
            tot_mx += sum / ok as f64 / (inst.kit_area() * n as f64 / inst.w);
        }
        if let (Some(d), Some(l)) = (&out_dir, &best_l) {
            let _ = std::fs::create_dir_all(d);
            let _ = std::fs::write(Path::new(d).join(format!("{case}_{n}.json")), solution_value(&inst, l).to_string());
        }
    }
    println!("TOTAL ok {tot_ok}/{tot_all} sum(mean_max_x / (N*kit_area/W)) {:.3} time {:.1} s", tot_mx, tot_t);
}
