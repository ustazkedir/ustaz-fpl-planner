/* Lets the app be installed and open without a connection. The network always comes first, so an
   installed app shows the newest version and data; the saved copy is only used when that fails.
   Live scores and leagues are never served from the saved copy. */
const NAME='fpl-planner-1',SHELL=['./','app.js','live.js','planner.js','manifest.webmanifest','icons/icon-192.png','data/model.json','data/accuracy.json','data/news.json'];
self.addEventListener('install',e=>e.waitUntil(caches.open(NAME).then(c=>Promise.all(SHELL.map(u=>c.add(new Request(u,{cache:'no-cache'})).catch(()=>{})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n.startsWith('fpl-planner-')&&n!=NAME).map(n=>caches.delete(n)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!='GET')return;
  const own=u.origin==location.origin,team=u.hostname.startsWith('fpl-relay.')&&u.pathname.startsWith('/entry/'),font=/^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);if(!own&&!team&&!font)return;
  const key=r.mode=='navigate'?new URL('./',self.registration.scope).href:r.url;                /* one saved page for every ?team= link */
  e.respondWith((async()=>{const c=await caches.open(NAME);if(font){const hit=await c.match(key);if(hit)return hit}
    try{const a=await fetch(own&&r.mode!='navigate'?new Request(r.url,{cache:'no-cache'}):r);if(a.ok)e.waitUntil(c.put(key,a.clone()));return a}
    catch(x){const hit=await c.match(key);if(hit)return hit;throw x}})())});
