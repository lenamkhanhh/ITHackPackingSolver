"""Serve finals_web and run the solver behind it.

    python -m finals_api [--port 8151]

    POST   /api/jobs             start a job (or queue it), returns {"id"}
    GET    /api/jobs/ID          state, queue position, best result so far (numbers only); the plans once ready
    GET    /api/jobs/ID/best     the best complete plan so far with every piece, for drawing it while the search runs
    POST   /api/jobs/ID/finish   stop searching; the job is ready a moment later with the plans found so far
    DELETE /api/jobs/ID          drop the job

One job runs at a time and may use the whole machine. The page polls, so a public tunnel never has to hold a request
open for minutes. The server listens on 127.0.0.1 only: a tunnel on the same machine publishes it.
Orders stay in memory and are forgotten after KEEP_S.
"""
from __future__ import annotations

import argparse
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache, partial
import gzip
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
import traceback
from typing import Any

from .bridge import RequestError, parse_request

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "finals_web"
MAX_BODY = 5_000_000
MAX_WAITING = 8
KEEP_S = 1800.0
FINISH_S = 12.0                  # after "finish": time to complete the plans before the last incumbent is used instead
OVERTIME_S = 20.0                # a worker still silent this long after its own time limit is stopped
GONE_S = 75.0                    # no question from the page for this long: the visitor has left. Browsers slow the timers
                                 # of a hidden tab to one a minute, so it must stay above 60
DONE = ("ready", "failed", "cancelled")


PACKED = {".html", ".js", ".css", ".json", ".txt"}
PRIVATE = re.compile(r"(test|tools)([\\/]|$)|.*\.(py|md)$|package\.json$", re.IGNORECASE)     # in finals_web, not for visitors


@lru_cache(maxsize=64)
def packed(path: Path, mtime: int) -> bytes:
    """A file of the page, gzipped once per version (`mtime` is only part of the key)."""
    return gzip.compress(path.read_bytes(), 6)


def kill_tree(proc: subprocess.Popen) -> None:
    """A venv's python.exe on Windows only launches the real interpreter, so the children have to go too."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=30, check=False)
    if proc.poll() is None:
        proc.kill()


@dataclass
class Job:
    id: str
    body: dict[str, Any]
    seconds: float
    state: str = "queued"
    created: float = field(default_factory=time.monotonic)
    seen: float = field(default_factory=time.monotonic)      # last time the page asked about it
    started: float | None = None
    ended: float | None = None
    best: dict[str, Any] | None = None       # last complete plan of a running solve
    result: dict[str, Any] | None = None
    error: str | None = None
    version: int = 0                         # grows with every better plan
    nested: int = 0
    finishing: bool = False
    angle: bool = False                      # still choosing the base angle
    proc: subprocess.Popen | None = None

    @property
    def gone(self) -> bool:
        return time.monotonic() - self.seen > GONE_S


class Jobs:
    """The queue. Every change of a job happens under `lock`."""

    def __init__(self) -> None:
        self.lock = threading.Condition()
        self.jobs: OrderedDict[str, Job] = OrderedDict()
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._make_room, daemon=True).start()

    def add(self, body: dict[str, Any]) -> Job:
        seconds = parse_request(body).seconds                # RequestError -> 400 before anything is queued
        with self.lock:
            now = time.monotonic()
            for job in [j for j in self.jobs.values() if j.ended is not None and now - j.ended > KEEP_S]:
                del self.jobs[job.id]
            waiting = [j for j in self.jobs.values() if j.state == "queued"]
            if len(waiting) >= MAX_WAITING:
                left = [j for j in waiting if j.gone]
                if not left:
                    raise OverflowError
                for job in left:
                    self._end(job, "cancelled")
            job = Job(secrets.token_urlsafe(16), body, seconds)
            self.jobs[job.id] = job
            self.lock.notify_all()
            return job

    def view(self, job: Job) -> dict[str, Any]:
        with self.lock:
            out: dict[str, Any] = {"state": job.state, "seconds": job.seconds}
            if job.state == "queued":
                out["ahead"] = sum(j.state in ("queued", "running") for j in self.jobs.values() if j.created < job.created)
            if job.started is not None:
                out["elapsed"] = round((job.ended or time.monotonic()) - job.started, 1)
                out["nested"] = job.nested
                out["angle"] = job.angle
            if job.best and job.state == "running":
                out["best"] = {k: job.best[k] for k in ("efficiency", "fabric", "version", "at")}
            if job.state == "ready":
                out["result"] = job.result
            if job.error:
                out["error"] = job.error
            return out

    def best(self, job: Job) -> dict[str, Any] | None:
        """The last incumbent in full. `best` is replaced, never changed, so it is safe to send outside the lock."""
        with self.lock:
            return job.best

    def finish(self, job: Job) -> bool:
        """Keep the best plan so far. False when there is none yet."""
        with self.lock:
            if job.state in DONE:
                return job.state == "ready"
            if job.best is None:
                return False
            if not job.finishing:
                job.finishing = True
                try:
                    job.proc.stdin.write("finish\n")
                    job.proc.stdin.flush()
                except OSError:
                    pass                                      # already leaving: _follow settles the job
                late = threading.Timer(FINISH_S, kill_tree, [job.proc])
                late.daemon = True
                late.start()
        return True

    def cancel(self, job: Job) -> None:
        with self.lock:
            if job.state in DONE:
                return
            self._end(job, "cancelled")
        if job.proc:
            kill_tree(job.proc)

    def _end(self, job: Job, state: str, *, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        job.state, job.result, job.error, job.ended, job.best, job.body = state, result, error, time.monotonic(), None, {}
        self.lock.notify_all()

    def _make_room(self) -> None:
        """A visitor who closed the page must not keep the next one waiting. With nobody waiting the job goes on."""
        while True:
            time.sleep(min(2.0, GONE_S))
            with self.lock:
                job = next((j for j in self.jobs.values() if j.state == "running" and j.gone), None)
                if job is None or not any(j.state == "queued" and not j.gone for j in self.jobs.values()):
                    continue
                self._end(job, "failed", error="Trang đã đóng hoặc mất mạng quá lâu nên máy chủ nhường lượt cho người khác. "
                                               "Hãy bấm tính lại.")
            try:
                kill_tree(job.proc)
            except Exception:  # noqa: BLE001 - this thread has to outlive any single job
                traceback.print_exc()

    def _run(self) -> None:
        while True:
            try:
                self._next()
            except Exception:  # noqa: BLE001 - one bad job must never stop the queue
                traceback.print_exc()
                with self.lock:
                    for job in self.jobs.values():
                        if job.state == "running":
                            self._end(job, "failed", error="Máy chủ không chạy được lượt tính này. Hãy bấm tính lại.")

    def _next(self) -> None:
        """Wait for a job and see it through. Visitors who are still there go first."""
        while True:
            with self.lock:
                job = min((j for j in self.jobs.values() if j.state == "queued"), key=lambda j: j.gone, default=None)
                if job is None:
                    self.lock.wait()
                    continue
                job.state, job.started = "running", time.monotonic()
                env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "PYTHONIOENCODING": "utf-8"}
                job.proc = subprocess.Popen([sys.executable, "-m", "finals_api.worker"], cwd=ROOT, env=env,
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
                body = json.dumps(job.body)
            return self._follow(job, body)

    def _follow(self, job: Job, body: str) -> None:
        proc = job.proc
        watchdog = threading.Timer(job.seconds + OVERTIME_S, kill_tree, [proc])
        watchdog.daemon = True
        watchdog.start()
        try:
            proc.stdin.write(body + "\n")
            proc.stdin.flush()
            for line in proc.stdout:
                self._event(job, json.loads(line))
        except (OSError, ValueError):
            pass                                              # the worker was stopped: handled just below
        finally:
            watchdog.cancel()
            kill_tree(proc)
            proc.wait()
            proc.stdout.close()
        with self.lock:
            if job.state == "running":                        # ended without an answer
                if job.best:
                    self._end(job, "ready", result={"plans": job.best["plans"], "stopped": True})
                else:
                    self._end(job, "failed", error="Thuật toán dừng giữa chừng, chưa có kết quả.")

    def _event(self, job: Job, ev: dict[str, Any]) -> None:
        with self.lock:
            if job.state != "running":
                return
            kind = ev.pop("event")
            if kind == "best":
                job.version += 1
                job.best = {**ev, "version": job.version, "at": round(time.monotonic() - job.started, 1)}
            elif kind == "nested":
                job.nested += 1
            elif kind == "angle":
                job.angle = ev["on"]
            elif kind == "done":
                self._end(job, "ready", result={**ev, "stopped": job.finishing})
            elif kind == "error":
                self._end(job, "failed", error=ev["message"])


class Handler(SimpleHTTPRequestHandler):
    # Windows may register .js as text/plain, and a browser then refuses to run modules.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".woff2": "font/woff2",
                      ".webp": "image/webp"}
    server_version, sys_version = "BOLT", ""
    timeout = 30

    def __init__(self, *args: Any, jobs: Jobs, **kwargs: Any) -> None:
        self.jobs = jobs
        super().__init__(*args, directory=str(WEB), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:   # noqa: A002 - signature of the base class
        if "/api/jobs/" not in self.path:                     # polling would flood the console
            super().log_message(format, *args)

    def takes_gzip(self) -> bool:
        return "gzip" in self.headers.get("Accept-Encoding", "")

    def send_head(self) -> Any:
        """Text files go out gzipped: three.js alone is 2.2 MB, slow through a tunnel."""
        path = Path(self.translate_path(self.path))
        if path == WEB:
            path = WEB / "index.html"
        if path.is_relative_to(WEB) and PRIVATE.match(str(path.relative_to(WEB))):
            return self.send_error(404)
        if path.suffix.lower() not in PACKED or not self.takes_gzip() or "If-Modified-Since" in self.headers \
                or self.path.endswith("/") and path.name != "index.html" or not path.is_file():
            return super().send_head()
        stat = path.stat()
        data = packed(path, stat.st_mtime_ns)
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Last-Modified", self.date_time_string(stat.st_mtime))
        self.end_headers()
        return BytesIO(data)

    def list_directory(self, path: Any) -> None:
        self.send_error(404)

    def reply(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body, ensure_ascii=False, allow_nan=False).encode()
        pack = len(data) > 2000 and self.takes_gzip()
        if pack:
            data = gzip.compress(data, 5)
        self.send_response(status)
        if pack:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def job(self, suffix: str = "") -> Job | None:
        m = re.fullmatch(rf"/api/jobs/([\w-]+){suffix}", self.path)
        with self.jobs.lock:
            job = self.jobs.jobs.get(m[1]) if m else None
            if job:
                job.seen = time.monotonic()
        if job is None:
            self.reply(404, {"error": "Không còn lượt tính này trên máy chủ."})
        return job

    def do_GET(self) -> None:
        if not self.path.startswith("/api/"):
            return super().do_GET()
        if self.path.endswith("/best"):
            if job := self.job("/best"):
                best = self.jobs.best(job)
                self.reply(200, best) if best else self.reply(409, {"error": "Chưa có phương án nào."})
            return
        if job := self.job():
            self.reply(200, self.jobs.view(job))

    def do_DELETE(self) -> None:
        if job := self.job():
            self.jobs.cancel(job)
            self.reply(200, self.jobs.view(job))

    def do_POST(self) -> None:
        # requiring JSON makes browsers ask first, so another site cannot start jobs through a visitor
        if self.headers.get_content_type() != "application/json":
            self.close_connection = True
            return self.reply(415, {"error": "Cần gửi JSON."})
        size = self.headers.get("Content-Length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            self.close_connection = True
            return self.reply(413, {"error": f"Dữ liệu quá lớn, tối đa {MAX_BODY // 1_000_000} MB."})
        data = self.rfile.read(int(size))
        if self.path != "/api/jobs":
            if job := self.job("/finish"):
                if self.jobs.finish(job):
                    self.reply(200, self.jobs.view(job))
                else:
                    self.reply(409, {"error": "Chưa có phương án hợp lệ nào để giữ lại."})
            return
        try:
            job = self.jobs.add(json.loads(data))
        except RequestError as exc:
            return self.reply(400, {"error": str(exc)})
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "Nội dung gửi lên không phải JSON hợp lệ."})
        except OverflowError:
            return self.reply(429, {"error": "Máy chủ đang có nhiều lượt chờ. Thử lại sau ít phút."})
        self.reply(201, {"id": job.id})


class Server(ThreadingHTTPServer):
    # The default backlog of 5 refuses connections when a tunnel opens one per file of the page: 502, a page that never loads.
    request_queue_size = 128
    daemon_threads = True


def keep_awake() -> None:
    """Stop Windows from sleeping while the server runs."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)     # CONTINUOUS | SYSTEM_REQUIRED


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m finals_api", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8151)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    jobs = Jobs()
    server = Server(("127.0.0.1", a.port), partial(Handler, jobs=jobs))
    keep_awake()
    print(f"Mở http://127.0.0.1:{a.port}/ban-cat.html", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for job in list(jobs.jobs.values()):
            jobs.cancel(job)
    return 0
