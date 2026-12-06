"""Common provider call boundary with measured usage and optional benchmark guard.

A budget is an application-side conservative estimate, not a provider hard credit limit.
No prompts or credentials are written to metrics.
"""
import json, math, os, threading, time
from shared.arcade import setting
from shared.recorder import record
from shared.tracing import model_trace
from shared.budget import reserve_budget, settle_budget

class MeterError(RuntimeError):pass
_lock=threading.RLock();_reserved=0.0;_spent=0.0;_calls=0;_halt=False

def pricing():
    vals=tuple(float(setting(k,'0')) for k in ('PRICE_INPUT_PER_M','PRICE_OUTPUT_PER_M'))
    if any(not math.isfinite(v) or v<0 for v in vals):raise MeterError('Invalid pricing')
    return vals

def reserve(params):
    global _reserved,_calls
    if 'ARCADE_BENCHMARK_MAX_USD' not in os.environ:return None
    ip,op=pricing();cap=float(os.environ['ARCADE_BENCHMARK_MAX_USD']);max_calls=int(os.getenv('ARCADE_BENCHMARK_MAX_CALLS','2000'))
    if not all(math.isfinite(x) and x>0 for x in (ip,op,cap)) or max_calls<1:
        raise MeterError('Benchmark needs positive token prices, a positive USD cap, and a positive call limit')
    multiplier=float(os.getenv('ARCADE_BENCHMARK_RESERVE_MULTIPLIER','1.15'))
    if not math.isfinite(multiplier) or not 1.0<=multiplier<=3.0:
        raise MeterError('Invalid benchmark reservation multiplier')
    # Prefer the provider model tokenizer; fall back to a conservative byte estimate.
    payload=json.dumps({'messages':params.get('messages'),'tools':params.get('tools')},default=str,ensure_ascii=False).encode('utf-8')
    try:
        import litellm
        input_tokens=int(litellm.token_counter(model=params.get('model'),messages=params.get('messages') or [],tools=params.get('tools')))
    except Exception:
        input_tokens=math.ceil(len(payload)/2)+128
    out=max(int(params.get('max_tokens') or 1024),int(params.get('max_completion_tokens') or 0))
    # Reserve the full configured output ceiling and a 15% margin. Provider-side
    # billing/quota limits remain the final safeguard if usage differs.
    estimate=((input_tokens*ip+out*op)/1e6)*multiplier
    with _lock:
        if _halt or _calls>=max_calls or _spent+_reserved+estimate>cap:raise MeterError('Benchmark budget/call limit reached')
        _calls+=1;_reserved+=estimate
    return estimate

def settle(hold,usage,ok):
    global _reserved,_spent,_halt
    if hold is None:return
    ip,op=pricing();it,ot=usage
    with _lock:
        _reserved=max(0,_reserved-hold)
        if it is None or ot is None:
            _halt=True # unknown charge; refuse subsequent benchmark requests
        else:
            _spent+=(it*ip+ot*op)/1e6
            if _spent>float(os.environ['ARCADE_BENCHMARK_MAX_USD']):_halt=True

def usage_of(response):
    """Normalize token usage from Chat Completions and Responses-style payloads."""
    usage=getattr(response,'usage',None)
    if usage is None and isinstance(response,dict):
        usage=response.get('usage') or response.get('usage_metadata')
    if usage is not None and not isinstance(usage,dict):
        # LiteLLM/provider SDK versions expose usage as Pydantic or SDK objects.
        for method in ('model_dump','to_dict'):
            fn=getattr(usage,method,None)
            if callable(fn):
                try:
                    converted=fn()
                    if isinstance(converted,dict):
                        usage=converted
                        break
                except Exception:
                    pass
    aliases={
        'input':('prompt_tokens','input_tokens','input_token_count'),
        'output':('completion_tokens','output_tokens','output_token_count')
    }
    def value(names):
        for name in names:
            n=usage.get(name) if isinstance(usage,dict) else getattr(usage,name,None)
            if isinstance(n,bool) or n is None:
                continue
            try:
                parsed=int(n)
            except (TypeError,ValueError,OverflowError):
                continue
            if parsed>=0 and (not isinstance(n,float) or n.is_integer()):
                return parsed
        return None
    if usage is None:
        return None,None
    return value(aliases['input']),value(aliases['output'])

def safe_error_metadata(exc):
    """Return allow-listed provider diagnostics; never persist exception messages."""
    if exc is None:
        return {}
    result={'error_type':type(exc).__name__}
    status=getattr(exc,'status_code',None)
    if isinstance(status,int) and 100<=status<=599:
        result['provider_status_code']=status
    code=getattr(exc,'code',None)
    if isinstance(code,(str,int)) and len(str(code))<=80:
        result['provider_error_code']=str(code)
    request_id=getattr(exc,'request_id',None)
    response=getattr(exc,'response',None)
    headers=getattr(response,'headers',None)
    if not request_id and headers is not None:
        try:request_id=headers.get('x-request-id') or headers.get('request-id')
        except Exception:pass
    if isinstance(request_id,str) and len(request_id)<=128 and all(ch.isalnum() or ch in '-_' for ch in request_id):
        result['provider_request_id']=request_id
    return result

def params_for(params):
    p=dict(params);p['num_retries']=0;p['timeout']=45;p['stream']=False
    if not p.get('max_tokens') and not p.get('max_completion_tokens'):p['max_tokens']=1024
    if os.getenv('ARCADE_OUTPUT_CAP'):
        limit=int(os.environ['ARCADE_OUTPUT_CAP'])
        for k in ('max_tokens','max_completion_tokens'):
            if p.get(k):p[k]=min(int(p[k]),limit)
    return p

@model_trace
def call(game,step,**params):
    import litellm
    p=params_for(params);model=p['model']
    try:budget_hold=reserve_budget(p)
    except Exception as exc:raise MeterError(str(exc)) from None
    hold=None;started=time.time();usage=(None,None);ok=False;diagnostics={};provider_attempted=False
    try:
        hold=reserve(p)
        provider_attempted=True
        response=litellm.completion(**p);usage=usage_of(response);ok=True;return response
    except MeterError as exc:
        diagnostics=safe_error_metadata(exc)
        raise
    except Exception as exc:
        diagnostics=safe_error_metadata(exc)
        raise MeterError('Model provider request failed.') from None
    finally:
        settle(hold,usage,ok);settle_budget(budget_hold,usage if provider_attempted else (0,0));record(game,step,started,*usage,model,outcome='ok' if ok else 'error',**diagnostics)

@model_trace
async def acall(game,step,**params):
    import litellm
    p=params_for(params);model=p['model']
    try:budget_hold=reserve_budget(p)
    except Exception as exc:raise MeterError(str(exc)) from None
    hold=None;started=time.time();usage=(None,None);ok=False;diagnostics={};provider_attempted=False
    try:
        hold=reserve(p)
        provider_attempted=True
        response=await litellm.acompletion(**p);usage=usage_of(response);ok=True;return response
    except MeterError as exc:
        diagnostics=safe_error_metadata(exc)
        raise
    except Exception as exc:
        diagnostics=safe_error_metadata(exc)
        raise MeterError('Model provider request failed.') from None
    finally:
        settle(hold,usage,ok);settle_budget(budget_hold,usage if provider_attempted else (0,0));record(game,step,started,*usage,model,outcome='ok' if ok else 'error',**diagnostics)
