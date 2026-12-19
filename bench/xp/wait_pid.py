"""Block until the given process ids have exited: python bench/xp/wait_pid.py PID [PID...]"""
import sys
import time

import psutil

while any(psutil.pid_exists(int(p)) for p in sys.argv[1:]):
    time.sleep(20)
