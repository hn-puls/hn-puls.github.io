/* @PART PushTrigger.gs — part5.gs(푸시 모듈)를 함수 경계에서 나눈 조각이다.
   이어 붙이면 part5.gs 와 같아진다(tools/split_push.py). 편집기에서는 이 파일 하나만 붙인다. */
function pushDeliver_(sub) {
  var res = { code: 0, err: '' };
  try {
    var out = UrlFetchApp.fetch(String(sub.end), {
      method: 'post',
      contentType: 'application/octet-stream',
      headers: {
        'Authorization': pushVapidAuth_(sub.end),
        'TTL': String(PUSH_TTL),
        'Urgency': 'high'
      },
      payload: '',
      muteHttpExceptions: true,
      followRedirects: false
    });
    res.code = out.getResponseCode();
    if (res.code !== 201 && res.code !== 202 && res.code !== 200) {
      res.err = String(out.getContentText() || '').slice(0, 160);
    }
  } catch (err) {
    res.err = String((err && err.message) ? err.message : err).slice(0, 160);
  }
  return res;
}

/* 이 기기가 아직 못 본 알림 중 '그 차량 담당'인 것만 — 발송 대상을 고르는 데 쓴다 */
function pushPendingFor_(sub, onlyTest) {
  var q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
  var list = q.list || [], seen = Number(sub && sub.seen) || 0, now = Date.now(), out = [], i, e;
  for (i = 0; i < list.length; i++) {
    e = list[i];
    if (Number(e.s) <= seen) continue;
    if (now - Number(e.at || 0) > PUSH_KEEP_MS) continue;
    if (onlyTest && !e.T && !pushIsVret_(e)) continue;      /* 시간 밖에도 차량 복귀는 보낸다 */
    if (!e.T && !e.A && e.K !== 'notice' && !pushAllows_(sub, e.veh) && !(e.K === 'cancel' && sub.adm)) continue;
    if (pushIsVret_(e) && e.R && sub.role === e.R) continue;   /* 내가 누른 복귀 — 내 기기에는 안 보낸다 */
    out.push(e);
  }
  return out;
}

/* 알림 가능 시간(한국 시간 09:00~18:00) 밖인가 — true 이면 일반 배차·공지 알림을 보내지 않는다 */
function pushQuietHour_(at) {
  var now = (typeof at === 'number') ? at : Date.now();
  var d = new Date(now + 9 * 3600 * 1000);
  var mins = d.getUTCHours() * 60 + d.getUTCMinutes();
  return !(mins >= 540 && mins <= 1080);
}

/* 등록된 기기 중 그 차량 담당에게만 빈 페이로드 푸시를 보낸다.
   두 번 사이 12초 안에는 보내지 않는다(연달아 넣을 때 알림이 도배되지 않게) — force 로 건너뛴다. */
function pushFlush_(force) {
  var st = pushGetObj_(PUSH_STATE_PROP, { at: 0, pending: 0 });
  var now = Date.now();
  if (!force && now - (Number(st.at) || 0) < PUSH_GAP_MS) return { ok: true, skipped: 'gap' };
  var quiet = !force && pushQuietHour_(now);
  var subs = pushLoadSubs_();
  if (!subs.length) {
    st.pending = 0;
    st.at = now;
    pushSetObj_(PUSH_STATE_PROP, st);
    return { ok: true, subs: 0, sent: 0 };
  }
  /* 그 차량을 맡은 기기에만 보낸다 — 직책이 다른 폰은 아예 깨우지 않는다.
     알림 가능 시간 밖에는 시험(T) 알림만 보내고 일반 배차·공지 알림은 건너뛴다. */
  var sent = 0, dead = [], errs = [], i, r, targets = [], p;
  for (i = 0; i < subs.length; i++) {
    p = pushPendingFor_(subs[i], quiet);
    if (!p.length) continue;
    targets.push(subs[i]);
  }
  if (!targets.length) {
    if (quiet) return { ok: true, subs: subs.length, sent: 0, dead: 0, skipped: 'quiet' };
    st.at = now;
    st.pending = 0;
    st.lastSent = 0;
    pushSetObj_(PUSH_STATE_PROP, st);
    return { ok: true, subs: subs.length, sent: 0, dead: 0, skipped: 'none' };
  }
  for (i = 0; i < targets.length; i++) {
    r = pushDeliver_(targets[i]);
    if (r.code === 201 || r.code === 202 || r.code === 200) sent++;
    else if (r.code === 404 || r.code === 410) dead.push(String(targets[i].end).slice(-24));
    else errs.push({ code: r.code, err: String(r.err || '').slice(0, 120), at: String(targets[i].end).slice(-24) });
  }
  if (dead.length) {
    var keep = [], j;
    for (j = 0; j < subs.length; j++) if (dead.indexOf(String(subs[j].end).slice(-24)) < 0) keep.push(subs[j]);
    pushSaveSubs_(keep);
  }
  st.targets = targets.length;
  st.at = now;
  st.pending = errs.length ? 1 : 0;
  st.lastSent = sent;
  st.lastErr = errs.slice(0, 3);
  st.lastDead = dead.length;
  pushSetObj_(PUSH_STATE_PROP, st);
  return { ok: true, subs: subs.length, sent: sent, dead: dead.length, errs: errs.slice(0, 3) };
}

/* ── 트리거 ───────────────────────────────────────────────────────────── */
/* 구글 시트를 직접 고쳐도(다른 사람이 고쳐도) 바로 알아채는 onChange 트리거 +
   혹시 놓친 것을 1분마다 다시 보는 시간 트리거. 편집기에서 함수를 한 번 실행하거나
   관리자 '알림 시험' 버튼(push_test)이 알아서 만든다. */
function pushEnsureTriggers_() {
  var trs = ScriptApp.getProjectTriggers(), hasChange = false, hasTick = false, i, h, made = 0;
  for (i = 0; i < trs.length; i++) {
    h = trs[i].getHandlerFunction();
    if (h === 'pushOnChange') hasChange = true;
    if (h === 'pushTick') hasTick = true;
  }
  if (!hasChange) {
    ScriptApp.newTrigger('pushOnChange').forSpreadsheet(SHEET_ID).onChange().create();
    made++;
  }
  if (!hasTick) {
    ScriptApp.newTrigger('pushTick').timeBased().everyMinutes(1).create();
    made++;
  }
  return { installed: made, change: !hasChange, tick: !hasTick };
}

/* 시트가 바뀌면(사람이 직접 고쳐도) 부른다 — 오늘 탭만 본다 */
function pushOnChange(e) {
  try {
    var r = pushScan_({});
    if (r && (r.n || r.cancel)) pushFlush_(false);
    /* 날짜 탭 전달사항에 예약을 새로 적으면 바로 예약현황으로 — 시트를 고치는 그 순간 옮긴다 */
    try { reserveSyncNotes_({ force: true, actor: '시트 편집' }); } catch (errR) { /* 연동 실패는 알림과 무관 */ }
    return r;
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 새 공지·바뀐 공지 — 관리자 저장 즉시 모든 구독 기기에 알린다(공지는 차량 담당과 무관하게 전체) */
function pushNoticeBroadcast_(notice) {
  var n = 0;
  try {
    n = pushNoticeEmit_(notice || (typeof noticeLoad === 'function' ? noticeLoad() : null), true);
    if (n) pushFlush_(false);
  } catch (err) { n = 0; }
  return n;
}

/* 1분마다 — onChange 를 놓쳤거나 트리거가 없을 때의 안전망. 큐에 밀린 알림·바뀐 공지도 여기서 보낸다 */
function pushTick() {
  try {
    var r = pushScan_({});
    var nn = 0;
    try { if (typeof noticeLoad === 'function') nn = pushNoticeEmit_(noticeLoad(), false); } catch (errN) { nn = 0; }
    var st = pushGetObj_(PUSH_STATE_PROP, { at: 0, pending: 0 });
    if ((r && (r.n || r.cancel)) || nn || Number(st.pending)) pushFlush_(false);
    /* 하루 한 번 — 내일 탭의 파란 장거리 3건 표를 맞춘다(하루 안에서는 캐시로 건너뛴다) */
    try { longTailDaily_({}); } catch (errT) { /* 알림과 무관 */ }
    return r;
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 설정(관리자·편집기에서 한 번) — 키 만들기 + 트리거 걸기 + 오늘 탭·공지 기준 잡기 */
function pushSetup() {
  var key = pushVapid_();
  var tr = pushEnsureTriggers_();
  var base = pushBaseline_();
  try { if (typeof noticeLoad === 'function') pushNoticeEmit_(noticeLoad(), false); } catch (err) {}
  return { ok: true, pub: pushVapidPub(), triggers: tr, base: base, subs: pushLoadSubs_().length };
}

/* 진단(관리자) — 지금 상태를 그대로 보여 준다. 개인키는 싣지 않는다 */
function pushDiag() {
  var subs = pushLoadSubs_(), st = pushGetObj_(PUSH_STATE_PROP, { at: 0, pending: 0 });
  var q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
  var out = [], i;
  for (i = 0; i < subs.length; i++) out.push({ label: subs[i].label, role: subs[i].role, adm: !!subs[i].adm, veh: pushVehiclesFor_(subs[i]).join('·'), at: subs[i].at, seen: subs[i].seen, end: String(subs[i].end).slice(-18) });
  return { ok: true, subs: out, state: st, queue: { seq: q.seq, n: (q.list || []).length },
    snap: (function () { var s = pushGetObj_(PUSH_SNAP_PROP, null); return s ? { tab: s.tab, date: s.date, n: (s.list || []).length, at: s.at } : null; })(),
    triggers: (function () { var t = ScriptApp.getProjectTriggers(), o = [], j; for (j = 0; j < t.length; j++) o.push(t[j].getHandlerFunction()); return o; })(),
    ttl: PUSH_TTL, gap: PUSH_GAP_MS, today: kstToday(), ver: VERSION, build: BUILD };
}

/* 시험 발송(관리자) — 설정을 마치고 등록된 기기로 시험 알림을 한 번 보낸다 */
function pushTestSend() {
  var setup = pushSetup();
  var e = { tab: kstToday(), veh: '3329', time: '', name: '알림 시험', route: '', test: true };
  e.key = 'test|' + Date.now();
  pushEmit_([e]);
  var r = pushFlush_(true);
  return { ok: true, setup: { triggers: setup.triggers, subs: setup.subs }, send: r };
}

/* 토큰 → 이 계정이 알림 받는 차량 번호들(모르는 토큰이면 null — 앱은 그때 예전처럼 모든 차량을 본다) */
function pushMe_(auth, ver) {
  try {
    if (!authOk(auth, ver)) return null;
    var who = pushAccountOf_(auth);
    return pushVehiclesFor_({ role: who.role, adm: who.adm });
  } catch (err) { return null; }
}

/* 폰 알림(Web Push) 요청의 문 — Code.gs 의 doGet 은 doGetMain 으로 이름만 바꾸었고,
   이 함수가 push 요청만 먼저 받아 처리한 뒤 나머지는 doGetMain 으로 넘긴다. */
function doGet(e) {
  var p = (e && e.parameter) || {};
  try {
    if (p.action === 'push_key') return out({ ok: true, key: pushVapidPub(), veh: pushMe_(p.auth, p.ver), ret: vehReturnMine_(p.auth, p.ver) });
    if (p.action === 'push_pull') return out(pushPullFor_(p.end || p.k));
    if (p.action === 'push_sub') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushSubscribe_({ endpoint: p.end, label: p.label, auth: p.auth }));
    }
    if (p.action === 'push_unsub') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushUnsubscribe_({ endpoint: p.end, key: p.key }));
    }
    if (p.action === 'push_added') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushAfterAdd_(p.tab, p.veh, p.time, p.name, p.route) || { ok: true, n: 0 });
    }
    if (p.action === 'push_setup') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushSetup());
    }
    if (p.action === 'push_test') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushTestSend());
    }
    if (p.action === 'push_diag') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushDiag());
    }
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
  return doGetMain(e);
}
