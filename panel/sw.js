// Lumos panel service worker: cache-first shell for poor connections,
// network-first panel.json so state stays fresh when there is signal.
const CACHE = "lumos-panel-v1";
const SHELL = ["./", "index.html", "style.css", "app.js",
  "manifest.webmanifest", "favicon.png", "icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) =>
    Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.endsWith("panel.json")) {
    event.respondWith(fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((c) => c.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request)));
    return;
  }
  event.respondWith(caches.match(event.request)
    .then((cached) => cached || fetch(event.request)));
});
