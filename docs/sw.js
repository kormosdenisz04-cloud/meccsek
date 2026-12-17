"use strict";
// Először a hálózat, 5 másodperc után vagy net nélkül az utoljára mentett változat.
const CACHE = "meccsek-1";
const FILES = ["./", "app.js", "matches.json", "manifest.webmanifest", "icons/icon-192.png"];

self.addEventListener("install", (e) => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k.startsWith("meccsek-")).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  const fresh = fetch(e.request).then(async (r) => {
    if (r.ok) await (await caches.open(CACHE)).put(e.request, r.clone());
    return r;
  });
  e.waitUntil(fresh.catch(() => {}));
  const saved = () => caches.match(e.request, { ignoreSearch: true });
  e.respondWith(Promise.race([
    fresh.then(async (r) => (r.ok ? r : (await saved()) || r)),
    new Promise((ok) => setTimeout(ok, 5000)).then(saved).then((r) => r || fresh),
  ]).catch(async () => (await saved()) || Response.error()));
});
