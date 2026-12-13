import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub';P=ROOT/'e2e26'
plan=json.loads((P/'PLAN.json').read_text());plan.update(step=3,attempt=2,methods=['control90','tuned_serial'],
    method_notes={'control90':'Unmodified original sblocks90,max96',
        'tuned_serial':'Same original serial k schedule/time allocation;confirmed6parameter setting;deadline fixes;paid remaining-budget fallback only on failure/empty/unsafe output'})
(P/'PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
wf=ROOT/'.github/workflows/e2e26.yml';text=wf.read_text(encoding='utf8')
text=text.replace('E2E step2 SIMD parallel blocks','E2E step3 confirmed parameter pipeline')
index=text.index('  paired:');qualification=text[:index];rest=text[index:]
coverage="--include='*/e2e_tuned_pipeline.py,*/stable_blocks.py,*/e2e_pairs.py'"
tests='lib/m_arch/test_e2e_tuned_pipeline.py lib/m_arch/test_stable_blocks.py lib/m_arch/test_e2e_native_options.py lib/m_arch/test_e2e_pairs.py e2e26/test_block_metrics.py e2e26/test_partition_analysis.py'
qualification=re.sub(r'python -m coverage run[^\n]*',f'python -m coverage run {coverage} -m pytest {tests} -q',qualification)
rest='\n'.join(line for line in rest.split('\n') if not line.strip().startswith('python -m coverage'))
wf.write_text(qualification+rest,encoding='utf8')
print('Prepared final DEV40 attempt for step3, before one-time VAL49')
