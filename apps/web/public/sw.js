// Offline support. The site's own pages and assets: pre-cache the shell, then stale-while-revalidate.
// The course from the API (lessons, plan, drawings): network first so a new lesson shows at once, the last answer
// when offline. The API's origin comes in the registration URL (?api=…). Bump VERSION to drop old caches.
const VERSION = "v7";
const CACHE = `free-english-${VERSION}`;
const SHELL = ["/", "/leccion/", "/repasar/", "/manifest.webmanifest", "/icon.svg"];
const API = new URL(self.location.href).searchParams.get("api") || "";
const API_ORIGIN = API ? new URL(API).origin : "";
const COURSE = /^\/(lessons|curriculum|pictograms)(\/|$)/;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);

  if (API_ORIGIN && url.origin === API_ORIGIN && COURSE.test(url.pathname)) {
    event.respondWith(
      caches.open(CACHE).then((cache) =>
        fetch(request)
          .then((response) => {
            if (response.ok) cache.put(request, response.clone());
            return response;
          })
          .catch(async () => (await cache.match(request)) ?? Response.error()),
      ),
    );
    return;
  }

  if (url.origin !== self.location.origin) return;
  event.respondWith(
    caches.open(CACHE).then(async (cache) => {
      // /leccion/?id=… is one page whatever the id: any cached copy will do offline.
      const cached = (await cache.match(request)) ?? (url.pathname === "/leccion/" ? await cache.match("/leccion/") : undefined);
      const network = fetch(request)
        .then((response) => {
          if (response.ok) cache.put(request, response.clone());
          return response;
        })
        .catch(() => cached ?? cache.match("/"));
      return cached ?? network;
    }),
  );
});
