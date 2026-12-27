const CACHE='kbyg-shell-v7';const SHELL=['./','./index.html','./methodology.html','./methodology.js','./agency-links.json','./styles.css','./app.js','./core.js','./surf-candidates.js','./map.js','./california.js','./assets/type/fraunces.ttf','./assets/type/atkinsonhyperlegiblenext.ttf','./manifest.webmanifest','./assets/icon-192.png','./assets/icon-512.png','./assets/malibu-wave.jpg','./assets/creator.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
  // Data is always network-first and never silently served from cache.
  if(u.pathname.includes('/dataset/'))return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(e.request,copy));}return r;}).catch(()=>caches.match(e.request).then(r=>r||Response.error())));
});
