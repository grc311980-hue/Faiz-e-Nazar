// فیضِ نظر: بغیر انٹرنیٹ کھلنے کی سہولت
// انٹرنیٹ ہو تو ہمیشہ تازہ ایپ، نہ ہو تو موبائل میں محفوظ کاپی
const CACHE = "faiz-v31";
const KALAM = "faiz-kalam";   // محفوظ کیے ہوئے کلام کے صفحے
const FILES = ["./", "manifest.webmanifest", "icon-192.png", "icon-512.png"];
const FONT_CSS = "https://fonts.googleapis.com/css2?family=Gulzar&family=Noto+Nastaliq+Urdu:wght@400;700&display=swap";

async function saveFonts(cache){
 const css = await fetch(FONT_CSS);
 if(!css.ok) return;
 const text = await css.clone().text();
 await cache.put(FONT_CSS, css);
 const urls = [...text.matchAll(/url\((https:[^)]+)\)/g)].map(m => m[1]);
 await Promise.allSettled(urls.map(u => cache.add(u)));
}

self.addEventListener("install", e => {
 e.waitUntil((async () => {
  const cache = await caches.open(CACHE);
  await cache.addAll(FILES.map(f => new Request(f, {cache:"reload"})));
  await saveFonts(cache).catch(() => {});
  await cache.add("kalam/index.json").catch(() => {});
  await self.skipWaiting();
 })());
});

self.addEventListener("activate", e => {
 e.waitUntil((async () => {
  for(const name of await caches.keys())
   if(name.startsWith("faiz-") && name !== CACHE && name !== KALAM) await caches.delete(name);
  await self.clients.claim();
 })());
});

self.addEventListener("fetch", e => {
 const req = e.request, url = new URL(req.url);
 if(req.method !== "GET") return;
 const own = url.origin === location.origin;
 const font = /^fonts\.(googleapis|gstatic)\.com$/.test(url.hostname);
 if(!own && !font) return; // Google Drive وغیرہ کو نہیں چھیڑنا

 if(req.mode === "navigate"){
  const fresh = fetch(req.url, {cache:"no-cache"}).then(async res => {
   if(!res.ok) throw new Error("HTTP " + res.status);
   const cache = await caches.open(CACHE);
   await cache.put("./", res.clone());
   return res;
  });
  e.waitUntil(fresh.catch(() => {}));
  e.respondWith((async () => {
   const saved = await caches.match("./");
   if(!saved) return fetch(req);
   // سست انٹرنیٹ پر 5 سیکنڈ بعد محفوظ کاپی
   const wait = new Promise(r => setTimeout(() => r(saved), 5000));
   return Promise.race([fresh.catch(() => saved), wait]);
  })());
  return;
 }

 // کلام کے صفحے: محفوظ ہو تو وہی، ورنہ لا کر محفوظ
 if(own && url.pathname.endsWith(".webp")){
  e.respondWith((async () => {
   const cache = await caches.open(KALAM);
   const saved = await cache.match(req.url);
   if(saved) return saved;
   try{
    const res = await fetch(req.url);
    if(res.ok) await cache.put(req.url, res.clone());
    return res;
   }catch(err){
    // انٹرنیٹ بند ہو تو اسی صفحے کی پرانی کاپی
    return (await cache.match(req.url, {ignoreSearch:true})) || Response.error();
   }
  })());
  return;
 }

 // کلام کی فہرست: پہلے تازہ
 if(own && url.pathname.endsWith("/kalam/index.json")){
  e.respondWith((async () => {
   const cache = await caches.open(CACHE);
   try{
    const res = await fetch(req.url, {cache:"no-cache"});
    if(res.ok) await cache.put("kalam/index.json", res.clone());
    return res;
   }catch(err){
    return (await cache.match("kalam/index.json")) || Response.error();
   }
  })());
  return;
 }

 e.respondWith((async () => {
  const saved = await caches.match(req, {ignoreVary:true});
  const fresh = fetch(req).then(async res => {
   if(res.ok) await (await caches.open(CACHE)).put(req, res.clone());
   return res;
  });
  if(saved){ e.waitUntil(fresh.catch(() => {})); return saved; }
  return fresh;
 })());
});
