"""Optional Langfuse tracing; prompt/reply capture requires explicit opt-in."""
import inspect, re, threading, functools, logging
from contextlib import contextmanager
from contextvars import ContextVar
from shared.arcade import setting

_active_generation=ContextVar('arcade_generation',default=None)
_client=None
_lock=threading.Lock()
_warned=False

def warn():
    global _warned
    if not _warned:
        _warned=True
        logging.getLogger('arcade.tracing').warning('Langfuse tracing unavailable; game continues.')

def client():
    global _client
    if setting('LANGFUSE_ENABLED','false').lower()!='true':return None
    try:
        with _lock:
            if _client is None:
                from langfuse import Langfuse
                from opentelemetry.sdk.trace import TracerProvider
                _client=Langfuse(public_key=setting('LANGFUSE_PUBLIC_KEY'),secret_key=setting('LANGFUSE_SECRET_KEY'),base_url=setting('LANGFUSE_BASE_URL'),timeout=3,tracer_provider=TracerProvider(),should_export_span=lambda span: span.name.startswith('arcade.') and span.instrumentation_scope is not None and span.instrumentation_scope.name.startswith('langfuse'))
        return _client
    except Exception:warn();return None

def safe_id(value):
    return value if isinstance(value,str) and re.fullmatch('[a-f0-9]{32}',value) else None

def request_fields():
    try:
        from shared.game_logging import context
        fields=context.get()
        return {k:v for k in ('request_id','game_id') if (v:=safe_id(fields.get(k)))}
    except Exception:return {}

@contextmanager
def observation(game,step,kind='span',model=None,game_id=None,round_no=None):
    """Trace manually; never pass exception objects or function arguments to SDK."""
    c=client();span=None;cm=None;attrs=None;token=None
    if c is not None:
        try:
            fields=request_fields();gid=safe_id(game_id) or fields.get('game_id')
            if gid:fields['game_id']=gid
            if type(round_no) is int and 0<=round_no<10:fields['round']=round_no+1
            fields['game']=game
            kw={'name':f'arcade.{game}.{step}','as_type':kind,'metadata':fields}
            if kind=='generation':kw['model']=model
            cm=c.start_as_current_observation(**kw);span=cm.__enter__()
            if gid:
                from langfuse import propagate_attributes
                attrs=propagate_attributes(session_id=f'{game}-{gid}');attrs.__enter__()
            if kind=='generation':token=_active_generation.set(span)
        except Exception:warn()
    try:
        yield span
    except BaseException:
        if span is not None:
            try:span.update(level='ERROR',status_message='Operation failed')
            except Exception:warn()
        raise
    finally:
        if token is not None:_active_generation.reset(token)
        for manager in (attrs,cm):
            if manager is not None:
                try:manager.__exit__(None,None,None)
                except Exception:warn()

def record_usage(row):
    span=_active_generation.get()
    if span is None:return
    try:
        kw={'metadata':{'recorded_latency_ms':round(row['latency_s']*1000,2),'retries':row['retries'],'outcome':row['outcome']}}
        if row['input_tokens'] is not None and row['output_tokens'] is not None:
            kw['usage_details']={'input':row['input_tokens'],'output':row['output_tokens']}
        if row['cost_usd'] is not None:kw['cost_details']={'total':row['cost_usd']}
        if row['outcome']!='ok':kw.update(level='ERROR',status_message='Model call failed')
        span.update(**kw)
    except Exception:warn()

def _capture_generation(span,params,response):
    if span is None or setting('LANGFUSE_CAPTURE_CONTENT','false').lower()!='true':return
    # Only model request fields are retained. Credentials, headers and transport
    # configuration are never copied into the trace payload.
    safe={k:v for k,v in params.items() if k not in {'api_key','api_base','headers','extra_headers'}}
    choices=getattr(response,'choices',[]) or []
    output=[]
    for choice in choices:
        message=getattr(choice,'message',None)
        if message is not None:
            output.append({'role':getattr(message,'role','assistant'),'content':getattr(message,'content',None)})
    try:span.update(input=safe,output=output)
    except Exception:warn()

def model_trace(fn):
    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def wrapper(game,step,**params):
            with observation(game,step,'generation',params.get('model')) as span:
                response=await fn(game,step,**params)
                _capture_generation(span,params,response)
                return response
    else:
        @functools.wraps(fn)
        def wrapper(game,step,**params):
            with observation(game,step,'generation',params.get('model')) as span:
                response=fn(game,step,**params)
                _capture_generation(span,params,response)
                return response
    return wrapper

def fake_trace(fn):
    @functools.wraps(fn)
    def wrapper(self,game,step,*args,**kwargs):
        if self.provider!='fake':return fn(self,game,step,*args,**kwargs)
        with observation(game,step,'generation','fake'):
            return fn(self,game,step,*args,**kwargs)
    return wrapper

def operation(game,step,identifier=None):
    def decorate(fn):
        def ids(args,kwargs):
            value=args[0] if args else kwargs.get(identifier)
            if identifier=='g' and isinstance(value,dict):return value.get('id'),value.get('round')
            if identifier=='i':return value,None
            return None,None
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def wrapper(*args,**kwargs):
                gid,r=ids(args,kwargs)
                with observation(game,step,game_id=gid,round_no=r):return await fn(*args,**kwargs)
        else:
            @functools.wraps(fn)
            def wrapper(*args,**kwargs):
                gid,r=ids(args,kwargs)
                with observation(game,step,game_id=gid,round_no=r):return fn(*args,**kwargs)
        return wrapper
    return decorate
