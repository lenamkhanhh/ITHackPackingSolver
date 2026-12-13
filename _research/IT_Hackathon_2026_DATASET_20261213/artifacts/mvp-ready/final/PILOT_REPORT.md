# Validated MVP pilot

{
  "status": "PASS",
  "runs": 208,
  "rejudged": 208,
  "canonical_runs": 160,
  "rotation_runs": 48,
  "logical_cpus": 3,
  "budget_seconds": 120,
  "execution_status": {
    "OK": 208
  },
  "accepted_runs": 208,
  "totals": {
    "BTC/current_mrr180": {
      "canonical_cases": 20,
      "runs": 40,
      "kits_sum": 645,
      "waste_sum_mm2": 72871338.162067,
      "mean_utilization": 0.7975796162164805,
      "zero_runs": 0,
      "invalid_runs": 0,
      "execution_status": {
        "OK": 40
      }
    },
    "BTC/vinh": {
      "canonical_cases": 20,
      "runs": 40,
      "kits_sum": 624,
      "waste_sum_mm2": 80599224.61307698,
      "mean_utilization": 0.7761132649636749,
      "zero_runs": 0,
      "invalid_runs": 0,
      "execution_status": {
        "OK": 40
      }
    },
    "Vinh/current_mrr180": {
      "canonical_cases": 20,
      "runs": 40,
      "kits_sum": 1366,
      "waste_sum_mm2": 118792195.9640327,
      "mean_utilization": 0.670021677877687,
      "zero_runs": 0,
      "invalid_runs": 0,
      "execution_status": {
        "OK": 40
      }
    },
    "Vinh/vinh": {
      "canonical_cases": 20,
      "runs": 40,
      "kits_sum": 1467,
      "waste_sum_mm2": 100474198.80588037,
      "mean_utilization": 0.7209050033169989,
      "zero_runs": 0,
      "invalid_runs": 0,
      "execution_status": {
        "OK": 40
      }
    }
  },
  "paired_delta_n": {
    "BTC": {
      "mean": 0.525,
      "ci95": [
        0.275,
        0.8
      ],
      "replicates": 10000,
      "bootstrap_seed": 20261213,
      "families": 20,
      "root_seeds_per_family": 2,
      "method": "paired family -> shared seed-index hierarchical bootstrap",
      "scope": "pilot inference only; two seeds do not establish per-case superiority",
      "delta_definition": "current_mrr180 minus vinh"
    },
    "Vinh": {
      "mean": -2.525,
      "ci95": [
        -4.35,
        -0.8
      ],
      "replicates": 10000,
      "bootstrap_seed": 20261213,
      "families": 20,
      "root_seeds_per_family": 2,
      "method": "paired family -> shared seed-index hierarchical bootstrap",
      "scope": "pilot inference only; two seeds do not establish per-case superiority",
      "delta_definition": "current_mrr180 minus vinh"
    }
  },
  "rotation_paired_delta_n": {
    "current_mrr180": {
      "mean": -1.875,
      "ci95": [
        -4.958333333333333,
        0.6666666666666666
      ],
      "replicates": 10000,
      "bootstrap_seed": 20261213,
      "families": 12,
      "root_seeds_per_family": 2,
      "method": "paired family -> shared seed-index hierarchical bootstrap",
      "scope": "pilot inference only; two seeds do not establish per-case superiority",
      "delta_definition": "rotated minus canonical, complete paired family/root seed",
      "zero_rotated_runs": 0
    },
    "vinh": {
      "mean": -1.25,
      "ci95": [
        -1.75,
        -0.7916666666666666
      ],
      "replicates": 10000,
      "bootstrap_seed": 20261213,
      "families": 12,
      "root_seeds_per_family": 2,
      "method": "paired family -> shared seed-index hierarchical bootstrap",
      "scope": "pilot inference only; two seeds do not establish per-case superiority",
      "delta_definition": "rotated minus canonical, complete paired family/root seed",
      "zero_rotated_runs": 0
    }
  },
  "limits": [
    "dev pilot, not locked evaluation or test-distribution estimate",
    "Vinh root seed labels repetitions; CLI does not expose RNG seed",
    "two root seeds, third-seed noise diagnostic not run",
    "different repository hosts; within-family solvers/seeds/rotation share one runner",
    "WA/utilization are transforms of n on fixed input, not independent evidence"
  ]
}
