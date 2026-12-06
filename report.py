"""Actual provider benchmark; writes grader files only on a complete 20-game run per game."""
import argparse,csv,datetime,json,math,os,shutil,statistics,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).absolute().parent
FIELDS='game,run,step,started_at,ended_at,latency_s,input_tokens,output_tokens,cost_usd,outcome,retries,model'.split(',')
GAMES=['mystery','kitchen','quiz']

def env_values():
    env=os.environ.copy()
    if (ROOT/'.env').exists():
        for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
            if not line.strip() or line.lstrip().startswith('#') or '=' not in line:continue
            k,v=line.split('=',1);env.setdefault(k.strip(),v.strip().strip('"\''))
    return env

def percentile(values,q):
    s=sorted(values);pos=(len(s)-1)*q;lo=int(pos);hi=min(lo+1,len(s)-1);return s[lo]+(s[hi]-s[lo])*(pos-lo)

def stats(d):
    rows=d['rows'];runs=d['runs'];by=[[r for r in rows if r['run']==g['run']] for g in runs];calls=[len(x) for x in by];lat=[r['latency_s'] for r in rows];cost=[sum(r['cost_usd'] for r in x) for x in by];game_lat=[g['latency_s'] for g in runs];act=[a['latency_s'] for g in runs for a in g['actions']]
    avg=statistics.mean
    expected={'mystery':'won','kitchen':'served','quiz':'finished'}[d['game']]
    success_rate=sum(g.get('status')==expected for g in runs)/len(runs)
    return {'runs':len(runs),'success_rate':success_rate,'calls_avg':avg(calls),'calls_max':max(calls),'latency_call_avg':avg(lat),'latency_call_p50':percentile(lat,.5),'latency_call_p95':percentile(lat,.95),'latency_game_avg':avg(game_lat),'latency_game_p95':percentile(game_lat,.95),'latency_action_p50':percentile(act,.5),'latency_action_p95':percentile(act,.95),'tokens_in_avg':avg([sum(r['input_tokens'] for r in x) for x in by]),'tokens_out_avg':avg([sum(r['output_tokens'] for r in x) for x in by]),'cost_game_avg':avg(cost),'cost_game_max':max(cost),'error_rate':sum(r['outcome']!='ok' for r in rows)/len(rows),'retry_rate':sum(r['retries']>0 for r in rows)/len(rows)}

def emit(all_data,env,date,cap):
    root=ROOT/'reports';root.mkdir(exist_ok=True);summ={g:stats(d) for g,d in all_data.items()};rows=[r for g in GAMES for r in all_data[g]['rows']];prices=[float(env[k]) for k in ['PRICE_INPUT_PER_M','PRICE_OUTPUT_PER_M']];models=sorted(set(r['model'] for r in rows));model=models[0] if len(models)==1 else ', '.join(models)
    summary={'price_input_per_m':prices[0],'price_output_per_m':prices[1],'model':model,'date':date,'games':summ}
    # Include the game keys at top level as well for simple consumers of the brief's shape.
    summary.update(summ)
    with (root/f'cost_report_{date}.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,FIELDS,extrasaction='ignore');w.writeheader();w.writerows(rows)
    (root/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    md=['# AI Arcade — measured real-model benchmark','',f'Date: {date}. Model: {model}. Input/output price per million: ${prices[0]:g} / ${prices[1]:g}.','', '20 completed runs per game; one warm-up per game omitted from the CSV. Provider-reported usage only. Latency is measured at the game-service TestClient boundary (not browser rendering or network overhead). The kitchen action includes waiting for the background task in the test client. Percentiles use linear interpolation.','']
    for g,s in summ.items():
        md.extend(['## '+g,'','| Metric | Measured |','|---|---:|']+[f'| {k} | {v:.6g} |' for k,v in s.items()]+[f'| Estimated cost per 100 games | ${100*s["cost_game_avg"]:.6f} |',f'| Estimated cost per 1,000 games | ${1000*s["cost_game_avg"]:.6f} |',''])
    step={}
    for r in rows:step[r['game']+'/'+r['step']]=step.get(r['game']+'/'+r['step'],0)+r['cost_usd']
    mean=statistics.mean(s['cost_game_avg'] for s in summ.values());total=sum(r['cost_usd'] for r in rows);warm=sum(r['cost_usd'] for d in all_data.values() for r in d['warmup'])
    md.extend(['## Whole arcade','',f'Counted calls: {len(rows)}. Counted cost: ${total:.6f}. Warm-up cost: ${warm:.6f}.',f'Equal game mix: ${mean:.6f} per game, ${mean*100:.6f} per 100 games and ${mean*1000:.6f} per 1,000 games.',f'Most expensive step in aggregate: {max(step,key=step.get)}.',f'Application-side budget: ${cap:g}. This is not a provider-enforced hard spending cap.','', '## Optimization comparison','', 'A controlled output-cap comparison is available through scripts/benchmark_compare.py. Do not claim an optimization improvement until both baseline and optimized reports have completed.'])
    (root/f'cost_report_{date}.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    print('Saved final CSV, Markdown and summary.json')

def main():
    p=argparse.ArgumentParser();p.add_argument('--runs',type=int,default=20);p.add_argument('--yes',action='store_true');p.add_argument('--max-usd',type=float);p.add_argument('--max-calls',type=int,default=2000);p.add_argument('--game',choices=GAMES);p.add_argument('--allow-zero-pricing',action='store_true');p.add_argument('--max-output-tokens',type=int);a=p.parse_args();env=env_values()
    if not 1<=a.runs<=20 or a.max_calls<=0:p.error('Use 1–20 runs and a positive call cap')
    provider=env.get('LLM_PROVIDER','fake').strip().lower()
    if provider!='openai':p.error('Assessment 6 benchmark provider is OpenAI. Set LLM_PROVIDER=openai; no provider calls have been made.')
    if not env.get('LLM_MODEL') or env.get('LLM_MODEL','').strip().lower()=='fake':p.error('Configure the approved OpenAI model in .env before benchmarking')
    try:ip=float(env.get('PRICE_INPUT_PER_M',''));op=float(env.get('PRICE_OUTPUT_PER_M',''));cap=a.max_usd if a.max_usd is not None else float(env.get('BENCHMARK_MAX_USD',''))
    except ValueError:p.error('Set confirmed PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M and BENCHMARK_MAX_USD or --max-usd')
    if not all(math.isfinite(x) for x in [ip,op,cap]) or ip<0 or op<0 or cap<=0:p.error('Invalid prices or budget')
    if cap>1.00:p.error('Assessment-approved benchmark cap is limited to 1.00 USD per run; split comparison runs to stay within the approved aggregate ceiling.')
    if not (ip or op) and not a.allow_zero_pricing:p.error('Both prices are zero. Confirm actual provider pricing; use --allow-zero-pricing only if explicitly confirmed free.')
    if a.max_output_tokens is not None and not 128<=a.max_output_tokens<=1024:p.error('Output limit must be 128–1024')
    chosen=[a.game] if a.game else GAMES;minimum=sum({'mystery':3,'kitchen':4,'quiz':30}[g] for g in chosen)*(a.runs+1)
    print(f'REAL MODEL BENCHMARK: {env["LLM_MODEL"]}; {a.runs} counted runs + 1 warm-up per selected game.')
    print(f'Expected minimum approximately {minimum} model calls; additional agent/conversion calls can occur. Application budget ${cap:g}; call cap {a.max_calls}. Confirm SHRDC quota and provider-side limits.')
    if not a.yes and input('Continue? (y/n) ').strip().lower()!='y':return 1
    env.update(PRICE_INPUT_PER_M=str(ip),PRICE_OUTPUT_PER_M=str(op),OTEL_SDK_DISABLED='true',CREWAI_DISABLE_TELEMETRY='true',ANONYMIZED_TELEMETRY='False',INTERNAL_SECRET='isolated-benchmark-only-not-production',PYTHONDONTWRITEBYTECODE='1',ARCADE_BENCHMARK_RESERVE_MULTIPLIER='1.15')
    if a.max_output_tokens:env['ARCADE_OUTPUT_CAP']=str(a.max_output_tokens)
    if a.allow_zero_pricing:env['ARCADE_ALLOW_ZERO_PRICING']='1'
    date=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d_%H%M%S');partial=ROOT/'reports/partial'/f'{date}.json';partial.parent.mkdir(parents=True,exist_ok=True);data={};spent=0;count=0
    with tempfile.TemporaryDirectory(prefix='arcade-benchmark-') as td:
        tmp=Path(td)
        for name in ['shared','scripts',*chosen]:shutil.copytree(ROOT/name,tmp/name,ignore=shutil.ignore_patterns('.venv','__pycache__','*.db','*.db-*','*.sqlite*'))
        env['PYTHONPATH']=str(tmp);env.pop('MYSTERY_CHECKPOINT',None)
        for g in chosen:
            if spent>=cap or count>=a.max_calls:break
            candidates=[ROOT/g/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python'),Path('/opt/venvs')/g/'bin/python'];exe=next((str(x) for x in candidates if x.exists()),sys.executable)
            e={**env,'ARCADE_BENCHMARK_MAX_USD':str(cap-spent),'ARCADE_BENCHMARK_MAX_CALLS':str(a.max_calls-count)};out=tmp/(g+'.json')
            try:r=subprocess.run([exe,str(tmp/'scripts/report_worker.py'),g,str(a.runs),str(out)],cwd=tmp,env=e,timeout=14400)
            except (subprocess.TimeoutExpired,KeyboardInterrupt):r=None
            if out.exists():data[g]=json.loads(out.read_text(encoding='utf-8'));rows=data[g]['rows']+data[g]['warmup'];spent+=sum(x['cost_usd'] for x in rows if x.get('cost_usd') is not None);count+=len(rows)
            partial.write_text(json.dumps({'date':date,'model':env['LLM_MODEL'],'price_input_per_m':ip,'price_output_per_m':op,'spent_known':spent,'calls':count,'games':data,'output_cap':a.max_output_tokens},indent=2),encoding='utf-8')
            if r is None or r.returncode or g not in data or not data[g]['complete']:break
    if a.runs==20 and set(data)==set(GAMES) and all(d['complete'] for d in data.values()):emit(data,env,date,cap);return 0
    print('Partial or pilot results only:',partial);print('No official grader report generated.');return 0 if set(data)==set(chosen) and all(d['complete'] for d in data.values()) else 1
if __name__=='__main__':raise SystemExit(main())
