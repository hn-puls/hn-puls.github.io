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
    /* 새벽 5시가 지난 뒤 하루 한 번 — 예약현황의 지난 줄 숨김(04:10 트리거가 놓쳤을 때의 안전망) */
    try { reserveHideSafety_(); } catch (errHd) { /* 알림과 무관 */ }
    /* 하루 한 번 — 오래된 날짜 탭을 지난스케줄(앱연동)으로 이관 (v39, 캐시로 하루 한 번만 실제로 돈다) */
    try { migratePastDateTabs_({ actor: '매일 자동' }); } catch (errPA2) { /* 알림과 무관 */ }
    /* 자정 안전망 — 날짜가 바뀌면 어제 복귀중(veh.return.v1)을 1분 안에 지운다(2026-12-18 지시) */
    try { vretPrune_(); } catch (errVR) { /* 알림과 무관 */ }
    return r;
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 설정(관리자·편집기에서 한 번) — 키 만들기 + 트리거 걸기 + 오늘 탭·공지 기준 잡기 */
function pushSetup() {
  var key = pushVapid_();
  var tr = pushEnsureTriggers_();
  var base = pushBaseline_();
  try { if (typeof noticeLoad === 'function') pushNoticeEmit_(noticeLoad(), false); } catch (err) {}
  /* 예약현황 지난 날짜 줄 숨김 트리거(매일 04:10)도 설정 한 번에 함께 건다 */
  try { reserveHideInstallTrigger(); } catch (errHT) { /* 못 걸어도 푸시 설정은 그대로 */ }
  /* 지난 날짜 → 지난스케줄(앱연동) 이관 트리거(매일 03:40)도 함께 건다 (v39) */
  try { installPastArchiveTrigger(); } catch (errAT) { /* 못 걸어도 푸시 설정은 그대로 */ }
  return { ok: true, pub: pushVapidPub(), triggers: tr, base: base, subs: pushLoadSubs_().length };
}

/* 진단(관리자) — 지금 상태를 그대로 보여 준다. 개인키는 싣지 않는다 */
function pushDiag() {
  var subs = pushLoadSubs_(), st = pushGetObj_(PUSH_STATE_PROP, { at: 0, pending: 0 });
  var q = pushGetObj_(PUSH_QUEUE_PROP, { seq: 0, list: [] });
  var out = [], i;
  for (i = 0; i < subs.length; i++) out.push({ label: subs[i].label, role: subs[i].role, adm: !!subs[i].adm, veh: pushVehiclesFor_(subs[i]).join('·'), at: subs[i].at, seen: subs[i].seen, end: String(subs[i].end).slice(-18) });
  return { ok: true, subs: out, state: st, queue: { seq: q.seq, n: (q.list || []).length },
    rules: pushRulesOut_(), vehicles: vehiclesLoad(),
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

/* ── 공휴일 목록(앱 절전 판별용) · 기기 연결 현황 (v39, 2026-12-18) ───────────
   · pushHolidaysOut_() — '공휴일' 탭 + 내장 목록(calHolidayMap_)에서 오늘−3일 ~ +400일 공휴일을
     {'YYYY-MM-DD':'이름'} 로 돌려준다. 앱(APK)은 이 값을 받아 두고 주말·공휴일·평일 09:00~18:00 밖에는
     백그라운드 감시를 절전한다(서버 API·트리거는 시간과 무관하게 24시간 그대로 돈다).
   · devPing_() — 앱(APK)·웹 기기가 ?action=tabs·push_rules 등에 dev=기기ID, devk=apk|web, appv=앱버전,
     devlbl=기기이름을 실어 오면 마지막 접속 시각을 남긴다(45초에 한 번만 씀).
   · adminDevices_() — 관리자 화면 「폰별 알림 현황」이 읽는다: 웹 푸시 구독 + 기기 하트비트를 합쳐
     기기별 직책·받는 차량·버전·마지막 접속 시각을 돌려준다. */
var PUSH_HOL_CACHE = 'push.holidays.v1';
var DEV_PROP = 'devices.v1';
var DEV_KEEP_MS = 30 * 24 * 3600 * 1000;

function pushHolidaysOut_() {
  try {
    var craw = CacheService.getScriptCache().get(PUSH_HOL_CACHE);
    if (craw) return JSON.parse(craw);
  } catch (errH1) {}
  var out = {};
  try {
    var all = calHolidayMap_(), today = kstToday(), k, d0 = isoShiftDays_(today, -3), d1 = isoShiftDays_(today, 400);
    for (k in all) if (all.hasOwnProperty(k) && k >= d0 && k <= d1) out[k] = all[k];
  } catch (errH2) {}
  try { CacheService.getScriptCache().put(PUSH_HOL_CACHE, JSON.stringify(out), 600); } catch (errH3) {}
  return out;
}

function devPing_(p) {
  try {
    var id = normText(p.dev).replace(/[^A-Za-z0-9_.:-]/g, '').slice(0, 48);
    if (!id) return false;
    var tok = normText(p.auth);
    var acc = accountByAuth(tok.toLowerCase());
    if (acc && acc.tv) return false;       /* TV 읽기 전용 세션은 기기 하트비트로 남기지 않는다 */
    var adm = !!(acc && acc.isAdmin) || adminOk(tok, p.ver);
    if (!acc && !adm) return false;
    var role = acc ? normText(acc.role) : ADMIN_ROLE;
    var kind = normText(p.devk); if (kind !== 'apk' && kind !== 'web') kind = 'web';
    var appv = normText(p.appv).slice(0, 24);
    var label = normText(p.devlbl).slice(0, 40);
    var o = pushGetObj_(DEV_PROP, { v: 1, list: {} });
    if (!o || typeof o !== 'object') o = { v: 1, list: {} };
    if (!o.list) o.list = {};
    var now = Date.now(), prev = o.list[id] || null;
    /* 알림 허용 여부 — 앱·웹 화면이 보내는 noti=1(허용)/0(미허용). 안 보내는 옛 하트비트(APK 서비스)는 이전 값을 유지 */
    var nraw = normText(p.noti), noti = (nraw === '1') ? 1 : ((nraw === '0') ? 0 : null);
    if (noti === null && prev && prev.noti != null) noti = prev.noti;
    if (prev && prev.at && now >= prev.at && now - prev.at < 45000 && prev.role === role && prev.appv === appv && prev.kind === kind && prev.noti === noti) return false;
    var rec = { id: id, kind: kind, label: label, role: role.slice(0, 24), adm: adm ? 1 : 0, appv: appv, at: now };
    if (noti !== null) rec.noti = noti;
    o.list[id] = rec;
    var keys = [], k;
    for (k in o.list) if (o.list.hasOwnProperty(k)) keys.push(k);
    if (keys.length > 80) {
      keys.sort(function (a, b) { return (o.list[a].at || 0) - (o.list[b].at || 0); });
      while (keys.length > 80) { var oldK = keys.shift(); delete o.list[oldK]; }
    }
    for (k in o.list) if (o.list.hasOwnProperty(k) && now - (o.list[k].at || 0) > DEV_KEEP_MS) delete o.list[k];
    pushSetObj_(DEV_PROP, o);
    return true;
  } catch (errD) { return false; }
}

function adminDevices_() {
  try { pwBackfill_(); } catch (errPB2) {}     /* unknown 비밀번호 상태를 서버 해시로 한 번 대조(v42) */
  var now = Date.now(), out = [], i, k, d;
  var subs = pushLoadSubs_();
  for (i = 0; i < subs.length; i++) {
    var s = subs[i];
    out.push({ id: 'sub:' + String(s.id || i), kind: 'webpush', label: normText(s.label), role: normText(s.role),
      adm: !!s.adm, vehicles: pushVehiclesFor_(s), appv: '', at: normText(s.lastAt || s.at), lastMs: 0,
      online: false, end: String(s.end || '').slice(-18), seen: Number(s.seen) || 0, noti: 1 });
  }
  var o = pushGetObj_(DEV_PROP, { v: 1, list: {} }), map = (o && o.list) || {};
  for (k in map) {
    if (!map.hasOwnProperty(k)) continue;
    d = map[k]; if (!d) continue;
    var devRec = { id: d.id, kind: d.kind || 'web', label: d.label || '', role: d.role || '', adm: !!d.adm,
      vehicles: pushVehiclesFor_({ role: d.role, adm: !!d.adm }), appv: d.appv || '', at: d.at || 0,
      lastMs: d.at || 0, online: !!(d.at && now - d.at <= 120000) };
    if (d.noti === 0 || d.noti === 1) devRec.noti = d.noti;
    out.push(devRec);
  }
  out.sort(function (a, b) { return (b.lastMs || 0) - (a.lastMs || 0); });
  /* 직책별 비밀번호 변경 현황 — 비밀번호 원문·해시는 절대 싣지 않는다(상태·시각만) */
  var accs = accountsLoad().list, pw = [], ai;
  for (ai = 0; ai < accs.length; ai++) {
    pw.push({ id: accs[ai].id, role: accs[ai].role, isAdmin: !!accs[ai].isAdmin, ro: !!accs[ai].ro,
      pwState: accs[ai].pwState || 'unknown',
      pwChangedAt: parseInt(accs[ai].pwChangedAt, 10) || 0,
      pwDefaultSeenAt: parseInt(accs[ai].pwDefaultSeenAt, 10) || 0 });
  }
  return { ok: true, now: now, devices: out, count: out.length, rules: pushRulesOut_(), accounts: pw };
}

/* 폰 알림(Web Push) 요청의 문 — Code.gs 의 doGet 은 doGetMain 으로 이름만 바꾸었고,
   이 함수가 push 요청만 먼저 받아 처리한 뒤 나머지는 doGetMain 으로 넘긴다. */
function doGet(e) {
  var p = (e && e.parameter) || {};
  try {
    /* 기기 하트비트 — 앱(APK)·웹이 dev 를 실어 보내면 마지막 접속·직책·버전을 남긴다(관리자 「폰별 알림 현황」) */
    try { if (p.dev) devPing_(p); } catch (errDev) { /* 하트비트 실패가 본 요청을 막지 않는다 */ }
    /* TV 자동 로그인 토큰(읽기 전용)은 push_rules·push_sub·push_unsub·push_added 문도 쓸 수 없다(v42) */
    if ((p.action === 'push_rules' || p.action === 'push_sub' || p.action === 'push_unsub' || p.action === 'push_added') && isTvTok_(p.auth)) return out({ ok: false, error: 'forbidden' });
    if (p.action === 'push_key') return out({ ok: true, key: pushVapidPub(), veh: pushMe_(p.auth, p.ver), ret: vehReturnMine_(p.auth, p.ver),
      rules: (authOk(p.auth, p.ver) ? pushRulesOut_() : null), rulesAt: Date.now(),
      holidays: (authOk(p.auth, p.ver) ? pushHolidaysOut_() : null) });
    /* 앱이 차량–직책 알림 규칙만 가볍게 받아 가는 문 (v2.1.12) — 앱을 다시 깔지 않아도
       새 차량·번호 변경·삭제가 그대로 반영된다. 응답은 push_key 의 rules·veh 와 같은 모양.
       v39 — 공휴일 목록(holidays)도 함께 내려 앱이 주말·공휴일 절전을 정확히 판단한다. */
    if (p.action === 'push_rules') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out({ ok: true, rules: pushRulesOut_(), veh: pushMe_(p.auth, p.ver), at: Date.now(), holidays: pushHolidaysOut_() });
    }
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
