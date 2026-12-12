"""Add a native add-a-kit (knapsack) mode to sparrow 6186a79, on top of patch_sparrow.py.

Usage: python patch_knapsack.py <sparrow checkout>   (run patch_sparrow.py first)

Edits (each anchor asserted exactly once):
  src/optimizer/knapsack.rs  new file, copied from rust_knapsack/knapsack.rs
  src/optimizer/mod.rs       `pub mod knapsack;`
  src/optimizer/explore.rs   `disrupt_solution` becomes pub(crate)
  src/quantify/tracker.rs    `CollisionTracker::new_keeping_weights`
  cli/src/cli.rs             SPARROW_KNAPSACK=1 branch before `optimize`
Without SPARROW_KNAPSACK=1 the CLI behaves exactly as the patch_sparrow.py build.
"""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent


def edit(root, rel, old, new):
    path = root/rel
    src = path.read_bytes().decode()  # keep LF line endings on any OS
    assert src.count(old) == 1, f'anchor drift in {rel}: {old[:60]!r}'
    path.write_bytes(src.replace(old, new).encode())
    print('patched', rel)


def main(root):
    root = Path(root)
    assert b"SPARROW_TARGET_WIDTH" in (root/"src/optimizer/explore.rs").read_bytes(), 'run patch_sparrow.py first'

    shutil.copyfile(HERE/'knapsack.rs', root/'src/optimizer/knapsack.rs')
    print('added src/optimizer/knapsack.rs')

    edit(root, 'src/optimizer/mod.rs', 'pub mod compress;\n', 'pub mod compress;\npub mod knapsack;\n')

    edit(root, 'src/optimizer/explore.rs',
         'fn disrupt_solution(sep: &mut Separator, config: &ExplorationConfig) {\n',
         'pub(crate) fn disrupt_solution(sep: &mut Separator, config: &ExplorationConfig) {\n')

    old_save = '    pub fn save(&self) -> CTSnapshot {\n        self.clone()\n    }\n'
    new_save = old_save + (
        '\n'
        '    /// Builds a tracker for `l`, carrying over the GLS weights of every item pair (and container entry)\n'
        '    /// whose keys `old` already tracked. New items start with weight 1.0.\n'
        '    pub fn new_keeping_weights(l: &Layout, old: &CollisionTracker) -> Self {\n'
        '        let mut ct = Self::new(l);\n'
        '        let shared: Vec<(usize, usize)> = ct.pk_idx_map.iter()\n'
        '            .filter_map(|(pk, &new_idx)| old.pk_idx_map.get(pk).map(|&old_idx| (new_idx, old_idx)))\n'
        '            .collect();\n'
        '        for (i, &(n1, o1)) in shared.iter().enumerate() {\n'
        '            ct.container_collisions[n1].weight = old.container_collisions[o1].weight;\n'
        '            for &(n2, o2) in &shared[i..] {\n'
        '                ct.pair_collisions[(n1, n2)].weight = old.pair_collisions[(o1, o2)].weight;\n'
        '            }\n'
        '        }\n'
        '        ct\n'
        '    }\n'
    )
    edit(root, 'src/quantify/tracker.rs', old_save, new_save)

    old_cli = '    info!("[MAIN] loaded instance {} with #{} items", ext_instance.name, instance.total_item_qty());\n'
    new_cli = old_cli + (
        '\n'
        '    if let Some(params) = sparrow::optimizer::knapsack::KnapsackParams::from_env(&instance, Path::new(OUTPUT_DIR))? {\n'
        '        use sparrow::util::terminator::Terminator;\n'
        '        warn!("[MAIN] knapsack mode: width {}, kit {:?}, start kits {}", params.target_width, params.kit, params.start_kits);\n'
        '        let mut terminator = CtrlCTerminator::new();\n'
        '        terminator.new_timeout(config.expl_cfg.time_limit + config.cmpr_cfg.time_limit);\n'
        '        let best = sparrow::optimizer::knapsack::knapsack_optimize(\n'
        '            instance,\n'
        '            rng,\n'
        '            &mut sparrow::util::listener::DummySolListener,\n'
        '            &terminator,\n'
        '            &config.expl_cfg,\n'
        '            &params,\n'
        '            initial_solution.as_ref(),\n'
        '        )?;\n'
        '        match best {\n'
        '            Some((kits, _)) => info!("[MAIN] knapsack finished with {} kits ({})", kits, params.out_path.display()),\n'
        '            None => warn!("[MAIN] knapsack found no feasible layout"),\n'
        '        }\n'
        '        return Ok(());\n'
        '    }\n'
    )
    edit(root, 'cli/src/cli.rs', old_cli, new_cli)


if __name__ == '__main__':
    main(sys.argv[1])
