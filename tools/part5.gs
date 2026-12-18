/* @PART push — 이 줄부터 끝까지는 편집기에서 Push.gs 파일 하나로 붙인다 */

/* ═══════════════════════════════════════════════════════════════════════════
   당일 배차 추가 → 직원 폰 알림 (Web Push, 앱을 꺼 둬도 울린다)
   ───────────────────────────────────────────────────────────────────────────
   흐름
     ① 앱에서 오늘 날짜 탭에 배차를 넣거나(doPost → applyDispatch) 구글 시트에서
        직접 오늘 탭에 이름을 넣으면(onChange 트리거 / 1분 트리거) 여기서 알아챈다.
     ② 오늘 탭의 배차 목록을 지난번 스냅샷과 비교해 **새로 생긴 줄만** 큐에 넣는다.
        (지우기·단순 수정·과거/미래 날짜는 울리지 않는다)
     ③ 등록된 기기(구독)마다 빈 페이로드 푸시를 보낸다 — VAPID(ES256) 서명만 붙인다.
        Apps Script 에는 crypto.subtle 이 없어 P-256 ECDSA 서명을 순수 JS(BigInt)로 한다.
        빈 페이로드라 aes128gcm 암호화가 필요 없다.
     ④ 폰의 서비스워커(sw.js)가 push 를 받아 ?action=push_pull 로 내용을 받아
        self.registration.showNotification(...) 으로 상단 알림을 띄운다.
        소리·진동은 폰의 알림 설정(무음·진동 모드)을 그대로 따른다.
   저장 위치는 모두 스크립트 속성이다(시트는 건드리지 않는다).
     push.subs.v1   구독 목록  [{id,key,end,label,role,seen,at}]
     push.queue.v1  아직 아무도 안 읽은 알림 큐 {seq, list:[{s,at,tab,veh,time,name,route,k}]}
     push.snap.v1   오늘 탭의 마지막 배차 목록 {tab,date,at,list:[{v,t,n,k}]}
     push.vapid.v1  VAPID 키 쌍(개인키) — 이 속성은 절대 응답에 싣지 않는다
     push.state.v1  마지막 발송 시각·결과 {at,pending,lastSent,lastErr}
   ═══════════════════════════════════════════════════════════════════════════ */

var PUSH_SUBJECT = 'mailto:chan19850228@gmail.com';   /* 푸시 서비스가 연락할 주소(VAPID sub) */
var PUSH_SUBS_PROP = 'push.subs.v1';
var PUSH_QUEUE_PROP = 'push.queue.v1';
var PUSH_SNAP_PROP = 'push.snap.v1';
var PUSH_KEY_PROP = 'push.vapid.v1';
var PUSH_STATE_PROP = 'push.state.v1';
var PUSH_NOTICE_PROP = 'push.notice.v1';   /* 마지막으로 알린 공지 지문 {k,at,text,seenAt} */
var PUSH_TTL = 300;            /* 초 — 꺼 둔 폰이 5분 안에 켜지면 받는다 */
var PUSH_SUB_MAX = 60;         /* 구독(기기) 최대 수 */
var PUSH_Q_KEEP = 30;          /* 큐에 남겨 두는 최근 알림 수 */
var PUSH_KEEP_MS = 20 * 60 * 1000;   /* 이보다 오래된 알림은 폰에 띄우지 않는다 */
var PUSH_GAP_MS = 12000;       /* 연달아 넣을 때 알림이 도배되지 않게 두 번 사이 간격 */
var PUSH_CURVE = null;         /* P-256 곡선 상수(BigInt) — 처음 쓸 때 만든다 */

/* ── 차량별 알림 대상 (직책) — 기본 표 ─────────────────────────────────
   예약·배차 알림은 그 차량을 맡은 계정에만 간다 — 다른 직책 폰은 울리지 않는다.
     3329 → 관리자(ADMIN_ROLE) 또는 대리
     5988 → 김팀장(직책에 '팀장' 이 들어가는 계정)
     3439 → 김주임(직책에 '김주임' 이 들어가는 계정)
     5330 → 위주임(직책에 '위주임' 이 들어가는 계정)
   이 표는 **기본값**이다. 실제로 쓰는 표는 pushVehRules_() 가 만든다 —
   차량 관리(vehicles.v1)에 담당이 적힌 차량은 담당 이름에서 직책을 뽑아 자동으로 잇는다.
   그래서 관리자가 [차량 관리]에서 차량을 새로 넣거나 담당을 고치면 앱을 다시 깔지 않아도
   그 차의 알림이 담당 폰으로 간다. 차량 목록에서 지운 차는 알림도 함께 멈춘다. */
var PUSH_VEH_RULES = [
  { no: '3329', role: '관리자' },
  { no: '3329', role: '대리' },
  { no: '5988', role: '팀장' },
  { no: '3439', role: '김주임' },
  { no: '5330', role: '위주임' }
];

/* 실제 알림 규칙 — {no, roles:[직책패턴,…]} 목록. 한 실행에서는 한 번만 계산하고(memo),
   실행이 바뀌어도 60초는 스크립트 캐시에서 꺼내 쓴다(구독 × 차량마다 다시 계산하지 않게).
   차량 관리자가 차를 넣고·고치고·지우면 pushRulesBust_() 가 캐시를 지워 즉시 반영한다. */
var PUSH_RULES_CACHE = 'push.rules.v1';
var PUSH_RULES_MEMO = null;
var PUSH_RULES_TTL = 60;          /* 초 — 캐시에 담아 두는 시간(관리자 수정은 bust 로 즉시) */

function pushRulesBust_() {
  PUSH_RULES_MEMO = null;
  try { CacheService.getScriptCache().remove(PUSH_RULES_CACHE); } catch (err) { /* 캐시가 없어도 그냥 계산 */ }
  return true;
}

/* 담당 이름 → 직책 패턴. 계정 직책 목록에 있는 이름을 먼저 찾고('박대리' → '대리', '위주임' → '위주임'),
   맞는 직책이 없으면 이름 그대로 둔다(그 이름을 직책에 넣은 계정만 받는다). */
function pushDriverRoles_(no, drv) {
  var out = [], d = normText(drv).replace(/\s+/g, ''), rs, i, r;
  if (!d) return out;
  try { rs = roleNames(); } catch (err) { rs = []; }
  for (i = 0; i < rs.length; i++) {
    r = normText(rs[i]).replace(/\s+/g, '');
    if (r && d.indexOf(r) >= 0 && out.indexOf(r) < 0) out.push(r);
  }
  /* 3439 담당의 다른 이름(김재성)도 직책표에 있으면 함께 본다 */
  var alias = DRV_ALIAS[String(no == null ? '' : no)] || [];
  for (i = 0; i < alias.length; i++) {
    r = normText(alias[i]).replace(/\s+/g, '');
    if (r && d.indexOf(r) >= 0 && out.indexOf(r) < 0) out.push(r);
  }
  if (!out.length) out.push(d);
  return out;
}

/* ── 차량 알림 규칙의 보조 저장소 (차량 관리 화면과 함께 움직인다) ───────
   veh.rules.v1   { '3333': ['관리자','대리'], … }   번호를 바꿔 온 차가 물려받은 직책
   veh.retired.v1 ['3439', …]                        차량 목록에서 지운 번호(기본 표에 있어도 알리지 않는다)
   차량 목록(vehicles.v1)은 앱·TV 가 그대로 읽으므로 건드리지 않고 따로 둔다. */
var VEH_EXTRA_PROP = 'veh.rules.v1';
var VEH_RETIRED_PROP = 'veh.retired.v1';

function vehExtraLoad_() {
  var out = {};
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(VEH_EXTRA_PROP);
    if (!raw) return out;
    var o = JSON.parse(raw), k, i, arr, list;
    for (k in o) {
      if (!o.hasOwnProperty(k) || !/^\d{4}$/.test(k)) continue;
      arr = (Object.prototype.toString.call(o[k]) === '[object Array]') ? o[k] : [];
      list = [];
      for (i = 0; i < arr.length; i++) {
        var r = normText(arr[i]).replace(/\s+/g, '');
        if (r && list.indexOf(r) < 0) list.push(r);
      }
      if (list.length) out[k] = list;
    }
  } catch (err) { /* 없으면 빈 표 */ }
  return out;
}

function vehExtraSave_(o) {
  try { PropertiesService.getScriptProperties().setProperty(VEH_EXTRA_PROP, JSON.stringify(o || {})); } catch (err) { /* 무시 */ }
  try { pushRulesBust_(); } catch (err2) { /* 무시 */ }
}

function vehRetiredLoad_() {
  var out = [];
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(VEH_RETIRED_PROP);
    if (raw) {
      var o = JSON.parse(raw), i;
      if (Object.prototype.toString.call(o) === '[object Array]') {
        for (i = 0; i < o.length; i++) if (/^\d{4}$/.test(normText(o[i]))) out.push(normText(o[i]));
      }
    }
  } catch (err) { /* 없으면 빈 목록 */ }
  return out;
}

function vehRetiredSave_(list) {
  try { PropertiesService.getScriptProperties().setProperty(VEH_RETIRED_PROP, JSON.stringify(list || [])); } catch (err) { /* 무시 */ }
  try { pushRulesBust_(); } catch (err2) { /* 무시 */ }
}

/* 차량 목록에서 지운 번호 — 알림 규칙에서 뺀다(지운 차의 폰이 계속 울리지 않게) */
function vehRetire_(no) {
  no = vehNo_(no);
  if (!no) return false;
  var list = vehRetiredLoad_();
  if (list.indexOf(no) < 0) { list.push(no); vehRetiredSave_(list); }
  return true;
}

/* 다시 넣은 번호 — 지운 목록에서 빼 알림을 살린다 */
function vehUnretire_(no) {
  no = vehNo_(no);
  if (!no) return false;
  var list = vehRetiredLoad_(), out = [], i, ch = false;
  for (i = 0; i < list.length; i++) {
    if (list[i] === no) { ch = true; continue; }
    out.push(list[i]);
  }
  if (ch) vehRetiredSave_(out);
  return ch;
}

/* 번호 하나의 기본 표 규칙(관리자·대리 등) */
function pushRulesOfNo_(no) {
  var out = [], i, x;
  for (i = 0; i < PUSH_VEH_RULES.length; i++) {
    x = PUSH_VEH_RULES[i];
    if (x.no === no && out.indexOf(x.role) < 0) out.push(x.role);
  }
  return out;
}

/* 지금 쓰는 알림 규칙 — 세 가지를 합친다.
   ① 기본 표(PUSH_VEH_RULES)의 번호별 직책
   ② 차량 목록(vehicles.v1)의 담당 이름에서 뽑은 직책('박대리' → '대리')
   ③ 번호를 바꿔 온 차가 물려받은 직책(veh.rules.v1)  ← 번호만 바뀌고 담당·관리자 알림은 이어진다
   · 차량 목록에서 지운 번호(veh.retired.v1)는 ①·③ 을 모두 거부한다 — 지운 차는 알림도 멈춘다.
   · 목록에 없고 지운 적도 없는 기본 표 번호(예: 5330)는 그대로 살려 둔다 — 알림이 통째로 빠지지 않게
   · 목록을 못 읽었을 때(빈 목록)는 기본 표를 그대로 쓴다. */
function pushVehRules_() {
  if (PUSH_RULES_MEMO) return PUSH_RULES_MEMO;
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (err) { cache = null; }
  if (cache) {
    try {
      var raw = cache.get(PUSH_RULES_CACHE);
      if (raw) {
        var got = JSON.parse(raw);
        if (got && got.list && got.list.length) { PUSH_RULES_MEMO = got.list; return PUSH_RULES_MEMO; }
      }
    } catch (err2) { /* 깨진 캐시는 무시하고 다시 만든다 */ }
  }
  var list = [], extra = {}, retired = [], i, j, x, pats;
  try { list = vehiclesLoad(); } catch (err3) { list = []; }
  try { extra = vehExtraLoad_(); } catch (err4) { extra = {}; }
  try { retired = vehRetiredLoad_(); } catch (err5) { retired = []; }
  var out = [], seen = {};
  function addRule(no, roles) {
    var k = 0, o = null;
    for (k = 0; k < out.length; k++) if (out[k].no === no) o = out[k];
    if (!o) { o = { no: no, roles: [] }; out.push(o); }
    for (k = 0; k < roles.length; k++) if (roles[k] && o.roles.indexOf(roles[k]) < 0) o.roles.push(roles[k]);
  }
  for (i = 0; i < list.length; i++) {
    var no = vehNo_(list[i] && list[i].no);
    if (!no || seen[no]) continue;
    seen[no] = 1;
    if (retired.indexOf(no) >= 0) continue;      /* 지운 차 — 목록에 다시 생겼을 때만 산다 */
    addRule(no, pushRulesOfNo_(no));
    addRule(no, extra[no] || []);
    pats = pushDriverRoles_(no, list[i] && list[i].driver);
    addRule(no, pats);
  }
  /* 목록에 아직 없는 기본 표 번호 — 지운 적이 없으면 계속 알린다 */
  for (j = 0; j < PUSH_VEH_RULES.length; j++) {
    x = PUSH_VEH_RULES[j];
    if (seen[x.no] || retired.indexOf(x.no) >= 0) continue;
    seen[x.no] = 1;
    addRule(x.no, pushRulesOfNo_(x.no));
  }
  if (!out.length) {                     /* 차량 목록도 기본 표도 못 읽었다 — 그래도 알림이 살아 있게 */
    for (j = 0; j < PUSH_VEH_RULES.length; j++) addRule(PUSH_VEH_RULES[j].no, pushRulesOfNo_(PUSH_VEH_RULES[j].no));
  }
  PUSH_RULES_MEMO = out;
  if (cache) { try { cache.put(PUSH_RULES_CACHE, JSON.stringify({ list: out, at: Date.now() }), PUSH_RULES_TTL); } catch (err6) { /* 무시 */ } }
  return out;
}

/* 앱에 내려줄 모양(push_key · push_rules) — 목록은 그대로, 계산 도중 예외는 빈 배열 */
function pushRulesOut_() {
  try { return pushVehRules_(); } catch (err) { return []; }
}

/* 구독에 적힌 직책·관리자 여부 — 등록할 때 토큰으로 확인해 둔 값이다 */
function pushSubRole_(sub) { return normText(sub && sub.role).replace(/\s+/g, ''); }

/* 이 기기가 그 차량 알림을 받는가 — 지금 쓰는 규칙(pushVehRules_)으로 본다 */
function pushAllows_(sub, veh) {
  var no = normText(veh).replace(/\s+/g, ''), r = pushSubRole_(sub), adm = !!(sub && sub.adm), i, j, x, p, rules;
  if (!no || (!r && !adm)) return false;
  try { rules = pushVehRules_(); } catch (err) { rules = PUSH_VEH_RULES; }
  for (i = 0; i < rules.length; i++) {
    x = rules[i];
    if (x.no !== no) continue;
    var rr = x.roles || (x.role ? [x.role] : []);
    for (j = 0; j < rr.length; j++) {
      p = rr[j];
      if (p === ADMIN_ROLE && adm) return true;
      if (r && r.indexOf(p) >= 0) return true;
    }
  }
  return false;
}

/* 이 기기가 받는 차량 번호들 — 설정 화면 안내·진단에 쓴다 */
function pushVehiclesFor_(sub) {
  var out = [], seen = {}, i, rules;
  try { rules = pushVehRules_(); } catch (err) { rules = PUSH_VEH_RULES; }
  for (i = 0; i < rules.length; i++) {
    if (seen[rules[i].no]) continue;
    if (pushAllows_(sub, rules[i].no)) { seen[rules[i].no] = 1; out.push(rules[i].no); }
  }
  return out;
}

/* 토큰 → {role, adm} — 구독에 '누가 등록했는지'를 남긴다(앱이 보낸 값은 믿지 않는다) */
function pushAccountOf_(tok) {
  var a = null;
  try { a = accountByAuth(normText(tok).toLowerCase()); } catch (err) { a = null; }
  return { role: normText(a && a.role), adm: !!(a && a.isAdmin) };
}

/* ── 스크립트 속성 읽고 쓰기 ───────────────────────────────────────────── */
function pushProps_() { return PropertiesService.getScriptProperties(); }

function pushGetObj_(key, dflt) {
  try {
    var raw = pushProps_().getProperty(key);
    if (!raw) return dflt;
    var o = JSON.parse(raw);
    return (o == null) ? dflt : o;
  } catch (err) { return dflt; }
}

function pushSetObj_(key, o) {
  try { pushProps_().setProperty(key, JSON.stringify(o)); } catch (err) { /* 한도 초과 등 — 다음에 다시 */ }
}

/* 읽고-고쳐-쓰기 사이에 트리거와 앱 요청이 겹치지 않게 짧게 잠근다.
   잠금을 못 잡아도 실패시키지 않고 그대로 진행한다(다음 트리거가 다시 맞춘다). */
function pushLock_(fn) {
  var lock = null, got = false;
  try { lock = LockService.getScriptLock(); got = lock.tryLock(5000); } catch (err) { lock = null; got = true; }
  try { return fn(); }
  finally { if (lock && got) { try { lock.releaseLock(); } catch (err2) {} } }
}

function pushLoadSubs_() {
  var o = pushGetObj_(PUSH_SUBS_PROP, null);
  var list = (o && o.list) ? o.list : (Object.prototype.toString.call(o) === '[object Array]' ? o : []);
  return (Object.prototype.toString.call(list) === '[object Array]') ? list : [];
}
function pushSaveSubs_(list) { pushSetObj_(PUSH_SUBS_PROP, { v: 1, list: list || [] }); }

/* ── 바이트·base64url·16진수 ───────────────────────────────────────────── */
function pushRandBytes_(n) {
  var out = [], s, i;
  while (out.length < n) {
    s = String(Utilities.getUuid()).replace(/-/g, '');
    for (i = 0; i < s.length && out.length < n; i += 2) out.push(parseInt(s.substr(i, 2), 16) & 255);
  }
  return out;
}
function pushBytesHex_(b) {
  var s = '', i, v;
  for (i = 0; i < b.length; i++) { v = b[i] & 255; s += (v < 16 ? '0' : '') + v.toString(16); }
  return s;
}
function pushHexBytes_(h) {
  var out = [], i, s = String(h || '').replace(/^0x/i, '');
  if (s.length % 2) s = '0' + s;
  for (i = 0; i < s.length; i += 2) out.push(parseInt(s.substr(i, 2), 16) & 255);
  return out;
}
function pushB64Bytes_(bytes) {
  try { return Utilities.base64EncodeWebSafe(bytes).replace(/=+$/, ''); } catch (err) { return ''; }
}
function pushStrBytes_(s) {
  try { return Utilities.newBlob(String(s), 'text/plain', 'x').getBytes(); } catch (err) { return []; }
}
function pushB64Str_(s) { return pushB64Bytes_(pushStrBytes_(s)); }
function pushSha256Hex_(s) {
  return pushBytesHex_(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, String(s), Utilities.Charset.UTF_8));
}

/* ── P-256 곡선 (ES256 서명용) ──────────────────────────────────────────
   Apps Script V8 에는 crypto.subtle 이 없으므로 BigInt 로 직접 계산한다.
   BigInt 리터럴(1n)은 쓰지 않고 BigInt('0x…') 로 만든다(편집기 파서 호환). */
function pushCurve_() {
  if (PUSH_CURVE) return PUSH_CURVE;
  var B = BigInt;
  PUSH_CURVE = {
    p: B('0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff'),
    a: B('0xffffffff00000001000000000000000000000000fffffffffffffffffffffffc'),
    b: B('0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b'),
    n: B('0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551'),
    gx: B('0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296'),
    gy: B('0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5'),
    zero: B(0), one: B(1), two: B(2), three: B(3)
  };
  return PUSH_CURVE;
}
function pushMod_(a, m) {
  var r = a % m;
  return (r < pushCurve_().zero) ? (r + m) : r;
}
/* a 의 m 에 대한 역원 (확장 유클리드) */
function pushInv_(a, m) {
  var c = pushCurve_(), Z = c.zero, O = c.one;
  var t = Z, nt = O, r = m, nr = pushMod_(a, m), q, tmp;
  while (nr !== Z) {
    q = (r - (r % nr)) / nr;
    tmp = t - q * nt; t = nt; nt = tmp;
    tmp = r - q * nr; r = nr; nr = tmp;
  }
  if (r !== O) return null;
  return pushMod_(t, m);
}
/* 점 덧셈(아핀) — P, Q 는 [x, y] 또는 null(무한원점) */
function pushPtAdd_(P, Q) {
  var c = pushCurve_(), Z = c.zero, lam, x, y;
  if (!P) return Q;
  if (!Q) return P;
  if (P[0] === Q[0]) {
    if (pushMod_(P[1] + Q[1], c.p) === Z) return null;
    lam = pushMod_((c.three * P[0] * P[0] + c.a) * pushInv_(c.two * P[1], c.p), c.p);
  } else {
    lam = pushMod_((Q[1] - P[1]) * pushInv_(Q[0] - P[0], c.p), c.p);
  }
  x = pushMod_(lam * lam - P[0] - Q[0], c.p);
  y = pushMod_(lam * (P[0] - x) - P[1], c.p);
  return [x, y];
}
/* 점 k 배 */
function pushPtMul_(k, P) {
  var c = pushCurve_(), Z = c.zero, O = c.one, R = null, Q = P;
  while (k > Z) {
    if ((k & O) === O) R = pushPtAdd_(R, Q);
    Q = pushPtAdd_(Q, Q);
    k = k >> O;
  }
  return R;
}
function pushHex64_(v) {
  var s = v.toString(16);
  while (s.length < 64) s = '0' + s;
  return (s.length > 64) ? s.slice(s.length - 64) : s;
}

/* VAPID 키 쌍 — 처음 한 번만 만들고 스크립트 속성에 둔다(개인키는 응답에 싣지 않는다) */
function pushVapid_() {
  var k = pushGetObj_(PUSH_KEY_PROP, null);
  if (k && k.d && k.x && k.y) return k;
  return pushLock_(function () {
    var k2 = pushGetObj_(PUSH_KEY_PROP, null);
    if (k2 && k2.d && k2.x && k2.y) return k2;
    var c = pushCurve_(), d, P, guard = 0, out;
    do {
      d = pushMod_(BigInt('0x' + pushBytesHex_(pushRandBytes_(48))), c.n - c.one) + c.one;
      P = pushPtMul_(d, [c.gx, c.gy]);
      guard++;
    } while ((!P || (P[0] === c.zero && P[1] === c.zero)) && guard < 5);
    if (!P) throw new Error('vapid key failed');
    out = { d: pushHex64_(d), x: pushHex64_(P[0]), y: pushHex64_(P[1]), at: stampNow() };
    pushSetObj_(PUSH_KEY_PROP, out);
    return out;
  });
}

/* 앱(pushManager.subscribe)에 건네는 공개키 — 65바이트 비압축점 0x04‖X‖Y 의 base64url */
function pushVapidPub() {
  var k = pushVapid_();
  return pushB64Bytes_(pushHexBytes_('04' + k.x + k.y));
}

/* ES256 JWT 서명: r‖s (64바이트) 16진수 */
function pushEcdsaSign_(dHex, msgHex) {
  var c = pushCurve_(), Z = c.zero, d = BigInt('0x' + dHex), z = BigInt('0x' + msgHex);
  var k, R, r, s, kinv, half = c.n >> c.one, guard = 0;
  do {
    k = pushMod_(BigInt('0x' + pushBytesHex_(pushRandBytes_(48))), c.n - c.one) + c.one;
    R = pushPtMul_(k, [c.gx, c.gy]);
    r = pushMod_(R[0], c.n);
    kinv = pushInv_(k, c.n);
    s = pushMod_(kinv * (z + r * d), c.n);
    guard++;
  } while ((r === Z || s === Z) && guard < 8);
  if (s > half) s = c.n - s;          /* low-s (표준 검증기와 호환) */
  return pushHex64_(r) + pushHex64_(s);
}

function pushOrigin_(endpoint) {
  var m = /^(https?:\/\/[^\/?#]+)/i.exec(String(endpoint || ''));
  return m ? m[1] : '';
}

/* 푸시 서비스에 붙이는 Authorization 헤더 (RFC 8292) */
function pushVapidAuth_(endpoint) {
  var k = pushVapid_(), aud = pushOrigin_(endpoint);
  var exp = Math.floor(Date.now() / 1000) + 6 * 3600;
  var body = pushB64Str_('{"typ":"JWT","alg":"ES256"}') + '.' +
    pushB64Str_('{"aud":"' + aud + '","exp":' + exp + ',"sub":"' + PUSH_SUBJECT + '"}');
  var sig = pushEcdsaSign_(k.d, pushSha256Hex_(body));
  return 'vapid t=' + body + '.' + pushB64Bytes_(pushHexBytes_(sig)) + ', k=' + pushVapidPub();
}

/* ── 구독(기기) 등록·해제 ──────────────────────────────────────────────── */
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
