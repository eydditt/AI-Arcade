"""Single-process player-build counters. Developer/Compose still use Redis."""
import threading,time
from collections import defaultdict
from gateway import config
class MemoryLimits:
    def __init__(self):self.lock=threading.Lock();self.windows={};self.daily={}
    def take(self,rule,who,member):
        cap,window=config.LIMITS[rule];now=time.time();key=(rule,who)
        with self.lock:
            # Opportunistic cleanup, including inactive accounts.
            for k,entries in list(self.windows.items()):
                entries={m:t for m,t in entries.items() if now-t<config.LIMITS[k[0]][1]}
                if entries:self.windows[k]=entries
                else:self.windows.pop(k,None)
            entries=self.windows.setdefault(key,{})
            if len(entries)>=cap:return max(1,int(window-now+min(entries.values())+.999))
            entries[member]=now;return 0
    def release(self,rule,who,member):
        with self.lock:self.windows.get((rule,who),{}).pop(member,None)
    def increment_daily(self,player,date):
        with self.lock:
            self.daily={k:v for k,v in self.daily.items() if k[1]==date};k=(player,date);self.daily[k]=self.daily.get(k,0)+1;return self.daily[k]
