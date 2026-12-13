"""Correct only an audit flag; retain original measurements and reject decision."""
import json
import round2_manage as m
import round2_analyze as a
plan=m.read(m.R/'R1_DEV1_PLAN.json')
rows=[json.loads(s) for s in (m.R/'R1_DEV1_ROWS.jsonl').read_text().splitlines()]
summary=m.read(m.R/'R1_DEV1_SUMMARY.json')
summary['results']={name:a.summarize(plan,rows,name) for name in ['cut55','cut65']}
assert not any(v['passed'] for v in summary['results'].values())
summary['audit_correction']='Raw child fallback_reserve_met only covered no-certified-block abort. Corrected gate audits every actual fallback budget. Already rejected; no native rerun, parameter change or reselection.'
m.write(m.R/'R1_DEV1_SUMMARY.json',summary)
path=m.N/'R1.md';text=path.read_text(encoding='utf8').replace("failed=['default_loss_le1']","failed=['fallback35','default_loss_le1']")
note='- Audit correction: lt_dinh_thang_hang_026 has a certified cold block then late fallback9.87/9.84s; old raw flag only covered pre-block aborts. Full35s guarantee NOT met. Original rows preserved; no rerun. Three early aborts are<0.3s,so cutoff55vs65 itself is not distinguished on DEV.\n'
if note not in text:path.write_text(text+note,encoding='utf8')
print('Audit corrected; R1 remains OFF; raw rows unchanged')
