"""GitHub API and bare-repo Git transport with per-account auth isolation."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
from typing import Any, Protocol

from .config import OrchestratorConfig, RepoConfig
from .crypto import hidden_subprocess_kwargs, redact_secrets


class TransportError(RuntimeError):
    """Raised on GitHub API or Git push failure (secrets always redacted)."""


@dataclass(frozen=True)
class RepoAccessInfo:
    full_name: str
    reachable: bool
    private: bool | None = None
    default_branch: str | None = None
    push_permission: bool = False
    secret_present: bool | None = None
    error: str | None = None


class GitHubTransport(Protocol):
    """Abstract interface for GitHub Actions API and sealed commit dispatch."""

    def check_repo_access(self, repo: RepoConfig, secret_name: str) -> RepoAccessInfo: ...

    def push_sealed_branch(
        self,
        repo: RepoConfig,
        *,
        branch: str,
        workflow_yaml: bytes,
        pack_enc: bytes,
        commit_message: str,
    ) -> str: ...

    def list_workflow_runs(
        self, repo: RepoConfig, *, head_sha: str
    ) -> list[dict[str, Any]]: ...

    def list_run_jobs(self, repo: RepoConfig, *, run_id: int) -> list[dict[str, Any]]: ...

    def list_run_artifacts(
        self, repo: RepoConfig, *, run_id: int
    ) -> list[dict[str, Any]]: ...

    def download_artifact_zip(self, repo: RepoConfig, *, artifact_id: int) -> bytes: ...

    def cancel_workflow_run(self, repo: RepoConfig, *, run_id: int) -> dict[str, Any]: ...


class SubprocessGitHubClient:
    """Thread-safe `gh` + isolated bare `git` client.

    Never invokes `gh auth switch` and never mutates global gh config.
    Optional per-account tokens are injected solely into the child process env.
    """

    def __init__(self, config: OrchestratorConfig) -> None:
        self.config = config
        self.transport_git_dir = config.resolved_transport_git_dir()
        self._git_lock = threading.Lock()

    def _resolve_repo_env(self, repo: RepoConfig) -> tuple[dict[str, str], list[str]]:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        secrets: list[str] = []
        auth = repo.auth

        if auth.mode == "gh_default":
            return env, secrets

        if auth.mode == "token_env":
            assert auth.token_env is not None
            token = os.environ.get(auth.token_env, "").strip()
            if not token:
                raise TransportError(
                    f"Repo '{repo.full_name}': environment variable {auth.token_env} is not set"
                )
            env["GH_TOKEN"] = token
            secrets.append(token)
            return env, secrets

        if auth.mode == "token_file":
            assert auth.token_file is not None
            p = self.config.resolve_path(auth.token_file)
            if not p.is_file():
                raise TransportError(
                    f"Repo '{repo.full_name}': token_file not found: {p}"
                )
            token = p.read_text(encoding="utf-8").strip()
            if not token:
                raise TransportError(f"Repo '{repo.full_name}': token_file is empty: {p}")
            env["GH_TOKEN"] = token
            secrets.append(token)
            return env, secrets

        raise TransportError(f"Unsupported auth mode: {auth.mode}")

    def _gh_api(
        self,
        repo: RepoConfig,
        path: str = "",
        *,
        method: str | None = None,
        data: dict[str, Any] | None = None,
        raw: bool = False,
        timeout: int = 90,
    ) -> Any:
        if not shutil.which("gh"):
            raise TransportError("GitHub CLI (`gh`) not found in PATH")
        env, secrets = self._resolve_repo_env(repo)
        endpoint = f"repos/{repo.owner}/{repo.repo}{path}"
        cmd = ["gh", "api", endpoint]
        if method:
            cmd.extend(["-X", method])
        stdin_bytes: bytes | None = None
        if data is not None:
            cmd.extend(["--input", "-"])
            stdin_bytes = json.dumps(data).encode("utf-8")

        proc = subprocess.run(
            cmd,
            input=stdin_bytes,
            capture_output=True,
            env=env,
            timeout=timeout,
            **hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            err = redact_secrets(
                proc.stderr.decode("utf-8", errors="replace").strip(), secrets
            )
            raise TransportError(
                f"gh api {endpoint} failed (exit {proc.returncode}): {err[:300]}"
            )
        if raw:
            return proc.stdout
        if not proc.stdout.strip():
            return {}
        return json.loads(proc.stdout.decode("utf-8"))

    def _ensure_bare_transport_repo(self) -> Path:
        if not shutil.which("git"):
            raise TransportError("`git` executable not found in PATH")
        if not (self.transport_git_dir / "HEAD").exists():
            self.transport_git_dir.parent.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                ["git", "init", "--bare", str(self.transport_git_dir)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                **hidden_subprocess_kwargs(),
            )
            if proc.returncode != 0:
                raise TransportError(
                    f"git init --bare failed: {proc.stderr.strip()[:300]}"
                )
        return self.transport_git_dir

    def _git(
        self,
        *args: str,
        stdin_bytes: bytes | None = None,
        env: dict[str, str] | None = None,
        secrets: list[str] | None = None,
        timeout: int = 120,
    ) -> str:
        git_dir = self._ensure_bare_transport_repo()
        proc = subprocess.run(
            ["git", f"--git-dir={git_dir}", *args],
            input=stdin_bytes,
            capture_output=True,
            env=env,
            timeout=timeout,
            **hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            err = redact_secrets(
                proc.stderr.decode("utf-8", errors="replace").strip(),
                secrets or [],
            )
            raise TransportError(
                f"git {args[0] if args else ''} failed (exit {proc.returncode}): {err[:300]}"
            )
        return proc.stdout.decode("utf-8", errors="replace").strip()

    def check_repo_access(self, repo: RepoConfig, secret_name: str) -> RepoAccessInfo:
        try:
            info = self._gh_api(repo, "")
            perms = info.get("permissions") or {}
            push_ok = bool(perms.get("push"))
            secret_ok: bool | None = None
            secret_err: str | None = None
            try:
                sec = self._gh_api(repo, "/actions/secrets?per_page=100")
                names = {s.get("name") for s in (sec.get("secrets") or [])}
                secret_ok = secret_name in names
            except TransportError as exc:
                secret_ok = None
                secret_err = f"Unable to inspect secrets ({exc})"
            return RepoAccessInfo(
                full_name=repo.full_name,
                reachable=True,
                private=bool(info.get("private")),
                default_branch=info.get("default_branch"),
                push_permission=push_ok,
                secret_present=secret_ok,
                error=secret_err,
            )
        except Exception as exc:
            return RepoAccessInfo(
                full_name=repo.full_name,
                reachable=False,
                error=str(exc),
            )

    def push_sealed_branch(
        self,
        repo: RepoConfig,
        *,
        branch: str,
        workflow_yaml: bytes,
        pack_enc: bytes,
        commit_message: str,
    ) -> str:
        # Local object construction serialized via lock to avoid Windows loose-object races;
        # network git push runs outside the lock so all accounts push concurrently.
        with self._git_lock:
            wf_blob = self._git("hash-object", "-w", "--stdin", stdin_bytes=workflow_yaml)
            pack_blob = self._git("hash-object", "-w", "--stdin", stdin_bytes=pack_enc)
            wf_tree = self._git(
                "mktree", stdin_bytes=f"100644 blob {wf_blob}\tmulti.yml\n".encode("utf-8")
            )
            gh_tree = self._git(
                "mktree", stdin_bytes=f"040000 tree {wf_tree}\tworkflows\n".encode("utf-8")
            )
            root_tree = self._git(
                "mktree",
                stdin_bytes=(
                    f"040000 tree {gh_tree}\t.github\n"
                    f"100644 blob {pack_blob}\tpack.enc\n"
                ).encode("utf-8"),
            )
            commit_sha = self._git(
                "-c",
                f"user.name={self.config.git_author_name}",
                "-c",
                f"user.email={self.config.git_author_email}",
                "commit-tree",
                root_tree,
                "-m",
                commit_message,
            )

        env, secrets = self._resolve_repo_env(repo)
        remote_url = f"https://github.com/{repo.owner}/{repo.repo}.git"
        self._git(
            "-c",
            "credential.helper=",
            "-c",
            "credential.helper=!gh auth git-credential",
            "push",
            remote_url,
            f"{commit_sha}:refs/heads/{branch}",
            env=env,
            secrets=secrets,
            timeout=180,
        )
        return commit_sha

    def list_workflow_runs(
        self, repo: RepoConfig, *, head_sha: str
    ) -> list[dict[str, Any]]:
        data = self._gh_api(repo, f"/actions/runs?head_sha={head_sha}&per_page=100")
        return list(data.get("workflow_runs") or [])

    def list_run_jobs(self, repo: RepoConfig, *, run_id: int) -> list[dict[str, Any]]:
        return self._paginate(repo, f"/actions/runs/{run_id}/jobs", "jobs")

    def list_run_artifacts(
        self, repo: RepoConfig, *, run_id: int
    ) -> list[dict[str, Any]]:
        return self._paginate(repo, f"/actions/runs/{run_id}/artifacts", "artifacts")

    def _paginate(
        self, repo: RepoConfig, path: str, list_key: str, per_page: int = 100
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            sep = "&" if "?" in path else "?"
            data = self._gh_api(repo, f"{path}{sep}per_page={per_page}&page={page}")
            batch = list(data.get(list_key) or [])
            items.extend(batch)
            total = int(data.get("total_count", len(items)))
            if not batch or len(items) >= total or len(batch) < per_page:
                break
            page += 1
        return items

    def download_artifact_zip(self, repo: RepoConfig, *, artifact_id: int) -> bytes:
        return self._gh_api(
            repo, f"/actions/artifacts/{artifact_id}/zip", raw=True, timeout=180
        )

    def cancel_workflow_run(self, repo: RepoConfig, *, run_id: int) -> dict[str, Any]:
        return self._gh_api(
            repo, f"/actions/runs/{run_id}/cancel", method="POST", timeout=60
        )
