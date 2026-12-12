"""Operational collector overlay; pinned timed solver/archive stay unchanged."""
import orchestrate as o

SafeWorker=o.Worker

if __name__=='__main__':
    o.Worker=SafeWorker
    o.main()
