/* hn-puls — 오프라인 껍데기 캐시 (같은 주소의 파일만, 시트 요청은 건드리지 않는다) */
var CACHE = 'hn-puls-shell-v109';

/* 당일 배차 알림(Web Push) — 앱을 꺼 둬도 이 서비스워커가 깨어나 알림을 띄운다.
   서버(Apps Script)는 빈 페이로드 푸시만 보내고(VAPID 서명), 내용은 여기서 받아 온다.
   주소는 앱의 기본 연동 주소와 같다(공개해도 되는 값). */
var PUSH_URL = 'https://script.google.com/macros/s/AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r/exec';

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(function (c) {
    return c.addAll(['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png']);
  }).catch(function () {}));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.map(function (k) { return k === CACHE ? null : caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }).then(function () {
    /* 새 껍데기로 바뀌었으니 열려 있는 화면에도 알린다(화면은 받으면 build.json 을 다시 본다) */
    return self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
      for (var i = 0; i < list.length; i++) {
        try { list[i].postMessage({ type: 'hn-shell', cache: CACHE }); } catch (err) {}
      }
    });
  }).catch(function () {}));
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
    /* cache:'no-cache' — 브라우저 HTTP 캐시(깃허브 페이지는 max-age=600)를 그대로 믿지 않고
       서버에 바뀐 게 있는지 늘 물어본다. 안 바뀌었으면 304 라 데이터는 거의 안 쓴다.
       이게 없으면 화면을 고쳐 올려도 폰이 최대 10분 동안 옛 화면을 계속 보여 준다. */
    fetch(req, { cache: 'no-cache' }).then(function (res) {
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

/* ═══ 당일 배차 알림 ═══════════════════════════════════════════════
   push 를 받으면 → 이 기기의 구독(끝점)으로 서버에 '내가 아직 못 본 알림'을 물어
   → 상단 알림으로 띄운다. 소리·진동은 폰의 알림 설정(무음·진동 모드)을 그대로 따른다. */
self.addEventListener('push', function (e) {
  e.waitUntil(pushHandle());
});

/* 알림 가능 시간 — 한국 시간 09:00~18:00(분 단위, 양 끝 포함). 밖이면 일반 배차·공지 알림을 띄우지 않는다 */
function pushTimeOk_() {
  var d = new Date(Date.now() + 9 * 3600 * 1000);
  var m = d.getUTCHours() * 60 + d.getUTCMinutes();
  return m >= 540 && m <= 1080;
}

/* 출발 전 알림(v45) — 서버 farRemindRule_ 과 같은 6단계 제목. 09~18시 밖(아침 이른 출발)에도 띄운다 */
var REM_TITLE = {
  rem15h: '⏰ 15분 뒤 출발',
  rem15i: '⏰ 15분 뒤 관내 출발',
  rem20: '⏰ 20분 뒤 면단위 출발',
  rem50: '⏰ 50분 뒤 영암권 출발',
  rem60: '⏰ 1시간 뒤 목포권/장거리 출발',
  rem90: '⏰ 1시간 30분 뒤 광주권 장거리 출발'
};
function remKind_(e) {
  var k = (e && (e.kind || e.K)) || '';
  return REM_TITLE.hasOwnProperty(k) ? k : '';
}

/* 시험 알림(관리자 「알림 시험」)은 시간 제한과 무관하게 항상 띄운다 */
function pushHasTest_(o) {
  var evs = (o && o.events) || [], i;
  for (i = 0; i < evs.length; i++) if (evs[i] && evs[i].test) return true;
  return false;
}

/* 증시 하락 알림(대리 전용, v44) — 서버가 준 kind:'market' 이벤트. 08:00 아침에도 오므로
   pushTimeOk_ 시간 제한을 받지 않고 띄운다(제목·본문은 서버가 정한 그대로). */
function pushMarkets_(o) {
  var evs = (o && o.events) || [], out = [], i, e;
  for (i = 0; i < evs.length; i++) {
    e = evs[i];
    if (e && (e.kind === 'market' || e.K === 'market')) out.push(e);
  }
  return out;
}

function pushHandle() {
  function fallback() {
    if (!pushTimeOk_()) return null;
    return pushShow({ title: '배차 일정', body: '앱을 열어 오늘 배차를 확인하세요' });
  }
  return self.registration.pushManager.getSubscription().then(function (sub) {
    var end = (sub && sub.endpoint) ? String(sub.endpoint) : '';
    if (!end) return fallback();
    var url = PUSH_URL + '?action=push_pull&end=' + encodeURIComponent(end) + '&_=' + Date.now();
    return fetch(url, { cache: 'no-store' }).then(function (res) {
      if (!res || !res.ok) return fallback();
      return res.json().then(function (o) {
        if (!o || !o.ok) return fallback();
        var mk = pushMarkets_(o);
        if (mk.length) {
          /* 증시 알림은 08:00 에도 즉시 — 시간 제한 없이 각각 띄운다 */
          var evs = (o && o.events) || [], rest = [], jobs = [], j, ev;
          for (j = 0; j < evs.length; j++) {
            ev = evs[j];
            if (!ev) continue;
            if (ev.kind === 'market' || ev.K === 'market') jobs.push(pushShow({ title: ev.name || (o && o.title) || '', body: ev.route || '', kind: 'market' }));
            else rest.push(ev);
          }
          if (rest.length) {
            var m2 = pushText({ events: rest, title: o.title, body: o.body });
            if (m2) jobs.push(pushShow(m2));
          }
          return Promise.all(jobs);
        }
        var test = pushHasTest_(o);
        var m = pushText(o);
        var isRem = !!(m && m.kind === 'remind');
        if (!test && !isRem && !pushTimeOk_()) return null;      /* 09:00~18:00 밖 — 일반 알림은 띄우지 않는다(출발 전 알림은 띄운다) */
        if (test && !pushTimeOk_()) {
          return pushShow({ title: o.title || '배차 알림 시험',
            body: o.body || '이 알림이 보이면 알림 설정이 끝났습니다', kind: 'test' });
        }
        if (!m) return fallback();
        return pushShow(m);
      }, fallback);
    }, fallback);
  }, function () { return fallback(); });
}

/* 알림 글자 — 서버가 준 events 로 만든다(공지가 있으면 공지, 취소·추가가 있으면 그 내용, 한 건이면 「차량 시간 이름」 + 구간, 여러 건이면 묶어서) */
function pushText(o) {
  var evs = (o && o.events) || [], real = [], cx = [], rem = [], notice = null, mkts = [], i, e;
  for (i = 0; i < evs.length; i++) {
    e = evs[i];
    if (!e) continue;
    if (e.kind === 'market' || e.K === 'market') mkts.push(e);
    else if (e.kind === 'notice' || e.K === 'notice' || e.all || e.A) notice = e;
    else if (remKind_(e)) rem.push(e);
    else if (e.kind === 'cancel' || e.K === 'cancel') cx.push(e);
    else if (!e.test) real.push(e);
  }
  if (mkts.length) return { title: mkts[0].name || (o && o.title) || '', body: mkts[0].route || (o && o.body) || '', kind: 'market' };
  if (notice) {
    return { title: '📢 공지사항',
      body: String(notice.name || notice.route || (o && o.body) || ''), kind: 'notice' };
  }
  if (rem.length) {
    function remBody(x) {
      var t = (x.veh || '') + ' ' + (x.time ? x.time + ' ' : '') + (x.name || '');
      t = t.replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
      return x.route ? (t + ' · ' + x.route) : t;
    }
    if (rem.length === 1) return { title: REM_TITLE[remKind_(rem[0])], body: remBody(rem[0]), kind: 'remind' };
    return { title: REM_TITLE[remKind_(rem[0])] + ' 외 ' + (rem.length - 1) + '건',
      body: remBody(rem[0]) + ' 외 ' + (rem.length - 1) + '건', kind: 'remind' };
  }
  function line(x) {
    var t = (x.veh || '') + ' ' + (x.time ? x.time + ' ' : '') + (x.name || '');
    return t.replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
  }
  function cxTitle(x) {
    return ('[' + String(x.veh || '').replace(/\s+/g, '') + '] ' + String(x.name || '').replace(/\s+/g, ' ') + ' 취소')
      .replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
  }
  function cxBody(x) {
    /* 목적지 칸의 '취소' 표시는 빼고 구간만 — '취소' 한 단어면 빈칸 */
    var r = String(x.route || '').replace(/취소(?:됨)?/g, ' ').replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
    r = r.replace(/^[\-–—~,·\/]+|[\-–—~,·\/]+$/g, '').replace(/^\s+|\s+$/g, '');
    r = r ? r.replace(/\s*[-–—~]\s*/g, ' → ') : '';
    return (r ? r + ' ' : '') + '배차가 취소되었습니다';
  }
  if (cx.length && !real.length) {
    if (cx.length === 1) return { title: cxTitle(cx[0]), body: cxBody(cx[0]), kind: 'cancel' };
    return { title: '배차 ' + cx.length + '건 취소',
      body: cxTitle(cx[0]) + ' 외 ' + (cx.length - 1) + '건', kind: 'cancel' };
  }
  if (cx.length && real.length) {
    return { title: '배차 ' + cx.length + '건 취소 · ' + real.length + '건 추가',
      body: cxTitle(cx[0]) + ' 외 ' + (cx.length + real.length - 1) + '건', kind: 'cancel' };
  }
  if (!real.length) {
    if (!o || !o.title) return null;
    return { title: o.title, body: o.body || '' };
  }
  if (real.length === 1) {
    e = real[0];
    return { title: line(e), body: e.route || '오늘 배차에 추가되었습니다' };
  }
  return {
    title: '오늘 배차 ' + real.length + '건 추가',
    body: line(real[0]) + ' 외 ' + (real.length - 1) + '건'
  };
}

var pushSeq = 0;
function pushShow(m) {
  var opt = {
    body: m.body || '',
    icon: 'icon-192.png',
    badge: 'icon-192.png',
    lang: 'ko',
    tag: 'hn-puls-add-' + Date.now() + '-' + (++pushSeq),   /* 건마다 다른 tag — 겹쳐도 알림창에 기록이 쌓인다 */
    renotify: true,
    vibrate: [200, 100, 200],  /* 폰이 진동 모드면 진동으로 */
    silent: false,
    timestamp: Date.now(),
    data: { url: './' }
  };
  if (m.kind === 'notice') opt.tag = 'hn-puls-notice-' + Date.now() + '-' + pushSeq;
  if (m.kind === 'cancel') opt.tag = 'hn-puls-cancel-' + Date.now() + '-' + pushSeq;
  if (m.kind === 'market') opt.tag = 'hn-puls-market-' + Date.now() + '-' + pushSeq;
  if (m.kind === 'remind') opt.tag = 'hn-puls-remind-' + Date.now() + '-' + pushSeq;
  return self.registration.showNotification(m.title || '배차 일정', opt);
}

/* 알림을 누르면 앱을 연다(이미 열려 있으면 그 창으로) */
self.addEventListener('notificationclick', function (e) {
  try { e.notification.close(); } catch (err) {}
  var scope = self.registration.scope;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
    var i;
    for (i = 0; i < list.length; i++) {
      if (list[i].url && list[i].url.indexOf(scope) === 0) {
        return list[i].focus();
      }
    }
    if (self.clients.openWindow) return self.clients.openWindow('./');
    return null;
  }));
});
