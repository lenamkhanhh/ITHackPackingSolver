"""Round2 research entry; production default remains unchanged."""
import runpy
from pathlib import Path
if __name__=='__main__':
    runpy.run_path(str(Path(__file__).resolve().parent/'e2e_engine/e2e26/round2/solve_next.py'),run_name='__main__')
