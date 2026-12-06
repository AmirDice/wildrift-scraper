/* WrTrueMeta service worker: browser alerts only.
 *
 * It does nothing but show pushed notifications and open the page they point
 * at. No caching, no offline mode, no fetch handler: the site must behave
 * exactly as it does without it. Registered by src/components/alerts-settings.tsx
 * when a visitor turns alerts on. */

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { title: "WrTrueMeta", body: event.data ? event.data.text() : "" };
  }
  const title = data.title || "WrTrueMeta";
  event.waitUntil(self.registration.showNotification(title, {
    body: data.body || "",
    icon: "/icon.png",
    badge: "/icon.png",
    tag: data.tag || undefined,
    data: { url: data.url || "/" },
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "/";
  event.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const client of all) {
      if (client.url === url && "focus" in client) return client.focus();
    }
    return self.clients.openWindow(url);
  })());
});
