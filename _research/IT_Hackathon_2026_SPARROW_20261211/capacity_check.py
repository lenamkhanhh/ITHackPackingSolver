"""Read-only owner-guarded, paginated kernel inventory; never log credentials."""
import argparse
from datetime import datetime,timezone
import importlib.util
import json
import re
from pathlib import Path

STAGE='start'

def main():
    global STAGE
    p=argparse.ArgumentParser();p.add_argument('--account',required=True);args=p.parse_args()
    entry=Path.home()/'.codex/tools/kaggle-shell/launch.py'
    spec=importlib.util.spec_from_file_location('kaggle_owner_guard',entry)
    guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
    STAGE='owner_guard';owner=guard.prepare(args.account);guard.install_token_only_guard(owner)
    from kaggle.api.kaggle_api_extended import KaggleApi
    STAGE='sdk_authenticate';api=KaggleApi();api.authenticate()
    token=None;seen=set();kernels=[];pages=0
    while True:
        STAGE='list_kernels';response=api.kernels_list_with_response(page=None if token else pages+1,page_size=100,mine=True,page_token=token)
        pages+=1
        for item in response.kernels:
            if item is None or not item.ref or item.ref in seen:continue
            seen.add(item.ref)
            STAGE='kernel_status'
            try:
                status=api.kernels_status(item.ref)
                state=getattr(status,'status',None)
                if hasattr(state,'name'):state=state.name
            except Exception as exc:
                state='UNKNOWN_'+type(exc).__name__
            kernels.append(dict(ref=item.ref,private=getattr(item,'_is_private',None),version=getattr(item,'_current_version_number',None),
                                gpu=item.enable_gpu,status=str(state)))
        next_token=getattr(response,'next_page_token','')
        if not next_token and len(response.kernels)<100:break
        if not next_token and not any(item and item.ref and item.ref not in seen for item in response.kernels):
            # Some installed endpoints omit page tokens: explicitly probe the
            # next numbered page and stop only if it has no new refs.
            probe=api.kernels_list_with_response(page=pages+1,page_size=100,mine=True)
            fresh=[item for item in probe.kernels if item and item.ref and item.ref not in seen]
            if not fresh:break
            token=None;continue
        if next_token==token:raise RuntimeError('Repeated page token; capacity inventory incomplete')
        token=next_token
    from kagglesdk.kernels.types.kernels_api_service import ApiGetKernelRequest
    live_metadata=[]
    for slug in ['codex-live-worker','codex-live-worker-2']:
        request=ApiGetKernelRequest();request.user_name=owner;request.kernel_slug=slug
        try:
            with api.build_kaggle_client() as client:response=client.kernels.kernels_api_client.get_kernel(request)
        except Exception as exc:
            live_metadata.append(dict(ref=owner+'/'+slug,metadata_error=type(exc).__name__,http_status=getattr(getattr(exc,'response',None),'status_code',None)))
            continue
        meta=response.metadata
        live_metadata.append(dict(ref=owner+'/'+slug,private=getattr(meta,'_is_private',None),version=getattr(meta,'_current_version_number',None),
                                  gpu=getattr(meta,'_enable_gpu',None)))
    result=dict(account=args.account,owner_verified=owner,checked_at_utc=datetime.now(timezone.utc).isoformat(),worker_metadata=live_metadata,
                pages=pages,kernels=kernels,active_or_queued=[k for k in kernels if any(x in k['status'].upper() for x in ['RUNNING','QUEUED','PENDING'])],
                unresolved=[k for k in kernels if k['status'].startswith('UNKNOWN')])
    folder=Path(__file__).resolve().parent/'remote_reports/capacity';folder.mkdir(parents=True,exist_ok=True)
    (folder/(args.account+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(dict(account=args.account,owner_verified=owner,pages=pages,total_kernels=len(kernels),active_or_queued=result['active_or_queued'],unresolved_count=len(result['unresolved']),worker_metadata=live_metadata)))

if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps(dict(status='ERROR',stage=STAGE,error_type=type(exc).__name__,http_status=getattr(getattr(exc,'response',None),'status_code',None))))
        raise SystemExit(1)
