"""Regenerate the algorithm evidence from immutable project files. No full solver, no internet."""
from pathlib import Path
import subprocess,sys,os
keys=("bands","cover","slices","compact","critical","repair","margins","trades","blind","orbits","evidence","latest","check_orders","verify")
if __name__=="__main__":
    if not __debug__: raise RuntimeError("validation requires assertions")
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1",PYTHONIOENCODING="utf-8")
    for name in keys:
        print("---- "+name,flush=True)
        subprocess.run([sys.executable,"-B",name+".py"],cwd=Path(__file__).resolve().parent,env=env,check=True)
