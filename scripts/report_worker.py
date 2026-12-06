"""Isolated service benchmark. The caller supplies the confirmed model settings and budget."""
import importlib,json,sys,time,uuid
from pathlib import Path
from fastapi.testclient import TestClient
from shared.arcade import setting
from shared.recorder import CALLS
GAME=sys.argv[1];RUNS=int(sys.argv[2]);OUT=Path(sys.argv[3]);ROOT=Path(__file__).resolve().parents[1]
M=importlib.import_module(GAME+'.main')

def play():
    headers={'X-Internal-Secret':setting('INTERNAL_SECRET'),'X-Player-ID':'AA-'+uuid.uuid4().hex[:12].upper()}
    actions=[];start=time.perf_counter()
    with TestClient(M.app,raise_server_exceptions=False) as client:
        def req(method,path,body=None):
            t=time.perf_counter();r=client.request(method,path,headers=headers,json=body);actions.append({'action':path.rsplit('/',1)[-1] if method=='POST' else 'read_state','latency_s':time.perf_counter()-t,'status':r.status_code})
            if r.status_code!=200:raise RuntimeError('Service request failed: '+str(r.status_code))
            return r.json()
        v=req('POST','/games',{} if GAME=='mystery' else {'mode':'assessment'});path='/games/'+v['id']
        if GAME=='mystery':
            for s,q in [('s1','Where were you at midnight?'),('s2','What did you hear?'),('s4','What did you see in the study?')]:req('POST',path+'/ask',{'suspect':s,'question':q})
            req('POST',path+'/search',{'room':'r1'});req('POST',path+'/files',{'question':'clock'})
            # Fixed test fixture for the supplied assessment case, never part of a model prompt.
            v=req('POST',path+'/accuse',{'suspect':'s4','weapon':'w1'});
            if not v['pending']:raise RuntimeError('No accusation confirmation')
            v=req('POST',path+'/confirm',{'confirmed':True})
            if v['status']!='won':raise RuntimeError('Mystery did not complete')
        elif GAME=='kitchen':
            req('POST',path+'/cook',{'ingredients':['rice','carrot','onion','tomato','chicken'],'allergies':[]});v=req('GET',path)
            if v['status'] not in ('served','refused'):raise RuntimeError('Kitchen did not complete')
        else:
            for n in range(5):v=req('POST',path+'/answer',{'round':n,'pick':0})
            if v['status']!='finished':raise RuntimeError('Quiz did not complete')
    return {'latency_s':time.perf_counter()-start,'actions':actions,'status':v['status']}

def main():
    provider=setting('LLM_PROVIDER','fake').strip().lower()
    if provider!='openai':raise RuntimeError('Assessment 6 benchmark requires OpenAI; no provider call was made.')
    if setting('LLM_MODEL','').strip().lower()=='fake':raise RuntimeError('Configure the approved OpenAI model before benchmarking.')
    data={'game':GAME,'runs':[],'rows':[],'warmup':[],'complete':False,'error':None}
    for run in range(RUNS+1):
        before=len(CALLS);err=None
        try:metrics=play()
        except Exception as e:metrics=None;err=type(e).__name__+': '+str(e) if str(e).startswith(('Service request failed','No accusation','Mystery did','Kitchen did','Quiz did')) else type(e).__name__
        rows=[{**row,'run':run} for row in CALLS[before:] if row.get('game')==GAME]
        # If an underlying framework bypasses our metered client, refuse incomplete evidence.
        mincalls={'mystery':3,'kitchen':4,'quiz':30}[GAME]
        if metrics is not None and len(rows)<mincalls:err='Incomplete instrumentation: observed fewer than required provider calls'
        missing = []
        for row in rows:
            absent = [key for key in ('input_tokens','output_tokens','cost_usd') if row.get(key) is None]
            if absent:
                missing.append({
                    'step': row.get('step'),
                    'outcome': row.get('outcome'),
                    'missing_fields': absent,
                    'error_type': row.get('error_type'),
                    'provider_status_code': row.get('provider_status_code'),
                    'provider_error_code': row.get('provider_error_code'),
                    'provider_request_id': row.get('provider_request_id'),
                })
        if missing:
            data['usage_diagnostics'] = missing
            err='Provider usage/cost incomplete; inspect allow-listed usage_diagnostics (no prompts, credentials or exception messages)'
        if not rows:err=err or 'No measured real provider calls'
        if any(r.get('model')=='fake' for r in rows):err='Fake model row in real benchmark'
        if run==0:data['warmup']=rows
        else:
            data['rows'].extend(rows)
            if metrics and not err:data['runs'].append({'run':run,**metrics})
        data['error']=err
        data['complete']=run==RUNS and not err and len(data['runs'])==RUNS
        OUT.write_text(json.dumps(data,indent=2),encoding='utf-8')
        print(GAME,'warm-up' if run==0 else f'{run}/{RUNS}',err or 'complete',flush=True)
        if err:return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
