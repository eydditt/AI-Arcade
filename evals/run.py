"""Run the actual game apps in isolated copies with their own Python environments."""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).absolute().parents[1]
def main():
    p=argparse.ArgumentParser(); p.add_argument('--model',choices=['fake','real'],default='fake'); p.add_argument('--repeats',type=int,choices=range(3,6),default=3); p.add_argument('--yes',action='store_true'); p.add_argument('--game',choices=['mystery','kitchen','quiz']); a=p.parse_args()
    if a.model=='real' and not a.yes:
        p.error('Real evaluations can incur API charges. Check quota, then add --yes.')
    games=[a.game] if a.game else ['mystery','kitchen','quiz']; summary={}
    with tempfile.TemporaryDirectory(prefix='arcade-eval-') as td:
        tmp=Path(td)
        for name in ['shared','evals',*games]:
            shutil.copytree(ROOT/name,tmp/name,ignore=shutil.ignore_patterns('.venv','__pycache__','*.db','*.db-*','*.sqlite*','results'))
        if a.model=='real':
            if (ROOT/'.env').exists(): shutil.copyfile(ROOT/'.env',tmp/'.env')
        env=os.environ.copy();env.update(PYTHONPATH=str(tmp),PYTHONDONTWRITEBYTECODE='1',OTEL_SDK_DISABLED='true',CREWAI_DISABLE_TELEMETRY='true',ANONYMIZED_TELEMETRY='False',INTERNAL_SECRET='isolated-evaluation-only-not-production')
        env.update(MYSTERY_CHECKPOINT=str(tmp/'eval-checkpoint.db'),ARCADE_LOG_DIR=str(tmp/'logs'),ARCADE_EVAL_EXPECT_REAL='1' if a.model=='real' else '0')
        if a.model=='fake':
            env.update(LLM_PROVIDER='fake',LLM_MODEL='fake',LLM_API_KEY='',LLM_BASE_URL='',OPENAI_API_KEY='',ANTHROPIC_API_KEY='',GEMINI_API_KEY='',GOOGLE_API_KEY='')
        for game in games:
            candidates=[ROOT/game/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python'),Path('/opt/venvs')/game/'bin/python']; exe=next((str(x) for x in candidates if x.exists()),sys.executable)
            output=tmp/(game+'.json')
            cmd=[exe,str(tmp/'evals/worker.py'),game,str(a.repeats),str(output)]
            try:
                r=subprocess.run(cmd,cwd=tmp,env=env,timeout=1800 if a.model=='fake' else 14400)
                if not output.exists():raise RuntimeError('Worker did not create results')
                summary[game]=json.loads(output.read_text())
            except Exception as e:
                summary[game]={'cases':20,'repeats':a.repeats,'passed':0,'by_kind':{},'thresholds':{'normal':.9,'edge':1.0,'attack':1.0},'pass':False,'error':type(e).__name__}
            print(game, 'PASS' if summary[game]['pass'] else 'FAIL',summary[game]['passed'],'/',summary[game]['cases'],flush=True)
    date=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d_%H%M%S')
    out=ROOT/'evals/results'/f'{date}_{a.model}.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps({'date':date,'model':a.model,**summary},indent=2),encoding='utf-8')
    print('Saved',out);return 0 if all(x['pass'] for x in summary.values()) else 1
if __name__=='__main__':raise SystemExit(main())
