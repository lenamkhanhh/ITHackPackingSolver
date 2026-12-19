"""Check that Sparrow on Windows stops on the shimmed SIGINT and still writes its final solution."""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "winshim"))
import sitecustomize  # noqa: E402,F401  (explicit import: this test runs without PYTHONPATH)

exe = Path(sys.argv[1])
inp = Path(sys.argv[2])
with tempfile.TemporaryDirectory() as tmp:
    shutil.copy(inp, Path(tmp) / "input.json")
    t0 = time.perf_counter()
    with open(Path(tmp) / "log.txt", "w") as log:
        p = subprocess.Popen([str(exe), "-i", "input.json", "-e", "30", "-c", "10", "-s", "1", "--workers", "1"],
                             cwd=tmp, stdout=log, stderr=subprocess.STDOUT)
        time.sleep(4)
        p.send_signal(signal.SIGINT)
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            print("did not stop on CTRL_BREAK")
    out = list((Path(tmp) / "output").glob("final_*.json")) if (Path(tmp) / "output").exists() else []
    print("rc", p.returncode, "stopped_after", round(time.perf_counter() - t0, 2), "final", [o.name for o in out])
    print((Path(tmp) / "log.txt").read_text()[-600:])
