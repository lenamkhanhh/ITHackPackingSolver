"""Comprehensive unit and mocked E2E tests for tools.gha_orchestrator."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
import zipfile

from tools.gha_orchestrator.config import (
    ComputeConfig,
    ConfigError,
    EncryptionConfig,
    JobSpec,
    OrchestratorConfig,
    PayloadEntry,
    RepoConfig,
    load_config,
)
from tools.gha_orchestrator.crypto import (
    CryptoError,
    KeyMaterial,
    build_tar_gz,
    openssl_crypt,
    redact_secrets,
    safe_extract_out_tar_gz,
    seal_payload,
    sha256_bytes,
)
from tools.gha_orchestrator.github_client import RepoAccessInfo
from tools.gha_orchestrator.orchestrator import Orchestrator, OrchestratorError
from tools.gha_orchestrator.scheduler import schedule_jobs
from tools.gha_orchestrator.workflow import render_workflow_yaml


class FakeGitHubTransport:
    """In-memory mock of GitHub Actions API and sealed git branch push."""

    def __init__(self, key: KeyMaterial, enc: EncryptionConfig) -> None:
        self.key = key
        self.enc = enc
        self.pushed: dict[str, list[dict[str, object]]] = {}
        self.runs: dict[str, list[dict[str, object]]] = {}
        self.jobs_by_run: dict[int, list[dict[str, object]]] = {}
        self.artifacts_by_run: dict[int, list[dict[str, object]]] = {}
        self.artifact_zips: dict[int, bytes] = {}
        self.cancelled_runs: list[tuple[str, int]] = []
        self.blocked_owners: set[str] = set()
        self._next_run_id = 10000
        self._next_art_id = 50000

    def check_repo_access(self, repo: RepoConfig, secret_name: str) -> RepoAccessInfo:
        if repo.owner in self.blocked_owners:
            return RepoAccessInfo(
                full_name=repo.full_name,
                reachable=False,
                error="403 Forbidden (simulated)",
            )
        return RepoAccessInfo(
            full_name=repo.full_name,
            reachable=True,
            private=False,
            default_branch="main",
            push_permission=True,
            secret_present=True,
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
        if repo.owner in self.blocked_owners:
            raise RuntimeError(f"Push blocked for {repo.full_name}")
        commit_sha = hashlib.sha1(
            f"{repo.full_name}:{branch}:{len(pack_enc)}".encode("utf-8") + workflow_yaml
        ).hexdigest()
        self.pushed.setdefault(repo.owner, []).append(
            {
                "repo": repo.full_name,
                "branch": branch,
                "commit": commit_sha,
                "workflow_yaml": workflow_yaml.decode("utf-8"),
                "pack_enc": pack_enc,
                "commit_message": commit_message,
            }
        )
        run_id = self._next_run_id
        self._next_run_id += 1
        self.runs.setdefault(repo.owner, []).append(
            {
                "id": run_id,
                "head_sha": commit_sha,
                "head_branch": branch,
                "run_number": 1,
                "status": "queued",
                "conclusion": None,
                "html_url": f"https://github.com/{repo.full_name}/actions/runs/{run_id}",
            }
        )
        self.jobs_by_run[run_id] = []
        self.artifacts_by_run[run_id] = []
        return commit_sha

    def complete_run_with_sealed_outputs(
        self,
        owner: str,
        commit_sha: str,
        batch_outputs: dict[str, dict[str, bytes]],
        *,
        artifact_prefix: str = "multi-",
        corrupt_batch: str | None = None,
    ) -> int:
        run = next(r for r in self.runs[owner] if r["head_sha"] == commit_sha)
        run_id = int(run["id"])
        run["status"] = "completed"
        run["conclusion"] = "success"
        jobs = []
        for bid, files in batch_outputs.items():
            jobs.append({"name": f"run ({bid})", "status": "completed", "conclusion": "success"})
            out_files = {f"out/{k}": v for k, v in files.items()}
            hashes = {k: sha256_bytes(v) for k, v in files.items()}
            if corrupt_batch == bid:
                first_k = next(iter(hashes))
                hashes[first_k] = "0" * 64
            out_files["out/output_hashes.json"] = json.dumps(hashes, sort_keys=True).encode("utf-8")
            result_enc = seal_payload(out_files, self.key, self.enc)
            zip_buf = io.BytesIO()
            with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("result.enc", result_enc)
            art_id = self._next_art_id
            self._next_art_id += 1
            self.artifacts_by_run[run_id].append(
                {
                    "id": art_id,
                    "name": f"{artifact_prefix}{bid}",
                    "expired": False,
                }
            )
            self.artifact_zips[art_id] = zip_buf.getvalue()
        self.jobs_by_run[run_id] = jobs
        return run_id

    def list_workflow_runs(self, repo: RepoConfig, *, head_sha: str) -> list[dict[str, object]]:
        return [r for r in self.runs.get(repo.owner, []) if r["head_sha"] == head_sha]

    def list_run_jobs(self, repo: RepoConfig, *, run_id: int) -> list[dict[str, object]]:
        return list(self.jobs_by_run.get(run_id, []))

    def list_run_artifacts(self, repo: RepoConfig, *, run_id: int) -> list[dict[str, object]]:
        return list(self.artifacts_by_run.get(run_id, []))

    def download_artifact_zip(self, repo: RepoConfig, *, artifact_id: int) -> bytes:
        return self.artifact_zips[artifact_id]

    def cancel_workflow_run(self, repo: RepoConfig, *, run_id: int) -> dict[str, object]:
        self.cancelled_runs.append((repo.owner, run_id))
        for r in self.runs.get(repo.owner, []):
            if r["id"] == run_id:
                r["status"] = "completed"
                r["conclusion"] = "cancelled"
        return {}


class ConfigAndSchedulerTests(unittest.TestCase):
    def test_timeout_must_cover_sequential_runs_plus_overhead(self) -> None:
        # 3 sequential runs x 300s = 900s = 15m; overhead 10m -> requires >= 25m
        comp = ComputeConfig(
            cpus=3,
            solver_budget_s=300,
            runs_per_job=3,
            overhead_minutes=10,
            workflow_timeout_minutes=20,
        )
        with self.assertRaisesRegex(ConfigError, "too small"):
            comp.validate()

        comp_ok = ComputeConfig(
            cpus=3,
            solver_budget_s=300,
            runs_per_job=3,
            overhead_minutes=10,
            workflow_timeout_minutes=25,
        )
        comp_ok.validate()
        self.assertEqual(comp_ok.resolved_timeout_minutes(), 25)

    def test_max_parallel_hard_cap_20(self) -> None:
        with self.assertRaisesRegex(ConfigError, "max_parallel"):
            RepoConfig(owner="acc1", max_parallel=21).validate()
        RepoConfig(owner="acc1", max_parallel=20).validate()

    def test_lpt_load_balanced_scheduler(self) -> None:
        repos = [
            RepoConfig(owner="a1", weight=1.0, max_parallel=20),
            RepoConfig(owner="a2", weight=1.0, max_parallel=20),
            RepoConfig(owner="a3", weight=1.0, max_parallel=20),
        ]
        jobs = [
            JobSpec(batch_id="j_heavy_1", estimated_s=1800),
            JobSpec(batch_id="j_heavy_2", estimated_s=1800),
            JobSpec(batch_id="j_heavy_3", estimated_s=1800),
            JobSpec(batch_id="j_med_1", estimated_s=600),
            JobSpec(batch_id="j_med_2", estimated_s=600),
            JobSpec(batch_id="j_small_1", estimated_s=300),
        ]
        comp = ComputeConfig(solver_budget_s=300, runs_per_job=1)
        shards = schedule_jobs(jobs, repos, comp)
        self.assertEqual(sum(len(s.jobs) for s in shards), 6)
        # Each repo gets one 1800s job; remaining 600, 600, 300 spread cleanly.
        totals = sorted(s.total_estimated_s for s in shards)
        self.assertEqual(totals, [2100.0, 2400.0, 2400.0])
        # Deterministic across repeated calls.
        self.assertEqual(
            [s.batch_ids for s in shards],
            [s.batch_ids for s in schedule_jobs(jobs, repos, comp)],
        )

    def test_workflow_yaml_rendering(self) -> None:
        yaml_text = render_workflow_yaml(
            run_tag="smoke-unit",
            branch="codex/smoke-unit",
            batch_ids=["b0", "b1"],
            pack_sha256="ab" * 32,
            command="python -u smoke_worker.py ${{ matrix.batch }}",
            compute=ComputeConfig(cpus=2, solver_budget_s=0, pip_packages=()),
            encryption=EncryptionConfig(),
            max_parallel=20,
            timeout_minutes=10,
            artifact_prefix="multi-",
            artifact_retention_days=7,
        )
        self.assertIn("max-parallel: 20", yaml_text)
        self.assertIn("fail-fast: false", yaml_text)
        self.assertIn("timeout-minutes: 10", yaml_text)
        self.assertIn("secrets.MVP_ARTIFACT_KEY", yaml_text)
        self.assertIn("name: multi-${{ matrix.batch }}", yaml_text)
        self.assertNotIn("pip install", yaml_text)


class CryptoSafetyTests(unittest.TestCase):
    def test_real_openssl_roundtrip_and_wrong_key_failure(self) -> None:
        enc = EncryptionConfig()
        good_key = KeyMaterial(source="test", value="unit-test-secret-key-2026")
        bad_key = KeyMaterial(source="test", value="wrong-secret-key-2026")
        self.assertNotIn(good_key.value, repr(good_key))

        sealed = seal_payload({"hello.txt": b"packing-ok"}, good_key, enc)
        raw_tar = openssl_crypt(sealed, good_key, enc, decrypt=True)
        with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:gz") as tf:
            self.assertEqual(tf.extractfile("hello.txt").read(), b"packing-ok")

        with self.assertRaises(CryptoError):
            openssl_crypt(sealed, bad_key, enc, decrypt=True)

    def test_safe_extract_blocks_path_traversal(self) -> None:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            ti = tarfile.TarInfo("out/../../evil.txt")
            data = b"pwn"
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(CryptoError):
                safe_extract_out_tar_gz(buf.getvalue(), Path(tmp))

    def test_secret_redaction(self) -> None:
        msg = "failed with token ghp_SUPERSECRET12345 and key mysecretkey99"
        clean = redact_secrets(msg, ["ghp_SUPERSECRET12345", "mysecretkey99"])
        self.assertNotIn("ghp_SUPERSECRET12345", clean)
        self.assertNotIn("mysecretkey99", clean)
        self.assertIn("[REDACTED]", clean)


class MockedEndToEndOrchestratorTests(unittest.TestCase):
    def _build_fixture(self, tmp: Path) -> tuple[OrchestratorConfig, KeyMaterial, FakeGitHubTransport]:
        worker_file = tmp / "worker_fixture.py"
        worker_file.write_text("print('fixture ok')\n", encoding="utf-8")
        input_dir = tmp / "inputs"
        input_dir.mkdir()
        for i in range(6):
            (input_dir / f"case_{i}.json").write_text(
                json.dumps({"id": i, "value": i * 10}), encoding="utf-8"
            )

        cfg_dict = {
            "run_tag": "mock-e2e-v1",
            "branch_prefix": "codex/",
            "state_dir": str(tmp / "state"),
            "artifact_prefix": "multi-",
            "artifact_retention_days": 7,
            "command": "python -u worker_fixture.py ${{ matrix.batch }}",
            "compute": {
                "cpus": 2,
                "solver_budget_s": 60,
                "runs_per_job": 2,
                "overhead_minutes": 10,
                "workflow_timeout_minutes": 15,
                "pip_packages": [],
            },
            "encryption": {
                "secret_name": "MVP_ARTIFACT_KEY",
                "auto_discover_git_key": False,
            },
            "repos": [
                {"owner": f"acct{i}", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0}
                for i in range(6)
            ],
            "input_dir": str(input_dir),
            "payload_files": [{"source": str(worker_file), "target": "worker_fixture.py"}],
            "jobs": [
                {
                    "batch_id": f"b{i:02d}",
                    "estimated_s": 120,
                    "inputs": [f"case_{i}.json"],
                    "params": {"idx": i},
                }
                for i in range(6)
            ],
        }
        cfg_path = tmp / "config.json"
        cfg_path.write_text(json.dumps(cfg_dict, indent=2), encoding="utf-8")
        cfg = load_config(cfg_path)
        key = KeyMaterial(source="mock", value="mock-artifact-key-2026-test")
        transport = FakeGitHubTransport(key, cfg.encryption)
        return cfg, key, transport

    def test_full_lifecycle_prepare_dispatch_status_collect_watch_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            cfg, key, transport = self._build_fixture(tmp)
            orch = Orchestrator(cfg, transport=transport, key_resolver=lambda _: key)

            # 1. doctor
            doc = orch.doctor(skip_remote=False)
            self.assertTrue(doc["ok"], doc)
            self.assertEqual(len(doc["repos"]), 6)

            # 2. prepare does NOT dispatch anything
            prep = orch.prepare()
            self.assertEqual(prep["status"], "prepared")
            self.assertEqual(prep["total_jobs"], 6)
            self.assertEqual(transport.pushed, {})
            self.assertTrue((orch.run_dir / "plan.json").is_file())
            self.assertTrue((orch.run_dir / "MANIFEST.json").is_file())

            # 3. partial dispatch (simulate acct5 temporarily blocked), then retry idempotently
            transport.blocked_owners.add("acct5")
            d1 = orch.dispatch()
            self.assertEqual(d1["dispatched"], 5)
            self.assertEqual(d1["failed"], 1)
            self.assertEqual(len(transport.pushed["acct0"]), 1)

            transport.blocked_owners.remove("acct5")
            d2 = orch.dispatch()
            self.assertEqual(d2["dispatched"], 1)
            self.assertEqual(d2["skipped"], 5)
            self.assertEqual(d2["failed"], 0)
            # Ensure previously dispatched accounts were NOT pushed twice!
            self.assertEqual(len(transport.pushed["acct0"]), 1)
            self.assertEqual(len(transport.pushed["acct5"]), 1)

            # Verify sealed payload decrypts cleanly and contains shard_plan.json + payload_hashes.json
            pushed_pack = transport.pushed["acct0"][0]["pack_enc"]
            raw_tar = openssl_crypt(pushed_pack, key, cfg.encryption, decrypt=True)
            with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:gz") as tf:
                names = set(tf.getnames())
                self.assertIn("worker_fixture.py", names)
                self.assertIn("shard_plan.json", names)
                self.assertIn("payload_hashes.json", names)

            # 4. status before completion -> queued
            st1 = orch.status()
            self.assertEqual(st1["totals"]["accounts"], 6)
            self.assertFalse(st1["totals"]["all_runs_completed"])

            # 5. cancel --dry-run and targeted cancel on a single account (acct5)
            c_dry = orch.cancel(accounts=["acct5"], dry_run=True)
            self.assertEqual(c_dry["results"][0]["action"], "dry_run_would_cancel")
            self.assertEqual(transport.cancelled_runs, [])

            c_real = orch.cancel(accounts=["acct5"], dry_run=False)
            self.assertEqual(c_real["results"][0]["action"], "cancel_requested")
            self.assertEqual(len(transport.cancelled_runs), 1)
            self.assertEqual(transport.cancelled_runs[0][0], "acct5")

            # 6. complete all 6 runs with sealed outputs and test watch + collect + idempotency
            for i in range(6):
                owner = f"acct{i}"
                commit_sha = transport.pushed[owner][0]["commit"]
                shard_file = json.loads((orch.shards_dir / f"{owner}.json").read_text(encoding="utf-8"))
                batch_id = shard_file["jobs"][0]
                transport.complete_run_with_sealed_outputs(
                    owner,
                    commit_sha,
                    {
                        batch_id: {
                            "sysinfo.json": json.dumps({"owner": owner, "batch": batch_id}).encode("utf-8"),
                            "probe.txt": f"ok:{owner}:{batch_id}\n".encode("utf-8"),
                        }
                    },
                )

            w = orch.watch(once=True)
            self.assertEqual(w["watch_state"]["state"], "complete")
            self.assertEqual(w["watch_state"]["collected_batches"], 6)
            self.assertTrue(w["summary"]["all_verified"])

            # Re-running collect skips all already-collected batches cleanly.
            col2 = orch.collect()
            self.assertEqual(col2["collected_now"], 0)
            self.assertEqual(col2["already_collected"], 6)
            self.assertEqual(col2["pending"], 0)

            # Cancel on completed runs reports already_completed and does not cancel.
            before_cancels = len(transport.cancelled_runs)
            c_done = orch.cancel(accounts=["acct0"])
            self.assertEqual(c_done["results"][0]["action"], "already_completed")
            self.assertEqual(len(transport.cancelled_runs), before_cancels)

    def test_collect_rejects_corrupted_output_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            cfg, key, transport = self._build_fixture(tmp)
            orch = Orchestrator(cfg, transport=transport, key_resolver=lambda _: key)
            orch.prepare()
            orch.dispatch(accounts=["acct0"])
            shard = json.loads((orch.shards_dir / "acct0.json").read_text(encoding="utf-8"))
            batch_id = shard["jobs"][0]
            transport.complete_run_with_sealed_outputs(
                "acct0",
                shard["commit"],
                {batch_id: {"probe.txt": b"hello"}},
                corrupt_batch=batch_id,
            )
            col = orch.collect(accounts=["acct0"])
            self.assertEqual(col["collected_now"], 0)
            self.assertEqual(len(col["errors"]), 1)
            self.assertIn("Output hash verification failed", col["errors"][0]["error"])
            self.assertFalse((orch.batches_dir / batch_id / "done.json").exists())

    def test_prepare_refuses_overwrite_after_dispatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            cfg, key, transport = self._build_fixture(tmp)
            orch = Orchestrator(cfg, transport=transport, key_resolver=lambda _: key)
            orch.prepare()
            orch.dispatch(accounts=["acct0"])
            with self.assertRaises(OrchestratorError):
                orch.prepare(force=True)


if __name__ == "__main__":
    unittest.main()
