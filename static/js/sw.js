/* Service Worker PWA RinoChat V2.3 — Cache shell, page hors-ligne et Web Push */
const CACHE_NAME = "rinochat-v2-shell";
const SHELL_URLS = ["/offline/", "/static/css/base.css", "/static/img/logo.svg", "/static/img/favicon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request).catch(() => caches.match("/offline/"))
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => cached || fetch(event.request))
  );
});

self.addEventListener("push", (event) => {
  const data = event.data ? event.data.json() : { title: "RinoChat", body: "Nouveau message reçu." };
  event.waitUntil(
    self.registration.showNotification(data.title || "RinoChat", {
      body: data.body || "",
      icon: "/static/img/logo.svg",
      badge: "/static/img/favicon.svg",
      data: { url: data.url || "/chat/" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "/chat/";
  event.waitUntil(clients.openWindow(targetUrl));
});
