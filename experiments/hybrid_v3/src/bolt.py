"""BOLT HYBRID V3: time-safe two-branch nesting solver.

    python bolt.py --input in.json --output out.json [--seed 42] [--budget 120]

Branches (search code unchanged from the frozen V1 package):
  block chain  solver/solve_v3.py (parity_i1) -> tail.py (circle kits) -> extend.py (hetero_safe)
  tile         v3_tile.py (VinhTg TileSqueeze)

Changes against V1 (frozen/compare.py):
  * Every deadline counts from this process's creation time, not from after the imports.
  * Block-chain layouts are checked by the branch itself (checker + 1.0001 mm margin) before they
    are written, so they are not graded a second time at the end.
  * Tile layouts are graded by a background thread while the search runs. A tile layout that has
    not passed this grading by selection time is ignored; the previous graded one is used.
  * The tile deadline moves earlier by the predicted grading time of a near-full sheet.
  * Branch processes are killed at fixed times; the output is always written, from files that
    already exist (block, then graded tile, then an empty layout).
CPU allocation comes from policy.py (default: the V1 rule).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

T_IMPORT = time.time()
try:
    import psutil

    T0 = min(T_IMPORT, psutil.Process().create_time())
except Exception:  # noqa: BLE001
    psutil = None
    T0 = T_IMPORT

HERE = Path(__file__).resolve().parent
PY = sys.executable
sys.path.insert(0, str(HERE))
import policy as pol  # noqa: E402

# Schedule, seconds after process creation for a 120 s budget (scaled for other budgets).
# V1 ran tile to ~113.5 s, the block chain to ~116.5 s and the tile join to ~117 s after process start
# (its clock began ~0.5 s late), then graded for up to several seconds more. V3 keeps the search
# schedule and drops the late grading, which ends every run by about 117.3 s.
T_TILE_END = 113.3      # tile search deadline, before the grading allowance
T_BLOCK_END = 116.3     # block chain (solve -> tail -> extend) is killed after this
T_TILE_JOIN = 116.7     # tile process is killed after this
T_SELECT = 117.2        # last moment to accept a tile grading result
GRADE_SAFETY = 1.35     # multiplier on the predicted grading time
GRADE_C = 2.2e-5        # seconds per (vertex + 20 per piece) per kit, measured on a loaded laptop


def now() -> float:
    return time.time() - T0


def log(msg: str) -> None:
    print(f"[{now():7.2f}] {msg}", file=sys.stderr, flush=True)


def cpu_list() -> list[int]:
    try:
        return sorted(os.sched_getaffinity(0))
    except AttributeError:
        if psutil is not None:
            return sorted(psutil.Process().cpu_affinity())
        return list(range(os.cpu_count() or 1))


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if psutil is not None:
        try:
            kids = psutil.Process(proc.pid).children(recursive=True)
        except psutil.Error:
            kids = []
        for p in kids:
            try:
                p.kill()
            except psutil.Error:
                pass
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass


def spawn(cmd: list[str], cpus: list[int], log_path: Path, env: dict) -> subprocess.Popen:
    kw = {}
    if os.name != "nt" and hasattr(os, "sched_setaffinity"):
        kw["preexec_fn"] = lambda: os.sched_setaffinity(0, cpus)
    fh = open(log_path, "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=str(HERE), **kw)
    proc._bolt_log = fh  # type: ignore[attr-defined]
    if os.name == "nt" and psutil is not None:
        try:
            psutil.Process(proc.pid).cpu_affinity(cpus)
        except psutil.Error:
            pass
    return proc


def run_until(cmd: list[str], cpus: list[int], end_s: float, log_path: Path, env: dict) -> dict:
    """Run a command until it exits or the schedule time end_s (seconds after T0)."""
    t = now()
    proc = spawn(cmd, cpus, log_path, env)
    timeout = False
    try:
        proc.wait(timeout=max(0.05, end_s - now()))
    except subprocess.TimeoutExpired:
        timeout = True
        kill_tree(proc)
    proc._bolt_log.close()  # type: ignore[attr-defined]
    return {"rc": proc.returncode, "timeout": timeout, "seconds": round(now() - t, 3)}


def kits_in(path: Path) -> int:
    """Distinct set_id count of a layout file (0 if missing or unreadable)."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return len({p["set_id"] for p in doc.get("placements", [])})
    except Exception:  # noqa: BLE001
        return 0


def file_key(path: Path):
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def grade_cost_s(data: dict, n: int) -> float:
    verts = sum(len(p.get("vertices", [])) * int(p["quantity"]) for p in data["pieces"])
    pieces = sum(int(p["quantity"]) for p in data["pieces"])
    return 0.05 + GRADE_C * n * (verts + 20 * pieces)


class TileGrader(threading.Thread):
    """Grades new layouts of an ungraded branch with the frozen checker and the 1.0001 mm margin audit.

    A layout is graded only if its kit count beats both the best graded layout and the current
    count of the validated block chain (`rival()`), since the block count only grows: a layout that
    cannot win is never worth the grading time.
    """

    def __init__(self, data: dict, path: Path, rival=lambda: 0):
        super().__init__(daemon=True)
        self.data, self.path, self.rival = data, path, rival
        self.best_n = 0
        self.best_file = path.with_name(path.stem + ".graded.json")
        self.events: list = []
        self.stop = threading.Event()
        self.seen = None
        self.busy = False

    def run(self) -> None:
        sys.path[:0] = [str(HERE / "checker"), str(HERE / "solver")]
        from checker import check  # noqa: E402
        from safety import margin_audit  # noqa: E402

        while not self.stop.is_set():
            key = file_key(self.path)
            if key is None or key == self.seen:
                self.stop.wait(0.1)
                continue
            self.busy = True
            try:
                raw = self.path.read_bytes()
                doc = json.loads(raw)
            except Exception:  # noqa: BLE001  (replaced while reading)
                self.busy = False
                self.stop.wait(0.05)
                continue
            self.seen = key
            claimed = len({p.get("set_id") for p in doc.get("placements", [])})
            if claimed <= max(self.best_n, self.rival()):
                self.events.append({"t": round(now(), 2), "n": claimed, "skip": True})
                self.busy = False
                continue
            t = now()
            ok, n = False, 0
            try:
                v = check(self.data, doc)
                if v.get("valid"):
                    ok = bool(margin_audit(self.data, doc, required=1.0001).get("margin_ok"))
                    n = int(v.get("n", 0))
            except Exception as exc:  # noqa: BLE001
                self.events.append({"error": repr(exc)[:200]})
            self.events.append({"t": round(t, 2), "n": n, "ok": ok, "s": round(now() - t, 3)})
            if ok and n > self.best_n:
                tmp = self.best_file.with_suffix(".tmp")
                tmp.write_bytes(raw)
                os.replace(tmp, self.best_file)
                self.best_n = n
            self.busy = False

    def settle(self, until_s: float) -> None:
        """Wait until the newest layout is graded or until_s, whichever comes first."""
        while now() < until_s and self.is_alive():
            if not self.busy and file_key(self.path) in (None, self.seen):
                return
            time.sleep(0.03)


class Run:
    def __init__(self, args):
        self.args = args
        self.scale = args.budget / 120.0
        self.out = args.output.resolve()
        self.out.parent.mkdir(parents=True, exist_ok=True)
        raw = args.input.read_bytes()
        self.data = json.loads(raw.decode("utf-8-sig"))
        self.work = (args.workdir or self.out.parent / (self.out.stem + "_bolt")).resolve()
        self.work.mkdir(parents=True, exist_ok=True)
        self.inp = self.work / "input.json"
        self.inp.write_bytes(raw)
        self.metrics: dict = {"t_import": round(T_IMPORT - T0, 3)}
        self.block_target = self.work / "block_ext.json"
        self.block_base = self.work / "block" / "base.json"
        self.blf_out = self.work / "blf.json"
        self.blf_proc = None
        self.grader: TileGrader | None = None
        self.written = False

    def t(self, s: float) -> float:
        return s * self.scale

    def block_now(self) -> int:
        """Kit count of the best validated block-chain layout written so far."""
        files = [self.block_target, self.block_base, self.work / "block" / "g2.json"]
        return max(kits_in(f) for f in files)

    def solve(self) -> None:
        data, work, seed = self.data, self.work, str(self.args.seed)
        cpus = cpu_list()
        plan = pol.decide(data, cpus)
        self.metrics["policy"] = plan
        log(f"cpus={cpus} plan={plan}")
        env = dict(os.environ)
        has_disk = any("radius" in p for p in data["pieces"])
        env["GEO53_METHOD"] = "G2" if has_disk else "C"
        if has_disk:
            env["BOLT_ENTRY"] = "disk"
        env.setdefault("OPENBLAS_NUM_THREADS", "1")
        env.setdefault("OMP_NUM_THREADS", "1")

        tile_proc = None
        tile_out = work / "tile.json"
        if plan["tile_cpus"]:
            ub = max(1, int(math.floor(float(data["L"]) * float(data["W"]) / pol.kit_area(data))))
            g = grade_cost_s(data, max(1, int(0.9 * ub)))
            tile_end = self.t(min(T_TILE_END, T_SELECT - 0.4 - GRADE_SAFETY * g))
            self.metrics.update(tile_deadline=round(tile_end, 2), grade_pred_s=round(g, 3))
            cmd = [PY, "-B", str(HERE / "v3_tile.py"), str(self.inp), str(tile_out), repr(T0 + tile_end)]
            tile_proc = spawn(cmd, plan["tile_cpus"], work / "tile.log", env)
            self.grader = TileGrader(data, tile_out, rival=self.block_now)
            self.grader.start()

        self.blf_proc = None
        if plan.get("blf_end"):
            cpus_blf = plan.get("blf_cpus") or plan["tile_cpus"] or plan["block_cpus"]
            cmd = [PY, "-B", str(HERE / "v3_blf.py"), str(self.inp), str(self.blf_out), repr(T0 + self.t(plan["blf_end"]))]
            self.blf_proc = spawn(cmd, cpus_blf, work / "blf.log", env)

        chain: dict = {}
        if plan["block_cpus"]:
            block_end = self.t(T_BLOCK_END if tile_proc else T_BLOCK_END + 1.5)
            bdir = work / "block"
            bdir.mkdir(exist_ok=True)
            sol = bdir / ("g2.json" if has_disk else "base.json")
            base, target, bc = self.block_base, self.block_target, plan["block_cpus"]
            chain["solve"] = run_until(
                [PY, "-B", str(HERE / "solver" / "solve_v3.py"), "--input", str(self.inp), "--output", str(sol),
                 "--seed", seed, "--budget", str(self.args.budget), "--early-exit-excess", "0.04"],
                bc, block_end, work / "block_solve.log", env)
            try:
                chain["source"] = json.loads(sol.with_suffix(".metrics.json").read_bytes()).get("source")
            except Exception:  # noqa: BLE001
                pass
            if has_disk and sol.exists():
                shutil.copyfile(sol, base)
                rem = block_end - now()
                if rem > 3 and chain["solve"]["rc"] == 0 and not chain["solve"]["timeout"]:
                    chain["tail"] = run_until([PY, "-B", str(HERE / "tail.py"), str(self.inp), str(base), str(sol), "C",
                                               seed, repr(rem)], bc, block_end, work / "block_tail.log", env)
            n_base = kits_in(base)
            if base.exists():
                shutil.copyfile(base, target)
                rem = block_end - now()
                if n_base > 0 and rem > 2.5:
                    chain["extend"] = run_until([PY, "-B", str(HERE / "extend.py"), str(self.inp), str(base), str(target),
                                                 "hetero_safe", str(n_base), seed, repr(rem)], bc, block_end,
                                                work / "block_ext.log", env)
            chain["n_base"] = n_base
            chain["n"] = kits_in(target)
            log(f"block chain done n={chain['n']}")
        self.metrics["block"] = chain

        if tile_proc is not None:
            info = {}
            try:
                tile_proc.wait(timeout=max(0.05, self.t(T_TILE_JOIN) - now()))
                info["rc"] = tile_proc.returncode
            except subprocess.TimeoutExpired:
                kill_tree(tile_proc)
                info["rc"] = "cut"
            tile_proc._bolt_log.close()  # type: ignore[attr-defined]
            self.grader.settle(self.t(T_SELECT))
            self.grader.stop.set()
            info.update(n_written=kits_in(tile_out), n_graded=self.grader.best_n, events=self.grader.events[-8:])
            self.metrics["tile"] = info
        if self.blf_proc is not None:
            if self.blf_proc.poll() is None:
                kill_tree(self.blf_proc)
            self.blf_proc._bolt_log.close()  # type: ignore[attr-defined]
            self.metrics["blf"] = {"rc": self.blf_proc.returncode, "n": kits_in(self.blf_out)}

    def finalize(self) -> None:
        if self.written:
            return
        n_block = kits_in(self.block_target)
        cand_block = self.block_target
        if n_block == 0:
            n_block, cand_block = kits_in(self.block_base), self.block_base
        n_tile = self.grader.best_n if self.grader else 0
        n_blf = kits_in(self.blf_out)
        if n_block > 0 and n_block >= max(n_tile, n_blf):
            best, src = cand_block, "block"
        elif n_tile > 0 and n_tile >= n_blf:
            best, src = self.grader.best_file, "tile"
        elif n_blf > 0:
            best, src = self.blf_out, "blf"
        else:
            best, src = None, None
        tmp = self.out.with_name(self.out.name + ".tmp")
        if best is not None:
            shutil.copyfile(best, tmp)
        else:
            tmp.write_text(json.dumps({"placements": []}))
        os.replace(tmp, self.out)
        self.written = True
        self.metrics.update(winner=src, n=max(n_block, n_tile, n_blf), n_block=n_block, n_tile=n_tile, n_blf=n_blf,
                            t_out=round(now(), 3))
        log(f"output {src} n={self.metrics['n']}")
        if os.environ.get("BOLT_METRICS"):
            self.out.with_name(self.out.stem + ".metrics.json").write_text(json.dumps(self.metrics, default=str))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--budget", type=float, default=120.0)
    ap.add_argument("--workdir", type=Path, default=None)
    run = Run(ap.parse_args())
    try:
        run.solve()
    except BaseException as exc:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        run.metrics["error"] = repr(exc)[:300]
    finally:
        run.finalize()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
