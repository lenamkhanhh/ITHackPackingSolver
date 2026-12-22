"""GitHub Actions workflow YAML renderer for sealed multi-batch execution."""

from __future__ import annotations

import json
import shlex

from .config import ComputeConfig, EncryptionConfig, MAX_PARALLEL_HARD_LIMIT


def render_workflow_yaml(
    *,
    run_tag: str,
    branch: str,
    batch_ids: list[str],
    pack_sha256: str,
    command: str,
    compute: ComputeConfig,
    encryption: EncryptionConfig,
    max_parallel: int,
    timeout_minutes: int,
    artifact_prefix: str,
    artifact_retention_days: int,
) -> str:
    """Render a self-contained sealed GitHub Actions workflow YAML."""
    if not batch_ids:
        raise ValueError("batch_ids cannot be empty")
    if not (1 <= max_parallel <= MAX_PARALLEL_HARD_LIMIT):
        raise ValueError(f"max_parallel must be in 1..{MAX_PARALLEL_HARD_LIMIT}")

    # Allow templates to write either `${{ matrix.batch }}` or `@{ matrix.batch }}`.
    rendered_cmd = command.replace("@{", "${{").strip()
    if "\n" in rendered_cmd:
        cmd_lines = "\n".join(f"          {line}" for line in rendered_cmd.splitlines())
    else:
        cmd_lines = f"          {rendered_cmd}"

    pip_step = ""
    if compute.pip_packages:
        quoted = " ".join(shlex.quote(pkg) for pkg in compute.pip_packages)
        pip_step = (
            "      - name: Install Python dependencies\n"
            f"        run: python -m pip install -q {quoted}\n"
        )

    env_lines = [
        "          export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1"
    ]
    if compute.cpus is not None:
        env_lines.append(f"          export GHA_ORCH_CPUS={compute.cpus}")
    if compute.solver_budget_s > 0:
        env_lines.append(f"          export GHA_ORCH_SOLVER_BUDGET_S={compute.solver_budget_s}")
    env_lines.append(f"          export GHA_ORCH_RUNS_PER_JOB={compute.runs_per_job}")
    for key, val in sorted(compute.env.items()):
        env_lines.append(f"          export {key}={shlex.quote(val)}")
    env_block = "\n".join(env_lines)

    secret_ref = "${{ secrets." + encryption.secret_name + " }}"
    batch_ref = "${{ matrix.batch }}"

    return (
        f"name: Orchestrator {run_tag}\n"
        "on:\n"
        "  push:\n"
        f"    branches: [{json.dumps(branch)}]\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  run:\n"
        f"    runs-on: {compute.runs_on}\n"
        f"    timeout-minutes: {timeout_minutes}\n"
        "    strategy:\n"
        "      fail-fast: false\n"
        f"      max-parallel: {max_parallel}\n"
        "      matrix:\n"
        f"        batch: {json.dumps(batch_ids)}\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          persist-credentials: false\n"
        "      - uses: actions/setup-python@v5\n"
        "        with:\n"
        f"          python-version: {json.dumps(compute.python_version)}\n"
        f"{pip_step}"
        "      - name: Unpack\n"
        "        env:\n"
        f"          {encryption.secret_name}: {secret_ref}\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        f'          echo "{pack_sha256}  pack.enc" | sha256sum -c -\n'
        f"          openssl enc -d -{encryption.cipher} -pbkdf2 -iter {encryption.pbkdf2_iter} "
        f"-in pack.enc -pass env:{encryption.secret_name} | tar xz\n"
        "      - name: Process\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        f"{env_block}\n"
        "          mkdir -p out\n"
        '          test "${GITHUB_RUN_ATTEMPT:-1}" = "1"\n'
        f"{cmd_lines}\n"
        "      - name: Seal\n"
        "        if: always()\n"
        "        env:\n"
        f"          {encryption.secret_name}: {secret_ref}\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          mkdir -p out\n"
        f"          tar czf - out | openssl enc -{encryption.cipher} -pbkdf2 -iter {encryption.pbkdf2_iter} "
        f"-pass env:{encryption.secret_name} -out result.enc\n"
        "      - uses: actions/upload-artifact@v4\n"
        "        if: always()\n"
        "        with:\n"
        f"          name: {artifact_prefix}{batch_ref}\n"
        "          path: result.enc\n"
        f"          retention-days: {artifact_retention_days}\n"
    )
