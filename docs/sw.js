// Prvo mreža (svježe cijene), a bez veze zadnje spremljeno.
const C='cijene-1',F=['./','index.html','manifest.webmanifest','ikona-192.png','data/meta.json','data/vrste.json','data/proizvodi.json'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(F)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!=C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!='GET'||new URL(r.url).origin!=location.origin)return;
 e.respondWith(fetch(r).then(o=>{if(o.ok){const k=o.clone();caches.open(C).then(c=>c.put(r,k))}return o}).catch(()=>caches.match(r,{ignoreSearch:true})))});
