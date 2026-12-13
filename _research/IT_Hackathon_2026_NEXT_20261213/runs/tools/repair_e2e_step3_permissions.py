"""Classify the unexecuted candidate epoch; no parameter/seed/data change."""
import hashlib,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P/'benchpub'
R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
rows=[json.loads(s) for s in (R/'STEP3_DEV2_ROWS.jsonl').read_text().splitlines()]
trial=[r for r in rows if r['method']=='tuned_serial'];assert len(trial)==40
assert all('Permission denied:' in r['solver_error'] and not r['log']['block_attempts'] for r in trial)
summary=json.loads((R/'STEP3_DEV2_SUMMARY.json').read_text())
summary.update(valid_experiment=False,invalid_reason='All40candidate executions failed to start native due to permission; scores are the paid default fallback, not the tuned candidate')
(R/'STEP3_DEV2_SUMMARY.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
original=json.loads(subprocess.check_output(['git','show','82f920c:e2e26/SOURCES.json'],cwd=ROOT))
engine_paths=['lib/m_arch/e2e_tuned_pipeline.py','lib/m_arch/sblocks.py','lib/m_arch/stable_blocks.py',
 'lib/m_arch/budget31_fixes.py','e2e26/tuned-native/sparrow_tuned_plain','e2e26/tune_configs/selected.json','lib/m_check/checker.py']
proof={}
for name in engine_paths:
    current=hashlib.sha256(subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT)).hexdigest()
    assert current==original[name],name
    proof[name]=current
plan=json.loads((ROOT/'e2e26/PLAN.json').read_text());assert plan['step']==3 and plan['attempt']==2
plan['infrastructure_revision']=1
(ROOT/'e2e26/PLAN.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
ledger=json.loads((R/'E2E_STATE.json').read_text());assert ledger['dev_attempts']['3']==2
assert ledger.get('step3_infrastructure_replays',0)==0,'Repair already registered; resume its existing dispatch'
ledger['step3_infrastructure_replays']=1
(R/'E2E_STATE.json').write_text(json.dumps(ledger,indent=2),encoding='utf8')
(R/'STEP3_DEV2_PACKAGING_REPAIR.json').write_text(json.dumps(dict(original_tag='STEP3_DEV2',replay_tag='STEP3_DEV2_REPAIR1',
    reason='Missing executable permission; no intended native candidate ran',fixed='Executable mode, per-job chmod, global CLIhelp smoke',
    unchanged_engine_hashes=proof,unchanged_seed=42,unchanged_data=True,dev_revision_still=2),indent=2),encoding='utf8')
print('Preserved invalid epoch; repair1 replays identical intended candidate without consuming a third tuning revision')
