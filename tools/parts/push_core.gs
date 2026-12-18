/* @PART PushCore.gs — part5.gs(푸시 모듈)를 함수 경계에서 나눈 조각이다.
   이어 붙이면 part5.gs 와 같아진다(tools/split_push.py). 편집기에서는 이 파일 하나만 붙인다. */
function pushSubscribe_(b) {
  var end = normText(b.endpoint);
  if (!/^https:\/\//i.test(end) || end.length < 40 || end.length > 900) return { ok: false, error: 'endpoint' };
  return pushLock_(function () {
    var subs = pushLoadSubs_(), i, sub = null, q;
    for (i = 0; i < subs.length; i++) if (subs[i].end === end) { sub = subs[i]; break; }
    if (!sub) {
      q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
      sub = {
        id: 's' + String(Date.now().toString(36)) + String(Math.floor(Math.random() * 46656).toString(36)),
        key: pushBytesHex_(pushRandBytes_(16)),
        end: end,
        seen: Number(q.seq) || 0,        /* 방금 등록한 기기에는 지난 알림을 주지 않는다 */
        at: stampNow()
      };
      subs.push(sub);
      while (subs.length > PUSH_SUB_MAX) subs.shift();
    }
    var who = pushAccountOf_(b.auth);
    sub.label = normText(b.label).slice(0, 24);
    sub.role = who.role.slice(0, 24);
    sub.adm = who.adm ? 1 : 0;
    sub.at = stampNow();
    pushSaveSubs_(subs);
    return { ok: true, key: sub.key, n: subs.length };
  });
}

function pushUnsubscribe_(b) {
  var end = normText(b.endpoint), key = normText(b.key);
  return pushLock_(function () {
    var subs = pushLoadSubs_(), keep = [], i, n = 0;
    for (i = 0; i < subs.length; i++) {
      if ((end && subs[i].end === end) || (key && subs[i].key === key)) { n++; continue; }
      keep.push(subs[i]);
    }
    if (n) pushSaveSubs_(keep);
    return { ok: true, removed: n, n: keep.length };
  });
}

/* ── 알림 큐 ──────────────────────────────────────────────────────────── */
function pushEmit_(events) {
  if (!events || !events.length) return 0;
  return pushLock_(function () {
    var q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
    var list = q.list || [], have = {}, i, e, n = 0;
    for (i = 0; i < list.length; i++) have[list[i].k] = 1;
    for (i = 0; i < events.length; i++) {
      e = events[i];
      if (!e || have[e.key]) continue;
      q.seq = (Number(q.seq) || 0) + 1;
      list.push({ s: q.seq, at: Date.now(), tab: e.tab || '', veh: e.veh || '',
        time: e.time || '', name: e.name || e.title || '', route: e.route || e.body || '', k: e.key,
        T: e.test ? 1 : 0, K: e.kind || '', A: e.all ? 1 : 0, R: e.by || '' });
      have[e.key] = 1;
      n++;
    }
    while (list.length > PUSH_Q_KEEP) list.shift();
    q.list = list;
    pushSetObj_(PUSH_QUEUE_PROP, q);
    var st = pushGetObj_(PUSH_STATE_PROP, { at: 0, pending: 0 });
    st.pending = 1;
    pushSetObj_(PUSH_STATE_PROP, st);
    return n;
  });
}

/* 차량 복귀 이벤트인가 — 큐에 담긴 모양(K)과 보내는 쪽 모양(kind) 둘 다 받는다 */
function pushIsVret_(e) {
  return !!(e && (e.kind === 'vret' || e.K === 'vret'));
}

/* 공지 이벤트인가 — 예전 모양(kind/all)과 큐에 담긴 모양(K/A) 둘 다 받는다 */
function pushIsNotice_(e) {
  return !!(e && (e.kind === 'notice' || e.K === 'notice' || e.all || e.A));
}

/* 배차 취소 이벤트인가 — 시간 칸이 새로 '취소'로 바뀐 기존 배차(당일) */
function pushIsCancel_(e) {
  return !!(e && (e.kind === 'cancel' || e.K === 'cancel'));
}

/* 새 공지·바뀐 공지 이벤트를 큐에 넣는다(한 번 알린 공지는 지문으로 거른다).
   force=false 이고 아직 공지를 알린 적이 없으면 기준만 잡고 울리지 않는다. */
function pushNoticeEmit_(n, force) {
  var text = normText(n && n.text), at = normText(n && n.updatedAt);
  if (!text) return 0;
  var key = 'notice|' + at + '|' + text.slice(0, 200);
  var prev = pushGetObj_(PUSH_NOTICE_PROP, null);
  if (prev && prev.k === key) return 0;
  pushSetObj_(PUSH_NOTICE_PROP, { k: key, at: at, text: text.slice(0, 200), seenAt: stampNow() });
  if (!prev && !force) return 0;
  return pushEmit_([{ tab: '', veh: '', time: '', name: text, route: text,
    kind: 'notice', all: true, key: key }]);
}

/* 기기가 push 를 받고 내용을 받아 갈 때 — 그 기기가 아직 못 본 알림만 준다.
   끝점(endpoint)은 그 기기만 아는 값이라 열쇠 노릇을 한다(알림 내용도 기기 것만 준다). */
function pushPullFor_(who) {
  var subs = pushLoadSubs_(), i, at = -1;
  for (i = 0; i < subs.length; i++) {
    if (subs[i].end === who || (subs[i].key && subs[i].key === who)) { at = i; break; }
  }
  if (at < 0) return { ok: false, error: 'nosub' };
  var q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
  var list = q.list || [], seen = Number(subs[at].seen) || 0, now = Date.now(), out = [], j, e;
  for (j = 0; j < list.length; j++) {
    e = list[j];
    if (Number(e.s) <= seen) continue;
    if (now - Number(e.at || 0) > PUSH_KEEP_MS) continue;
    if (!e.T && !e.A && e.K !== 'notice' && !pushAllows_(subs[at], e.veh) && !(e.K === 'cancel' && subs[at].adm)) continue;   /* 그 차량 담당 직책(취소는 관리자도)에만 */
    if (pushIsVret_(e) && e.R && subs[at].role === e.R) continue;   /* 내가 누른 복귀 — 내 기기에는 안 보낸다 */
    out.push({ veh: e.veh, time: e.time, name: e.name, route: e.route, tab: e.tab, test: !!e.T,
      kind: e.K || '', all: !!e.A });
  }
  pushLock_(function () {
    var all = pushLoadSubs_(), k;
    for (k = 0; k < all.length; k++) {
      if (all[k].end === subs[at].end) { all[k].seen = Number(q.seq) || 0; all[k].lastAt = stampNow(); }
    }
    pushSaveSubs_(all);
  });
  var m = pushMessage_(out);
  return { ok: true, n: out.length, title: m.title, body: m.body, events: out, today: kstToday() };
}

/* 알림 제목·본문 — 앱이 꺼져 있어도 이 글자로 상단 알림이 뜬다 */
function pushMessage_(evs) {
  var i, e, s, first;
  if (!evs || !evs.length) return { title: '배차 일정', body: '앱을 열어 오늘 배차를 확인하세요' };
  for (i = 0; i < evs.length; i++) if (evs[i] && evs[i].test) return { title: '배차 알림 시험', body: '이 알림이 보이면 알림 설정이 끝났습니다' };
  for (i = 0; i < evs.length; i++) {
    if (!pushIsNotice_(evs[i])) continue;
    var nt = normText(evs[i].name || evs[i].route || evs[i].title || evs[i].body || '');
    return { title: normText('[긴급 공지] ' + nt), body: nt };
  }
  /* 차량 복귀(장거리 복귀 출발) — 「[3329 복귀] 17:42 복귀 출발」 (2026-12-16 지시) */
  for (i = 0; i < evs.length; i++) {
    if (!pushIsVret_(evs[i])) continue;
    e = evs[i];
    return { title: normText('[' + (e.veh || '') + ' 복귀] ' + (e.time || '') + ' 복귀 출발'),
      body: normText((e.R || e.by || '') ? ((e.R || e.by) + ' · 관제 TV에 복귀중으로 표시됩니다')
        : '관제 TV에 복귀중으로 표시됩니다') };
  }
  function line(x) {
    var t = (x.veh || '') + ' ' + (x.time ? x.time + ' ' : '') + (x.name || '');
    if (x.route) t += ' · ' + x.route;
    return normText(t);
  }
  /* 배차 취소 — 「[3329] 박찬영 취소」 / 「평동 → 복지관 배차가 취소되었습니다」 */
  var cxs = [], adds = [], j;
  for (j = 0; j < evs.length; j++) {
    if (!evs[j] || evs[j].test) continue;
    if (pushIsCancel_(evs[j])) cxs.push(evs[j]); else adds.push(evs[j]);
  }
  function cxRoute(x) {
    /* 목적지 칸의 '취소' 표시는 빼고 구간만 — '취소' 한 단어면 빈칸 */
    var r = normText(x.route || '').replace(/취소(?:됨)?/g, ' ').replace(/\s+/g, ' ');
    r = r.replace(/^[\-–—~,·\/]+|[\-–—~,·\/]+$/g, '').replace(/^\s+|\s+$/g, '');
    return r ? r.replace(/\s*[-–—~]\s*/g, ' → ') : '';
  }
  function cxTitle(x) {
    return normText('[' + String(x.veh || '').replace(/\s+/g, '') + '] ' + String(x.name || '').replace(/\s+/g, ' ') + ' 취소').replace(/\s+/g, ' ');
  }
  function cxBody(x) {
    var r = cxRoute(x);
    return normText((r ? r + ' ' : '') + '배차가 취소되었습니다');
  }
  if (cxs.length && !adds.length) {
    if (cxs.length === 1) return { title: cxTitle(cxs[0]), body: cxBody(cxs[0]) };
    return { title: '오늘 배차 ' + cxs.length + '건 취소', body: normText(cxTitle(cxs[0]) + ' 외 ' + (cxs.length - 1) + '건').slice(0, 120) };
  }
  if (cxs.length && adds.length) {
    return { title: '오늘 배차 ' + cxs.length + '건 취소 · ' + adds.length + '건 추가',
      body: normText(cxTitle(cxs[0]) + ' 외 ' + (cxs.length + adds.length - 1) + '건').slice(0, 120) };
  }
  if (evs.length === 1) {
    e = evs[0];
    return { title: normText(line(e)).slice(0, 60), body: '오늘 배차에 추가되었습니다' };
  }
  first = line(evs[0]);
  return { title: '오늘 배차 ' + evs.length + '건 추가', body: normText(first + ' 외 ' + (evs.length - 1) + '건').slice(0, 120) };
}

/* ── 오늘 탭 읽기·비교 ────────────────────────────────────────────────── */
/* 오늘 날짜 탭(서울 기준) — 탭 이름의 날짜가 오늘이고 차량 머리행이 있는 탭 */
function pushTodayTab_(iso) {
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets(), i, nm, grid, hv;
  for (i = 0; i < shs.length; i++) {
    nm = shs[i].getName();
    if (dateFromTabName(nm) !== iso) continue;
    try {
      grid = shs[i].getDataRange().getDisplayValues();
      hv = gridVehHeader(grid);
      if (!hv) continue;                       /* 배차판이 아니면 건너뛴다 */
    } catch (err) { continue; }
    return { tab: nm, sh: shs[i], iso: iso };
  }
  return null;
}

function pushKeyOf_(e) {
  return [e.veh || '', e.cancel ? pushCancelTag_(e) : (e.time || ''), normKey(e.name), normKey(e.route)].join('|');
}
/* 취소 표시 — 시간 칸이 '취소'면 '취소', 목적지 칸에 '취소'면 시간을 살려 '취소@09:05' (같은 이름 여러 줄 구분) */
function pushCancelTag_(e) { return '취소' + (e && e.time ? '@' + e.time : ''); }

/* 차량 칸마다 (이름이 있는) 배차 줄을 뽑는다. 이름 없는 줄은 구분선·메모다.
   취소 줄은 cancel:true 로 남긴다 — 시간 칸이 '취소'면 time:'', 목적지 칸에 '취소'가 들어갔으면 시간은 그대로 둔다.
   취소 글자를 동승자 이름·메모로 읽지 않는다. */
function pushEntriesFromGrid_(grid, tab) {
  var hv = gridVehHeader(grid), out = [], i, r, c, no, name, rawTime, time, rawRoute, route, e, cxTime, cancel;
  if (!hv) return out;
  for (i = 0; i < hv.cols.length; i++) {
    c = hv.cols[i];
    no = normText((grid[hv.row] || [])[c]).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(no)) continue;
    for (r = hv.row + 1; r < grid.length; r++) {
      name = normText((grid[r] || [])[c]);
      if (!name) continue;
      rawTime = (grid[r] || [])[c + 1];
      rawRoute = (grid[r] || [])[c + 2];
      cxTime = isCancelText(rawTime);
      cancel = cxTime || isCancelText(rawRoute);
      time = cxTime ? '' : normTime(rawTime);
      route = normText(rawRoute);
      e = { tab: tab, veh: no, time: time, name: name, route: route, cancel: cancel };
      if (cxTime) e.ctime = normKey(rawTime);
      e.key = pushKeyOf_(e);
      out.push(e);
    }
  }
  return out;
}

/* 새 줄인가 — 같은 차량에 같은 이름이나 같은 시간이 이미 있었으면 '수정'으로 본다 */
function pushIsNew_(e, prev) {
  var i, nm = normKey(e.name);
  for (i = 0; i < prev.length; i++) {
    if (prev[i].v !== e.veh) continue;
    if (e.time && prev[i].t === e.time) return false;
    if (nm && prev[i].n === nm) return false;
  }
  return true;
}
/* 기준선에 그 차량·그 이름의 줄이 이미 '취소'로 들어 있나(이미 취소 상태이던 건은 다시 알리지 않는다) */
function pushWasCancel_(e, prev) {
  var nm = normKey(e.name), tag = pushCancelTag_(e), i;
  for (i = 0; i < prev.length; i++) {
    if (prev[i].v === e.veh && prev[i].n === nm && prev[i].t === tag) return true;
  }
  return false;
}
/* 기준선에 그 차량·그 이름의 줄이 (시간이 있든 없든) 있었나 — 기존 배차의 시간 칸이 '취소'로 바뀐 건인지 가른다 */
function pushHadRun_(e, prev) {
  var nm = normKey(e.name), i;
  for (i = 0; i < prev.length; i++) {
    if (prev[i].v === e.veh && prev[i].n === nm) return true;
  }
  return false;
}

/* 오늘 탭을 읽어 지난 스냅샷과 비교 → 새 줄·새로 취소된 줄만 큐에 넣는다.
   opt.add 가 있으면(앱이 방금 넣은 줄) 오늘 첫 스캔에서도 그 줄은 알린다. */
function pushScan_(opt) {
  opt = opt || {};
  var iso = kstToday();
  var loc = (opt.tab && opt.sh) ? { tab: opt.tab, sh: opt.sh, iso: iso } : pushTodayTab_(iso);
  if (!loc) return { ok: true, tab: '', n: 0, total: 0 };
  var grid;
  try { grid = loc.sh.getDataRange().getDisplayValues(); }
  catch (err) { return { ok: false, error: String(err), tab: loc.tab, n: 0 }; }
  var entries = pushEntriesFromGrid_(grid, loc.tab);
  var snap = pushGetObj_(PUSH_SNAP_PROP, null);
  var base = (snap && snap.tab === loc.tab && snap.date === iso && snap.list) ? snap.list : null;
  var added = [], canceled = [], i, seen = {}, keys = [], en;
  if (base) {
    for (i = 0; i < entries.length; i++) {
      en = entries[i];
      if (en.cancel) {
        /* 시간 칸이 새로 '취소'로 바뀐 기존 배차만 — 이미 취소였거나 처음부터 취소인 줄은 보내지 않는다 */
        if (!pushWasCancel_(en, base) && pushHadRun_(en, base)) { en.kind = 'cancel'; canceled.push(en); }
      } else if (pushIsNew_(en, base)) added.push(en);
    }
  } else if (opt.add && !opt.add.cancel) {
    added.push(opt.add);
  }
  for (i = 0; i < entries.length; i++) {
    if (seen[entries[i].key]) continue;
    seen[entries[i].key] = 1;
    keys.push({ v: entries[i].veh, t: entries[i].cancel ? pushCancelTag_(entries[i]) : (entries[i].time || ''), n: normKey(entries[i].name), k: entries[i].key });
  }
  if (opt.add && !seen[opt.add.key]) {
    keys.push({ v: opt.add.veh, t: opt.add.cancel ? pushCancelTag_(opt.add) : (opt.add.time || ''), n: normKey(opt.add.name), k: opt.add.key });
  }
  pushSetObj_(PUSH_SNAP_PROP, { tab: loc.tab, date: iso, at: stampNow(), list: keys });
  if (added.length || canceled.length) pushEmit_(added.concat(canceled));
  return { ok: true, tab: loc.tab, n: added.length, cancel: canceled.length, total: entries.length, base: !!base };
}

/* 오늘 탭의 지금 상태를 '기준'으로만 저장한다(알리지 않는다) — 설정할 때 한 번 */
function pushBaseline_() {
  var iso = kstToday();
  var loc = pushTodayTab_(iso);
  if (!loc) return { ok: true, tab: '', n: 0 };
  var grid = loc.sh.getDataRange().getDisplayValues();
  var entries = pushEntriesFromGrid_(grid, loc.tab), keys = [], seen = {}, i;
  for (i = 0; i < entries.length; i++) {
    if (seen[entries[i].key]) continue;
    seen[entries[i].key] = 1;
    keys.push({ v: entries[i].veh, t: entries[i].cancel ? pushCancelTag_(entries[i]) : (entries[i].time || ''), n: normKey(entries[i].name), k: entries[i].key });
  }
  pushSetObj_(PUSH_SNAP_PROP, { tab: loc.tab, date: iso, at: stampNow(), list: keys });
  return { ok: true, tab: loc.tab, n: entries.length };
}

/* 앱이 오늘 탭에 배차를 넣었을 때(doPost → applyDispatch) 바로 부른다 */
function pushAfterAdd_(tab, veh, time, name, route) {
  try {
    if (!tab || dateFromTabName(tab) !== kstToday()) return null;
    var e = { tab: tab, veh: normText(veh).replace(/\s+/g, ''), time: normTime(time),
      name: normText(name), route: normText(route) };
    if (!/^\d{4}$/.test(e.veh) || !e.name) return null;
    e.key = pushKeyOf_(e);
    var r = pushScan_({ tab: tab, add: e });
    if (r && r.n) pushFlush_(false);
    return r;
  } catch (err) { return null; }
}

/* ── 실제 발송 ────────────────────────────────────────────────────────── */
