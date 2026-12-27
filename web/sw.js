// Service worker: lưu đệm giao diện để mở được khi ngoại tuyến (Sudoku giải bằng solver.js trên máy).
const CACHE = 'puzzlesat-v2';
const ASSETS = ['./', 'index.html', 'app.js', 'solver.js', 'style.css', 'login.html', 'register.html', 'admin.html', 'auth.js', 'party.css', 'party.js', 'vue.global.prod.js', 'manifest.json', 'icon.svg'];
self.addEventListener('install', (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS))));
self.addEventListener('activate', (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))));
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (url.pathname.startsWith('/api/')) return; // API luôn đi mạng
  e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; })
    .catch(() => caches.match(e.request)));
});
