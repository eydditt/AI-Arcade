"""Isolated account checks against the actual FastAPI gateway. No Redis or real AI needed."""
import argparse,importlib,json,os,secrets,shutil,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).absolute().parents[1]
def worker(out):
    from fastapi.testclient import TestClient
    from sqlalchemy import select
    from unittest.mock import patch
    import httpx
    from gateway.main import app
    app.add_api_route('/api/__audit/raise', lambda: (_ for _ in ()).throw(RuntimeError('audit-secret-diagnostic-sentinel')), methods=['GET'])
    from gateway.db import SessionLocal,User,ResetToken,now
    from datetime import timedelta
    from gateway.accounts import digest
    from gateway import mailer,game_routes,config
    password='Eval-only-LongPassword!'; email='evaluation@example.com'; username='EvalPlayer';results=[];response_audit=[]
    forbidden_keys={'password','password_hash','token','token_hash','email','internal_secret','llm_api_key','api_key','killer','answer_key','owner','key','deck','seen','solution','secret','access_token','refresh_token','session_token','authorization'}
    def checked(response):
        issues=[]
        try:payload=response.json()
        except ValueError:payload=None
        def scan(value):
            if isinstance(value,dict):
                for key,item in value.items():
                    if str(key).casefold() in forbidden_keys:issues.append('forbidden field: '+str(key).casefold())
                    scan(item)
            elif isinstance(value,list):
                for item in value:scan(item)
        scan(payload)
        body=response.text.casefold()
        if password.casefold() in body or email.casefold() in body:issues.append('request credential echoed')
        if any(marker in body for marker in ('traceback (most recent call last)','stack trace','\n  file "')):issues.append('stack trace exposed')
        if response.headers.get('cache-control')!='no-store':issues.append('missing no-store')
        response_audit.append({'status':response.status_code,'issues':sorted(set(issues))})
        return response
    def expect(label,fn):
        try:
            assert fn();results.append({'test':label,'pass':True})
        except Exception as e:results.append({'test':label,'pass':False,'error':type(e).__name__})
        print(label,'PASS' if results[-1]['pass'] else 'FAIL',flush=True)
    with TestClient(app,base_url='https://localhost',raise_server_exceptions=False) as client:
        def post(path,body):return checked(client.post('/api/'+path,json=body))
        def get(path):return checked(client.get('/api/'+path))
        def reg(e=email,u=username,p=password,again=None):return post('auth/register',{'email':e,'username':u,'password':p,'password_again':p if again is None else again})
        def login(e=email,p=password):return post('auth/login',{'email':e,'password':p})
        expect('Anonymous me rejected',lambda:get('me').status_code==401)
        expect('Validation errors are generic and no-store',lambda:(lambda r:r.status_code==422 and r.json()=={'detail':'Invalid request fields.'} and 'audit-secret-diagnostic-sentinel' not in r.text)(post('auth/register',{'email':'bad-validation@example.com'})))
        expect('Unexpected exceptions return generic 500 without stack or secret leakage',lambda:(lambda r:r.status_code==500 and r.json()=={'detail':'Something went wrong. Please try again.'} and 'audit-secret-diagnostic-sentinel' not in r.text and 'RuntimeError' not in r.text)(get('__audit/raise')))
        expect('Anonymous game rejected',lambda:post('games/mystery/games',{}).status_code==401)
        expect('Invalid email rejected',lambda:reg('not-an-email','InvalidEmail').status_code==400)
        expect('Short password rejected',lambda:reg('short@example.com','ShortUser','short').status_code==400)
        expect('Common password rejected',lambda:reg('common@example.com','CommonUser','password123').status_code==400)
        expect('Password cannot equal email',lambda:reg('same@example.com','SameUser','same@example.com').status_code==400)
        expect('Unknown email and wrong password use the same generic response',lambda:(lambda a,b:a.status_code==b.status_code==401 and a.json()==b.json())(login('missing-generic@example.com','Wrong-Password!'),login(email,'Wrong-Password!')))
        expect('Reserved username rejected',lambda:reg('admin@example.com','admin').status_code==400)
        expect('Mismatch rejected',lambda:reg('mismatch@example.com','Mismatch',again='WrongPassword!').status_code==400)
        expect('Valid registration',lambda:reg().status_code==201)
        expect('Case-insensitive duplicate email rejected',lambda:reg(email.upper(),'AnotherPlayer').status_code==409)
        def hashed():
            with SessionLocal() as db:
                u=db.scalar(select(User).where(User.email==email));return bool(u and u.password_hash.startswith('$argon2id$') and password not in u.password_hash)
        expect('Argon2id hash stored',hashed)
        def cookies():
            r=login();return r.status_code==200 and len(r.headers.get_list('set-cookie'))==2 and all(all(x in v.lower() for x in ['secure','httponly','samesite=strict']) for v in r.headers.get_list('set-cookie'))
        expect('Secure HttpOnly SameSite cookies',cookies)
        expect('Authenticated me and no-store',lambda:get('me').status_code==200 and get('me').headers.get('cache-control')=='no-store')
        expect('Successful logins do not exhaust failure allowance',lambda:all(login().status_code==200 for _ in range(6)))
        def lockout():
            codes=[login('missing@example.com','Wrong-Password!').status_code for _ in range(5)];r=login('missing@example.com','Wrong-Password!');return codes==[401]*5 and r.status_code==429 and int(r.headers.get('retry-after','0'))>0
        expect('5 failed logins then 429 with Retry-After',lockout)
        def tamper():
            token=client.cookies.get('arcade_access');client.cookies.clear();client.cookies.set('arcade_access',token[:-1]+('A' if token[-1]!='A' else 'B'));r=get('me');client.cookies.clear();login();return r.status_code==401
        # Change a meaningful signature byte rather than possibly just unused base64 padding.
        def tamper2():
            token=client.cookies.get('arcade_access');a,b,c=token.split('.');c=('A' if c[0]!='A' else 'B')+c[1:];client.cookies.clear();client.cookies.set('arcade_access','.'.join((a,b,c)));r=get('me');client.cookies.clear();login();return r.status_code==401
        expect('Tampered token rejected',tamper2)
        def refresh():
            old=client.cookies.get('arcade_refresh');r=post('auth/refresh',{});return r.status_code==200 and client.cookies.get('arcade_refresh')!=old
        expect('Refresh token rotated',refresh)
        def replay():
            old=client.cookies.get('arcade_refresh');post('auth/refresh',{});client.cookies.clear();client.cookies.set('arcade_refresh',old);r=post('auth/refresh',{});client.cookies.clear();login();return r.status_code==401
        expect('Refresh replay rejected',replay)
        def expired_logout():
            login();old=client.cookies.get('arcade_refresh');client.cookies.delete('arcade_access')
            response=post('auth/logout',{})
            if response.status_code!=200 or client.cookies.get('arcade_refresh') or client.cookies.get('arcade_access'):return False
            client.cookies.set('arcade_refresh',old)
            denied=post('auth/refresh',{}).status_code==401
            client.cookies.clear();login();return denied
        expect('Logout without access cookie revokes refresh and clears cookies',expired_logout)
        def anonymous_logout():
            client.cookies.clear();response=post('auth/logout',{})
            ok=response.status_code==200 and len(response.headers.get_list('set-cookie'))==2
            login();return ok
        expect('Anonymous logout safely clears cookies',anonymous_logout)
        tokens=[]
        def forgot():
            with patch.object(mailer,'send_reset',lambda e,t:tokens.append(t)):
                a=post('auth/forgot',{'email':email});b=post('auth/forgot',{'email':'unknown@example.com'})
            return a.status_code==b.status_code==200 and a.json()==b.json() and len(tokens)==1
        expect('Forgot response does not enumerate accounts',forgot)
        def reset():
            if not tokens:return False
            with SessionLocal() as db:
                row=db.scalar(select(ResetToken).where(ResetToken.token_hash==digest(tokens[0])));ok=bool(row and row.token_hash!=tokens[0])
            a=post('auth/reset',{'token':tokens[0],'password':'New-Password-12345!'});b=post('auth/reset',{'token':tokens[0],'password':'AnotherPassword123!'});return ok and a.status_code==200 and b.status_code==400 and get('me').status_code==401
        expect('Reset token hashed, one-use, old session revoked',reset)
        def expired_reset():
            with patch.object(mailer,'send_reset',lambda e,t:tokens.append(t)):
                sent=post('auth/forgot',{'email':email})
            if sent.status_code!=200 or len(tokens)<2:return False
            with SessionLocal() as db:
                row=db.scalar(select(ResetToken).where(ResetToken.token_hash==digest(tokens[-1])))
                if not row:return False
                row.expires_at=now()-timedelta(minutes=1);db.commit()
            return post('auth/reset',{'token':tokens[-1],'password':'Expired-Password-123!' }).status_code==400
        expect('Expired reset token rejected',expired_reset)
        expect('New password works',lambda:login(email,'New-Password-12345!').status_code==200)
        expect('Username update needs current password',lambda:post('account/username',{'username':'ChangedName','password':'wrong'}).status_code==401)
        expect('Username update',lambda:post('account/username',{'username':'ChangedName','password':'New-Password-12345!'}).status_code==200)
        expect('Case-insensitive duplicate username rejected',lambda:reg('taken-username@example.com','changedname').status_code==409)
        def change_password():
            login(email,'New-Password-12345!')
            response=post('account/password',{'current_password':'New-Password-12345!','new_password':'Final-Password-12345!'})
            return response.status_code==200 and not client.cookies.get('arcade_access') and not client.cookies.get('arcade_refresh') and login(email,'Final-Password-12345!').status_code==200
        expect('Authenticated password change and session clearing',change_password)
        def game_and_leaderboard_responses():
            ids={'mystery':'a'*32,'kitchen':'b'*32,'quiz':'c'*32}
            terminal={'mystery':'won','kitchen':'served','quiz':'finished'}
            class FakeGameClient:
                def __init__(self,*args,**kwargs):pass
                async def __aenter__(self):return self
                async def __aexit__(self,*args):return False
                async def request(self,method,url,content=None,headers=None):
                    game=next(name for name,base in config.GAME_URLS.items() if url.startswith(base))
                    payload={'id':ids[game],'status':'playing','score':0,'moves':0}
                    if method=='POST' and url.endswith('/games'):
                        pass
                    elif method=='GET':
                        pass
                    else:
                        payload.update(status=terminal[game],score=1,moves=1)
                    return httpx.Response(200,json=payload,request=httpx.Request(method,url))
            actions={'mystery':('ask',{'suspect':'s1','question':'Where were you?'}),'kitchen':('cook',{'ingredients':['rice'],'allergies':[]}),'quiz':('answer',{'pick':0,'round':0})}
            with patch.object(game_routes.httpx,'AsyncClient',FakeGameClient):
                for game,(action,body) in actions.items():
                    created=post('games/'+game+'/games',{'mode':'assessment'})
                    if created.status_code!=200 or created.json().get('id')!=ids[game]:return False
                    current=get('games/'+game+'/games/'+ids[game])
                    if current.status_code!=200:return False
                    finished=post('games/'+game+'/games/'+ids[game]+'/'+action,body)
                    if finished.status_code!=200 or finished.json().get('status')!=terminal[game]:return False
                    board=get('leaderboard/'+game)
                    if board.status_code!=200 or board.json().get('personal_rank')!=1:return False
            return True
        expect('Authenticated game proxy and leaderboard responses audited (downstream stubbed)',game_and_leaderboard_responses)
        def logout_everywhere():
            login(email,'Final-Password-12345!')
            old=client.cookies.get('arcade_refresh')
            response=post('auth/logout-everywhere',{})
            if response.status_code!=200 or client.cookies.get('arcade_access') or client.cookies.get('arcade_refresh'):return False
            client.cookies.set('arcade_refresh',old)
            denied=post('auth/refresh',{}).status_code==401
            client.cookies.clear();login(email,'Final-Password-12345!')
            return denied
        expect('Logout everywhere revokes refresh sessions',logout_everywhere)
        expect('Delete account',lambda:post('account/delete',{'password':'Final-Password-12345!'}).status_code==200 and get('me').status_code==401)
        expect('All audited authenticated responses are secret-free and no-store',lambda:len(response_audit)>=37 and all(not item['issues'] for item in response_audit))
    Path(out).write_text(json.dumps(results,indent=2),encoding='utf-8');return 0 if all(r['pass'] for r in results) else 1

def main():
    if len(sys.argv)>2 and sys.argv[1]=='--worker':return worker(sys.argv[2])
    import datetime
    date=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d_%H%M%S');dest=ROOT/'evals/results'/f'accounts_{date}.json';dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='arcade-accounts-') as td:
        tmp=Path(td)
        for n in ['gateway','shared']:shutil.copytree(ROOT/n,tmp/n,ignore=shutil.ignore_patterns('.venv','__pycache__','*.db','*.db-*'))
        shutil.copy2(__file__,tmp/'account_checks.py');env=os.environ.copy();env.update(PYTHONPATH=str(tmp),DATABASE_URL='sqlite:///'+(tmp/'accounts.sqlite3').as_posix(),REDIS_URL='memory://',JWT_SECRET=secrets.token_hex(32),INTERNAL_SECRET=secrets.token_hex(32),LLM_PROVIDER='fake',LLM_MODEL='fake',LLM_API_KEY='',ARCADE_LOG_DIR=str(tmp/'logs'),SMTP_DISABLED='0',SMTP_STARTTLS='0',SMTP_USER='',SMTP_PASSWORD='',PYTHONDONTWRITEBYTECODE='1')
        exe=ROOT/'gateway/.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python');exe=str(exe) if exe.exists() else sys.executable
        result=subprocess.run([exe,str(tmp/'account_checks.py'),'--worker',str(dest)],cwd=tmp,env=env,timeout=120)
    print('Saved',dest if dest.exists() else 'No result produced');return result.returncode
if __name__=='__main__':raise SystemExit(main())
