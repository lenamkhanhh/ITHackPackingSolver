//! Native "add-a-kit" mode (copied to src/optimizer/knapsack.rs by patch_knapsack.py).
//!
//! The instance is imported with demand for N_max kits, but only a subset is placed:
//! `SPProblem` tracks the missing quantity per item (`item_demand_qtys`), so partial layouts are
//! legal and can be saved, restored and exported. The strip width stays fixed at the target L.
//! Loop: separate at L -> if feasible, write `best_kits.json` and insert the items of one more kit
//! into the current layout (overlap allowed) -> separate again, until the terminator fires.

use crate::config::ExplorationConfig;
use crate::consts::LBF_SAMPLE_CONFIG;
use crate::eval::lbf_evaluator::LBFEvaluator;
use crate::eval::sample_eval::SampleEval;
use crate::eval::sep_evaluator::SeparationEvaluator;
use crate::optimizer::explore::disrupt_solution;
use crate::optimizer::separator::Separator;
use crate::quantify::tracker::CollisionTracker;
use crate::sample::search::search_placement;
use crate::sample::uniform_sampler::UniformBBoxSampler;
use crate::util::listener::{ReportType, SolutionListener};
use crate::util::terminator::Terminator;
use crate::EPOCH;
use anyhow::{ensure, Context, Result};
use itertools::Itertools;
use jagua_rs::geometry::DTransformation;
use jagua_rs::probs::spp::entities::{SPInstance, SPPlacement, SPProblem, SPSolution};
use jagua_rs::Instant;
use log::{info, warn};
use ordered_float::OrderedFloat;
use rand::prelude::Distribution;
use rand::rngs::Xoshiro256PlusPlus;
use rand::{Rng, SeedableRng};
use rand_distr::Normal;
use std::cmp::Reverse;
use std::fs;
use std::path::{Path, PathBuf};

pub const BEST_KITS_FILE: &str = "best_kits.json";

#[derive(Debug, Clone)]
pub struct KnapsackParams {
    /// Fixed strip width L.
    pub target_width: f32,
    /// One kit: (internal item index, quantity per kit).
    pub kit: Vec<(usize, usize)>,
    /// Number of kits placed before the first separation.
    pub start_kits: usize,
    /// Where each new best layout is written (atomically).
    pub out_path: PathBuf,
}

impl KnapsackParams {
    /// Returns `None` unless `SPARROW_KNAPSACK=1`.
    /// `SPARROW_KIT_DEMAND` holds external item ids: "id:qty,id:qty,...".
    pub fn from_env(instance: &SPInstance, output_dir: &Path) -> Result<Option<Self>> {
        if std::env::var("SPARROW_KNAPSACK").ok().as_deref() != Some("1") {
            return Ok(None);
        }
        let target_width = std::env::var("SPARROW_TARGET_WIDTH")
            .context("SPARROW_KNAPSACK=1 requires SPARROW_TARGET_WIDTH")?
            .trim()
            .parse::<f32>()
            .context("SPARROW_TARGET_WIDTH is not a number")?;
        ensure!(target_width > 0.0, "SPARROW_TARGET_WIDTH must be positive");
        let spec = std::env::var("SPARROW_KIT_DEMAND").context("SPARROW_KNAPSACK=1 requires SPARROW_KIT_DEMAND")?;
        let mut kit: Vec<(usize, usize)> = vec![];
        for entry in spec.split(',').map(str::trim).filter(|e| !e.is_empty()) {
            let (id, qty) = entry.split_once(':').with_context(|| format!("bad kit entry '{entry}' (want id:qty)"))?;
            let id = id.trim().parse::<u64>().with_context(|| format!("bad item id in '{entry}'"))?;
            let qty = qty.trim().parse::<usize>().with_context(|| format!("bad quantity in '{entry}'"))?;
            if qty == 0 {
                continue;
            }
            let idx = instance.item_idx(id).with_context(|| format!("kit item {id} is not in the instance (zero demand?)"))?;
            match kit.iter_mut().find(|(i, _)| *i == idx) {
                Some((_, q)) => *q += qty,
                None => kit.push((idx, qty)),
            }
        }
        ensure!(!kit.is_empty(), "SPARROW_KIT_DEMAND describes an empty kit");
        let start_kits = match std::env::var("SPARROW_START_KITS") {
            Ok(s) => s.trim().parse::<usize>().context("SPARROW_START_KITS is not an integer")?,
            Err(_) => 1,
        };
        Ok(Some(Self {
            target_width,
            kit,
            start_kits: start_kits.max(1),
            out_path: output_dir.join(BEST_KITS_FILE),
        }))
    }

    /// Largest kit count the imported demand allows.
    pub fn max_kits(&self, instance: &SPInstance) -> usize {
        self.kit.iter().map(|&(idx, q)| instance.item_qty(idx) / q).min().unwrap_or(0)
    }
}

/// Algorithm: fixed-width knapsack variant of the exploration phase (Algorithm 12).
/// Returns the best feasible layout and its kit count, if any was found.
pub fn knapsack_optimize(
    instance: SPInstance,
    mut rng: Xoshiro256PlusPlus,
    sol_listener: &mut impl SolutionListener,
    term: &impl Terminator,
    config: &ExplorationConfig,
    params: &KnapsackParams,
    initial_solution: Option<&SPSolution>,
) -> Result<Option<(usize, SPSolution)>> {
    let start = Instant::now();
    let max_kits = params.max_kits(&instance);
    ensure!(max_kits >= 1, "instance demand does not cover a single kit");

    let mut prob = SPProblem::new(instance)?;
    if let Some(sol) = initial_solution {
        // A partial warm start is legal: missing items stay in `item_demand_qtys`.
        prob.restore(sol);
    }
    // Items right of L (from a wider warm start) collide with the container; the separator pulls them in.
    prob.change_strip_width(params.target_width)?;

    let mut sep = Separator::new(prob, Xoshiro256PlusPlus::seed_from_u64(rng.next_u64()), config.separator_config);
    let mut kits = complete_kits(&sep.prob, &params.kit);
    while kits < params.start_kits.min(max_kits) {
        insert_kit(&mut sep, &params.kit, kits + 1);
        kits = complete_kits(&sep.prob, &params.kit);
    }
    info!("[KNAP] start: {} kits ({} items) at width {:.3}, max kits {}", kits, sep.prob.n_placed_items(), params.target_width, max_kits);

    let mut best: Option<(usize, SPSolution)> = None;
    let mut infeas_pool: Vec<(SPSolution, f32)> = vec![];

    while !term.kill() {
        let (sol, ct) = sep.separate(term, sol_listener);
        let loss = ct.get_total_loss();
        if loss == 0.0 {
            info!("[KNAP] feasible with {} kits ({} items, dens {:.3}%, t {:.1}s)", kits, sol.layout_snapshot().placed_items().len(), sol.density() * 100.0, start.elapsed().as_secs_f64());
            if let Err(e) = write_best(&params.out_path, kits, &sol, start) {
                warn!("[KNAP] could not write {}: {e:#}", params.out_path.display());
            }
            sol_listener.report(ReportType::ExplFeas, &sol);
            best = Some((kits, sol));
            infeas_pool.clear();
            if kits >= max_kits {
                info!("[KNAP] reached the imported demand limit ({} kits), stopping", max_kits);
                break;
            }
            let (n_clear, n_new) = insert_kit(&mut sep, &params.kit, kits + 1);
            kits = complete_kits(&sep.prob, &params.kit);
            info!("[KNAP] inserted kit -> {} kits: {}/{} items placed without overlap, loss {:.3}", kits, n_clear, n_new, sep.ct.get_total_loss());
        } else {
            if term.kill() {
                break;
            }
            info!("[KNAP] {} kits not separated yet (loss {:.3}), disrupting", kits, loss);
            match infeas_pool.binary_search_by(|(_, l)| l.partial_cmp(&loss).unwrap()) {
                Ok(idx) | Err(idx) => infeas_pool.insert(idx, (sol, loss)),
            }
            let selected_idx = {
                let distribution = Normal::new(0.0, config.solution_pool_distribution_stddev).unwrap();
                let sample: f32 = distribution.sample(&mut sep.rng);
                (sample.abs().min(0.999) * infeas_pool.len() as f32) as usize
            };
            // Same as exploration: the tracker (and its GLS weights) is rebuilt after a rollback + disruption.
            sep.rollback(&infeas_pool[selected_idx].0, None);
            disrupt_solution(&mut sep, config);
        }
    }
    info!("[KNAP] finished: best {} kits after {:.1}s", best.as_ref().map_or(0, |(k, _)| *k), start.elapsed().as_secs_f64());
    Ok(best)
}

/// Placed quantity per internal item index (instance demand minus remaining demand).
fn placed_counts(prob: &SPProblem) -> Vec<usize> {
    (0..prob.instance().items.len())
        .map(|i| prob.instance().item_qty(i) - prob.item_demand_qtys()[i])
        .collect()
}

fn complete_kits(prob: &SPProblem, kit: &[(usize, usize)]) -> usize {
    let counts = placed_counts(prob);
    kit.iter().map(|&(idx, q)| counts[idx] / q).min().unwrap_or(0)
}

/// Adds the items missing for `target_kits` complete kits to the current layout.
/// Each item first tries a collision-free left-bottom placement (the LBF constructor's search);
/// otherwise it is dropped at a random pose and then moved to its least-overlap sampled pose
/// with the separator's own evaluator (focussed + container samples, coordinate descent).
/// GLS weights of pairs that already existed are carried over.
/// Returns (items placed without overlap, items added).
fn insert_kit(sep: &mut Separator, kit: &[(usize, usize)], target_kits: usize) -> (usize, usize) {
    let counts = placed_counts(&sep.prob);
    let mut queue = kit.iter()
        .flat_map(|&(idx, q)| std::iter::repeat_n(idx, (target_kits * q).saturating_sub(counts[idx])))
        .collect_vec();
    queue.sort_by_cached_key(|&idx| {
        let shape = sep.prob.instance().item(idx).shape_cd();
        Reverse(OrderedFloat(shape.surrogate().convex_hull_area * shape.diameter()))
    });
    let n_new = queue.len();

    let mut n_clear = 0;
    let mut new_keys = Vec::with_capacity(n_new);
    for item_idx in queue {
        let item = sep.prob.instance().item(item_idx).clone();
        let d_transf = {
            let layout = sep.prob.layout();
            let evaluator = LBFEvaluator::new(layout, &item);
            let (best, _) = search_placement(layout, &item, None, evaluator, LBF_SAMPLE_CONFIG, &mut sep.rng);
            match best {
                Some((dt, SampleEval::Clear { .. })) => {
                    n_clear += 1;
                    dt
                }
                _ => {
                    let sampler = UniformBBoxSampler::new(
                        layout.container().outer_cd().bbox(),
                        &item,
                        layout.container().outer_cd().bbox(),
                    );
                    match sampler {
                        Some(sampler) => sampler.sample(&mut sep.rng),
                        None => DTransformation::empty(),
                    }
                }
            }
        };
        new_keys.push(sep.prob.place_item(SPPlacement { item_idx, d_transf }));
    }

    sep.ct = CollisionTracker::new_keeping_weights(sep.prob.layout(), &sep.ct);

    for pk in new_keys {
        if sep.ct.get_loss(pk) == 0.0 {
            continue;
        }
        let item = sep.prob.layout().placed_items()[pk].item().clone();
        let best = {
            let layout = sep.prob.layout();
            let evaluator = SeparationEvaluator::new(layout, &item, pk, &sep.ct);
            search_placement(layout, &item, Some(pk), evaluator, sep.config.sample_config, &mut sep.rng).0
        };
        if let Some((dt, _)) = best {
            sep.move_item(pk, dt);
        }
    }
    // Workers re-sync from the master (`SeparatorWorker::load`) at every iteration of `separate`.
    (n_clear, n_new)
}

/// Writes {kits, elapsed_sec, strip_width, solution} to `path` via a temp file + rename.
fn write_best(path: &Path, kits: usize, sol: &SPSolution, start: Instant) -> Result<()> {
    let doc = serde_json::json!({
        "kits": kits,
        "n_items": sol.layout_snapshot().placed_items().len(),
        "elapsed_sec": start.elapsed().as_secs_f64(),
        "strip_width": sol.strip_width(),
        "solution": jagua_rs::probs::spp::io::export(sol, *EPOCH),
    });
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let tmp = path.with_extension("json.tmp");
    fs::write(&tmp, serde_json::to_vec(&doc)?)?;
    fs::rename(&tmp, path)?;
    Ok(())
}
