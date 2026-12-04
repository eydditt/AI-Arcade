"""Record safe game boundary metadata, never raw body/headers or credentials."""
import re,time,uuid
from contextvars import ContextVar
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from shared.recorder import event
from shared.tracing import observation
context=ContextVar('arcade_request_context',default={})
def install_game_logging(app,service):
    @app.middleware('http')
    async def game_log(request,call_next):
        rid=request.headers.get('x-request-id','');rid=rid if re.fullmatch('[a-f0-9]{32}',rid) else uuid.uuid4().hex
        path=request.url.path;parts=path.split('/');gid=parts[2] if len(parts)>2 and re.fullmatch('[a-f0-9]{32}',parts[2]) else None
        player=request.headers.get('x-player-id','');player=player if re.fullmatch('AA-[A-F0-9]{12}',player) else None
        fields={'request_id':rid,'game':service,'game_id':gid,'player_id':player};token=context.set(fields);started=time.perf_counter()
        try:
            if request.method=='POST' and parts[1:2]==['games']:
                action=parts[-1] if len(parts)==4 and parts[-1] in ('ask','search','files','accuse','confirm','cook','answer') else 'new' if len(parts)==2 else 'action'
                with observation(service,action,game_id=gid) as span:
                    response=await call_next(request)
                    if span is not None:
                        try:span.update(metadata={'http_status':response.status_code},level='ERROR' if response.status_code>=500 else 'WARNING' if response.status_code>=400 else 'DEFAULT')
                        except Exception:pass
            else:response=await call_next(request)
            response.headers['Cache-Control']='no-store';response.headers['X-Request-ID']=rid;response.headers['X-Content-Type-Options']='nosniff'
            event(service,'http_request','ok' if response.status_code<400 else 'rejected',**fields,status=response.status_code,latency_ms=round(1000*(time.perf_counter()-started),2))
            return response
        except Exception as exc:
            event(service,'http_request','error',**fields,status=503,error_type=type(exc).__name__,latency_ms=round(1000*(time.perf_counter()-started),2))
            return JSONResponse({'detail':'Game unavailable. Please retry.'},status_code=503,headers={'Cache-Control':'no-store','X-Request-ID':rid})
        finally:context.reset(token)
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):return JSONResponse({'detail':'Invalid request fields.'},status_code=422,headers={'Cache-Control':'no-store'})
