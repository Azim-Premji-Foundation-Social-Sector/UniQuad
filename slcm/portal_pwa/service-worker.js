/* Portal service worker, shared by the Parent, Faculty and Student portals.
 * slcm/portal_pwa/__init__.py fills in the per-portal placeholders below and serves it at
 * /<portal>-portal-sw.js; frontend/src/shared/pwa.js (and the student pages) register it with
 * scope APP_PATH, which covers the sign-in page and the portal itself.
 *
 * Caching, deliberately little (same rules as the Pathways app):
 *  - Pages under APP_PATH: always from the network (latest build, fresh session and data). When
 *    the network is down, a small "You're offline" page instead of the browser's error.
 *  - Built files (hashed names that never change) and the app icons: cache-first.
 *  - Everything else (API calls, PDFs, /files, /private, payment pages): untouched. No student,
 *    fee, attendance or marks data is ever cached, so nothing leaks between users on sign-out.
 *
 * Push (slcm/notifications/webpush.py): shows the notification, tells open portal windows to
 * refresh their bell, and on click opens the notification's page inside this portal only.
 *
 * Bump VERSION when the caching rules change; old caches are dropped.
 */
const VERSION = 'v2'
const KEY = '__SLCM_KEY__'
const APP_PATH = '__SLCM_APP_PATH__'
const PORTAL_PATH = '__SLCM_PORTAL_PATH__'
const ICON_DIR = '__SLCM_ICON_DIR__'
const APP_NAME = '__SLCM_APP_NAME__'
const THEME = '__SLCM_THEME__'
const ASSET_CACHE = `slcm-${KEY}-assets-${VERSION}`
const MAX_ASSETS = 250
const CACHEABLE = ['/assets/slcm/frontend/assets/', `${ICON_DIR}/`]

self.addEventListener('install', () => self.skipWaiting())

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys()
      await Promise.all(
        keys.filter((k) => k.startsWith(`slcm-${KEY}-`) && k !== ASSET_CACHE).map((k) => caches.delete(k)),
      )
      if (self.registration.navigationPreload) {
        await self.registration.navigationPreload.enable().catch(() => {})
      }
      await self.clients.claim()
    })(),
  )
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return

  if (request.mode === 'navigate') {
    if (url.pathname.startsWith(APP_PATH)) event.respondWith(networkPage(event))
    return
  }

  if (CACHEABLE.some((prefix) => url.pathname.startsWith(prefix))) {
    event.respondWith(cacheFirst(request))
  }
})

async function networkPage(event) {
  try {
    const preloaded = await event.preloadResponse
    return preloaded || (await fetch(event.request))
  } catch {
    return new Response(OFFLINE_HTML, {
      status: 503,
      headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' },
    })
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(ASSET_CACHE)
  const hit = await cache.match(request)
  if (hit) return hit
  const response = await fetch(request)
  if (response.ok && response.type === 'basic') {
    cache
      .put(request, response.clone())
      .then(() => trim(cache))
      .catch(() => {})
  }
  return response
}

// Keys come back oldest first; drop the oldest past the limit.
async function trim(cache) {
  const keys = await cache.keys()
  for (const key of keys.slice(0, Math.max(0, keys.length - MAX_ASSETS))) await cache.delete(key)
}

/* ── Push ──────────────────────────────────────────────────────────────── */

// Only pages of this portal on this site: anything else opens the portal's home page.
function safeUrl(value) {
  try {
    const url = new URL(value, self.location.origin)
    if (url.origin === self.location.origin && (url.pathname === PORTAL_PATH || url.pathname.startsWith(PORTAL_PATH + '/'))) {
      return url.pathname + url.search
    }
  } catch {
    /* fall through */
  }
  return PORTAL_PATH
}

async function portalWindows() {
  const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
  return all.filter((c) => {
    try {
      return new URL(c.url).pathname.startsWith(APP_PATH)
    } catch {
      return false
    }
  })
}

self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch {
    data = { body: event.data ? event.data.text() : '' }
  }
  const options = {
    body: String(data.body || ''),
    icon: data.icon || `${ICON_DIR}/icon-192.png`,
    badge: data.badge || `${ICON_DIR}/icon-192.png`,
    data: { url: safeUrl(data.url), id: data.id || '' },
    requireInteraction: data.priority === 'Urgent',
    timestamp: Number(data.ts) || Date.now(),
  }
  if (data.tag) {
    options.tag = String(data.tag)
    options.renotify = true
  }
  event.waitUntil(
    (async () => {
      // Browsers require a visible notification for every push.
      await self.registration.showNotification(String(data.title || APP_NAME), options)
      for (const win of await portalWindows()) win.postMessage({ type: 'slcm-notification', id: data.id || '' })
    })(),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = safeUrl(event.notification.data && event.notification.data.url)
  event.waitUntil(
    (async () => {
      const wins = await portalWindows()
      const win = wins.find((w) => 'focus' in w)
      if (win) {
        await win.focus()
        try {
          await win.navigate(url)
        } catch {
          win.postMessage({ type: 'slcm-navigate', url })
        }
        return
      }
      if (self.clients.openWindow) await self.clients.openWindow(url)
    })(),
  )
})

// The push service replaced the subscription (keys rotated, expired). Open portal pages
// re-register it; otherwise the page does on the next visit (frontend push sync).
self.addEventListener('pushsubscriptionchange', (event) => {
  event.waitUntil(
    (async () => {
      for (const win of await portalWindows()) win.postMessage({ type: 'slcm-push-changed' })
    })(),
  )
})

const OFFLINE_HTML = `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="${THEME}">
<title>Offline · ${APP_NAME}</title>
<style>
  html,body{height:100%;margin:0}
  body{display:flex;align-items:center;justify-content:center;background:#f9fafb;color:#111827;
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:24px;box-sizing:border-box}
  .card{max-width:360px;text-align:center}
  img{width:56px;height:56px;margin-bottom:20px;border-radius:14px}
  h1{font-size:20px;margin:0 0 8px}
  p{font-size:14px;line-height:1.6;color:#4b5563;margin:0 0 24px}
  button{background:${THEME};color:#fff;border:0;border-radius:8px;padding:10px 20px;font-size:14px;font-weight:600;cursor:pointer}
</style></head>
<body><div class="card">
  <img src="${ICON_DIR}/icon-192.png" alt="">
  <h1>You're offline</h1>
  <p>The ${APP_NAME} needs an internet connection. Check your connection and try again &mdash; this page reloads on its own when you're back online.</p>
  <button type="button" onclick="location.reload()">Try again</button>
</div>
<script>addEventListener('online', function () { location.reload() })</script>
</body></html>`
