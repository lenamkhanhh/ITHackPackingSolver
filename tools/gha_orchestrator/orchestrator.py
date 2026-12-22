"""Core orchestration engine: doctor, prepare, dispatch, status, collect, watch, cancel."""

from __future__ import annotations

import ast
import concurrent.futures as cf
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from typing import Any, Callable
import zipfile

from .config import OrchestratorConfig, RepoConfig
from .crypto import (
    CryptoError,
    KeyMaterial,
    hidden_subprocess_kwargs,
    openssl_crypt,
    resolve_key_material,
    safe_extract_out_tar_gz,
    seal_payload,
    sha256_bytes,
    sha256_file,
)
from .github_client import GitHubTransport, SubprocessGitHubClient
from .scheduler import ShardAssignment, schedule_jobs
from .workflow import render_workflow_yaml


class OrchestratorError(RuntimeError):
    """Raised when an orchestrator operation cannot safely proceed."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Orchestrator:
    """Resumable multi-account GitHub Actions sealed orchestrator."""

    def __init__(
        self,
        config: OrchestratorConfig,
        *,
        transport: GitHubTransport | None = None,
        key_resolver: Callable[[OrchestratorConfig], KeyMaterial] | None = None,
    ) -> None:
        self.config = config
        self.transport: GitHubTransport = transport or SubprocessGitHubClient(config)
        self._key_resolver = key_resolver or resolve_key_material

    @property
    def run_dir(self) -> Path:
        return self.config.resolved_state_dir() / self.config.run_tag

    @property
    def shards_dir(self) -> Path:
        return self.run_dir / "shards"

    @property
    def batches_dir(self) -> Path:
        return self.run_dir / "batches"

    @property
    def frozen_payload_dir(self) -> Path:
        return self.run_dir / "frozen_payload"

    def _repo_map(self) -> dict[str, RepoConfig]:
        return {r.owner: r for r in self.config.repos}

    def _select_owners(
        self, available: list[str], filter_accounts: list[str] | None
    ) -> list[str]:
        if not filter_accounts:
            return available
        wanted = set(filter_accounts)
        unknown = wanted - set(available)
        if unknown:
            raise OrchestratorError(f"Unknown account(s) for this run: {sorted(unknown)}")
        return [o for o in available if o in wanted]

    # ------------------------------------------------------------------
    # 1. doctor
    # ------------------------------------------------------------------
    def doctor(self, *, skip_remote: bool = False) -> dict[str, Any]:
        """Verify local tools, encryption key round-trip, config, and GitHub repo access."""
        tools: dict[str, dict[str, Any]] = {}
        for bin_name in ("python", "git", "gh", self.config.encryption.openssl_bin):
            found = shutil.which(bin_name)
            version_line = None
            if found:
                v_arg = "version" if bin_name == self.config.encryption.openssl_bin else "--version"
                proc = subprocess.run(
                    [found, v_arg],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=15,
                    **hidden_subprocess_kwargs(),
                )
                out = (proc.stdout or proc.stderr).strip().splitlines()
                version_line = out[0] if out else None
            tools[bin_name] = {"ok": bool(found), "path": found, "version": version_line}

        key_check: dict[str, Any] = {"ok": False}
        try:
            key = self._key_resolver(self.config)
            probe = b"gha-orchestrator-roundtrip-probe"
            enc = openssl_crypt(probe, key, self.config.encryption, decrypt=False)
            dec = openssl_crypt(enc, key, self.config.encryption, decrypt=True)
            key_check = {
                "ok": dec == probe,
                "source": key.source,
                "roundtrip_ok": dec == probe,
            }
        except Exception as exc:
            key_check = {"ok": False, "error": str(exc)}

        jobs = self.config.load_jobs()
        max_seq = self.config.max_job_sequential_budget_s(jobs)
        timeout_min = self.config.compute.resolved_timeout_minutes(max_seq)
        required_min = self.config.compute.required_timeout_minutes(max_seq)
        assignments = schedule_jobs(jobs, list(self.config.enabled_repos), self.config.compute)

        payload_check = self._check_payload_sources_exist()

        repo_checks: list[dict[str, Any]] = []
        if not skip_remote:
            enabled = list(self.config.enabled_repos)
            with cf.ThreadPoolExecutor(max_workers=min(6, max(1, len(enabled)))) as pool:
                infos = list(
                    pool.map(
                        lambda r: self.transport.check_repo_access(
                            r, self.config.encryption.secret_name
                        ),
                        enabled,
                    )
                )
            for repo, info in zip(enabled, infos):
                ok = bool(info.reachable and info.push_permission and info.secret_present is not False)
                repo_checks.append(
                    {
                        "owner": repo.owner,
                        "repo": repo.full_name,
                        "auth_mode": repo.auth.mode,
                        "max_parallel": repo.max_parallel,
                        "reachable": info.reachable,
                        "private": info.private,
                        "push_permission": info.push_permission,
                        "secret_name": self.config.encryption.secret_name,
                        "secret_present": info.secret_present,
                        "ok": ok,
                        "error": info.error,
                    }
                )

        all_tools_ok = all(t["ok"] for t in tools.values())
        all_repos_ok = True if skip_remote else all(r["ok"] for r in repo_checks)
        overall_ok = bool(all_tools_ok and key_check["ok"] and payload_check["ok"] and all_repos_ok)

        return {
            "ok": overall_ok,
            "checked_at": utc_now_iso(),
            "run_tag": self.config.run_tag,
            "state_dir": str(self.config.resolved_state_dir()),
            "tools": tools,
            "encryption_key": key_check,
            "payload_sources": payload_check,
            "schedule_preview": {
                "total_jobs": len(jobs),
                "enabled_repos": len(self.config.enabled_repos),
                "solver_budget_s": self.config.compute.solver_budget_s,
                "runs_per_job": self.config.compute.runs_per_job,
                "max_job_sequential_budget_s": max_seq,
                "overhead_minutes": self.config.compute.overhead_minutes,
                "required_timeout_minutes": required_min,
                "workflow_timeout_minutes": timeout_min,
                "shards": [a.to_dict() for a in assignments],
            },
            "repos": repo_checks,
            "skipped_remote": skip_remote,
        }

    def _check_payload_sources_exist(self) -> dict[str, Any]:
        missing: list[str] = []
        for entry in self.config.payload_files:
            src = self.config.resolve_path(entry.source)
            if not src.exists():
                missing.append(str(src))
        input_dir = self.config.resolved_input_dir()
        for job in self.config.load_jobs():
            for rel_in in job.inputs:
                p = Path(rel_in)
                resolved = p if p.is_absolute() else (
                    (input_dir / rel_in) if input_dir else self.config.resolve_path(rel_in)
                )
                if not resolved.is_file():
                    missing.append(str(resolved))
        return {"ok": not missing, "missing": missing}

    # ------------------------------------------------------------------
    # 2. prepare
    # ------------------------------------------------------------------
    def _collect_payload_bytes(self) -> tuple[dict[str, bytes], set[str]]:
        files: dict[str, bytes] = {}
        executables: set[str] = set()
        for entry in self.config.payload_files:
            src = self.config.resolve_path(entry.source)
            if not src.exists():
                raise OrchestratorError(f"Payload source not found: {src}")
            target_base = entry.target.replace("\\", "/").strip("/")
            if src.is_file():
                files[target_base] = src.read_bytes()
                if entry.executable:
                    executables.add(target_base)
            elif src.is_dir():
                for child in sorted(src.rglob("*")):
                    if not child.is_file():
                        continue
                    if "__pycache__" in child.parts or child.suffix == ".pyc":
                        continue
                    rel = child.relative_to(src).as_posix()
                    target = f"{target_base}/{rel}" if target_base else rel
                    files[target] = child.read_bytes()
                    if entry.executable or "/bin/" in target:
                        executables.add(target)
            else:
                raise OrchestratorError(f"Unsupported payload source: {src}")

        # Syntax-check all Python payload files before freezing.
        for rel_path, raw in files.items():
            if rel_path.endswith(".py"):
                try:
                    ast.parse(raw.decode("utf-8-sig"), filename=rel_path)
                except SyntaxError as exc:
                    raise OrchestratorError(
                        f"Syntax error in payload Python file '{rel_path}': {exc}"
                    ) from exc

        return files, executables

    def _resolve_input_file(self, rel_in: str) -> Path:
        p = Path(rel_in)
        if p.is_absolute():
            return p
        input_dir = self.config.resolved_input_dir()
        if input_dir is not None:
            return (input_dir / rel_in).resolve()
        return self.config.resolve_path(rel_in)

    def prepare(self, *, force: bool = False) -> dict[str, Any]:
        """Freeze code, inputs, job schedule, and SHA-256 manifest without dispatching."""
        plan_path = self.run_dir / "plan.json"
        manifest_path = self.run_dir / "MANIFEST.json"

        if self.shards_dir.exists() and any(self.shards_dir.glob("*.json")):
            raise OrchestratorError(
                f"Run '{self.config.run_tag}' already has dispatched shards in {self.shards_dir}. "
                "Refusing to overwrite prepared state; choose a new run_tag."
            )
        if plan_path.exists() and not force:
            existing_manifest = read_json(manifest_path) if manifest_path.exists() else {}
            existing_plan = read_json(plan_path)
            return {
                "status": "already_prepared",
                "run_tag": self.config.run_tag,
                "run_dir": str(self.run_dir),
                "plan_path": str(plan_path),
                "manifest_path": str(manifest_path),
                "total_jobs": len(existing_plan.get("jobs") or {}),
                "manifest_sha256": existing_manifest.get("manifest_sha256"),
            }

        payload_files, executables = self._collect_payload_bytes()
        jobs = self.config.load_jobs()
        assignments = schedule_jobs(jobs, list(self.config.enabled_repos), self.config.compute)
        max_seq = self.config.max_job_sequential_budget_s(jobs)
        timeout_min = self.config.compute.resolved_timeout_minutes(max_seq)

        input_hashes: dict[str, str] = {}
        input_sources: dict[str, str] = {}
        job_specs_dict: dict[str, dict[str, Any]] = {}

        owner_by_batch = {
            job.batch_id: shard.owner
            for shard in assignments
            for job in shard.jobs
        }

        for job in sorted(jobs, key=lambda j: j.batch_id):
            job_input_entries: list[dict[str, str]] = []
            for raw_in in job.inputs:
                resolved = self._resolve_input_file(raw_in)
                if not resolved.is_file():
                    raise OrchestratorError(
                        f"Job '{job.batch_id}' input file not found: {resolved}"
                    )
                in_sha = sha256_file(resolved)
                target_name = f"{self.config.input_target_prefix.strip('/')}/{resolved.name}"
                if target_name in input_hashes and input_hashes[target_name] != in_sha:
                    raise OrchestratorError(
                        f"Input filename collision for '{target_name}' with different SHA-256"
                    )
                input_hashes[target_name] = in_sha
                input_sources[target_name] = str(resolved)
                job_input_entries.append(
                    {
                        "source": str(resolved),
                        "target": target_name,
                        "sha256": in_sha,
                    }
                )
            job_specs_dict[job.batch_id] = {
                "batch_id": job.batch_id,
                "owner": owner_by_batch[job.batch_id],
                "estimated_s": job.effective_estimated_s(
                    self.config.compute.runs_per_job, self.config.compute.solver_budget_s
                ),
                "runs_per_job": job.effective_runs(self.config.compute.runs_per_job),
                "solver_budget_s": job.effective_solver_budget_s(
                    self.config.compute.solver_budget_s
                ),
                "sequential_budget_s": job.sequential_budget_s(
                    self.config.compute.runs_per_job, self.config.compute.solver_budget_s
                ),
                "cpus": self.config.compute.cpus,
                "inputs": job_input_entries,
                "params": job.params,
            }

        # Write frozen payload snapshot so dispatch never drifts from prepare.
        if self.frozen_payload_dir.exists():
            shutil.rmtree(self.frozen_payload_dir)
        self.frozen_payload_dir.mkdir(parents=True, exist_ok=True)
        payload_hashes: dict[str, str] = {}
        for rel_path, raw in sorted(payload_files.items()):
            dest_file = (self.frozen_payload_dir / rel_path).resolve()
            if not dest_file.is_relative_to(self.frozen_payload_dir.resolve()):
                raise OrchestratorError(f"Unsafe payload target path: {rel_path}")
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_bytes(raw)
            payload_hashes[rel_path] = sha256_bytes(raw)

        branch = f"{self.config.branch_prefix}{self.config.run_tag}"
        plan = {
            "schema_version": 1,
            "run_tag": self.config.run_tag,
            "branch": branch,
            "created_at": utc_now_iso(),
            "command": self.config.command,
            "artifact_prefix": self.config.artifact_prefix,
            "artifact_retention_days": self.config.artifact_retention_days,
            "compute": {
                "cpus": self.config.compute.cpus,
                "solver_budget_s": self.config.compute.solver_budget_s,
                "runs_per_job": self.config.compute.runs_per_job,
                "max_job_sequential_budget_s": max_seq,
                "overhead_minutes": self.config.compute.overhead_minutes,
                "workflow_timeout_minutes": timeout_min,
                "runs_on": self.config.compute.runs_on,
                "python_version": self.config.compute.python_version,
                "pip_packages": list(self.config.compute.pip_packages),
            },
            "shards": [a.to_dict() for a in assignments],
            "jobs": job_specs_dict,
        }
        plan_bytes = (json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        plan_sha = sha256_bytes(plan_bytes)

        manifest_body = {
            "schema_version": 1,
            "run_tag": self.config.run_tag,
            "branch": branch,
            "created_at": plan["created_at"],
            "config": self.config.sanitized_dict(),
            "plan_sha256": plan_sha,
            "payload_files": payload_hashes,
            "executable_payload_files": sorted(executables),
            "input_files": input_hashes,
            "input_sources": input_sources,
        }
        manifest_sha = sha256_bytes(
            json.dumps(manifest_body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        )
        manifest = dict(manifest_body, manifest_sha256=manifest_sha)

        self.run_dir.mkdir(parents=True, exist_ok=True)
        write_json_atomic(plan_path, plan)
        write_json_atomic(manifest_path, manifest)

        return {
            "status": "prepared",
            "run_tag": self.config.run_tag,
            "branch": branch,
            "run_dir": str(self.run_dir),
            "plan_path": str(plan_path),
            "manifest_path": str(manifest_path),
            "total_jobs": len(job_specs_dict),
            "shards": plan["shards"],
            "workflow_timeout_minutes": timeout_min,
            "plan_sha256": plan_sha,
            "manifest_sha256": manifest_sha,
        }

    # ------------------------------------------------------------------
    # 3. dispatch
    # ------------------------------------------------------------------
    def _load_prepared_state(self) -> tuple[dict[str, Any], dict[str, Any]]:
        plan_path = self.run_dir / "plan.json"
        manifest_path = self.run_dir / "MANIFEST.json"
        if not plan_path.exists() or not manifest_path.exists():
            raise OrchestratorError(
                f"Prepared plan/manifest not found in {self.run_dir}. Run `prepare` first."
            )
        return read_json(plan_path), read_json(manifest_path)

    def dispatch(
        self,
        *,
        accounts: list[str] | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Dispatch ONLY shards that have not yet been dispatched for this run_tag."""
        plan, manifest = self._load_prepared_state()
        repo_map = self._repo_map()
        active_shards = [s for s in plan["shards"] if s["batch_ids"]]
        available_owners = [s["owner"] for s in active_shards]
        selected_owners = set(self._select_owners(available_owners, accounts))
        target_shards = [s for s in active_shards if s["owner"] in selected_owners]

        # Reload & verify frozen payload files against MANIFEST.json.
        frozen_files: dict[str, bytes] = {}
        for rel_path, expected_sha in sorted(manifest["payload_files"].items()):
            f = (self.frozen_payload_dir / rel_path).resolve()
            if not f.is_file():
                raise OrchestratorError(f"Frozen payload file missing: {f}")
            raw = f.read_bytes()
            if sha256_bytes(raw) != expected_sha:
                raise OrchestratorError(
                    f"Frozen payload SHA-256 mismatch for '{rel_path}'; re-run prepare."
                )
            frozen_files[rel_path] = raw
        executables = set(manifest.get("executable_payload_files") or [])

        key = None if dry_run else self._key_resolver(self.config)
        self.shards_dir.mkdir(parents=True, exist_ok=True)
        timeout_min = int(plan["compute"]["workflow_timeout_minutes"])
        branch = str(plan["branch"])

        def _dispatch_one(shard: dict[str, Any]) -> dict[str, Any]:
            owner = shard["owner"]
            shard_file = self.shards_dir / f"{owner}.json"
            if shard_file.exists():
                existing = read_json(shard_file)
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "action": "skipped_already_dispatched",
                    "commit": existing.get("commit"),
                    "branch": existing.get("branch"),
                    "jobs": existing.get("jobs", []),
                }

            batch_ids = list(shard["batch_ids"])
            if dry_run:
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "action": "dry_run_would_dispatch",
                    "branch": branch,
                    "jobs": batch_ids,
                    "max_parallel": shard["max_parallel"],
                    "timeout_minutes": timeout_min,
                }

            assert key is not None
            repo = repo_map[owner]
            payload = dict(frozen_files)
            shard_jobs = {bid: plan["jobs"][bid] for bid in batch_ids}

            # Attach verified per-job inputs for this shard only.
            for bid in batch_ids:
                for inp in shard_jobs[bid].get("inputs") or []:
                    target_name = inp["target"]
                    if target_name in payload:
                        continue
                    src = Path(inp["source"])
                    if not src.is_file():
                        raise OrchestratorError(
                            f"Input file missing at dispatch time: {src}"
                        )
                    raw_in = src.read_bytes()
                    if sha256_bytes(raw_in) != inp["sha256"]:
                        raise OrchestratorError(
                            f"Input file SHA-256 changed after prepare: {src}"
                        )
                    payload[target_name] = raw_in

            payload["shard_plan.json"] = (
                json.dumps(
                    {
                        "run_tag": plan["run_tag"],
                        "owner": owner,
                        "repo": repo.full_name,
                        "branch": branch,
                        "manifest_sha256": manifest["manifest_sha256"],
                        "compute": plan["compute"],
                        "jobs": shard_jobs,
                    },
                    indent=2,
                    sort_keys=True,
                ).encode("utf-8")
            )
            payload_hashes = {k: sha256_bytes(v) for k, v in sorted(payload.items())}
            payload["payload_hashes.json"] = json.dumps(
                payload_hashes, indent=2, sort_keys=True
            ).encode("utf-8")

            pack_enc = seal_payload(
                payload,
                key,
                self.config.encryption,
                executable_paths=executables,
            )
            pack_sha = sha256_bytes(pack_enc)

            wf_yaml = render_workflow_yaml(
                run_tag=plan["run_tag"],
                branch=branch,
                batch_ids=batch_ids,
                pack_sha256=pack_sha,
                command=plan["command"],
                compute=self.config.compute,
                encryption=self.config.encryption,
                max_parallel=int(shard["max_parallel"]),
                timeout_minutes=timeout_min,
                artifact_prefix=str(plan["artifact_prefix"]),
                artifact_retention_days=int(plan["artifact_retention_days"]),
            ).encode("utf-8")

            commit_sha = self.transport.push_sealed_branch(
                repo,
                branch=branch,
                workflow_yaml=wf_yaml,
                pack_enc=pack_enc,
                commit_message=f"Orchestrator dispatch {plan['run_tag']} ({owner})",
            )

            shard_record = {
                "run_tag": plan["run_tag"],
                "owner": owner,
                "repo": repo.repo,
                "full_name": repo.full_name,
                "branch": branch,
                "commit": commit_sha,
                "jobs": batch_ids,
                "max_parallel": int(shard["max_parallel"]),
                "timeout_minutes": timeout_min,
                "pack_sha256": pack_sha,
                "manifest_sha256": manifest["manifest_sha256"],
                "dispatched_at": utc_now_iso(),
                "run_id": None,
                "run_url": None,
            }
            write_json_atomic(shard_file, shard_record)
            return {
                "owner": owner,
                "repo": repo.full_name,
                "action": "dispatched",
                "commit": commit_sha,
                "branch": branch,
                "jobs": batch_ids,
                "pack_sha256": pack_sha,
            }

        results: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        max_workers = min(6, max(1, len(target_shards)))
        with cf.ThreadPoolExecutor(max_workers=max_workers) as pool:
            fut_map = {pool.submit(_dispatch_one, s): s for s in target_shards}
            for fut in cf.as_completed(fut_map):
                shard = fut_map[fut]
                try:
                    results.append(fut.result())
                except Exception as exc:
                    errors.append(
                        {
                            "owner": shard["owner"],
                            "repo": shard["full_name"],
                            "action": "error",
                            "error": str(exc),
                        }
                    )

        owner_order = {s["owner"]: i for i, s in enumerate(active_shards)}
        results.sort(key=lambda r: owner_order.get(r["owner"], 999))
        errors.sort(key=lambda r: owner_order.get(r["owner"], 999))

        summary = {
            "run_tag": plan["run_tag"],
            "branch": branch,
            "dry_run": dry_run,
            "dispatched": sum(1 for r in results if r["action"] == "dispatched"),
            "skipped": sum(1 for r in results if r["action"] == "skipped_already_dispatched"),
            "failed": len(errors),
            "results": results,
            "errors": errors,
        }
        if not dry_run:
            write_json_atomic(self.run_dir / "DISPATCH.json", summary)
        return summary

    # ------------------------------------------------------------------
    # 4. status
    # ------------------------------------------------------------------
    def _load_shard_records(self, accounts: list[str] | None = None) -> list[dict[str, Any]]:
        if not self.shards_dir.exists():
            return []
        records: list[dict[str, Any]] = []
        for path in sorted(self.shards_dir.glob("*.json")):
            records.append(read_json(path))
        if accounts:
            wanted = set(accounts)
            records = [r for r in records if r["owner"] in wanted]
        # Preserve config repo order.
        order = {r.owner: i for i, r in enumerate(self.config.repos)}
        records.sort(key=lambda r: order.get(r["owner"], 999))
        return records

    @staticmethod
    def _pick_matching_run(
        runs: list[dict[str, Any]], *, commit: str, branch: str
    ) -> dict[str, Any] | None:
        exact = [r for r in runs if r.get("head_sha") == commit]
        if not exact:
            return None
        by_branch = [r for r in exact if r.get("head_branch") == branch]
        pool = by_branch or exact
        return max(pool, key=lambda r: (int(r.get("run_number") or 0), int(r.get("id") or 0)))

    @staticmethod
    def _summarize_jobs(jobs: list[dict[str, Any]]) -> dict[str, int]:
        counts = {"queued": 0, "running": 0, "completed": 0, "failed": 0, "skipped": 0}
        for job in jobs:
            st = str(job.get("status") or "").lower()
            conc = str(job.get("conclusion") or "").lower()
            if st in {"queued", "waiting", "pending", "requested"}:
                counts["queued"] += 1
            elif st == "in_progress":
                counts["running"] += 1
            elif st == "completed":
                if conc == "success":
                    counts["completed"] += 1
                elif conc == "skipped":
                    counts["skipped"] += 1
                else:
                    counts["failed"] += 1
        return counts

    def status(
        self,
        *,
        accounts: list[str] | None = None,
        include_jobs: bool = True,
    ) -> dict[str, Any]:
        """Query exact workflow and job status per account for this run_tag."""
        shards = self._load_shard_records(accounts)
        repo_map = self._repo_map()

        def _check_one(shard: dict[str, Any]) -> dict[str, Any]:
            owner = shard["owner"]
            repo = repo_map[owner]
            expected_batches = list(shard.get("jobs") or [])
            collected_batches = [
                b for b in expected_batches if (self.batches_dir / b / "done.json").exists()
            ]
            try:
                runs = self.transport.list_workflow_runs(repo, head_sha=shard["commit"])
                run = self._pick_matching_run(
                    runs, commit=shard["commit"], branch=shard["branch"]
                )
                if run is None:
                    return {
                        "owner": owner,
                        "repo": shard["full_name"],
                        "commit": shard["commit"],
                        "branch": shard["branch"],
                        "run_id": shard.get("run_id"),
                        "run_url": shard.get("run_url"),
                        "run_status": "awaiting_workflow",
                        "run_conclusion": None,
                        "total_batches": len(expected_batches),
                        "collected_batches": len(collected_batches),
                        "queued": len(expected_batches),
                        "running": 0,
                        "completed": 0,
                        "failed": 0,
                        "skipped": 0,
                        "error": None,
                    }

                run_id = int(run["id"])
                run_url = run.get("html_url")
                if shard.get("run_id") != run_id or shard.get("run_url") != run_url:
                    shard["run_id"] = run_id
                    shard["run_url"] = run_url
                    write_json_atomic(self.shards_dir / f"{owner}.json", shard)

                job_counts = {
                    "queued": 0,
                    "running": 0,
                    "completed": 0,
                    "failed": 0,
                    "skipped": 0,
                }
                if include_jobs:
                    jobs_list = self.transport.list_run_jobs(repo, run_id=run_id)
                    job_counts = self._summarize_jobs(jobs_list)
                else:
                    st = str(run.get("status") or "").lower()
                    conc = str(run.get("conclusion") or "").lower()
                    if st == "in_progress":
                        job_counts["running"] = len(expected_batches)
                    elif st == "completed" and conc == "success":
                        job_counts["completed"] = len(expected_batches)
                    elif st == "completed":
                        job_counts["failed"] = len(expected_batches)
                    else:
                        job_counts["queued"] = len(expected_batches)

                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "commit": shard["commit"],
                    "branch": shard["branch"],
                    "run_id": run_id,
                    "run_url": run_url,
                    "run_status": run.get("status"),
                    "run_conclusion": run.get("conclusion"),
                    "total_batches": len(expected_batches),
                    "collected_batches": len(collected_batches),
                    **job_counts,
                    "error": None,
                }
            except Exception as exc:
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "commit": shard["commit"],
                    "branch": shard["branch"],
                    "run_id": shard.get("run_id"),
                    "run_url": shard.get("run_url"),
                    "run_status": "error",
                    "run_conclusion": None,
                    "total_batches": len(expected_batches),
                    "collected_batches": len(collected_batches),
                    "queued": 0,
                    "running": 0,
                    "completed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "error": str(exc),
                }

        accounts_status: list[dict[str, Any]] = []
        if shards:
            with cf.ThreadPoolExecutor(max_workers=min(6, len(shards))) as pool:
                accounts_status = list(pool.map(_check_one, shards))

        totals = {
            "accounts": len(accounts_status),
            "total_batches": sum(a["total_batches"] for a in accounts_status),
            "collected_batches": sum(a["collected_batches"] for a in accounts_status),
            "queued": sum(a["queued"] for a in accounts_status),
            "running": sum(a["running"] for a in accounts_status),
            "completed": sum(a["completed"] for a in accounts_status),
            "failed": sum(a["failed"] for a in accounts_status),
            "skipped": sum(a["skipped"] for a in accounts_status),
            "all_runs_completed": bool(
                accounts_status
                and all(a["run_status"] == "completed" for a in accounts_status)
            ),
        }
        result = {
            "run_tag": self.config.run_tag,
            "checked_at": utc_now_iso(),
            "totals": totals,
            "accounts": accounts_status,
        }
        if self.run_dir.exists():
            write_json_atomic(self.run_dir / "STATUS.json", result)
        return result

    # ------------------------------------------------------------------
    # 5. collect
    # ------------------------------------------------------------------
    @staticmethod
    def _verify_extracted_output(
        batch_dir: Path, extracted_hashes: dict[str, str]
    ) -> tuple[bool, dict[str, Any]]:
        """Verify output_hashes.json if emitted by the remote worker."""
        manifest_file = batch_dir / "output_hashes.json"
        if not manifest_file.is_file():
            return True, {"mode": "extracted_only", "checked_files": len(extracted_hashes)}

        declared = read_json(manifest_file)
        if not isinstance(declared, dict):
            return False, {"mode": "output_hashes.json", "error": "invalid format"}

        mismatches: list[dict[str, str]] = []
        for rel_name, expected_sha in declared.items():
            actual_sha = extracted_hashes.get(rel_name)
            if actual_sha != expected_sha:
                mismatches.append(
                    {
                        "file": rel_name,
                        "expected": str(expected_sha),
                        "actual": str(actual_sha),
                    }
                )
        return (
            not mismatches,
            {
                "mode": "output_hashes.json",
                "checked_files": len(declared),
                "mismatches": mismatches,
            },
        )

    def collect(self, *, accounts: list[str] | None = None) -> dict[str, Any]:
        """Download, decrypt, safely extract, and verify completed artifacts."""
        plan, _ = self._load_prepared_state()
        shards = self._load_shard_records(accounts)
        if not shards:
            return {
                "run_tag": self.config.run_tag,
                "collected_now": 0,
                "already_collected": 0,
                "pending": len(plan.get("jobs") or {}),
                "errors": [],
                "accounts": [],
            }

        key = self._key_resolver(self.config)
        repo_map = self._repo_map()
        prefix = str(plan.get("artifact_prefix") or self.config.artifact_prefix)
        self.batches_dir.mkdir(parents=True, exist_ok=True)

        def _collect_one(shard: dict[str, Any]) -> dict[str, Any]:
            owner = shard["owner"]
            repo = repo_map[owner]
            expected_set = set(shard.get("jobs") or [])
            collected_now: list[str] = []
            already_done: list[str] = []
            errors: list[dict[str, Any]] = []

            try:
                run_id = shard.get("run_id")
                if not run_id:
                    runs = self.transport.list_workflow_runs(repo, head_sha=shard["commit"])
                    run = self._pick_matching_run(
                        runs, commit=shard["commit"], branch=shard["branch"]
                    )
                    if run is None:
                        return {
                            "owner": owner,
                            "repo": shard["full_name"],
                            "run_id": None,
                            "collected_now": [],
                            "already_collected": [
                                b
                                for b in expected_set
                                if (self.batches_dir / b / "done.json").exists()
                            ],
                            "missing": sorted(
                                b
                                for b in expected_set
                                if not (self.batches_dir / b / "done.json").exists()
                            ),
                            "errors": [],
                        }
                    run_id = int(run["id"])
                    shard["run_id"] = run_id
                    shard["run_url"] = run.get("html_url")
                    write_json_atomic(self.shards_dir / f"{owner}.json", shard)

                artifacts = self.transport.list_run_artifacts(repo, run_id=int(run_id))
                # Pick newest non-expired artifact per matching batch id.
                by_batch: dict[str, dict[str, Any]] = {}
                for art in artifacts:
                    if art.get("expired"):
                        continue
                    name = str(art.get("name") or "")
                    if not name.startswith(prefix):
                        continue
                    batch_id = name[len(prefix) :]
                    if batch_id not in expected_set:
                        continue
                    prev = by_batch.get(batch_id)
                    if prev is None or int(art.get("id", 0)) > int(prev.get("id", 0)):
                        by_batch[batch_id] = art

                for batch_id in sorted(expected_set):
                    batch_dir = self.batches_dir / batch_id
                    done_file = batch_dir / "done.json"
                    if done_file.exists():
                        already_done.append(batch_id)
                        continue
                    art = by_batch.get(batch_id)
                    if art is None:
                        continue
                    try:
                        zip_raw = self.transport.download_artifact_zip(
                            repo, artifact_id=int(art["id"])
                        )
                        with zipfile.ZipFile(io.BytesIO(zip_raw)) as zf:
                            if "result.enc" not in zf.namelist():
                                raise CryptoError(
                                    f"Artifact '{art['name']}' missing result.enc"
                                )
                            enc_bytes = zf.read("result.enc")
                        result_enc_sha = sha256_bytes(enc_bytes)
                        tar_gz = openssl_crypt(
                            enc_bytes, key, self.config.encryption, decrypt=True
                        )
                        extracted_hashes = safe_extract_out_tar_gz(tar_gz, batch_dir)
                        verified_ok, verify_detail = self._verify_extracted_output(
                            batch_dir, extracted_hashes
                        )
                        if not verified_ok:
                            raise CryptoError(
                                f"Output hash verification failed for {batch_id}: {verify_detail}"
                            )
                        done_meta = {
                            "run_tag": self.config.run_tag,
                            "owner": owner,
                            "repo": shard["full_name"],
                            "branch": shard["branch"],
                            "commit": shard["commit"],
                            "run_id": int(run_id),
                            "batch_id": batch_id,
                            "artifact_id": int(art["id"]),
                            "artifact_name": art["name"],
                            "result_enc_sha256": result_enc_sha,
                            "collected_at": utc_now_iso(),
                            "verified": True,
                            "verification": verify_detail,
                            "file_hashes": extracted_hashes,
                        }
                        write_json_atomic(done_file, done_meta)
                        collected_now.append(batch_id)
                    except Exception as exc:
                        errors.append(
                            {"owner": owner, "batch_id": batch_id, "error": str(exc)}
                        )

                missing = sorted(
                    b
                    for b in expected_set
                    if not (self.batches_dir / b / "done.json").exists()
                )
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "run_id": int(run_id),
                    "collected_now": collected_now,
                    "already_collected": already_done,
                    "missing": missing,
                    "errors": errors,
                }
            except Exception as exc:
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "run_id": shard.get("run_id"),
                    "collected_now": collected_now,
                    "already_collected": already_done,
                    "missing": sorted(
                        b
                        for b in expected_set
                        if not (self.batches_dir / b / "done.json").exists()
                    ),
                    "errors": errors + [{"owner": owner, "error": str(exc)}],
                }

        with cf.ThreadPoolExecutor(max_workers=min(6, len(shards))) as pool:
            per_account = list(pool.map(_collect_one, shards))

        all_errors = [e for acc in per_account for e in acc["errors"]]
        summary = {
            "run_tag": self.config.run_tag,
            "collected_at": utc_now_iso(),
            "collected_now": sum(len(a["collected_now"]) for a in per_account),
            "already_collected": sum(len(a["already_collected"]) for a in per_account),
            "pending": sum(len(a["missing"]) for a in per_account),
            "errors": all_errors,
            "accounts": per_account,
        }
        write_json_atomic(self.run_dir / "COLLECT.json", summary)
        return summary

    # ------------------------------------------------------------------
    # 6. watch (resumable polling, collection, aggregation)
    # ------------------------------------------------------------------
    def aggregate_summary(self) -> dict[str, Any]:
        """Aggregate all collected batch metadata and outputs into SUMMARY.json."""
        plan, manifest = self._load_prepared_state()
        shards = self._load_shard_records()
        expected_batches = sorted(plan.get("jobs", {}).keys())
        collected: dict[str, Any] = {}
        missing: list[str] = []

        for bid in expected_batches:
            done_file = self.batches_dir / bid / "done.json"
            if done_file.exists():
                done = read_json(done_file)
                sysinfo_file = self.batches_dir / bid / "sysinfo.json"
                if sysinfo_file.is_file():
                    done["sysinfo"] = read_json(sysinfo_file)
                collected[bid] = done
            else:
                missing.append(bid)

        summary = {
            "run_tag": self.config.run_tag,
            "branch": plan.get("branch"),
            "manifest_sha256": manifest.get("manifest_sha256"),
            "updated_at": utc_now_iso(),
            "expected_batches": len(expected_batches),
            "collected_batches": len(collected),
            "missing_batches": missing,
            "all_verified": bool(
                len(collected) == len(expected_batches)
                and all(v.get("verified") for v in collected.values())
            ),
            "shards": shards,
            "batches": collected,
        }
        write_json_atomic(self.run_dir / "SUMMARY.json", summary)
        return summary

    def watch_step(self) -> dict[str, Any]:
        """Run one poll + collect + aggregate iteration, persisting WATCH_STATE.json."""
        st = self.status(include_jobs=True)
        col = self.collect()
        agg = self.aggregate_summary()

        all_done = agg["collected_batches"] == agg["expected_batches"] and agg["expected_batches"] > 0
        all_runs_finished = bool(st["totals"]["all_runs_completed"])
        if all_done:
            state = "complete"
        elif all_runs_finished and agg["missing_batches"]:
            state = "blocked_missing_artifacts"
        else:
            state = "running"

        watch_state = {
            "run_tag": self.config.run_tag,
            "state": state,
            "updated_at": utc_now_iso(),
            "expected_batches": agg["expected_batches"],
            "collected_batches": agg["collected_batches"],
            "missing_batches": agg["missing_batches"],
            "totals": st["totals"],
            "collect_errors": col["errors"],
        }
        write_json_atomic(self.run_dir / "WATCH_STATE.json", watch_state)
        return {
            "watch_state": watch_state,
            "status": st,
            "collect": col,
            "summary": agg,
        }

    def watch(
        self,
        *,
        interval_s: float = 30.0,
        max_minutes: float = 0.0,
        once: bool = False,
        on_tick: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Continuously poll, collect, and aggregate until complete or blocked."""
        started = time.monotonic()
        last_result: dict[str, Any] = {}
        while True:
            last_result = self.watch_step()
            if on_tick is not None:
                on_tick(last_result)
            state = last_result["watch_state"]["state"]
            if once or state in {"complete", "blocked_missing_artifacts"}:
                return last_result
            if max_minutes > 0 and (time.monotonic() - started) >= max_minutes * 60.0:
                last_result["watch_state"]["state"] = "timeout_local_watch"
                write_json_atomic(self.run_dir / "WATCH_STATE.json", last_result["watch_state"])
                return last_result
            time.sleep(max(1.0, interval_s))

    # ------------------------------------------------------------------
    # 7. cancel
    # ------------------------------------------------------------------
    def cancel(
        self,
        *,
        accounts: list[str] | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Cancel ONLY the exact workflow run IDs belonging to this run_tag and commit."""
        shards = self._load_shard_records(accounts)
        if not shards:
            raise OrchestratorError(
                f"No dispatched shards found for run_tag '{self.config.run_tag}' in {self.shards_dir}"
            )
        repo_map = self._repo_map()

        def _cancel_one(shard: dict[str, Any]) -> dict[str, Any]:
            owner = shard["owner"]
            repo = repo_map[owner]
            try:
                runs = self.transport.list_workflow_runs(repo, head_sha=shard["commit"])
                run = self._pick_matching_run(
                    runs, commit=shard["commit"], branch=shard["branch"]
                )
                if run is None:
                    return {
                        "owner": owner,
                        "repo": shard["full_name"],
                        "commit": shard["commit"],
                        "run_id": shard.get("run_id"),
                        "action": "no_matching_run_found",
                    }
                run_id = int(run["id"])
                if run.get("head_sha") != shard["commit"]:
                    raise OrchestratorError(
                        f"Refusing to cancel run {run_id}: head_sha mismatch"
                    )
                if shard.get("run_id") and int(shard["run_id"]) != run_id:
                    raise OrchestratorError(
                        f"Refusing to cancel: saved run_id {shard['run_id']} != matched run_id {run_id}"
                    )
                if run.get("status") == "completed":
                    return {
                        "owner": owner,
                        "repo": shard["full_name"],
                        "commit": shard["commit"],
                        "run_id": run_id,
                        "action": "already_completed",
                        "conclusion": run.get("conclusion"),
                    }
                if dry_run:
                    return {
                        "owner": owner,
                        "repo": shard["full_name"],
                        "commit": shard["commit"],
                        "run_id": run_id,
                        "status": run.get("status"),
                        "action": "dry_run_would_cancel",
                    }
                self.transport.cancel_workflow_run(repo, run_id=run_id)
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "commit": shard["commit"],
                    "run_id": run_id,
                    "action": "cancel_requested",
                }
            except Exception as exc:
                return {
                    "owner": owner,
                    "repo": shard["full_name"],
                    "commit": shard["commit"],
                    "run_id": shard.get("run_id"),
                    "action": "error",
                    "error": str(exc),
                }

        with cf.ThreadPoolExecutor(max_workers=min(6, len(shards))) as pool:
            results = list(pool.map(_cancel_one, shards))

        summary = {
            "run_tag": self.config.run_tag,
            "dry_run": dry_run,
            "cancelled_at": utc_now_iso(),
            "results": results,
        }
        if not dry_run:
            write_json_atomic(self.run_dir / "CANCEL.json", summary)
        return summary
