/* Live scoring: pure functions, no page code. L = live state of every player, built from FPL's live and fixtures feeds. */
function liveState(live,fixtures){
  const fx=new Map(fixtures.map(f=>[f.id,f])),byTeam={},L=new Map(),prov=new Map();
  for(const f of fixtures)for(const t of [f.team_h,f.team_a])(byTeam[t]=byTeam[t]||[]).push(f);
  const given=new Set();for(const e of live.elements)for(const x of e.explain)if(x.stats.some(s=>s.identifier=='bonus'&&s.points))given.add(x.fixture);
  for(const f of fixtures){                                   // project bonus from the bonus point scores until FPL adds it
    if(!f.started||given.has(f.id))continue;const b=(f.stats.find(s=>s.identifier=='bps')||{h:[],a:[]}),all=[...b.h,...b.a].filter(x=>x.value>0).sort((x,y)=>y.value-x.value);
    if(!all.length)continue;for(const x of all){const better=all.filter(y=>y.value>x.value).length;if(better>2)break;prov.set(x.element,(prov.get(x.element)||0)+(3-better))}}
  for(const e of live.elements){const n=prov.get(e.id)||0,st={};for(const x of e.explain)for(const s of x.stats)if(s.points&&s.identifier!='minutes'){st[s.identifier]=st[s.identifier]||[0,0];st[s.identifier][0]+=s.value;st[s.identifier][1]+=s.points}
    if(n)st.bonus=[n,n];L.set(e.id,{pts:e.stats.total_points+n,min:e.stats.minutes,st,prov:n,fx:e.explain.map(x=>x.fixture)})}
  L.teams=byTeam;L.fixtures=fixtures;return L}
const phase=fs=>!fs||!fs.length?'none':fs.some(f=>f.started&&!f.finished_provisional&&!f.finished)?'live':fs.every(f=>f.finished_provisional||f.finished)?'done':fs.some(f=>f.started)?'part':'soon';
/* Score one manager. team(id) gives a player's FPL team number, pos(id) 0 GK, 1 DEF, 2 MID, 3 FWD. */
function scoreTeam(pk,L,team,pos){
  const P=[...pk.picks].sort((a,b)=>a.position-b.position).map(p=>({id:p.element,m:p.multiplier,c:p.is_captain,v:p.is_vice_captain,at:p.position})),g=i=>L.get(i)||{pts:0,min:0},ph=i=>phase(L.teams[team(i)]),out=i=>{const x=ph(i);return g(i).min==0&&(x=='done'||x=='none')},subs=[];
  const cap=P.find(p=>p.m>1),vice=P.find(p=>p.v);if(cap&&vice&&vice!==cap&&out(cap.id)&&!out(vice.id)&&vice.m){vice.m=cap.m;cap.m=1}
  if(pk.active_chip!='bboost'&&!(pk.automatic_subs||[]).length){const on=()=>P.filter(p=>p.m>0),bench=P.filter(p=>p.m==0);
    for(const o of P.filter(p=>p.m>0&&out(p.id))){for(const b of bench){if(b.m||b.used||g(b.id).min==0)continue;const a=pos(o.id),z=pos(b.id);if((a==0)!=(z==0))continue;const n=[0,0,0,0];on().forEach(p=>{if(p!==o)n[pos(p.id)]++});n[z]++;if(n[1]<3||n[2]<2||n[3]<1)continue;b.m=1;o.m=0;b.used=o.used=true;subs.push([o.id,b.id]);break}}}
  let pts=0,left=0,now=0;for(const p of P)if(p.m){pts+=p.m*g(p.id).pts;const x=ph(p.id);if(x=='soon'||x=='part')left++;if(x=='live')now++}
  return{pts,left,now,subs,mult:new Map(P.map(p=>[p.id,p.m])),picks:P,hit:pk.entry_history.event_transfers_cost||0,prev:pk.entry_history.total_points-pk.entry_history.points+(pk.entry_history.event_transfers_cost||0),chip:pk.active_chip}}
/* League table. blocks = groups of managers with consecutive ranks; ranks are recalculated inside each block. */
function rankLeague(ms){const by={};for(const m of ms)(by[m.block]=by[m.block]||[]).push(m);
  for(const b of Object.values(by)){const s=Math.min(...b.map(m=>m.block)),put=(k,f)=>{const o=[...b].sort((x,y)=>f(y)-f(x)||x.rank-y.rank);o.forEach((m,i)=>{m[k]=i&&f(o[i-1])==f(m)?o[i-1][k]:s+i})};put('was',m=>m.sc.prev);put('live',m=>m.total)}return ms}
/* How each player moves you against a group of rivals: your multiplier minus theirs on average. */
function swingTable(me,rivals,L){const n=rivals.length||1,own=new Map(),eo=new Map();
  for(const r of rivals)for(const p of r.sc.picks){own.set(p.id,(own.get(p.id)||0)+1);const m=r.sc.mult.get(p.id);if(m)eo.set(p.id,(eo.get(p.id)||0)+m)}
  const ids=new Set([...own.keys(),...(me?me.sc.picks.map(p=>p.id):[])]);
  return[...ids].map(id=>{const m=me?me.sc.mult.get(id)||0:0,e=(eo.get(id)||0)/n,pts=(L.get(id)||{pts:0}).pts;return{id,mine:m,has:!!(me&&me.sc.mult.has(id)),own:(own.get(id)||0)/n,eo:e,gap:m-e,pts,swing:(m-e)*pts}})}
if(typeof module!=='undefined')module.exports={liveState,scoreTeam,rankLeague,swingTable,phase};
