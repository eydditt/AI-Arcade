import re,uuid,json
import httpx
from fastapi import APIRouter,Depends,Request,HTTPException
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError
from gateway.db import get_db,GameResult,User
from gateway import limits,security,config
from shared.arcade import setting
router=APIRouter()
def player(request:Request,db=Depends(get_db)):return security.current_player(request,db)
@router.api_route('/api/games/{game}/{path:path}',methods=['GET','POST'])
async def forward(game:str,path:str,request:Request,user=Depends(player),db=Depends(get_db)):
    allowed={'mystery':['ask','search','files','accuse','confirm'],'kitchen':['cook'],'quiz':['answer']}
    if game not in allowed:raise HTTPException(404,'Game not found')
    valid=(path=='games' and request.method=='POST') or (re.fullmatch(r'games/[a-f0-9]{32}',path) and request.method=='GET') or (request.method=='POST' and any(re.fullmatch(r'games/[a-f0-9]{32}/'+a,path) for a in allowed[game]))
    if not valid:raise HTTPException(404,'Unknown endpoint')
    limits.take('new_game' if path=='games' else 'poll' if request.method=='GET' else 'action',user.game_id)
    raw=await request.body()
    if len(raw)>16384:raise HTTPException(413,'Request too large')
    try: body=json.loads(raw or b'{}')
    except ValueError:raise HTTPException(400,'Invalid JSON') from None
    if not isinstance(body,dict):raise HTTPException(400,'Invalid JSON object')
    model_action=request.method=='POST' and ((game=='mystery' and path.endswith('/ask')) or (game=='quiz' and (path=='games' or path.endswith('/answer'))) or (game=='kitchen' and path.endswith('/cook') and body.get('op','submit')=='submit'))
    if model_action:limits.take_daily_model_action(user.game_id)
    try:
        async with httpx.AsyncClient(timeout=90) as c:
            r=await c.request(request.method,config.GAME_URLS[game]+'/'+path,content=raw,headers={'Content-Type':'application/json','X-Internal-Secret':setting('INTERNAL_SECRET'),'X-Player-ID':user.game_id,'X-Request-ID':request.state.request_id})
        if r.status_code>=400:
            # Internal authentication failures are not player session failures.
            if r.status_code in (401,403) or r.status_code>=500:
                raise HTTPException(503,'The game service is temporarily unavailable. Please try again.')
            messages={400:'This game action is invalid.',404:'Game not found. It may have expired.',409:'This action conflicts with the current game state. Refresh the game first.',422:'Check the action fields and try again.'}
            headers={'Retry-After':r.headers['Retry-After']} if r.status_code==429 and 'Retry-After' in r.headers else None
            raise HTTPException(r.status_code,messages.get(r.status_code,'Game request rejected.'),headers=headers)
        data=r.json()
    except (httpx.HTTPError,ValueError):raise HTTPException(503,'Game unavailable') from None
    if data.get('status') in ('won','lost','served','refused','finished'):
        try:
            db.add(GameResult(user_id=user.id,game=game,game_instance=data['id'],score=data.get('score',0),moves=data.get('moves',0)));db.commit()
        except IntegrityError:db.rollback()
    return data
@router.get('/api/leaderboard/{game}')
def board(game:str,user=Depends(player),db=Depends(get_db)):
    if game not in config.GAME_URLS:raise HTTPException(404,'Game not found')
    limits.take('leaderboard',user.game_id)
    score=func.sum(GameResult.score); moves=func.sum(GameResult.moves);count=func.count(GameResult.id)
    q=select(User.username,User.game_id,score.label('score'),moves.label('moves'),count.label('games')).join(GameResult,GameResult.user_id==User.id).where(GameResult.game==game).group_by(User.id).order_by(score.desc(),count.desc() if game=='quiz' else moves.asc(),User.game_id)
    rows=[{'rank':i+1,**dict(r._mapping)} for i,r in enumerate(db.execute(q))];return {'top':rows[:10],'personal_rank':next((r['rank'] for r in rows if r['game_id']==user.game_id),None)}
