const CACHE = "librolab-v50";
const ASSETS = [
  "./",
  "./index.html",
  "./app.js",
  "./api-config.js",
  "./manifest.webmanifest",
  "./icons/librolab.svg",
  "./brand/librolab-logo.svg",
  "./three.min.js",
  "./three-scene.js",
  "./cover-wild.jpg",
  "./cover-design.jpg",
  "./cover-algorithms.jpg",
  "./cover-money.jpg"
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(key => key !== CACHE).map(key => caches.delete(key)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  if (event.request.method !== "GET") return;
  const requestUrl = new URL(event.request.url);
  if (requestUrl.origin !== self.location.origin ||
      requestUrl.pathname.includes("/api/") ||
      requestUrl.pathname.includes("/media/")) return;
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request).then(response => response || caches.match("./index.html")))
  );
});
