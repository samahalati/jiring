/* Jiring service worker. Deliberately small and dependency-free.
 *
 * - Pages: network first, last good copy as the offline fallback, then a built-in page.
 * - Hashed static assets and icons: cache first.
 * - /api/*: NEVER cached here. Private data lives only in the page's own (per-user, logout-wiped)
 *   query cache, not in a cache that outlives the session.
 * - Web Push: show the notification, open the right screen on tap. */
const VERSION = "v1";
const PAGES = `jiring-pages-${VERSION}`;
const STATIC = `jiring-static-${VERSION}`;
// Self-contained on purpose: a Next page served under a different URL would hydrate as the wrong route.
const FALLBACK = `<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>آفلاین · جیرینگ</title>
<body style="margin:0;min-height:100dvh;display:grid;place-content:center;gap:16px;padding:24px;text-align:center;font-family:Vazirmatn,system-ui,sans-serif;background:#14113a;color:#fff">
<h1 style="margin:0;font-size:28px">اینترنت وصل نیست</h1>
<p style="margin:0;opacity:.8;line-height:1.9">این صفحه هنوز روی دستگاه ذخیره نشده. صفحه‌هایی که قبلاً دیده‌ای بدون اینترنت هم باز می‌شوند و هزینه‌های جدید در صف می‌مانند.</p>
<button onclick="location.reload()" style="justify-self:center;border:0;border-radius:999px;padding:12px 28px;font:inherit;font-weight:700;background:#ff4f70;color:#fff">تلاش دوباره</button></body></html>`;
const fallback = () => new Response(FALLBACK, { status: 503, headers: { "content-type": "text/html; charset=utf-8" } });
const SLOW_MS = 4000; // lie-fi: with a cached copy, stop waiting for a stalled network after this

self.addEventListener("install", (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== PAGES && k !== STATIC).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

const pageKey = (url) => { const u = new URL(url); return new Request(u.origin + u.pathname); }; // ?tab=… shares one shell

async function navigate(request) {
  const cache = await caches.open(PAGES);
  const cached = await cache.match(pageKey(request.url));
  const ctrl = new AbortController();
  const timer = cached ? setTimeout(() => ctrl.abort(), SLOW_MS) : null;
  try {
    const res = await fetch(request, { signal: ctrl.signal });
    if (res.ok && !res.redirected && (res.headers.get("content-type") || "").includes("text/html")) cache.put(pageKey(request.url), res.clone());
    return res;
  } catch {
    return cached || fallback();
  } finally {
    if (timer) clearTimeout(timer);
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(STATIC);
  const hit = await cache.match(request);
  if (hit) return hit;
  const res = await fetch(request);
  if (res.ok) cache.put(request, res.clone());
  return res;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (request.mode === "navigate") event.respondWith(navigate(request));
  else if (url.pathname.startsWith("/_next/static/") || /\.(?:png|svg|ico|woff2?)$/.test(url.pathname)) event.respondWith(cacheFirst(request));
});

self.addEventListener("message", (event) => {
  if (event.data?.type !== "CLEAR") return; // logout: forget every cached page
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k)))).catch(() => undefined));
});

// Same-origin paths only: a push payload must never be able to send the user elsewhere.
const safePath = (p) => (typeof p === "string" && p.startsWith("/") && !p.startsWith("//") ? p : "/");

self.addEventListener("push", (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch { /* plain-text or empty push */ }
  event.waitUntil(
    self.registration.showNotification(String(d.title || "جیرینگ").slice(0, 120), {
      body: String(d.body || "").slice(0, 300),
      tag: typeof d.tag === "string" ? d.tag : undefined,
      icon: "/icon-192.png",
      badge: "/icon-192.png",
      dir: "rtl",
      lang: "fa",
      data: { url: safePath(d.url) },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const path = safePath(event.notification.data?.url);
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((wins) => {
      const open = wins.find((w) => new URL(w.url).origin === self.location.origin);
      return open ? open.focus().then(() => ("navigate" in open ? open.navigate(path) : undefined)) : self.clients.openWindow(path);
    }),
  );
});
