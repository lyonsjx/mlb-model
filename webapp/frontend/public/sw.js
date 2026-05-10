const CACHE_NAME = 'mlb-picks-shell-v3'
const SHELL_ASSETS = ['/', '/manifest.webmanifest', '/mlb-logo.svg']

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)))
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))),
    ),
  )
  self.clients.claim()
})

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') {
    return
  }

  const requestUrl = new URL(event.request.url)
  if (requestUrl.origin !== self.location.origin || requestUrl.pathname.startsWith('/api/')) {
    return
  }

  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response.ok && event.request.mode === 'navigate') {
          const responseCopy = response.clone()
          event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.put('/', responseCopy)))
        }

        if (response.ok && requestUrl.pathname.startsWith('/assets/')) {
          const responseCopy = response.clone()
          event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.put(event.request, responseCopy)))
        }

        return response
      })
      .catch(async () => {
        const cachedResponse = await caches.match(event.request)
        if (cachedResponse) return cachedResponse

        if (event.request.mode === 'navigate') {
          const cachedShell = await caches.match('/')
          if (cachedShell) return cachedShell
        }

        return Response.error()
      }),
  )
})
