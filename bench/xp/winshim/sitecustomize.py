"""Windows shim so the byte-frozen HYBRID V1 sources run unmodified for local paired benchmarks.

Python imports this module at start-up when its folder is on PYTHONPATH. On Linux it does
nothing. On Windows it supplies the Linux-only calls the frozen code uses:

* os.sched_getaffinity / os.sched_setaffinity through psutil (process affinity mask);
* signal.SIGKILL and os.killpg (kill the whole process tree);
* `taskset -c a,b,c cmd ...` launches: the command runs and gets the requested affinity;
* Sparrow children get their own process group so SIGINT becomes CTRL_BREAK_EVENT, which the
  ctrlc handler inside Sparrow treats like SIGINT on Linux (stop and write the best solution).

Nothing here changes search logic. It only maps operating-system calls.
"""
import os
import signal
import subprocess
import sys

if os.name == "nt":
    import psutil

    def _proc(pid):
        return psutil.Process(pid or os.getpid())

    def sched_getaffinity(pid):
        return set(_proc(pid).cpu_affinity())

    def sched_setaffinity(pid, cpus):
        _proc(pid).cpu_affinity(sorted(int(c) for c in cpus))

    def _kill_tree(pid):
        try:
            parent = psutil.Process(pid)
        except psutil.NoSuchProcess:
            raise ProcessLookupError(pid)
        procs = parent.children(recursive=True) + [parent]
        for p in procs:
            try:
                p.kill()
            except psutil.NoSuchProcess:
                pass
        psutil.wait_procs(procs, timeout=3)

    def killpg(pid, sig):
        _kill_tree(pid)

    os.sched_getaffinity = sched_getaffinity
    os.sched_setaffinity = sched_setaffinity
    os.killpg = killpg
    if not hasattr(signal, "SIGKILL"):
        signal.SIGKILL = 9

    _orig_init = subprocess.Popen.__init__
    _orig_send = subprocess.Popen.send_signal

    def _patched_init(self, args, *a, **kw):
        affinity = None
        group = False
        if not isinstance(args, (str, bytes)):
            argv = [os.fspath(x) if not isinstance(x, (str, bytes)) else x for x in args]
            if len(argv) > 3 and argv[0] == "taskset" and argv[1] == "-c":
                affinity = [int(x) for x in argv[2].split(",") if x != ""]
                argv = argv[3:]
            if argv and argv[0] == "env":
                env = dict(kw.get("env") or os.environ)
                i = 1
                while i < len(argv) and "=" in argv[i] and not argv[i].startswith("-"):
                    k, v = argv[i].split("=", 1)
                    env[k] = v
                    i += 1
                kw["env"] = env
                argv = argv[i:]
            exe = os.path.basename(str(argv[0])).lower() if argv else ""
            if "sparrow" in exe:
                kw["creationflags"] = kw.get("creationflags", 0) | subprocess.CREATE_NEW_PROCESS_GROUP
                group = True
            args = argv
        _orig_init(self, args, *a, **kw)
        self._xp_group = group
        if affinity:
            try:
                psutil.Process(self.pid).cpu_affinity(affinity)
            except psutil.NoSuchProcess:
                pass

    def _patched_send(self, sig):
        if sig == signal.SIGINT:
            if getattr(self, "_xp_group", False) and self.returncode is None:
                try:
                    os.kill(self.pid, signal.CTRL_BREAK_EVENT)
                    return
                except OSError:
                    pass
            return self.terminate()
        if sig == getattr(signal, "SIGKILL", 9):
            return self.kill()
        return _orig_send(self, sig)

    subprocess.Popen.__init__ = _patched_init
    subprocess.Popen.send_signal = _patched_send

    # The frozen code loads the Linux kernel by its file name; redirect to the Windows build.
    _dll = os.environ.get("XP_LIBFAST")
    if _dll:
        import ctypes

        _orig_cdll_init = ctypes.CDLL.__init__

        def _cdll_init(self, name, *a, **kw):
            if isinstance(name, str) and name.replace("\\", "/").endswith("/libfast.so"):
                name = _dll
            _orig_cdll_init(self, name, *a, **kw)

        ctypes.CDLL.__init__ = _cdll_init

    # Pin to the benchmark slot unless a parent already narrowed this process further.
    _slot = os.environ.get("XP_AFFINITY")
    if _slot:
        want = {int(x) for x in _slot.split(",") if x != ""}
        try:
            cur = set(psutil.Process().cpu_affinity())
            if not cur <= want:
                psutil.Process().cpu_affinity(sorted(want))
        except Exception:
            pass
    os.environ.setdefault("XP_WINSHIM", "1")
