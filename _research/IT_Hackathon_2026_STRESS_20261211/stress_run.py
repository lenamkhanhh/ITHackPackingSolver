"""Frozen 120s paired current/geometry stress benchmark."""
def make_schedule(cases,shard,shards):
    raise NotImplementedError('Keep full case blocks on one worker')
def check_gate(root):
    raise NotImplementedError('Reject stale or unreviewed corpus')
