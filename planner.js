/* Transfer planner. Works out who to buy and sell in each of the next H gameweeks, and when to save a transfer.
   Runs in the background (web worker) so the page stays responsive.
   Objective: lineup points with captain (later weeks discounted, bench at 10%), minus 4 per extra transfer,
   plus a value for each free transfer still saved at the end. */
const LO=[0,2,7,12,15];                                   // squad slots: 2 GK, 5 DEF, 5 MID, 3 FWD
function planTransfers(q){
  const {players,squad,bank,ft,H,disc,ftv,skip=[],hits=true}=q,own=new Map(squad.map(s=>[s.id,s.sell])),n=players.length;
  const pos=players.map(p=>p.p),club=players.map(p=>p.t),cost=players.map(p=>p.c),ix=new Map(players.map((p,i)=>[p.id,i]));
  const W=[...Array(H)].map((_,w)=>skip.includes(w)?0:Math.pow(disc,w)),X=new Float64Array(n*H),R=new Float64Array(n*(H+1)); // R = points from week w on
  for(let i=0;i<n;i++)for(let w=H-1;w>=0;w--){X[i*H+w]=players[i].x[w]*W[w];R[i*(H+1)+w]=R[i*(H+1)+w+1]+X[i*H+w]}
  const tot=i=>R[i*(H+1)],pool=[[],[],[],[]];
  for(let k=0;k<4;k++){const a=[...Array(n).keys()].filter(i=>pos[i]==k&&tot(i)>0),s=new Set(),add=(f,m)=>[...a].sort((x,y)=>f(y)-f(x)).slice(0,m).forEach(i=>s.add(i));
    add(tot,k?16:8);add(i=>tot(i)/cost[i],7);add(i=>tot(i)-.12*cost[i],8);for(let w=0;w<H;w++)add(i=>X[i*H+w],3);if(H>2)add(i=>R[i*(H+1)+(H>>1)],6);add(i=>-cost[i]+tot(i)*.01,2);pool[k]=[...s]}
  const b=new Float64Array(7);
  function L(s,w){                                         // best 11 plus captain plus 10% of the bench
    let sm=0,mx=0;const v=i=>X[s[i]*H+w];
    const g0=v(0),g1=v(1),g=g0>g1?g0:g1;sm=g0+g1;mx=g;let xi=g,r=0;
    for(let k=1;k<4;k++){const a=LO[k],m=LO[k+1]-a,t=[];for(let i=0;i<m;i++){const y=v(a+i);sm+=y;let j=i;while(j>0&&t[j-1]<y){t[j]=t[j-1];j--}t[j]=y}
      if(t[0]>mx)mx=t[0];const base=4-k;for(let i=0;i<m;i++)if(i<base)xi+=t[i];else b[r++]=t[i]}
    b.sort();xi+=b[6]+b[5]+b[4]+b[3];return xi+mx+.1*(sm-xi)}
  const fut=(s,w)=>{let t=0;for(let u=w;u<H;u++)if(W[u])t+=L(s,u);return t};
  const start=[];for(let k=0;k<4;k++)squad.map(z=>ix.get(z.id)).filter(i=>pos[i]==k).forEach(i=>start.push(i));
  const sellOf=(st,i)=>st.orig.has(i)?own.get(players[i].id):cost[i],keyOf=s=>[...s].sort((a,b)=>a-b).join();
  function expand(st,w,width){                              // one more swap this week
    const cc={},out=[];for(const i of st.s)cc[club[i]]=(cc[club[i]]||0)+1;const inn=new Set(st.mv.map(m=>m[1])),gone=new Set(st.mv.map(m=>m[0]));
    for(let a=0;a<15;a++){const o=st.s[a];if(inn.has(o))continue;const so=sellOf(st,o);for(const j of pool[pos[o]]){if(gone.has(j)||st.s.includes(j))continue;const bk=st.bank+so-cost[j];if(bk<-45)continue;if((cc[club[j]]||0)-(club[o]==club[j]?1:0)>=3)continue;
      out.push([R[j*(H+1)+w]-R[o*(H+1)+w],a,j,bk,so])}}
    out.sort((x,y)=>y[0]-x[0]);const pick=out.slice(0,34),rest=out.slice(34).filter(o=>o[3]>st.bank+4).slice(0,8);
    return pick.concat(rest).map(([,a,j,bk,so])=>{const s=[...st.s],o=s[a];s[a]=j;const orig=new Set(st.orig);orig.delete(o);return{...st,s,bank:bk,orig,mv:[...st.mv,[o,j,so,cost[j]]],f:fut(s,w)}})}
  const trim=(a,m)=>{const seen=new Set(),r=[];a.sort((x,y)=>y.f-x.f);for(const s of a){const k=keyOf(s.s);if(seen.has(k))continue;seen.add(k);r.push(s);if(r.length>=m)break}return r};
  const phi=(f,w)=>(f-1)*(w>=H?ftv:Math.max(ftv,1.2));
  let groups=[[{s:start,bank,ft,acc:0,pts:0,orig:new Set(start),mv:[],log:[],f:0}]];
  for(let w=0;w<H;w++){const next=[];
    groups.forEach((G,gi)=>{for(const st of G){let layer=[{...st,mv:[],f:fut(st.s,w)}];const maxK=skip.includes(w)?0:Math.min(5,st.ft+(hits?(w?1:2):0));
        for(let k=0;k<=maxK;k++){if(k){const kids=[];for(const s of layer)kids.push(...expand(s,w));const ok=trim(kids.filter(s=>s.bank>=0),w?5:9),neg=trim(kids.filter(s=>s.bank<0),w?3:6);layer=ok.concat(neg)}
          const hit=4*Math.max(0,k-st.ft),nf=skip.includes(w)?st.ft:Math.min(5,Math.max(0,st.ft-k)+1);
          for(const s of layer){if(s.bank<0)continue;const l=W[w]?L(s.s,w):0;const ns={...s,mv:[],ft:nf,acc:st.acc+l-hit,log:[...st.log,{w,ft:st.ft,k,hit,moves:s.mv,bank:s.bank,next:nf}]};ns.v=ns.acc+fut(s.s,w+1)+phi(nf,w+1);const g=w?gi:k;(next[g]=next[g]||[]).push(ns)}
          if(!layer.length)break}}});
    groups=next.map(G=>{const by={};(G||[]).sort((a,b)=>b.v-a.v);const seen=new Set(),r=[];for(const s of G||[]){const k=keyOf(s.s)+'|'+s.ft;if(seen.has(k))continue;by[s.ft]=(by[s.ft]||0)+1;if(by[s.ft]>(H>5?3:4)||r.length>=9)continue;seen.add(k);r.push(s)}return r})}
  // same plan with no transfers at all, for comparison
  let sf=ft;for(let w=0;w<H;w++)if(!skip.includes(w))sf=Math.min(5,sf+1);const idle=fut(start,0),P=i=>players[i].id;
  const options=groups.map((G,k)=>{const s=G[0];if(!s)return null;return{k,gain:s.acc-idle,left:s.ft,saved:ftv*(s.ft-1),total:s.acc-idle+ftv*(s.ft-sf),weeks:s.log.map(l=>({...l,moves:l.moves.map(m=>[P(m[0]),P(m[1]),m[2],m[3]])}))}});
  let best=0;options.forEach((o,k)=>{if(o&&o.total>options[best].total+.5)best=k});
  return{options,best,idleLeft:sf,idle}}
if(typeof self!=='undefined'&&typeof window==='undefined'&&typeof module==='undefined')self.onmessage=e=>self.postMessage({key:e.data.key,r:planTransfers(e.data.q)});
if(typeof module!=='undefined')module.exports={planTransfers};
