const CACHE_NAME = "kassanazorat-v2";
const ASSETS = ["/", "/static/tokens.css", "/static/styles.css", "/static/i18n.js", "/static/api.js", "/static/app.js"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).catch(() => null)
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET" || event.request.url.includes("/api/")) return;
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});

self.addEventListener("push", (event) => {
  const data = event.data ? event.data.json() : { title: "KassaNazorat", body: "Yangi signal" };
  event.waitUntil(
    self.registration.showNotification(data.title, { body: data.body })
  );
});
