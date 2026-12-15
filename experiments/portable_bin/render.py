"""Render a single isolated geo-sweeps branch locally. No automatic publish.
From repo root: python experiments/portable_bin/render.py build|matrix|c3 VERSION OWNER/geo-sweeps
Set PARALLEL_OUT and PARALLEL_KEY_FILE outside the checkout. Only bundle.enc and
.github/workflows/ go into the new isolated branch. Never stage private files.
For a fresh build update the pinned artifact run and hashes before matrix.
"""

import io
import json
import os
import re
import subprocess as sp
import sys
import tarfile
from pathlib import Path

P = Path(os.environ["PARALLEL_OUT"]).resolve()
root = Path.cwd()
key = Path(os.environ["PARALLEL_KEY_FILE"])


def git(*a):
    return sp.check_output(["git", *a])


def rows(path):
    return list(
        map(
            json.loads,
            git(
                "show",
                "db30f6ca6999c6889b99a17d9919d468ebb032e1:results/"
                + path
                + "_ROWS.jsonl",
            ).splitlines(),
        )
    )


t = rows("t1/T1")
repos = list(dict.fromkeys(x["repository"] for x in t))
mode, ver, repo = sys.argv[1:]
assert repo in repos and re.fullmatch("[a-z0-9-]+", ver)
assert not P.is_relative_to(root)
scope = {"build": "portable_bin", "matrix": "portable_bin", "c3": "c3_exact"}[mode]
src = root / "experiments" / scope
files = {}


def add(name, b):
    files[name] = b


def blob(p):
    add(p, git("show", "40777b41d819c33b1502d0a2eb82d204cafbece0:" + p))


if mode == "build":
    for f in ["warm_target.cmake", "warm_runner.cpp"]:
        add(
            f,
            git(
                "show",
                "7f06be0c3970ec7e5c3c691ac558ce9ccb83ae04:_research/IT_Hackathon_2026_PS_WARM_20261210/"
                + f,
            ),
        )
    for f in ["Cargo.lock", "combined.patch", "tune_patch.py", "parity_c4_patch.py"]:
        blob("solver/parity_i1/bin/" + f)
    add("build.sh", (src / "build.sh").read_bytes())
if mode == "c3":
    blob("solver/parity_i1/bin/sparrow_i1")
    add("exact.py", (src / "exact.py").read_bytes())
if mode == "matrix":
    for p in (
        git(
            "ls-tree",
            "-r",
            "--name-only",
            "40777b4",
            "--",
            "solver",
            "checker",
            "requirements.lock.txt",
        )
        .decode()
        .splitlines()
    ):
        if "/corpus/" not in p:
            blob(p)
    for f in ["probe.py", "matrix.sh"]:
        add(f, (src / f).read_bytes())
    ids = [
        x["id"]
        for x in json.loads(
            Path("bench/plans/E2E/ROUND2/LARGE_BTC_PLAN.json").read_text()
        )["cases"]
        if x["split"] == "external_nonlocked"
    ][:10]
    assert len(ids) == 10 and ids[:2] == ["set_000000", "set_000001"]
    print(ids)
    for i in ids:
        blob("bench/data/btc/" + i + ".json")
    add("ids.json", json.dumps(ids).encode())
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as ar:
    for name, b in files.items():
        info = tarfile.TarInfo(name)
        info.size = len(b)
        info.mode = 0o755
        ar.addfile(info, io.BytesIO(b))
sealed = sp.check_output(
    [
        "openssl",
        "enc",
        "-aes-256-cbc",
        "-pbkdf2",
        "-iter",
        "200000",
        "-pass",
        "file:" + str(key),
    ],
    input=buf.getvalue(),
)


def render(repo):
    owner = repo.split("/")[0]
    branch = "codex/parallel-1-" + mode + "-" + ver
    d = P / branch / owner
    d.mkdir(parents=True, exist_ok=False)
    print(d)
    y = (src / (mode + ".yml")).read_text().replace("BRANCH", branch)
    if mode == "c3":
        tt = [x for x in t if x["repository"] == repo and x["variant"] == "V0"]
        cases = [f"{x['cohort']}-{x['case_index']}-{x['case']}" for x in tt]
        y = y.replace("ENTRIES", json.dumps(cases)).replace(
            "PREPID", str(tt[0]["run_id"])
        )
    if mode == "matrix":
        i = repos.index(repo)
        y = y.replace(
            "ENTRIES",
            json.dumps(
                [
                    x
                    for j, x in enumerate(
                        ["ubuntu:20.04", "ubuntu:22.04", "ubuntu:24.04", "debian:12"]
                        + list(range(10))
                    )
                    if j % 6 == i
                ]
            ),
        )
    wf = d / ".github/workflows" / ("parallel-" + mode + ".yml")
    wf.parent.mkdir(parents=True)
    wf.write_bytes(y.encode())
    (d / "bundle.enc").write_bytes(sealed)


render(repo)
