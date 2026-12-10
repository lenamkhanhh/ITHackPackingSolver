"""Execute the exact frozen GEOM solver; no witness or stress labels passed in."""
from pathlib import Path
import runpy

if __name__=='__main__':
    runpy.run_path(str(Path(__file__).resolve().parent.parent/'IT_Hackathon_2026_PS_GEOM_20261210/destroy.py'),run_name='__main__')
