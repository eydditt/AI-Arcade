"""Container supervisor: game ports stay on loopback, gateway only on the private Docker network."""
import os, secrets, signal, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
services={'mystery':8101,'kitchen':8102,'quiz':8103,'gateway':8100}
children=[]
def stop(*_):
    for p in children:
        if p.poll() is None:p.terminate()
    for p in children:
        try:p.wait(timeout=10)
        except subprocess.TimeoutExpired:p.kill()
    sys.exit(0)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    env=os.environ.copy()
    for key in ('JWT_SECRET','INTERNAL_SECRET'):
        if not env.get(key):env[key]=secrets.token_hex(32)
    for name,port in services.items():
        args=[f'/opt/venvs/{name}/bin/python','-m','uvicorn',f'{name}.main:app','--host','0.0.0.0' if name=='gateway' else '127.0.0.1','--port',str(port),'--no-access-log','--no-proxy-headers']
        children.append(subprocess.Popen(args,cwd=ROOT,env=env))
    try:
        while all(p.poll() is None for p in children):time.sleep(1)
    finally:
        for p in children:
            if p.poll() is None:p.terminate()
    sys.exit(1)
