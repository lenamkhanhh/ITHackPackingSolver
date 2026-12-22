"""Hidden Windows background watcher launcher and PID/resume helpers."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from .orchestrator import Orchestrator, utc_now_iso, write_json_atomic

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)


def _select_hidden_python() -> str:
    """Prefer pythonw.exe on Windows so detached watchers never open a console."""
    exe = Path(sys.executable)
    if os.name == "nt":
        pythonw = exe.with_name("pythonw.exe")
        if pythonw.is_file():
            return str(pythonw)
    return str(exe)


def spawn_detached_watcher(
    *,
    config_path: Path,
    run_tag: str | None,
    state_dir: str | None,
    key_file: str | None,
    override_path: Path | None,
    interval_s: float,
    max_minutes: float,
    run_dir: Path,
    summary_md: str | None = None,
) -> dict[str, Any]:
    """Launch `watch` in a hidden detached background process (no flashing terminal)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "watch.log"
    pid_path = run_dir / "WATCH_PID.json"

    cli_script = Path(__file__).resolve().with_name("cli.py")
    cmd = [
        _select_hidden_python(),
        str(cli_script),
        "watch",
        "--config",
        str(config_path.resolve()),
        "--interval",
        str(interval_s),
        "--max-minutes",
        str(max_minutes),
        "--log-file",
        str(log_path.resolve()),
    ]
    if run_tag:
        cmd.extend(["--run-tag", run_tag])
    if state_dir:
        cmd.extend(["--state-dir", state_dir])
    if key_file:
        cmd.extend(["--key-file", key_file])
    if override_path:
        cmd.extend(["--override", str(override_path.resolve())])
    if summary_md:
        cmd.extend(["--summary-md", summary_md])

    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = (
            CREATE_NO_WINDOW | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        )
    else:
        kwargs["start_new_session"] = True

    with log_path.open("ab") as log_f:
        proc = subprocess.Popen(
            cmd,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            **kwargs,
        )

    info = {
        "pid": proc.pid,
        "run_tag": run_tag,
        "started_at": utc_now_iso(),
        "log_file": str(log_path.resolve()),
        "python": cmd[0],
        "note": (
            "GitHub Actions continues running while the laptop sleeps, "
            "but this local watcher pauses during sleep and resumes when awake or restarted."
        ),
    }
    write_json_atomic(pid_path, info)
    return info


def write_smoke_markdown_report(orch: Orchestrator, output_path: Path) -> None:
    """Write a concise Vietnamese markdown summary of collected runs & hashes."""
    summary = orch.aggregate_summary()
    status_file = orch.run_dir / "STATUS.json"
    status_data = {}
    if status_file.exists():
        import json

        status_data = json.loads(status_file.read_text(encoding="utf-8"))
    acc_by_owner = {a["owner"]: a for a in status_data.get("accounts", [])}

    lines = [
        f"# Báo cáo smoke hạ tầng GitHub Actions — `{summary['run_tag']}`",
        "",
        f"- Nhánh điều phối: `{summary.get('branch')}`",
        f"- Manifest SHA-256: `{summary.get('manifest_sha256')}`",
        f"- Cập nhật (UTC): `{summary.get('updated_at')}`",
        f"- Số batch thu được: `{summary['collected_batches']}/{summary['expected_batches']}`",
        f"- Xác thực toàn bộ hash: `{'PASS' if summary['all_verified'] else 'FAIL'}`",
        "",
        "| Tài khoản / Repo | Batch | Run ID | Commit | Trạng thái | CPU | RAM | result.enc SHA-256 (16 ký tự đầu) | Kiểm hash |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for shard in summary.get("shards", []):
        owner = shard["owner"]
        repo_full = shard["full_name"]
        acc = acc_by_owner.get(owner, {})
        run_status = acc.get("run_conclusion") or acc.get("run_status") or "unknown"
        for bid in shard.get("jobs", []):
            b = summary["batches"].get(bid)
            if not b:
                lines.append(
                    f"| `{repo_full}` | `{bid}` | `{shard.get('run_id')}` | `{str(shard.get('commit',''))[:10]}` | `{run_status}` | - | - | - | MISSING |"
                )
                continue
            sysinfo = b.get("sysinfo") or {}
            cpu = f"{sysinfo.get('cpu_model', '?')} ({sysinfo.get('cpu_count_logical', '?')} vCPU)"
            ram = sysinfo.get("mem_total", "?")
            enc_short = str(b.get("result_enc_sha256", ""))[:16]
            v_ok = "PASS" if b.get("verified") else "FAIL"
            lines.append(
                f"| `{repo_full}` | `{bid}` | `{b.get('run_id')}` | `{str(b.get('commit',''))[:10]}` | `{run_status}` | {cpu} | {ram} | `{enc_short}` | **{v_ok}** |"
            )

    lines.extend(
        [
            "",
            "## Chi tiết SHA-256 file kết quả",
            "",
            "| Batch | File | SHA-256 |",
            "|---|---|---|",
        ]
    )
    for bid, b in sorted(summary["batches"].items()):
        for fname, fhash in sorted((b.get("file_hashes") or {}).items()):
            lines.append(f"| `{bid}` | `{fname}` | `{fhash}` |")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
