/* Robots que Bucean Solos v1.5.1 — service worker offline © 2026 Héctor Valencia */
const VERSION = "v1.5.1";
const CACHE = "robots-que-bucea-solos-" + VERSION;
const SHELL = [
  ".", "index.html", "descarga.html", "privacidad.html", "terminos.html",
  "eliminacion-datos.html", "fuentes.html", "manifest.webmanifest",
  "js/auth-config.js", "js/server-config.js",
  "icons/icon-192.png", "icons/icon-512.png", "icons/maskable-512.png",
  "icons/apple-touch-icon.png",
  "img/hero-robot.jpg", "img/fondo-profundo.jpg", "img/tampico-golfo.jpg"
];

self.addEventListener("install", event => {
  /* No skipWaiting automático: la app avisa «hay versión nueva» y la persona toca actualizar. */
  event.waitUntil(
    caches.open(CACHE)
      .then(cache => cache.addAll(SHELL))
      .catch(() => caches.open(CACHE).then(cache => cache.add("index.html")))
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", event => {
  if (event.data === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;
  /* Datos propios (data.json): red primero para frescura, caché sin internet. */
  if (url.origin === location.origin && (url.pathname.endsWith("/data.json")||url.pathname.endsWith("/historico.json")||url.pathname.endsWith("/huracanes.json"))) {
    event.respondWith(
      fetch(event.request)
        .then(res => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then(cache => cache.put(event.request, copy));
          }
          return res;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }
  /* Consultas públicas a terceros (Argo/puentes/Google/Facebook): red directa, sin caché. */
  if (url.origin !== location.origin) return;
  /* App: caché primero, red de respaldo; navegación sin red -> index. */
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then(cached =>
      cached || fetch(event.request)
        .then(res => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then(cache => cache.put(event.request, copy));
          }
          return res;
        })
        .catch(() => event.request.mode === "navigate" ? caches.match("index.html") : Response.error())
    )
  );
});
