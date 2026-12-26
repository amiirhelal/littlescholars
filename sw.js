const V='cq-v139';
const SHELL=['./','index.html','spellbee.html','manifest.webmanifest','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>Promise.allSettled(SHELL.map(u=>c.add(u)))).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const r=e.request;if(r.method!=='GET')return;
  const u=new URL(r.url);if(u.origin!==location.origin)return;if(/\/tts\//.test(u.pathname))return;
  const page=r.mode==='navigate'||/\.html?$/.test(u.pathname)||u.pathname.endsWith('/');
  const net=()=>fetch(r,{cache:'no-store'}).then(res=>{if(res.ok){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res});
  if(page){
    /* pages and shared links: always try the newest version first, fall back to the saved copy only when offline or slow */
    e.respondWith(Promise.race([net(),new Promise((_,no)=>setTimeout(no,3000))]).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||caches.match('index.html'))));
    return;
  }
  e.respondWith(caches.match(r,{ignoreSearch:true}).then(m=>{if(m){net().catch(()=>{});return m}return net().catch(()=>undefined)}));
});
