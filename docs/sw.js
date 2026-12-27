// Prvo mreža (svježe cijene), a bez veze zadnje spremljeno.
const C='cijene-7',F=['./','index.html','manifest.webmanifest','cijene-192.png','data/zupanije.json'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(F)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!=C&&x!='pracenje').map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!='GET'||new URL(r.url).origin!=location.origin)return;
 e.respondWith(fetch(r).then(o=>{if(o.ok){const k=o.clone();caches.open(C).then(c=>c.put(r,k))}return o}).catch(()=>caches.match(r,{ignoreSearch:true})))});
// Provjera praćenih cijena u pozadini; kad i koliko često, odlučuje Android.
async function provjeri(){
 const k=await caches.open('pracenje'),o=await k.match('popis').then(r=>r&&r.json());if(!o)return;
 const id=Object.keys(o.cilj);if(!id.length)return;
 const uzmi=f=>fetch(`data/${o.zup}/${f}.json`,{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}),[m,p,v]=await Promise.all(['meta','proizvodi','vrste'].map(uzmi));
 const ok=c=>!o.bez.includes(+c)&&m.imaZona[c][o.zona],naj=l=>l.filter(x=>x[0]!=null&&ok(x[1])).sort((a,b)=>a[0]-b[0])[0];
 const javi=await k.match('javljeno').then(r=>r?r.json():{}),novo={};
 for(const i of id){const [cilj,ime]=o.cilj[i],e=i.slice(2);let n;
  if(i[0]=='v'){const x=v.find(x=>x[0]==e);n=x&&naj(Object.entries(x[5][o.zona]||{}).map(([c,l])=>[l[0][0],c]))}
  else{const x=p.find(x=>x[0]==e);n=x&&naj(Object.entries(x[5]).map(([c,y])=>[Array.isArray(y)?y[o.zona]:y,c]))}
  if(!n||n[0]>cilj+.001)continue;novo[i]=n[0];if(javi[i]!=null&&javi[i]<=n[0])continue;
  await self.registration.showNotification(ime,{body:`Pala je na ${n[0].toFixed(2).replace('.',',')} € u lancu ${m.lanci[n[1]]}.`,icon:'cijene-192.png',badge:'cijene-192.png',tag:i})}
 await k.put('javljeno',new Response(JSON.stringify(novo)))}
self.addEventListener('periodicsync',e=>{if(e.tag=='cijene')e.waitUntil(provjeri())});
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:'window'}).then(l=>l[0]?l[0].focus():self.clients.openWindow('./')))});
