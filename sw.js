/* hn-puls — 오프라인 껍데기 캐시 (같은 주소의 파일만, 시트 요청은 건드리지 않는다) */
var CACHE = 'hn-puls-shell-v28';

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(function (c) {
    return c.addAll(['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png']);
  }).catch(function () {}));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.map(function (k) { return k === CACHE ? null : caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== self.location.origin) return;   /* 구글 시트는 그대로 네트워크로 */
  /* 설치 안내 페이지와 설치 파일(.apk)은 가로채지 않는다 — 캐시·index.html 폴백에 걸리면
     다운로드가 앱 화면으로 바뀌거나 옛 설치 안내가 남는다. */
  if (/\.apk$/i.test(url.pathname) || url.pathname.indexOf('/install') === 0) return;
  /* TV 관제 화면(/tv · /tv.html)은 따로 — 앱 껍데기·옛 캐시에 걸리지 않게 한다. */
  if (url.pathname.indexOf('/tv') === 0) return;
  e.respondWith(
    fetch(req).then(function (res) {
      var copy = res.clone();
      caches.open(CACHE).then(function (c) { c.put(req, copy); }).catch(function () {});
      return res;
    }).catch(function () {
      return caches.match(req).then(function (hit) {
        if (hit) return hit;
        /* 화면 이동일 때만 앱 껍데기로 대신한다(이미지·스크립트는 404 그대로) */
        if (req.mode === 'navigate') return caches.match('index.html');
        return Response.error();
      });
    })
  );
});
