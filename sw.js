/* Basic offline support: the app shell is cached when installed, and every other file from this site is
   kept after it is first fetched. Pages and data always try the network first, so updates show straight away. */
const CACHE='walkies-v2';
const SHELL=['./','index.html','manifest.webmanifest','icons/icon-192.png','icons/icon-512.png','vendor/maplibre-gl.js','vendor/maplibre-gl.css','vendor/pmtiles.js','vendor/basemaps.js','vendor/tide-predictor.js'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n!==CACHE).map(n=>caches.delete(n)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);
 /* only this site's own files; the map file is read in ranges, so leave it to the browser */
 if(r.method!=='GET'||u.origin!==location.origin||r.headers.has('range'))return;
 e.respondWith(fetch(r,{cache:'no-cache'}).then(res=>{if(res.ok&&res.status===200){const copy=res.clone();caches.open(CACHE).then(c=>c.put(r,copy))}return res})
  .catch(()=>caches.match(r).then(m=>m||(r.mode==='navigate'?caches.match('index.html'):Response.error()))))});
