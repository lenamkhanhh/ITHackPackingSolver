"""Create a separate payload key for wp23 waves and store it as a NEW Actions secret on the geo-sweeps repos.

Use when the shared `MVP_ARTIFACT_KEY` file is not available on this machine. Nothing shared is overwritten:
the team secret `MVP_ARTIFACT_KEY` stays as it is; wp23 configs built with `--secret-name WP23_ARTIFACT_KEY
--key-filename wp23-artifact-20261224.key` use the new secret instead.

The key (48 random bytes, URL-safe base64, no trailing newline) is written to `<git-common-dir>/<key filename>`,
which git never tracks, and sent to `gh secret set` on stdin. It is never printed, logged or committed.

    python experiments/wp23_opus_rust/gha/setup_wave_key.py --owners lenamkhanhh KenGieth ...
"""
from __future__ import annotations

import argparse
from pathlib import Path
import secrets
import shutil
import subprocess


def git_common_dir() -> Path:
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.strip()
    return Path(out).resolve()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--owners", nargs="+", required=True)
    ap.add_argument("--repo", default="geo-sweeps")
    ap.add_argument("--secret-name", default="WP23_ARTIFACT_KEY")
    ap.add_argument("--key-filename", default="wp23-artifact-20261224.key")
    args = ap.parse_args()
    if args.secret_name == "MVP_ARTIFACT_KEY":
        raise SystemExit("refusing to overwrite the shared team secret MVP_ARTIFACT_KEY")
    gh = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"

    key_path = git_common_dir() / args.key_filename
    if key_path.is_file() and key_path.read_text(encoding="utf-8").strip():
        key = key_path.read_text(encoding="utf-8").strip()
        print(f"[setup_wave_key] reusing existing local key file {key_path.name} (not printed)")
    else:
        key = secrets.token_urlsafe(48)
        key_path.write_bytes(key.encode("ascii"))
        print(f"[setup_wave_key] wrote new local key file {key_path} (not printed)")

    failures = 0
    for owner in args.owners:
        repo = f"{owner}/{args.repo}"
        proc = subprocess.run([gh, "secret", "set", args.secret_name, "-R", repo], input=key.encode("ascii"),
                              capture_output=True)
        ok = proc.returncode == 0
        failures += not ok
        err = proc.stderr.decode("utf-8", "replace").strip().replace(key, "***")[:200]
        print(f"[setup_wave_key] {repo}: {'OK' if ok else 'FAIL ' + err}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
