"""Offline algorithm-selection screening, never a fresh solver benchmark."""

def labels(*args, **kwargs):
    raise NotImplementedError('Validate complete paired case/seed blocks first')

def choose(*args, **kwargs):
    raise NotImplementedError('Tie and conservative fallback policy first')

def features(*args, **kwargs):
    raise NotImplementedError('Input-only, order-independent geometry first')
