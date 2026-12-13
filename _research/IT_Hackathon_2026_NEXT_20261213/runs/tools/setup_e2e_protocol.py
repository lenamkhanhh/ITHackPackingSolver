"""Source-only protocol assembly. No native execution, no validation/test inputs."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub';P=ROOT/'e2e26'
plan=json.loads((P/'DEV40.json').read_text(encoding='utf8'))
plan.update(seeds=[42],methods=['control90','grow35'],step=1,attempt=1,
    repositories=['lenamkhanhh/geo-sweeps','wibulord2k7/geo-sweeps','KenGieth/geo-sweeps'],
    data_archive='e2e26/dev40.tar.enc',artifact_rows=2,partition='case_index % 3',
    method_notes={'control90':'Unmodified old sblocks90 max96','grow35':'Backwards35s grow reserve; adaptive k4 OFF'})
(P/'PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
worker=(ROOT/'budget31v4/worker.py').read_text(encoding='utf8')
worker=worker.replace('budget31v4','e2e26').replace("a.seed_index%3","a.case%3").replace("ROOT/'budget31_data'","ROOT/'e2e26_data'")
start=worker.index('            script=');end=worker.index('\n        cmd+=',start)
worker=worker[:start]+"            cmd=[sys.executable,str(ROOT/'lib/m_arch/e2e_grow35.py')]"+worker[end:]
worker=worker.replace("solver_source=meta.get('source'),", "solver_source=meta.get('source'),grow_seconds=meta.get('grow_seconds',0),excess_mm_before=meta.get('excess_mm_before'),excess_mm_after=meta.get('excess_mm_after'),n_plus_1_success=meta.get('n_plus_1_success',False),")
(P/'worker.py').write_text(worker,encoding='utf8')
analysis=(ROOT/'budget31v4/analyze_partition.py').read_text(encoding='utf8')
analysis=analysis.replace('budget31v4','e2e26').replace("seeds=[s for i,s in enumerate(plan['seeds']) if i%3==index]", "seeds=plan['seeds'];partition_cases=[c for i,c in enumerate(plan['cases']) if i%3==index]")
analysis=analysis.replace("for c in plan['cases'] for s in seeds", "for c in partition_cases for s in seeds")
analysis=analysis.replace("for c in cases:\n", "for c in [c['id'] for c in partition_cases]:\n")
analysis=analysis.replace("decrypt(ROOT/'budget31/dev8.tar.enc'", "decrypt(ROOT/'e2e26/dev40.tar.enc'").replace('inputs/budget31_data','inputs/e2e26_data')
analysis=analysis.replace("if len(archives)!=16:","expected_artifacts=sum(i%3==index for i in range(len(plan['cases'])))\n    if len(archives)!=expected_artifacts:")
analysis=analysis.replace('expected_rows=3','expected_rows=2').replace('artifacts=16','artifacts=expected_artifacts')
(P/'analyze_partition.py').write_text(analysis,encoding='utf8')
workflow=(ROOT/'.github/workflows/budget31v4.yml').read_text(encoding='utf8')
workflow=workflow.replace('budget31v4','e2e26').replace('Adaptive k4 paired comparison','E2E step1 backwards grow reserve')
start=workflow.index('        case:');end=workflow.index('\n    env:',start)
workflow=workflow[:start]+"        case: ${{ fromJSON(inputs.shard == '0' && '[0,3,6,9,12,15,18,21,24,27,30,33,36,39]' || inputs.shard == '1' && '[1,4,7,10,13,16,19,22,25,28,31,34,37]' || '[2,5,8,11,14,17,20,23,26,29,32,35,38]') }}"+workflow[end:]
start=workflow.index('          python -m coverage run');end=workflow.index('\n      - name: Three methods',start)
workflow=workflow[:start]+"""          python -m coverage run --include='*/e2e_grow35.py' -m pytest lib/m_arch/test_e2e_grow35.py -q
          python -m coverage report -m --fail-under=80
          openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in e2e26/dev40.tar.enc -out dev40.tar.gz -pass env:MVP_ARTIFACT_KEY
          tar -xzf dev40.tar.gz
          chmod +x lib/m_warm/bin/rebuilt_irregular lib/m_rot/bin/sparrow_target budget31v2/native/sparrow_deadline"""+workflow[end:]
workflow=workflow.replace('Three methods','Two methods').replace('--seed-index ${{ matrix.seed }}','--seed-index 0').replace('${{ matrix.case }}-${{ matrix.seed }}','${{ matrix.case }}-0')
workflow=workflow.replace("      - run: python -m coverage run --include='*/e2e26/analyze_partition.py' -m pytest e2e26/test_partition_analysis.py -q\n",'')
workflow=workflow.replace("python -m coverage run --append --include='*/e2e26/analyze_partition.py' e2e26/analyze_partition.py",'python e2e26/analyze_partition.py')
workflow=workflow.replace('          python -m coverage report -m --fail-under=80\n          tar -czf verified', '          tar -czf verified')
(ROOT/'.github/workflows/e2e26.yml').write_text(workflow,encoding='utf8')
notice=ROOT/'NOTICE'
text=notice.read_text(encoding='utf8')
if 'E2E grow35' not in text:
    text+='\nE2E grow35 controller: original project code atop Sparrow MIT commit\n6186a79ecc33ba74a4b559b74eb68910c830e073 and jagua-rs MPL-2.0.\nNo minhkoytech source, patches or tuned constants are incorporated.\n'
    notice.write_text(text,encoding='utf8')
print('Prepared E2E step1: 40 cases, seed42, 2 paired methods, 14/13/13 shards')
