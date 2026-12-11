"""Paired six-shard ablation harness, hard120 and unchanged checker."""
import ablate
import pilot as h

def gate():
    raise NotImplementedError('Source gate not implemented')

def freeze():
    raise NotImplementedError('Freeze not implemented')

def make_schedule(plan,shard,shards):
    raise NotImplementedError('Paired schedule not implemented')

def main(argv=None):
    raise NotImplementedError('Paired driver not implemented')

if __name__=='__main__':main()
