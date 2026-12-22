"""Command-line interface for the standalone 6-account GitHub Actions orchestrator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Sequence

# Support running directly as `python tools/gha_orchestrator/cli.py ...`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.gha_orchestrator.config import ConfigError, load_config
from tools.gha_orchestrator.orchestrator import Orchestrator, OrchestratorError, utc_now_iso
from tools.gha_orchestrator.watcher import (
    spawn_detached_watcher,
    write_smoke_markdown_report,
)


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", required=True, help="Path to JSON orchestrator config file.")
    parser.add_argument(
        "--override",
        default=None,
        help="Optional local JSON override file (e.g. local paths/key_file, never committed).",
    )
    parser.add_argument("--run-tag", default=None, help="Override run_tag from config.")
    parser.add_argument("--state-dir", default=None, help="Override state_dir from config.")
    parser.add_argument(
        "--key-file",
        default=None,
        help="Optional path to local artifact encryption key file (never printed).",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gha-orchestrator",
        description="Standalone multi-account GitHub Actions sealed orchestrator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check local tools, key round-trip, config, and repo access.")
    _add_common_args(p_doc)
    p_doc.add_argument(
        "--skip-remote",
        action="store_true",
        help="Skip remote GitHub API checks (local offline validation only).",
    )

    p_prep = sub.add_parser("prepare", help="Freeze plan, payload, inputs, and SHA-256 manifest without dispatching.")
    _add_common_args(p_prep)
    p_prep.add_argument(
        "--force",
        action="store_true",
        help="Overwrite prepared plan/manifest if no shard has been dispatched yet.",
    )

    p_disp = sub.add_parser("dispatch", help="Dispatch only undispatched shards for the specified run.")
    _add_common_args(p_disp)
    p_disp.add_argument("--accounts", nargs="+", default=None, help="Optional subset of owner names.")
    p_disp.add_argument("--dry-run", action="store_true", help="Preview dispatch without pushing.")

    p_stat = sub.add_parser("status", help="Show queued/running/completed/failed counts per account.")
    _add_common_args(p_stat)
    p_stat.add_argument("--accounts", nargs="+", default=None, help="Optional subset of owner names.")
    p_stat.add_argument("--no-jobs", action="store_true", help="Skip per-job API queries (run status only).")

    p_col = sub.add_parser("collect", help="Download, decrypt, and verify completed artifacts.")
    _add_common_args(p_col)
    p_col.add_argument("--accounts", nargs="+", default=None, help="Optional subset of owner names.")

    p_watch = sub.add_parser("watch", help="Continuously poll, collect, and summarize a run.")
    _add_common_args(p_watch)
    p_watch.add_argument("--interval", type=float, default=30.0, help="Polling interval in seconds.")
    p_watch.add_argument(
        "--max-minutes",
        type=float,
        default=0.0,
        help="Optional local watch timeout in minutes (0 = wait until run completes).",
    )
    p_watch.add_argument("--once", action="store_true", help="Execute one poll/collect cycle and exit.")
    p_watch.add_argument(
        "--detach",
        action="store_true",
        help="Launch hidden background watcher (Windows pythonw/CREATE_NO_WINDOW; no flashing terminal).",
    )
    p_watch.add_argument("--log-file", default=None, help="Append watch progress lines to a log file.")
    p_watch.add_argument(
        "--summary-md",
        default=None,
        help="Optional path to write a Markdown report after collection completes.",
    )

    p_cancel = sub.add_parser("cancel", help="Cancel ONLY the exact workflow run IDs of the specified run.")
    _add_common_args(p_cancel)
    p_cancel.add_argument("--accounts", nargs="+", default=None, help="Optional subset of owner names.")
    p_cancel.add_argument("--dry-run", action="store_true", help="Show which run IDs would be cancelled.")

    return parser


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False), flush=True)


def _print_doctor(data: dict[str, Any]) -> None:
    print(f"[doctor] run_tag={data['run_tag']} overall={'OK' if data['ok'] else 'FAILED'}")
    print("Tools:")
    for name, info in data["tools"].items():
        mark = "OK" if info["ok"] else "MISSING"
        print(f"  - {name:10s}: {mark} ({info.get('version') or info.get('path') or '-'})")
    kc = data["encryption_key"]
    print(
        f"Encryption key: {'OK' if kc['ok'] else 'FAIL'} "
        f"(source={kc.get('source', '-')}, error={kc.get('error', '-')})"
    )
    pc = data["payload_sources"]
    print(f"Payload/inputs: {'OK' if pc['ok'] else 'MISSING ' + str(pc['missing'])}")
    sp = data["schedule_preview"]
    print(
        f"Schedule preview: {sp['total_jobs']} jobs across {sp['enabled_repos']} repos | "
        f"solver_budget={sp['solver_budget_s']}s x {sp['runs_per_job']} | "
        f"workflow_timeout={sp['workflow_timeout_minutes']}m (required>={sp['required_timeout_minutes']}m)"
    )
    if not data["skipped_remote"]:
        print("Compute repos:")
        for r in data["repos"]:
            mark = "OK" if r["ok"] else "BLOCKED"
            print(
                f"  - {r['repo']:38s} [{mark}] push={r['push_permission']} "
                f"secret({r['secret_name']})={r['secret_present']} max_parallel={r['max_parallel']}"
                + (f" err={r['error']}" if r.get("error") else "")
            )


def _print_status(data: dict[str, Any]) -> None:
    t = data["totals"]
    print(
        f"[status] run_tag={data['run_tag']} batches={t['collected_batches']}/{t['total_batches']} "
        f"queued={t['queued']} running={t['running']} completed={t['completed']} failed={t['failed']}"
    )
    for a in data["accounts"]:
        print(
            f"  - {a['repo']:38s} run_id={str(a['run_id']):12s} "
            f"status={str(a['run_status']):18s} conc={str(a['run_conclusion']):10s} "
            f"Q={a['queued']} R={a['running']} C={a['completed']} F={a['failed']} "
            f"collected={a['collected_batches']}/{a['total_batches']}"
            + (f" err={a['error']}" if a.get("error") else "")
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        cfg = load_config(
            args.config,
            run_tag_override=args.run_tag,
            state_dir_override=args.state_dir,
            key_file_override=args.key_file,
            local_override_path=args.override,
        )
        orch = Orchestrator(cfg)

        if args.command == "doctor":
            res = orch.doctor(skip_remote=args.skip_remote)
            if args.as_json:
                _print_json(res)
            else:
                _print_doctor(res)
            return 0 if res["ok"] else 1

        if args.command == "prepare":
            res = orch.prepare(force=args.force)
            if args.as_json:
                _print_json(res)
            else:
                print(
                    f"[prepare] status={res['status']} run_tag={res['run_tag']} "
                    f"jobs={res['total_jobs']} manifest_sha256={res.get('manifest_sha256')}"
                )
                print(f"  state: {res['run_dir']}")
            return 0

        if args.command == "dispatch":
            res = orch.dispatch(accounts=args.accounts, dry_run=args.dry_run)
            if args.as_json:
                _print_json(res)
            else:
                print(
                    f"[dispatch] run_tag={res['run_tag']} dry_run={res['dry_run']} "
                    f"dispatched={res['dispatched']} skipped={res['skipped']} failed={res['failed']}"
                )
                for r in res["results"]:
                    print(
                        f"  - {r['repo']:38s} {r['action']} "
                        f"commit={str(r.get('commit') or '-')[:12]} jobs={len(r.get('jobs', []))}"
                    )
                for e in res["errors"]:
                    print(f"  ! {e['repo']:38s} ERROR: {e['error']}")
            return 0 if res["failed"] == 0 else 1

        if args.command == "status":
            res = orch.status(accounts=args.accounts, include_jobs=not args.no_jobs)
            if args.as_json:
                _print_json(res)
            else:
                _print_status(res)
            return 0

        if args.command == "collect":
            res = orch.collect(accounts=args.accounts)
            agg = orch.aggregate_summary()
            out = {"collect": res, "summary_path": str(orch.run_dir / "SUMMARY.json"), "all_verified": agg["all_verified"]}
            if args.as_json:
                _print_json(out)
            else:
                print(
                    f"[collect] run_tag={res['run_tag']} collected_now={res['collected_now']} "
                    f"already_collected={res['already_collected']} pending={res['pending']} "
                    f"errors={len(res['errors'])}"
                )
                for a in res["accounts"]:
                    print(
                        f"  - {a['repo']:38s} run_id={a['run_id']} "
                        f"new={len(a['collected_now'])} done={len(a['already_collected'])} "
                        f"missing={len(a['missing'])}"
                    )
                for e in res["errors"]:
                    print(f"  ! ERROR: {e}")
            return 0 if not res["errors"] else 1

        if args.command == "watch":
            if args.detach:
                info = spawn_detached_watcher(
                    config_path=Path(args.config),
                    run_tag=cfg.run_tag,
                    state_dir=str(cfg.resolved_state_dir()),
                    key_file=args.key_file,
                    override_path=Path(args.override) if args.override else None,
                    interval_s=args.interval,
                    max_minutes=args.max_minutes,
                    run_dir=orch.run_dir,
                    summary_md=args.summary_md,
                )
                if args.as_json:
                    _print_json(info)
                else:
                    print(
                        f"[watch] detached pid={info['pid']} run_tag={cfg.run_tag} "
                        f"log={info['log_file']}"
                    )
                    print(f"  note: {info['note']}")
                return 0

            log_path = Path(args.log_file) if args.log_file else (orch.run_dir / "watch.log")

            def _on_tick(tick: dict[str, Any]) -> None:
                ws = tick["watch_state"]
                line = (
                    f"{utc_now_iso()} [watch] run_tag={ws['run_tag']} state={ws['state']} "
                    f"collected={ws['collected_batches']}/{ws['expected_batches']} "
                    f"Q={ws['totals']['queued']} R={ws['totals']['running']} "
                    f"C={ws['totals']['completed']} F={ws['totals']['failed']}"
                )
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as lf:
                    lf.write(line + "\n")
                if not args.as_json:
                    print(line, flush=True)

            res = orch.watch(
                interval_s=args.interval,
                max_minutes=args.max_minutes,
                once=args.once,
                on_tick=_on_tick,
            )
            if args.summary_md:
                write_smoke_markdown_report(orch, Path(args.summary_md))
            if args.as_json:
                _print_json(res["watch_state"])
            return 0 if res["watch_state"]["state"] in {"complete", "running"} else 1

        if args.command == "cancel":
            res = orch.cancel(accounts=args.accounts, dry_run=args.dry_run)
            if args.as_json:
                _print_json(res)
            else:
                print(f"[cancel] run_tag={res['run_tag']} dry_run={res['dry_run']}")
                for r in res["results"]:
                    print(
                        f"  - {r['repo']:38s} run_id={r.get('run_id')} "
                        f"commit={str(r.get('commit') or '-')[:10]} action={r['action']}"
                        + (f" err={r['error']}" if r.get("error") else "")
                    )
            return 0 if not any(r["action"] == "error" for r in res["results"]) else 1

        raise OrchestratorError(f"Unknown command: {args.command}")
    except (ConfigError, OrchestratorError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
