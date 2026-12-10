"""Geometry-directed partial initializations; strict checker and engine unchanged."""
def partial_initial(*args, **kwargs):
    raise NotImplementedError('Subset and geometric selection contracts first')

def solve(*args, **kwargs):
    raise NotImplementedError('Same-run incumbent and warm callback contracts first')
