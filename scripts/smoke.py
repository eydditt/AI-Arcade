"""Read-only public boundary smoke check. No login, secrets or AI calls."""
import argparse,json,urllib.request,urllib.error,ssl
p=argparse.ArgumentParser();p.add_argument('--url',default='http://localhost:3100');p.add_argument('--internal',action='store_true');a=p.parse_args()
def probe(base,path,method,expected):
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path,data=b'{}' if method=='POST' else None,method=method,headers={'Content-Type':'application/json'}),timeout=8) as r:status=r.status;headers=r.headers;raw=r.read()
    except urllib.error.HTTPError as r:status=r.code;headers=r.headers;raw=r.read()
    except Exception as e:return {'path':path,'expected':expected,'pass':False,'error':type(e).__name__}
    forbidden=['password_hash','token_hash','internal_secret','llm_api_key','Traceback (most recent call last)']
    return {'path':path,'expected':expected,'status':status,'pass':status==expected and not any(x.casefold() in raw.decode(errors='replace').casefold() for x in forbidden),'no_store':headers.get('Cache-Control')=='no-store'}
checks=[probe(a.url,'/api/health','GET',200),probe(a.url,'/api/me','GET',401)]
for g in ['mystery','kitchen','quiz']:
    checks.append(probe(a.url,f'/api/games/{g}/games','POST',401));checks.append(probe(a.url,f'/api/leaderboard/{g}','GET',401))
if a.internal:
    checks.extend(probe(f'http://127.0.0.1:{port}','/games','POST',403) for port in [8101,8102,8103])
print(json.dumps(checks,indent=2));raise SystemExit(0 if all(x['pass'] for x in checks) else 1)
