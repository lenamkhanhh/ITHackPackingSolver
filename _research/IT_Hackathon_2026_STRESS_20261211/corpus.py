"""Independent synthetic stress corpus and pre-benchmark witness review."""
def build_suite(destination):
    raise NotImplementedError('Constructed witnesses before benchmarking')
def review_suite(root):
    raise NotImplementedError('Review valid and invalid outputs before freezing')
def review_witness(data,output,transforms):
    raise NotImplementedError('Independent transform and all-pairs distance review')
