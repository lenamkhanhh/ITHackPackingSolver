"""Paired budget-tier pilot; original hard-deadline harness and judge reused."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def tier_spec(*args,**kwargs):
    raise NotImplementedError('Budget and pairing contracts first')
def schedule(*args,**kwargs):
    raise NotImplementedError('Keep complete case/seed blocks on one worker')
def execute(*args,**kwargs):
    raise NotImplementedError('Score external deadline before salvaging any geometry')
