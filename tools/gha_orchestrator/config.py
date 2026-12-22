"""Configuration schema, path resolution, and strict validation."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from typing import Any

MAX_PARALLEL_HARD_LIMIT = 20
MAX_WORKFLOW_TIMEOUT_MINUTES = 360
MIN_RETENTION_DAYS = 1
MAX_RETENTION_DAYS = 90


class ConfigError(ValueError):
    """Raised when an orchestrator configuration is invalid."""


@dataclass(frozen=True)
class RepoAuthConfig:
    """Per-account authentication configuration without mutating global gh state."""

    mode: str = "gh_default"  # gh_default | token_env | token_file
    token_env: str | None = None
    token_file: str | None = None

    def validate(self, owner: str) -> None:
        if self.mode not in {"gh_default", "token_env", "token_file"}:
            raise ConfigError(
                f"Repo '{owner}': invalid auth.mode '{self.mode}' "
                "(expected gh_default, token_env, or token_file)"
            )
        if self.mode == "token_env" and not self.token_env:
            raise ConfigError(f"Repo '{owner}': auth.token_env is required for mode=token_env")
        if self.mode == "token_file" and not self.token_file:
            raise ConfigError(f"Repo '{owner}': auth.token_file is required for mode=token_file")


@dataclass(frozen=True)
class RepoConfig:
    """Single GitHub compute repository configuration."""

    owner: str
    repo: str = "geo-sweeps"
    max_parallel: int = MAX_PARALLEL_HARD_LIMIT
    weight: float = 1.0
    enabled: bool = True
    auth: RepoAuthConfig = field(default_factory=RepoAuthConfig)

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"

    def validate(self) -> None:
        if not self.owner or "/" in self.owner or " " in self.owner:
            raise ConfigError(f"Invalid repo owner: {self.owner!r}")
        if not self.repo or "/" in self.repo or " " in self.repo:
            raise ConfigError(f"Invalid repo name for {self.owner!r}: {self.repo!r}")
        if not (1 <= self.max_parallel <= MAX_PARALLEL_HARD_LIMIT):
            raise ConfigError(
                f"Repo '{self.full_name}': max_parallel={self.max_parallel} must be in 1..{MAX_PARALLEL_HARD_LIMIT}"
            )
        if self.weight <= 0 or not math.isfinite(self.weight):
            raise ConfigError(f"Repo '{self.full_name}': weight must be a finite positive number")
        self.auth.validate(self.owner)


@dataclass(frozen=True)
class EncryptionConfig:
    """Encryption settings compatible with Phase 0 OpenSSL PBKDF2 sealing."""

    secret_name: str = "MVP_ARTIFACT_KEY"
    key_env: str = "MVP_ARTIFACT_KEY"
    key_file_env: str = "MVP_ARTIFACT_KEY_FILE"
    key_file: str | None = None
    auto_discover_git_key: bool = True
    git_key_filename: str = "ithack-mvp-dataset-20261213-artifact.key"
    cipher: str = "aes-256-cbc"
    pbkdf2_iter: int = 200000
    openssl_bin: str = "openssl"

    def validate(self) -> None:
        if not self.secret_name:
            raise ConfigError("encryption.secret_name cannot be empty")
        if self.cipher != "aes-256-cbc":
            raise ConfigError(
                f"Unsupported encryption.cipher '{self.cipher}' (expected 'aes-256-cbc')"
            )
        if self.pbkdf2_iter < 10000:
            raise ConfigError("encryption.pbkdf2_iter must be >= 10000")


@dataclass(frozen=True)
class ComputeConfig:
    """Explicit separation between solver budget and Actions workflow timeout."""

    cpus: int | None = 3
    solver_budget_s: int = 0
    runs_per_job: int = 1
    overhead_minutes: int = 10
    workflow_timeout_minutes: int | None = None
    runs_on: str = "ubuntu-24.04"
    python_version: str = "3.12"
    pip_packages: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)

    def required_timeout_minutes(self, max_job_budget_s: int | None = None) -> int:
        sequential_s = (
            max_job_budget_s
            if max_job_budget_s is not None
            else self.solver_budget_s * self.runs_per_job
        )
        return math.ceil(sequential_s / 60.0) + self.overhead_minutes

    def resolved_timeout_minutes(self, max_job_budget_s: int | None = None) -> int:
        required = self.required_timeout_minutes(max_job_budget_s)
        if self.workflow_timeout_minutes is None:
            return max(1, required)
        return self.workflow_timeout_minutes

    def validate(self, max_job_budget_s: int | None = None) -> None:
        if self.cpus is not None and self.cpus < 1:
            raise ConfigError("compute.cpus must be >= 1 or null")
        if self.solver_budget_s < 0:
            raise ConfigError("compute.solver_budget_s must be >= 0")
        if self.runs_per_job < 1:
            raise ConfigError("compute.runs_per_job must be >= 1")
        if self.overhead_minutes < 1:
            raise ConfigError("compute.overhead_minutes must be >= 1")
        required = self.required_timeout_minutes(max_job_budget_s)
        resolved = self.resolved_timeout_minutes(max_job_budget_s)
        if resolved < required:
            seq_s = (
                max_job_budget_s
                if max_job_budget_s is not None
                else self.solver_budget_s * self.runs_per_job
            )
            raise ConfigError(
                f"compute.workflow_timeout_minutes={resolved} is too small to cover "
                f"sequential budget ({seq_s}s) + overhead ({self.overhead_minutes}m) = {required}m"
            )
        if resolved > MAX_WORKFLOW_TIMEOUT_MINUTES:
            raise ConfigError(
                f"compute.workflow_timeout_minutes={resolved} exceeds GitHub Actions limit "
                f"({MAX_WORKFLOW_TIMEOUT_MINUTES}m)"
            )


@dataclass(frozen=True)
class JobSpec:
    """Single matrix batch job specification."""

    batch_id: str
    estimated_s: float | None = None
    runs_per_job: int | None = None
    solver_budget_s: int | None = None
    inputs: tuple[str, ...] = ()
    params: dict[str, Any] = field(default_factory=dict)

    def effective_runs(self, default_runs: int) -> int:
        return self.runs_per_job if self.runs_per_job is not None else default_runs

    def effective_solver_budget_s(self, default_budget_s: int) -> int:
        return self.solver_budget_s if self.solver_budget_s is not None else default_budget_s

    def sequential_budget_s(self, default_runs: int, default_budget_s: int) -> int:
        return self.effective_runs(default_runs) * self.effective_solver_budget_s(default_budget_s)

    def effective_estimated_s(self, default_runs: int, default_budget_s: int) -> float:
        if self.estimated_s is not None:
            return float(self.estimated_s)
        seq = float(self.sequential_budget_s(default_runs, default_budget_s))
        return seq if seq > 0 else 1.0


@dataclass(frozen=True)
class PayloadEntry:
    """Mapping from a local source file/directory to a target path inside pack.enc."""

    source: str
    target: str
    executable: bool = False


@dataclass(frozen=True)
class OrchestratorConfig:
    """Complete orchestrator configuration loaded from JSON."""

    run_tag: str
    state_dir: str
    command: str
    repos: tuple[RepoConfig, ...]
    compute: ComputeConfig = field(default_factory=ComputeConfig)
    encryption: EncryptionConfig = field(default_factory=EncryptionConfig)
    branch_prefix: str = "codex/"
    artifact_prefix: str = "multi-"
    artifact_retention_days: int = 7
    payload_files: tuple[PayloadEntry, ...] = ()
    input_dir: str | None = None
    input_target_prefix: str = "in"
    jobs: tuple[JobSpec, ...] = ()
    jobs_file: str | None = None
    git_author_name: str = "gha-orchestrator"
    git_author_email: str = "gha-orchestrator@users.noreply.github.com"
    transport_git_dir: str | None = None
    base_dir: Path = field(default_factory=Path.cwd)
    config_path: Path | None = None

    @property
    def enabled_repos(self) -> tuple[RepoConfig, ...]:
        return tuple(r for r in self.repos if r.enabled)

    def resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        if p.is_absolute():
            return p
        return (self.base_dir / p).resolve()

    def resolved_state_dir(self) -> Path:
        return self.resolve_path(self.state_dir)

    def resolved_transport_git_dir(self) -> Path:
        if self.transport_git_dir:
            return self.resolve_path(self.transport_git_dir)
        return self.resolved_state_dir() / "_transport.git"

    def resolved_input_dir(self) -> Path | None:
        if not self.input_dir:
            return None
        return self.resolve_path(self.input_dir)

    def load_jobs(self) -> list[JobSpec]:
        jobs = list(self.jobs)
        if self.jobs_file:
            jf = self.resolve_path(self.jobs_file)
            if not jf.exists():
                raise ConfigError(f"jobs_file not found: {jf}")
            raw = json.loads(jf.read_text(encoding="utf-8"))
            items = raw["jobs"] if isinstance(raw, dict) and "jobs" in raw else raw
            if not isinstance(items, list):
                raise ConfigError(f"jobs_file must contain a JSON list or {{'jobs': [...]}}: {jf}")
            for item in items:
                jobs.append(_parse_job(item))
        return jobs

    def max_job_sequential_budget_s(self, jobs: list[JobSpec] | None = None) -> int:
        job_list = jobs if jobs is not None else self.load_jobs()
        default_seq = self.compute.solver_budget_s * self.compute.runs_per_job
        if not job_list:
            return default_seq
        return max(
            [default_seq]
            + [
                j.sequential_budget_s(self.compute.runs_per_job, self.compute.solver_budget_s)
                for j in job_list
            ]
        )

    def validate(self, check_jobs: bool = True) -> None:
        if not self.run_tag or any(c.isspace() for c in self.run_tag):
            raise ConfigError(f"Invalid run_tag: {self.run_tag!r}")
        if not self.command.strip():
            raise ConfigError("command cannot be empty")
        if not self.branch_prefix or self.branch_prefix.startswith("/"):
            raise ConfigError(f"Invalid branch_prefix: {self.branch_prefix!r}")
        if not self.artifact_prefix:
            raise ConfigError("artifact_prefix cannot be empty")
        if not (MIN_RETENTION_DAYS <= self.artifact_retention_days <= MAX_RETENTION_DAYS):
            raise ConfigError(
                f"artifact_retention_days={self.artifact_retention_days} "
                f"must be in {MIN_RETENTION_DAYS}..{MAX_RETENTION_DAYS}"
            )
        if not self.enabled_repos:
            raise ConfigError("At least one enabled repository is required")
        seen_owners: set[str] = set()
        for repo in self.repos:
            repo.validate()
            key = repo.full_name.lower()
            if key in seen_owners:
                raise ConfigError(f"Duplicate repository in config: {repo.full_name}")
            seen_owners.add(key)
        self.encryption.validate()
        jobs = self.load_jobs() if check_jobs else list(self.jobs)
        if check_jobs:
            if not jobs:
                raise ConfigError("At least one job must be defined in jobs or jobs_file")
            seen_ids: set[str] = set()
            for j in jobs:
                if not j.batch_id or any(c in j.batch_id for c in ("/", "\\", "..", " ")):
                    raise ConfigError(f"Invalid job batch_id: {j.batch_id!r}")
                if j.batch_id in seen_ids:
                    raise ConfigError(f"Duplicate job batch_id: {j.batch_id!r}")
                seen_ids.add(j.batch_id)
                if j.estimated_s is not None and (j.estimated_s <= 0 or not math.isfinite(j.estimated_s)):
                    raise ConfigError(f"Job '{j.batch_id}': estimated_s must be finite and > 0")
                if j.runs_per_job is not None and j.runs_per_job < 1:
                    raise ConfigError(f"Job '{j.batch_id}': runs_per_job must be >= 1")
                if j.solver_budget_s is not None and j.solver_budget_s < 0:
                    raise ConfigError(f"Job '{j.batch_id}': solver_budget_s must be >= 0")
        self.compute.validate(self.max_job_sequential_budget_s(jobs))

    def sanitized_dict(self) -> dict[str, Any]:
        """Return a secret-free summary dictionary safe for manifests and logs."""
        return {
            "run_tag": self.run_tag,
            "branch_prefix": self.branch_prefix,
            "artifact_prefix": self.artifact_prefix,
            "artifact_retention_days": self.artifact_retention_days,
            "command": self.command,
            "repos": [
                {
                    "owner": r.owner,
                    "repo": r.repo,
                    "max_parallel": r.max_parallel,
                    "weight": r.weight,
                    "enabled": r.enabled,
                    "auth_mode": r.auth.mode,
                }
                for r in self.repos
            ],
            "compute": {
                "cpus": self.compute.cpus,
                "solver_budget_s": self.compute.solver_budget_s,
                "runs_per_job": self.compute.runs_per_job,
                "overhead_minutes": self.compute.overhead_minutes,
                "workflow_timeout_minutes": self.compute.resolved_timeout_minutes(
                    self.max_job_sequential_budget_s()
                ),
                "runs_on": self.compute.runs_on,
                "python_version": self.compute.python_version,
                "pip_packages": list(self.compute.pip_packages),
            },
            "encryption": {
                "secret_name": self.encryption.secret_name,
                "cipher": self.encryption.cipher,
                "pbkdf2_iter": self.encryption.pbkdf2_iter,
            },
        }


def _parse_job(raw: dict[str, Any]) -> JobSpec:
    if not isinstance(raw, dict):
        raise ConfigError(f"Each job must be a JSON object, got {type(raw).__name__}")
    batch_id = str(raw.get("batch_id") or raw.get("job") or raw.get("id") or "").strip()
    if not batch_id:
        raise ConfigError(f"Job missing batch_id/job/id: {raw!r}")
    inputs_raw = raw.get("inputs") or []
    if isinstance(inputs_raw, str):
        inputs_raw = [inputs_raw]
    return JobSpec(
        batch_id=batch_id,
        estimated_s=float(raw["estimated_s"]) if raw.get("estimated_s") is not None else None,
        runs_per_job=int(raw["runs_per_job"]) if raw.get("runs_per_job") is not None else None,
        solver_budget_s=(
            int(raw["solver_budget_s"]) if raw.get("solver_budget_s") is not None else None
        ),
        inputs=tuple(str(x) for x in inputs_raw),
        params=dict(raw.get("params") or {}),
    )


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_config(
    config_path: str | Path,
    *,
    run_tag_override: str | None = None,
    state_dir_override: str | None = None,
    key_file_override: str | None = None,
    local_override_path: str | Path | None = None,
) -> OrchestratorConfig:
    """Load JSON config (with optional local override file) and validate it."""
    path = Path(config_path).resolve()
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ConfigError("Top-level config must be a JSON object")

    if local_override_path:
        ov_path = Path(local_override_path).resolve()
        if not ov_path.exists():
            raise ConfigError(f"Override config file not found: {ov_path}")
        raw = _deep_merge(raw, json.loads(ov_path.read_text(encoding="utf-8-sig")))

    base_dir_raw = raw.get("base_dir")
    if base_dir_raw:
        bd = Path(base_dir_raw)
        base_dir = bd if bd.is_absolute() else (path.parent / bd).resolve()
    else:
        base_dir = path.parent

    repos_raw = raw.get("repos") or []
    repos: list[RepoConfig] = []
    for entry in repos_raw:
        if isinstance(entry, str):
            owner, repo = entry.split("/", 1) if "/" in entry else (entry, "geo-sweeps")
            repos.append(RepoConfig(owner=owner, repo=repo))
        elif isinstance(entry, dict):
            auth_raw = entry.get("auth") or {}
            auth = RepoAuthConfig(
                mode=str(auth_raw.get("mode", "gh_default")),
                token_env=auth_raw.get("token_env"),
                token_file=auth_raw.get("token_file"),
            )
            repos.append(
                RepoConfig(
                    owner=str(entry["owner"]),
                    repo=str(entry.get("repo", "geo-sweeps")),
                    max_parallel=int(entry.get("max_parallel", MAX_PARALLEL_HARD_LIMIT)),
                    weight=float(entry.get("weight", 1.0)),
                    enabled=bool(entry.get("enabled", True)),
                    auth=auth,
                )
            )
        else:
            raise ConfigError(f"Invalid repo entry: {entry!r}")

    comp_raw = raw.get("compute") or {}
    compute = ComputeConfig(
        cpus=int(comp_raw["cpus"]) if comp_raw.get("cpus") is not None else None,
        solver_budget_s=int(comp_raw.get("solver_budget_s", 0)),
        runs_per_job=int(comp_raw.get("runs_per_job", 1)),
        overhead_minutes=int(comp_raw.get("overhead_minutes", 10)),
        workflow_timeout_minutes=(
            int(comp_raw["workflow_timeout_minutes"])
            if comp_raw.get("workflow_timeout_minutes") is not None
            else None
        ),
        runs_on=str(comp_raw.get("runs_on", "ubuntu-24.04")),
        python_version=str(comp_raw.get("python_version", "3.12")),
        pip_packages=tuple(str(p) for p in (comp_raw.get("pip_packages") or [])),
        env={str(k): str(v) for k, v in (comp_raw.get("env") or {}).items()},
    )

    enc_raw = raw.get("encryption") or {}
    encryption = EncryptionConfig(
        secret_name=str(enc_raw.get("secret_name", "MVP_ARTIFACT_KEY")),
        key_env=str(enc_raw.get("key_env", "MVP_ARTIFACT_KEY")),
        key_file_env=str(enc_raw.get("key_file_env", "MVP_ARTIFACT_KEY_FILE")),
        key_file=key_file_override or enc_raw.get("key_file"),
        auto_discover_git_key=bool(enc_raw.get("auto_discover_git_key", True)),
        git_key_filename=str(
            enc_raw.get("git_key_filename", "ithack-mvp-dataset-20261213-artifact.key")
        ),
        cipher=str(enc_raw.get("cipher", "aes-256-cbc")),
        pbkdf2_iter=int(enc_raw.get("pbkdf2_iter", 200000)),
        openssl_bin=str(enc_raw.get("openssl_bin", "openssl")),
    )

    payload_raw = raw.get("payload_files") or []
    payload_files: list[PayloadEntry] = []
    for item in payload_raw:
        if isinstance(item, str):
            p_name = Path(item).name
            payload_files.append(PayloadEntry(source=item, target=p_name))
        elif isinstance(item, dict):
            payload_files.append(
                PayloadEntry(
                    source=str(item["source"]),
                    target=str(item["target"]),
                    executable=bool(item.get("executable", False)),
                )
            )
        else:
            raise ConfigError(f"Invalid payload_files entry: {item!r}")

    jobs = tuple(_parse_job(j) for j in (raw.get("jobs") or []))

    cfg = OrchestratorConfig(
        run_tag=str(run_tag_override or raw.get("run_tag") or ""),
        state_dir=str(state_dir_override or raw.get("state_dir") or ".gha_orchestrator_state"),
        command=str(raw.get("command") or ""),
        repos=tuple(repos),
        compute=compute,
        encryption=encryption,
        branch_prefix=str(raw.get("branch_prefix", "codex/")),
        artifact_prefix=str(raw.get("artifact_prefix", "multi-")),
        artifact_retention_days=int(raw.get("artifact_retention_days", 7)),
        payload_files=tuple(payload_files),
        input_dir=raw.get("input_dir"),
        input_target_prefix=str(raw.get("input_target_prefix", "in")),
        jobs=jobs,
        jobs_file=raw.get("jobs_file"),
        git_author_name=str(raw.get("git_author_name", "gha-orchestrator")),
        git_author_email=str(
            raw.get("git_author_email", "gha-orchestrator@users.noreply.github.com")
        ),
        transport_git_dir=raw.get("transport_git_dir"),
        base_dir=base_dir,
        config_path=path,
    )
    cfg.validate()
    return cfg
