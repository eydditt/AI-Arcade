from pathlib import Path
p=Path('frontend/app/app.vue')
if not p.exists(): raise SystemExit('Run from X:\\')
s=p.read_text(encoding='utf-8')
if 'GAMEPLAY_V2' in s: raise SystemExit('Already installed')
backup=p.with_name('app.vue.pre-gameplay.bak')
# Preserve all existing API calls; insert local interaction layer.
code=r'''
// GAMEPLAY_V2
const hero=ref({x:50,y:82}), focusTarget=ref(''), prep=ref(0), heat=ref(50), heatHits=ref(0), miniNote=ref(''), reveal=ref(''), streak=ref(0)
const pantry=['rice','carrot','onion','tomato','chicken','potato','egg','mushroom','garlic','broccoli','tofu','pepper']
const spots=computed(()=>{const c=state.value?.case;if(!c)return [];return [...c.suspects.map((v,i)=>({id:v.id,name:v.name,kind:'suspect',x:12+i*19,y:24})),...c.rooms.map((v,i)=>({id:v.id,name:v.name,kind:'room',x:15+i*23,y:62}))]})
const nearest=computed(()=>spots.value.reduce((a,b)=>Math.hypot(b.x-hero.value.x,b.y-hero.value.y)<Math.hypot((a?.x??999)-hero.value.x,(a?.y??999)-hero.value.y)?b:a,null))
function moveHero(dx,dy){hero.value={x:Math.max(5,Math.min(95,hero.value.x+dx)),y:Math.max(10,Math.min(92,hero.value.y+dy))}}
function interactSpot(t){if(!t||busy.value||state.value?.pending||state.value?.status!=='playing')return;focusTarget.value=t.name;if(t.kind==='room'){room.value=t.id;action('search',{room:t.id})}else{suspect.value=t.id;nextTick(()=>document.querySelector('textarea[maxlength="400"]')?.focus())}}
function activateNearest(){const t=nearest.value;if(t&&Math.hypot(t.x-hero.value.x,t.y-hero.value.y)<24)interactSpot(t);else focusTarget.value='Move closer to a suspect or room.'}
function toggleIngredient(v){const a=split(ingredients.value);ingredients.value=(a.includes(v)?a.filter(x=>x!==v):[...a,v]).join(', ')}
function chop(){prep.value=Math.min(10,prep.value+1);miniNote.value=prep.value===10?'Prep complete!':'Chop! '+prep.value+'/10'}
function heatTap(){if(heat.value>=38&&heat.value<=62){heatHits.value++;miniNote.value='Perfect heat! '+heatHits.value+' hits'}else miniNote.value='Too hot or cold! Try the green zone.'}
let heatClock
function arcadeKey(e){if(['INPUT','TEXTAREA','SELECT','BUTTON'].includes(e.target?.tagName)||e.ctrlKey||e.metaKey||e.altKey||!state.value||busy.value)return;const k=e.key.toLowerCase();if(selected.value?.id==='mystery'&&state.value.status==='playing'&&!state.value.pending){const d={w:[0,-6],a:[-6,0],s:[0,6],d:[6,0],arrowup:[0,-6],arrowleft:[-6,0],arrowdown:[0,6],arrowright:[6,0]}[k];if(d){e.preventDefault();moveHero(...d)}else if(k==='e'){e.preventDefault();activateNearest()}}else if(selected.value?.id==='quiz'&&state.value.status==='playing'){const i='abcd'.indexOf(k);const n='1234'.indexOf(k);if(k.length===1&&(i>=0||n>=0)){e.preventDefault();action('answer',{pick:i>=0?i:n,round:state.value.round})}}}
onMounted(()=>{window.addEventListener('keydown',arcadeKey);heatClock=setInterval(()=>{heat.value=Math.round(50+48*Math.sin(Date.now()/420))},100)})
onBeforeUnmount(()=>{window.removeEventListener('keydown',arcadeKey);clearInterval(heatClock)})
watch(()=>state.value?.id,()=>{hero.value={x:50,y:82};prep.value=0;heatHits.value=0;miniNote.value='';focusTarget.value='';reveal.value='';streak.value=0})
watch(()=>state.value?.scoreboard?.player,(v,old)=>{if(v==null||old==null||!selected.value||selected.value.id!=='quiz')return;streak.value=v>old?streak.value+1:0;reveal.value=v>old?'CORRECT! '+streak.value+' streak':'NO POINT — next challenge! '})
'''
mapui=r'''<section v-if="state.status==='playing'&&!state.pending" class="interactive-board"><h3>EXPLORE THE MANSION</h3><p class="gamehint">WASD / arrows to move • E to interact • or tap a room or suspect.</p><div class="mansion-map" tabindex="0" aria-label="Mansion map"><div class="map-rug"></div><button v-for="t in spots" :key="t.kind+t.id" :class="['map-node',t.kind]" :style="{left:t.x+'%',top:t.y+'%'}" :disabled="busy" @click="hero={x:t.x,y:Math.min(92,t.y+12)};interactSpot(t)"><span>{{t.kind==='room'?'▣':'◆'}}</span><small>{{t.name}}</small></button><div class="map-hero" :style="{left:hero.x+'%',top:hero.y+'%'}"><span>🕵</span><small>YOU</small></div></div><div class="actions"><button @click="moveHero(-6,0)">←</button><button @click="moveHero(0,-6)">↑</button><button @click="moveHero(0,6)">↓</button><button @click="moveHero(6,0)">→</button><button @click="activateNearest" :disabled="busy">E · Interact</button></div><p class="gamehint">{{focusTarget||'Find a suspect or search a room.'}}</p></section>'''
kitchenui=r'''<section class="interactive-board"><h3>OPEN THE FRIDGE</h3><div class="pantry-grid"><button v-for="v in pantry" :key="v" :class="{chosen:split(ingredients).includes(v)}" @click="toggleIngredient(v)" type="button">{{v}} <b>{{split(ingredients).includes(v)?'✓':'+'}}</b></button></div><h3>PREP STATION</h3><p class="gamehint">Optional arcade challenge — does not change official recipe score.</p><div class="meter"><i :style="{width:prep*10+'%'}"></i></div><button @click="chop" :disabled="prep===10">CHOP · {{prep}} / 10</button><h3>HEAT CONTROL</h3><div class="heat-track"><i :style="{left:heat+'%'}"></i></div><button @click="heatTap">LOCK HEAT · {{heatHits}} hits</button><p role="status">{{miniNote}}</p></section>'''
quizui=r'''<div class="interactive-board quiz-live"><div class="status"><b>LIVE SHOW</b><span>{{streak}} answer streak</span></div><div class="meter"><i :style="{width:Math.min(100,seconds/30*100)+'%'}"></i></div><p class="gamehint">Keys A–D or 1–4 to answer.</p><p v-if="reveal" class="quiz-reveal" role="status">{{reveal}}</p></div>'''
def insert(anchor,extra):
 global s
 if s.count(anchor)!=1: raise SystemExit('Unexpected frontend version: '+anchor[:60])
 s=s.replace(anchor,anchor+extra,1)
insert('</script>', '')
s=s.replace('</script>',code+'\n</script>',1)
insert('<h2>{{state.case.title}}</h2>',mapui)
insert('<div v-if="state.status===\'ready\'">',kitchenui)
insert('<template v-if="state.status===\'playing\'"><div class="status"><b>Round {{state.round+1}} / 5</b><span class="pill">{{seconds}}s</span></div>',quizui)
css=r'''
.interactive-board{padding:14px;border:2px solid #776493;background:#100f21;margin:14px 0}.interactive-board h3{color:#f1cd76;font-size:14px;letter-spacing:1px}.gamehint{font-size:12px;color:#c0b4d5}.mansion-map{height:300px;position:relative;background:repeating-linear-gradient(90deg,#352c43 0 30px,#3c3048 30px 32px);border:5px solid #776493;overflow:hidden}.map-rug{position:absolute;inset:39% 5% 26%;background:#57304c;border:3px solid #9e6a75}.map-node,.map-hero{position:absolute;transform:translate(-50%,-50%);text-align:center;padding:4px;line-height:1.15;min-width:0;box-shadow:none}.map-node:hover:not(:disabled){transform:translate(-50%,-50%);filter:brightness(1.4)}.map-node span,.map-hero span{display:block;font-size:25px;color:#f1cd76}.map-node small,.map-hero small{font-size:9px;display:block;max-width:75px;overflow-wrap:anywhere}.map-node.suspect{background:#3a2857}.map-node.room{background:#354a4b}.map-hero{pointer-events:none;transition:left .08s linear,top .08s linear;z-index:2;background:#21192c;border:2px solid #f1cd76}.map-hero small{color:#f1cd76}.pantry-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:6px}.pantry-grid button{font-size:12px;padding:8px}.pantry-grid .chosen{background:#284b3c;border-color:#88d4a6;color:#dcffe5}.meter,.heat-track{height:18px;border:2px solid #776493;background:#262039;position:relative;margin:10px 0;overflow:hidden}.meter i{display:block;height:100%;background:#f1cd76;transition:width .2s}.heat-track{background:linear-gradient(90deg,#4a84c3 0 38%,#65b486 38% 62%,#bd4f59 62%)}.heat-track i{position:absolute;top:0;bottom:0;width:5px;background:white;transform:translateX(-50%)}.quiz-reveal{color:#f1cd76;font-weight:bold;animation:reveal .3s ease}@media(max-width:600px){.map-node small{font-size:8px;max-width:48px}.map-node span{font-size:17px}.mansion-map{height:260px}}
'''
s=s.replace('</style>',css+'\n</style>',1)
backup.write_text(p.read_text(encoding='utf-8'),encoding='utf-8')
p.write_text(s,encoding='utf-8')
print('Gameplay V2 installed. Refresh browser. Backup:',backup)
