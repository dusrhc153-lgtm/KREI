/* 오프라인에서도 마지막으로 본 화면과 자료를 보여 줍니다. 앱 화면을 고치면 VERSION을 올리세요. */
const VERSION = "fd-v25";
const SHELL = ["./", "index.html", "weather.html", "apps.html", "config/apps.json", "assets/nav.js", "assets/nav.css", "assets/admin.js", "assets/sealbox.js", "assets/vendor/nacl-fast.min.js", "manifest.webmanifest", "assets/vendor/chart.umd.js", "assets/vendor/xlsx.full.min.js", "assets/fruits/apple.png", "assets/fruits/pear.png", "assets/fruits/grape.png", "assets/fruits/peach.png", "assets/fruits/mandarin.png", "assets/fruits/sweetpers.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).catch(() => {})).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  // 자료와 화면 모두 네트워크 먼저, 안 되면 저장본
  e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); return r; })
    .catch(() => caches.match(e.request)));
});

// 매일 아침 시세 알림 (GitHub Actions → 웹 푸시)
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data.json(); } catch (_) { d = { title: "KREI FAIOS", body: e.data ? e.data.text() : "" }; }
  e.waitUntil(self.registration.showNotification(d.title || "KREI FAIOS", {
    body: d.body || "", icon: "assets/icon-192.png", badge: "assets/icon-192.png", tag: "krei-daily", renotify: true, data: { url: d.url || "./" },
  }));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then(ws => {
    for (const w of ws) if ("focus" in w) return w.focus();
    return clients.openWindow(e.notification.data?.url || "./");
  }));
});
