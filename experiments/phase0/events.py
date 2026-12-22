"""One append-only event writer per process. Paths must be distinct across processes."""
import json
import os
import time
import math
import threading
from pathlib import Path

class Events:
    def __init__(self, path):
        self.started=time.monotonic()
        self.path=Path(path)
        self.file=self.path.open("x",encoding="utf8",buffering=1)
        self.sequence=0
        self.lock=threading.Lock()
    def emit(self, stage, event, **data):
        with self.lock:
            row=dict(stage=stage,event=event,elapsed_s=time.monotonic()-self.started,
                     pid=os.getpid(),sequence=self.sequence,**data)
            self.file.write(json.dumps(row,allow_nan=False)+"\n")
            self.file.flush()
            self.sequence+=1
    def close(self):
        self.file.close()
