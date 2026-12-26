/* fpl-relay: read-only relay for the public FPL API, so the planner page can read live data.
   Only the paths below are passed on, only GET, and only the planner's own address may read the answers. */
const SITE='https://ustazkedir.github.io';
const PATHS=[[/^event-status\/$/,30],[/^fixtures\/$/,25],[/^event\/\d{1,2}\/live\/$/,25],[/^entry\/\d+\/$/,60],[/^entry\/\d+\/(history|transfers)\/$/,120],[/^entry\/\d+\/event\/\d{1,2}\/picks\/$/,120],[/^leagues-(classic|h2h)\/\d+\/standings\/$/,60]];
export default {
  async fetch(request) {
    const url=new URL(request.url),path=url.pathname.slice(1),rule=PATHS.find(r=>r[0].test(path)),head={'Access-Control-Allow-Origin':SITE,'Content-Type':'application/json','X-Content-Type-Options':'nosniff'};
    if(request.method!=='GET'||!rule)return new Response('{"error":"not available"}',{status:404,headers:head});
    const query=new URLSearchParams();for(const k of ['event','page_standings'])if(/^\d{1,5}$/.test(url.searchParams.get(k)||''))query.set(k,url.searchParams.get(k));
    const r=await fetch('https://fantasy.premierleague.com/api/'+path+(query.size?'?'+query:''),{headers:{'User-Agent':'Mozilla/5.0 (ustaz-fpl-planner)'},cf:{cacheTtl:rule[1],cacheEverything:true}});
    return new Response(r.body,{status:r.status,headers:{...head,'Cache-Control':r.ok?'public, max-age='+rule[1]:'no-store'}});
  }
};
