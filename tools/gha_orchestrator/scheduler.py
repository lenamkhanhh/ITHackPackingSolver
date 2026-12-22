"""Load-balanced job scheduler across multiple GitHub Actions accounts."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .config import ComputeConfig, JobSpec, RepoConfig


@dataclass(frozen=True)
class ShardAssignment:
    """Allocated jobs and load projection for a single compute repository."""

    owner: str
    repo: str
    max_parallel: int
    weight: float
    jobs: tuple[JobSpec, ...]
    total_estimated_s: float
    max_job_sequential_budget_s: int
    estimated_waves: int

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"

    @property
    def batch_ids(self) -> list[str]:
        return [j.batch_id for j in self.jobs]

    def to_dict(self) -> dict[str, object]:
        return {
            "owner": self.owner,
            "repo": self.repo,
            "full_name": self.full_name,
            "max_parallel": self.max_parallel,
            "weight": self.weight,
            "job_count": len(self.jobs),
            "batch_ids": self.batch_ids,
            "total_estimated_s": round(self.total_estimated_s, 3),
            "max_job_sequential_budget_s": self.max_job_sequential_budget_s,
            "estimated_waves": self.estimated_waves,
        }


def schedule_jobs(
    jobs: list[JobSpec],
    repos: list[RepoConfig],
    compute: ComputeConfig,
) -> list[ShardAssignment]:
    """Allocate jobs across repos using deterministic LPT load balancing.

    Heavy jobs are placed first onto the repo with the lowest weighted load
    (total_estimated_s / weight), breaking ties by wave utilization and repo order.
    Every account respects its configured max_parallel (hard-capped at <= 20).
    """
    enabled = [r for r in repos if r.enabled]
    if not enabled:
        raise ValueError("No enabled repos available for scheduling")

    buckets: list[list[JobSpec]] = [[] for _ in enabled]
    loads: list[float] = [0.0 for _ in enabled]

    ranked_jobs = sorted(
        jobs,
        key=lambda j: (
            -j.effective_estimated_s(compute.runs_per_job, compute.solver_budget_s),
            j.batch_id,
        ),
    )

    for job in ranked_jobs:
        est = job.effective_estimated_s(compute.runs_per_job, compute.solver_budget_s)
        best_idx = min(
            range(len(enabled)),
            key=lambda i: (
                loads[i] / enabled[i].weight,
                len(buckets[i]) / enabled[i].max_parallel,
                i,
            ),
        )
        buckets[best_idx].append(job)
        loads[best_idx] += est

    assignments: list[ShardAssignment] = []
    for idx, repo in enumerate(enabled):
        assigned = sorted(buckets[idx], key=lambda j: j.batch_id)
        max_seq = max(
            (
                j.sequential_budget_s(compute.runs_per_job, compute.solver_budget_s)
                for j in assigned
            ),
            default=0,
        )
        waves = math.ceil(len(assigned) / repo.max_parallel) if assigned else 0
        assignments.append(
            ShardAssignment(
                owner=repo.owner,
                repo=repo.repo,
                max_parallel=repo.max_parallel,
                weight=repo.weight,
                jobs=tuple(assigned),
                total_estimated_s=loads[idx],
                max_job_sequential_budget_s=max_seq,
                estimated_waves=waves,
            )
        )
    return assignments
