import uuid,time,json,random,asyncio
from fastapi import FastAPI,Depends,HTTPException
from pydantic import BaseModel,Field,AliasChoices
from google.adk.agents import Agent,ParallelAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from shared.internal import owner
from shared.model_adapter import get_model
from shared.tracing import operation
from shared.recorder import event
from shared.game_logging import context as log_context
class Question(BaseModel):
    question:str
    options:list[str]=Field(min_length=4,max_length=4)
    correct:int=Field(ge=0,le=3,validation_alias=AliasChoices("correct","correct_index","correctIndex","answer_index"))
class Pick(BaseModel):
    pick:int=Field(ge=0,le=3,validation_alias=AliasChoices("pick","answer_index","selected_index","choice_index"))
from quiz.questions import BANK
PERSONAS={'fact_checker':'Check factual accuracy carefully.', 'host':'Answer independently as a knowledgeable quiz host.', 'rookie':'You are a novice contestant. Make your best attempt at everyday trivia; you are less confident on specialized topics.', 'professor':'You are a meticulous expert. Reason carefully and choose the most factually defensible answer.', 'joker':'You are a playful contestant. Try to answer correctly, but favor intuition over lengthy analysis.'}
async def run_agent(agent,prompt):
    runner=InMemoryRunner(agent=agent,app_name='arcade'); sid=uuid.uuid4().hex
    await runner.session_service.create_session(app_name='arcade',user_id='quiz',session_id=sid)
    texts={}
    async for e in runner.run_async(user_id='quiz',session_id=sid,new_message=types.Content(role='user',parts=[types.Part(text=prompt)])):
        if e.content and e.is_final_response():texts[e.author]=''.join(x.text or '' for x in e.content.parts)
    return texts
async def writer(index):
    m=get_model();q,o=BANK[index]
    if m.provider=='fake':return m.generate_json('quiz','writer','Write question','General knowledge',Question,json.dumps({'question':q,'options':o,'correct':0}))
    from google.adk.models.lite_llm import LiteLlm
    opts={'model':m.qualified_model(),'api_key':m.api_key}
    if m.base_url:opts['api_base']=m.base_url
    from quiz.tracked_llm import tracked_model
    a=Agent(name='writer',model=tracked_model('writer',opts),instruction='Return only a JSON object with exactly these keys: question (nonempty string), options (array of four distinct nonempty strings), correct (integer 0 to 3, zero-based). No Markdown or explanation.')
    prompt='Create a question on this seed subject, without copying the options: '+q
    for attempt in range(2):
        result=await run_agent(a,prompt)
        try:
            out=Question.model_validate_json(result['writer'].strip().removeprefix('```json').removesuffix('```').strip())
            if len({x.strip().casefold() for x in out.options})!=4 or not out.question.strip() or not all(x.strip() for x in out.options):raise ValueError('Invalid question')
            return out
        except (KeyError,ValueError) as exc:
            event('quiz','writer_validation','error',error_type=type(exc).__name__,attempt=attempt+1)
            if attempt==1:raise
            prompt+='\nReturn only the JSON object with exact keys question, options, correct.' 
async def panel(q):
    m=get_model();names=['fact_checker','host','rookie','professor','joker']; prompt=json.dumps(q)
    if m.provider=='fake':
        # Offline simulation: no access to the private key or writer bank.
        # Different independent strategies, not actual model intelligence.
        guesses={n:random.randrange(4) for n in names}
        # Professor uses a few independently encoded facts and otherwise guesses.
        known={'square root of 144':'12','bits are in a byte':'8','chemical formula of water':'H2O','capital of Japan':'Tokyo','right angle':'90','shape has six sides':'Hexagon','Red Planet':'Mars','organ pumps blood':'Heart','gas is most abundant':'Nitrogen','currency of Malaysia':'Ringgit','secure web browsing':'HTTPS','largest organ':'Skin','prime':'17','freezing point':'0'}
        for clue,answer in known.items():
            if clue.casefold() in q['question'].casefold() and answer in q['options']:
                guesses['professor']=q['options'].index(answer);break
        if random.random()<.25:guesses['rookie']=min(range(4),key=lambda i:len(q['options'][i]))
        if random.random()<.4:guesses['joker']=max(range(4),key=lambda i:len(q['options'][i]))
        return {n:m.generate_json('quiz',n,PERSONAS[n],prompt,Pick,json.dumps({'pick':guesses[n]})).pick for n in names}
    from google.adk.models.lite_llm import LiteLlm
    opts={'model':m.qualified_model(),'api_key':m.api_key}
    if m.base_url:opts['api_base']=m.base_url
    from quiz.tracked_llm import tracked_model
    agents=[Agent(name=n,model=tracked_model(n,opts),instruction=PERSONAS[n]+' Independently answer ONLY this question data. Return JSON with pick (zero-based integer). '+prompt,include_contents='none') for n in names]
    result=await run_agent(ParallelAgent(name='panel',sub_agents=agents),prompt)
    return {n:Pick.model_validate_json(result[n].strip().removeprefix('```json').removesuffix('```').strip()).pick for n in names}
@operation('quiz','contestant_round',identifier='g')
async def traced_panel(g):
    return await panel(g['question'])
app=FastAPI();games={};lock=asyncio.Lock()
@operation('quiz','next_round',identifier='g')
async def next_round(g):
    q=await writer(g['deck'][g['round']]);
    if q.question.strip().casefold() in g.get('seen',[]):
        seed,opts=BANK[g['deck'][g['round']]];q=Question(question=seed,options=opts,correct=0)
    g['seen']=[*g.get('seen',[]),q.question.strip().casefold()]; order=list(range(4));random.shuffle(order);g['question']={'question':q.question,'options':[q.options[x] for x in order]};g['key']=order.index(q.correct);g['deadline']=time.time()+30
def view(i,p):
    if i not in games or games[i]['owner']!=p:raise HTTPException(404,'Game not found')
    return {k:v for k,v in games[i].items() if k not in ('owner','key','deck','seen')}
@app.get('/health')
def health():return {'status':'ok'}
@app.post('/games')
async def new(body:dict|None=None,p=Depends(owner)):
    mode=(body or {}).get('mode','assessment')
    if mode not in ('assessment','arcade'):raise HTTPException(400,'Invalid mode')
    total=10 if mode=='arcade' else 5
    async with lock:
        i=uuid.uuid4().hex;g={'id':i,'owner':p,'round':0,'total_rounds':total,'mode':mode,'deck':random.sample(range(len(BANK)),total) if mode=='arcade' else list(range(5)),'status':'playing','score':0,'moves':0,'scoreboard':{n:0 for n in ['player','rookie','professor','joker']}}
        token=log_context.set({**log_context.get(),'game_id':i})
        try:await next_round(g)
        finally:log_context.reset(token)
        games[i]=g;return view(i,p)
@app.get('/games/{i}')
async def get(i:str,p=Depends(owner)):return view(i,p)
@app.post('/games/{i}/answer')
async def answer(i:str,body:dict,p=Depends(owner)):
    async with lock:
        view(i,p);g=games[i];pick=body.get('pick');round_no=body.get('round')
        if g['status']!='playing' or round_no!=g['round']:raise HTTPException(409,'Round already finished')
        if type(pick) is not int or not 0<=pick<=3:raise HTTPException(400,'Invalid option')
        timely=time.time()<=g['deadline']; picks=await traced_panel(g);new_g={**g,'scoreboard':dict(g['scoreboard'])};new_g['scoreboard']['player']+=int(timely and pick==g['key']);
        for n in ['rookie','professor','joker']:new_g['scoreboard'][n]+=int(picks[n]==g['key'])
        new_g['last_round']={'correct':g['key'],'answer':g['question']['options'][g['key']],'question':g['question']['question'],'player_pick':pick,'timely':timely,'picks':{n:{'answer':g['question']['options'][picks[n]],'correct':picks[n]==g['key']} for n in ['rookie','professor','joker']}};new_g['score']=new_g['scoreboard']['player'];new_g['moves']+=1;new_g['round']+=1
        if new_g['round']==g['total_rounds']:new_g['status']='finished';new_g['question']=None
        else:await next_round(new_g)
        games[i]=new_g;return view(i,p)


from shared.game_logging import install_game_logging
install_game_logging(app, 'quiz')
