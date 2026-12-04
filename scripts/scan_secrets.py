"""Scan tracked content and reachable commits for local configured secret values; never print values."""
import re, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
values=[]
for line in (ROOT/'.env').read_text(encoding='utf-8').splitlines() if (ROOT/'.env').exists() else []:
    if '=' not in line or line.lstrip().startswith('#'):continue
    k,v=line.split('=',1);v=v.strip().strip('"\'')
    if ('KEY' in k.upper() or 'SECRET' in k.upper() or 'PASSWORD' in k.upper()) and len(v)>=8:values.append((k.strip(),v.encode()))
paths=git('ls-files','-z').decode().split('\0');findings=set()
for name in paths:
    if not name:continue
    p=ROOT/name
    if p.name=='.env' or p.name.endswith(('.db','.db-wal','.db-shm')):findings.add((name,'tracked runtime file'))
    if p.is_file():
        data=p.read_bytes()
        for k,v in values:
            if v in data:findings.add((name,k))
        if re.search(rb'\bsk-[A-Za-z0-9_-]{25,}',data):findings.add((name,'possible API key'))
seen=set()
for commit in git('rev-list','--all').decode().splitlines():
    for entry in git('ls-tree','-rz',commit).split(b'\0'):
        if not entry:continue
        meta,name=entry.split(b'\t',1);parts=meta.split();name=name.decode(errors='replace')
        if Path(name).name=='.env' or name.endswith(('.db','.db-wal','.db-shm')):findings.add((commit[:8]+':'+name,'history runtime file'))
        if len(parts)<3 or parts[1]!=b'blob' or parts[2] in seen:continue
        seen.add(parts[2]);data=git('cat-file','blob',parts[2].decode())
        for k,v in values:
            if v in data:findings.add((commit[:8]+':'+name,k))
        if re.search(rb'\bsk-[A-Za-z0-9_-]{25,}',data):findings.add((commit[:8]+':'+name,'possible historical API key'))
for path,kind in sorted(findings):print('REVIEW:',path,kind)
print('PASS: no matching local secrets/runtime files found' if not findings else 'FAIL: review findings before pushing')
raise SystemExit(bool(findings))
