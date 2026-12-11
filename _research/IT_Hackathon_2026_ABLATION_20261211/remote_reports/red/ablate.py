"""Matched initialization ablation; frozen native controller remains upstream."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_GEOM_20261210'))
import destroy
warm=destroy.warm
METHODS=('cold','warm','random','geometry')

def solve(data,mode,budget=120,seed=42,workdir=None):
    raise NotImplementedError('Matched initialization ablation not implemented')

def main():
    raise NotImplementedError('Ablation CLI not implemented')

if __name__=='__main__':main()
