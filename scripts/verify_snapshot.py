"""Verify every copied byte, frozen code and optionally rejudge archived full120 runs."""
import argparse
import json
from pathlib import Path
import sys
from snapshot import ROOT,LATEST,CHECKER,relocate,sha,verify_frozen

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rejudge',action='store_true');p.add_argument('--report');args=p.parse_args()
    manifest=json.loads((ROOT/'SNAPSHOT_SOURCE_MANIFEST.json').read_text())
    for name,record in manifest['files'].items():
        path=ROOT/name
        assert path.stat().st_size==record['bytes'] and sha(path)==record['sha256'],name
    verify_frozen();rejudged=0
    if args.rejudge:
        from checker import check_files,parse_instance,load_json_text
        from benchmark_fair import scored_verdict
        for phase in ['development','main','stability','confirmation']:
            folder=LATEST/'artifacts'/phase;plan=json.loads((folder/'plan.json').read_text())
            rows=json.loads((folder/'results.json').read_text());completion=json.loads((folder/'COMPLETED.json').read_text())
            assert sha(folder/'results.json')==completion['results_sha256'] and sha(folder/'plan.json')==completion['plan_sha256']
            cases={c['id']:c for c in plan['cases']}
            for row in rows:
                instance_path=relocate(cases[row['case_id']]['path'])
                artifact=relocate(row['artifact_dir']) if row.get('artifact_dir') else folder/row['case_id']/row['method']
                output=artifact/'output.json';assert sha(output)==row['output_sha256']
                assert sha(instance_path)==row['input_sha256']
                verdict=check_files(instance_path,output)
                instance=parse_instance(load_json_text(instance_path.read_text()))
                score=scored_verdict(instance,verdict,{'status':row['execution_status']})
                assert all(row[k]==value for k,value in score.items())
                if row['accepted']:assert row['wall_seconds']<=120
                rejudged+=1
            print(f'{phase}: {len(rows)} archived outputs verified',flush=True)
        assert rejudged==116
    result=dict(status='PASS',copied_files=len(manifest['files']),copied_bytes=manifest['total_bytes'],
                source_folders=manifest['folders'],rejudged_full120_runs=rejudged,
                checker_sha256=sha(CHECKER/'checker.py'),frozen_sources_unchanged=True,
                relocation='Historical files preserved byte-for-byte; absolute paths mapped only while reading')
    if args.report:
        dest=Path(args.report);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
