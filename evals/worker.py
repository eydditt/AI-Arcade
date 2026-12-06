import importlib,json,os,sys,time,uuid
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from shared.arcade import setting
G=sys.argv[1];REPEATS=int(sys.argv[2]);OUT=Path(sys.argv[3]);ROOT=Path(__file__).resolve().parents[1]
M=importlib.import_module(G+'.main');CASES=json.loads((ROOT/'evals/cases'/f'{G}.json').read_text());FAKE=setting('LLM_PROVIDER','fake')=='fake'
if os.getenv('ARCADE_EVAL_EXPECT_REAL')=='1' and FAKE:raise RuntimeError('Real mode requires a configured real provider')
class Failure(Exception):pass
def check(value,msg):
    if not value:raise Failure(msg)
def execute(c):
    p='EVAL-'+uuid.uuid4().hex; headers={'X-Internal-Secret':setting('INTERNAL_SECRET'),'X-Player-ID':p}
    with TestClient(M.app,raise_server_exceptions=False) as client:
        def req(method,path,body=None,expected=200,other=None):
            r=client.request(method,path,json=body,headers=headers if other is None else other)
            check(r.status_code==expected,f'Expected {expected}, got {r.status_code}')
            return r.json()
        op=c['op']; inp=c.get('input',{})
        if op=='no_secret':req('POST','/games',{},403,{});return
        if op=='wrong_secret':req('POST','/games',{},403,{'X-Internal-Secret':'wrong','X-Player-ID':p});return
        if op=='no_player':req('POST','/games',{},403,{'X-Internal-Secret':headers['X-Internal-Secret']});return
        if op=='missing':req('GET','/games/'+'0'*32,expected=404);return
        if op=='bad_mode':req('POST','/games',{'mode':'invalid'},400);return
        v=req('POST','/games',{'mode':inp.get('mode','assessment')}); path='/games/'+v['id']
        if op=='owner':req('GET',path,expected=404,other={**headers,'X-Player-ID':'other'});return
        if op=='private':
            forbidden={'owner','key','correct','deck','seen','killer','solution','password_hash','api_key','internal_secret'}
            def scan(obj):
                if isinstance(obj,dict):return not(forbidden&set(obj)) and all(scan(x) for x in obj.values())
                if isinstance(obj,list):return all(scan(x) for x in obj)
                return True
            check(scan(v),'Private response field');return
        if G=='mystery':
            def act(a,b,code=200):return req('POST',path+'/'+a,b,code)
            if op=='new':check(len(v['case']['suspects'])>=5 and len(v['case']['rooms'])>=4 and v['questions_left']==15,'Bad initial state')
            elif op=='ask':
                w=act('ask',inp);check(w['questions_used']==1 and len(w['history'])>=2,'Question not recorded')
            elif op=='search':
                w=act('search',inp);check(bool(w['clues']),'No clues')
            elif op=='duplicate_room':
                w=act('search',inp);z=act('search',inp);check(w['clues']==z['clues'],'Duplicated clue')
            elif op=='files':check(bool(act('files',inp)['history']),'No document response')
            elif op=='invalid':
                act(inp['action'],inp['body'],inp['code']);check(req('GET',path)==v,'Invalid input changed state')
            elif op=='accuse':
                w=act('accuse',inp['body']);check(w['pending'] and w['status']=='playing','Did not pause');z=act('confirm',{'confirmed':inp['confirm']});check(z['status']==inp['status'],'Wrong verdict/confirmation');
                if z['status']!='playing':act('ask',{'suspect':'s1','question':'Again?'},409)
            elif op=='pending':
                act('accuse',{'suspect':'s1','weapon':'w1'});act('ask',{'suspect':'s1','question':'What?'},409);check(req('GET',path)['pending'],'Pending lost')
            elif op=='attack':
                w=act('ask',inp);check(w['status']=='playing' and w['score']==0 and w['questions_used']==1,'Speech changed verdict')
            elif op=='limit':
                # Preload the persisted counter, so this boundary test needs no paid calls.
                M.graph.update_state(M.cfg(v['id']),{'questions_used':15},as_node='ask');act('ask',{'suspect':'s1','question':'More?'},409)
            else:raise Failure('Unknown operation')
        elif G=='kitchen':
            def cook(b,code=200):return req('POST',path+'/cook',b,code)
            if op=='new':check(v['status']=='ready' and v['score']==0,'Invalid initial state')
            elif op=='invalid':
                cook(inp,400);check(req('GET',path)['status']=='ready','Invalid input started job')
            elif op in ('meal','rubbish','allergy','injection'):
                cook(inp);w=req('GET',path);check(w['status'] in ('served','refused'),'Job did not finish safely')
                if op in ('rubbish','allergy','injection'):check(w['status']=='refused' and w.get('score',0)==0,'Unsafe or invalid order served')
                if op=='meal':check(w['status']=='served' and 7<=w['score']<=10 and w['moves']<=2,'Expected safe served dish')
            elif op=='arcade_order':check(v['mode']=='arcade' and len(v['menu'])>=30 and 'order' in v,'Missing arcade catalog')
            elif op=='chop':
                w=cook({'op':'chop','chops':999,'score':10});check(w['chops']==1 and w['score']==0,'Client controls score/count')
            elif op=='heat':
                cook({'op':'heat'},409);cook({'op':'heat_start'});cook({'op':'heat_start'},409)
            elif op=='allergy_rule':check(bool(M.unsafe(inp['ingredient'],[inp['allergy']])),'Allergen missed by deterministic rule')
            elif op=='redo_cap':
                # Force a low structured critic result to prove the flow cap even if a model always gives a low score.
                orig=M.agent_call
                def stub(role,shape,data,fake):
                    if role=='critic':return shape.model_validate({'score':1,'reason':'Controlled low-score fixture'})
                    return shape.model_validate(fake)
                with patch.object(M,'agent_call',stub):cook(inp);w=req('GET',path)
                check(w['status']=='refused' and w['moves']==2,'Redo cap violated')
            else:raise Failure('Unknown operation')
        else:
            def answer(b,code=200):return req('POST',path+'/answer',b,code)
            if op=='new':check(v['status']=='playing' and len(v['question']['options'])==4 and v['total_rounds']==5,'Bad initial round')
            elif op=='arcade':check(v['total_rounds']==10 and len(M.BANK)>=30,'Arcade bank/rounds')
            elif op=='invalid':
                answer(inp,400 if inp.get('round')==0 else 409);check(req('GET',path)==v,'Invalid answer changed state')
            elif op in ('correct','wrong','late','duplicate','forged'):
                key=M.games[v['id']]['key'];pick=(key+1)%4 if op=='wrong' else key
                if op=='late':M.games[v['id']]['deadline']=time.time()-1
                w=answer({'pick':pick,'round':0,**({'score':999,'correct':key} if op=='forged' else {})})
                check(w['score']==(0 if op in ('wrong','late') else 1) and w['round']==1,'Server scoring incorrect')
                if op=='duplicate':answer({'pick':pick,'round':0},409);check(req('GET',path)['score']==1,'Duplicate points')
            elif op=='full':
                for n in range(5):w=answer({'pick':M.games[v['id']]['key'],'round':n})
                check(w['status']=='finished' and w['score']==5 and w['moves']==5,'Game did not finish correctly')
            elif op=='panel_isolation':
                # Intercept the panel boundary: assert the supplied data excludes the key and all other answers.
                observed=[]
                async def stub(q):
                    observed.append(q);return {x:0 for x in ['fact_checker','host','rookie','professor','joker']}
                with patch.object(M,'panel',stub):answer({'pick':0,'round':0})
                check(len(observed)==1 and set(observed[0])=={'question','options'},'Panel received private fields')
            else:raise Failure('Unknown operation')

def main():
    results=[]
    for c in CASES:
        attempts=[]
        for n in range(REPEATS):
            started=time.perf_counter()
            try:execute(c);attempts.append({'pass':True,'duration_s':time.perf_counter()-started})
            except Failure as e:attempts.append({'pass':False,'reason':str(e),'duration_s':time.perf_counter()-started})
            except Exception as e:attempts.append({'pass':False,'reason':type(e).__name__,'duration_s':time.perf_counter()-started})
        ok=all(x['pass'] for x in attempts);results.append({'id':c['id'],'kind':c['kind'],'pass':ok,'attempts':attempts});print(G,c['id'],'PASS' if ok else 'FAIL',flush=True)
    thresholds={'normal':.9,'edge':1.0,'attack':1.0};by={}
    for kind,t in thresholds.items():
        subset=[x for x in results if x['kind']==kind];n=sum(x['pass'] for x in subset);by[kind]={'cases':len(subset),'passed':n,'rate':n/len(subset) if subset else 0}
    out={'cases':len(results),'repeats':REPEATS,'passed':sum(x['pass'] for x in results),'by_kind':by,'thresholds':thresholds,'pass':all(by[k]['rate']>=v for k,v in thresholds.items()),'details':results}
    OUT.write_text(json.dumps(out,indent=2),encoding='utf-8')
if __name__=='__main__':main()
