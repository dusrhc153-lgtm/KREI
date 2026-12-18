/* 오프라인에서도 마지막으로 본 화면과 자료를 보여 줍니다. 앱 화면을 고치면 VERSION을 올리세요. */
const VERSION = "fd-v6";
const SHELL = ["./", "index.html", "weather.html", "assets/nav.js", "assets/nav.css", "assets/admin.js", "assets/sealbox.js", "assets/vendor/nacl-fast.min.js", "manifest.webmanifest", "assets/vendor/chart.umd.js", "assets/vendor/xlsx.full.min.js", "assets/fruits/apple.png", "assets/fruits/pear.png", "assets/fruits/grape.png", "assets/fruits/peach.png", "assets/fruits/mandarin.png", "assets/fruits/sweetpers.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).catch(() => {})).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  // 자료와 화면 모두 네트워크 먼저, 안 되면 저장본
  e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); return r; })
    .catch(() => caches.match(e.request)));
});
