"""Lightweight infrastructure smoke worker.

Does NOT run any solver and does NOT touch competition data.
Prints runner CPU/RAM details, verifies frozen payload SHA-256 hashes,
writes small probe outputs into `out/`, and emits `out/output_hashes.json`.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine() or "unknown"


def read_mem_info() -> dict[str, str]:
    meminfo = Path("/proc/meminfo")
    result = {"mem_total": "unknown", "mem_available": "unknown"}
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                result["mem_total"] = line.split(":", 1)[1].strip()
            elif line.startswith("MemAvailable:"):
                result["mem_available"] = line.split(":", 1)[1].strip()
    return result


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python smoke_worker.py <batch_id>", file=sys.stderr)
        return 2

    started = time.monotonic()
    batch_id = sys.argv[1]
    root = Path.cwd()
    out_dir = root / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Verify frozen payload integrity (excluding payload_hashes.json itself).
    payload_hashes_path = root / "payload_hashes.json"
    verified_payload_files = 0
    if payload_hashes_path.is_file():
        expected_map = json.loads(payload_hashes_path.read_text(encoding="utf-8"))
        for rel_name, expected_sha in expected_map.items():
            actual_sha = sha256_bytes((root / rel_name).read_bytes())
            if actual_sha != expected_sha:
                raise RuntimeError(
                    f"Payload SHA-256 mismatch for {rel_name}: {actual_sha} != {expected_sha}"
                )
            verified_payload_files += 1

    shard_plan = json.loads((root / "shard_plan.json").read_text(encoding="utf-8"))
    job = shard_plan["jobs"][batch_id]

    affinity = (
        sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else list(range(os.cpu_count() or 1))
    )
    mem = read_mem_info()

    sysinfo = {
        "batch_id": batch_id,
        "run_tag": shard_plan.get("run_tag"),
        "owner": shard_plan.get("owner"),
        "repo": os.environ.get("GITHUB_REPOSITORY") or shard_plan.get("repo"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "github_sha": os.environ.get("GITHUB_SHA"),
        "runner_os": platform.platform(),
        "python_version": sys.version.split()[0],
        "cpu_model": read_cpu_model(),
        "cpu_count_logical": os.cpu_count(),
        "cpu_affinity": affinity,
        "mem_total": mem["mem_total"],
        "mem_available": mem["mem_available"],
        "verified_payload_files": verified_payload_files,
        "manifest_sha256": shard_plan.get("manifest_sha256"),
        "job_params": job.get("params", {}),
        "wall_s": round(time.monotonic() - started, 4),
    }

    sysinfo_bytes = (json.dumps(sysinfo, indent=2, sort_keys=True) + "\n").encode("utf-8")
    probe_bytes = (
        f"batch={batch_id}\n"
        f"repo={sysinfo['repo']}\n"
        f"run_id={sysinfo['github_run_id']}\n"
        f"cpu={sysinfo['cpu_model']} ({sysinfo['cpu_count_logical']} vCPU)\n"
        f"ram={sysinfo['mem_total']} (avail {sysinfo['mem_available']})\n"
        f"verified_payload_files={verified_payload_files}\n"
    ).encode("utf-8")

    (out_dir / "sysinfo.json").write_bytes(sysinfo_bytes)
    (out_dir / "probe.txt").write_bytes(probe_bytes)

    output_hashes = {
        "sysinfo.json": sha256_bytes(sysinfo_bytes),
        "probe.txt": sha256_bytes(probe_bytes),
    }
    (out_dir / "output_hashes.json").write_text(
        json.dumps(output_hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(
        f"[smoke] batch={batch_id} repo={sysinfo['repo']} "
        f"cpu={sysinfo['cpu_model']} ({sysinfo['cpu_count_logical']} vCPU) "
        f"ram={sysinfo['mem_total']} sysinfo_sha256={output_hashes['sysinfo.json'][:16]}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
