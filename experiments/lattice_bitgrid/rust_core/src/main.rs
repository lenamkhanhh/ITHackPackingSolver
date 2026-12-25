//! CLI, same contract as `experiments/wallpaper_router/finals_solve.py`:
//!
//!   lattice_bitgrid INPUT OUTPUT [--budget 300] [--seed 42] [--mode auto|Z|B|S] [--tilt 0]
//!                   [--events PATH] [--threads 3] [--safety 6]
//!
//! Prints one JSON summary line on stdout. Exit code 0 when a (possibly empty) valid solution file was
//! written, 2 on bad arguments or input.

use lattice_bitgrid::instance::{solution_value, write_atomic, Instance, Mode};
use lattice_bitgrid::solver::{solve, SolveOptions};
use std::path::PathBuf;
use std::time::Instant;

fn main() {
    let t0 = Instant::now();
    match run(t0) {
        Ok(()) => {}
        Err(e) => {
            eprintln!("lattice_bitgrid: {e}");
            std::process::exit(2);
        }
    }
}

fn run(t0: Instant) -> Result<(), String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut pos: Vec<String> = Vec::new();
    let mut budget = 300.0;
    let mut seed: u64 = 42;
    let mut mode_s = "auto".to_string();
    let mut tilt = 0.0;
    let mut events: Option<PathBuf> = None;
    let mut threads = 3usize;
    let mut safety = 6.0;
    let mut i = 0;
    while i < args.len() {
        let a = args[i].as_str();
        let mut val = || -> Result<String, String> {
            i += 1;
            args.get(i).cloned().ok_or_else(|| format!("{a} needs a value"))
        };
        match a {
            "--budget" => budget = val()?.parse().map_err(|_| "bad --budget")?,
            "--seed" => seed = val()?.parse().map_err(|_| "bad --seed")?,
            "--mode" => mode_s = val()?,
            "--tilt" => tilt = val()?.parse().map_err(|_| "bad --tilt")?,
            "--events" => events = Some(PathBuf::from(val()?)),
            "--threads" => threads = val()?.parse().map_err(|_| "bad --threads")?,
            "--safety" => safety = val()?.parse().map_err(|_| "bad --safety")?,
            "-h" | "--help" => {
                println!("usage: lattice_bitgrid INPUT OUTPUT [--budget S] [--seed N] [--mode auto|Z|B|S] [--tilt T] [--events PATH] [--threads K] [--safety S]");
                return Ok(());
            }
            _ if a.starts_with("--") => return Err(format!("unknown option {a}")),
            _ => pos.push(a.to_string()),
        }
        i += 1;
    }
    if pos.len() != 2 {
        return Err("expected INPUT and OUTPUT".into());
    }
    let input = PathBuf::from(&pos[0]);
    let output = PathBuf::from(&pos[1]);
    let mode = if mode_s.eq_ignore_ascii_case("auto") {
        None
    } else {
        Some(Mode::parse(&mode_s).ok_or_else(|| format!("bad --mode {mode_s}"))?)
    };
    let inst = Instance::from_file(&input, mode, tilt)?;
    // an empty solution is valid; write it first so a crash or kill still leaves a file
    write_atomic(&output, "{\"placements\": []}").map_err(|e| format!("{}: {e}", output.display()))?;
    let mut opts = SolveOptions::new(budget);
    opts.t0 = t0;
    opts.seed = seed;
    opts.threads = threads.max(1);
    opts.safety_s = safety;
    opts.output = Some(output.clone());
    opts.events = events;
    let res = solve(&inst, &opts);
    let check = res.layout.self_check();
    if check.is_ok() {
        let text = serde_json::to_string(&solution_value(&inst, &res.layout)).map_err(|e| e.to_string())?;
        write_atomic(&output, &text).map_err(|e| format!("{}: {e}", output.display()))?;
    }
    let summary = serde_json::json!({
        "mode": inst.mode.as_str(),
        "L": inst.l,
        "W": inst.w,
        "ub": inst.ub(),
        "n_sets": if check.is_ok() { res.n_sets } else { 0 },
        "self_check": match &check { Ok(d) => serde_json::json!({"ok": true, "min_gap": if d.is_finite() { serde_json::json!(d) } else { serde_json::Value::Null }}), Err(e) => serde_json::json!({"ok": false, "error": e}) },
        "elapsed_s": t0.elapsed().as_secs_f64(),
        "stats": res.stats,
    });
    println!("{summary}");
    Ok(())
}
