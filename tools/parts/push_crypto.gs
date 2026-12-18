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
