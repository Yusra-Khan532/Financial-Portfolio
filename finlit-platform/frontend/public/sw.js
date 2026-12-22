// Offline shell and faster repeat visits. Deliberately simple and safe:
//  - never touches /api (accounts and plan-dependent data must always come from the server),
//  - hashed build files (/assets/) are cached forever, other images/fonts revalidate in the background, pages are network-first with the last good page as the offline fallback.
const VERSION = "finlit-v2";   // bump to drop every cached file on all browsers at the next visit
const SCOPE = self.registration.scope;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/api/")) return;
  if (url.pathname.includes("/assets/")) {   // content-hashed names: the cached copy can never be out of date
    e.respondWith(caches.open(VERSION).then(async (c) => (await c.match(req)) || fetch(req).then((r) => { if (r.ok) c.put(req, r.clone()); return r; })));
  } else if (/\.(woff2?|png|svg|webp)$/.test(url.pathname)) {   // same name, content can change (logos, team photos): show the cached copy, refresh it for next time
    e.respondWith(caches.open(VERSION).then(async (c) => { const hit = await c.match(req); const net = fetch(req).then((r) => { if (r.ok) c.put(req, r.clone()); return r; }); return hit || net; }));
  } else if (req.mode === "navigate") {
    e.respondWith(fetch(req).then((r) => { if (r.ok) caches.open(VERSION).then((c) => c.put(SCOPE, r.clone())); return r; }).catch(() => caches.match(SCOPE).then((r) => r || new Response("You are offline.", { status: 503 }))));
  }
});
// Task #854 (FinLit AI plan D15): web push. The server sends {title, body, url, tag} encrypted for this browser (backend finlit/push/webpush.py);
// the tag is the notice's own ("finlit-<id>"), the same an open page uses, so one alert is never shown twice. A click opens the notice's page on this
// site only (a path; anything else opens the home page), reusing an open FinLit tab when there is one.
self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data ? e.data.text() : "" }; }
  const url = typeof d.url === "string" && d.url.startsWith("/") && !d.url.startsWith("//") ? d.url : "/";
  e.waitUntil(self.registration.showNotification(d.title || "FinLit", { body: d.body || "", tag: d.tag || undefined, icon: "/icon-192.png", badge: "/favicon-96.png", data: { url } }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const path = (e.notification.data && e.notification.data.url) || "/";
  const target = new URL(path, self.location.origin);
  if (target.origin !== self.location.origin) return;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((tabs) => {
    const tab = tabs.find((t) => new URL(t.url).origin === self.location.origin);
    if (tab) return tab.focus().then((t) => (t && "navigate" in t ? t.navigate(target.href) : undefined)).catch(() => self.clients.openWindow(target.href));
    return self.clients.openWindow(target.href);
  }));
});
