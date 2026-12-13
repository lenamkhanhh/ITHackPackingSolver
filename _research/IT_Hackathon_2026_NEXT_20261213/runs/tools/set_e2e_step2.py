import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub';P=ROOT/'e2e26'
plan=json.loads((P/'PLAN.json').read_text(encoding='utf8'))
plan.update(methods=['control90','simd3'],step=2,attempt=1,
    method_notes={'control90':'Unmodified sblocks90,max96,shrink0.002',
                  'simd3':'SIMD if AVX2;3 concurrent one-worker blocks,24-40pieces;repeated seeds fill idle lanes;paid8s fallback;bounded grow;grow35/adaptive OFF'},
    block_metric='Exact mm/kit reconstructed from native output; pair same case,k,seed; failed/missing pairs reported explicitly')
(P/'PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
wf=ROOT/'.github/workflows/e2e26.yml';text=wf.read_text(encoding='utf8')
text=text.replace('E2E step1 backwards grow reserve','E2E step2 SIMD parallel blocks')
text=text.replace("--include='*/e2e_grow35.py'", "--include='*/e2e_parallel.py,*/stable_blocks.py,*/e2e_simd_pipeline.py'")
text=text.replace('lib/m_arch/test_e2e_grow35.py', 'lib/m_arch/test_e2e_parallel.py lib/m_arch/test_stable_blocks.py lib/m_arch/test_e2e_simd_pipeline.py e2e26/test_block_metrics.py')
text=text.replace('chmod +x lib/m_warm/bin/rebuilt_irregular', 'chmod +x e2e26/native/sparrow_simd lib/m_warm/bin/rebuilt_irregular')
wf.write_text(text,encoding='utf8')
private=ROOT.parent/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
receipt=dict(run_id=49091068017,url='https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49091068017',
    result='success',upstream_commit='6186a79ecc33ba74a4b559b74eb68910c830e073',rust='1.100.1',features=['simd'],
    rustc_bootstrap=1,rustflags='-C target-cpu=x86-64-v3',executed_on_laptop=False,
    binary_sha256=hashlib.sha256((P/'native/sparrow_simd').read_bytes()).hexdigest())
assert receipt['binary_sha256']=='16c54edcc40440e2ae51e29e393168283f6c50d77c5bde4846abf7b700575df8'
(private/'SIMD_BUILD.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print('Prepared step2, attempt1; fallback8s charged; native SIMD verified without local execution')
