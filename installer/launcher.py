"""Installed player launcher. All services are local, no external developer tools required."""
import argparse,json,os,secrets,socket,subprocess,sys,tempfile,threading,time,urllib.request,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parent
APP=ROOT/'app';WIN=os.name=='nt'
PY=ROOT/'runtime/python'/('python.exe' if WIN else 'bin/python3.11')
NODE=ROOT/'runtime'/('node.exe' if WIN else 'node')
DATA=Path(os.getenv('LOCALAPPDATA',str(Path.home()))) / 'AIArcade' if WIN else Path(os.getenv('XDG_DATA_HOME',str(Path.home()/'.local/share'))) / 'ai-arcade'
PORTS={'mystery':8101,'kitchen':8102,'quiz':8103,'gateway':8100,'frontend':3100}

def service_env(name,settings,data):
    env=os.environ.copy()
    for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV','CONDA_PREFIX','OPENAI_API_KEY','ANTHROPIC_API_KEY','GEMINI_API_KEY','GOOGLE_API_KEY'):env.pop(key,None)
    env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1',PYTHONFAULTHANDLER='1',PYTHONPATH=os.pathsep.join([str(APP),str(ROOT/'vendor'/name)]),OTEL_SDK_DISABLED='true',CREWAI_DISABLE_TELEMETRY='true',ANONYMIZED_TELEMETRY='False',LLM_PROVIDER=settings['provider'],LLM_MODEL=settings['model'],LLM_API_KEY=settings.get('key',''),LLM_BASE_URL=settings.get('base',''),JWT_SECRET=settings['jwt'],INTERNAL_SECRET=settings['internal'],DATABASE_URL='sqlite:///'+(data/'arcade.sqlite3').as_posix(),REDIS_URL='memory://',MYSTERY_CHECKPOINT=str(data/'checkpoint.sqlite3'),ARCADE_LOG_DIR=str(data/'logs'),SITE_URL='http://localhost:3100',ARCADE_ALLOWED_ORIGINS='http://localhost:3100,http://127.0.0.1:3100',PRICE_INPUT_PER_M='0',PRICE_OUTPUT_PER_M='0',SMTP_DISABLED='0' if settings.get('mail') else '1',SMTP_HOST='smtp.gmail.com',SMTP_PORT='587',SMTP_STARTTLS='1',SMTP_USER=settings.get('mail',''),SMTP_PASSWORD=settings.get('mail_password',''),ARCADE_GATEWAY_URL='http://127.0.0.1:8100',HOST='127.0.0.1',PORT='3100')
    return env

def options(log=None):
    return {'stdin':subprocess.DEVNULL,'stdout':log if log is not None else subprocess.DEVNULL,'stderr':subprocess.STDOUT if log is not None else subprocess.DEVNULL,**({'creationflags':subprocess.CREATE_NO_WINDOW} if WIN else {})}

def free_ports():
    for port in PORTS.values():
        with socket.socket() as s:
            try:s.bind(('127.0.0.1',port))
            except OSError:raise RuntimeError(f'Port {port} is already in use. Close only the conflicting application.') from None

def stop(children):
    for child in children:
        if child.poll() is None:child.terminate()
    for child in children:
        try:child.wait(timeout=5)
        except subprocess.TimeoutExpired:child.kill();child.wait()
    children.clear()

def launch(settings,data,children):
    free_ports();data.mkdir(parents=True,exist_ok=True)
    process_logs=data/'process-logs';process_logs.mkdir(parents=True,exist_ok=True)
    try:
        for name,port in PORTS.items():
            if name=='frontend':cmd=[str(NODE),str(APP/'frontend/.output/server/index.mjs')]
            else:cmd=[str(PY),'-m','uvicorn',name+'.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log','--no-proxy-headers']
            log_path=process_logs/(name+'.log')
            with log_path.open('a',encoding='utf-8',errors='replace') as log:
                child=subprocess.Popen(cmd,cwd=APP,env=service_env(name,settings,data),**options(log))
            child.arcade_service=name
            child.arcade_log_path=log_path
            children.append(child)
        for _ in range(120):
            failed=next((p for p in children if p.poll() is not None),None)
            if failed is not None:
                raise RuntimeError(f"{failed.arcade_service} service exited with code {failed.returncode}. See {failed.arcade_log_path}")
            try:
                with urllib.request.urlopen('http://127.0.0.1:3100/api/health',timeout=2) as response:
                    if response.status!=200:raise RuntimeError('Not ready')
                for port in (8101,8102,8103):
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=2) as r:
                        if r.status!=200:raise RuntimeError('Not ready')
                return
            except Exception:time.sleep(.5)
        raise RuntimeError('Startup health checks timed out.')
    except Exception:stop(children);raise

def read_settings():
    try:return json.loads((DATA/'settings.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}

def save_settings(settings):
    DATA.mkdir(parents=True,exist_ok=True);path=DATA/'settings.json';temp=DATA/'settings.tmp'
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(settings,f)
    os.chmod(temp,0o600);os.replace(temp,path)

def smoke():
    # Explicitly offline smoke, temporary user data, no accounts or API keys.
    children=[]
    with tempfile.TemporaryDirectory(prefix='arcade-player-smoke-') as td:
        try:
            launch({'provider':'fake','model':'fake','jwt':secrets.token_hex(32),'internal':secrets.token_hex(32)},Path(td),children)
            print('Bundled runtime health check passed')
        except Exception:
            log_dir=Path(td)/'process-logs'
            for log_path in sorted(log_dir.glob('*.log')) if log_dir.exists() else []:
                print(f'--- {log_path.name} (last 60 lines) ---',file=sys.stderr)
                try:print('\n'.join(log_path.read_text(encoding='utf-8',errors='replace').splitlines()[-60:]),file=sys.stderr)
                except OSError:pass
            raise
        finally:stop(children)

def gui():
    import tkinter as tk
    from tkinter import ttk,messagebox
    current=read_settings();children=[];root=tk.Tk();root.title('AI Arcade • Player launcher');root.geometry('540x480');root.resizable(False,False)
    wrapper=ttk.Frame(root,padding=20);wrapper.pack(fill='both',expand=True)
    ttk.Label(wrapper,text='AI ARCADE',font=('TkDefaultFont',19,'bold')).pack(anchor='w');ttk.Label(wrapper,text='Configure your model. Your key stays on this computer.').pack(anchor='w',pady=(3,12))
    vars={k:tk.StringVar(value=current.get(k,'')) for k in ['provider','model','key','base','mail','mail_password']}
    if not vars['provider'].get():vars['provider'].set('openai')
    rows=[('Provider','provider'),('Model ID','model'),('API key','key'),('Custom endpoint (optional)','base'),('Gmail address (optional)','mail'),('Gmail app password (optional)','mail_password')]
    for label,k in rows:
        row=ttk.Frame(wrapper);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=27).pack(side='left')
        if k=='provider':w=ttk.Combobox(row,textvariable=vars[k],values=['openai','gemini','anthropic','groq','openrouter'],state='readonly')
        else:w=ttk.Entry(row,textvariable=vars[k],show='*' if k in ('key','mail_password') else '')
        w.pack(side='left',fill='x',expand=True)
    status=tk.StringVar(value='Ready to configure.');ttk.Label(wrapper,textvariable=status,wraplength=480).pack(anchor='w',pady=12)
    state={'busy':False,'tested':None,'closing':False};buttons=ttk.Frame(wrapper);buttons.pack(fill='x')
    def collect():
        v={k:x.get().strip() for k,x in vars.items()}
        if not v['model'] or not v['key']:raise ValueError('Model ID and API key are required.')
        if bool(v['mail'])!=bool(v['mail_password']):raise ValueError('Enter both Gmail address and app password, or leave both empty.')
        if v['mail'] and not v['mail'].lower().endswith('@gmail.com'):raise ValueError('Optional email is configured for Gmail SMTP.')
        if v['base'] and not v['base'].startswith('https://'):raise ValueError('Custom cloud endpoint must use HTTPS.')
        v['jwt']=current.get('jwt') or secrets.token_hex(32);v['internal']=current.get('internal') or secrets.token_hex(32)
        return v
    def complete(ok,text,fn=None):
        state['busy']=False;status.set(text);test_button.configure(state='normal');play_button.configure(state='normal')
        if ok and fn:fn()
    def work(fn,ok_text,after=None):
        if state['busy']:return
        state['busy']=True;test_button.configure(state='disabled');play_button.configure(state='disabled');status.set('Working…')
        def run():
            try:fn();root.after(0,lambda:complete(True,ok_text,after))
            except Exception as e:
                msg=str(e) if isinstance(e,(RuntimeError,ValueError)) else 'Operation failed. Check configuration.'
                root.after(0,lambda:complete(False,msg))
        threading.Thread(target=run,daemon=True).start()
    def test():
        try:v=collect()
        except ValueError as e:status.set(str(e));return
        def fn():
            r=subprocess.run([str(PY),'-c','from shared.model_adapter import get_model; get_model().test_connection()'],cwd=APP,env=service_env('mystery',v,DATA),timeout=80,**options())
            if r.returncode:raise RuntimeError('Key test failed. Check provider, model and key.')
        work(fn,'Model connection succeeded.',lambda:state.update(tested=(v['provider'],v['model'],v['key'],v['base'])))
    def play():
        if children:webbrowser.open('http://localhost:3100');return
        try:v=collect()
        except ValueError as e:status.set(str(e));return
        identity=(v['provider'],v['model'],v['key'],v['base'])
        saved=tuple(current.get(k,'') for k in ('provider','model','key','base'))
        if state['tested']!=identity and identity!=saved:status.set('Test your model key first.');return
        def fn():save_settings(v);launch(v,DATA,children)
        work(fn,'Arcade running. Closing this launcher stops all five services.',lambda:webbrowser.open('http://localhost:3100'))
    test_button=ttk.Button(buttons,text='Test key',command=test);test_button.pack(side='left');play_button=ttk.Button(buttons,text='Start arcade',command=play);play_button.pack(side='left',padx=8)
    def close():
        if state['busy']:status.set('Startup/key test is still in progress.');return
        stop(children);root.destroy()
    ttk.Button(buttons,text='Stop & exit',command=close).pack(side='right');root.protocol('WM_DELETE_WINDOW',close);root.mainloop()
if __name__=='__main__':
    if '--smoke' in sys.argv:smoke()
    else:gui()
