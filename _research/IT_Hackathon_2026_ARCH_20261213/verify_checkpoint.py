"""Verify the partial sealed checkpoint by bytes/metadata only; no solver or geometry run."""
import json
from pathlib import Path
import bench
from orchestrate import ORCH,verify_block

ROOT=Path(__file__).resolve().parent
blocks=[json.loads(line) for line in (ROOT/'results/MAIN_PARTIAL_BLOCKS.jsonl').read_text().splitlines()]
specs={job['job_id']:job for job in bench.jobs('main')}
seen=set()
gaps={'reference120':1.,'reference105':1.,'gap1005':1.005,'gap101':1.01,'gap102':1.02}
runs=0
for block in blocks:
    jid=block['job_id']
    assert jid not in seen
    seen.add(jid)
    spec=specs[jid]
    assert all(block[key]==spec[key] for key in ['case_id','phase','seed','repeat','profiles'])
    folder=ORCH/'collected'/block['worker']/block['chunk']/'x/qout'/block['chunk']/jid
    original=json.loads((folder/'row.json').read_text())
    verify_block(folder,original)
    assert original['rows']==block['rows']
    manifest=json.loads((folder/'block_manifest.json').read_text())
    actual={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    assert actual==set(manifest)|{'block_manifest.json','row.json'}
    for row in block['rows']:
        target=folder/row['method']
        assert json.loads((target/'row.json').read_text())==row
        execution=json.loads((target/'execution.json').read_text())
        metadata=json.loads((target/'output.metrics.json').read_text())
        assert execution['budget_seconds']==120 and execution['effective_affinity']==[0,1,2]
        assert metadata['engine_budget_seconds']==(120 if row['method']=='reference120' else 100)
        assert metadata['gap_mm']==1 and all(g==gaps[row['method']] for g in metadata['native_spacing_trace'])
        assert row['accepted'] and bench.sha(target/'output.json')==row['output_sha256']
        runs+=1
remaining=json.loads((ROOT/'results/REMAINING_CASE_BLOCKS.json').read_text())
assert seen|{job['job_id'] for job in remaining}==set(specs)
assert not seen&{job['job_id'] for job in remaining}
assert bench.sha(ROOT/'repro/step0_r2.tar.gz')==json.loads((ROOT/'BUNDLE_PIN.json').read_text())['sha256']
receipts=json.loads((ROOT/'results/KAGGLE_PAUSE_RECEIPTS.json').read_text())
assert len(receipts['receipts'])==6 and all(r['result']['session_cancelled'] for r in receipts['receipts'])
report=dict(verified_sealed_case_blocks=len(blocks),verified_matched_runs=runs,remaining_case_blocks=len(remaining),
            full_manifests_and_parent_child_rows_verified=True,actual_budgets_affinity_and_native_spacing_verified=True,
            runtime_archive_pin_verified=True,six_cancellation_receipts_verified=True,
            source_sha256=bench.sha(Path(__file__)),full_cohort_complete=False)
bench.write(ROOT/'results/CHECKPOINT_VERIFICATION.json',report)
print(json.dumps(report))
