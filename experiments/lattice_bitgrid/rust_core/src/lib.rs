//! BOLT v3 CPU core (`experiments/lattice_bitgrid`).
//!
//! Shared base (owner: integration): [`geom`], [`layout`], [`instance`].
//! Stage 1 modules, implemented against the contracts written at the top of each file and in
//! `CONTRACTS.md`: [`lattice`], [`bitgrid`], [`snap`], [`solver`] (+ `main.rs`).
//! Stage 3 modules: [`yband`], [`super_dimer`].

pub mod bitgrid;
pub mod compact;
pub mod fill;
pub mod geom;
pub mod instance;
pub mod lattice;
pub mod layout;
pub mod snap;
pub mod solver;
pub mod strat_lattice;
pub mod strat_next;
pub mod strat_rr;
pub mod strat_stack;
pub mod super_dimer;
pub mod yband;
