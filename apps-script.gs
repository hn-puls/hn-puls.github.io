/**
 * 배차 일정표 — 구글 시트 읽기·쓰기용 Apps Script (웹 앱) — v14 통합본
 * ────────────────────────────────────────────────────────────
 * 이 파일 하나로 앱과 시트가 양쪽으로 연동된다.
 *   · 모든 요청(GET·POST)은 로그인 토큰 `auth` 를 실어야 한다(authOk). 없거나 틀리면
 *     {"ok":false,"error":"unauthorized"} 만 돌려주고 시트는 열지 않는다.
 *     auth = SHA-256(직책 비밀번호 원문 + ':hn-puls-auth-2026') — 앱이 로그인할 때 만든다.
 *     허용 목록은 **스크립트 속성**(`auth.v1`, {"tokens":[…]})에만 있고 이 파일에는 없다(공개 저장소에 올라간다).
 *   · 로그인       ?action=login&auth=…   → {"ok":true,"role":"대리","isAdmin":false} | {"ok":false,"error":"invalid_password"}
 *   · 읽기(doGet)  ?action=tabs            → {"ok":true,"tabs":["12-14","12-15",…]}
 *                  ?action=read&tab=12-15  → 그 탭 내용을 CSV 로 (gviz 의 1분 캐시를 건너뛴다)
 *                  ?action=presence&nick=김기사 → {"ok":true,"online":["김기사","박대리"]}
 *                    (맨 위 '접속 중' 표시 — 최근 60초 안에 두드린 닉네임. 시트는 안 건드린다)
 *                  ?action=access&role=대리  → {"ok":true,"logged":true} (직원 시간별 접속 기록)
 *                  ?action=admin_logs       → 관리자 토큰만: {activity:[…], access:[…], roles:[…], accounts:[…]}
 *   · 쓰기(doPost)  {secret, action:'dispatch', op:'add'|'edit'|'del', tab, veh, name, time,
 *                   route, matchTime, matchName, actor}
 *                  {secret, action:'calendar', op:'add'|'edit'|'del', tab, day, month,
 *                   text, matchText, actor}
 *                  {secret, action:'admin', op:'admin_account_add'|'admin_account_rename'|
 *                   'admin_account_password'|'admin_account_delete', id, role, newAuth, hash}
 *                  {secret, action:'self_password', newAuth, hash}   ← 로그인한 직책이 자기 비밀번호 변경(현재 비번 대조 없음)
 *                  → {"ok":true,"op":…,"row":…,"logged":true}
 *
 * v14 에서 달라진 점 (통계 — 이용객별 차량 탑승 횟수)
 *  · `admin_stats` 의 `people` 이 `[이름, 총횟수, {3329:n, 5988:n, 3439:n}]` 로 차량별 횟수를 함께 준다.
 *    스냅샷(`stats.snap.v1.*`)의 차량 칸에서 그대로 세므로 예전 스냅샷도 그대로 집계된다(새 속성 없음).
 *
 * v10 에서 달라진 점 (관리자 7종: 읽기 전용·강제 로그아웃·긴급 공지·통계·차량 메모)
 *  · 계정에 `ro`(읽기 전용) · `ver`(세션 세대) · `kickedAt` 을 더했다. `ro` 계정의 쓰기 요청
 *    (배차·달력·차량 메모)은 시트를 열지 않고 {"ok":false,"error":"readonly"} 로 거부한다.
 *  · `admin_account_kick` 은 계정의 `ver` 을 1 올린다. 앱은 로그인 응답의 `ver` 을 저장해 모든 요청에
 *    `&ver=` 로 싣고, `ver` 이 한 번이라도 올라간 계정은 값이 다르면 unauthorized 가 된다
 *    → 그 직책으로 로그인해 둔 기기는 다음 두드림(5초)에서 잠금 화면으로 돌아간다.
 *  · 긴급 공지: 스크립트 속성 `notice.v1` = {text, updatedAt, by}. `presence` 응답에 늘 함께 실어
 *    앱이 5초마다 새 공지를 받는다. 관리자만 `admin_notice_set` 으로 등록·수정·삭제(빈 글자 = 삭제).
 *  · 차량 메모: 스크립트 속성 `vehicle.notes.v1` = {"3329":{text,by,updatedAt},…}. 읽기 `?action=vnotes`,
 *    쓰기 POST {action:'vehicle', op:'set', veh, text} (읽기 전용 계정은 거부).
 *  · 통계 스냅샷: 배차 탭을 읽거나(read) 배차를 쓰면(add/edit/del) 그 날짜의 배차 목록을
 *    `stats.snap.v1.<YYYY-MM-DD>` 에 저장하고 `stats.index.v1` 에 날짜·크기를 남긴다. 시트에서 그 탭이
 *    나중에 지워져도 마지막 스냅샷으로 통계가 유지된다. 관리자는 `?action=admin_stats&sync=1`(시트 지금
 *    동기화)과 월별 집계(차량별·이용객별·연차)를 받는다. 편집기·트리거용 `syncAllSnapshots()`,
 *    매일 1회 트리거를 거는 `setupDailySync()` 도 있다.
 *
 * v9 에서 달라진 점 (관리자 동적 계정 관리)
 *  · 계정(직책 이름·비밀번호)을 스크립트 속성 `accounts.v1` 에서 관리한다. 앱은 더 이상 직책·비밀번호
 *    해시 표를 갖지 않고, 로그인할 때 `?action=login&auth=<SHA-256(비밀번호+AUTH_SALT)>` 한 번으로
 *    서버에서 직책을 받는다(맞지 않으면 {ok:false, error:'invalid_password'}).
 *  · 관리자 화면의 '계정 관리' 가 POST `{action:'admin', op:'admin_account_add'|'admin_account_rename'|
 *    'admin_account_password'|'admin_account_delete'}` 로 계정을 수여·변경·삭제한다(관리자 토큰만).
 *    → 비밀번호를 바꾸면 그 직책의 옛 토큰이 사라져 그 기기는 다음 요청에서 잠금 화면으로 돌아간다.
 *  · `?action=admin_logs` 가 `roles`(현재 직책 목록)와 `accounts`({id, role, isAdmin, updatedAt})를
 *    함께 돌려준다. 해시·토큰은 절대 내려보내지 않는다.
 *  · 피클 미니앱 백엔드가 쓰는 **서비스 토큰**(`service.v1`)은 읽기·쓰기를 그대로 하고 관리자 기능은 못 쓴다.
 *    직원 비밀번호를 모두 바꿔도 미니앱이 끊기지 않는다.
 *
 * 붙이는 방법 (한 번만)
 *  1) 구글 시트(1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k) → 확장 프로그램 → Apps Script
 *  2) 편집기의 기존 코드를 모두 지우고 이 파일 내용을 통째로 붙여넣고 저장
 *     · 처음 한 번 스크립트 속성 `seed.pw.v1` 에 "직책=비밀번호" 를 적고 `setupFromSeed()` 를 실행해 계정을 심는다
 *       (심은 뒤 그 속성은 저절로 지워진다). 또는 `setupAccounts([["<auth>","직책","<hash>"], …])` 를 직접 실행한다.
 *  3) 배포 → 배포 관리 → (연필) 편집 → 버전 '새 버전' → 배포
 *     · 다음 사용자로 실행: 나 · 액세스 권한: 모든 사용자
 *     → 주소(.../exec)는 그대로 유지된다. 주소가 바뀌었다면 앱 → ⚙ 설정 → 시트 자동 연동에 붙여넣기
 *  4) 확인: 브라우저에서 <주소>?action=tabs 를 열면 탭 목록 JSON 이 보인다.
 *
 * v8 에서 달라진 점 (관리자 계정 · 접속 기록)
 *  · 관리자 토큰을 스크립트 속성 `admin.v1`({"tokens":[…]})에 따로 둔다. 관리자 토큰은
 *    `auth.v1` 에도 들어 있어 읽기·쓰기는 그대로 되지만,
 *      – `?action=presence` 는 목록에 관리자를 넣지 않고(스텔스),
 *      – `?action=access` 는 아무것도 기록하지 않으며,
 *      – `?action=admin_logs` 만 열린다(직원 토큰이면 {"ok":false,"error":"forbidden"}).
 *  · 직원 앱이 로그인·포그라운드 복귀 때 `?action=access&role=<직책>` 을 한 번 보낸다.
 *    서버는 같은 직책이 3분 안에 또 오면 기록하지 않고(디바운스), 스크립트 속성
 *    `access.log.v1.*` 에 {t(epoch ms), role} 로 최근 1,000건을 남긴다(시트는 건드리지 않는다).
 *  · `admin_logs` 는 시트 `활동기록`(최근 400줄)과 위 접속 기록을 함께 돌려준다.
 *
 * v7 에서 달라진 점 (검색엔진 차단 · 서버 인증)
 *  · 모든 GET·POST 가 `auth` 토큰을 요구한다(위 설명). 토큰은 스크립트 속성에만 있고, 이 파일은 없다.
 *  · 앱(src/app.js)은 로그인할 때 만든 토큰을 ds.auth.v1(v:4)에 두고 모든 요청에 싣는다.
 *
 * v6 에서 달라진 점 (맨 위 '접속 중' 닉네임 표시)
 *  · ?action=presence&nick=<닉네임> 를 더했다. 앱이 5초마다 두드리면 그 닉네임의 마지막 활동
 *    시각을 CacheService(스크립트 캐시)에 적고, 최근 60초 안에 활동한 닉네임을 가나다순으로 돌려준다.
 *    → 시트에 탭을 만들지도, 활동기록을 남기지도 않는다(5초마다 쓰면 시트가 지저분해진다).
 *  · 읽기(tabs·read)·쓰기(dispatch·calendar)는 v5 와 똑같이 동작한다.
 *
 * v5 에서 달라진 점 (닉네임 로그인 · 작성자 기록 · 달력 연동)
 *  · 쓰기 요청에 실린 `actor`(닉네임)를 시트 `활동기록` 탭에 한 줄씩 남긴다.
 *    탭이 없으면 헤더(시각 | 작성자 | 구분 | 날짜/탭 | 내용)와 함께 자동으로 만든다.
 *    → 배차 셀·달력 셀의 서식은 건드리지 않고, 누가 무엇을 했는지 시트에서 그대로 확인된다.
 *  · 달력(연차·행사) 쓰기(action:'calendar') 를 더했다. 달력 탭의 날짜 숫자 아래 칸에
 *    한 줄씩 추가(add)·수정(edit)·삭제(del) 한다. 병합에 가려진 칸은 건너뛴다.
 *  · 읽기(tabs·read)는 v4 와 같다.
 *
 * v4 에서 달라진 점 (지금 배포본과 같은 동작)
 *  · 배차가 **2행으로 세로 병합**된 탭(12-15 등)에서 병합에 가려진 아래 행에 쓰지 않는다.
 *    → 새 배차는 '병합의 윗행 + 네 칸 모두 빈' 첫 줄에 들어간다.
 *  · 읽기·매칭은 getDisplayValues() — getValues() 의 시간은 1899년 Date 라
 *    서울 LMT(+8:27) 때문에 '23:55' 가 어긋나 행을 못 찾았다.
 *  · (이름+시간)으로 행을 못 찾으면 그 차량 칸에서 그 시간의 행이 **딱 하나일 때만** 그 행으로 쓴다.
 *  · 이름 비교는 공백·보이지 않는 문자를 무시한다. 병합된 칸은 왼쪽 위 칸에만 쓴다.
 *  · 시간은 'HH:MM' 으로 맞춰 쓴다(9:05 · 0905 · 오후 11:55 · Date 모두).
 */

var SHEET_ID = '1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k';
/* 지난 날짜 배차표 보관 시트 (2026-12-18 v39) — 기준일에서 PAST_KEEP_DAYS 가 지난 날짜 탭을 이 시트로 옮긴다.
   본 시트(일정표 및 달력)는 최근 며칠만 남아 가볍게 돌고, 과거 조회(admin_past·admin_search·ride_stats)가
   이 시트까지 함께 읽는다. Drive 폴더는 본 시트와 같다(내 드라이브). */
var PAST_SHEET_ID = '1Ze4Q0PxckSX12bdtB5PyxwUzGUfuJQsu_QdP7V8Cypk';
var PAST_SHEET_PROP = 'past.sheet.v1';   /* 시트 ID 를 바꿀 때 속성으로 덮어쓸 수 있다 */
var PAST_KEEP_DAYS = 7;                  /* 오늘 포함 최근 7일은 본 시트에 남긴다(운행일지·장거리 3건·시트 복사) */
var PAST_ARCHIVE_CACHE = 'past.archive.v1';  /* 하루 한 번만 이관하도록 적어 두는 날짜 */
/* 지난달력 백업 (2026-12-22 v48, chris 님 지시) — 지난 날짜 탭(일일 배차·지난 달 달력)을 통째로 복사해 두고
   지난 달력 데이터(연차·회사일정·예약·배차·전달사항)를 '백업요약' 탭에 날짜순으로 모은다.
   daily 04:10 reserveHidePastRows 트리거에 연동한다(syncPastCalendarBackup_). */
var PAST_CAL_BACKUP_ID = '19qeDNfRM4DH2EsnpJW9EgRN8fLUoy8dOk623Y0rw4ic';   /* '지난달력 백업' 스프레드시트 */
var PAST_CAL_BACKUP_PROP = 'pastcal.backup.v1';          /* 시트 ID 를 바꿀 때 속성으로 덮어쓸 수 있다 */
var PAST_BACKUP_TAB = '백업요약';
var PAST_BACKUP_INDEX_TAB = '탭목록';
var PAST_BACKUP_HEAD = ['날짜', '요일', '구분', '내용/이름', '세부내용', '출처탭', '백업일시'];
var PAST_BACKUP_INDEX_HEAD = ['탭이름', '유형', '기간', '행수', '열수', '내용해시', '원본삭제', '백업일시'];
var PAST_BACKUP_CACHE = 'pastcal.backup.at.v1';   /* 하루 한 번만 돌도록 적어 두는 날짜 */
var SECRET = 'pickle-bus-2026';
var AUTH_SALT = ':hn-puls-auth-2026';   /* 앱(src/app.js AUTH_SALT)과 같은 글자 — 이 파일에 토큰 목록은 없다 */
var AUTH_PROP = 'auth.v1';             /* 스크립트 속성 키 — {"tokens":["<64 hex>",…]} */
var ADMIN_PROP = 'admin.v1';           /* 관리자 토큰만 — {"tokens":["<64 hex>",…]} (auth.v1 에도 들어 있다) */
var ACCESS_PROP = 'access.log.v1';     /* 직원 접속 기록 — 조각(.0 .1 …)으로 나눠 담는다 */
var ACCESS_META = 'access.log.v1.meta';   /* {"n":조각 수} */
var ACCESS_CHUNK = 6000;               /* 한 조각(속성 하나)에 담는 글자 수 — 속성 값 한도(9KB)보다 작게 */
var ACCESS_KEEP = 1000;                /* 최근 1,000건만 유지 */
var ACCESS_GAP_MS = 180000;            /* 같은 직책은 3분 안에 또 와도 1건만 */
var ACCT_PROP = 'accounts.v1';         /* 계정 목록 — {"seq":n,"list":[{id,role,hash,auth,isAdmin,updatedAt}]} */
var SERVICE_PROP = 'service.v1';       /* 서비스 토큰(피클 미니앱 백엔드) — {"tokens":[…]}. 관리자 기능은 못 쓴다 */
var NOTICE_PROP = 'notice.v1';         /* 긴급 한 줄 공지 — {text, updatedAt, by} (빈 text = 없음) */
var VNOTE_PROP = 'vehicle.notes.v1';   /* 차량 전달사항 — {"3329":{text,by,updatedAt}, …} */
var VEH_PROP = 'vehicles.v1';          /* 차량 목록 — {v:1, list:[{no:'3329',color:1}, …], updatedAt} */
var TRASH_PROP = 'trash.v1';           /* 지운 배차 휴지통 — {seq:n, list:[{id,tab,date,veh,time,name,route,memo,by,at,restoredAt}]} */
var TRASH_MAX = 100;                   /* 휴지통에 남기는 최근 삭제 수 */
var HIDE_CACHE = 'hide.past.v1';       /* 지난 날짜 탭 숨김을 마지막으로 돈 시각(캐시) */
var HIDE_EVERY_SEC = 3600;             /* 탭 목록을 읽을 때 지난 날짜 숨김은 1시간에 한 번만 */
var CALOWN_PROP = 'cal.owners.v1';     /* 달력 일정 작성자 — {"YYYY-MM-DD|정규화된 글":"직책"} */
var CALOWN_MAX = 2000;                 /* 기억하는 달력 일정 수 — 넘으면 오래된 것부터 지운다 */
var CALMETA_PREFIX = 'cal.meta.v1.';   /* 달력 일정 등록·수정 일시 — 달마다 속성 하나: cal.meta.v1.YYYY-MM,
                                          {"YYYY-MM-DD|정규화된 글":{at,by,mat,mby}} */
var STAT_PROP = 'stats.snap.v1.';      /* 날짜별 배차 스냅샷 — stats.snap.v1.<YYYY-MM-DD> */
var STAT_IDX = 'stats.index.v1';       /* {"v":2,"dates":[…],"size":{date:bytes},"total":bytes} */
var STAT_KEEP_DAYS = 400;              /* 스냅샷으로 남기는 최대 날짜 수 */
var STAT_BUDGET = 260000;              /* 스냅샷 전체 크기 한도(글자) — 스크립트 속성 500KB 안에서 */
var STAT_RUN_MAX = 150;                /* 한 날짜에 담는 최대 배차 수 */
var NOTICE_MAX = 200;                  /* 긴급 공지 글자 수 */
var VNOTE_MAX = 300;                   /* 차량 메모 한 칸 글자 수 */
var VNOTE_VEHS = ['3329', '5988', '3439'];
var ADMIN_ROLE = '관리자';              /* 관리자 계정의 직책 이름(직원에게는 보이지 않는다) */
var LEGACY_ROLES = ['센터장', '국장', '팀장', '대리', '김주임', '위주임'];   /* 옛 접속 기록([t,번호])을 읽는 표 */
var ROLE_MAX = 12;                     /* 직책 이름 길이(앱 닉네임과 같은 12자) */
var PW_MIN = 6;                        /* 새 비밀번호 최소 길이 */
var VERSION = 'v23';
var BUILD = 'v50-2026-12-25a';     /* 배포본이 어느 코드인지 GET 으로 확인하는 표시 */
var PW_DEFAULT_PREFIX = '8669';    /* 초기 비밀번호 접두 — 초기 비번은 86690000~86699999(8669+숫자 4자리) 뿐이다(v43: 접두만 보지 않는다). 서버는 원문·해시를 보지 않고 앱이 알려 준 상태만 기억한다 */
var LOG_TAB = '활동기록';
var ACT_PROP = 'activity.sheet.v1';     /* 활동기록을 담는 비공개 스프레드시트 ID(소유자만 접근) */
var LOG_HEAD = ['시각', '작성자', '구분', '날짜/탭', '내용'];

/* ═══════════ 서버 인증 (auth) — 계정(accounts.v1)이 유일한 기준 ═══════════
   앱은 로그인할 때 넣은 비밀번호 원문에서
     hash = SHA-256(비밀번호)                 — 새 계정을 만들 때 서버에 함께 둔다(로그인에는 쓰지 않는다)
     auth = SHA-256(비밀번호 + AUTH_SALT)     — 모든 요청에 싣는 토큰
   를 만들어 `?action=login&auth=…` 로 직책을 받고, 그 뒤 모든 요청에 auth 를 싣는다.
   이 스크립트는 accounts.v1 의 auth 와 대조해, 맞지 않으면 시트를 열지 않고
   {ok:false, error:'unauthorized'} 만 돌려준다.
   → 공개 저장소(app.js·index.html)에는 직책 목록도, 비밀번호 해시도, 토큰도 없다.
   계정 목록은 관리자 화면의 '계정 관리'(admin_account_*)로만 바뀐다. 편집기에서는
   setupAccounts() / accountsPublic() / resetAccounts() 를 한 번씩 실행해 확인·복구할 수 있다.

   한 계정: {id, role, hash, auth, isAdmin, updatedAt}
     · role      직책 이름 — 로그인하면 이 이름으로 열린다. '관리자' 는 특별 계정(하나뿐)
     · hash      SHA-256(비밀번호)
     · auth      SHA-256(비밀번호 + AUTH_SALT) — 요청마다 대조하는 토큰
     · isAdmin   관리자 계정인가 — 관리자 계정은 이름을 바꾸거나 지울 수 없다
   비밀번호를 바꾸면 그 계정의 옛 auth 가 목록에서 사라지므로, 그 직책으로 로그인해 둔 기기는
   다음 폴링·요청에서 unauthorized 가 되어 곧바로 잠금 화면으로 돌아간다. */

/* 서비스 토큰(피클 미니앱 백엔드)인가 — 달력 시트 준비 같은 관리 작업에 함께 허용한다 */
function isServiceTok_(v) {
  var t = normText(v).toLowerCase();
  return !!t && serviceTokens().indexOf(t) >= 0;
}

function readTokenList(prop) {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(prop);
    if (!raw) return [];
    var o = JSON.parse(raw);
    var list = (o && o.tokens) ? o.tokens : [];
    var out = [], i, t;
    for (i = 0; i < list.length; i++) {
      t = normText(list[i]).toLowerCase();
      if (t) out.push(t);
    }
    return out;
  } catch (err) { return []; }
}

/* 옛 방식(스크립트 속성의 토큰 목록) — 계정 이전·복구용으로만 남긴다 */
function authTokens() { return readTokenList(AUTH_PROP); }
function adminTokens() { return readTokenList(ADMIN_PROP); }
function serviceTokens() { return readTokenList(SERVICE_PROP); }

/* 편집기 전용 — 속성에 토큰 목록을 심고 지금 목록을 돌려준다(웹 앱에서는 안 닿는다) */
function setTokenList(prop, list) {
  var keep = [], i, t;
  list = list || [];
  for (i = 0; i < list.length; i++) {
    t = normText(list[i]).toLowerCase();
    if (t) keep.push(t);
  }
  PropertiesService.getScriptProperties().setProperty(prop, JSON.stringify({ tokens: keep }));
  return readTokenList(prop);
}
function setAuthTokens(list) { return setTokenList(AUTH_PROP, list); }
function setAdminTokens(list) { return setTokenList(ADMIN_PROP, list); }
function setServiceTokens(list) { return setTokenList(SERVICE_PROP, list); }

/* 계정 읽기·쓰기 — 모양이 틀려도 빈 목록으로 시작한다(웹 앱이 죽지 않게) */
function accountsLoad() {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(ACCT_PROP);
    if (!raw) return { seq: 0, list: [] };
    var o = JSON.parse(raw);
    var list = [], i, a;
    if (Object.prototype.toString.call(o) === '[object Array]') {
      for (i = 0; i < o.length; i++) if (o[i] && normText(o[i].role)) list.push(o[i]);
      return { seq: list.length, list: list };
    }
    var src = (o && o.list) ? o.list : [];
    for (i = 0; i < src.length; i++) {
      a = src[i];
      if (!a || !normText(a.role)) continue;
      list.push({ id: normText(a.id), role: normText(a.role), hash: normText(a.hash).toLowerCase(),
        auth: normText(a.auth).toLowerCase(), isAdmin: !!a.isAdmin, ro: !!a.ro,
        ver: parseInt(a.ver, 10) || 0, kickedAt: normText(a.kickedAt), updatedAt: normText(a.updatedAt),
        pwState: normText(a.pwState), pwChangedAt: parseInt(a.pwChangedAt, 10) || 0,
        pwDefaultSeenAt: parseInt(a.pwDefaultSeenAt, 10) || 0 });
    }
    return { seq: parseInt(o && o.seq, 10) || list.length, list: list };
  } catch (err) { return { seq: 0, list: [] }; }
}

function accountsSave(st) {
  var src = (st && st.list) ? st.list : [], list = [], i, a;
  for (i = 0; i < src.length; i++) {
    a = src[i];
    if (!a || !normText(a.role)) continue;
    if (!normText(a.id)) a.id = 'a' + (i + 1);
    a.role = normText(a.role);
    a.hash = normText(a.hash).toLowerCase();
    a.auth = normText(a.auth).toLowerCase();
    a.ro = !!a.ro;
    a.ver = parseInt(a.ver, 10) || 0;
    a.kickedAt = normText(a.kickedAt);
    a.updatedAt = normText(a.updatedAt);
    list.push(a);
  }
  var seq = parseInt(st && st.seq, 10) || 0;
  if (seq < list.length) seq = list.length;
  PropertiesService.getScriptProperties().setProperty(ACCT_PROP,
    JSON.stringify({ seq: seq, list: list }));
  return list;
}

/* 관리자 화면에 내려보내는 계정 목록 — 해시·토큰은 절대 넣지 않는다.
   pwState: 'default'(초기 비번 8669 사용) / 'changed'(개인 비번으로 변경 완료) / 'unknown'(아직 모름).
   비밀번호는 해시만 저장하므로 서버는 원문을 볼 수 없다 — 앱이 비밀번호 입력·변경 때 보낸
   `pwdef`(1=8669로 시작, 0=아님)만 받아 상태·시각만 남긴다(원문·해시 값은 응답에 넣지 않는다). */
function accountsPublic() {
  var list = accountsLoad().list, out = [], i;
  for (i = 0; i < list.length; i++) {
    out.push({ id: list[i].id, role: list[i].role, isAdmin: !!list[i].isAdmin, ro: !!list[i].ro,
      ver: parseInt(list[i].ver, 10) || 0, kickedAt: list[i].kickedAt || '',
      updatedAt: list[i].updatedAt,
      pwState: list[i].pwState || 'unknown',
      pwChangedAt: parseInt(list[i].pwChangedAt, 10) || 0,
      pwDefaultSeenAt: parseInt(list[i].pwDefaultSeenAt, 10) || 0 });
  }
  return out;
}

/* 계정의 비밀번호 상태 기록 — pwdef 1(또는 true) = 8669로 시작하는 초기 비번, 0 = 개인 비번.
   seen=true 면 '초기 비번으로 접속한 마지막 시각'(pwDefaultSeenAt)도 남긴다.
   빈 값·그 밖의 값이면 상태를 건드리지 않는다(옛 앱과 호환). 비밀번호 값 자체는 저장하지 않는다. */
function pwStateApply_(acct, pwdef, nowMs, seen) {
  if (!acct) return '';
  var v = normText(pwdef).toLowerCase();
  var now = nowMs || Date.now();
  if (v === '1' || v === 'true') {
    acct.pwState = 'default';
    if (seen !== false) acct.pwDefaultSeenAt = now;
    return 'default';
  }
  if (v === '0' || v === 'false') {
    if (acct.pwState !== 'changed' || !acct.pwChangedAt) acct.pwChangedAt = now;
    acct.pwState = 'changed';
    return 'changed';
  }
  return acct.pwState || '';
}

/* ═══════════ 서버 측 비밀번호 상태 대조 (v42, 2026-12-18) ═══════════
   왜 — 앱이 알려 준 pwdef(초기비번 8669… 여부)만 기억하다 보니, 오늘 기능이 생기기 전에
   이미 개인 비번으로 바꿔 둔 계정(김주임 등)과 아직 로그인 전인 계정이 계속 unknown(미확인)으로 남았다.
   서버에는 계정의 비밀번호 해시 SHA-256(비번) 이 이미 있으므로, unknown 인 계정에 한해
   86690000~86699999 의 해시와 직접 대조해 default(초기비번) / changed(개인 비번)를 판정해 저장한다.
   비밀번호 원문·해시 값은 응답·로그·계정 현황 어디에도 싣지 않는다(상태만). */
function pwDefaultHashes_(wanted) {
  var need = {}, n = 0, i, h;
  for (i = 0; i < wanted.length; i++) {
    h = normText(wanted[i]).toLowerCase();
    if (h && !need[h]) { need[h] = 1; n++; }
  }
  var found = {};
  if (!n) return found;
  var hit = 0;
  for (var num = 86690000; num <= 86699999; num++) {
    h = hexSha_(String(num));
    if (need[h]) { found[h] = 1; hit++; if (hit >= n) break; }
  }
  return found;
}

var PW_VERIFY_PROP = 'pw.verify.v1';   /* v43 — 전 계정 해시 재검증을 마친 세대 표시(스크립트 속성) */
var PW_VERIFY_VER = 'v43-2026-12-18';  /* 이 값과 다르면 다음 백필에서 default/changed 포함 전 계정을 한 번 다시 대조한다 */

/* 계정의 pwState 를 실제 해시(8669 범위 여부)에 맞춘다.
   · unknown(빈 값) 계정은 언제나 대조해 채운다.
   · v43 부터 처음 한 번(세대 표시가 없을 때)은 이미 default/changed 로 판정된 계정도 전부 다시 대조한다.
     왜 — v42 이전에는 앱이 보낸 '8669 로 시작' 접두 판정(pwdef=1)을 그대로 믿어, 개인 비번이 우연히 8669 로 시작하기만 해도
     default 로 남았다(관제용 오표시의 원인). 앱 규칙도 초기 비번 86690000~86699999 만 보도록 고쳤고(v43 index.html),
     이미 잘못 남은 default 도 실제 해시와 맞지 않으면 changed 로 바로잡는다.
   · 전수 재검증은 세대 표시를 남겨 한 번만 돈다 — 이미 판정이 맞는 계정에 매번 10,000회 연산이 반복되지 않는다.
   · 바뀐 계정이 있을 때만 저장한다. 비밀번호 원문·해시는 아무것도 남기지 않는다. */
function pwBackfill_() {
  try {
    var st = accountsLoad(), list = st.list, i, a, s, wanted = [], needFull = false;
    try { needFull = normText(PropertiesService.getScriptProperties().getProperty(PW_VERIFY_PROP)) !== PW_VERIFY_VER; } catch (errPV0) { needFull = false; }
    for (i = 0; i < list.length; i++) {
      a = list[i]; if (!a || !a.hash) continue;
      s = normText(a.pwState).toLowerCase();
      if (needFull || (s !== 'changed' && s !== 'default')) wanted.push(a.hash);
    }
    if (!wanted.length) {
      if (needFull) { try { PropertiesService.getScriptProperties().setProperty(PW_VERIFY_PROP, PW_VERIFY_VER); } catch (errPV1) {} }
      return 0;
    }
    var found = pwDefaultHashes_(wanted), n = 0;
    for (i = 0; i < list.length; i++) {
      a = list[i]; if (!a || !a.hash) continue;
      s = normText(a.pwState).toLowerCase();
      if (!needFull && (s === 'changed' || s === 'default')) continue;
      var want = found[a.hash] ? 'default' : 'changed';
      if (s !== want) { a.pwState = want; n++; }
    }
    if (n) accountsSave(st);
    if (needFull) { try { PropertiesService.getScriptProperties().setProperty(PW_VERIFY_PROP, PW_VERIFY_VER); } catch (errPV2) {} }
    return n;
  } catch (errPB) { return 0; }
}

/* ═══════════ TV 관제 화면 전용 자동 로그인 세션 (v42, 2026-12-18 지시) ═══════════
   · ?action=tv_login 은 2026-12-18(KST) 하루만 새 토큰을 내준다(그날이 지나면 tv_login_closed).
   · 토큰은 관제용 읽기 전용 계정처럼 동작한다(accountByAuth 가 가상 계정 {id:'tv', ro:true, tv:true} 을 돌려준다).
     → admin_devices·admin·쓰기(POST)·self_password 는 모두 거부되고, TV 가 쓰는 읽기(tabs·read·notice·vehicles·vnotes)만 허용.
   · 계정(accounts.v1)의 관제용 비밀번호·토큰은 건드리지 않으므로 관제용 pwState·관리자 현황도 그대로다.
   · 한 번 발급한 토큰은 tv.sess.v1 에 남아 날짜가 바뀌어도(로그아웃 전까지) 계속 열린다 — 오늘 발급된 세션 유지. */
var TV_ROLE = '관제용';
var TV_AUTO_DATE = '2026-12-18';
var TV_SESS_PROP = 'tv.sess.v1';
var TV_ACTIONS = ['tabs', 'read', 'read_many', 'notice', 'vehicles', 'vnotes', 'cal_owners', 'vret'];

function tvSessList_() {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(TV_SESS_PROP);
    if (!raw) return [];
    var o = JSON.parse(raw), src = (o && o.list) ? o.list : [], out = [], i;
    for (i = 0; i < src.length; i++) {
      if (src[i] && isToken(src[i].tok)) out.push(src[i]);
    }
    return out;
  } catch (errTV1) { return []; }
}
function tvSessSave_(list) {
  var keep = [], i;
  for (i = 0; i < (list || []).length; i++) if (list[i] && isToken(list[i].tok)) keep.push(list[i]);
  if (keep.length > 8) keep = keep.slice(keep.length - 8);
  PropertiesService.getScriptProperties().setProperty(TV_SESS_PROP, JSON.stringify({ v: 1, list: keep }));
  return keep;
}
function tvSessGet_(tok) {
  var t = normText(tok).toLowerCase();
  if (!t) return null;
  var list = tvSessList_(), i;
  for (i = 0; i < list.length; i++) if (String(list[i].tok) === t) return list[i];
  return null;
}
function isTvTok_(v) { return !!tvSessGet_(v); }

function tvLoginIssue() {
  var today = kstToday();
  if (today !== TV_AUTO_DATE) return { ok: false, error: 'tv_login_closed', date: today };
  var list = tvSessList_(), i, sess = null;
  for (i = list.length - 1; i >= 0; i--) { if (list[i].role === TV_ROLE) { sess = list[i]; break; } }
  if (!sess) {
    sess = { tok: hexSha_([Utilities.getUuid(), Utilities.getUuid(), String(Date.now()), String(Math.random()), 'hn-puls-tv-readonly'].join('|')),
      role: TV_ROLE, at: Date.now() };
    list.push(sess);
    tvSessSave_(list);
  }
  return { ok: true, auth: sess.tok, role: TV_ROLE, isAdmin: false, ro: true, ver: 0, auto: true, date: today };
}

/* 직원 직책 목록(관리자 제외) — 작업 이력 필터·접속 로그 카드·계정 관리가 함께 쓴다 */
function roleNames() {
  var list = accountsLoad().list, out = [], i;
  for (i = 0; i < list.length; i++) {
    if (!list[i].isAdmin && list[i].role) out.push(list[i].role);
  }
  return out;
}

function accountByAuth(tok) {
  var t = normText(tok).toLowerCase(), list = accountsLoad().list, i;
  if (!t) return null;
  for (i = 0; i < list.length; i++) if (list[i].auth === t) return list[i];
  var tv = tvSessGet_(t);
  if (tv) return { id: 'tv', role: tv.role || TV_ROLE, hash: '', auth: t, isAdmin: false, ro: true, ver: 0, pwState: '', tv: true };
  return null;
}

function accountById(id) {
  return accountInList(accountsLoad().list, id);
}

/* 이미 읽어 둔 목록에서 찾기 — adminAccount 처럼 '읽고 → 고치고 → 저장' 하는 곳은
   반드시 같은 목록 안에서 찾아야 한다(다시 읽으면 다른 객체를 고쳐 저장이 안 된다). */
function accountInList(list, id) {
  var k = normText(id), i;
  for (i = 0; i < (list || []).length; i++) if (list[i].id === k) return list[i];
  return null;
}

/* 이 토큰을 이미 쓰는 다른 계정(exceptId 제외)이 있는가 — 같은 비밀번호를 두 직책에 두지 않는다 */
function authTaken(tok, exceptId) {
  var t = normText(tok).toLowerCase(), list = accountsLoad().list, i;
  if (!t) return true;
  if (serviceTokens().indexOf(t) >= 0) return true;
  for (i = 0; i < list.length; i++) {
    if (exceptId && list[i].id === exceptId) continue;
    if (list[i].auth === t) return true;
  }
  return false;
}

/* 읽기·쓰기 허용 — 계정의 auth 또는 서비스 토큰(피클 미니앱 백엔드).
   계정이 아직 하나도 없으면(이 파일을 붙인 직후, setupAccounts 전)에만 옛 auth.v1 로 넘어간다.
   `ver` 은 강제 로그아웃 세대 — 요청에 실린 값이 계정의 값과 다르면 그 기기는 밀려난 세션이다.
   한 번도 강제 로그아웃된 적 없는 계정(ver 0)은 예전 기기처럼 ver 없이 와도 그대로 받는다. */
function authOk(v, ver) {
  var tok = normText(v).toLowerCase();
  if (!tok) return false;
  var a = accountByAuth(tok);
  if (a) return epochOk(a, ver);
  if (serviceTokens().indexOf(tok) >= 0) return true;
  if (accountsLoad().list.length === 0) return authTokens().indexOf(tok) >= 0;
  return false;
}

/* 강제 로그아웃 세대 확인 — 계정의 ver 이 0이면 언제나 통과(아직 밀려난 적이 없다) */
function epochOk(a, ver) {
  var need = parseInt(a && a.ver, 10) || 0;
  if (!need) return true;
  return (parseInt(ver, 10) || 0) === need;
}

/* 이 토큰의 계정이 '읽기 전용' 인가 — 서비스 토큰은 해당 없음(늘 쓰기 가능) */
function readonlyTok(v) {
  var a = accountByAuth(normText(v).toLowerCase());
  return !!(a && a.ro && !a.isAdmin);
}

function unauthorized() {
  return out({ ok: false, error: 'unauthorized' });
}

/* ═══════════ 관리자 권한 (관리자 계정의 토큰만) ═══════════
   관리자 계정은 accounts.v1 안에 하나(isAdmin). 관리자 토큰이라도 접속 표시(presence)·접속 기록(access)에는
   흔적을 남기지 않는다(스텔스). 서비스 토큰은 관리자 기능을 쓸 수 없다.
   관리자 계정이 하나도 없을 때만 옛 admin.v1 목록으로 넘어간다(계정 이전 직후의 잠금 방지). */
function adminOk(v, ver) {
  var tok = normText(v).toLowerCase();
  if (!tok) return false;
  var list = accountsLoad().list, i, admins = 0, hit = null;
  for (i = 0; i < list.length; i++) {
    if (!list[i].isAdmin) continue;
    admins++;
    if (list[i].auth === tok) hit = list[i];
  }
  if (hit) return epochOk(hit, ver);
  if (!admins) return adminTokens().indexOf(tok) >= 0;
  return false;
}

/* ═══════════ 로그인 (?action=login) — 비밀번호 토큰 하나로 직책을 돌려준다 ═══════════ */
/* 로그인은 비밀번호를 다시 증명하는 문이다 — 강제 로그아웃된 계정도 새로 로그인하면
   지금 세대(ver)를 받아 다시 들어온다. (밀려나는 것은 예전 세대의 기기뿐이다.) */
function loginRole(tok, pwdef) {
  var a = accountByAuth(tok);
  if (!a) return { ok: false, error: 'invalid_password' };
  var pd = normText(pwdef);
  if (pd !== '') {
    /* 앱이 비밀번호 원문을 보고 알려 준 초기비번 여부(pwdef) — 상태와 시각만 계정에 남긴다 */
    var st = accountsLoad(), acc = accountInList(st.list, a.id);
    if (acc) { pwStateApply_(acc, pd, Date.now(), true); accountsSave(st); a = acc; }
  }
  return { ok: true, role: a.role, isAdmin: !!a.isAdmin, ro: !!(a.ro && !a.isAdmin),
    ver: parseInt(a.ver, 10) || 0, at: Date.now(), pwState: a.pwState || 'unknown' };
}

/* 토큰 → 직책 이름(없으면 '') */
function roleOfToken(tok) {
  var a = accountByAuth(tok);
  return a ? a.role : '';
}

/* 직책 이름 다듬기 — 앞뒤·연속 공백 정리, 12자 제한 */
function cleanRoleName(v) {
  var s = normText(v).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ');
  s = s.replace(/^\s+|\s+$/g, '');
  return s.length > ROLE_MAX ? s.slice(0, ROLE_MAX) : s;
}

/* 비밀번호 토큰 모양 검사 — 앱이 만든 64자리 hex 만 받는다 */
function isToken(v) {
  var t = normText(v).toLowerCase();
  return /^[0-9a-f]{64}$/.test(t) ? t : '';
}

/* ═══════════ 관리자 계정 관리 (POST action:'admin') ═══════════
   op: admin_account_add      {role, newAuth, hash} 새 직원 직책 계정
       admin_account_rename   {id, role}            직책 이름 변경(직원만)
       admin_account_password {id, newAuth, hash}   비밀번호 변경(직원·관리자 본인)
       admin_account_delete   {id}                  직원 계정 삭제(관리자는 못 지운다)
   모든 변경은 시트 '활동기록' 에 관리자 이름으로 한 줄 남긴다(감사용, 12-14 같은 배차 탭은 건드리지 않는다). */
function adminAccount(b) {
  var op = normText(b && b.op);
  var st = accountsLoad(), list = st.list, i;
  var now = stampNow();
  var res = null, logKind = '', logWhere = '', logDetail = '';

  if (op === 'admin_account_add') {
    var role = cleanRoleName(b.role);
    var auth = isToken(b.newAuth);      /* 새 비밀번호의 2차 해시 — 요청 자신의 auth(세션 토큰)와 다른 값 */
    var hash = normText(b.hash).toLowerCase();
    if (!role) return { ok: false, error: 'role_empty' };
    if (role === ADMIN_ROLE) return { ok: false, error: 'role_admin' };
    for (i = 0; i < list.length; i++) if (list[i].role === role) return { ok: false, error: 'role_duplicate' };
    if (!auth) return { ok: false, error: 'password_empty' };
    if (authTaken(auth, '')) return { ok: false, error: 'password_duplicate' };
    st.seq = (parseInt(st.seq, 10) || list.length) + 1;
    var acct = { id: 'a' + st.seq, role: role, hash: hash, auth: auth, isAdmin: false, updatedAt: now };
    pwStateApply_(acct, b.pwdef, Date.now(), false);
    list.push(acct);
    res = { ok: true, op: op, id: acct.id, role: role };
    logKind = '계정 추가'; logWhere = role; logDetail = '새 직책 비밀번호 수여';
  } else if (op === 'admin_account_rename') {
    var a2 = accountInList(list, b.id);
    if (!a2) return { ok: false, error: 'not_found' };
    if (a2.isAdmin) return { ok: false, error: 'admin_locked' };
    var nr = cleanRoleName(b.role);
    if (!nr) return { ok: false, error: 'role_empty' };
    if (nr === ADMIN_ROLE) return { ok: false, error: 'role_admin' };
    for (i = 0; i < list.length; i++) {
      if (list[i].id !== a2.id && list[i].role === nr) return { ok: false, error: 'role_duplicate' };
    }
    var oldRole = a2.role;
    a2.role = nr; a2.updatedAt = now;
    res = { ok: true, op: op, id: a2.id, role: nr, was: oldRole };
    logKind = '계정 변경'; logWhere = oldRole + ' → ' + nr; logDetail = '직책 이름 변경';
  } else if (op === 'admin_account_password') {
    var a3 = accountInList(list, b.id);
    if (!a3) return { ok: false, error: 'not_found' };
    var na = isToken(b.newAuth);
    var nh = normText(b.hash).toLowerCase();
    if (!na) return { ok: false, error: 'password_empty' };
    if (authTaken(na, a3.id)) return { ok: false, error: 'password_duplicate' };
    a3.auth = na;
    if (nh) a3.hash = nh;
    a3.updatedAt = now;
    pwStateApply_(a3, b.pwdef, Date.now(), false);
    res = { ok: true, op: op, id: a3.id, role: a3.role, isAdmin: !!a3.isAdmin, relogin: true, pwState: a3.pwState || 'unknown' };
    logKind = '계정 변경'; logWhere = a3.role; logDetail = '비밀번호 변경(그 직책 기기는 다시 로그인)';
  } else if (op === 'admin_account_delete') {
    var a4 = accountInList(list, b.id);
    if (!a4) return { ok: false, error: 'not_found' };
    if (a4.isAdmin) return { ok: false, error: 'admin_locked' };
    var keep = [], gone = a4.role;
    for (i = 0; i < list.length; i++) if (list[i].id !== a4.id) keep.push(list[i]);
    st.list = keep;
    res = { ok: true, op: op, id: a4.id, role: gone };
    logKind = '계정 삭제'; logWhere = gone; logDetail = '직책 계정 삭제(그 비밀번호는 더 이상 열리지 않음)';
  } else if (op === 'admin_notice_set') {
    var nt = clipText(b.text, NOTICE_MAX);
    var nres = noticeSave(nt, ADMIN_ROLE);
    if (nt && typeof pushNoticeBroadcast_ === 'function') {
      try { pushNoticeBroadcast_(nres); } catch (pErr) {}
    }
    res = { ok: true, op: op, notice: nres };
    logKind = '긴급 공지'; logWhere = nt ? '등록' : '삭제'; logDetail = nt;
  } else if (op === 'admin_account_readonly') {
    var a5 = accountInList(list, b.id);
    if (!a5) return { ok: false, error: 'not_found' };
    if (a5.isAdmin) return { ok: false, error: 'admin_locked' };
    var ro = (b.readonly === true || b.readonly === 'true' || b.readonly === 1 || b.readonly === '1');
    a5.ro = ro; a5.updatedAt = now;
    res = { ok: true, op: op, id: a5.id, role: a5.role, readonly: ro };
    logKind = '계정 변경'; logWhere = a5.role; logDetail = ro ? '읽기 전용 켬(쓰기 잠금)' : '읽기 전용 끔';
  } else if (op === 'admin_account_kick') {
    var a6 = accountInList(list, b.id);
    if (!a6) return { ok: false, error: 'not_found' };
    if (a6.isAdmin) return { ok: false, error: 'admin_locked' };
    a6.ver = (parseInt(a6.ver, 10) || 0) + 1;
    a6.kickedAt = now; a6.updatedAt = now;
    res = { ok: true, op: op, id: a6.id, role: a6.role, kicked: true, ver: a6.ver };
    logKind = '계정 변경'; logWhere = a6.role; logDetail = '강제 로그아웃(그 직책 기기는 다시 로그인)';
  } else {
    return { ok: false, error: 'op' };
  }

  var saved = accountsSave(st);
  if (res.ok) {
    try { appendLog(SpreadsheetApp.openById(SHEET_ID), ADMIN_ROLE, logKind, logWhere, logDetail); } catch (err) {}
    res.roles = roleNames();
    res.accounts = accountsPublic();
    res.count = saved.length;
  }
  return res;
}

/* ═══════════ 본인 비밀번호 변경 (POST action:'self_password') ═══════════
   관리자 화면을 거치지 않고, 로그인한 직책이 자기 비밀번호를 직접 바꾼다.
     body.auth    이 기기의 세션 토큰 = 지금 비밀번호의 2차 해시
     body.curAuth 화면에 넣은 '현재 비밀번호'로 만든 2차 해시 — body.auth 와 같아야 한다
     body.newAuth 새 비밀번호의 2차 해시 · body.hash 새 비밀번호의 1차 해시
   비밀번호가 바뀌면 그 직책으로 로그인해 둔 **다른 기기**는 다음 요청부터 unauthorized 가 된다
   (토큰이 곧 비밀번호라서). 이 기기는 앱이 새 토큰으로 바로 갈아 끼운다.
   · 읽기 전용(ro) 직책도 자기 비밀번호는 바꿀 수 있다 — 시트를 쓰는 일이 아니다.
   · 서비스 토큰(피클 미니앱)은 계정이 아니므로 거절한다(no_account). */
function selfPassword(b) {
  /* 2026-12-18 지시 — 이미 로그인된 상태(유효한 토큰)면 현재 비밀번호 입력·대조 없이도 변경한다.
     auth 토큰(없으면 옛 요청의 curAuth)으로 계정을 찾고, 새 비밀번호 토큰·중복만 검사한다. */
  var me = normText(b && (b.auth || b.curAuth)).toLowerCase();
  var acct = accountByAuth(me);
  if (!acct) return { ok: false, error: 'no_account' };
  if (!isToken(b && b.newAuth)) return { ok: false, error: 'password_empty' };
  var na = isToken(b.newAuth);
  if (na === me) return { ok: false, error: 'password_same' };
  if (authTaken(na, acct.id)) return { ok: false, error: 'password_duplicate' };
  /* 저장은 방금 읽은 목록 안에서 고쳐야 한다(다시 읽으면 다른 객체를 고쳐 저장이 안 된다) */
  var st = accountsLoad(), a = accountInList(st.list, acct.id);
  if (!a) return { ok: false, error: 'not_found' };
  var nh = normText(b.hash).toLowerCase();
  a.auth = na;
  if (nh) a.hash = nh;
  a.updatedAt = stampNow();
  pwStateApply_(a, b.pwdef, Date.now(), true);
  accountsSave(st);
  try { appendLog(SpreadsheetApp.openById(SHEET_ID), a.role, '계정 변경', logText(a.role), '본인 비밀번호 변경(이 직책 기기 다시 로그인)'); } catch (err) {}
  return { ok: true, action: 'self_password', role: a.role, isAdmin: !!a.isAdmin,
    ro: !!(a.ro && !a.isAdmin), ver: parseInt(a.ver, 10) || 0, pwState: a.pwState || 'unknown' };
}

/* ═══════════ 편집기 전용 — 처음 계정 심기 / 전체 초기화 ═══════════
   setupAccounts() 는 accounts.v1 이 비어 있을 때만 심는다(이미 있으면 손대지 않는다).
   심는 값: 지금 auth.v1 에 있는 6직책 토큰 + admin.v1 의 관리자 토큰. 토큰과 직책의 짝은
   편집기에서 한 번만 넘긴다(공개 저장소에는 없다). */
function setupAccounts(rows) {
  var st = accountsLoad();
  if (st.list.length) return { ok: true, skipped: true, accounts: accountsPublic() };
  rows = rows || [];
  var list = [], i, t = stampNow();
  for (i = 0; i < rows.length; i++) {
    if (!rows[i] || !normText(rows[i][1])) continue;
    list.push({ id: 'a' + (i + 1), role: normText(rows[i][1]), hash: normText(rows[i][2]).toLowerCase(),
      auth: normText(rows[i][0]).toLowerCase(),
      isAdmin: normText(rows[i][1]) === ADMIN_ROLE, updatedAt: t });
  }
  accountsSave({ seq: list.length, list: list });
  return { ok: true, accounts: accountsPublic() };
}

/* ═══════════ 편집기 전용 — 비밀번호 목록으로 한 번에 심기 ═══════════
   스크립트 속성 `seed.pw.v1` 에 "직책=비밀번호" 를 줄바꿈(또는 쉼표)으로 적어 두고
   setupFromSeed() 를 한 번 실행하면 hash·auth 를 여기서 계산해 accounts.v1 에 심고,
   그 속성은 지운다(평문이 스크립트 속성에 남지 않게). 이미 계정이 있으면 아무 것도 하지 않는다. */
var SEED_PROP = 'seed.pw.v1';

function hexSha_(s) {
  var d = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, String(s), Utilities.Charset.UTF_8);
  var out = '', i, b;
  for (i = 0; i < d.length; i++) {
    b = d[i] < 0 ? d[i] + 256 : d[i];
    out += (b < 16 ? '0' : '') + b.toString(16);
  }
  return out;
}

function setupFromSeed() {
  var raw = PropertiesService.getScriptProperties().getProperty(SEED_PROP);
  if (!raw) return { ok: false, error: 'no seed (' + SEED_PROP + ')' };
  if (accountsLoad().list.length) return { ok: true, skipped: true, accounts: accountsPublic() };
  var lines = String(raw).split(/[\n,]+/), rows = [], i, m, role, pw;
  for (i = 0; i < lines.length; i++) {
    m = /^([^=]+)=(.+)$/.exec(normText(lines[i]));
    if (!m) continue;
    role = cleanRoleName(m[1]);
    pw = m[2];
    if (!role || !pw) continue;
    rows.push([hexSha_(pw + AUTH_SALT), role, hexSha_(pw)]);
  }
  if (!rows.length) return { ok: false, error: 'seed empty' };
  var res = setupAccounts(rows);
  try { PropertiesService.getScriptProperties().deleteProperty(SEED_PROP); } catch (err) {}
  return res;
}

/* 편집기 전용 — 계정을 통째로 비운다(잘못 심었을 때). 관리자 화면도 함께 잠긴다 */
function resetAccounts() {
  PropertiesService.getScriptProperties().deleteProperty(ACCT_PROP);
  return { ok: true, accounts: accountsPublic() };
}

/* 편집기 전용 — 지금 계정 목록(해시·토큰 없이) */
function checkAccounts() { return accountsPublic(); }

/* ═══════════ 읽기 응답 단기 캐시 (v38, 2026-12-18) ═══════════
   왜 필요한가 — 앱·TV 는 탭 하나를 5~30초마다 읽고, 웹앱은 화면을 열 때마다 **모든 탭**을 한 번씩
   읽는다(탭 1개 = doGet 1회). 그래서 같은 탭을 몇 초 사이에 여러 번 읽는다.
   자주 바뀌지 않는 탭(달력·입력셀·공휴일)은 60~120초, 지난 날짜 탭은 20초,
   오늘 날짜 탭은 3초, 예약현황은 5초만 담아 두었다가 그대로 돌려준다.
   ── 무효화 ──  시트를 고치는 요청(doPost)이 성공하면 바뀐 세대(read.gen)를 새로 적는다.
   읽기 키에 세대가 들어 있으므로 그 순간 모든 옛 캐시가 통째로 무효가 된다(지운 키를 따로 찾지 않는다).
   ⇒ 적은 즉시 다음 읽기에 보이고, 적은 사람이 없으면 같은 탭을 다시 세지 않는다.
   Tab 값은 CSV 그대로(보통 수십 KB) — CacheService 한도(100KB)를 넘으면 담지 않고 그냥 계산한다. */
var READ_CACHE_PREFIX = 'read.v1.';
var READ_GEN_KEY = 'read.gen';
var TABS_CACHE_PREFIX = 'tabs.v1.';

function readGen_() {
  try {
    var c = CacheService.getScriptCache(), g = c.get(READ_GEN_KEY);
    return g ? g : '0';
  } catch (err) { return '0'; }
}

/* 시트를 고친 뒤 한 번 — 읽기 캐시 세대를 바꿔 옛 캐시를 통째로 무효로 만든다 */
function readCacheBust_() {
  try { CacheService.getScriptCache().put(READ_GEN_KEY, String(Date.now()), 21600); } catch (err) { /* 무시 */ }
  return true;
}

/* 이 탭을 몇 초 담아 둘까 — 이름으로 종류를 알아 짧게/길게 나눈다 */
function readCacheSec_(tabName) {
  var nm = normText(tabName);
  if (!nm) return 0;
  if (nm === RESERVE_TAB) return 5;                       /* 예약현황 — 앱이 자주 본다 */
  if (nm === LOG_TAB) return 30;                          /* 활동기록 — 관리자만, 천천히 */
  if (nm.indexOf('입력셀') >= 0 || nm === HOLIDAY_TAB) return 120;   /* 연락처·공휴일 — 거의 안 바뀐다 */
  if (nm.indexOf('달력') >= 0 || /\d{2,4}\s*년\s*\d{1,2}\s*월/.test(nm)) return 60;   /* 달력 탭 */
  var d = dateFromTabName(nm);
  if (d) return (d === kstToday()) ? 3 : 20;              /* 오늘 탭은 아주 짧게, 지난·미래 탭은 20초 */
  return 20;
}

/* ═══════════ 읽기 (앱이 시트를 바로 읽어 간다) ═══════════ */

function doGetMain(e) {
  var p = (e && e.parameter) || {};
  try {
    /* 로그인은 토큰이 아직 없는 상태에서 부르는 유일한 문이다 — 맞으면 그 직책을 돌려준다 */
    if (p.action === 'login') return out(loginRole(p.auth, p.pwdef));
    if (p.action === 'tv_login') return out(tvLoginIssue());
    if (!authOk(p.auth, p.ver)) return unauthorized();
    /* TV 자동 로그인 토큰은 TV 가 쓰는 읽기만 — 그 밖의 모든 action(관리자·presence·access·push… )은 거부 */
    if (TV_ACTIONS.indexOf(String(p.action || '')) < 0 && isTvTok_(p.auth)) return out({ ok: false, error: 'forbidden' });
    if (p.action === 'cal_ensure') {
      if (!adminOk(p.auth, p.ver) && !isServiceTok_(p.auth)) return out({ ok: false, error: 'forbidden' });
      return out(calEnsure({ year: p.year, month: p.month }));
    }
    if (p.action === 'tabs') {
      /* 탭 목록은 15초 담아 둔다 — 앱·TV 여러 기기가 같은 목록을 30초마다 읽어도 시트를 한 번만 연다.
         탭이 생기거나 숨겨지는 쪽(sheet_add/sheet_del/hide_past)은 readCacheBust_ 로 이 세대를 바꾼다. */
      var __gen = readGen_(), __ck = TABS_CACHE_PREFIX + __gen;
      try {
        var __hit = CacheService.getScriptCache().get(__ck);
        if (__hit) {
          var __o = JSON.parse(__hit);
          if (__o && __o.tabs) return out({ ok: true, tabs: __o.tabs, vret: vehReturnToday_(), cached: true });
        }
      } catch (errTC) { /* 캐시가 없거나 깨졌으면 아래에서 새로 센다 */ }
      calAutoEnsure_();
      try { reserveEnsureOnce_(); } catch (errR) { /* 예약현황을 못 만들어도 목록은 준다 */ }
      try { longTailDaily_({}); } catch (errL) { /* 장거리 3건 표를 못 고쳐도 목록은 준다 */ }
      try { hidePastDateTabs_(false); } catch (errT) { /* 숨김 실패해도 목록은 준다 */ }
      var __names = tabNames();
      try { CacheService.getScriptCache().put(__ck, JSON.stringify({ tabs: __names, at: Date.now() }), 15); } catch (errTP) { /* 무시 */ }
      return out({ ok: true, tabs: __names, vret: vehReturnToday_() });
    }
    if (p.action === 'vret') return out({ ok: true, date: kstToday(), returns: vehReturnToday_() });
    if (p.action === 'vehicles') return out({ ok: true, vehicles: vehiclesLoad() });
    if (p.action === 'read') {
      var __ttl = readCacheSec_(p.tab), __k = '', __c = null;
      if (__ttl > 0) {
        try {
          var __cc = CacheService.getScriptCache(), __g = readGen_();
          __k = READ_CACHE_PREFIX + __g + '.' + p.tab;
          __c = __cc.get(__k);
          if (__c != null) return ContentService.createTextOutput(__c).setMimeType(ContentService.MimeType.CSV);
        } catch (errC) { __c = null; }
      }
      var grid = tabGrid(p.tab);
      if (grid === null) return out({ ok: false, error: 'tab not found: ' + p.tab });
      statMaybeSave(p.tab, grid);            /* 읽을 때마다 그 날짜 스냅샷을 최신으로 (지워진 탭 대비) */
      var __csv = csvFromGrid(grid);
      if (__ttl > 0 && __k) { try { CacheService.getScriptCache().put(__k, __csv, __ttl); } catch (errPut) { /* 100KB 초과 등 — 담지 않고 그냥 돌려준다 */ } }
      return ContentService.createTextOutput(__csv).setMimeType(ContentService.MimeType.CSV);
    }
    if (p.action === 'read_many') {
      /* 탭 여러 개를 한 번에 — 앱 첫 화면이 탭마다 따로 부르던 것을 1번으로 줄인다 (v39).
         p.tabs = '12/18|12월달력|…' (| 로 구분, 최대 20개). 응답 {ok:true, tabs:{'탭':CSV,…}} */
      var __rn = String(p.tabs == null ? '' : p.tabs).split('|'), __ro = {}, __ri, __rnm, __rttl, __rk, __rc, __rcc, __rg, __rcsv;
      if (__rn.length > 20) __rn = __rn.slice(0, 20);
      for (__ri = 0; __ri < __rn.length; __ri++) {
        __rnm = normText(__rn[__ri]);
        if (!__rnm) continue;
        __rttl = readCacheSec_(__rnm); __rk = ''; __rc = null; __rcc = null;
        if (__rttl > 0) {
          try {
            __rcc = CacheService.getScriptCache();
            __rk = READ_CACHE_PREFIX + readGen_() + '.' + __rnm;
            __rc = __rcc.get(__rk);
          } catch (errRM1) { __rc = null; }
        }
        if (__rc != null) { __ro[__rnm] = __rc; continue; }
        __rg = null;
        try { __rg = tabGrid(__rnm); } catch (errRM2) { __rg = null; }
        if (__rg === null) continue;
        try { statMaybeSave(__rnm, __rg); } catch (errRM3) {}
        __rcsv = csvFromGrid(__rg);
        if (__rttl > 0 && __rk) {
          try { (__rcc || CacheService.getScriptCache()).put(__rk, __rcsv, __rttl); } catch (errRM4) {}
        }
        __ro[__rnm] = __rcsv;
      }
      return out({ ok: true, tabs: __ro, at: Date.now() });
    }
    if (p.action === 'presence') return out(presencePing(p.nick, p.auth, p.ver, p.editing));
    if (p.action === 'access') return out(accessPing(p.role, p.auth));
    if (p.action === 'notice') {
      /* v44 — 증시 하락 알림은 「대리」 APK(v2.1.13)가 30초마다 부르는 이 문으로만 전한다.
         다른 직책(TV 관제용 포함)·웹 요청에는 절대 섞지 않는다(marketNoticeFor_ 가 대리+devk=apk 만 본다). */
      var __mktN = null;
      try { __mktN = marketNoticeFor_(p); } catch (errMktN) { __mktN = null; }
      if (__mktN) return out({ ok: true, notice: __mktN });
      return out({ ok: true, notice: noticeLoad() });
    }
    if (p.action === 'vnotes') return out({ ok: true, notes: vnoteLoad() });
    if (p.action === 'cal_owners') return out({ ok: true, owners: calOwnersLoad(), meta: calMetaLoadAll_() });
    if (p.action === 'admin_logs') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminLogs(p.limit, p.auth));
    }
    if (p.action === 'reserve') return out(reserveLoad());
    if (p.action === 'ride_stats') return out(rideStats_());
    if (p.action === 'admin_month') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminMonth(p));
    }
    if (p.action === 'admin_year') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminYear(p));
    }
    if (p.action === 'admin_stats') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminStats(p));
    }
    if (p.action === 'admin_trash') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminTrash());
    }
    if (p.action === 'admin_search') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminSearch(p.q, { limit: p.limit }));
    }
    if (p.action === 'admin_sheets') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminSheets());
    }
    if (p.action === 'admin_devices') {
      /* 관리자 — 폰별 알림 연결 현황 (웹 푸시 구독 + 앱·웹 기기 하트비트, v39) */
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminDevices_());
    }
    if (p.action === 'far_remind') {
      /* 관리자 — 출발 전 알림 설정(장거리·관내) 읽기 (v45) */
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(farRemindGet_());
    }
    if (p.action === 'admin_past') {
      /* 지난 날짜 스케줄표 — 목록·하루 배차표 모두 관리자 토큰만(일반 직책 forbidden, 무인증 unauthorized) */
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminPast({ date: p.date }));
    }
    if (p.action === 'admin_hidepast') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(hidePastDateTabs_(true));
    }
    return out({ ok: true, service: 'haenam-bus dispatch writer', version: VERSION, build: BUILD,
      auth: true, actions: ['login', 'tabs', 'read', 'read_many', 'presence', 'access', 'notice', 'vnotes', 'cal_owners',
        'vehicles', 'cal_ensure', 'admin_logs', 'admin_stats', 'admin_trash', 'admin_search', 'admin_sheets',
        'admin_devices', 'admin_hidepast', 'admin_past', 'reserve', 'admin_month', 'admin_year', 'vret', 'ride_stats',
        'far_remind', 'tv_login'],
      writes: ['dispatch', 'calendar', 'vehicle', 'admin', 'reserve', 'contact', 'self_password', 'veh_return'], log: LOG_TAB });
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
}

/* ═══════════ 접속자 표시 (presence) — 시트는 건드리지 않고 스크립트 캐시에만 ═══════════
   앱이 5초마다  <주소>?action=presence&nick=<닉네임>  으로 두드리면
     · 그 닉네임의 마지막 활동 시각을 지금으로 적고
     · 최근 PRES_KEEP 초(60초) 안에 활동한 닉네임을 가나다순으로 돌려준다 → {"ok":true,"online":[…]}
   · 시트에 탭을 만들거나 활동기록을 남기지 않는다(5초마다 쓰면 시트가 지저분해진다).
   · CacheService 는 이 스크립트 전체가 함께 쓰는 저장소라 어느 기기에서 열어도 같은 목록이 보인다.
   · 키 하나에 {닉네임: 시각(ms)} 을 JSON 으로 담는다. 읽고-고쳐-쓰는 사이에 다른 요청이 끼어들면
     한 명이 잠깐 빠질 수 있어 아주 짧은 스크립트 잠금(tryLock)으로 감싼다.
     잠금을 못 잡아도 실패시키지 않고 그냥 진행한다 — 다음 5초에 다시 맞는다. */

var PRES_KEY = 'presence.v1';
var PRES_KEEP = 60;         /* 초 — 이 시간 안에 두드린 닉네임을 '접속 중'으로 본다(앱 폴링 5초) */
var PRES_CACHE_SEC = 900;   /* 캐시 키 수명(초). 아무도 없으면 저절로 사라진다(최대 6시간) */
var PRES_MAX = 40;          /* 한 번에 돌려줄 닉네임 수(화면이 넘치지 않게) */
var PRES_NICK_MAX = 12;     /* 앱과 같은 닉네임 길이 */
var PRES_EDIT_KEEP = 30;    /* 초 — 이 시간 안에 editing 두드림이 온 닉네임을 '입력 중'으로 본다(앱 5초 폴링) */

/* 앱과 같은 규칙으로 닉네임을 다듬는다(보이지 않는 문자·연속 공백 정리, 12자) */
function presenceNick(v) {
  var s = normText(v).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ');
  s = normText(s);
  return s.length > PRES_NICK_MAX ? s.slice(0, PRES_NICK_MAX) : s;
}

function presenceLoad() {
  try {
    var raw = CacheService.getScriptCache().get(PRES_KEY);
    if (!raw) return {};
    var o = JSON.parse(raw);
    return (o && typeof o === 'object') ? o : {};
  } catch (err) { return {}; }
}

function presenceStore(map) {
  try {
    CacheService.getScriptCache().put(PRES_KEY, JSON.stringify(map), PRES_CACHE_SEC);
    return true;
  } catch (err) { return false; }
}

function presenceSortKo(a, b) {
  try { return String(a).localeCompare(String(b), 'ko'); } catch (err) { /* 아래 비교로 */ }
  return a < b ? -1 : (a > b ? 1 : 0);
}

/* 접속 기록 한 칸 — 옛 모양(숫자 = 시각)과 새 모양({t:시각, e:입력 중 시각}) 둘 다 읽는다 */
function presEntry_(v) {
  if (v && typeof v === 'object') return { t: Number(v.t) || 0, e: Number(v.e) || 0 };
  return { t: Number(v) || 0, e: 0 };
}

/* 지금 접속 중인 닉네임 목록(갱신 없이) — 관리자에게 보여 줄 목록에도 쓴다 */
function presenceList() {
  var now = Date.now(), windowMs = PRES_KEEP * 1000;
  var map = presenceLoad(), list = [], k, e;
  for (k in map) {
    if (!map.hasOwnProperty(k)) continue;
    e = presEntry_(map[k]);
    if (e.t && now - e.t <= windowMs && now - e.t > -windowMs) list.push(k);
  }
  list.sort(presenceSortKo);
  return list;
}

/* 지금 배차를 입력·수정 중인 닉네임 — 관리자는 절대 들어가지 않는다 */
function presenceEditing() {
  var now = Date.now(), map = presenceLoad(), list = [], k, e;
  for (k in map) {
    if (!map.hasOwnProperty(k)) continue;
    if (k === '관리자') continue;
    e = presEntry_(map[k]);
    if (e.e && now - e.e <= PRES_EDIT_KEEP * 1000 && now - e.e > -PRES_EDIT_KEEP * 1000) list.push(k);
  }
  list.sort(presenceSortKo);
  return list;
}

/* 지금 접속 중인 닉네임 목록. nick 이 있으면 그 사람의 시각도 지금으로 갱신한다. */
function presenceUpdate(nick, editing) {
  var now = Date.now(), windowMs = PRES_KEEP * 1000;
  var map = presenceLoad(), keep = {}, list = [], k, t, me, ed = false;
  for (k in map) {
    if (!map.hasOwnProperty(k)) continue;
    var ce = presEntry_(map[k]);
    if (ce.t && now - ce.t <= windowMs && now - ce.t > -windowMs) keep[k] = { t: ce.t, e: ce.e };
  }
  me = presenceNick(nick);
  if (me === '관리자') me = '';        /* 관리자는 '접속 중'에 절대 뜨지 않는다(스텔스) */
  ed = (normText(editing) === '1' || normText(editing) === 'true');
  if (me) {
    var prev = keep[me] || { t: 0, e: 0 };
    keep[me] = { t: now, e: ed ? now : (prev.e && now - prev.e <= PRES_EDIT_KEEP * 1000 ? prev.e : 0) };
  }
  var saved = presenceStore(keep);
  for (k in keep) if (keep.hasOwnProperty(k)) list.push(k);
  list.sort(presenceSortKo);
  if (list.length > PRES_MAX) {
    list = list.slice(0, PRES_MAX);
    if (me && list.indexOf(me) < 0) list[PRES_MAX - 1] = me;
  }
  return { ok: true, online: list, editing: presenceEditing(), me: me, keep: PRES_KEEP, now: now, saved: saved };
}

/* 짧은 잠금으로 감싼 갱신 — 잠금을 못 잡아도 그냥 진행한다.
   관리자 토큰이면 목록에 아무것도 더하지 않고 지금 목록만 돌려준다(관리자는 보이지 않는다).
   응답에는 늘 `notice`(긴급 공지)와 `ro`(그 계정의 읽기 전용)를 실어, 앱이 5초마다 새 공지·
   바뀐 읽기 전용 상태를 받는다. 직원 토큰이면 `role`·`ver` 도 함께 실어 세대가 바뀐 기기를 앱이 안다. */
function presencePing(nick, tok, ver, editing) {
  var acc = accountByAuth(normText(tok).toLowerCase());
  var extra = { notice: noticeLoad(), vret: vehReturnToday_() };
  if (acc) { extra.ro = !!(acc.ro && !acc.isAdmin); extra.role = acc.role;
    extra.ver = parseInt(acc.ver, 10) || 0; extra.pwState = acc.pwState || 'unknown'; }
  var res;
  if (adminOk(tok, ver)) {
    res = { ok: true, admin: true, online: presenceList(), editing: presenceEditing(), keep: PRES_KEEP, now: Date.now() };
  } else {
    var lock = null;
    try { lock = LockService.getScriptLock(); } catch (err) { lock = null; }
    if (lock) { try { lock.tryLock(300); } catch (err2) { lock = null; } }
    try {
      res = presenceUpdate(nick, editing);
    } finally {
      if (lock) { try { lock.releaseLock(); } catch (err3) {} }
    }
  }
  res.notice = extra.notice;
  res.vret = extra.vret || {};
  if (extra.ro != null) res.ro = extra.ro;
  if (extra.role) res.role = extra.role;
  if (extra.ver != null) res.ver = extra.ver;
  res.pwState = extra.pwState || 'unknown';
  return res;
}

/* ═══════════ 직원 접속 기록 (access) — 시트가 아니라 스크립트 속성에 ═══════════
   앱은 로그인 직후와 화면으로 돌아올 때  ?action=access&role=<직책>  을 한 번 보낸다.
   · 같은 직책이 3분(ACCESS_GAP_MS) 안에 또 두드리면 새 줄을 만들지 않는다(5초 폴링과 구분).
   · 최근 ACCESS_KEEP(1,000)건만 남기고, 스크립트 속성 한 값의 크기 한도(9KB)를 넘지 않도록
     조각(`access.log.v1.0`, `.1`, …)으로 나눠 담는다(각 조각은 JSON [[t,역할번호],…]).
   · 관리자 토큰은 기록하지 않는다 — 관리자 접속은 어디에도 남지 않는다.
   · 시트에는 아무 탭도 만들지 않는다. */

/* 지금 계정 목록에 있는 '직원' 직책인가 — 관리자·서비스 토큰·지운 직책은 접속 기록에 넣지 않는다 */
function validRole(role) {
  var r = normText(role), list = accountsLoad().list, i;
  if (!r || r === ADMIN_ROLE) return false;
  for (i = 0; i < list.length; i++) if (!list[i].isAdmin && list[i].role === r) return true;
  return false;
}

/* 옛 조각은 [시각, 역할번호], 새 조각은 [시각, '직책이름'] — 둘 다 읽는다 */
function accessDecode(chunk) {
  var out = [], rows, i, who;
  try { rows = JSON.parse(chunk); } catch (err) { return out; }
  if (Object.prototype.toString.call(rows) !== '[object Array]') return out;
  for (i = 0; i < rows.length; i++) {
    if (!rows[i] || rows[i].length < 2) continue;
    who = (typeof rows[i][1] === 'number') ? (LEGACY_ROLES[rows[i][1]] || '') : normText(rows[i][1]);
    if (!who) continue;
    out.push({ t: Number(rows[i][0]) || 0, role: who });
  }
  return out;
}

/* 기록 읽기 — 오래된 것부터(배열 끝이 최신). 조각이 없으면 예전 한 덩어리 JSON 도 읽는다. */
function accessRead() {
  try {
    var props = PropertiesService.getScriptProperties();
    var metaRaw = props.getProperty(ACCESS_META);
    if (metaRaw) {
      var meta = JSON.parse(metaRaw), n = parseInt(meta && meta.n, 10) || 0;
      var list = [], i, raw;
      for (i = 0; i < n; i++) {
        raw = props.getProperty(ACCESS_PROP + '.' + i);
        if (raw) list = list.concat(accessDecode(raw));
      }
      return list;
    }
    var one = props.getProperty(ACCESS_PROP);
    if (one) {
      var arr = JSON.parse(one);
      if (Object.prototype.toString.call(arr) === '[object Array]') {
        var out = [], j;
        for (j = 0; j < arr.length; j++) {
          if (!arr[j]) continue;
          out.push({ t: Number(arr[j].t) || 0, role: normText(arr[j].role) });
        }
        return out;
      }
    }
  } catch (err) { /* 아래 빈 목록 */ }
  return [];
}

/* 조각으로 나눠 쓰기 — 줄어든 예전 조각은 지운다 */
function accessWrite(list) {
  try {
    var props = PropertiesService.getScriptProperties();
    var parts = [], buf = [], size = 2, i, s, role;
    var oldN = 0;
    try {
      var meta = JSON.parse(props.getProperty(ACCESS_META) || '{}');
      oldN = parseInt(meta && meta.n, 10) || 0;
    } catch (err2) { oldN = 0; }
    for (i = 0; i < list.length; i++) {
      role = normText(list[i].role);
      if (!role) continue;
      s = '[' + (Number(list[i].t) || 0) + ',' + JSON.stringify(role) + ']';
      if (buf.length && size + s.length + 1 > ACCESS_CHUNK) {
        parts.push('[' + buf.join(',') + ']');
        buf = []; size = 2;
      }
      buf.push(s);
      size += s.length + 1;
    }
    if (buf.length) parts.push('[' + buf.join(',') + ']');
    for (i = 0; i < parts.length; i++) props.setProperty(ACCESS_PROP + '.' + i, parts[i]);
    for (i = parts.length; i < oldN; i++) props.deleteProperty(ACCESS_PROP + '.' + i);
    props.setProperty(ACCESS_META, JSON.stringify({ n: parts.length }));
    props.deleteProperty(ACCESS_PROP);      /* 예전 한 덩어리 키가 있으면 정리 */
    return true;
  } catch (err3) { return false; }
}

/* 접속 한 번 기록. 반환: {ok, logged, debounced?, admin?, at, role, count}
   기록하는 직책은 **그 토큰의 계정 직책**과 같아야 한다(남의 직책 이름으로 적지 못하게). */
function accessPing(role, tok) {
  if (adminOk(tok)) return { ok: true, admin: true, logged: false };   /* 관리자는 남기지 않는다 */
  var acc = accountByAuth(tok);
  var r = normText(role);
  if (!acc || acc.isAdmin || !r || r !== acc.role) return { ok: true, logged: false, reason: 'role' };
  var now = Date.now(), lock = null, res = null;
  try { lock = LockService.getScriptLock(); } catch (err) { lock = null; }
  if (lock) { try { lock.tryLock(500); } catch (err2) { lock = null; } }
  try {
    var list = accessRead(), i, last = null;
    for (i = list.length - 1; i >= 0; i--) {
      if (list[i].role === r) { last = list[i]; break; }
    }
    if (last && Math.abs(now - last.t) < ACCESS_GAP_MS) {
      res = { ok: true, logged: false, debounced: true, at: last.t, role: r, count: list.length };
    } else {
      list.push({ t: now, role: r });
      if (list.length > ACCESS_KEEP) list = list.slice(list.length - ACCESS_KEEP);
      var saved = accessWrite(list);
      /* 초기 비밀번호(8669…) 사용 중인 계정이면 '미변경 상태로 마지막 접속한 시각'을 남긴다(2026-12-18) */
      if (acc.pwState === 'default') {
        var stA = accountsLoad(), accA = accountInList(stA.list, acc.id);
        if (accA) { accA.pwDefaultSeenAt = now; accountsSave(stA); }
      }
      res = { ok: true, logged: saved, at: now, role: r, count: list.length, saved: saved };
    }
  } catch (err3) {
    res = { ok: false, error: String(err3) };
  } finally {
    if (lock) { try { lock.releaseLock(); } catch (err4) {} }
  }
  return res;
}

/* ═══════════ 관리자 전용: 작업 이력(시트 활동기록) + 접속 기록 ═══════════ */
function adminLogs(limit, tok) {
  var n = parseInt(limit, 10);
  if (!(n >= 1)) n = 400;
  if (n > 1000) n = 1000;
  var activity = [];
  try {
    var sh = null;
    var bk = activityBook();
    if (bk) { try { sh = bk.getSheetByName(LOG_TAB); } catch (errB) { sh = null; } }
    if (!sh) sh = findSheet(SpreadsheetApp.openById(SHEET_ID), LOG_TAB);
    if (sh) {
      var vals = sh.getDataRange().getDisplayValues();
      var start = Math.max(1, vals.length - n);      /* 0행은 머리말 */
      var r, row;
      for (r = vals.length - 1; r >= start; r--) {
        row = vals[r];
        if (!row || !normText(row[0])) continue;
        activity.push({ t: normText(row[0]), actor: normText(row[1]), kind: normText(row[2]),
          where: normText(row[3]), detail: normText(row[4]) });
      }
    }
  } catch (err) { /* 이력이 없어도 접속 기록은 돌려준다 */ }
  var access = accessRead(), out = [], i;
  for (i = access.length - 1; i >= 0; i--) out.push({ t: access[i].t, role: access[i].role });
  return { ok: true, activity: activity, access: out, roles: roleNames(),
    accounts: accountsPublic(), me: roleOfToken(tok),
    keep: ACCESS_KEEP, gap: ACCESS_GAP_MS, now: Date.now() };
}

/* 앱이 보는 탭 목록 — 숨긴 탭은 빼고 돌려준다.
   지난 날짜 탭은 hidePastDateTabs_ 가 숨기므로 앱의 날짜 목록에서도 저절로 빠진다.
   (read 는 이름으로 찾으므로 숨긴 탭도 여전히 읽을 수 있다.) */
function tabNames() {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = ss.getSheets(), out = [], i, hid;
  for (i = 0; i < sh.length; i++) {
    hid = false;
    try { hid = (typeof sh[i].isSheetHidden === 'function') ? !!sh[i].isSheetHidden() : false; } catch (err) { hid = false; }
    if (!hid) out.push(sh[i].getName());
  }
  /* v48 — 지난달력 백업에 보관된 지난 달 달력 탭도 목록에 올린다. 달력 화면에서 지난 달을 그대로 보고,
     calTabForMonth(월간 통계)도 지난 달 달력 탭을 찾을 수 있다(탭 그리드는 tabGrid 가 백업 시트에서 읽는다). */
  try {
    var bk = pastCalBook_();
    if (bk) {
      var bsh = bk.getSheets(), j, bn;
      for (j = 0; j < bsh.length; j++) {
        bn = bsh[j].getName();
        if (!calMonthTabName_(bn)) continue;
        if (out.indexOf(bn) >= 0) continue;
        out.push(bn);
      }
    }
  } catch (errB) { /* 백업 시트를 못 읽어도 본 시트 목록은 그대로 */ }
  return out;
}

/* 탭 하나를 화면에 보이는 그대로 CSV 로 (없는 탭이면 null) */
function tabCsv(tabName) {
  var grid = tabGrid(tabName);
  return grid === null ? null : csvFromGrid(grid);
}

/* 탭 하나의 그리드(화면 그대로) — 없으면 null. 읽기·스냅샷이 같은 읽기를 함께 쓴다. */
function tabGrid(tabName) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, tabName);
  if (!sh && calMonthTabName_(tabName)) {
    /* v48 — 본 시트에서 옮긴 지난 달 달력 탭은 지난달력 백업 시트에서 읽는다 */
    try {
      var bk = pastCalBook_();
      if (bk) sh = bk.getSheetByName(normText(tabName));
    } catch (errB) { sh = null; }
  }
  if (!sh) return null;
  var rng = sh.getDataRange();
  if (rng.getNumRows() < 1) return [];
  return rng.getDisplayValues();
}

function csvFromGrid(vals) {
  var out = [], r, c, row, cells;
  for (r = 0; r < vals.length; r++) {
    row = vals[r];
    cells = [];
    for (c = 0; c < row.length; c++) cells.push(csvCell(row[c]));
    out.push(cells.join(','));
  }
  return out.join('\n');
}

function csvCell(v) {
  var s = (v == null ? '' : String(v));
  if (s.indexOf('"') >= 0 || s.indexOf(',') >= 0 || s.indexOf('\n') >= 0 || s.indexOf('\r') >= 0) {
    return '"' + s.replace(/"/g, '""') + '"';
  }
  return s;
}

/* ═══════════ 쓰기 (앱에서 적은 배차·달력 일정을 시트에) ═══════════ */

function doPost(e) {
  try {
    var body = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (!authOk(body.auth, body.ver)) return unauthorized();
    /* TV 자동 로그인 토큰(읽기 전용)은 쓰기·관리·self_password 어디에도 쓸 수 없다 */
    if (isTvTok_(body.auth)) return out({ ok: false, error: 'forbidden' });
    if (body.secret !== SECRET) return out({ ok: false, error: 'secret' });
    /* 계정 관리는 관리자 토큰만 — 일반 직원·서비스 토큰이면 forbidden */
    if (body.action === 'admin') {
      if (!adminOk(body.auth, body.ver)) return out({ ok: false, error: 'forbidden' });
      if (body.op === 'restore_trash' || body.op === 'sheet_add' || body.op === 'sheet_del' ||
          body.op === 'hide_past' || body.op === 'vehicles_add' || body.op === 'vehicles_update' ||
          body.op === 'vehicles_del' || body.op === 'vehicles_driver' || body.op === 'cal_del' ||
          body.op === 'trash_clear' || body.op === 'reserve_reseed' || body.op === 'past_archive' ||
          body.op === 'far_remind_set') {
        var ares = adminExtra(body);
        /* v39 수정 — 예전에는 여기서 바로 돌려줘 아래 readCacheBust_ 를 건너뛰었다.
           관리자 작업(시트 추가·삭제·달력 삭제·휴지통 복구 등)이 성공하면 읽기 캐시 세대를 바꾼다. */
        if (ares && ares.ok) { try { readCacheBust_(); } catch (errAB) { /* 캐시를 못 비워도 작업은 끝났다 */ } }
        return out(ares);
      }
      return out(adminAccount(body));
    }
    /* 본인 비밀번호 변경 — 계정 속성만 고치고 시트는 건드리지 않으므로 읽기 전용 직책도 허용한다 */
    if (body.action === 'self_password') return out(selfPassword(body));
    /* 읽기 전용 계정은 시트를 쓰지 않는다 — 열기도 전에 거절한다 */
    if (readonlyTok(body.auth)) return out({ ok: false, error: 'readonly' });
    var res = null;
    if (body.action === 'dispatch') res = applyDispatch(body);
    else if (body.action === 'calendar' && body.op === 'ensure') {
      if (!adminOk(body.auth, body.ver) && !isServiceTok_(body.auth)) return out({ ok: false, error: 'forbidden' });
      res = calEnsure(body);
    }
    else if (body.action === 'calendar') res = applyCalendar(body);
    else if (body.action === 'vehicle') res = vehicleNoteSet(body);
    else if (body.action === 'veh_return') res = vehReturnApply(body);
    else if (body.action === 'reserve') res = reserveApply(body);
    else if (body.action === 'contact') res = contactApply(body);
    else return out({ ok: false, error: 'action' });
    /* 시트를 건드렸으면 읽기 캐시를 비운다 — 적은 즉시 다음 ?action=read 에 보인다 */
    try { readCacheBust_(); } catch (errBust) { /* 캐시를 못 비워도 쓰기는 끝났다(수명이 짧다) */ }
    return out(res);
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
}
function out(o) {
  return ContentService.createTextOutput(JSON.stringify(o))
    .setMimeType(ContentService.MimeType.JSON);
}

function normText(v) {
  if (v == null) return '';
  return String(v).replace(/\u00a0/g, ' ').replace(/^\s+|\s+$/g, '');
}

/* 이름 비교용: 공백·보이지 않는 문자를 모두 없앤다 */
function normKey(v) {
  return normText(v).replace(/[\s\u00a0\u200b\u200c\u200d\ufeff]+/g, '');
}

/* '8:00', '08:00', '0905', '오후 11:55', Date → 'HH:MM' */
function normTime(v) {
  if (v == null || v === '') return '';
  if (Object.prototype.toString.call(v) === '[object Date]') {
    var hh = v.getHours(), mm = v.getMinutes();
    return (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
  }
  var s = String(v);
  var pm = /(오후|PM)/i.test(s), am = /(오전|AM)/i.test(s);
  var m = /(\d{1,2})\s*[:：.]\s*(\d{1,2})/.exec(s);
  if (!m) {
    m = /^\s*(\d{1,2})\s*(\d{2})\s*$/.exec(s);       /* 0905 · 905 */
    if (!m) return '';
  }
  var h = parseInt(m[1], 10), mi = parseInt(m[2], 10);
  if (isNaN(h) || isNaN(mi) || h > 23 || mi > 59) return '';
  if (pm && h < 12) h += 12;
  else if (am && h === 12) h = 0;
  return (h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi;
}

/* 시간 칸이 '취소'인가 — 공백을 뺀 글자에 '취소'가 들어가면 취소 건(취소 · 취소됨 · 취소 …).
   취소 건은 운행 기록·통계·배차 건수에 세지 않고, 시간 칸이 '취소'로 바뀌면 취소 푸시를 보낸다. */
function isCancelText(v) { return /취소/.test(normKey(v)); }

function findSheet(ss, tabName) {
  var name = normText(tabName);
  if (name) {
    var sh = ss.getSheetByName(name);
    if (sh) return sh;
  }
  return null;
}

/* ═══════════ 활동기록 (누가 무엇을 했는지 시트에 한 줄씩) ═══════════
   배차·달력 칸의 서식은 그대로 두고, 별도 탭에만 덧붙인다.
   로그를 못 남겨도 원래 쓰기는 성공으로 돌려준다(기록 때문에 저장이 실패하지 않게). */

function pad2(n) { return (n < 10 ? '0' : '') + n; }

function stampNow() {
  try {
    if (typeof Utilities !== 'undefined' && Utilities.formatDate) {
      return Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm:ss');
    }
  } catch (err) { /* 아래 계산으로 */ }
  var d = new Date(Date.now() + 9 * 3600 * 1000);
  return d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate()) + ' ' +
    pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes()) + ':' + pad2(d.getUTCSeconds());
}

function logSheet(ss) {
  var sh = null;
  try { sh = ss.getSheetByName(LOG_TAB); } catch (err) { sh = null; }
  if (!sh) {
    sh = ss.insertSheet(LOG_TAB);
    sh.appendRow(LOG_HEAD);
  } else {
    var empty = false;
    try { empty = (sh.getLastRow() === 0); } catch (err) { empty = false; }
    if (empty) sh.appendRow(LOG_HEAD);
  }
  return sh;
}

/* 기록용 글자 — 시트가 수식으로 읽는 맨 앞 글자(= + - @)는 전각으로 바꿔 #NAME? 가 되지 않게 */
function logText(v) {
  var s = (v == null ? '' : String(v));
  if (/^[=+\-@]/.test(s)) {
    var map = { '=': '\uff1d', '+': '\uff0b', '-': '\uff0d', '@': '\uff20' };
    s = map[s.charAt(0)] + s.slice(1);
  }
  return s;
}
function appendLog(ss, actor, kind, where, detail) {
  try {
    var sh = activityTab();
    var row = [stampNow(), normText(actor) || '알 수 없음', kind, logText(where || ''), logText(detail || '')];
    var last = 1;
    try { last = Math.max(2, sh.getLastRow() + 1); } catch (err) { last = 2; }
    var i;
    for (i = 0; i < row.length; i++) writeCell(sh, last, i + 1, row[i]);
    return true;
  } catch (err) {
    try { activityTab().appendRow([stampNow(), normText(actor) || '알 수 없음', kind, logText(where || ''), logText(detail || '')]); return true; }
    catch (err2) { return false; }
  }
}

/* ═══════════ 활동기록을 담는 비공개 스프레드시트 ═══════════
   공유 시트(1266UL…)에 있던 활동기록 탭을 **소유자만 여는 새 시트**로 옮겼다.
   · 새 시트 ID 는 스크립트 속성 `activity.sheet.v1` 에만 있다(공개 저장소·앱에는 없다).
   · 모든 기록(appendLog)과 관리자 화면의 읽기(adminLogs)가 이 시트를 쓴다.
   · 속성이 비어 있으면(아직 옮기기 전) 예전처럼 공유 시트의 활동기록 탭을 쓴다. */

function activityId() {
  return normText(PropertiesService.getScriptProperties().getProperty(ACT_PROP));
}

function activityBook() {
  var id = activityId();
  if (!id) return null;
  try { return SpreadsheetApp.openById(id); } catch (err) { return null; }
}

/* 활동기록 탭 — 비공개 시트가 있으면 그곳, 없으면 공유 시트(예전 방식) */
function activityTab() {
  var bk = activityBook();
  if (bk) {
    var sh = null;
    try { sh = bk.getSheetByName(LOG_TAB); } catch (err) { sh = null; }
    if (!sh) { sh = bk.insertSheet(LOG_TAB); sh.appendRow(LOG_HEAD); }
    else {
      var empty = false;
      try { empty = (sh.getLastRow() === 0); } catch (err2) { empty = false; }
      if (empty) sh.appendRow(LOG_HEAD);
    }
    return sh;
  }
  return logSheet(SpreadsheetApp.openById(SHEET_ID));
}

/* 편집기에서 한 번 — 비공개 시트를 만들고 기존 활동기록을 그대로 옮긴다.
   이미 있으면 새로 만들지 않고 빠진 행만 채운다. 만들어진 시트는 기본이 '제한됨'이다. */
function setupActivitySheet() {
  var props = PropertiesService.getScriptProperties();
  var id = activityId(), bk = null, created = false;
  if (id) { try { bk = SpreadsheetApp.openById(id); } catch (err) { bk = null; } }
  if (!bk) {
    bk = SpreadsheetApp.create('hn-puls 활동기록 (관리자 전용 비공개)');
    id = bk.getId();
    created = true;
  }
  var dst = bk.getSheetByName(LOG_TAB);
  if (!dst) { dst = bk.insertSheet(LOG_TAB); }
  var emptyDst = false;
  try { emptyDst = (dst.getLastRow() === 0); } catch (errE) { emptyDst = false; }
  if (emptyDst) dst.appendRow(LOG_HEAD);          /* 머리말을 먼저 */
  var src = null;
  try { src = SpreadsheetApp.openById(SHEET_ID).getSheetByName(LOG_TAB); } catch (err2) { src = null; }
  var srcRows = 0, have = 0, copied = 0;
  if (src) {
    var vals = src.getDataRange().getDisplayValues();
    srcRows = vals.length;
    have = Math.max(0, dst.getLastRow() - 1);
    if (have < (srcRows - 1)) {
      /* 머리말 + 남은 줄 — = + - @ 로 시작하는 글은 전각으로 바꿔 수식이 되지 않게 */
      var start = have + 1, r, c, row;
      for (r = start; r < srcRows; r++) {
        row = vals[r] || [];
        var outRow = [];
        for (c = 0; c < LOG_HEAD.length; c++) outRow.push(logText(row[c] == null ? '' : row[c]));
        dst.appendRow(outRow);
        copied++;
      }
    }
  }
  props.setProperty(ACT_PROP, id);
  return { ok: true, id: id, url: bk.getUrl(), created: created, copied: copied,
    srcRows: srcRows, rows: Math.max(0, dst.getLastRow() - 1) };
}

/* 편집기에서 한 번 — 옮긴 뒤 공유 시트의 활동기록 탭을 지운다(비공개 시트가 더 많이 갖고 있을 때만) */
function removeOldLogTab() {
  var bk = activityBook();
  if (!bk) return { ok: false, error: 'activity.sheet.v1 이 없습니다 — setupActivitySheet() 먼저' };
  var dst = null;
  try { dst = bk.getSheetByName(LOG_TAB); } catch (err) { dst = null; }
  var have = dst ? Math.max(0, dst.getLastRow() - 1) : 0;
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var src = null;
  try { src = ss.getSheetByName(LOG_TAB); } catch (err2) { src = null; }
  if (!src) return { ok: true, note: '이미 없음', have: have };
  var srcRows = Math.max(0, src.getLastRow() - 1);
  if (have < srcRows) return { ok: false, error: '비공개 시트 행이 부족합니다', have: have, srcRows: srcRows };
  ss.deleteSheet(src);
  return { ok: true, deleted: true, have: have, srcRows: srcRows, id: activityId(), url: bk.getUrl() };
}

/* 편집기용 확인 — 비공개 시트 상태·행 수·공유 시트에 옛 탭이 남았는지 */
function checkActivitySheet() {
  var bk = activityBook();
  var out = { ok: !!bk, id: activityId(), url: bk ? bk.getUrl() : '',
    rows: 0, hasOldTab: false, owner: '', editors: 0 };
  if (bk) {
    var sh = null;
    try { sh = bk.getSheetByName(LOG_TAB); } catch (err) { sh = null; }
    out.rows = sh ? Math.max(0, sh.getLastRow() - 1) : 0;
    try { out.owner = bk.getOwner().getEmail(); } catch (err2) {}
    try { out.editors = (bk.getEditors() || []).length; } catch (err3) {}
  }
  try { out.hasOldTab = !!SpreadsheetApp.openById(SHEET_ID).getSheetByName(LOG_TAB); } catch (err4) {}
  return out;
}

/* '3329 · 09:05 김금숙 · 구교 주공 - 우리병원' */
function runLine(veh, time, name, route) {
  var parts = [veh || ''];
  parts.push((time ? time + ' ' : '') + (name || ''));
  if (route) parts.push(route);
  var out = [], i;
  for (i = 0; i < parts.length; i++) if (normText(parts[i])) out.push(normText(parts[i]));
  return out.join(' · ');
}

/* ═══════════ 배차 쓰기 ═══════════ */

function isVehCell(v) {
  return /^\d{4}$/.test(normText(v).replace(/\s+/g, ''));
}

/* 시간 칸에 단독으로 적힌 4자리 차량번호 — 대체 차량 표기(예: 5330). 아니면 ''.
   2026-12-25 지시: 차량 블록의 시간 칸에 단독 차량번호가 적혀 있으면 그 줄부터 그 블록의
   배차는 그 차량(대체 차량) 것으로 보고, 원래 차량은 그날 쉬는 날(휴무·대체)로 처리한다. */
function vehReplaceNo_(cell) {
  var s = normText(cell).replace(/\s+/g, '').replace(/\.0+$/, '');
  return /^\d{4}$/.test(s) ? s : '';
}

/* 헤더 행(차량 번호가 2개 이상 있는 행)과 그 차량의 열 위치(0부터)를 찾는다.
   머리글에 없는 번호라도 시간 칸에 단독 차량번호(5330 등 대체 표기)로 적혀 있으면 그 블록의 열을 돌려준다
   — from = 그 표기가 시작되는 행(0부터). 배차 추가는 그 행 아래에만 넣는다. */
function findVehColumn(grid, veh) {
  var r, c, nums, i, hr = -1, cols = [], r2;
  for (r = 0; r < Math.min(8, grid.length); r++) {
    nums = [];
    for (c = 0; c < grid[r].length; c++) {
      if (isVehCell(grid[r][c])) nums.push(c);
    }
    if (nums.length >= 2) { hr = r; cols = nums; break; }
  }
  if (hr < 0) return { row: -1, col: -1, from: -1 };
  for (i = 0; i < cols.length; i++) {
    if (normText(grid[hr][cols[i]]).replace(/\s+/g, '') === veh) return { row: hr, col: cols[i], from: hr };
  }
  /* 대체 차량 표기(5330 등) — 시간 칸(머리 열 + 1)에 단독 차량번호가 있는 블록 */
  for (i = 0; i < cols.length; i++) {
    c = cols[i];
    for (r2 = hr + 1; r2 < grid.length; r2++) {
      if (vehReplaceNo_((grid[r2] || [])[c + 1]) === veh) return { row: hr, col: c, from: r2 };
    }
  }
  return { row: hr, col: -1, from: -1 };
}

/* 쓸 행 찾기
   1) (이름 + 시간)이 같은 행
   2) 이름이 바뀌었을 수 있으니, 그 시간의 행이 그 차량 칸에 **하나뿐**이면 그 행
      (같은 시간에 두 사람이 있으면 잘못 덮어쓸 수 있어 건너뛴다) */
function findRow(grid, loc, matchName, matchTime) {
  var r, nm, tm, key = normKey(matchName), same = [], i;
  for (r = loc.row + 1; r < grid.length; r++) {
    nm = normText(grid[r][loc.col]);
    tm = normTime(grid[r][loc.col + 1]);
    if (key && normKey(nm) === key && (!matchTime || tm === matchTime)) return { row: r, how: 'name+time' };
    if (matchTime && tm === matchTime && (nm || normText(grid[r][loc.col + 2]))) same.push(r);
  }
  if (matchTime && same.length === 1) return { row: same[0], how: 'time-only' };
  return { row: -1, how: '' };
}

/* 칸에 글자를 쓴다. '=' · '+' · '@' 로 시작하는 글은 시트가 수식으로 읽어 #ERROR! 가 되므로
   그럴 때는 서식 있는 글자(rich text)로 넣어 글자 그대로 남긴다. */
function writeCell(sh, row1, col1, val) {
  var rg = sh.getRange(row1, col1);
  var str = (val == null ? '' : String(val));
  if (/^[=+@]/.test(str)) {
    try {
      rg.setRichTextValue(SpreadsheetApp.newRichTextValue().setText(str).build());
      return;
    } catch (err) { /* 아래 setValue 로 */ }
  }
  rg.setValue(val);
}

/* 병합된 칸을 건드리지 않고 한 줄(name·time·route·memo)을 쓴다.
   병합 영역은 왼쪽 위 칸에만 쓰고, 병합에 가려진 칸은 건너뛴다(건너뛴 칸은 응답에 남긴다). */
function writeLine(sh, row1, col1, vals) {
  var blocked = {}, i, r, c, m, mr = [];
  try { mr = sh.getRange(row1, col1, 1, 4).getMergedRanges() || []; } catch (err) { mr = []; }
  for (i = 0; i < mr.length; i++) {
    m = mr[i];
    if (m.getNumRows() <= 1 && m.getNumColumns() <= 1) continue;
    for (r = m.getRow(); r < m.getRow() + m.getNumRows(); r++) {
      for (c = m.getColumn(); c < m.getColumn() + m.getNumColumns(); c++) {
        if (r !== m.getRow() || c !== m.getColumn()) blocked[r + ',' + c] = true;
      }
    }
  }
  var skipped = [], wrote = [];
  for (i = 0; i < 4; i++) {
    r = row1; c = col1 + i;
    if (blocked[r + ',' + c]) { skipped.push(colName(c) + r); continue; }
    try {
      writeCell(sh, r, c, vals[i] == null ? '' : vals[i]);
      wrote.push(colName(c) + r);
    } catch (err) {
      skipped.push(colName(c) + r);
    }
  }
  return { wrote: wrote, skipped: skipped };
}

function colName(n) {
  var s = '';
  while (n > 0) {
    var m = (n - 1) % 26;
    s = String.fromCharCode(65 + m) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

/* 병합 정보: 이 열에서 '위 칸과 병합돼 가려진 행'(lower)을 표시한다.
   12-15 같은 탭은 배차 하나가 2행으로 병합돼 있어서, 아래쪽 행에 쓰면 화면에 안 보인다. */
function mergeRows(sh, col) {
  var lower = {};
  var maxRow = 1;
  try { maxRow = sh.getMaxRows(); } catch (e) { maxRow = sh.getDataRange().getNumRows(); }
  var mr = [];
  try { mr = sh.getRange(1, col, maxRow, 1).getMergedRanges() || []; } catch (e) { mr = []; }
  for (var i = 0; i < mr.length; i++) {
    var m = mr[i];
    if (m.getNumRows() <= 1) continue;
    for (var r = m.getRow() + 1; r < m.getRow() + m.getNumRows(); r++) lower[r] = true;
  }
  return lower;
}

function applyDispatch(b) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, b.tab);
  if (!sh) return { ok: false, error: 'tab not found: ' + b.tab };

  /* 화면에 보이는 글자로 읽는다 — getValues() 는 시간을 1899년 Date 로 주는데
     서울 LMT(+8:27) 때문에 '23:55' 가 몇 분 어긋나 매칭이 실패한다. */
  var grid = sh.getDataRange().getDisplayValues();
  var veh = normText(b.veh).replace(/\s+/g, '');
  if (!veh) return { ok: false, error: 'vehicle empty' };
  var loc = findVehColumn(grid, veh);
  if (loc.row < 0) return { ok: false, error: 'vehicle header not found (no 4-digit numbers in first rows)' };
  if (loc.col < 0) return { ok: false, error: 'vehicle column not found: ' + veh };

  var col = loc.col + 1;                              /* 1-based */
  var mergeLower = mergeRows(sh, col);
  var matchTime = normTime(b.matchTime || b.time);
  var matchName = normText(b.matchName || b.name);
  var valName = normText(b.name);
  var valTime = normTime(b.time) || normText(b.time);
  var valRoute = normText(b.route);
  var found = findRow(grid, loc, matchName, matchTime);
  var row1 = found.row + 1;                            /* 1-based */
  var actor = normText(b.actor);
  var logged;

  if (b.op === 'del') {
    if (found.row < 0) return { ok: true, op: 'del', note: 'row not found (already gone)' };
    var delName = normText(grid[found.row][loc.col]);
    var delTime = normTime(grid[found.row][loc.col + 1]);
    var delRoute = normText(grid[found.row][loc.col + 2]);
    var delMemo = normText(grid[found.row][loc.col + 3]);
    var before = runLine(veh, delTime, delName, delRoute);
    var dw = writeLine(sh, row1, col, ['', '', '', '']);
    SpreadsheetApp.flush();
    logged = appendLog(ss, actor, '배차 삭제', normText(b.tab), before);
    /* 지운 배차는 휴지통(trash.v1)에 남겨 관리자가 1초 만에 되살릴 수 있게 한다 */
    var tid = trashPush({
      at: stampNow(), by: actor, tab: normText(b.tab),
      date: dateFromTabName(b.tab) || dateFromTitle(grid),
      veh: veh, time: delTime, name: delName, route: delRoute, memo: delMemo, restoredAt: ''
    });
    return { ok: true, op: 'del', row: row1, how: found.how, cleared: dw.wrote, skipped: dw.skipped,
      logged: logged, trash: tid };
  }

  if (b.op === 'edit') {
    if (found.row < 0) return { ok: false, error: 'row not found (edit)' };
    /* 시간을 안 바꿨으면 시트에 있던 표기 그대로 둔다(9:05 → 09:05 로 글씨가 바뀌지 않게) */
    var keepTime = normTime(grid[found.row][loc.col + 1]) === valTime ? normText(grid[found.row][loc.col + 1]) : '';
    var oldName = normText(grid[found.row][loc.col]);
    var oldTime = normTime(grid[found.row][loc.col + 1]);
    var ew = writeLine(sh, row1, col, [valName, keepTime || valTime, valRoute, '']);
    SpreadsheetApp.flush();
    logged = appendLog(ss, actor, '배차 수정', normText(b.tab),
      runLine(veh, oldTime, oldName, '') + ' → ' + runLine('', valTime, valName, valRoute));
    return { ok: true, op: 'edit', row: row1, how: found.how, wrote: ew.wrote, skipped: ew.skipped, logged: logged };
  }

  /* add: 같은 (시간, 이름) 행이 이미 있으면 중복으로 넣지 않는다 */
  if (found.row >= 0) return { ok: true, op: 'add', row: row1, note: 'already exists', how: found.how };

  var target = -1, r, nm, tm, rt, mm;
  /* 대체 차량(5330 등)은 표기 행부터 아래에만 넣는다 — 위에 넣으면 원래 차량 배차로 읽힌다 */
  var startRow = (loc.from != null && loc.from > loc.row) ? loc.from : loc.row + 1;
  for (r = startRow; r < grid.length; r++) {
    if (mergeLower[r + 1]) continue;                 /* 병합에 가려진 아래 행은 건너뛴다 */
    nm = normText(grid[r][loc.col]);
    tm = normText(grid[r][loc.col + 1]);
    rt = normText(grid[r][loc.col + 2]);
    mm = normText(grid[r][loc.col + 3]);
    if (!nm && !tm && !rt && !mm) { target = r; break; }
  }
  if (target < 0) target = Math.max(grid.length, loc.row + 1);   /* 표 아래 빈 줄이 없으면 맨 끝 */
  var aw = writeLine(sh, target + 1, col, [valName, valTime, valRoute, '']);
  SpreadsheetApp.flush();
  logged = appendLog(ss, actor, '배차 추가', normText(b.tab), runLine(veh, valTime, valName, valRoute));
  return { ok: true, op: 'add', row: target + 1, wrote: aw.wrote, skipped: aw.skipped, logged: logged };
}

/* ═══════════ 지운 배차 휴지통 (trash.v1) — 관리자만 ═══════════
   배차를 지울 때마다 그 원본(날짜 탭·차량·시간·이름·구간·비고·지운 사람·지운 시각)을 남긴다.
   관리자 화면의 [휴지통]에서 [복구]를 누르면 그 날짜 탭에 같은 배차를 다시 넣는다(1초 복구).
   · 최근 TRASH_MAX(100)건만 보관한다(속성 크기 한도).
   · 복구한 항목은 지우지 않고 restoredAt 만 적어 기록으로 남긴다. */

function trashLoad() {
  var out = { seq: 0, list: [] };
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(TRASH_PROP);
    if (!raw) return out;
    var o = JSON.parse(raw);
    out.seq = parseInt(o && o.seq, 10) || 0;
    out.list = (o && Object.prototype.toString.call(o.list) === '[object Array]') ? o.list : [];
  } catch (err) { out = { seq: 0, list: [] }; }
  return out;
}

function trashSave(st) {
  try {
    PropertiesService.getScriptProperties().setProperty(TRASH_PROP,
      JSON.stringify({ v: 1, seq: st.seq, list: st.list }));
    return true;
  } catch (err) { return false; }
}

/* 지운 배차 하나를 휴지통에 — 돌려주는 값은 그 항목 id */
function trashPush(e) {
  var st = trashLoad();
  st.seq = (parseInt(st.seq, 10) || 0) + 1;
  var item = {
    id: 't' + st.seq, at: normText(e.at) || stampNow(), by: normText(e.by),
    tab: normText(e.tab), date: normText(e.date), veh: normText(e.veh),
    time: normText(e.time), name: normText(e.name), route: normText(e.route), memo: normText(e.memo),
    restoredAt: ''
  };
  st.list.unshift(item);
  if (st.list.length > TRASH_MAX) st.list = st.list.slice(0, TRASH_MAX);
  trashSave(st);
  return item.id;
}

function adminTrash() {
  var st = trashLoad(), out = [], i, e;
  for (i = 0; i < st.list.length; i++) {
    e = st.list[i] || {};
    out.push({
      id: normText(e.id), at: normText(e.at), by: normText(e.by), tab: normText(e.tab),
      date: normText(e.date), veh: normText(e.veh), time: normText(e.time), name: normText(e.name),
      route: normText(e.route), memo: normText(e.memo), restoredAt: normText(e.restoredAt)
    });
  }
  return { ok: true, items: out, max: TRASH_MAX };
}

/* 휴지통 항목을 그 날짜 탭에 다시 넣는다 — 관리자만(doPost 에서 먼저 가른다) */
function restoreTrash(b) {
  var id = normText(b && b.id), st = trashLoad(), i, e = null;
  for (i = 0; i < st.list.length; i++) {
    if (normText(st.list[i] && st.list[i].id) === id) { e = st.list[i]; break; }
  }
  if (!e) return { ok: false, error: 'not_found' };
  if (normText(e.restoredAt)) return { ok: false, error: 'already_restored', at: normText(e.restoredAt) };
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, e.tab);
  if (!sh && e.date) {
    /* 탭 이름이 바뀌었을 수 있다 — 같은 날짜의 배차 탭을 찾아 그곳에 복구한다 */
    var shs = ss.getSheets(), j, d;
    for (j = 0; j < shs.length; j++) {
      d = dateFromTabName(shs[j].getName());
      if (d && d === normText(e.date)) { sh = shs[j]; break; }
    }
  }
  if (!sh) return { ok: false, error: 'tab not found: ' + normText(e.tab) };
  var res = applyDispatch({
    op: 'add', tab: sh.getName(), veh: e.veh, name: e.name, time: e.time, route: e.route,
    actor: normText(b.actor), auth: b.auth, ver: b.ver
  });
  if (!res || res.ok === false) return res;
  e.restoredAt = stampNow();
  e.restoredBy = normText(b.actor);
  trashSave(st);
  appendLog(ss, normText(b.actor), '배차 복구', sh.getName(), runLine(e.veh, e.time, e.name, e.route));
  return { ok: true, op: 'restore_trash', id: id, tab: sh.getName(), row: res.row,
    note: res.note || '', vehicles: vehicleNumbers() };
}

/* 휴지통 비우기 — 관리자만. 지운 배차 기록을 모두 지운다(되돌릴 수 없다). */
function trashClear(b) {
  var had = trashLoad().list.length;
  trashSave({ seq: 0, list: [] });
  try { appendLog(SpreadsheetApp.openById(SHEET_ID), normText(b && b.actor), '휴지통 비우기', '', had + '건 삭제'); } catch (err) {}
  return { ok: true, op: 'trash_clear', cleared: had };
}

/* ═══════════ 지난 날짜 탭 자동 숨김 ═══════════
   오늘(한국 시간)보다 이전 날짜의 배차 탭은 숨긴다(hideSheet).
   · 숨기기 전에 그 날짜의 배차 스냅샷(stats.snap.v1.<날짜>)을 반드시 남긴다 — 통계·과거 검색이 계속 살아 있다.
   · 배차 탭이 확실할 때만(이름에 날짜 + 첫 행들에 차량 번호 2개 이상) 숨긴다.
     달력·공휴일·입력셀·사본 같은 탭은 절대 건드리지 않는다.
   · 앱이 ?action=tabs 를 읽을 때 1시간에 한 번, 관리자 버튼은 force 로 바로 돈다. */

/* 숨기면 안 되는 탭인가 — 이름 기준 */
function sheetProtected_(name) {
  var s = normText(name);
  if (!s) return true;
  if (s === LOG_TAB || s === HOLIDAY_TAB) return true;
  if (s === RESERVE_TAB) return true;          /* 예약현황 — 숨김·삭제 대상이 아니다 */
  if (s.indexOf('입력셀') >= 0) return true;   /* 시각회원·이용자 입력셀 */
  if (s.indexOf('사본') >= 0) return true;     /* 스케줄 사본·복사용의 사본 */
  if (s.indexOf('달력') >= 0) return true;     /* 12월달력 */
  if (/^비고/.test(s) || /^공지/.test(s)) return true;
  return false;
}

/* 그리드에 실제 배차 줄이 있는가(스냅샷 없이도 숨길 수 있는지 판단할 때 쓴다) */
function gridRunCount_(grid) {
  var s = statSnapFromGrid('__x__', grid);
  return s ? s.n : 0;
}

function hidePastDateTabs_(force) {
  var out = { ok: true, today: kstToday(), hidden: [], kept: [], skipped: [], cached: false };
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (err) { cache = null; }
  if (!force && cache) {
    try { if (cache.get(HIDE_CACHE)) { out.cached = true; return out; } } catch (err2) { /* 그냥 진행 */ }
  }
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets(), i;
  for (i = 0; i < shs.length; i++) {
    var sh = shs[i], nm = sh.getName(), hid = false;
    try { hid = (typeof sh.isSheetHidden === 'function') ? !!sh.isSheetHidden() : false; } catch (err3) { hid = false; }
    if (sheetProtected_(nm)) continue;
    var d = dateFromTabName(nm);
    if (!d) continue;
    if (d >= out.today) { if (!hid) out.kept.push(nm); continue; }
    /* 이미 숨은 탭은 그리드를 읽지 않는다 — 숨긴 지난 탭이 쌓일수록 이 훑기가 무거워지기 때문이다.
       (2026-12-18 v38 — doGet 타임아웃 줄이기) */
    if (hid) { out.skipped.push([nm, 'already_hidden']); continue; }
    var grid = null;
    try { grid = sh.getDataRange().getDisplayValues(); } catch (err4) { continue; }
    if (!gridVehHeader(grid)) { out.skipped.push([nm, 'not_dispatch']); continue; }
    var hasSnap = !!statSnapLoad(d);
    if (!hasSnap) {
      try { statMaybeSave(nm, grid); } catch (err5) { /* 아래에서 다시 확인 */ }
      hasSnap = !!statSnapLoad(d);
    }
    /* 스냅샷을 못 남겼는데 배차가 있으면 숨기지 않는다(기록을 잃지 않게) */
    if (!hasSnap && gridRunCount_(grid) > 0) { out.skipped.push([nm, 'snapshot_failed']); continue; }
    try {
      sh.hideSheet();
      out.hidden.push(nm);
    } catch (err6) { out.skipped.push([nm, 'hide_failed']); }
  }
  if (out.hidden.length) { try { readCacheBust_(); } catch (errHB) { /* 목록 캐시는 15초짜리라 곧 맞는다 */ } }
  if (cache) { try { cache.put(HIDE_CACHE, String(Date.now()), HIDE_EVERY_SEC); } catch (err7) { /* 무시 */ } }
  /* v39 — 오래된 날짜 탭은 지난스케줄(앱연동)으로 옮긴다(하루 한 번 — 캐시로 거른다) */
  try { migratePastDateTabs_({}); } catch (errPA) { /* 이관 실패해도 숨김 결과는 그대로 */ }
  return out;
}


/* ═══════════ 지난 날짜 시트 이관 (v39, 2026-12-18) — 지난스케줄(앱연동) ═══════════
   · 본 시트(일정표 및 달력)에서 오늘 포함 최근 PAST_KEEP_DAYS(7)일보다 오래된 날짜 배차 탭을
     새 시트 '지난스케줄(앱연동)'(PAST_SHEET_ID)으로 옮긴다.
   · 옮기기 전에 그 날짜 스냅샷(stats.snap.v1.<날짜>)을 먼저 남긴다 — 통계·과거 검색이 그대로 살아 있다.
   · 이관은 '복사 → 내용이 글자까지 같은지 확인 → 본 시트에서 삭제' 순서로만 한다. 조금이라도 다르면 본 시트에 둔다.
   · 최근 7일은 본 시트에 남긴다(3329호 운행일지·장거리 3건 표·관리자 날짜 시트 복사가 지금처럼 동작).
   · 하루 한 번만 돈다(pushTick 1분 트리거 안, 그리고 hidePastDateTabs_ 가 부를 때 캐시로 거른다).
   · 편집기에서 migratePastDateTabs() 를 직접 실행해 즉시 돌릴 수도 있고, 관리자 [운영]의 버튼(past_archive)도 있다. */

function pastSheetId_() {
  try {
    var v = PropertiesService.getScriptProperties().getProperty(PAST_SHEET_PROP);
    if (v) return v;
  } catch (err) {}
  return PAST_SHEET_ID;
}

/* 지난스케줄(앱연동) 스프레드시트 — 못 열면 null */
function pastBook_() {
  try { return SpreadsheetApp.openById(pastSheetId_()); } catch (err) { return null; }
}

/* 그 스프레드시트에서 그 날짜의 배차 탭 이름 (없으면 '') */
function dateTabInBook_(book, iso) {
  if (!book) return '';
  var shs = book.getSheets(), i, d;
  for (i = 0; i < shs.length; i++) {
    if (sheetProtected_(shs[i].getName())) continue;
    d = dateFromTabName(shs[i].getName());
    if (d && d === iso) return shs[i].getName();
  }
  return '';
}

/* 보관 시트의 날짜 탭을 날짜순으로 정리(가볍게 — 옮긴 탭을 제자리에 둔다) */
function archiveOrder_(book, sh) {
  try {
    var d = dateFromTabName(sh.getName());
    if (!d) return;
    var shs = book.getSheets(), i, dd, pos = 0;
    for (i = 0; i < shs.length; i++) {
      dd = dateFromTabName(shs[i].getName());
      if (!dd) continue;
      if (dd < d) pos++;
    }
    if (typeof book.setActiveSheet === 'function') book.setActiveSheet(sh);
    if (typeof book.moveActiveSheet === 'function') book.moveActiveSheet(pos + 1);
  } catch (err) {}
}

/* 매일 새벽 트리거에 쓰는 이름 (인자를 받아도 강제 실행) */
function migratePastDateTabs(e) { return migratePastDateTabs_({ force: true, actor: '매일 자동' }); }

/* 매일 새벽 03:40 트리거 — 편집기에서 한 번 실행(또는 pushSetup)으로 걸어 둔다 */
function installPastArchiveTrigger() {
  var trs = ScriptApp.getProjectTriggers(), i, has = false;
  for (i = 0; i < trs.length; i++) if (trs[i].getHandlerFunction() === 'migratePastDateTabs') has = true;
  if (has) return { ok: true, existing: true };
  ScriptApp.newTrigger('migratePastDateTabs').timeBased().atHour(3).nearMinute(40).everyDays(1).create();
  return { ok: true, installed: true };
}

function migratePastDateTabs_(opts) {
  opts = opts || {};
  var today = kstToday();
  var keepFrom = isoShiftDays_(today, -(PAST_KEEP_DAYS - 1));
  var res = { ok: true, today: today, keepFrom: keepFrom, keepDays: PAST_KEEP_DAYS,
    moved: [], kept: [], skipped: [], failed: [], cached: false };
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (err) { cache = null; }
  if (!opts.force && cache) {
    try { if (cache.get(PAST_ARCHIVE_CACHE) === today) { res.cached = true; return res; } } catch (err2) {}
  }
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var arc = pastBook_();
  if (!arc) { res.ok = false; res.error = 'archive_unavailable'; return res; }
  var shs = ss.getSheets().slice(0), i;
  for (i = 0; i < shs.length; i++) {
    var sh = shs[i], nm = sh.getName();
    if (sheetProtected_(nm)) continue;
    var d = dateFromTabName(nm);
    if (!d) continue;
    if (d >= keepFrom) { res.kept.push(nm); continue; }
    var grid = null;
    try { grid = sh.getDataRange().getDisplayValues(); } catch (errG) { res.skipped.push([nm, 'read_failed']); continue; }
    if (!gridVehHeader(grid)) { res.skipped.push([nm, 'not_dispatch']); continue; }
    /* 1) 스냅샷을 먼저 남긴다 — 통계·검색이 탭 없이도 살아 있게 */
    try { statMaybeSave(nm, grid); } catch (errS) {}
    /* 2) 보관 시트로 복사 */
    var copy = null;
    try { copy = sh.copyTo(arc); } catch (errC) { res.failed.push([nm, 'copy_failed']); continue; }
    /* 3) 복사본 내용이 원본과 같은지 글자까지 확인 — 다르면 본 시트에서 지우지 않는다 */
    var cgrid = null;
    try { cgrid = copy.getDataRange().getDisplayValues(); } catch (errV) { cgrid = null; }
    if (!cgrid || JSON.stringify(cgrid) !== JSON.stringify(grid)) {
      try { arc.deleteSheet(copy); } catch (errD) {}
      res.failed.push([nm, 'verify_mismatch']);
      continue;
    }
    /* 4) 같은 날짜의 옛 보관 탭이 있으면 지우고(방금 복사본이 최신), 이름을 맞춘다 */
    try {
      var ash = arc.getSheets().slice(0), j, an;
      for (j = 0; j < ash.length; j++) {
        an = ash[j].getName();
        if (an === copy.getName()) continue;
        if (dateFromTabName(an) === d) { try { arc.deleteSheet(ash[j]); } catch (errAD) {} }
      }
      if (copy.getName() !== nm) { try { copy.setName(nm); } catch (errR) { /* 이름이 겹치면 복사본 이름 그대로 */ } }
      archiveOrder_(arc, copy);
    } catch (errK) { /* 이름·순서 정리는 실패해도 내용은 보관됐다 */ }
    /* 5) 확인된 원본 탭을 본 시트에서 지운다 */
    try {
      ss.deleteSheet(sh);
      res.moved.push(nm);
      try { appendLog(ss, normText(opts.actor) || '시스템', '지난 날짜 이관', nm,
        '지난스케줄(앱연동)로 이동 (배차 ' + gridRunCount_(grid) + '건)'); } catch (errL) {}
    } catch (errDel) { res.failed.push([nm, 'delete_failed']); }
  }
  if (res.moved.length) { try { readCacheBust_(); } catch (errB) {} }
  if (cache) { try { cache.put(PAST_ARCHIVE_CACHE, today, 21600); } catch (errP) {} }
  return res;
}

/* ═══════════ 지난달력 백업 (v48, 2026-12-22) — '지난달력 백업' 시트 ═══════════
   chris 님 지시: 지난 날짜 탭(일일 배차 · 지난 달의 월 달력)을 '지난달력 백업' 시트로 옮기고,
   지난 달력 데이터(연차 · 회사일정 · 예약 · 배차 · 전달사항)를 '백업요약' 탭에 날짜순으로 모은다.
   · 순서는 v39 이관과 같다 — 탭 통째 복사(copyTo) → 글자까지 같은지 확인 → 본 시트에서 삭제.
     조금이라도 다르면 본 시트에 그대로 둔다(유실 없음).
   · '백업요약' 탭: 날짜 · 요일 · 구분 · 내용/이름 · 세부내용 · 출처탭 · 백업일시.
     키(날짜|구분|내용|세부내용)로 중복을 막고 날짜 오름차순으로 정렬한다.
   · '탭목록' 탭: 복사한 탭의 이름 · 유형 · 기간 · 행수 · 열수 · 내용해시 · 원본삭제 · 백업일시.
   · 매일 04:10 reserveHidePastRows 트리거(reserveHidePastRows())와 pushTick 안전망(reserveHideSafety_)이
     하루 한 번 부른다(스크립트 캐시 pastcal.backup.at.v1). 편집기에서 syncPastCalendarBackup() 을
     실행하면 캐시를 무시하고 지금 바로 돌린다.
   · 지난 달 달력 탭은 tabNames/tabGrid 가 백업 시트에서 읽고, 지난 날짜 탭은 admin_past · admin_search ·
     ride_stats · longTailPrevTab_ · eungwangTueVeh_ · reserveNoteScan_ 이 pastBooks_() 로 함께 본다. */

var PAST_BACKUP_KIND_ORDER = { '연차': 1, '출장·교육': 2, '회사일정': 3, '기타': 4, '예약': 5, '배차': 6, '전달사항': 7, '장거리표': 8 };

function pastCalBackupId_() {
  try {
    var v = PropertiesService.getScriptProperties().getProperty(PAST_CAL_BACKUP_PROP);
    if (v) return v;
  } catch (err) {}
  return PAST_CAL_BACKUP_ID;
}

/* '지난달력 백업' 스프레드시트 — 못 열거나 다른 책이 열리면 null */
function pastCalBook_() {
  try {
    var id = pastCalBackupId_();
    if (!id) return null;
    var b = SpreadsheetApp.openById(id);
    if (!b) return null;
    if (typeof b.getId === 'function' && b.getId() !== id) return null;   /* 모의 시험 등에서 다른 책이 열리면 쓰지 않는다 */
    return b;
  } catch (err) { return null; }
}

/* 지난 날짜 탭을 보관하는 책들 — 지난스케줄(앱연동) + 지난달력 백업 */
function pastBooks_() {
  var out = [], a = null, b = null, dup = false;
  try { a = pastBook_(); } catch (errA) { a = null; }
  if (a) out.push(a);
  try { b = pastCalBook_(); } catch (errB) { b = null; }
  if (b) {
    try { dup = !!(a && typeof a.getId === 'function' && a.getId() === b.getId()); } catch (errC) { dup = false; }
    if (!dup) out.push(b);
  }
  return out;
}

/* 월 달력 탭 이름인가 — '12월달력' · '27년 01월' (사본은 뺀다) */
function calMonthTabName_(name) {
  var s = normText(name);
  if (!s || s.indexOf('사본') >= 0) return false;
  if (s.indexOf('달력') >= 0) return true;
  return /^\d{2,4}\s*년\s*\d{1,2}\s*월$/.test(s);
}

/* 백업 시트에 '공휴일' 탭을 본 시트와 같게 둔다 — 월 달력 탭의 날짜 수식(='공휴일' 조회)이 백업 시트에서도
   같은 값을 내도록(복사본의 표시값이 원본과 같은지 확인할 때 공휴일 이름이 빠지지 않게). v48 (2026-12-22) */
function pastBackupSyncHoliday_(ss, bk) {
  if (!ss || !bk) return false;
  var src = ss.getSheetByName(HOLIDAY_TAB), sgrid = null, dst, dgrid = null, same = false, copy = null;
  if (!src) return false;
  try { sgrid = src.getDataRange().getDisplayValues(); } catch (errG) { return false; }
  dst = bk.getSheetByName(HOLIDAY_TAB);
  if (dst) {
    try { dgrid = dst.getDataRange().getDisplayValues(); } catch (errD) { dgrid = null; }
    same = !!dgrid && JSON.stringify(dgrid) === JSON.stringify(sgrid);
  }
  if (same) return true;
  if (dst) { try { bk.deleteSheet(dst); } catch (errDel) { return false; } }
  try { copy = src.copyTo(bk); } catch (errC) { return false; }
  try {
    if (copy.getName() !== HOLIDAY_TAB) {
      var other = bk.getSheetByName(HOLIDAY_TAB);
      if (other && other !== copy) { try { bk.deleteSheet(other); } catch (errO) {} }
      copy.setName(HOLIDAY_TAB);
    }
  } catch (errN) {}
  try { SpreadsheetApp.flush(); } catch (errF) {}
  return true;
}

/* 월 달력 탭 그리드 → {y, m, ym} (달력 탭이 아니면 null) */
function pastCalMonthInfo_(grid, tabName) {
  var nm = normText(tabName), m = 0, y = 0, t, t2;
  if (!calMonthTabName_(nm)) return null;
  if (!grid || findCalHeader(grid) < 0) return null;
  t = titleYearMonth(grid);
  if (t && t.y && t.m) { y = t.y; m = t.m; }
  else {
    t2 = calYearMonthFromName_(nm);
    if (t2) { y = t2.y; m = t2.m; }
    else { m = monthFromTabName(nm); y = m ? calYearOf(grid, nm, m) : 0; }
  }
  if (!(y >= 2000 && y <= 2100 && m >= 1 && m <= 12)) return null;
  return { y: y, m: m, ym: y + '-' + isoPad2(m) };
}

function pastWeekdayKor_(iso) {
  var w = isoWeekday_(iso);
  return (w >= 0) ? '일월화수목금토'.charAt(w) : '';
}

/* 내용해시 — 같은 내용인지 표시만 하는 값(djb2) */
function pastCalHash_(s) {
  var str = String(s == null ? '' : s), h = 5381, i;
  for (i = 0; i < str.length; i++) h = ((h * 33) + str.charCodeAt(i)) & 0x7fffffff;
  return h.toString(16);
}

/* 달력 칸 글의 구분 */
function pastCalKindOf_(text) {
  var s = normKey(text), raw = normText(text);
  if (!raw) return '';
  if (/^[.,\/·_\-]+$/.test(s)) return '기타';
  if (s.indexOf('연차') >= 0 || s.indexOf('월차') >= 0 || s.indexOf('휴가') >= 0 || s.indexOf('공가') >= 0) return '연차';
  if (/(출장|교육|연수|워크숍|세미나)/.test(s)) return '출장·교육';
  return '회사일정';
}

/* 월 달력 탭 그리드 → 오늘 이전 날짜의 일정 줄들 */
function pastCalRowsFromCalGrid_(grid, tabName, today, now) {
  var info = pastCalMonthInfo_(grid, tabName);
  if (!info) return [];
  var ent = calDayEntries(grid), out = [], k, day, iso, list, i, txt, nm = normText(tabName);
  for (k in ent) {
    if (!ent.hasOwnProperty(k)) continue;
    day = parseInt(k, 10);
    if (!(day >= 1 && day <= 31)) continue;
    iso = isoOfDate(info.y, info.m, day);
    if (iso >= today) continue;
    list = ent[k] || [];
    for (i = 0; i < list.length; i++) {
      txt = normText(list[i]);
      if (!txt) continue;
      out.push([iso, pastWeekdayKor_(iso), pastCalKindOf_(txt), txt, '', nm, now]);
    }
  }
  return out;
}

/* 일일 날짜 탭 그리드 → 그 날짜의 배차 줄 · 전달사항 줄들 */
function pastCalRowsFromDayGrid_(grid, tabName, iso, today, now) {
  var out = [], nm = normText(tabName), wd = pastWeekdayKor_(iso), hv, i, r, c, no, cur, sub, a, b, d, detail, txt;
  var tRe = /^\d{1,2}\s*월\s*\d{1,2}\s*일\s*\(/;
  hv = gridVehHeader(grid);
  if (hv) {
    for (i = 0; i < hv.cols.length; i++) {
      c = hv.cols[i];
      no = normText((grid[hv.row] || [])[c]).replace(/\s+/g, '');
      if (!/^\d{4}$/.test(no)) continue;
      cur = no;
      for (r = hv.row + 1; r < grid.length; r++) {
        a = normText((grid[r] || [])[c]);
        b = normText((grid[r] || [])[c + 1]);
        d = normText((grid[r] || [])[c + 2]);
        sub = vehReplaceNo_(b);
        if (sub) { if (sub !== cur) cur = sub; continue; }    /* 대체 차량 표기 줄은 배차·전달사항이 아니다 */
        if (!a && !b && !d) continue;
        if (!b) {
          out.push([iso, wd, '전달사항', a || d, '차량 ' + cur, nm, now]);
          continue;
        }
        detail = '차량 ' + cur + ' · ' + [b, d].filter(function (x) { return !!x; }).join(' · ');
        out.push([iso, wd, '배차', a || '(이름 없음)', detail, nm, now]);
      }
    }
  }
  /* 전달사항 칸(O~R열) — 칸 맨 위 제목 줄은 빼고 줄바꿈은 공백으로 */
  var c0 = RESERVE_NOTE_COL0 - 1, cn = RESERVE_NOTE_COLS;
  for (r = 0; r < grid.length; r++) {
    for (c = c0; c < c0 + cn; c++) {
      txt = normText((grid[r] || [])[c]);
      if (!txt || txt === '📝 공지사항' || txt.length > 200) continue;
      if (tRe.test(txt)) continue;
      txt = txt.replace(/\s*\n\s*/g, ' ');
      var kind = (typeof LONGTAIL_CELL_RE !== 'undefined' && LONGTAIL_CELL_RE.test(txt)) ? '장거리표' : '전달사항';
      out.push([iso, wd, kind, txt, '', nm, now]);
    }
  }
  return out;
}

/* 예약현황 탭 → 오늘 이전 날짜의 예약 줄들 */
function pastCalRowsFromReserve_(sh, today, now) {
  var grid = null, out = [], r, row, iso, nmv, kind, detail, dt, frm, to;
  try { grid = sh.getDataRange().getDisplayValues(); } catch (errG) { return out; }
  for (r = 1; r < grid.length; r++) {
    row = grid[r] || [];
    dt = normText(row[0]);
    iso = adminDateIso_(dt) || (/^\d{4}-\d{2}-\d{2}$/.test(dt) ? dt : '');
    if (!iso || iso >= today) continue;
    nmv = normText(row[3]);
    if (!nmv) continue;
    kind = normText(row[1]);
    detail = [];
    if (kind) detail.push(kind);
    if (normText(row[2])) detail.push(normText(row[2]));
    frm = normText(row[4]); to = normText(row[5]);
    if (frm || to) detail.push(frm + (to ? ' → ' + to : ''));
    if (normText(row[6])) detail.push('차량 ' + normText(row[6]));
    if (normText(row[7])) detail.push(normText(row[7]));
    if (normText(row[8])) detail.push(normText(row[8]));
    out.push([iso, pastWeekdayKor_(iso), '예약', nmv, detail.join(' · '), RESERVE_TAB, now]);
  }
  return out;
}

/* 그 날짜의 날짜 탭을 본 시트 → 보관 책들 차례대로 찾는다 (없으면 null) */
function dateTabAnywhere_(iso) {
  var want = normText(iso), i, j, books, bs;
  if (!want) return null;
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets();
  for (i = 0; i < shs.length; i++) {
    if (sheetProtected_(shs[i].getName())) continue;
    if (dateFromTabName(shs[i].getName()) === want) return { sh: shs[i], name: shs[i].getName() };
  }
  books = pastBooks_();
  for (j = 0; j < books.length; j++) {
    try { bs = books[j].getSheets(); } catch (errBs) { continue; }
    for (i = 0; i < bs.length; i++) {
      if (sheetProtected_(bs[i].getName())) continue;
      if (dateFromTabName(bs[i].getName()) === want) return { sh: bs[i], name: bs[i].getName() };
    }
  }
  return null;
}

/* 백업 시트의 탭(백업요약 · 탭목록)을 준비한다 — 없으면 만들고 머리줄을 쓴다 */
function pastBackupEnsure_(bk, name, head) {
  var sh = bk.getSheetByName(name);
  if (!sh) {
    sh = bk.insertSheet(name);
  }
  try {
    if (sh.getLastRow() < 1) sh.getRange(1, 1, 1, head.length).setValues([head]);
  } catch (errL) {}
  try { sh.getRange(1, 1, 1, head.length).setFontWeight('bold'); } catch (errF) {}
  try { sh.setFrozenRows(1); } catch (errFr) {}
  try { sh.getRange(1, 1, Math.max(1, sh.getMaxRows()), head.length).setNumberFormat('@'); } catch (errN) {}
  return sh;
}

function pastBackupRows_(sh) {
  var last = 0, vals = null, out = [], i, row, j, has;
  try { last = sh.getLastRow(); } catch (errL) { last = 0; }
  if (last < 2) return out;
  try { vals = sh.getRange(2, 1, last - 1, PAST_BACKUP_HEAD.length).getDisplayValues(); } catch (errG) { vals = []; }
  for (i = 0; i < vals.length; i++) {
    row = vals[i] || [];
    has = false;
    for (j = 0; j < row.length; j++) if (normText(row[j])) { has = true; break; }
    if (!has) continue;
    out.push([normText(row[0]), normText(row[1]), normText(row[2]), String(row[3] == null ? '' : row[3]),
      String(row[4] == null ? '' : row[4]), normText(row[5]), normText(row[6])]);
  }
  return out;
}

function pastBackupKey_(r) {
  return normText(r[0]) + '|' + normKey(r[2]) + '|' + normKey(r[3]) + '|' + normKey(r[4]);
}

function pastBackupKindRank_(k) {
  var s = normText(k);
  return PAST_BACKUP_KIND_ORDER.hasOwnProperty(s) ? PAST_BACKUP_KIND_ORDER[s] : 99;
}

function pastBackupSort_(rows) {
  rows.sort(function (a, b) {
    if (a[0] !== b[0]) return a[0] < b[0] ? -1 : 1;
    var ra = pastBackupKindRank_(a[2]), rb = pastBackupKindRank_(b[2]);
    if (ra !== rb) return ra - rb;
    if (a[2] !== b[2]) return a[2] < b[2] ? -1 : 1;
    if (a[3] !== b[3]) return a[3] < b[3] ? -1 : 1;
    if (a[4] !== b[4]) return a[4] < b[4] ? -1 : 1;
    return 0;
  });
  return rows;
}

/* 탭목록 — 같은 탭 이름이 이미 있으면 그 줄을 고치고, 없으면 맨 아래에 붙인다 */
function pastBackupIndexSet_(idxSh, rec, now) {
  var last = 0, grid = [], row = 0, i;
  try { last = idxSh.getLastRow(); } catch (errL) { last = 0; }
  if (last < 1) {
    try { idxSh.getRange(1, 1, 1, PAST_BACKUP_INDEX_HEAD.length).setValues([PAST_BACKUP_INDEX_HEAD]); } catch (errH) {}
    last = 1;
  }
  if (last >= 2) { try { grid = idxSh.getRange(2, 1, last - 1, PAST_BACKUP_INDEX_HEAD.length).getDisplayValues(); } catch (errG) { grid = []; } }
  for (i = 0; i < grid.length; i++) if (normText((grid[i] || [])[0]) === rec.name) { row = i + 2; break; }
  var vals = [[rec.name, rec.type, rec.period, rec.rows, rec.cols, rec.hash, rec.deleted, now]];
  if (row) idxSh.getRange(row, 1, 1, PAST_BACKUP_INDEX_HEAD.length).setValues(vals);
  else idxSh.getRange(last + 1, 1, 1, PAST_BACKUP_INDEX_HEAD.length).setValues(vals);
}

/* 편집기에서 한 번 — 캐시를 무시하고 지금 바로 지난달력 백업을 돌린다 */
function syncPastCalendarBackup() {
  var r = syncPastCalendarBackup_({ force: true, actor: '관리자' });
  try { Logger.log(JSON.stringify(r)); } catch (errL) {}
  return r;
}

/* 하루 한 번(캐시) 자동 — 04:10 트리거(reserveHidePastRows)와 pushTick 안전망이 부른다 */
function syncPastCalendarBackupAuto(actor) {
  return syncPastCalendarBackup_({ actor: normText(actor) || '일일 자동' });
}

function syncPastCalendarBackup_(opts) {
  opts = opts || {};
  var today = kstToday(), now = stampNow(), curYm = today.slice(0, 7);
  var res = { ok: true, today: today, copied: [], already: [], deleted: [], kept: [], failed: [],
    summary: { added: 0, total: 0 }, tabs: [], cached: false, busy: false };
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (errC) { cache = null; }
  if (!opts.force && cache) {
    try { if (cache.get(PAST_BACKUP_CACHE) === today) { res.cached = true; return res; } } catch (errC2) { /* 진행 */ }
  }
  var lock = null;
  try { lock = LockService.getScriptLock(); } catch (errL) { lock = null; }
  if (lock) { try { if (!lock.tryLock(5000)) { res.busy = true; return res; } } catch (errL2) { lock = null; } }
  try {
    var bk = pastCalBook_();
    if (!bk) { res.ok = false; res.error = 'backup_unavailable'; return res; }
    var ss = SpreadsheetApp.openById(SHEET_ID);
    var sumSh = pastBackupEnsure_(bk, PAST_BACKUP_TAB, PAST_BACKUP_HEAD);
    var idxSh = pastBackupEnsure_(bk, PAST_BACKUP_INDEX_TAB, PAST_BACKUP_INDEX_HEAD);
    /* 월 달력 수식이 읽는 '공휴일' 탭을 백업 시트에도 같게 — 복사본 표시값이 원본과 같아야 검증을 통과한다 */
    try { pastBackupSyncHoliday_(ss, bk); } catch (errHol) {}
    var shs = ss.getSheets(), i, j, sh, nm, iso, grid, info, cgrid, pnm2, piso2, pgrid2, psh;

    var pastDays = [], pastCals = [], newRows = [];
    for (i = 0; i < shs.length; i++) {
      sh = shs[i]; nm = sh.getName();
      if (nm === RESERVE_TAB) {
        try { newRows = newRows.concat(pastCalRowsFromReserve_(sh, today, now)); } catch (errR0) {}
        continue;
      }
      if (calMonthTabName_(nm)) {
        cgrid = null;
        try { cgrid = sh.getDataRange().getDisplayValues(); } catch (errCG) { continue; }
        info = pastCalMonthInfo_(cgrid, nm);
        if (!info) continue;
        try { newRows = newRows.concat(pastCalRowsFromCalGrid_(cgrid, nm, today, now)); } catch (errR2) {}
        if (info.ym < curYm) pastCals.push({ sh: sh, name: nm, iso: '', period: info.ym, grid: cgrid });
        continue;
      }
      if (sheetProtected_(nm)) continue;
      iso = dateFromTabName(nm);
      if (!iso) continue;
      if (iso >= today) { res.kept.push(nm); continue; }
      grid = null;
      try { grid = sh.getDataRange().getDisplayValues(); } catch (errG) { res.failed.push([nm, 'read_failed']); continue; }
      if (!gridVehHeader(grid)) { res.kept.push(nm); continue; }     /* 배차 탭이 아니면 건드리지 않는다 */
      pastDays.push({ sh: sh, name: nm, iso: iso, grid: grid });
      try { newRows = newRows.concat(pastCalRowsFromDayGrid_(grid, nm, iso, today, now)); } catch (errR1) {}
    }
    /* 지난스케줄(앱연동)에 남은 지난 날짜 탭도 요약에 보탠다(있으면) — 중복은 키로 거른다 */
    try {
      var pb = pastBook_();
      if (pb) {
        var pid = '', bid = '';
        try { pid = pb.getId ? pb.getId() : ''; } catch (errPi) {}
        try { bid = bk.getId ? bk.getId() : ''; } catch (errBi) {}
        if (pid !== bid) {
          psh = pb.getSheets();
          for (i = 0; i < psh.length; i++) {
            pnm2 = psh[i].getName();
            if (sheetProtected_(pnm2)) continue;
            piso2 = dateFromTabName(pnm2);
            if (!piso2 || piso2 >= today) continue;
            pgrid2 = null;
            try { pgrid2 = psh[i].getDataRange().getDisplayValues(); } catch (errPG) { pgrid2 = null; }
            if (!pgrid2 || !gridVehHeader(pgrid2)) continue;
            try { newRows = newRows.concat(pastCalRowsFromDayGrid_(pgrid2, pnm2, piso2, today, now)); } catch (errPR) {}
          }
        }
      }
    } catch (errPB) {}

    var items = pastDays.concat(pastCals);
    for (i = 0; i < items.length; i++) {
      var it = items[i], nm2 = it.name, copy = null, reused = false, existing = null, eg = null;
      existing = bk.getSheetByName(nm2);
      if (existing) {
        try { eg = existing.getDataRange().getDisplayValues(); } catch (errEG) { eg = null; }
        if (eg && JSON.stringify(eg) === JSON.stringify(it.grid)) { copy = existing; reused = true; }
        else { try { bk.deleteSheet(existing); } catch (errED) { res.failed.push([nm2, 'backup_old_delete_failed']); continue; } }
      }
      if (!copy) {
        try { copy = it.sh.copyTo(bk); } catch (errC) { res.failed.push([nm2, 'copy_failed']); continue; }
        try {
          if (copy.getName() !== nm2) {
            var other = bk.getSheetByName(nm2);
            if (other && other !== copy) { try { bk.deleteSheet(other); } catch (errOD) {} }
            copy.setName(nm2);
          }
        } catch (errN) { /* 이름이 겹치면 복사본 이름 그대로 */ }
      }
      var cgrid2 = null;
      try { cgrid2 = copy.getDataRange().getDisplayValues(); } catch (errV) { cgrid2 = null; }
      if (!cgrid2 || JSON.stringify(cgrid2) !== JSON.stringify(it.grid)) {
        if (!reused) { try { bk.deleteSheet(copy); } catch (errDV) {} }
        res.failed.push([nm2, 'verify_mismatch']);
        continue;
      }
      try { if (typeof copy.showSheet === 'function' && typeof copy.isSheetHidden === 'function' && copy.isSheetHidden()) copy.showSheet(); } catch (errShowB) {}
      if (reused) res.already.push(nm2); else res.copied.push(nm2);
      var deleted = false;
      try {
        if (it.iso) { try { statMaybeSave(nm2, it.grid); } catch (errS) {} }   /* 스냅샷을 먼저 남긴다 — 통계·검색이 탭 없이도 살아 있게 */
        ss.deleteSheet(it.sh);
        deleted = true; res.deleted.push(nm2);
      } catch (errDel) { res.failed.push([nm2, 'delete_failed']); }
      var maxc = 0;
      for (j = 0; j < it.grid.length; j++) if ((it.grid[j] || []).length > maxc) maxc = (it.grid[j] || []).length;
      var rec = { name: nm2, type: it.iso ? '일일배차' : '월달력', period: it.iso || it.period,
        rows: it.grid.length, cols: maxc, hash: pastCalHash_(JSON.stringify(it.grid)), deleted: deleted ? '삭제' : '유지' };
      try { pastBackupIndexSet_(idxSh, rec, now); } catch (errI) { res.failed.push([nm2, 'index_write_failed']); }
      res.tabs.push({ tab: nm2, type: rec.type, period: rec.period, rows: rec.rows, cols: rec.cols, hash: rec.hash, deleted: deleted });
    }

    /* 요약 — 키(날짜|구분|내용|세부내용)로 중복을 막고 날짜순으로 */
    var existingRows = pastBackupRows_(sumSh);
    var seen = {}, out2 = existingRows.slice(0), added = 0, k, kv;
    for (i = 0; i < existingRows.length; i++) { k = pastBackupKey_(existingRows[i]); if (k) seen[k] = 1; }
    for (i = 0; i < newRows.length; i++) {
      kv = pastBackupKey_(newRows[i]);
      if (!kv || kv.replace(/\|/g, '') === '') continue;
      if (seen[kv]) continue;
      seen[kv] = 1; out2.push(newRows[i]); added++;
    }
    if (added) {
      pastBackupSort_(out2);
      try { sumSh.getRange(2, 1, out2.length, PAST_BACKUP_HEAD.length).setValues(out2); } catch (errW) { res.failed.push([PAST_BACKUP_TAB, 'summary_write_failed']); }
    }
    res.summary.added = added;
    res.summary.total = out2.length;

    if (res.deleted.length) { try { readCacheBust_(); } catch (errBust) {} }
    if (res.copied.length || res.deleted.length || added) {
      try { SpreadsheetApp.flush(); } catch (errFl) {}
      try {
        appendLog(ss, normText(opts.actor) || '일일 자동', '지난달력 백업', '지난달력 백업',
          '탭 ' + (res.copied.length + res.deleted.length) + '개 백업' +
          (res.deleted.length ? '·삭제 ' + res.deleted.join(', ') : '') +
          ' · 요약 ' + added + '건 추가(' + out2.length + '건)');
      } catch (errLog) {}
    }
    if (cache) { try { cache.put(PAST_BACKUP_CACHE, today, 21600); } catch (errP) {} }
    return res;
  } catch (err) {
    res.ok = false; res.error = String(err);
    return res;
  } finally {
    if (lock) { try { lock.releaseLock(); } catch (errR) {} }
  }
}

/* ═══════════ 관리자 날짜 시트 관리 (생성·삭제) ═══════════ */

/* '2026-12-16' · '12-16' · '12/16' · '12.16' → 'YYYY-MM-DD' (연도가 없으면 오늘에서 가장 가까운 해) */
function adminDateIso_(v) {
  var s = normText(v);
  var m = /^(\d{4})\s*[-\/.년]\s*(\d{1,2})\s*[-\/.월]\s*(\d{1,2})\s*일?$/.exec(s);
  var y, mo, dd, probe;
  if (m) {
    y = parseInt(m[1], 10); mo = parseInt(m[2], 10); dd = parseInt(m[3], 10);
  } else {
    m = /^(\d{1,2})\s*[-\/.월]\s*(\d{1,2})\s*일?$/.exec(s);
    if (!m) return '';
    mo = parseInt(m[1], 10); dd = parseInt(m[2], 10);
    y = inferYearNear(mo, dd);
  }
  if (!(y >= 2000 && y <= 2100 && mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31)) return '';
  probe = new Date(Date.UTC(y, mo - 1, dd));
  if (probe.getUTCMonth() !== mo - 1 || probe.getUTCDate() !== dd) return '';
  return isoOfDate(y, mo, dd);
}

function adminTabNameFor_(iso) {
  var p = String(iso).split('-');
  return p[1] + '/' + p[2];        /* '12/16' — 기존 12/10 과 같은 모양 */
}

/* 그 날짜의 배차 탭 이름(있으면) */
function dateTabOf_(ss, iso) {
  var shs = ss.getSheets(), i, d;
  for (i = 0; i < shs.length; i++) {
    if (sheetProtected_(shs[i].getName())) continue;
    d = dateFromTabName(shs[i].getName());
    if (d && d === iso) return shs[i].getName();
  }
  return '';
}

/* 새 탭을 끼울 자리 — 날짜 탭을 날짜순으로 늘어놓고 그 자리에 */
function dispatchInsertIndex_(ss, iso) {
  var shs = ss.getSheets(), i, d, best = -1, last = -1;
  for (i = 0; i < shs.length; i++) {
    if (sheetProtected_(shs[i].getName())) continue;
    d = dateFromTabName(shs[i].getName());
    if (!d) continue;
    last = i;
    if (d < iso) best = i;
  }
  if (best >= 0) return best + 1;
  return last >= 0 ? last : 0;
}

/* 새 배차 탭의 뼈대 — 기존 배차 탭과 같은 모양(차량 3칸 · 2행 병합 블록 13개 · 비고 열) */
var DISP_SPEC = { wA: 24, wName: 108, wTime: 46, wRoute: 130, wRoute2: 36, wGap: 16, wMemo: 92 };

function buildDispatchSheet_(sh, iso, vehs) {
  var p = String(iso).split('-'), y = parseInt(p[0], 10), mo = parseInt(p[1], 10), dd = parseInt(p[2], 10);
  var dow = new Date(Date.UTC(y, mo - 1, dd)).getUTCDay();
  var cols = [2, 6, 10], i;
  var rowH = 22, title = mo + '월  ' + dd + '일  (' + ['일', '월', '화', '수', '목', '금', '토'][dow] + ')';
  /* 열 너비 — 12-14 와 같은 느낌 */
  sh.setColumnWidth(1, DISP_SPEC.wA);
  for (i = 0; i < 3; i++) {
    sh.setColumnWidth(cols[i], DISP_SPEC.wName);
    sh.setColumnWidth(cols[i] + 1, DISP_SPEC.wTime);
    sh.setColumnWidth(cols[i] + 2, DISP_SPEC.wRoute);
    sh.setColumnWidth(cols[i] + 3, DISP_SPEC.wRoute2);
  }
  sh.setColumnWidth(14, DISP_SPEC.wGap);
  for (i = 15; i <= 18; i++) sh.setColumnWidth(i, i === 18 ? DISP_SPEC.wMemo * 2 : DISP_SPEC.wMemo);
  /* 머리 — 차량 번호(3 3 2 9 처럼 띄어 쓴 기존 표기)와 날짜 */
  for (i = 0; i < 3 && i < vehs.length; i++) {
    var sp = String(vehs[i]).split('').join(' ');
    sh.getRange(3, cols[i], 1, 4).merge().setValue(sp);
  }
  sh.getRange(3, 15, 1, 4).merge().setValue(title);
  sh.getRange(3, 15, 1, 4).setFontWeight('bold').setFontSize(13).setHorizontalAlignment('center');
  for (i = 1; i <= 2; i++) sh.setRowHeight(i, 4);
  sh.setRowHeight(3, 26);
  /* 배차 13칸(2행씩 병합) */
  var memoTxt = '';
  for (i = 0; i < 13; i++) {
    var r = 4 + i * 2;
    sh.setRowHeight(r, rowH);
    sh.setRowHeight(r + 1, rowH);
    for (var j = 0; j < 3 && j < vehs.length; j++) {
      var c = cols[j];
      sh.getRange(r, c, 2, 1).merge();
      sh.getRange(r, c + 1, 2, 1).merge();
      sh.getRange(r, c + 2, 2, 2).merge();
    }
    sh.getRange(r, 15, 1, 4).merge();
  }
  sh.getRange(4, 1, 26, 18).setFontFamily('Malgun Gothic').setVerticalAlignment('middle');
  for (i = 0; i < 3 && i < vehs.length; i++) sh.getRange(3, cols[i], 1, 4).setHorizontalAlignment('center');
  sh.setFrozenRows(3);
  return { ok: true, rows: 29, cols: 18, title: title, memoTxt: memoTxt };
}

/* 배차 값만 지우기 — 머리·서식·병합은 그대로 두고 이름·시간·구간 네 칸만 비운다 */
function clearDispatchValues_(sh, hdr) {
  var maxRow = 60, i;
  try { maxRow = Math.max(sh.getLastRow(), hdr + 2); } catch (err) { maxRow = hdr + 2; }
  var height = maxRow - hdr;
  if (height < 1) return 0;
  var cleared = 0;
  for (i = 0; i < 3; i++) {
    try {
      sh.getRange(hdr + 1, 2 + i * 4, height, 4).clearContent();
      cleared++;
    } catch (err2) { /* 병합 칸은 못 지울 수 있다 — 다음 칸 */ }
  }
  return cleared;
}

/* 그 날짜 탭을 새로 만든다 — 최근 날짜 탭을 복사해 값만 지우고 제목을 바꾼다(서식 그대로).
   복사할 탭이 없으면 표준 뼈대를 만든다. */
function sheetAdd(b) {
  var iso = adminDateIso_(b && (b.date || b.iso));
  if (!iso) return { ok: false, error: 'date' };
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var have = dateTabOf_(ss, iso);
  if (have) return { ok: true, op: 'sheet_add', exists: true, tab: have, date: iso };
  var vehs = vehicleNumbers();
  /* 복사 원본: 관리자가 고른 탭(있으면) → 그 날짜보다 앞선 가장 최근 날짜 탭 */
  var src = null, want = normText(b && b.copy), shs = ss.getSheets(), i, d, bestD = '';
  if (want) src = findSheet(ss, want);
  if (!src) {
    for (i = 0; i < shs.length; i++) {
      if (sheetProtected_(shs[i].getName())) continue;
      d = dateFromTabName(shs[i].getName());
      if (!d || d >= iso) continue;
      if (d > bestD) { bestD = d; src = shs[i]; }
    }
  }
  if (!src) {
    /* v48 — 본 시트에 지난 날짜 탭이 없으면 보관 책(지난스케줄·지난달력 백업)의 가장 최근 지난 탭을 본뜬다 */
    var booksS = pastBooks_(), bi, bsh, bj, bnm, bd;
    for (bi = 0; bi < booksS.length; bi++) {
      try { bsh = booksS[bi].getSheets(); } catch (errBS) { continue; }
      for (bj = 0; bj < bsh.length; bj++) {
        bnm = bsh[bj].getName();
        if (sheetProtected_(bnm)) continue;
        bd = dateFromTabName(bnm);
        if (!bd || bd >= iso) continue;
        if (bd > bestD) { bestD = bd; src = bsh[bj]; }
      }
    }
  }
  var name = adminTabNameFor_(iso);
  if (ss.getSheetByName(name)) name = name + ' (' + iso + ')';
  var idx = dispatchInsertIndex_(ss, iso), ns, cleared = 0, doneTitle = false;
  if (src) {
    try {
      ns = src.copyTo(ss);
      ns.setName(name);
      try { ss.setActiveSheet(ns); ss.moveActiveSheet(idx + 1); } catch (errM) { /* 자리 못 옮겨도 만든다 */ }
      var grid = ns.getDataRange().getDisplayValues(), hv = gridVehHeader(grid);
      if (hv) cleared = clearDispatchValues_(ns, hv.row + 1);
      /* 제목('12월 14일 (월)')을 새 날짜로 — 첫 8행에서 찾는다 */
      var p = String(iso).split('-'), y = parseInt(p[0], 10), mo = parseInt(p[1], 10), dd = parseInt(p[2], 10);
      var dow = new Date(Date.UTC(y, mo - 1, dd)).getUTCDay();
      var title = mo + '월  ' + dd + '일  (' + '일월화수목금토'.charAt(dow) + ')';
      var r2, c2, v2, tRe = /(\d{1,2})\s*월\s*(\d{1,2})\s*일/;
      for (r2 = 0; r2 < Math.min(8, grid.length) && !doneTitle; r2++) {
        for (c2 = 0; c2 < (grid[r2] || []).length; c2++) {
          v2 = normText(grid[r2][c2]);
          if (tRe.test(v2) && v2.indexOf('현황') < 0) {
            writeCell(ns, r2 + 1, c2 + 1, title);
            doneTitle = true;
            break;
          }
        }
      }
      SpreadsheetApp.flush();
      appendLog(ss, normText(b.actor), '시트 추가', name, src.getName() + ' 복사 · ' + iso);
      try { longTailSync_(iso, { actor: normText(b.actor) || '시스템' }); } catch (errT) { /* 표가 낡아도 새 탭은 그대로 */ }
      return { ok: true, op: 'sheet_add', created: true, tab: name, date: iso, source: src.getName(),
        cleared: cleared, hidden: false };
    } catch (err) {
      if (ns) { try { ss.deleteSheet(ns); } catch (err2) { /* 그대로 */ } }
      return { ok: false, error: 'copy_failed: ' + String(err) };
    }
  }
  try {
    ns = ss.insertSheet(name, idx);
    var built = buildDispatchSheet_(ns, iso, vehs);
    SpreadsheetApp.flush();
    appendLog(ss, normText(b.actor), '시트 추가', name, '표준 뼈대 · ' + iso);
    try { longTailSync_(iso, { actor: normText(b.actor) || '시스템' }); } catch (errT2) { /* 표가 낡아도 새 탭은 그대로 */ }
    return { ok: true, op: 'sheet_add', created: true, tab: name, date: iso, template: true, built: built };
  } catch (err3) {
    if (ns) { try { ss.deleteSheet(ns); } catch (err4) { /* 그대로 */ } }
    return { ok: false, error: 'create_failed: ' + String(err3) };
  }
}

/* ═══════════ O~R열 파란 글씨 — 최근 관외 장거리 3건 (M.D-차량번호) ═══════════
   2026-12-16 지시: 날짜 탭 O~R열의 `12.10-3329 / 12.14-3439 / 12.16-5988` 같은 칸은
   **최근 실제로 관외 장거리를 다녀온 날짜-차량번호 3건**을 적는 자리다(은광 통학 제외).
   지금까지는 사람이 손으로 고쳐 왔다 — 새 탭을 만들면 앞 탭 값이 그대로 복사되어 낡은 채로 남았다.
   · 새 날짜 시트를 만들 때(sheetAdd) 그 탭을, 하루 한 번(longTailDaily_) **내일 탭**을 고친다.
   · 전날(가장 최근) 배차 탭의 차량별 운행에서 출발·도착에 관외 지명이 있고 `은광` 이 없는 줄이 있으면
     `M.D-차량번호` 를 더하고, 오래된 것부터 지워 **항상 최근 LONGTAIL_KEEP(3)건**만 남긴다.
   · 칸은 내용으로 찾는다(`12.10-3329` 모양만으로 된 칸) — 줄 번호는 탭마다 달라진다(예: 12-16 은 16행, 12/17 은 16행).
   · 값만 쓴다(writeCell) — 파란 글씨 서식은 그대로 남는다. */

var LONGTAIL_KEEP = 3;
var LONGTAIL_CACHE = 'longtail.daily.v1';
var LONGTAIL_LOOKBACK = 8;                       /* 전날 탭이 없으면 이만큼까지 거슬러 본다 */
/* `12.10-3329 / 12.14-3439` 처럼 M.D-차량번호 토큰만으로 된 칸 */
var LONGTAIL_CELL_RE = /^\s*\d{1,2}\s*[.\/]\s*\d{1,2}\s*-\s*\d{4}(\s*[\/,\u00b7]\s*\d{1,2}\s*[.\/]\s*\d{1,2}\s*-\s*\d{4})*\s*$/;
var LONGTAIL_TOKEN_RE = /^(\d{1,2})\s*[.\/]\s*(\d{1,2})\s*-\s*(\d{4})$/;

/* '12.4-3439/12.10-3329 / 12.14-3439' → [{md:'12.4', no:'3439'}, …] */
function longTailParse_(text) {
  var s = normText(text), bits = s.split(/[\/,\u00b7]+/), out = [], i, m;
  for (i = 0; i < bits.length; i++) {
    m = LONGTAIL_TOKEN_RE.exec(normText(bits[i]).replace(/\s+/g, ''));
    if (!m) continue;
    out.push({ md: parseInt(m[1], 10) + '.' + parseInt(m[2], 10), no: m[3] });
  }
  return out;
}

function longTailText_(list) {
  var out = [], i;
  for (i = 0; i < list.length; i++) out.push(list[i].md + '-' + list[i].no);
  return out.join(' / ');
}

/* 'M.D' 를 기준 날짜(refIso)에서 가장 가까운 해의 날짜로 — 연도 넘김 정렬용 */
function longTailIsoOf_(md, refIso) {
  var m = /^(\d{1,2})\.(\d{1,2})$/.exec(normText(md));
  if (!m) return '';
  var mo = parseInt(m[1], 10), dd = parseInt(m[2], 10);
  if (!(mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31)) return '';
  var rp = String(refIso || '').split('-');
  var ry = parseInt(rp[0], 10), rm = parseInt(rp[1], 10), rd = parseInt(rp[2], 10);
  if (!ry) { ry = parseInt(kstToday().slice(0, 4), 10); rm = 1; rd = 1; }
  var base = Date.UTC(ry, rm - 1, rd), best = null, i, ys = [ry - 1, ry, ry + 1], probe, dist;
  for (i = 0; i < ys.length; i++) {
    probe = new Date(Date.UTC(ys[i], mo - 1, dd));
    if (probe.getUTCMonth() !== mo - 1 || probe.getUTCDate() !== dd) continue;
    dist = Math.abs(probe.getTime() - base);
    if (best === null || dist < best[0]) best = [dist, probe];
  }
  if (!best) return '';
  var t = best[1];
  return t.getUTCFullYear() + '-' + isoPad2(t.getUTCMonth() + 1) + '-' + isoPad2(t.getUTCDate());
}

/* 그 탭에서 파란 장거리 칸을 찾는다 — O~R열 안에서 토큰만으로 된 칸 */
function longTailCell_(sh) {
  var grid;
  try { grid = sh.getDataRange().getDisplayValues(); } catch (err) { return null; }
  var r, c, v;
  for (r = 0; r < grid.length; r++) {
    for (c = RESERVE_NOTE_COL0 - 1; c < RESERVE_NOTE_COL0 - 1 + RESERVE_NOTE_COLS && c < (grid[r] || []).length; c++) {
      v = normText(grid[r][c]);
      if (!v || v.length > 40) continue;
      if (LONGTAIL_CELL_RE.test(v)) return { row: r + 1, col: c + 1, text: v };
    }
  }
  return null;
}

/* 그 날짜 탭의 차량별 운행에서 관외 장거리를 다녀온 차량 번호들 (은광 통학 제외) */
function longTailTripsOf_(sh) {
  var grid, out = [], seen = {}, hv, i, c, no, cur, sub, r, row, time, route;
  try { grid = sh.getDataRange().getDisplayValues(); } catch (err) { return out; }
  hv = gridVehHeader(grid);
  if (!hv) return out;
  for (i = 0; i < hv.cols.length; i++) {
    c = hv.cols[i];
    no = normText(grid[hv.row][c]).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(no)) continue;
    cur = no;
    for (r = hv.row + 1; r < grid.length; r++) {
      row = grid[r] || [];
      sub = vehReplaceNo_(row[c + 1]);
      if (sub) { if (sub !== cur) cur = sub; continue; }      /* 대체 차량 표기 — 이 줄부터 대체 차량 것 */
      if (seen[cur]) continue;
      if (isCancelText(row[c + 1]) || isCancelText(row[c + 2])) continue;    /* 취소된 줄(시간 칸·목적지 칸)은 장거리 운행이 아니다 */
      time = normTime(row[c + 1]);
      route = normText(row[c + 2]);
      if (!time || !route) continue;             /* 시간 없는 줄은 전달사항 메모다 */
      if (!longPlaceHit_(route)) continue;       /* 관내 운행 */
      if (/은광/.test(route)) continue;          /* 은광 통학은 장거리로 치지 않는다 */
      seen[cur] = 1;
      out.push(cur);
      break;
    }
  }
  return out;
}

/* 그 날짜보다 앞선 가장 최근 날짜 탭 (너무 오래된 탭은 보지 않는다) */
function longTailPrevTab_(ss, iso) {
  var r = longTailPrevInBook_(ss, iso);
  if (r) return r;
  /* 본 시트에 없으면 지난스케줄(앱연동)·지난달력 백업 보관 시트도 본다 (v39 · v48) */
  var books = pastBooks_(), i;
  for (i = 0; i < books.length; i++) {
    r = longTailPrevInBook_(books[i], iso);
    if (r) return r;
  }
  return null;
}
function longTailPrevInBook_(ss, iso) {
  var shs = ss.getSheets(), i, d, best = null, bestD = '';
  for (i = 0; i < shs.length; i++) {
    if (sheetProtected_(shs[i].getName())) continue;
    d = dateFromTabName(shs[i].getName());
    if (!d || d >= iso) continue;
    if (best === null || d > bestD) { bestD = d; best = shs[i]; }
  }
  if (!best || bestD < isoShiftDays_(iso, -LONGTAIL_LOOKBACK)) return null;
  return { sh: best, date: bestD };
}

/* 그 날짜 탭의 파란 장거리 칸을 최신 3건으로 맞춘다 — 값만 쓰므로 파란 글씨는 그대로 */
function longTailSync_(iso, opts) {
  opts = opts || {};
  iso = adminDateIso_(iso) || normText(iso);
  if (!iso) return { ok: false, error: 'date' };
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var tabName = dateTabOf_(ss, iso);
  if (!tabName) return { ok: true, date: iso, skipped: 'no_tab' };
  var sh = ss.getSheetByName(tabName);
  var cell = longTailCell_(sh);
  if (!cell) return { ok: true, date: iso, tab: tabName, skipped: 'no_cell' };
  var list = longTailParse_(cell.text), prev = longTailPrevTab_(ss, iso);
  if (!prev) return { ok: true, date: iso, tab: tabName, skipped: 'no_prev_tab', before: longTailText_(list) };
  var md = parseInt(prev.date.slice(5, 7), 10) + '.' + parseInt(prev.date.slice(8, 10), 10);
  var vehs = longTailTripsOf_(prev.sh), adds = [], i, j, token, have;
  for (i = 0; i < vehs.length; i++) {
    token = { md: md, no: vehs[i] };
    have = false;
    for (j = 0; j < list.length; j++) if (list[j].md === token.md && list[j].no === token.no) have = true;
    if (!have) adds.push(token);
  }
  if (!adds.length) return { ok: true, date: iso, tab: tabName, changed: false, prev: prev.date, before: longTailText_(list), after: longTailText_(list) };
  var all = list.concat(adds), out = [];
  /* 월.일 순으로 — M.D 는 해가 없으니 그 날짜(iso)에 가장 가까운 해로 보아 줄을 세운다 */
  var keyed = [], k, tmp;
  for (i = 0; i < all.length; i++) keyed.push({ k: longTailIsoOf_(all[i].md, iso), t: all[i] });
  keyed.sort(function (a, b) { return a.k < b.k ? -1 : (a.k > b.k ? 1 : 0); });
  for (i = 0; i < keyed.length; i++) out.push(keyed[i].t);
  while (out.length > LONGTAIL_KEEP) out.shift();
  var text = longTailText_(out);
  if (text === longTailText_(list)) return { ok: true, date: iso, tab: tabName, changed: false, before: text, after: text };
  try { writeCell(sh, cell.row, cell.col, text); SpreadsheetApp.flush(); }
  catch (err) { return { ok: false, error: 'write_failed: ' + String(err), date: iso, tab: tabName }; }
  try {
    appendLog(ss, normText(opts.actor) || '시스템', '장거리 3건 갱신', tabName,
      longTailText_(list) + ' → ' + text + ' (' + prev.date + ' 운행)');
  } catch (err2) { /* 기록 때문에 실패하지 않게 */ }
  return { ok: true, date: iso, tab: tabName, changed: true, prev: prev.date, before: longTailText_(list), after: text, added: longTailText_(adds) };
}

/* 하루 한 번 — 내일 날짜 탭의 파란 장거리 칸을 맞춘다(앱이 열릴 때·1분 택에서 불린다) */
function longTailDaily_(opts) {
  opts = opts || {};
  var today = kstToday(), cache = null;
  try { cache = CacheService.getScriptCache(); } catch (err) { cache = null; }
  if (!opts.force && cache) {
    try { if (cache.get(LONGTAIL_CACHE) === today) return { ok: true, cached: true, date: today }; } catch (err2) { /* 그냥 진행 */ }
  }
  var r;
  try { r = longTailSync_(isoShiftDays_(today, 1), { actor: opts.actor || '일일 자동' }); }
  catch (err3) { return { ok: false, error: String(err3) }; }
  if (cache) { try { cache.put(LONGTAIL_CACHE, today, 21600); } catch (err4) { /* 무시 */ } }
  return r;
}

/* 날짜 탭 삭제 — 이름을 그대로 확인(confirm)해야 지운다. 지우기 전에 스냅샷을 남긴다. */
function sheetDel(b) {
  var nm = normText(b && b.tab);
  if (!nm) return { ok: false, error: 'tab' };
  if (sheetProtected_(nm) || !dateFromTabName(nm)) return { ok: false, error: 'protected' };
  if (normText(b && b.confirm) !== nm) return { ok: false, error: 'confirm' };
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, nm);
  if (!sh) return { ok: false, error: 'tab not found: ' + nm };
  var snaps = false;
  try {
    var grid = sh.getDataRange().getDisplayValues();
    if (gridVehHeader(grid)) { statMaybeSave(nm, grid); snaps = true; }
  } catch (err) { /* 스냅샷 없이도 지운다(관리자가 확인한 삭제) */ }
  try {
    ss.deleteSheet(sh);
  } catch (err2) { return { ok: false, error: 'delete_failed: ' + String(err2) }; }
  appendLog(ss, normText(b.actor), '시트 삭제', nm, '스냅샷 ' + (snaps ? '저장' : '없음') + ' · 관리자 삭제');
  return { ok: true, op: 'sheet_del', deleted: nm, snapshot: snaps };
}

/* 빈 달력 탭 정리 — 관리자만. 날짜 숫자·수식 말고 적힌 일정이 하나도 없을 때만 지운다.
   (테스트로 만든 달을 되돌리거나, 잘못 만든 빈 달을 정리할 때 쓴다.) */
function calDelTab(b) {
  var nm = normText(b && b.tab);
  if (!nm) return { ok: false, error: 'tab' };
  if (normText(b && b.confirm) !== nm) return { ok: false, error: 'confirm' };
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, nm);
  if (!sh) return { ok: false, error: 'tab not found: ' + nm };
  var ym = calTabYearMonth_(sh);
  if (!ym) return { ok: false, error: 'not_calendar' };
  var grid = sh.getDataRange().getDisplayValues(), hdr = findCalHeader(grid), i, j, v, used = 0, nums, isDateRow;
  if (hdr < 0) return { ok: false, error: 'not_calendar' };
  for (i = hdr + 1; i < grid.length; i++) {
    nums = 0;
    var dc0 = calDayCol0_(grid, hdr); if (dc0 < 0) dc0 = 1;
    for (j = dc0; j < dc0 + 7; j++) {
      v = normText(grid[i][j]);
      if (/^\d{1,2}(\s.*)?$/.test(v) || v.charAt(0) === '=') nums++;   /* 날짜 숫자 또는 아직 계산 전인 수식 */
    }
    isDateRow = nums >= 3;
    if (isDateRow) continue;                     /* 날짜 숫자 줄은 일정이 아니다 */
    for (j = 1; j < grid[i].length; j++) {
      v = normText(grid[i][j]);
      if (!v || v.charAt(0) === '=') continue;   /* 빈칸·수식은 일정이 아니다 */
      used++;
      break;
    }
  }
  if (used > 0) return { ok: false, error: 'not_empty', used: used };
  try { ss.deleteSheet(sh); } catch (err) { return { ok: false, error: 'delete_failed: ' + String(err) }; }
  appendLog(ss, normText(b.actor), '달력 시트 삭제', nm, ym.y + '년 ' + ym.m + '월 (빈 달력)');
  return { ok: true, op: 'cal_del', deleted: nm, year: ym.y, month: ym.m };
}

/* 관리자 [날짜 시트] 화면 자료 — 탭마다 숨김·날짜·배차 수 */
function adminSheets() {
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets(), out = [], i;
  var today = kstToday();
  for (i = 0; i < shs.length; i++) {
    var sh = shs[i], nm = sh.getName(), hid = false, d = dateFromTabName(nm), disp = false, runs = 0;
    try { hid = (typeof sh.isSheetHidden === 'function') ? !!sh.isSheetHidden() : false; } catch (err) { hid = false; }
    var prot = sheetProtected_(nm);
    if (d && !prot) {
      try {
        var g = sh.getDataRange().getDisplayValues();
        if (gridVehHeader(g)) { disp = true; var s = statSnapFromGrid(nm, g); runs = s ? s.n : 0; }
      } catch (err2) { disp = false; }
    }
    out.push({ name: nm, hidden: hid, date: d, dispatch: disp, runs: runs, protected: prot, past: !!(d && d < today) });
  }
  return { ok: true, today: today, sheets: out, vehicles: vehiclesLoad() };
}

/* ═══════════ 과거 전체 배차 검색 (admin_search) — 관리자만 ═══════════
   모든 날짜 스냅샷(stats.snap.v1.*)과 지금 열려 있는 날짜 탭을 이름·구간(목적지)으로 찾는다.
   13:05 김금숙 복지관 - 해남 평동 처럼 [날짜, 차량, 시간, 이름, 구간, 출처] 를 최신순으로 돌려준다. */
function adminSearch(q, opt) {
  var query = normText(q);
  if (!query) return { ok: false, error: 'query_empty' };
  var key = normKey(query), low = query.toLowerCase();
  var max = parseInt(opt && opt.limit, 10) || 200;
  if (max < 1) max = 1;
  if (max > 500) max = 500;
  var rows = [], seen = {}, i, k, r, runs, nm, rt, d, src;
  var dates = statIndexLoad().dates.slice().reverse();   /* 최신 날짜부터 */
  for (i = 0; i < dates.length; i++) {
    d = dates[i];
    var snap = statSnapLoad(d);
    if (!snap || !snap.v) continue;
    for (k in snap.v) {
      if (!snap.v.hasOwnProperty(k)) continue;
      runs = snap.v[k] || [];
      for (r = 0; r < runs.length; r++) {
        nm = normText(runs[r] && runs[r][1]);
        rt = normText(runs[r] && runs[r][2]);
        if (searchHit_(key, low, nm, rt, k)) {
          pushSearchRow(rows, seen, d, k, normTime(runs[r][0]), nm, rt, 'snap');
        }
      }
    }
  }
  /* 지금 열려 있는 날짜 탭 — 스냅샷보다 최신일 수 있다 */
  var names = tabNames();
  for (i = 0; i < names.length; i++) {
    var tn = names[i];
    if (sheetProtected_(tn)) continue;
    d = dateFromTabName(tn);
    if (!d) continue;
    var grid = null;
    try { grid = tabGrid(tn); } catch (err) { grid = null; }
    if (!grid) continue;
    var s2 = statSnapFromGrid(tn, grid);
    if (!s2 || !s2.v) continue;
    for (k in s2.v) {
      if (!s2.v.hasOwnProperty(k)) continue;
      runs = s2.v[k] || [];
      for (r = 0; r < runs.length; r++) {
        nm = normText(runs[r] && runs[r][1]);
        rt = normText(runs[r] && runs[r][2]);
        if (searchHit_(key, low, nm, rt, k)) {
          pushSearchRow(rows, seen, d, k, normTime(runs[r][0]), nm, rt, 'live');
        }
      }
    }
  }
  /* 지난스케줄(앱연동)·지난달력 백업 보관 시트 — 스냅샷이 없는 날짜 탭만 직접 읽어 찾는다 (v39 · v48) */
  var arcBooksS = [], snapSeen = {}, iS;
  try { arcBooksS = pastBooks_(); } catch (errArcS) { arcBooksS = []; }
  for (iS = 0; iS < dates.length; iS++) snapSeen[dates[iS]] = 1;
  for (var abS = 0; abS < arcBooksS.length; abS++) {
    var ashS = null;
    try { ashS = arcBooksS[abS].getSheets(); } catch (errAB) { ashS = null; }
    if (!ashS) continue;
    var anmS, adS;
    for (iS = 0; iS < ashS.length; iS++) {
      anmS = ashS[iS].getName();
      if (sheetProtected_(anmS)) continue;
      adS = dateFromTabName(anmS);
      if (!adS || snapSeen[adS]) continue;
      var agridS = null;
      try { agridS = ashS[iS].getDataRange().getDisplayValues(); } catch (errAGS) { agridS = null; }
      if (!agridS) continue;
      var s3 = statSnapFromGrid(anmS, agridS);
      if (!s3 || !s3.v) continue;
      for (var k3 in s3.v) {
        if (!s3.v.hasOwnProperty(k3)) continue;
        runs = s3.v[k3] || [];
        for (r = 0; r < runs.length; r++) {
          nm = normText(runs[r] && runs[r][1]);
          rt = normText(runs[r] && runs[r][2]);
          if (searchHit_(key, low, nm, rt, k3)) {
            pushSearchRow(rows, seen, adS, k3, normTime(runs[r][0]), nm, rt, 'archive');
          }
        }
      }
    }
  }
  rows.sort(function (a, b) {
    if (a[0] !== b[0]) return a[0] < b[0] ? 1 : -1;          /* 날짜 최신순 */
    var ta = normTime(a[2]), tb = normTime(b[2]);
    if (ta !== tb) return ta < tb ? -1 : 1;                    /* 같은 날은 시간순 */
    return a[4] < b[4] ? -1 : (a[4] > b[4] ? 1 : 0);
  });
  var total = rows.length;
  if (rows.length > max) rows = rows.slice(0, max);
  return { ok: true, q: query, total: total, shown: rows.length, items: rows, dates: dates.length };
}

/* 검색 한 줄이 맞는가 — 이용자 이름 · 목적지(구간) · 차량 번호 셋 다 본다 */
function searchHit_(key, low, name, route, veh) {
  if (key && normKey(name).indexOf(key) >= 0) return true;
  if (key && veh && String(veh).indexOf(key) >= 0) return true;
  if (low && String(route).toLowerCase().indexOf(low) >= 0) return true;
  return false;
}

function pushSearchRow(rows, seen, d, veh, time, name, route, src) {
  var k = d + '|' + veh + '|' + time + '|' + normKey(name);
  if (seen[k]) return;
  seen[k] = 1;
  rows.push([d, veh, time, name, route, src]);
}

/* ═══════════ 지난 날짜 스케줄표 (admin_past) — 관리자만 ═══════════
   · date 없음 : 오늘 이전 날짜 목록 — 배차 시트의 날짜 탭(**숨김 탭 포함**) + 저장된 스냅샷(stats.snap.v1.*)
   · date 있음 : 그 날짜 배차표를 화면 그대로 CSV 로. 숨긴 탭도 읽는다. 탭이 지워졌으면 스냅샷으로 표를 되살린다.
   관리자 토큰이 아니면 doGet 이 forbidden, 토큰이 없거나 틀리면 unauthorized.
   일반 직책은 이 경로 자체가 막히므로 숨긴 지난 날짜를 볼 수 없다(지금과 같다). */
function adminPast(p) {
  var iso = normText(p && p.date);
  if (!iso) return adminPastList_();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return { ok: false, error: 'date_invalid' };
  return adminPastDay_(iso);
}

function adminPastList_() {
  var today = kstToday();
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets();
  var idx = statIndexLoad(), out = {}, list = [], i, d, k;
  for (i = 0; i < shs.length; i++) {
    var sh = shs[i], nm = sh.getName();
    if (sheetProtected_(nm)) continue;                      /* 달력·명부·사본·예약현황은 배차 날짜 탭이 아니다 */
    d = dateFromTabName(nm);
    if (!d || d >= today) continue;                         /* 오늘·앞으로는 지난 날짜가 아니다 */
    var hid = false;
    try { hid = (typeof sh.isSheetHidden === 'function') ? !!sh.isSheetHidden() : false; } catch (errH) { hid = false; }
    var snap = statSnapLoad(d), runs = 0;
    if (snap && snap.v) runs = parseInt(snap.n, 10) || 0;
    else {
      /* 스냅샷이 아직 없는 탭만 표를 읽어 건수를 센다(목록을 열 때마다 모든 탭을 읽지 않는다) */
      try { runs = gridRunCount_(sh.getDataRange().getDisplayValues()); } catch (errG) { runs = 0; }
    }
    out[d] = { d: d, tab: nm, hidden: hid, runs: runs, source: 'tab' };
  }
  /* 지난스케줄(앱연동)·지난달력 백업 보관 시트의 지난 날짜 탭도 함께 목록에 올린다 (v39 · v48) */
  var arcBooksL = [];
  try { arcBooksL = pastBooks_(); } catch (errArcL) { arcBooksL = []; }
  for (var abL = 0; abL < arcBooksL.length; abL++) {
    var ashL = null;
    try { ashL = arcBooksL[abL].getSheets(); } catch (errABL) { ashL = null; }
    if (!ashL) continue;
    var anmL, adL, ahidL, asnapL, arunsL;
    for (i = 0; i < ashL.length; i++) {
      anmL = ashL[i].getName();
      if (sheetProtected_(anmL)) continue;
      adL = dateFromTabName(anmL);
      if (!adL || adL >= today || out[adL]) continue;
      ahidL = false;
      try { ahidL = (typeof ashL[i].isSheetHidden === 'function') ? !!ashL[i].isSheetHidden() : false; } catch (errAH) { ahidL = false; }
      asnapL = statSnapLoad(adL);
      if (asnapL && asnapL.v) arunsL = parseInt(asnapL.n, 10) || 0;
      else { try { arunsL = gridRunCount_(ashL[i].getDataRange().getDisplayValues()); } catch (errAG) { arunsL = 0; } }
      out[adL] = { d: adL, tab: anmL, hidden: ahidL, runs: arunsL, source: 'archive' };
    }
  }
  for (i = 0; i < idx.dates.length; i++) {
    d = idx.dates[i];
    if (!d || d >= today || out[d]) continue;
    var s2 = statSnapLoad(d);
    out[d] = { d: d, tab: (s2 && s2.tab) ? String(s2.tab) : '', hidden: false,
      runs: s2 ? (parseInt(s2.n, 10) || 0) : 0, source: 'snap' };   /* 탭이 지워지고 스냅샷만 남은 날 */
  }
  for (k in out) if (out.hasOwnProperty(k)) list.push(out[k]);
  list.sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0); });   /* 최신 날짜부터 */
  return { ok: true, today: today, count: list.length, dates: list };
}

function adminPastDay_(iso) {
  var today = kstToday();
  var ss = SpreadsheetApp.openById(SHEET_ID), tab = dateTabOf_(ss, iso), grid = null, hidden = false, src = '';
  if (tab) {
    var sh = findSheet(ss, tab);
    try { hidden = !!(sh && typeof sh.isSheetHidden === 'function' && sh.isSheetHidden()); } catch (errH) { hidden = false; }
    try { grid = tabGrid(tab); } catch (errR) { grid = null; }
    src = 'tab';
  }
  /* 본 시트에 없으면 지난스케줄(앱연동)·지난달력 백업 보관 시트에서 찾는다 (v39 · v48) */
  if (!grid || !grid.length) {
    var arcBooksD = [];
    try { arcBooksD = pastBooks_(); } catch (errArcD) { arcBooksD = []; }
    for (var abD = 0; abD < arcBooksD.length && (!grid || !grid.length); abD++) {
      var arcDay = arcBooksD[abD];
      if (!arcDay) continue;
      var atab = dateTabInBook_(arcDay, iso);
      if (!atab) continue;
      var ashD = arcDay.getSheetByName(atab);
      if (!ashD) continue;
      try { hidden = !!(typeof ashD.isSheetHidden === 'function' && ashD.isSheetHidden()); } catch (errAH2) { hidden = false; }
      try {
        var argD = ashD.getDataRange();
        grid = (argD.getNumRows() < 1) ? [] : argD.getDisplayValues();
      } catch (errAR) { grid = null; }
      if (grid && grid.length) { tab = atab; src = 'archive'; }
    }
  }
  var snap = null;
  if (!grid || !grid.length) {
    snap = statSnapLoad(iso);
    grid = snapGrid_(iso, snap);
    if (grid && grid.length) src = 'snap';
    else src = '';
    if (!tab && snap && snap.tab) tab = String(snap.tab);
  }
  if (!grid || !grid.length) return { ok: true, date: iso, found: false, today: today };
  var out = { ok: true, date: iso, found: true, tab: tab || '', hidden: hidden, past: iso < today,
    source: src, csv: csvFromGrid(grid), runs: gridRunCount_(grid) };
  if (src === 'snap') out.rows = snapRows_(snap);           /* 클라이언트 CSV 해석이 비면 이 줄들로 그린다 */
  return out;
}

/* 스냅샷({차량:[[시각,이름,구간],…]}) → 배차표와 같은 모양의 그리드(제목줄 + 차량 머리줄 + 이름·시각·구간 칸) */
function snapGrid_(iso, snap) {
  if (!snap || !snap.v) return null;
  var nos = [], k, i, j, runs, maxN = 0;
  for (k in snap.v) if (snap.v.hasOwnProperty(k)) nos.push(String(k));
  if (!nos.length) return null;
  nos.sort();
  var y = parseInt(iso.slice(0, 4), 10), mo = parseInt(iso.slice(5, 7), 10), dd = parseInt(iso.slice(8, 10), 10);
  var wd = '일월화수목금토'.charAt(new Date(Date.UTC(y, mo - 1, dd)).getUTCDay());
  var width = 1 + nos.length * 4 + 4, grid = [], row, c;
  row = [];
  for (c = 0; c < width; c++) row.push('');
  row[0] = mo + '월 ' + dd + '일 (' + wd + ')';         /* 제목 — 화면 머리와 같은 모양 */
  grid.push(row);
  row = [];
  for (c = 0; c < width; c++) row.push('');
  for (i = 0; i < nos.length; i++) row[1 + i * 4] = nos[i];   /* 차량 머리줄(이름·시각·구간 세 칸 간격) */
  grid.push(row);
  for (i = 0; i < nos.length; i++) {
    runs = snap.v[nos[i]] || [];
    if (runs.length > maxN) maxN = runs.length;
  }
  for (j = 0; j < maxN; j++) {
    row = [];
    for (c = 0; c < width; c++) row.push('');
    for (i = 0; i < nos.length; i++) {
      runs = snap.v[nos[i]] || [];
      if (j >= runs.length) continue;
      row[1 + i * 4] = String(runs[j][1] == null ? '' : runs[j][1]);        /* 이름 */
      row[2 + i * 4] = String(runs[j][0] == null ? '' : runs[j][0]);        /* 시각 */
      row[3 + i * 4] = String(runs[j][2] == null ? '' : runs[j][2]);        /* 구간 */
    }
    grid.push(row);
  }
  return grid;
}

/* 스냅샷 → [{v:'3329', r:[[시각,이름,구간],…]}, …] (차량 번호순) */
function snapRows_(snap) {
  var out = [], nos = [], k, i, runs;
  if (!snap || !snap.v) return out;
  for (k in snap.v) if (snap.v.hasOwnProperty(k)) nos.push(String(k));
  nos.sort();
  for (i = 0; i < nos.length; i++) {
    runs = snap.v[nos[i]] || [];
    out.push({ v: nos[i], r: runs });
  }
  return out;
}

/* 관리자 전용 추가 op — 계정 관리(adminAccount) 밖의 관리자 기능 */
function adminExtra(b) {
  var op = normText(b && b.op);
  if (op === 'restore_trash') return restoreTrash(b);
  if (op === 'sheet_add') return sheetAdd(b);
  if (op === 'sheet_del') return sheetDel(b);
  if (op === 'hide_past') return hidePastDateTabs_(true);
  if (op === 'trash_clear') return trashClear(b);
  if (op === 'cal_del') return calDelTab(b);
  if (op === 'vehicles_add' || op === 'vehicles_update' || op === 'vehicles_del' ||
      op === 'vehicles_driver') return vehicleAdmin(b);
  if (op === 'reserve_reseed') return reserveReseed(b);
  if (op === 'past_archive') return migratePastDateTabs_({ force: true, actor: normText(b && b.actor) || '관리자' });
  if (op === 'far_remind_set') return farRemindAdminSet_(b);
  return { ok: false, error: 'op' };
}

/* ═══════════ 달력(연차·행사) 쓰기 ═══════════
   달력 탭 모양 (12월달력 · 27년 01월 · 11월달력 모두 같다)
     행 5  : 비고 | 일 월 화 수 목 금 토 | 📝 공지사항 …
     행 6  : 1 2 3 4 5            ← 날짜 숫자 (열 B~H = 일~토)
     행 7~11: 그 날짜 칸 (5줄)     ← 일정·연차를 한 줄씩 적는 곳
     행 12 : 6 7 8 9 10 11 12     ← 다음 주
   → 날짜 숫자가 있는 행과 다음 날짜 행 사이가 그 날의 칸이다. */

/* ═══════════ 달력 탭 모양 — 요일 줄을 찾아 열 위치를 스스로 잡는다 ═══════════
   지금(2026-12-14 정비 후) 달력 탭 모양 — 모든 달력 탭이 같다.
     행 2  : 제목 (A~G 병합)          =$B$3&"년 "&$D$3&"월 일정 및 예약 현황표"
     행 3  : 연도 | 2026 | 월 | 12
     행 5  : 일 월 화 수 목 금 토      ← 요일 머리말 (A~G)
     행 6  : 1 2 3 4 5 …            ← 날짜 숫자 (A~G = 일~토)
     행 7~12: 그 날짜 칸 (3칸 × 2행 병합)
     행 13 : 다음 주 날짜
   → 날짜 숫자가 있는 행과 다음 날짜 행 사이가 그 날의 칸이다.
   · 비고 열이 있던 옛 시트(요일 B~H)와 비고를 없앤 지금 시트(요일 A~G)를 모두 읽도록
     요일 머리말 줄에서 '일'이 있는 열을 찾아 그 열부터 7칸을 일~토로 본다(열 위치 고정 없음). */

var CAL_WD = ['일', '월', '화', '수', '목', '금', '토'];

function findCalHeader(grid) {
  var r;
  for (r = 0; r < Math.min(14, grid.length); r++) {
    if (calDayCol0_(grid, r) >= 0) return r;
  }
  return -1;
}

/* 그 줄에서 '일~토' 일곱 칸이 나란히 있는 첫 열(0-based). 없으면 -1 */
function calDayCol0_(grid, row) {
  var rowv = grid[row] || [], c, i, v, ok, lim = Math.max(rowv.length, 8);
  for (c = 0; c + 6 < lim; c++) {
    ok = true;
    for (i = 0; i < 7; i++) {
      v = normText(rowv[c + i]);
      if (v !== CAL_WD[i]) { ok = false; break; }
    }
    if (ok) return c;
  }
  return -1;
}

/* 날짜 숫자 행들: 숫자가 1부터 이어지는 행만 주(週)로 본다(칸 안의 '3' 같은 값을 날짜로 오해하지 않게) */
function calWeeks(grid, hdr) {
  var col0 = calDayCol0_(grid, hdr);
  if (col0 < 0) col0 = 1;                       /* 옛 시트(비고 + B~H) 기본값 */
  var weeks = [], nxt = 1, r, c, m, nums, i, has, mx, d;
  for (r = hdr + 1; r < grid.length; r++) {
    nums = [];
    for (c = col0; c < col0 + 7; c++) {
      m = /^(\d{1,2})(?:\s+(.*))?$/.exec(normText((grid[r] || [])[c]));
      if (!m) continue;
      d = parseInt(m[1], 10);
      if (d < 1 || d > 31) continue;
      nums.push({ row: r, col: c, day: d });
    }
    if (!nums.length) continue;
    has = false; mx = 0;
    for (i = 0; i < nums.length; i++) { if (nums[i].day === nxt) has = true; if (nums[i].day > mx) mx = nums[i].day; }
    if (has) { weeks.push({ row: r, nums: nums }); nxt = mx + 1; }
  }
  return weeks;
}

/* 그 날짜 칸: 날짜 숫자 바로 아래 행부터 다음 주 날짜 행 앞까지 (0-based) */
function findCalDay(grid, hdr, day) {
  var weeks = calWeeks(grid, hdr), i, j, w, start, end;
  for (i = 0; i < weeks.length; i++) {
    for (j = 0; j < weeks[i].nums.length; j++) {
      if (weeks[i].nums[j].day !== day) continue;
      w = weeks[i];
      start = w.row + 1;
      /* 마지막 주는 아래에 아무 글도 없어 그리드가 짧게 끝난다 — 그 달 마지막 날 칸도
         3칸(6행)을 다 쓸 수 있게 주 높이만큼은 열어 둔다. */
      end = (i + 1 < weeks.length) ? weeks[i + 1].row - 1 : Math.max(grid.length - 1, w.row + 6);
      return { row: w.nums[j].row, col: w.nums[j].col, start: start, end: end };
    }
  }
  return null;
}

/* 이 열의 [r1..r2] 에서 병합에 가려진 칸(왼쪽 위가 아닌 칸)을 표시 */
function coveredIn(sh, r1, r2, col1) {
  var blocked = {}, mr = [], i, m, r, c;
  try { mr = sh.getRange(r1, col1, Math.max(1, r2 - r1 + 1), 1).getMergedRanges() || []; } catch (err) { mr = []; }
  for (i = 0; i < mr.length; i++) {
    m = mr[i];
    if (m.getNumRows() <= 1 && m.getNumColumns() <= 1) continue;
    for (r = m.getRow(); r < m.getRow() + m.getNumRows(); r++) {
      for (c = m.getColumn(); c < m.getColumn() + m.getNumColumns(); c++) {
        if (r !== m.getRow() || c !== m.getColumn()) blocked[r + ',' + c] = true;
      }
    }
  }
  return blocked;
}

/* 읽기 안전장치 — 마지막 주는 화면값 그리드보다 아래까지 열어 두므로, 그리드 밖 행은 '빈 칸'으로 본다.
   (예전에는 grid[r-1][col] 이 그리드 밖을 읽어 TypeError: cannot read property '1' of undefined 가 났다) */
function calCellAt_(grid, r, c) {
  var row = grid[r - 1];
  if (!row) return '';
  var v = row[c];
  return (v == null) ? '' : v;
}

function applyCalendar(b) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, b.tab);
  var madeTab = '', made = false;
  if (!sh) {
    /* 아직 달력 탭이 없는 달(예: 2027년 7월)에 일정을 넣으면 오류 대신
       표준 규격 달력 탭(ensureCalendarSheet)을 먼저 만들고 그 칸에 바로 저장한다. */
    var ym = calYearMonthFromName_(b && b.tab);
    var yy = parseInt(b && b.year, 10), mm = parseInt(b && b.month, 10);
    if (!(yy >= 2000 && yy <= 2100) || !(mm >= 1 && mm <= 12)) {
      if (ym) { yy = ym.y; mm = ym.m; }
    }
    if (!(yy >= 2000 && yy <= 2100) || !(mm >= 1 && mm <= 12)) {
      return { ok: false, error: 'tab not found: ' + b.tab + ' (연도·월을 알 수 없음)' };
    }
    var ens = ensureCalendarSheet(yy, mm);
    if (!ens || ens.ok === false) return { ok: false, error: 'calendar create failed: ' + ((ens && ens.error) || '') };
    madeTab = ens.tab; made = true;
    b.tab = ens.tab;
    sh = findSheet(ss, ens.tab);
    if (!sh) return { ok: false, error: 'tab not found: ' + ens.tab };
  }
  var day = parseInt(b.day, 10);
  if (!(day >= 1 && day <= 31)) return { ok: false, error: 'day' };
  var text = normText(b.text);
  if (b.op !== 'del' && !text) return { ok: false, error: 'text empty' };
  /* = + - @ 로 시작하면 시트가 수식으로 읽어 #NAME? 가 된다 — 그대로 넣을 수 없다고 알린다 */
  if (b.op !== 'del' && /^[=+\-@]/.test(text)) {
    return { ok: false, error: '시트 칸에 그대로 넣을 수 없는 글자로 시작합니다(= + - @) · 그 글자를 빼고 적어 주세요' };
  }

  var grid = sh.getDataRange().getDisplayValues();
  var hdr = findCalHeader(grid);
  var loc = (hdr >= 0) ? findCalDay(grid, hdr, day) : null;
  if (!loc && made) {
    /* 방금 만든 탭은 날짜 칸 수식이 아직 계산 전이라 '20' 대신 수식 글자로 보일 수 있다.
       그때는 주차 계산(calWeeksFromYM_)으로 그 날의 자리를 잡는다. */
    try { SpreadsheetApp.flush(); } catch (errF) { /* 아래 계산으로 */ }
    grid = sh.getDataRange().getDisplayValues();
    hdr = findCalHeader(grid);
    if (hdr < 0) hdr = 4;                        /* 표준 달력의 요일 머리말(5행, 1-based 5) */
    var fDow = new Date(Date.UTC(yy, mm - 1, 1)).getUTCDay();
    var fDays = new Date(Date.UTC(yy, mm, 0)).getUTCDate();
    var fw = calWeeksFromYM_(grid, hdr, fDow, fDays, 6), fi, fj;
    for (fi = 0; fi < fw.length && !loc; fi++) {
      for (fj = 0; fj < fw[fi].nums.length; fj++) {
        if (fw[fi].nums[fj].day !== day) continue;
        loc = { row: fw[fi].nums[fj].row, col: fw[fi].nums[fj].col, start: fw[fi].row + 1,
          end: (fi + 1 < fw.length) ? fw[fi + 1].row - 1 : Math.max(grid.length - 1, fw[fi].row + 5) };
        break;
      }
    }
  }
  if (hdr < 0) return { ok: false, error: 'calendar header not found (일~토 없음)' };
  if (!loc) return { ok: false, error: 'calendar day not found: ' + day + '일' };
  if (loc.start > loc.end) return { ok: false, error: 'calendar day has no room: ' + day + '일' };

  var col1 = loc.col + 1, r1 = loc.start + 1, r2 = loc.end + 1;
  var covered = coveredIn(sh, r1, r2, col1);
  var match = normText(b.matchText || '');
  var where = normText(b.tab) + ' · ' + (b.month ? (parseInt(b.month, 10) + '/') : '') + day + '일';
  var actor = normText(b.actor);
  var found = -1, r, cur;

  /* 작성자 잠금 — 앱에서 적은 일정은 적은 직책(또는 관리자)만 고치고 지운다.
     시트에 원래 있던(작성자 기록이 없는) 일정은 예전처럼 누구나 고칠 수 있다. */
  var writer = roleOfToken(b.auth) || actor;
  var tokenLow = normText(b.auth).toLowerCase();
  var isSvc = !roleOfToken(b.auth) && serviceTokens().indexOf(tokenLow) >= 0;
  var isAdm = adminOk(b.auth, b.ver) || isSvc;
  var owners = calOwnersLoad();
  var monthN = parseInt(b.month, 10);
  if (!(monthN >= 1 && monthN <= 12)) { var _ym = titleYearMonth(grid); monthN = _ym ? _ym.m : 0; }
  var keyFor = function (t) { return calOwnerKey(grid, b.tab, monthN, day, t); };
  var isoForMeta = String(keyFor('') || '').split('|')[0];   /* 그 날짜의 YYYY-MM-DD — 등록·수정 일시 키 */

  if (match) {
    for (r = r1; r <= r2; r++) {
      cur = normText(calCellAt_(grid, r, loc.col));
      if (cur && cur === match) { found = r; break; }
    }
    if (found < 0) {
      for (r = r1; r <= r2; r++) {
        cur = normText(calCellAt_(grid, r, loc.col));
        if (cur && normKey(cur) === normKey(match)) { found = r; break; }
      }
    }
  }

  if (b.op === 'del') {
    if (found < 0) return { ok: true, op: 'del', tab: b.tab, created: made, note: 'entry not found (already gone)' };
    var old = normText(calCellAt_(grid, found, loc.col));
    var og = owners[keyFor(match)] || owners[keyFor(old)] || '';
    if (og && !isAdm && writer !== og) return { ok: false, error: 'not_owner', owner: og };
    writeCell(sh, found, col1, '');
    SpreadsheetApp.flush();
    delete owners[keyFor(match)];
    delete owners[keyFor(old)];
    calOwnersSave(owners);
    calMetaDel_(isoForMeta, match); calMetaDel_(isoForMeta, old);
    var dl = appendLog(ss, actor, '일정 삭제', where, old);
    return { ok: true, op: 'del', tab: b.tab, created: made, row: found, logged: dl };
  }

  if (b.op === 'edit') {
    if (found < 0) return { ok: false, error: 'entry not found (edit)' };
    var was = normText(calCellAt_(grid, found, loc.col));
    var eg = owners[keyFor(match)] || owners[keyFor(was)] || '';
    if (eg && !isAdm && writer !== eg) return { ok: false, error: 'not_owner', owner: eg };
    writeCell(sh, found, col1, text);
    SpreadsheetApp.flush();
    delete owners[keyFor(match)];
    delete owners[keyFor(was)];
    owners[keyFor(text)] = eg || writer;
    calOwnersSave(owners);
    /* 최초 등록 일시(at·by)는 그대로 두고 수정 일시(mat·mby)만 새로 적는다.
       예전부터 있던 일정(기록 없음)은 최초 등록 일시를 지어내지 않는다(at 없음). */
    var prevMeta = calMetaGet_(isoForMeta, match) || calMetaGet_(isoForMeta, was) || null;
    var modAt = stampMinute_(), modBy = writer || actor;
    calMetaDel_(isoForMeta, match); calMetaDel_(isoForMeta, was);
    calMetaPut_(isoForMeta, text, calMetaRec_({ at: prevMeta && prevMeta.at, by: prevMeta && prevMeta.by,
      mat: modAt, mby: modBy }));
    var el = appendLog(ss, actor, '일정 수정', where, was + ' → ' + text);
    return { ok: true, op: 'edit', tab: b.tab, created: made, row: found, logged: el,
      regAt: (prevMeta && prevMeta.at) || '', regBy: (prevMeta && prevMeta.by) || '', modAt: modAt, modBy: modBy };
  }

  /* add: 같은 내용이 그 날짜 칸에 이미 있으면 한 번 더 넣지 않는다 */
  for (r = r1; r <= r2; r++) {
    if (normText(calCellAt_(grid, r, loc.col)) === text) {
      return { ok: true, op: 'add', tab: b.tab, created: made, row: r, note: 'already exists' };
    }
  }
  for (r = r1; r <= r2; r++) {
    if (covered[r + ',' + col1]) continue;             /* 병합에 가려진 칸은 건너뛴다 */
    if (normText(calCellAt_(grid, r, loc.col))) continue;
    writeCell(sh, r, col1, text);
    SpreadsheetApp.flush();
    owners[keyFor(text)] = writer;
    calOwnersSave(owners);
    var addAt = stampMinute_(), addBy = writer || actor;
    calMetaPut_(isoForMeta, text, calMetaRec_({ at: addAt, by: addBy }));
    var al = appendLog(ss, actor, '일정 추가', where, text);
    return { ok: true, op: 'add', tab: b.tab, created: made, row: r, logged: al, regAt: addAt, regBy: addBy };
  }
  return { ok: false, error: 'calendar cell full: ' + day + '일 (' + (r2 - r1 + 1) + '줄 모두 찼음)' };
}

/* ═══════════ 긴급 한 줄 공지 (notice.v1) ═══════════
   관리자가 계정 화면에서 등록·수정·삭제한다(빈 글자 = 삭제). 모든 직원 앱은 5초마다 부르는
   presence 응답에 함께 실려 오는 이 값으로 헤더 아래 배너를 그린다. 시트는 건드리지 않는다. */
function clipText(v, n) {
  var s = normText(v);
  return s.length > n ? s.slice(0, n) : s;
}

function noticeLoad() {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(NOTICE_PROP);
    if (!raw) return { text: '', updatedAt: '', by: '' };
    var o = JSON.parse(raw);
    return { text: clipText(o && o.text, NOTICE_MAX * 2),
      updatedAt: normText(o && o.updatedAt), by: normText(o && o.by) };
  } catch (err) { return { text: '', updatedAt: '', by: '' }; }
}

function noticeSave(text, by) {
  var props = PropertiesService.getScriptProperties();
  var t = clipText(text, NOTICE_MAX);
  if (!t) { props.deleteProperty(NOTICE_PROP); return { text: '', updatedAt: '', by: '' }; }
  var o = { text: t, updatedAt: stampNow(), by: normText(by) };
  props.setProperty(NOTICE_PROP, JSON.stringify(o));
  return o;
}

/* ═══════════ 차량별 전달사항 메모 (vehicle.notes.v1) ═══════════
   {"3329":{text,by,updatedAt}, …}. 읽기는 직원 누구나(?action=vnotes),
   쓰기는 읽기 전용 계정만 막는다(doPost 에서 먼저 거른다). */

function vnoteLoad() {
  var out = {}, i, k, vehs = vehicleNumbers();
  for (i = 0; i < vehs.length; i++) out[vehs[i]] = { text: '', by: '', updatedAt: '' };
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(VNOTE_PROP);
    if (!raw) return out;
    var o = JSON.parse(raw), kk;
    for (kk in o) {
      if (!o.hasOwnProperty(kk)) continue;
      if (!/^\d{4}$/.test(kk)) continue;
      out[kk] = { text: clipText(o[kk] && o[kk].text, VNOTE_MAX * 2),
        by: normText(o[kk] && o[kk].by), updatedAt: normText(o[kk] && o[kk].updatedAt) };
    }
  } catch (err) { /* 빈 메모로 시작 */ }
  return out;
}

/* ═══════════ 차량 목록 (vehicles.v1) — 관리자 화면에서 번호·색·추가·삭제 ═══════════
   {"v":1,"list":[{"no":"3329","color":1}, …],"updatedAt":"…"}
   · 처음(속성이 없을 때)는 예전 고정 목록 3329(파랑)·5988(주황)·3439(초록) 그대로다(하위 호환).
   · 색은 앱의 차량 점 색 번호(1 파랑 · 2 주황 · 3 초록 · 4 보라)와 같다.
   · 이 목록을 앱 로그인·배차 탭·통계·TV 관제가 함께 본다. */
var VEH_DEFAULT = [{ no: '3329', color: 1, driver: '박대리' }, { no: '5988', color: 2, driver: '김팀장' },
  { no: '3439', color: 3, driver: '김주임' }];

function vehNo_(v) {
  var s = normText(v).replace(/\s+/g, '');
  return /^\d{4}$/.test(s) ? s : '';
}

/* 차량 담당(전담 직원) — 3329 박대리 · 5988 김팀장 · 3439 김주임 이 기본. 차량 관리에서 고칠 수 있다 */
function vehDriver_(v) {
  var s = normText(v).replace(/\s+/g, ' ');
  return s.length > 12 ? s.slice(0, 12) : s;
}

function vehColor_(v) {
  var n = parseInt(v, 10);
  return (n >= 1 && n <= 4) ? n : 1;
}

function vehiclesLoad() {
  var out = [], i, o, list;
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(VEH_PROP);
    if (raw) {
      o = JSON.parse(raw);
      list = (o && o.list) || [];
      for (i = 0; i < list.length; i++) {
        var no = vehNo_(list[i] && list[i].no);
        if (!no) continue;
        var dup = false, j;
        for (j = 0; j < out.length; j++) if (out[j].no === no) dup = true;
        if (dup) continue;
        out.push({ no: no, color: vehColor_(list[i] && list[i].color), driver: vehDriver_(list[i] && list[i].driver) });
      }
    }
  } catch (err) { out = []; }
  if (!out.length) {
    out = [];
    for (i = 0; i < VEH_DEFAULT.length; i++) out.push({ no: VEH_DEFAULT[i].no, color: VEH_DEFAULT[i].color, driver: VEH_DEFAULT[i].driver || '' });
  }
  return out;
}

function vehiclesSave(list) {
  try {
    PropertiesService.getScriptProperties().setProperty(VEH_PROP,
      JSON.stringify({ v: 1, list: list, updatedAt: stampNow() }));
    /* 차량 목록이 바뀌면 알림 규칙도 바로 다시 만든다(추가·번호 변경·삭제·담당 변경이 즉시 반영) */
    try { pushRulesBust_(); } catch (errB) { /* 규칙 캐시를 못 지워도 목록은 저장됐다 */ }
    return true;
  } catch (err) { return false; }
}

/* 차량 번호만 — 메모·통계가 쓰는 순서 */
function vehicleNumbers() {
  var list = vehiclesLoad(), out = [], i;
  for (i = 0; i < list.length; i++) out.push(list[i].no);
  return out;
}

function vehicleAdmin(b) {
  var op = normText(b && b.op), list = vehiclesLoad(), i, j;
  var actor = normText(b && b.actor);
  if (op === 'vehicles_add') {
    var no = vehNo_(b.no);
    if (!no) return { ok: false, error: 'vehicle_number' };
    for (i = 0; i < list.length; i++) if (list[i].no === no) return { ok: false, error: 'vehicle_duplicate' };
    if (list.length >= 8) return { ok: false, error: 'vehicle_limit' };
    list.push({ no: no, color: vehColor_(b.color), driver: vehDriver_(b.driver) });
    if (!vehiclesSave(list)) return { ok: false, error: 'save_failed' };
    /* 예전에 지웠던 번호를 다시 넣으면 알림도 살아난다(지운 목록에서 뺀다) */
    vehUnretire_(no);
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '차량 추가', no, '차량 목록에 추가');
    return { ok: true, op: op, vehicles: list, no: no };
  }
  if (op === 'vehicles_update') {
    var old = vehNo_(b.oldNo || b.no), nn = vehNo_(b.no), idx = -1;
    for (i = 0; i < list.length; i++) if (list[i].no === old) idx = i;
    if (idx < 0) return { ok: false, error: 'not_found' };
    if (!nn) return { ok: false, error: 'vehicle_number' };
    if (nn !== old) {
      for (j = 0; j < list.length; j++) if (list[j].no === nn) return { ok: false, error: 'vehicle_duplicate' };
      /* 번호를 바꾸면 시트 헤더도 바뀌어야 배차가 이어진다 — 자동으로 고치지 않고 알린다 */
    }
    list[idx] = { no: nn, color: vehColor_(b.color != null ? b.color : list[idx].color),
      driver: (b.driver != null) ? vehDriver_(b.driver) : vehDriver_(list[idx].driver) };
    if (!vehiclesSave(list)) return { ok: false, error: 'save_failed' };
    /* 번호가 바뀌면 알림 규칙도 따라간다 — 옛 번호는 지우고(알림 중지), 새 번호는 옛 번호의 직책을 물려받는다.
       2026-12-18 (v38) — 앱을 다시 깔지 않아도 새 번호 폰이 그대로 받는다. */
    if (nn !== old) {
      var carry = pushRulesOfNo_(old).concat(vehExtraLoad_()[old] || []);
      var ex = vehExtraLoad_();
      for (j = 0; j < carry.length; j++) if (carry.indexOf(carry[j]) !== j) carry.splice(j--, 1);
      if (carry.length) ex[nn] = carry; else delete ex[nn];
      vehExtraSave_(ex);
      vehRetire_(old);
      vehUnretire_(nn);
    }
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '차량 변경', old, (nn !== old ? (old + ' → ' + nn) : '색 변경'));
    return { ok: true, op: op, vehicles: list, no: nn, was: old };
  }
  if (op === 'vehicles_driver') {
    var dv = vehNo_(b.no), di = -1;
    for (i = 0; i < list.length; i++) if (list[i].no === dv) di = i;
    if (di < 0) return { ok: false, error: 'not_found' };
    list[di].driver = vehDriver_(b.driver);
    if (!vehiclesSave(list)) return { ok: false, error: 'save_failed' };
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '차량 담당', dv, list[di].driver || '지움');
    return { ok: true, op: op, vehicles: list, no: dv, driver: list[di].driver };
  }
  if (op === 'vehicles_del') {
    var del = vehNo_(b.no), k = -1;
    for (i = 0; i < list.length; i++) if (list[i].no === del) k = i;
    if (k < 0) return { ok: false, error: 'not_found' };
    if (list.length <= 1) return { ok: false, error: 'vehicle_last' };
    list.splice(k, 1);
    if (!vehiclesSave(list)) return { ok: false, error: 'save_failed' };
    /* 지운 차는 알림도 멈춘다(기본 표에 있던 번호라도) — 다시 넣으면 살아난다 */
    vehRetire_(del);
    var exd = vehExtraLoad_();
    if (exd[del]) { delete exd[del]; vehExtraSave_(exd); }
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '차량 삭제', del, '차량 목록에서 삭제');
    return { ok: true, op: op, vehicles: list, no: del };
  }
  return { ok: false, error: 'op' };
}


function vehicleNoteSet(b) {
  var veh = normText(b && b.veh).replace(/\s+/g, '');
  if (!/^\d{4}$/.test(veh)) return { ok: false, error: 'vehicle' };
  var notes = vnoteLoad();
  var text = clipText(b && b.text, VNOTE_MAX);
  notes[veh] = { text: text, by: normText(b && b.actor), updatedAt: stampNow() };
  try {
    PropertiesService.getScriptProperties().setProperty(VNOTE_PROP, JSON.stringify(notes));
  } catch (err) { return { ok: false, error: String(err) }; }
  try {
    appendLog(SpreadsheetApp.openById(SHEET_ID), normText(b && b.actor), '차량 메모', veh,
      text ? text : '메모 지움');
  } catch (err2) { /* 기록 때문에 저장이 실패하지 않게 */ }
  return { ok: true, op: 'set', veh: veh, notes: notes };
}


/* ═══════════ 차량 복귀 상태 (장거리 복귀 알림) ═══════════
   차량 담당자(3329 관리자·대리 / 5988 팀장 / 3439 김주임)가 폰에서 「복귀」를 누르면
   그 시각(KST HH:MM)을 스크립트 속성에 적어 두고, 관제 TV(?action=tabs)와 앱(presence)이
   같은 5초 폴링 응답에서 함께 받는다. 날짜(KST 오늘)가 바뀌거나, 켠 시각(at)부터 2시간(120분)이 지나면
   지난 값은 자동으로 해제(무시·저장소에서 삭제)된다 — 둘 중 먼저 오는 쪽(2026-12-18 지시).
     · GET  ?action=tabs      → { ok, tabs, vret:{ "<차량>": {date,time,at,by} } }   (TV 가 읽는다)
     · GET  ?action=presence  → { …, vret:{…} }                                    (앱이 읽는다)
     · GET  ?action=vret      → { ok, date, returns:{…} }
     · GET  ?action=push_key  → { ok, key, veh:[알림 차량], ret:[복귀 버튼 차량] }
     · POST {action:'veh_return', op:'set'|'clear', veh:'3329'} → { ok, op, veh, date, time, returns:{…} }
   저장은 PropertiesService.getScriptProperties() 의 `veh.return.v1` 하나 — 시트는 건드리지 않는다. */

var VRET_PROP = 'veh.return.v1';   /* {"3329":{date:'YYYY-MM-DD',time:'HH:MM',at:ms,by:'대리'}, …} */
var VRET_TTL_MS = 120 * 60 * 1000;   /* 복귀중 자동 해제 — 켠 시각(at)부터 2시간(120분)이 지나면 해제(2026-12-18 지시). 자정 해제와 함께 먼저 오는 쪽 */

/* 이 복귀 항목이 지금(today KST · now) 살아 있는가 — 오늘 것이고, 켠 지 2시간이 안 지났어야 한다.
   at 은 13자리 epoch ms(실제 기록된 시각)만 시각으로 본다 — 없거나 깨진 값이면 날짜만 본다(자정 해제가 받쳐 준다). */
function vretAlive_(e, today, now) {
  if (!e || e.date !== today || !e.time) return false;
  var at = parseInt(e.at, 10) || 0;
  if (at >= 1000000000000 && (now - at) >= VRET_TTL_MS) return false;
  return true;
}

/* 지금 한국 시간 HH:MM */
function vretNowHM_() {
  var d = new Date(Date.now() + 9 * 3600 * 1000);
  return isoPad2(d.getUTCHours()) + ':' + isoPad2(d.getUTCMinutes());
}

function vretLoadAll_() {
  var o = {};
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(VRET_PROP);
    if (raw) {
      o = JSON.parse(raw);
      if (!o || Object.prototype.toString.call(o) !== '[object Object]') o = {};
    }
  } catch (err) { o = {}; }
  return o;
}

/* 날짜가 지났거나(오늘 KST 가 아닌) 켠 지 2시간이 지난 복귀 항목을 저장소에서도 지운다 — 2026-12-18 지시(자정·2시간 자동 해제).
   지울 항목이 있을 때만 실제로 쓰며, 잠금을 잡고 다시 읽어 정리해 다른 set/clear 와 겹치지 않게 한다. */
function vretPrune_(today) {
  today = today || kstToday();
  var now = Date.now();
  var all = vretLoadAll_(), dirty = false, k, e;
  for (k in all) {
    if (!all.hasOwnProperty(k)) continue;
    e = all[k];
    if (!vretAlive_(e, today, now)) { dirty = true; break; }
  }
  if (!dirty) return false;
  var lock = null, got = false;
  try { lock = LockService.getScriptLock(); got = lock.tryLock(2000); } catch (errL) { lock = null; got = false; }
  try {
    if (!got) return false;                    /* 다른 요청이 쓰는 중 — 다음 호출이 다시 지운다 */
    var fresh = vretLoadAll_(), keep = {}, now2 = Date.now();
    for (k in fresh) {
      if (!fresh.hasOwnProperty(k)) continue;
      e = fresh[k];
      if (vretAlive_(e, today, now2)) keep[k] = e;
    }
    var props = PropertiesService.getScriptProperties();
    if (!Object.keys(keep).length) props.deleteProperty(VRET_PROP);
    else props.setProperty(VRET_PROP, JSON.stringify(keep));
    return true;
  } catch (err) { return false; }
  finally { if (lock && got) { try { lock.releaseLock(); } catch (errR) {} } }
}

/* 오늘(KST) 것이고 켠 지 2시간이 안 지난 것만 돌려준다 — 날짜가 바뀌었거나 2시간이 지난 값은 빠지고 저장소에서도 지운다 */
function vehReturnToday_() {
  var today = kstToday(), now = Date.now(), all = vretLoadAll_(), out = {}, k, e, stale = false;
  for (k in all) {
    if (!all.hasOwnProperty(k)) continue;
    e = all[k];
    if (!vretAlive_(e, today, now)) { stale = true; continue; }
    out[k] = { date: e.date, time: e.time, at: e.at || 0, by: e.by || '' };
  }
  if (stale) { try { vretPrune_(today); } catch (errP) { /* 정리 실패해도 응답은 살아 있는 것만 */ } }
  return out;
}

/* 이 계정이 복귀 버튼을 누를 수 있는 차량 — 관리자는 모든 차량, 직원은 맡은 차량만 */
function vehReturnMine_(auth, ver) {
  try {
    if (!authOk(auth, ver)) return null;
    var a = accountByAuth(normText(auth).toLowerCase());
    if (!a) return [];                       /* 서비스 토큰 등 직원 계정이 아닌 토큰은 해당 없음 */
    var out = [], vs = vehiclesLoad(), i, no;
    for (i = 0; i < vs.length; i++) {
      no = normText(vs[i] && vs[i].no);
      if (!no) continue;
      if (a.isAdmin || pushAllows_({ role: a.role, adm: false }, no)) out.push(no);
    }
    return out;
  } catch (err) { return null; }
}

/* 이 계정이 그 차량의 복귀 상태를 바꿀 수 있는가 (관리자 또는 그 차량 담당 직책) */
function vehReturnCan_(a, no) {
  if (!a) return false;
  var v = normText(no).replace(/\s+/g, '');
  if (!/^\d{4}$/.test(v)) return false;
  var vs = vehiclesLoad(), ok = false, i;
  for (i = 0; i < vs.length; i++) if (normText(vs[i] && vs[i].no) === v) { ok = true; break; }
  if (!ok) return false;
  if (a.isAdmin) return true;
  return pushAllows_({ role: a.role, adm: false }, v);
}

/* 복귀 상태 저장(op:'set')·해제(op:'clear') — 담당 직책 또는 관리자만 */
function vehReturnApply(b) {
  var veh = normText(b && b.veh).replace(/\s+/g, '');
  var a = accountByAuth(normText(b && b.auth).toLowerCase());
  if (!vehReturnCan_(a, veh)) return { ok: false, error: 'forbidden' };
  var op = (normText(b && b.op) === 'clear') ? 'clear' : 'set';
  if (b && b.on === false) op = 'clear';
  if (b && b.on === true) op = 'set';
  var lock = null, got = false;
  try { lock = LockService.getScriptLock(); got = lock.tryLock(2000); } catch (errL) { lock = null; got = false; }
  var today = kstToday(), hm = vretNowHM_(), nowMs = Date.now(), out = {}, k;
  try {
    var all = vretLoadAll_();
    /* 지난 날짜 값·2시간 지난 값은 이김에 정리 — 속성 값이 무한정 쌓이지 않게 */
    for (k in all) if (all.hasOwnProperty(k) && vretAlive_(all[k], today, nowMs)) out[k] = all[k];
    if (op === 'clear') delete out[veh];
    else out[veh] = { date: today, time: hm, at: nowMs, by: normText(a.role) || ADMIN_ROLE };
    var props = PropertiesService.getScriptProperties();
    if (!Object.keys(out).length) props.deleteProperty(VRET_PROP);
    else props.setProperty(VRET_PROP, JSON.stringify(out));
  } catch (err) { return { ok: false, error: String(err) }; }
  finally { if (lock && got) { try { lock.releaseLock(); } catch (errR) {} } }
  try {
    appendLog(null, normText(a.role) || ADMIN_ROLE, '차량 복귀', veh,
      op === 'clear' ? '복귀 해제' : (hm + ' 복귀중'));
  } catch (err2) { /* 기록 때문에 저장이 실패하지 않게 */ }
  /* 앱이 꺼져 있어도 알림이 가게 — 복귀 출발을 푸시 큐에 넣는다(2026-12-16 지시).
     그 차량 담당 기기에만 가고, 누른 본인 직책 기기에는 가지 않는다(R). 실패해도 저장은 그대로 성공. */
  if (lock) { /* noop — 잠금은 이미 풀었다 */ }
  try {
    if (typeof pushEmit_ === 'function') {
      if (op === 'clear') {
        /* 해제는 조용히 — 알림을 보내지 않는다 */
      } else {
        pushEmit_([{ tab: '', veh: veh, time: hm, name: '복귀 출발', route: '', kind: 'vret',
          by: normText(a.role) || ADMIN_ROLE, key: 'vret|' + today + '|' + veh + '|' + hm }]);
        try { pushFlush_(false); } catch (errF) {}
      }
    }
  } catch (errP) { /* 푸시 때문에 복귀 저장이 실패하지 않게 */ }
  return { ok: true, op: op, veh: veh, date: today, time: op === 'clear' ? '' : hm,
    returns: vehReturnToday_() };
}


/* ═══════════ 예약현황 (예약현황 탭) — 예약 탭의 양방향 저장소 ═══════════
   열: 날짜 | 구분(관내/장거리) | 시간 | 이용자 | 출발 | 도착 | 차량 | 비고 | 상태
   · 탭이 없으면 만들고, 처음 만들 때만 지금 날짜 탭들의 전달사항에서 '12/16 김광준' 처럼
     날짜가 박힌 앞으로의 예약을 옮겨 담는다(원래 전달사항 글은 지우지 않는다 — 그대로 보존).
   · 읽기 GET ?action=reserve → {ok, tab, rows:[{row,date,kind,time,name,from,to,veh,memo,status}]}
   · 쓰기 POST {action:'reserve', op:'add'|'edit'|'del'|'dispatch', …}
       dispatch — 그 날짜 배차 탭(없으면 sheet_add 로 새로 만든다)에 배차를 넣고 이 예약 줄에 차량·상태를 적는다.
   · 관외 지명(목포·광주·영암…)이 출발/도착에 있으면 자동으로 '장거리', 아니면 '관내'.
     사람이 고른 구분(b.kind)이 있으면 그것을 먼저 믿는다. */

var RESERVE_TAB = '예약현황';
var RESERVE_HEAD = ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태'];
var RESERVE_META_HEAD = ['등록일시', '등록자', '수정일시', '수정자'];   /* J~M열 — 예약 등록·수정 일시·직책(기존 A~I열은 그대로) */
var RESERVE_META_COL0 = 10;            /* J열(10번째 칸)부터 — RESERVE_HEAD.length(9) 다음 */
var RESERVE_ALL_HEAD = RESERVE_HEAD.concat(RESERVE_META_HEAD);
var RESERVE_STATUS = ['예약', '배차완료', '취소'];
/* 관외 지명 — 이 가운데 하나라도 출발/도착에 있으면 장거리. 해남·해남군은 관내라 넣지 않는다. */
var LONG_PLACES = ['목포', '광주', '영암', '강진', '완도', '진도', '화순', '나주', '순천', '여수', '담양',
  '장흥', '보성', '무안', '함평', '신안', '장성', '곡성', '구례', '고흥', '광양', '전주', '남원', '순창',
  '부산', '서울', '대구', '대전', '울산', '제주', '창원', '진주', '김해', '익산', '군산', '정읍', '보령'];

/* 관내 우선 지명 — 이 낱말이 구간에 있으면 관외 지명(목포·광주…)이 함께 적혀 있어도 **관내**로 본다.
   2026-12-17 chris 님 지시: 은광학교(전남 영암) 통학·행사 줄은 모두 관내이고 장거리 순번에서도 뺀다.
   · 분류(reserveKind_) · 시트 정정(reserveKindFixRows_) · 관내/장거리 집계 · 앱 index.html 의 IN_PLACES 가 같은 표를 따른다.
   · 장거리 3건(O~R 파란 칸)도 예전부터 은광 통학을 빼 왔다(longTailTripsOf_). */
var IN_PLACES = ['은광'];

/* 관내 우선 지명에 걸리는 낱말(없으면 '') */
function inPlaceHit_(text) {
  var s = normText(text).replace(/\s+/g, '');
  if (!s) return '';
  for (var i = 0; i < IN_PLACES.length; i++) if (s.indexOf(IN_PLACES[i]) >= 0) return IN_PLACES[i];
  return '';
}

function longPlaceHit_(text) {
  var s = normText(text).replace(/\s+/g, '');
  if (!s) return '';
  if (inPlaceHit_(s)) return '';                 /* 은광학교 — 관외 지명이 함께 있어도 관내 */
  for (var i = 0; i < LONG_PLACES.length; i++) if (s.indexOf(LONG_PLACES[i]) >= 0) return LONG_PLACES[i];
  return '';
}

/* 출발·도착(또는 구간 글)을 보고 관내/장거리를 정한다.
   관내 우선 지명(은광)은 사람이 고른 값·관외 지명보다 먼저 본다 — 2026-12-17 지시. 그 밖에는 사람이 고른 값을 믿는다. */
function reserveKind_(kind, from, to) {
  var k = normText(kind);
  if (inPlaceHit_(normText(from) + ' ' + normText(to))) return '관내';
  if (k === '장거리' || k === '관내') return k;
  return longPlaceHit_(from) || longPlaceHit_(to) ? '장거리' : '관내';
}

/* 예약현황에 이미 적힌 구분을 지금 기준으로 바로잡는다 — 구간에 은광(은광학교)이 있으면 관내.
   2026-12-17 지시로 14행(2027-01-06 은광학교 · 장거리 → 관내)을 reserveSyncNow 한 번에 맞춘다.
   그 밖의 줄은 건드리지 않는다(사람이 고른 관내/장거리는 그대로). */
function reserveKindFixRows_(sh, rows) {
  var fixed = 0, touched = [], i, r;
  for (i = 0; i < rows.length; i++) {
    r = rows[i];
    if (!r || r.kindRaw === '관내') continue;      /* 시트에 관내로 적힌 줄은 그대로(사람이 고른 값 포함) */
    if (!inPlaceHit_(normText(r.from) + ' ' + normText(r.to))) continue;
    try {
      sh.getRange(r.row, 2, 1, 1).setValues([['관내']]);
      r.kind = '관내';
      fixed++;
      touched.push('구분 관내 · ' + normText(r.date) + ' ' + normText(r.name));
    } catch (err) { /* 한 줄을 못 고쳐도 나머지 연동은 그대로 */ }
  }
  return { fixed: fixed, touched: touched };
}

/* ═══════════ 은광학교 요일별 담당 차량 (2026-12-17 지시) ═══════════
   월 김팀장 5988 · 화 운행 없음 · 수 김주임 3439 · 목 그 주 화요일에 산이·마산(노래교실) 다녀온 차량 · 금 박대리 3329
   · 은광 줄은 관내라 장거리 순번(longPlanMap)에서 빠지므로, 예약현황의 '○○ 예정'은 이 규칙으로 정한다.
   · 앱 index.html 의 eungwangVeh 와 **같은 규칙** — 한쪽을 고치면 다른 쪽도 같이 고친다.
   · 연차 배지 경고(drvLeaves)는 구분과 상관없이 그대로 보여 준다(금요일 3329 박대리 연차 등). */
var EUNGWANG_VEH = { 1: '5988', 3: '3439', 5: '3329' };   /* 0=일 … 6=토 */
var EUNGWANG_ROUTE_RE = /산이|마산|노래교실/;

/* 'YYYY-MM-DD' 의 요일 (0=일 … 6=토, 못 읽으면 -1) */
function isoWeekday_(iso) {
  var p = String(iso || '').split('-');
  var y = parseInt(p[0], 10), mo = parseInt(p[1], 10), d = parseInt(p[2], 10);
  if (!y || !mo || !d) return -1;
  return new Date(Date.UTC(y, mo - 1, d)).getUTCDay();
}

/* 목요일 은광 — 그 주 화요일 날짜 탭에서 산이·마산(노래교실)을 다녀온 차량 번호(없으면 '')
   v48 — 화요일 탭이 지난달력 백업·지난스케줄(앱연동)으로 옮겨졌어도 dateTabAnywhere_ 로 찾는다. */
function eungwangTueVeh_(iso) {
  var w = isoWeekday_(iso);
  if (w < 0) return '';
  var tue = isoShiftDays_(iso, 2 - w), hit, grid, hv, j, r, c, no, cur, sub, row, route;
  if (!tue) return '';
  hit = dateTabAnywhere_(tue);
  if (!hit) return '';
  try { grid = hit.sh.getDataRange().getDisplayValues(); } catch (err) { return ''; }
  hv = gridVehHeader(grid);
  if (!hv) return '';
  for (j = 0; j < hv.cols.length; j++) {
    c = hv.cols[j];
    no = normText((grid[hv.row] || [])[c]).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(no)) continue;
    cur = no;
    for (r = hv.row + 1; r < grid.length; r++) {
      row = grid[r] || [];
      sub = vehReplaceNo_(row[c + 1]);
      if (sub) { if (sub !== cur) cur = sub; continue; }      /* 대체 차량 표기 — 이 줄부터 대체 차량 것 */
      if (isCancelText(row[c + 1]) || isCancelText(row[c + 2])) continue;
      route = normText(row[c + 2]);
      if (!route || !EUNGWANG_ROUTE_RE.test(route)) continue;
      return cur;
    }
  }
  return '';
}

/* 그 날짜 은광학교 담당 차량 — 월 5988 · 수 3439 · 목(그 주 화요일 산이·마산 다녀온 차) · 금 3329, 화·주말은 운행 없음('') */
function eungwangVeh_(iso) {
  var w = isoWeekday_(iso);
  if (w < 0 || w === 0 || w === 2 || w === 6) return '';   /* 일·화·토 — 은광학교 운행 없음 */
  if (EUNGWANG_VEH[w]) return EUNGWANG_VEH[w];
  if (w === 4) return eungwangTueVeh_(iso);
  return '';
}

/* '11시', '11시 30분', '9:05', '오후 3시' → 'HH:MM' */
function reserveTime_(s) {
  var t = normText(s);
  if (!t) return '';
  var pm = /오후/.test(t), am = /오전/.test(t);
  var m = /(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분)?/.exec(t);
  if (m) {
    var h = parseInt(m[1], 10), mi = m[2] ? parseInt(m[2], 10) : 0;
    if (!(h >= 0 && h <= 23) || !(mi >= 0 && mi <= 59)) return '';
    if (pm && h < 12) h += 12;
    if (am && h === 12) h = 0;
    return (h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi;
  }
  return normTime(t);
}

/* 예약현황 탭 (없으면 만든다) */
function reserveSheet_() {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = ss.getSheetByName(RESERVE_TAB);
  if (sh) return sh;
  sh = ss.insertSheet(RESERVE_TAB, ss.getSheets().length);
  sh.getRange(1, 1, 1, RESERVE_ALL_HEAD.length).setValues([RESERVE_ALL_HEAD])
    .setFontWeight('bold').setBackground('#EDF3FF').setFontFamily('Malgun Gothic')
    .setHorizontalAlignment('center');
  var widths = [96, 64, 56, 96, 132, 132, 64, 180, 76, 116, 64, 116, 64];
  for (var i = 0; i < widths.length; i++) sh.setColumnWidth(i + 1, widths[i]);
  sh.setFrozenRows(1);
  sh.setRowHeight(1, 26);
  var rows = reserveSeed_(), r;
  if (rows.length) {
    sh.getRange(2, 1, rows.length, RESERVE_HEAD.length).setValues(rows)
      .setFontFamily('Malgun Gothic').setVerticalAlignment('middle');
    try { sh.getRange(2, 1, rows.length, 1).setNumberFormat('@'); } catch (err) { /* 글자 그대로 */ }
  }
  try { sh.getRange(2, RESERVE_META_COL0, Math.max(1, sh.getMaxRows() - 1), RESERVE_META_HEAD.length).setNumberFormat('@'); } catch (errM) { /* 글자 그대로 */ }
  SpreadsheetApp.flush();
  appendLog(ss, '시스템', '예약현황 생성', RESERVE_TAB, rows.length ? ('전달사항에서 ' + rows.length + '건 옮김') : '새 탭');
  return sh;
}

/* ═══════════ 요일별 고정 운행 줄 — 앱·TV parseFixedRun 과 같은 규칙 ═══════════
   시트 전달사항(O~R)의 '(월,금) 박일수 10시,15:40 화산 월호-우리병원' 같은 줄.
   · 요일: (월,금) (월,수,금) (화,목) (매일) (월~금) → 매주 그 요일만
   · 시각: '10시' · '15:40' · '오후 13:05' · 여러 개(쉼표) — 2개(왕복)면 두 번째 시각은 구간 출발↔도착 반전
     → 10:00 화산 월호 → 우리병원 / 15:40 우리병원 → 화산 월호
   · 구간 표기 A-B · A→B 모두 읽는다.
   새 날짜 시트를 만들 때(sheetAdd)는 원본 탭을 그대로 복사하므로 O~R열 고정 운행 줄도 따라가고,
   예약현황 자동 연동(reserveNoteParse_)은 이 줄을 예약으로 옮기지 않는다. */
var FIXED_RUN_RE_ = /^\(\s*(?:[월화수목금토일]\s*[,·]?\s*)+\)|^\(\s*매일\s*\)|^\(\s*[월화수목금토일]\s*[~-]/;
var FIXED_DAY_CHARS_ = '일월화수목금토';
function fixedReverseRoute_(rt) {
  var s = String(rt == null ? '' : rt).replace(/^\s+|\s+$/g, '');
  if (!s) return '';
  var m = /\s*(?:→|->|–|—|-|~)\s*/.exec(s);
  if (!m) return s;
  var a = s.slice(0, m.index).replace(/^\s+|\s+$/g, ''), b = s.slice(m.index + m[0].length).replace(/^\s+|\s+$/g, '');
  return (a && b) ? (b + ' - ' + a) : s;
}
function fixedRunParse_(text) {
  var s = normText(text);
  if (!s || s.charAt(0) !== '(') return null;
  var m = /^\(([^)]*)\)\s*(.*)$/.exec(s), mm;
  if (!m) return null;
  var spec = m[1].replace(/\s+/g, ''), rest = m[2], days = [], i;
  if (spec.indexOf('매일') >= 0) { for (i = 0; i < 7; i++) days.push(i); }
  else if (/[~-]/.test(spec)) {
    var pp = spec.split(/[~-]/), a = FIXED_DAY_CHARS_.indexOf(pp[0]), b = FIXED_DAY_CHARS_.indexOf(pp[1] || pp[0]);
    if (a >= 0 && b >= 0) { for (i = a; ; i = (i + 1) % 7) { days.push(i); if (i === b) break; } }
  } else {
    for (i = 0; i < spec.length; i++) { var d = FIXED_DAY_CHARS_.indexOf(spec.charAt(i)); if (d >= 0 && days.indexOf(d) < 0) days.push(d); }
  }
  if (!days.length) return null;
  var times = [], re = /(오전|오후)?\s*(\d{1,2})\s*(?::\s*(\d{1,2})|시(?:\s*(\d{1,2})\s*분)?)/g, tm, first = -1, lastEnd = -1;
  while ((tm = re.exec(rest))) {
    var h = parseInt(tm[2], 10), mi = parseInt(tm[3] || tm[4] || '0', 10);
    if (!(h >= 0 && h <= 23) || !(mi >= 0 && mi <= 59)) continue;
    if (tm[1] === '오후' && h < 12) h += 12;
    if (tm[1] === '오전' && h === 12) h = 0;
    times.push((h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi);
    if (first < 0) first = tm.index;
    lastEnd = tm.index + tm[0].length;
  }
  if (!times.length) return null;
  var namePart = String(rest.slice(0, first)).replace(/^\s+|\s+$/g, '').replace(/[,·]+$/, '');
  var route = String(rest.slice(lastEnd)).replace(/^\s+|\s+$/g, '').replace(/^[,·\s]+/, '');
  var name = namePart.split(/\s+/)[0] || '';
  if (!name) return null;
  var runs = [], rev = times.length === 2 ? fixedReverseRoute_(route) : '';
  for (i = 0; i < times.length; i++) runs.push({ time: times[i], route: (times.length === 2 && i === 1) ? rev : route });
  return { days: days, name: name, times: times, runs: runs, route: route, raw: s };
}
/* 그 날 요일(dow)에 하는 고정 운행들 — [{name,time,route,raw}] (왕복 2시각은 반전 구간까지) */
function fixedRunEntries_(text, dow) {
  var f = fixedRunParse_(text), out = [], i;
  if (!f) return out;
  if (dow != null && f.days.indexOf(dow) < 0) return out;
  for (i = 0; i < f.runs.length; i++) out.push({ name: f.name, time: f.runs[i].time, route: f.runs[i].route, raw: f.raw });
  return out;
}
/* 그 탭 O~R열에서 고정 운행 줄만 모은다 */
function fixedLinesFromGrid_(grid) {
  var out = [], r, c, v;
  for (r = 0; r < grid.length; r++) {
    for (c = 14; c < Math.min(18, (grid[r] || []).length); c++) {
      v = normText((grid[r] || [])[c]);
      if (v && FIXED_RUN_RE_.test(v)) out.push(v);
    }
  }
  return out;
}

/* 전달사항 한 줄을 예약으로 — '12/16(수) 김광준 13:30 15:30 북일 - 해남 터미널' 같은 모양.
   1) 날짜(M/D + 요일 괄호)를 먼저 떼고
   2) 시간(HH:MM·N시) 위치를 기준점으로 삼아 — 앞쪽에서 이용자 이름(동승자 'A,B'·'A·B' 포함, 없으면 뒤쪽 기관·첫 장소명),
      뒤쪽에서 출발-도착 구간과 (재가)·(수급자) 비고를 읽는다.
   띄어쓰기가 빠져도('08:00은광학교 14:00목포평화광장-해남') 깨지지 않는다.
   예약이 아닌 줄(차량 배정 메모·연차사항·'까지' 기한·'X' 취소·요일별 고정 운행)은 null. */
function reserveNoteParse_(v) {
  var s = normText(v);
  if (!s) return null;
  if (FIXED_RUN_RE_.test(s)) return null;                      /* (월,금) 박일수 … 요일별 고정 운행 줄 — 예약이 아니다 */
  if (/연차|까지|방학|이용\s*X|예약\s*X|사항/.test(s)) return null;
  /* 1) 날짜 — '12/16(수)' · '1/6(수)' · '12.18' */
  var m = /^(\d{1,2})\s*[\/.\-]\s*(\d{1,2})\s*(?:\(\s*[일월화수목금토]\s*\))?\s*(.*)$/.exec(s);
  if (!m) return null;
  var iso = adminDateIso_(m[1] + '/' + m[2]);
  if (!iso) return null;
  var rest = normText(m[3]);
  if (!rest) return null;
  if (/^[-–~]?\s*\d{4}\b/.test(rest)) return null;              /* 12.2-5988 같은 차량 메모 */
  /* 2) 시간 기준점 — '08:00' · '9시' · '오후 13:05' · '11시 30분' */
  var anchors = [], re = /(오전|오후)?\s*(\d{1,2})\s*(?:[:：]\s*(\d{1,2})|시(?:\s*(\d{1,2})\s*분)?)/g, tm;
  while ((tm = re.exec(rest))) {
    var h = parseInt(tm[2], 10), mi = parseInt(tm[3] || tm[4] || '0', 10);
    if (!(h >= 0 && h <= 23) || !(mi >= 0 && mi <= 59)) continue;
    if (tm[1] === '오후' && h < 12) h += 12;
    if (tm[1] === '오전' && h === 12) h = 0;
    anchors.push({ idx: tm.index, end: tm.index + tm[0].length,
      time: (h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi });
  }
  if (!anchors.length) return null;
  var first = anchors[0], i;
  var head = normText(rest.slice(0, first.idx)).replace(/^[,·\s]+|[,·\s]+$/g, '');
  /* 시간 뒤쪽 구간들 — 시간 기준점 사이/끝의 글 */
  var segs = [];
  for (i = 0; i < anchors.length; i++) {
    segs.push(normText(rest.slice(anchors[i].end, i + 1 < anchors.length ? anchors[i + 1].idx : rest.length)));
  }
  /* 끝에 붙은 괄호 비고 — '우리병원 (재가)' → 비고 '재가' */
  function tailParen(txt) {
    var tmemo = '', t2 = /\(\s*([^()]{1,20})\s*\)?\s*$/.exec(txt);
    if (t2 && t2.index > 0) { tmemo = normText(t2[1]); txt = normText(txt.slice(0, t2.index)); }
    return { text: txt, memo: tmemo };
  }
  var name = '', after = '', memo = '', from = '', to = '';
  if (head) {
    /* 3-앞: 시간 앞쪽에 이름(동승자 '전예은,김성님'·'홍길동·김철수'는 한 덩어리로) */
    var nm = /^([가-힣]{2,5}(?:\s*[,·\/]\s*[가-힣]{2,5})*)/.exec(head);
    if (nm) name = nm[1].replace(/\s*([,·\/])\s*/g, '$1');
    else {
      var toks = head.split(/\s+/), tk;
      for (i = 0; i < toks.length; i++) {
        tk = toks[i];
        if (!tk || /^[()[\]·,.\-]+$/.test(tk) || /^\d+$/.test(tk)) continue;
        name = tk; break;
      }
    }
    if (!name || name.length < 2) return null;
    if (/학교|센터|병원|터미널|복지관/.test(name)) return null;
    /* 구간 글은 첫 번째로 글자가 있는 시간 뒤 칸 — '13:30 15:30 북일 - 해남 터미널' 이면 15:30 뒤 칸 */
    var routeIdx = -1;
    for (i = 0; i < anchors.length; i++) if (segs[i]) { routeIdx = i; break; }
    after = routeIdx >= 0 ? segs[routeIdx] : '';
    var tp = tailParen(after);
    after = tp.text; if (tp.memo) memo = tp.memo;
    var bits = after ? after.split(/\s*[-–~→]\s*/) : [];
    if (bits.length > 1) {
      from = normText(bits[0]); to = normText(bits[1]);
      if (bits.length > 2) memo = normText((memo ? memo + ' · ' : '') + bits.slice(2).join(' '));
    } else if (after) memo = normText((memo ? memo + ' · ' : '') + after);
    /* 둘째 시각부터는 비고로 — 예전과 같은 '시간 15:30' 꼴, 뒤에 글자가 있으면 '15:30 그 글' */
    if (anchors.length > 1) {
      var more = [], plain = [];
      for (i = 1; i < anchors.length; i++) {
        if (i !== routeIdx && segs[i]) more.push(anchors[i].time + ' ' + segs[i]);
        else plain.push(anchors[i].time);
      }
      if (plain.length) memo = normText((memo ? memo + ' · ' : '') + '시간 ' + plain.join(', '));
      if (more.length) memo = normText((memo ? memo + ' · ' : '') + more.join(' · '));
    }
  } else {
    /* 3-뒤: 시간 앞에 이름이 없다 — 첫 시간 뒤 기관·첫 장소명을 이용자·출발로, 다음 시간의 구간은 도착·비고로
       예: '1/6(수) 08:00은광학교 14:00목포평화광장-해남'
       → 08:00 · 이용자 은광학교 · 출발 은광학교 · 도착 목포평화광장→해남 · 비고 '14:00 목포평화광장-해남' */
    var tp0 = tailParen(segs[0] || ''), seg0 = tp0.text;
    if (!seg0) return null;
    name = seg0.split(/\s+/)[0]; from = seg0;
    var extras = [];
    for (i = 1; i < anchors.length; i++) {
      var sg = segs[i] || '';
      if (!sg) { extras.push(anchors[i].time); continue; }
      var tpi = tailParen(sg); sg = tpi.text;
      if (!to && sg) to = sg.replace(/\s*[-–—~→]\s*/g, '→');
      var sgN = sg.replace(/\s*([-–—~→])\s*/g, '$1');
      extras.push(anchors[i].time + ' ' + sgN + (tpi.memo ? ' (' + tpi.memo + ')' : ''));
    }
    if (tp0.memo) extras.unshift(tp0.memo);
    memo = extras.join(' · ');
  }
  if (!name || name.length < 2) return null;
  return { date: iso, time: first.time, name: name, from: from, to: to,
    kind: reserveKind_('', from, to), memo: memo };
}

/* 처음 만들 때(또는 다시 심을 때) — 날짜 탭들의 글에서 앞으로의 예약만 모은다. 원래 글은 지우지 않는다. */
function reserveSeed_() {
  var today = kstToday(), out = [], seen = {}, shs, i, j, k, sh, grid, row, v, p;
  try { shs = SpreadsheetApp.openById(SHEET_ID).getSheets(); } catch (err) { return out; }
  for (i = 0; i < shs.length; i++) {
    sh = shs[i];
    if (sheetProtected_(sh.getName())) continue;
    if (!dateFromTabName(sh.getName())) continue;
    try { grid = sh.getDataRange().getDisplayValues(); } catch (err2) { continue; }
    for (j = 0; j < grid.length; j++) {
      row = grid[j] || [];
      for (k = 8; k < row.length; k++) {
        v = normText(row[k]);
        if (!v || v.length > 80) continue;
        if (v.charAt(0) !== '1' && v.charAt(0) !== '2' && v.charAt(0) !== '3' && !/^\d{1,2}\s*[\/.]/.test(v)) continue;
        p = reserveNoteParse_(v);
        if (!p) continue;
        if (p.date < today) continue;
        var key = p.date + '|' + p.name + '|' + p.time;
        if (seen[key]) continue;
        seen[key] = 1;
        out.push([p.date, p.kind, p.time, p.name, p.from, p.to, '미정', p.memo, '예약']);
        if (out.length >= 60) return out;
      }
    }
  }
  out.sort(function (a, b) { return a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0); });
  return out;
}

/* 예약현황을 처음 상태로 다시 심기 — 관리자만. 데이터 줄을 지우고 전달사항에서 다시 모은다. */
function reserveReseed(b) {
  var sh = reserveSheet_();
  var last = sh.getLastRow();
  if (last > 1) {
    /* 지난 줄 숨김(reserveHidePastRows_)이 걸려 있으면 먼저 풀어야 새로 심는 줄이 숨은 줄에 들어가지 않는다 */
    try { sh.showRows(2, last - 1); } catch (errShow) { /* 못 풀어도 심기는 그대로 */ }
    sh.getRange(2, 1, last - 1, RESERVE_ALL_HEAD.length).clearContent();
  }
  var rows = reserveSeed_(), i;
  if (rows.length) sh.getRange(2, 1, rows.length, RESERVE_HEAD.length).setValues(rows);
  SpreadsheetApp.flush();
  appendLog(SpreadsheetApp.openById(SHEET_ID), normText(b && b.actor) || '관리자', '예약현황 다시 심기', RESERVE_TAB, rows.length + '건');
  return { ok: true, op: 'reserve_reseed', seeded: rows.length, rows: reserveRows_(sh) };
}

/* ═══════════ 날짜 탭 O~R열(전달사항·예약란) → 예약현황 자동 연동 (v47, 2026-12-21 재작성) ═══════════
   2026-12-21 chris 님 지시: "구글 시트(최신 일일 탭 O~R열) 100% 단일 기준".
   · 기준 노트 = 날짜 탭(오늘 탭 포함 오늘 이후, 더 새 날짜 탭이 있으면 그것까지) O~R열을
     reserveNoteParse_ 로 읽은 것. 그 탭들에 예약 메모가 하나도 없으면 가장 최근의 지난 일일 탭 하나를 본다.
     지난 날짜 탭들의 옛 메모는 기준에서 뺀다 — 최신 탭에서 지운 예약이 옛 탭 때문에 되살아나지 않는다.
   · 앞으로의 예약(date > 오늘)은 기준 노트와 정확히 같게 맞춘다:
       - 기준에 없는 줄(상태가 '예약'인 줄)은 지운다(수동 입력 줄 포함).
       - 같은 날짜·이름의 줄이 있으면 기준에 맞게 시간·구간·구분을 고친다(시간 변경 등).
       - 기준에만 있는 노트는 새 줄로 붙인다.
   · 상태가 '예약'이 아닌 줄(배차완료·취소 등)과 오늘·지난 날짜 줄은 건드리지 않는다(보호).
   · 앱에서 삭제한 줄은 그 메모가 시트에 그대로 있는 동안만 되살리지 않는다(reserve.appdel.v1).
   · 바뀐 게 있으면 readCacheBust_ 로 읽기 캐시를 즉시 비워 웹·TV 다음 읽기에 바로 보인다. */

var RESERVE_SYNC_CACHE = 'reserve.sync.at.v1';
var RESERVE_SYNC_EVERY_SEC = 120;               /* 읽기 GET 은 2분에 한 번만 훑는다 */
var RESERVE_NOTE_COL0 = 15;                     /* O열 — 15번째 칸(1부터) */
var RESERVE_NOTE_COLS = 4;                      /* O~R열 */
var RESERVE_SYNC_MAX_ADD = 20;                  /* 한 번에 이만큼까지만 덧붙인다 */
var RESERVE_APPDEL_PROP = 'reserve.appdel.v1';  /* 앱에서 지운 줄 — 'YYYY-MM-DD|이름|HH:MM' */

/* 'YYYY-MM-DD' 에서 n일 뒤(음수면 앞) */
function isoShiftDays_(iso, n) {
  var p = String(iso || '').split('-');
  var y = parseInt(p[0], 10), mo = parseInt(p[1], 10), d = parseInt(p[2], 10);
  if (!y || !mo || !d) return '';
  var t = new Date(Date.UTC(y, mo - 1, d + (n || 0)));
  return t.getUTCFullYear() + '-' + isoPad2(t.getUTCMonth() + 1) + '-' + isoPad2(t.getUTCDate());
}

/* 노트 한 줄의 열쇠 — 'YYYY-MM-DD|이름|HH:MM' (이름 공백 무시) */
function reserveNoteKey_(date, name, time) {
  return normText(date) + '|' + normKey(name) + '|' + normText(time);
}

/* 앱에서 지운 줄 표 — 그 메모가 시트에 남아 있는 동안 다시 붙이지 않는다 */
function reserveAppDelLoad_() {
  var out = {};
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(RESERVE_APPDEL_PROP);
    if (!raw) return out;
    var o = JSON.parse(raw), k;
    for (k in o) if (o.hasOwnProperty(k) && o[k]) out[k] = 1;
  } catch (err) { out = {}; }
  return out;
}
function reserveAppDelSave_(map) {
  var keys = [], out = {}, k, i;
  for (k in map) if (map.hasOwnProperty(k) && map[k]) keys.push(k);
  keys.sort();
  if (keys.length > 200) keys = keys.slice(keys.length - 200);
  for (i = 0; i < keys.length; i++) out[keys[i]] = 1;
  try { PropertiesService.getScriptProperties().setProperty(RESERVE_APPDEL_PROP, JSON.stringify(out)); }
  catch (err) { /* 속성을 못 써도 이번 연동은 그대로 */ }
  return out;
}
/* 앱 예약 삭제(reserveApply del) 때 한 번 — 이 노트는 되살리지 않도록 표시 */
function reserveAppDelAdd_(date, name, time) {
  var m = reserveAppDelLoad_();
  m[reserveNoteKey_(date, name, time)] = 1;
  return reserveAppDelSave_(m);
}

/* 기준 노트 — 오늘·앞날의 일일 탭 O~R열(오늘·앞날 탭들). 없으면 가장 최근 지난 일일 탭 하나.
   이어 붙인 탭을 날짜 오름차순으로 읽어, 같은 날짜·이름의 노트는 더 새 탭의 것을 쓴다. */
function reserveNoteScan_(today) {
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets(), i, tabs = [], nm, d;
  for (i = 0; i < shs.length; i++) {
    nm = shs[i].getName();
    if (sheetProtected_(nm)) continue;
    d = dateFromTabName(nm);
    if (!d) continue;
    tabs.push({ sh: shs[i], name: nm, iso: d });
  }
  tabs.sort(function (a, b) { return a.iso < b.iso ? -1 : (a.iso > b.iso ? 1 : 0); });
  var cur = [], past = [], notes = [];
  for (i = 0; i < tabs.length; i++) { if (tabs[i].iso >= today) cur.push(tabs[i]); else past.push(tabs[i]); }
  notes = reserveNotesFromTabs_(cur);
  if (!notes.length) {
    for (i = past.length - 1; i >= 0 && !notes.length; i--) notes = reserveNotesFromTabs_([past[i]]);
  }
  if (!notes.length) {
    /* v48 — 본 시트에 지난 날짜 탭이 없으면 보관 책(지난스케줄·지난달력 백업)의 가장 최근 지난 탭에서 읽는다 */
    try {
      var booksN = pastBooks_(), bn = null, bi, bsh, bj, bnm, bd;
      for (bi = 0; bi < booksN.length; bi++) {
        try { bsh = booksN[bi].getSheets(); } catch (errBN1) { continue; }
        for (bj = 0; bj < bsh.length; bj++) {
          bnm = bsh[bj].getName();
          if (sheetProtected_(bnm)) continue;
          bd = dateFromTabName(bnm);
          if (!bd || bd >= today) continue;
          if (!bn || bd > bn.iso) bn = { sh: bsh[bj], name: bnm, iso: bd };
        }
      }
      if (bn) notes = reserveNotesFromTabs_([bn]);
    } catch (errBN) { /* 보관 책을 못 읽어도 위 결과 그대로 */ }
  }
  return notes;
}

/* 탭들의 O~R열에서 앞으로의 예약 노트를 모은다 — reserveNoteParse_ 가 읽은 것만 */
function reserveNotesFromTabs_(tabs) {
  var out = [], seen = {}, best = {}, i, j, k, t, grid, row, v, p, key, dn, old, last;
  for (i = 0; i < tabs.length; i++) {
    t = tabs[i];
    last = 0;
    try { last = t.sh.getLastRow(); } catch (errLR) { last = 0; }
    if (last < 1) continue;
    try { grid = t.sh.getRange(1, RESERVE_NOTE_COL0, last, RESERVE_NOTE_COLS).getDisplayValues(); } catch (errG) { continue; }
    for (j = 0; j < grid.length; j++) {
      row = grid[j] || [];
      for (k = 0; k < RESERVE_NOTE_COLS && k < row.length; k++) {
        v = normText(row[k]);
        if (!v || v.length > 80) continue;
        p = reserveNoteParse_(v);
        if (!p) continue;
        p.tab = t.name; p.tabIso = t.iso;
        key = reserveNoteKey_(p.date, p.name, p.time);
        if (seen[key]) continue;                     /* 같은 노트가 앞 탭·이 탭에 이미 */
        dn = p.date + '|' + normKey(p.name);
        old = best[dn];
        if (old && old.tabIso < t.iso) out[old.idx] = null;   /* 옛 탭의 같은 사람 노트는 새 탭 것으로 */
        if (!old || old.tabIso < t.iso) best[dn] = { idx: out.length, tabIso: t.iso };
        seen[key] = 1;
        out.push(p);
      }
    }
  }
  var res = [];
  for (i = 0; i < out.length; i++) if (out[i]) res.push(out[i]);
  return res;
}

/* 날짜 탭 O~R열 → 예약현황 동기화 (O~R 100% 단일 기준).
   opts.force(캐시 무시) · opts.actor(활동기록에 남길 이름) */
function reserveSyncNotes_(opts) {
  opts = opts || {};
  var today = kstToday();
  var res = { ok: true, added: 0, updated: 0, deleted: 0, corrected: 0, notes: 0, scanned: 0, rows: [], at: today };
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (errC) { cache = null; }
  if (!opts.force && cache) {
    try { if (cache.get(RESERVE_SYNC_CACHE)) { res.cached = true; return res; } } catch (errC2) { /* 그냥 진행 */ }
  }
  var lock = null;
  try { lock = LockService.getScriptLock(); } catch (errL) { lock = null; }
  if (lock) { try { if (!lock.tryLock(3000)) { res.busy = true; return res; } } catch (errL2) { lock = null; } }
  try {
    var sh = reserveSheet_();
    reserveMetaEnsure_(sh);
    var rows = reserveRows_(sh);
    var syncAt = stampMinute_(), syncBy = normText(opts.actor) || '시트 편집';
    var notes = reserveNoteScan_(today);
    res.notes = notes.length;
    var appdel = reserveAppDelLoad_();
    var noteKeys = {}, i, j, p, r, hit, bestScore, sc, upds = [], dels = [], adds = [];
    var used = {}, touched = [], kindFix = reserveKindFixRows_(sh, rows);
    res.corrected = kindFix.fixed;
    touched = kindFix.touched.slice();

    /* 1) 노트마다 같은 날짜·이름의 줄을 찾는다 — 있으면 기준에 맞게 고치고, 없으면 새로 붙인다 */
    for (i = 0; i < notes.length; i++) {
      p = notes[i];
      noteKeys[reserveNoteKey_(p.date, p.name, p.time)] = 1;
      hit = -1; bestScore = -1;
      for (j = 0; j < rows.length; j++) {
        if (used[j]) continue;
        r = rows[j];
        if (r.date && r.date !== p.date) continue;
        if (normKey(r.name) !== normKey(p.name)) continue;
        if (!r.date && r.time !== p.time) continue;     /* 날짜 없는 옛 줄은 이름·시간이 같을 때만 */
        sc = (r.time === p.time ? 2 : 0) +
          (normKey(r.from) === normKey(p.from) && normKey(r.to) === normKey(p.to) ? 1 : 0);
        if (hit < 0 || sc > bestScore) { hit = j; bestScore = sc; }
      }
      if (hit >= 0) {
        used[hit] = 1;
        r = rows[hit];
        if (r.status && r.status !== '예약') continue;   /* 배차완료·취소 등 처리된 줄은 보호 */
        var wFrom = p.from || r.from, wTo = p.to || r.to, wMemo = p.memo || r.memo;
        if (r.date !== p.date || r.kind !== p.kind || r.time !== p.time || r.name !== p.name ||
            r.from !== wFrom || r.to !== wTo || r.memo !== wMemo) {
          var want = [p.date, p.kind, p.time, p.name, wFrom, wTo, r.veh || '미정', wMemo, r.status || '예약'];
          upds.push({ row: r.row, vals: want, at: r.regAt || '', by: r.regBy || '', mat: syncAt, mby: syncBy });
          touched.push('수정 ' + reserveLine_(want) + ' (' + p.tab + ')');
          r.date = p.date; r.kind = p.kind; r.time = p.time; r.name = p.name;
          r.from = wFrom; r.to = wTo; r.memo = wMemo;
        }
        continue;
      }
      if (appdel[reserveNoteKey_(p.date, p.name, p.time)]) continue;   /* 앱에서 지운 줄 — 되살리지 않는다 */
      adds.push(p);
    }

    /* 2) 앞으로의 줄 중 기준 노트에 없는 것은 지운다 — 오늘·지난 날짜, 상태가 '예약'이 아닌 줄은 보호 */
    for (j = 0; j < rows.length; j++) {
      if (used[j]) continue;
      r = rows[j];
      if (!r.date) continue;
      if (r.date <= today) continue;
      if (r.status && r.status !== '예약') continue;
      dels.push(r);
      touched.push('삭제 ' + reserveLine_([r.date, r.kind, r.time, r.name, r.from, r.to, r.veh, r.memo, r.status]));
    }

    /* 3) 적용 — 수정(원래 줄 번호) → 삭제(아래 줄부터) → 추가 */
    for (i = 0; i < upds.length; i++) {
      sh.getRange(upds[i].row, 1, 1, RESERVE_HEAD.length).setValues([upds[i].vals]);
      reserveMetaWrite_(sh, upds[i].row, upds[i].at, upds[i].by, upds[i].mat, upds[i].mby);
    }
    dels.sort(function (a, b) { return b.row - a.row; });
    for (i = 0; i < dels.length; i++) sh.deleteRow(dels[i].row);
    var added = 0;
    for (i = 0; i < adds.length && added < RESERVE_SYNC_MAX_ADD; i++) {
      p = adds[i];
      var vals = [p.date, p.kind, p.time, p.name, p.from, p.to, '미정', p.memo, '예약'];
      sh.appendRow(vals);
      reserveMetaWrite_(sh, sh.getLastRow(), syncAt, syncBy, '', '');
      added++;
      touched.push('추가 ' + reserveLine_(vals) + ' (' + p.tab + ')');
    }

    /* 앱에서 지운 표 — 기준 노트에 더 이상 없는 키는 버린다(나중에 같은 노트를 다시 적으면 살아난다) */
    var keepDel = {}, hasDel = false, dk;
    for (dk in appdel) if (appdel.hasOwnProperty(dk) && appdel[dk]) { hasDel = true; if (noteKeys[dk]) keepDel[dk] = 1; }
    if (hasDel) reserveAppDelSave_(keepDel);

    res.added = added; res.updated = upds.length; res.deleted = dels.length;
    res.touched = touched;
    if (added || upds.length || dels.length || kindFix.fixed) {
      try { SpreadsheetApp.flush(); } catch (errF) { /* 그대로 */ }
      try { readCacheBust_(); } catch (errB) { /* 캐시를 못 비워도 값은 고쳐졌다 */ }
      try {
        var sum = [];
        if (added) sum.push(added + '건 추가');
        if (upds.length) sum.push(upds.length + '건 수정');
        if (dels.length) sum.push(dels.length + '건 삭제');
        if (kindFix.fixed) sum.push(kindFix.fixed + '건 구분정정');
        appendLog(SpreadsheetApp.openById(SHEET_ID), normText(opts.actor) || '시스템', '예약 자동연동', RESERVE_TAB,
          sum.join(' · ') + (touched.length ? ' — ' + touched.join(' / ') : ''));
      } catch (errA) { /* 기록 때문에 연동이 실패하지 않게 */ }
    }
    if (cache) { try { cache.put(RESERVE_SYNC_CACHE, String(Date.now()), RESERVE_SYNC_EVERY_SEC); } catch (errP) { /* 무시 */ } }
    res.rows = reserveRows_(sh);
    return res;
  } catch (err) {
    return { ok: false, error: String(err), added: res.added, updated: res.updated, deleted: res.deleted, notes: res.notes };
  } finally {
    if (lock) { try { lock.releaseLock(); } catch (errR) { /* 무시 */ } }
  }
}

/* 관리자·편집기에서 한 번 — 캐시를 무시하고 지금 바로 연동한다 */
function reserveSyncNow(actor) {
  return reserveSyncNotes_({ force: true, actor: normText(actor) || '관리자' });
}

/* ═══════════ 예약현황 — 지난 날짜 줄 자동 숨김 (2026-12-18 지시) ═══════════
   예약현황에서 오늘(KST) 이전 날짜 줄을 **지우지 않고 숨긴다**(sheet.hideRows).
   · 값은 그대로 남는다 — 숨긴 줄도 getDataRange·getLastRow 에 들어오므로 앱·서버가 읽는 줄 번호와
     값이 전과 같다. 앱의 「지난 예약 N건 보기」·통계·기록이 그대로 살아 있고, appendRow 는 계속 맨 아래에 붙는다.
   · 헤더(1행)와 오늘·앞으로 날짜 줄은 건드리지 않는다. 이미 숨긴 줄은 isRowHiddenByUser 로 걸러
     다시 숨기지 않는다(불필요한 API 호출 방지). 이어지는 줄은 한 덩이로 hideRows.
   · 매일 04:10 전후 시간 기반 트리거(reserveHideInstallTrigger 가 등록) + pushTick 의 하루 한 번 호출.
     실제로 훑는 것은 하루 한 번(캐시 reserve.hide.at.v1) — opts.force 로 지금 바로.
   · 날짜 칸은 '2026-12-18' 같은 글자와 진짜 날짜 값을 모두 읽는다. */
var RESERVE_HIDE_CACHE = 'reserve.hide.at.v1';

function reserveHidePastRows_(opts) {
  opts = opts || {};
  var today = kstToday();
  var out = { ok: true, today: today, scanned: 0, hidden: 0, already: 0, ranges: [], cached: false };
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (errC) { cache = null; }
  if (!opts.force && cache) {
    try { if (cache.get(RESERVE_HIDE_CACHE) === today) { out.cached = true; return out; } } catch (errC2) { /* 그냥 진행 */ }
  }
  var sh = reserveSheet_(), last = sh.getLastRow(), i, k, y, iso, hid, start = 0, end = 0, runs = [];
  if (last < 2) {
    if (cache) { try { cache.put(RESERVE_HIDE_CACHE, today, 21600); } catch (errP0) { /* 무시 */ } }
    return out;
  }
  var vals = sh.getRange(2, 1, last - 1, 1).getValues();
  var past = [], row;
  for (i = 0; i < vals.length; i++) {
    y = vals[i] ? vals[i][0] : '';
    iso = '';
    if (y && Object.prototype.toString.call(y) === '[object Date]') {
      try { iso = Utilities.formatDate(y, 'Asia/Seoul', 'yyyy-MM-dd'); } catch (errD) { iso = ''; }
    } else iso = adminDateIso_(y);
    if (!iso || iso >= today) continue;          /* 날짜가 없거나 오늘·앞으로 — 그대로 둔다 */
    past.push(i + 2);
    out.scanned++;
  }
  for (k = 0; k < past.length; k++) {
    row = past[k];
    hid = false;
    try { hid = !!sh.isRowHiddenByUser(row); } catch (errH) { hid = false; }
    if (hid) {                                    /* 이미 숨은 줄 — 건너뛰고 이어지는 덩이를 끊는다 */
      out.already++;
      if (end) { runs.push([start, end]); start = 0; end = 0; }
      continue;
    }
    if (end && row === end + 1) { end = row; }
    else { if (end) runs.push([start, end]); start = row; end = row; }
  }
  if (end) runs.push([start, end]);
  for (k = 0; k < runs.length; k++) {
    try {
      sh.hideRows(runs[k][0], runs[k][1] - runs[k][0] + 1);
      out.hidden += runs[k][1] - runs[k][0] + 1;
      out.ranges.push(runs[k][0] + (runs[k][1] > runs[k][0] ? '-' + runs[k][1] : ''));
    } catch (errH2) { /* 한 덩이를 못 숨겨도 나머지는 그대로 */ }
  }
  if (out.hidden) {
    try {
      SpreadsheetApp.flush();
      appendLog(SpreadsheetApp.openById(SHEET_ID), normText(opts.actor) || '시스템',
        '예약현황 지난 줄 숨김', RESERVE_TAB,
        out.hidden + '줄 숨김(' + out.ranges.join(', ') + ') — 오늘(' + today + ') 이전 날짜');
    } catch (errL) { /* 기록 때문에 숨김이 실패하지 않게 */ }
  }
  if (cache) { try { cache.put(RESERVE_HIDE_CACHE, today, 21600); } catch (errP) { /* 무시 */ } }
  return out;
}

/* 트리거가 부르는 함수(매일 04:10) — 하루 한 번(캐시) 지난 줄을 숨기고, 지난달력 백업도 돌린다 (v48) */
function reserveHidePastRows() {
  var r = reserveHidePastRows_({ actor: '일일 자동' });
  try { r.pastCalBackup = syncPastCalendarBackup_({ actor: '일일 자동' }); }
  catch (errPB) { r.pastCalBackup = { ok: false, error: String(errPB) }; }
  return r;
}

/* 편집기에서 한 번 — 캐시를 무시하고 지금 바로 지난 줄을 숨긴다(설치 직후 확인용) */
function reserveHideNow() {
  return reserveHidePastRows_({ force: true, actor: '관리자' });
}

/* pushTick 안전망 — 04:10 트리거가 놓쳤을 때 한 번 더. 새벽 5시(한국)가 지난 뒤에만 부른다
   (자정 직후에 지운 줄이 사라지지 않게, 그리고 트리거가 했으면 캐시로 건너뛰게).
   v48 — 지난달력 백업도 여기서 하루 한 번 확인한다(그날 이미 했으면 캐시로 건너뛴다). */
function reserveHideSafety_() {
  var k = new Date(Date.now() + 9 * 3600 * 1000);
  if (k.getUTCHours() < 5) return { ok: true, beforeDawn: true };
  var r = reserveHidePastRows_({ actor: '안전망' });
  try { r.pastCalBackup = syncPastCalendarBackup_({ actor: '안전망' }); }
  catch (errPB) { r.pastCalBackup = { ok: false, error: String(errPB) }; }
  return r;
}

/* 편집기에서 한 번 — 매일 04:10(프로젝트 시간대) 지난 줄 숨김 트리거를 건다.
   같은 함수 트리거가 이미 있으면 지우고 새로 하나만 남긴다(중복 실행 방지). */
function reserveHideInstallTrigger() {
  var name = 'reserveHidePastRows', trs = ScriptApp.getProjectTriggers(), i, removed = 0, others = [];
  for (i = 0; i < trs.length; i++) {
    try {
      if (trs[i].getHandlerFunction && trs[i].getHandlerFunction() === name) { ScriptApp.deleteTrigger(trs[i]); removed++; }
      else others.push(trs[i].getHandlerFunction());
    } catch (err) { /* 하나를 못 지워도 나머지는 그대로 */ }
  }
  var tz = 'Asia/Seoul';
  try { tz = Session.getScriptTimeZone() || tz; } catch (errZ) { /* 그대로 */ }
  ScriptApp.newTrigger(name).timeBased().atHour(4).nearMinute(10).everyDays(1).create();
  return { ok: true, handler: name, at: '04:10', timeZone: tz, removed: removed, others: others };
}

/* ═══════════ 예약현황 등록·수정 일시 (J~M열) ═══════════
   기존 A~I열(날짜·구분·시간·이용자·출발·도착·차량·비고·상태)은 손대지 않고 오른쪽에 네 칸을 더한다.
     J 등록일시(KST YYYY-MM-DD HH:mm) · K 등록자(직책) · L 수정일시 · M 수정자
   · 앱에서 예약을 넣을 때 등록일시·등록자를 적는다. 수정·배차넣기는 등록 칸을 그대로 두고 수정 칸만 새로 적는다.
   · 예전에 있던 줄(메타 칸이 비어 있음)은 수정해도 등록 일시를 지어내지 않는다.
   · 머리글 칸이 없으면 reserveMetaEnsure_ 가 머리글만 붙인다(데이터 줄 A~I 는 그대로). */
function reserveMetaEnsure_(sh) {
  if (!sh) return false;
  try {
    var cur = sh.getRange(1, RESERVE_META_COL0, 1, RESERVE_META_HEAD.length).getValues()[0] || [];
    var ok = true, i;
    for (i = 0; i < RESERVE_META_HEAD.length; i++) if (normText(cur[i]) !== RESERVE_META_HEAD[i]) ok = false;
    if (ok) return false;
    sh.getRange(1, RESERVE_META_COL0, 1, RESERVE_META_HEAD.length).setValues([RESERVE_META_HEAD])
      .setFontWeight('bold').setBackground('#EDF3FF').setFontFamily('Malgun Gothic').setHorizontalAlignment('center');
    var ws = [116, 64, 116, 64];
    for (i = 0; i < ws.length; i++) { try { sh.setColumnWidth(RESERVE_META_COL0 + i, ws[i]); } catch (errW) {} }
    try { sh.getRange(2, RESERVE_META_COL0, Math.max(1, sh.getMaxRows() - 1), RESERVE_META_HEAD.length).setNumberFormat('@'); } catch (errF) {}
    return true;
  } catch (err) { return false; }
}

/* 머리글 이름으로 등록·수정 칸 위치 찾기(0-based). 없으면 정해 둔 자리(J~M) */
function reserveMetaCols_(head) {
  var out = { at: RESERVE_META_COL0 - 1, by: RESERVE_META_COL0, mat: RESERVE_META_COL0 + 1, mby: RESERVE_META_COL0 + 2 }, i, v;
  for (i = 0; i < (head || []).length; i++) {
    v = normText(head[i]).replace(/\s+/g, '');
    if (v === '등록일시') out.at = i;
    else if (v === '등록자') out.by = i;
    else if (v === '수정일시') out.mat = i;
    else if (v === '수정자') out.mby = i;
  }
  return out;
}

/* 그 줄의 J~M칸(등록일시·등록자·수정일시·수정자)을 적는다 */
function reserveMetaWrite_(sh, row1, at, by, mat, mby) {
  try {
    sh.getRange(row1, RESERVE_META_COL0, 1, RESERVE_META_HEAD.length)
      .setValues([[at || '', by || '', mat || '', mby || '']]);
    return true;
  } catch (err) { return false; }
}

function reserveRows_(sh) {
  var grid = sh.getDataRange().getDisplayValues(), out = [], r, row, o;
  var mc = reserveMetaCols_(grid[0] || []);
  for (r = 1; r < grid.length; r++) {
    row = grid[r] || [];
    o = {
      row: r + 1,
      date: adminDateIso_(row[0]) || normText(row[0]),
      kind: reserveKind_(row[1], row[4], row[5]),
      kindRaw: normText(row[1]),          /* 시트에 적힌 그대로 — 자동 정정(reserveKindFixRows_)이 이 값을 본다 */
      time: reserveTime_(row[2]) || normText(row[2]),
      name: normText(row[3]), from: normText(row[4]), to: normText(row[5]),
      veh: normText(row[6]) || '미정', memo: normText(row[7]), status: normText(row[8]) || '예약',
      regAt: normText(row[mc.at]), regBy: normText(row[mc.by]),
      modAt: normText(row[mc.mat]), modBy: normText(row[mc.mby])
    };
    if (!o.date && !o.name) continue;
    if (o.kind === '관내' && (inPlaceHit_(o.from) || inPlaceHit_(o.to))) {
      var ev = eungwangVeh_(o.date);
      if (ev && (!o.veh || o.veh === '미정')) o.eplan = ev;   /* 은광학교 요일 담당 — 앱이 '○○ 예정'으로 보여 준다 */
    }
    out.push(o);
  }
  return out;
}

/* 탭 목록을 읽을 때 하루 한 번 — 예약현황 탭이 없으면 만든다(앱이 다른 탭처럼 읽을 수 있도록) */
var RESERVE_ENSURE_CACHE = 'reserve.ensure.v1';
function reserveEnsureOnce_() {
  var cache = null;
  try { cache = CacheService.getScriptCache(); } catch (err) { cache = null; }
  if (cache && cache.get(RESERVE_ENSURE_CACHE)) return false;
  var sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(RESERVE_TAB);
  if (!sh) reserveSheet_();
  if (cache) { try { cache.put(RESERVE_ENSURE_CACHE, '1', 21600); } catch (err2) {} }
  return !sh;
}

function reserveLoad() {
  try { reserveSyncNotes_({}); } catch (errS) { /* 연동이 실패해도 목록은 그대로 준다 */ }
  var sh = reserveSheet_();
  var rows = reserveRows_(sh);
  try { SpreadsheetApp.flush(); } catch (err) { /* 그대로 */ }
  return { ok: true, tab: RESERVE_TAB, rows: rows };
}

/* 예약 줄 찾기 — row(1부터)가 있으면 그 줄, 없으면 (날짜·시간·이용자)로 */
function reserveFind_(rows, b) {
  var rowNo = parseInt(b && b.row, 10) || 0, i;
  if (rowNo >= 2) {
    for (i = 0; i < rows.length; i++) if (rows[i].row === rowNo) return rows[i];
  }
  var md = adminDateIso_(b && b.matchDate) || adminDateIso_(b && b.date) || normText(b && b.matchDate),
      mt = reserveTime_(b && b.matchTime) || normText(b && b.matchTime),
      mn = normKey(b && b.matchName) || normKey(b && b.name);
  for (i = 0; i < rows.length; i++) {
    if (md && rows[i].date !== md) continue;
    if (mt && rows[i].time !== mt) continue;
    if (mn && normKey(rows[i].name) !== mn) continue;
    if (md || mt || mn) return rows[i];
  }
  return null;
}

function reserveValues_(b, old) {
  var date = adminDateIso_(b && b.date) || (old ? old.date : '');
  var from = normText(b && b.from), to = normText(b && b.to);
  var kind = reserveKind_(b && b.kind, from || (old ? old.from : ''), to || (old ? old.to : ''));
  return [
    date, kind, reserveTime_(b && b.time) || normText(b && b.time),
    normText(b && b.name) || (old ? old.name : ''), from, to,
    normText(b && b.veh) || (b && b.veh === '' ? '미정' : (old ? old.veh : '미정')),
    normText(b && b.memo), normText(b && b.status) || (old ? old.status : '예약')
  ];
}

/* 차량 담당의 다른 이름 — 3439 담당 김주임이 곧 김재성 님이다(웹 index.html 의 DRV_ALIAS 와 같은 표).
   달력에는 '김재성연차'·'김재성 연차'로 적히므로, 3439 연차를 볼 때는 두 이름을 모두 담당 이름으로 본다.
   (차량 목록이 어느 쪽 이름을 주더라도 둘 다 인식하도록 별칭에 둘을 모두 적는다) */
var DRV_ALIAS = { '3439': ['김주임', '김재성'] };

/* 그 차량 담당으로 인정하는 이름들(공백 뺀 형태) — 목록의 담당 이름 + 위 다른 이름, 중복 없이 */
function drvNames_(no, drv) {
  var out = [], extra = DRV_ALIAS[String(no == null ? '' : no)] || [], i;
  function add(x) {
    x = normText(x).replace(/\s+/g, '');
    if (x && out.indexOf(x) < 0) out.push(x);
  }
  add(drv);
  for (i = 0; i < extra.length; i++) add(extra[i]);
  return out;
}

/* 그 달력 줄이 이 차량 담당(다른 이름 포함)의 연차인가 — 이름이 줄 안에 그대로 있어야 한다.
   웹 index.html 의 drvLeaveHit 과 같은 규칙: 공백 무시, 이름→줄 방향만 본다.
   (줄→이름 역방향까지 보면 '주임 연차' 같은 짧은 이름이 '김주임'에 걸려 오탐이 난다) */
function drvLeaveHit_(no, drv, label) {
  var lab = normText(label).replace(/\s+/g, ''), names = drvNames_(no, drv), i;
  for (i = 0; i < names.length; i++) if (lab.indexOf(names[i]) >= 0) return true;
  return false;
}

/* 그 달력 줄이 연차·휴가인가 — 웹 index.html calKindOf 의 'lv' 와 같은 낱말 */
function calIsLeave_(text) {
  return /연차|휴가|반차|병가|월차|대체휴무/.test(normText(text));
}

/* 그 날짜에 차량 담당(박대리·김팀장·김주임…) 연차가 있는지 → ['3329 박대리', …]
   앱(index.html drvLeaves)과 같은 규칙 — 담당 이름과 그 차량의 다른 이름(3439 의 김재성)만 보고,
   담당이 아닌 직원의 연차는 장거리를 막지 않는다. */
function reserveDriverLeaves_(iso) {
  var s = String(iso || ''), y = parseInt(s.slice(0, 4), 10), m = parseInt(s.slice(5, 7), 10), d = parseInt(s.slice(8, 10), 10);
  if (!y || !m || !d) return [];
  var f = null;
  try { f = calTabForMonth(y, m); } catch (err) { f = null; }
  if (!f) return [];
  var ent = calDayEntries(f.grid), labels = ent[String(d)] || [], out = [], veh, i, k, drv;
  if (!labels.length) return [];
  veh = vehiclesLoad();
  for (k = 0; k < veh.length; k++) {
    drv = normText(veh[k].driver);
    if (!drv) continue;
    for (i = 0; i < labels.length; i++) {
      if (!calIsLeave_(labels[i])) continue;
      if (drvLeaveHit_(veh[k].no, drv, labels[i])) { out.push(veh[k].no + ' ' + drv); break; }
    }
  }
  return out;
}
function reserveApply(b) {
  var op = normText(b && b.op), sh, rows, hit, actor = normText(b && b.actor);
  if (op === 'add') {
    var date = adminDateIso_(b && b.date);
    if (!date) return { ok: false, error: 'date' };
    if (!normText(b && b.name)) return { ok: false, error: 'name' };
    var vals0 = reserveValues_(b, null);
    if (vals0[1] === '장거리') {
      var lvAdd = reserveDriverLeaves_(date);
      if (lvAdd.length) return { ok: false, error: 'leave_long', leave: lvAdd, date: date };
    }
    sh = reserveSheet_();
    reserveMetaEnsure_(sh);
    rows = reserveRows_(sh);
    var dup = null, i;
    for (i = 0; i < rows.length; i++) {
      if (rows[i].date === date && normKey(rows[i].name) === normKey(b && b.name) &&
          rows[i].time === (reserveTime_(b && b.time) || '')) dup = rows[i];
    }
    if (dup) return { ok: true, op: op, exists: true, row: dup.row, rows: reserveRows_(sh) };
    var vals = vals0;
    sh.appendRow(vals);
    var newRow = sh.getLastRow(), regAt = stampMinute_(), regBy = actor || '';
    reserveMetaWrite_(sh, newRow, regAt, regBy, '', '');
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '예약 추가', date, reserveLine_(vals));
    return { ok: true, op: op, row: newRow, vals: vals, regAt: regAt, regBy: regBy, rows: reserveRows_(sh) };
  }
  if (op === 'edit') {
    sh = reserveSheet_();
    reserveMetaEnsure_(sh);
    rows = reserveRows_(sh);
    hit = reserveFind_(rows, b);
    if (!hit) return { ok: false, error: 'row not found (edit)' };
    var nv = reserveValues_(b, hit);
    if (nv[1] === '장거리') {
      var lvEdit = reserveDriverLeaves_(nv[0]);
      if (lvEdit.length) return { ok: false, error: 'leave_long', leave: lvEdit, date: nv[0] };
    }
    sh.getRange(hit.row, 1, 1, RESERVE_HEAD.length).setValues([nv]);
    /* 등록일시·등록자(최초)는 그대로 두고 수정일시·수정자만 새로 적는다 */
    var modAt = stampMinute_();
    reserveMetaWrite_(sh, hit.row, hit.regAt || '', hit.regBy || '', modAt, actor || '');
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '예약 수정', nv[0], reserveLine_(nv));
    return { ok: true, op: op, row: hit.row, vals: nv, regAt: hit.regAt || '', regBy: hit.regBy || '',
      modAt: modAt, modBy: actor || '', rows: reserveRows_(sh) };
  }
  if (op === 'del') {
    sh = reserveSheet_();
    rows = reserveRows_(sh);
    hit = reserveFind_(rows, b);
    if (!hit) return { ok: true, op: op, note: 'row not found (already gone)', rows: rows };
    var old = [hit.date, hit.kind, hit.time, hit.name, hit.from, hit.to, hit.veh, hit.memo, hit.status];
    sh.deleteRow(hit.row);
    try { reserveAppDelAdd_(hit.date, hit.name, hit.time); } catch (errAD) { /* 못 적어도 삭제는 그대로 */ }
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '예약 삭제', hit.date, reserveLine_(old));
    return { ok: true, op: op, row: hit.row, deleted: old, rows: reserveRows_(sh) };
  }
  if (op === 'dispatch') {
    sh = reserveSheet_();
    reserveMetaEnsure_(sh);
    rows = reserveRows_(sh);
    hit = reserveFind_(rows, b);
    if (!hit) return { ok: false, error: 'row not found (dispatch)' };
    var veh = normText(b && b.veh).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(veh)) return { ok: false, error: 'vehicle' };
    var iso = hit.date;
    if (!iso) return { ok: false, error: 'date' };
    var add = sheetAdd({ date: iso, actor: actor });
    if (!add || !add.ok) return { ok: false, error: (add && add.error) || 'sheet_add' };
    var route = [hit.from, hit.to].filter(function (x) { return !!x; }).join(' - ');
    var res = applyDispatch({ op: 'add', tab: add.tab, veh: veh, name: hit.name, time: hit.time, route: route, actor: actor });
    if (!res || !res.ok) return { ok: false, error: (res && res.error) || 'dispatch' };
    var upd = [hit.date, hit.kind, hit.time, hit.name, hit.from, hit.to, veh, hit.memo, '배차완료'];
    sh.getRange(hit.row, 1, 1, RESERVE_HEAD.length).setValues([upd]);
    var dmodAt = stampMinute_();
    reserveMetaWrite_(sh, hit.row, hit.regAt || '', hit.regBy || '', dmodAt, actor || '');
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '예약→배차', add.tab, reserveLine_(upd));
    return { ok: true, op: op, row: hit.row, tab: add.tab, created: !!add.created, dispatch: res,
      note: res.note || '', vals: upd, regAt: hit.regAt || '', regBy: hit.regBy || '', modAt: dmodAt, modBy: actor || '',
      rows: reserveRows_(sh) };
  }
  return { ok: false, error: 'op' };
}

function reserveLine_(vals) {
  var parts = [];
  for (var i = 0; i < vals.length; i++) if (normText(vals[i])) parts.push(normText(vals[i]));
  return parts.join(' · ');
}

/* ═══════════ 이용자 연락처 쓰기 (시각회원 입력셀 · 이용자 입력셀) ═══════════
   앱의 연락처 화면에서 이용자를 추가·수정·삭제한다.
   두 탭 모두 A=성명 B=전화번호 C=주소 로 같다. 보호자 번호는 B 칸에 둘째 줄
   `010-1234-5678(보호자)` 로 적는다(시트에 원래 쓰던 표기 그대로 — 열을 새로 만들지 않는다).
   · 시트를 읽어 사람 줄을 찾아 고치므로, 탭에 사람이 늘거나 줄어도 그대로 따라간다. */

var CONTACT_DEFAULT_TAB = '시각회원 입력셀';

function contactSheet_(tabName) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var nm = normText(tabName);
  var sh = nm ? ss.getSheetByName(nm) : null;
  if (!sh) sh = ss.getSheetByName(CONTACT_DEFAULT_TAB);
  if (!sh) {
    var shs = ss.getSheets(), i;
    for (i = 0; i < shs.length; i++) if (shs[i].getName().indexOf('입력셀') >= 0) { sh = shs[i]; break; }
  }
  return sh;
}

function contactPhoneCell_(own, guardian) {
  var o = normText(own), g = normText(guardian);
  if (!g) return o;
  return (o ? o + '\n' : '') + g + '(보호자)';
}

function contactFind_(grid, name) {
  var want = normKey(name), r, nm;
  for (r = 0; r < grid.length; r++) {
    nm = normText((grid[r] || [])[0]);
    if (!nm || nm.indexOf('성명') === 0) continue;
    if (normKey(nm) === want) return r;
  }
  return -1;
}

function contactApply(b) {
  var op = normText(b && b.op), actor = normText(b && b.actor);
  var sh = contactSheet_(b && b.tab);
  if (!sh) return { ok: false, error: 'sheet not found' };
  var grid = sh.getDataRange().getDisplayValues();
  var name = normText(b && b.name), was = normText(b && b.matchName) || name;
  if (!name) return { ok: false, error: 'name' };

  if (op === 'add') {
    if (contactFind_(grid, name) >= 0) return { ok: false, error: 'already exists' };
    var last = 1, r;
    for (r = 0; r < grid.length; r++) {
      if (normText((grid[r] || [])[0]) && normText((grid[r] || [])[0]).indexOf('성명') !== 0) last = r + 1;
    }
    var row1 = Math.max(last + 1, 2);
    var addr = normText(b && b.addr);
    sh.getRange(row1, 1, 1, 3).setValues([[name, contactPhoneCell_(b && b.phone, b && b.guardian), addr]]);
    if (normText(b && b.area)) sh.getRange(row1, 4).setValue(normText(b && b.area));
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '연락처 추가', sh.getName(), name + (addr ? ' · ' + addr : ''));
    return { ok: true, op: op, tab: sh.getName(), row: row1, name: name };
  }
  var at = contactFind_(grid, was);
  if (at < 0) return { ok: false, error: 'row not found (' + op + ')' };
  if (op === 'edit') {
    var cur = grid[at] || [];
    var phone = (b && b.phone != null && normText(b.phone) !== '') ? b.phone : normText(cur[1]).split('\n')[0];
    var guard = (b && b.guardian != null) ? b.guardian : '';
    var addr2 = (b && b.addr != null && normText(b.addr) !== '') ? b.addr : normText(cur[2]);
    sh.getRange(at + 1, 1, 1, 3).setValues([[name, contactPhoneCell_(phone, guard), addr2]]);
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '연락처 수정', sh.getName(), was + (was !== name ? ' → ' + name : ''));
    return { ok: true, op: op, tab: sh.getName(), row: at + 1, name: name };
  }
  if (op === 'del') {
    sh.deleteRow(at + 1);
    SpreadsheetApp.flush();
    appendLog(SpreadsheetApp.openById(SHEET_ID), actor, '연락처 삭제', sh.getName(), was);
    return { ok: true, op: op, tab: sh.getName(), deleted: was };
  }
  return { ok: false, error: 'op' };
}

/* ═══════════ 관리자 월별·연간 보고 (?action=admin_month / ?action=admin_year) ═══════════
   · admin_month&month=YYYY-MM — 그 달의 모든 배차 줄(날짜·차량·시간·이름·구간), 차량별·이용자별 건수,
     관내/장거리 비율, 전월 대비, 달력의 연차·행사, 활동기록(그 달)을 한 번에. 감사 증빙 .xlsx 도 이 자료로 만든다.
   · admin_year&year=YYYY — 1~12월 월별 총 건수·차량별 건수. 2026년 12월은 수집 시작 달이라
     2027년부터 본격 결산으로 안내한다(응답에 startYear:2027). */

function monthRuns_(month) {
  var idx = statIndexLoad(), dates = idx.dates, i, k, r, out = [], snap, runs;
  for (i = 0; i < dates.length; i++) {
    if (String(dates[i]).slice(0, 7) !== month) continue;
    snap = statSnapLoad(dates[i]);
    if (!snap) continue;
    var vv = snap.v || {};
    for (k in vv) {
      if (!vv.hasOwnProperty(k)) continue;
      runs = vv[k] || [];
      for (r = 0; r < runs.length; r++) {
        out.push({ date: dates[i], veh: k, time: normTime(runs[r] && runs[r][0]) || normText(runs[r] && runs[r][0]),
          name: normText(runs[r] && runs[r][1]), route: normText(runs[r] && runs[r][2]) });
      }
    }
  }
  out.sort(function (a, b) {
    if (a.date !== b.date) return a.date < b.date ? -1 : 1;
    if (a.veh !== b.veh) return a.veh < b.veh ? -1 : 1;
    return a.time < b.time ? -1 : (a.time > b.time ? 1 : 0);
  });
  return out;
}

function monthTotal_(month) {
  var runs = monthRuns_(month);
  return runs.length;
}

function adminMonth(p) {
  var month = normText(p && p.month);
  if (!/^\d{4}-\d{2}$/.test(month)) month = kstToday().slice(0, 7);
  var runs = monthRuns_(month), i, veh = {}, people = {}, order = [], po = [], inN = 0, outN = 0, r;
  for (i = 0; i < runs.length; i++) {
    r = runs[i];
    veh[r.veh] = (veh[r.veh] || 0) + 1;
    if (longPlaceHit_(r.route)) outN++; else inN++;
    var nm = normKey(r.name);
    if (!nm) continue;
    if (!people.hasOwnProperty(nm)) { people[nm] = { n: 0, v: {} }; order.push(nm); }
    people[nm].n += 1;
    people[nm].v[r.veh] = (people[nm].v[r.veh] || 0) + 1;
  }
  for (i = 0; i < order.length; i++) po.push([order[i], people[order[i]].n, statVehSlots(people[order[i]].v)]);
  po.sort(function (a, b) { return b[1] !== a[1] ? b[1] - a[1] : (a[0] < b[0] ? -1 : 1); });

  /* 그 달의 달력 일정 (연차·행사·출장) */
  var y = parseInt(month.slice(0, 4), 10), mo = parseInt(month.slice(5, 7), 10);
  var cal = [], calTab = '';
  var cs = calTabForMonth(y, mo);
  if (cs) {
    calTab = cs.tab;
    var ent = calDayEntries(cs.grid), dk = [], kk, j, list;
    for (kk in ent) if (ent.hasOwnProperty(kk)) dk.push(parseInt(kk, 10));
    dk.sort(function (a, b) { return a - b; });
    for (i = 0; i < dk.length; i++) {
      list = ent[dk[i]] || [];
      for (j = 0; j < list.length; j++) cal.push({ date: isoOfDate(y, mo, dk[i]), text: list[j] });
    }
  }

  /* 활동기록 — 그 달의 시트 활동기록 */
  var act = [];
  try {
    var lg = SpreadsheetApp.openById(SHEET_ID).getSheetByName(LOG_TAB);
    if (lg) {
      var g = lg.getDataRange().getDisplayValues();
      for (i = Math.max(1, g.length - 500); i < g.length; i++) {
        var row = g[i] || [];
        if (String(normText(row[0])).slice(0, 7) !== month) continue;
        act.push({ t: normText(row[0]), who: normText(row[1]), kind: normText(row[2]), where: normText(row[3]), detail: normText(row[4]) });
      }
      act.reverse();
    }
  } catch (errA) { /* 기록을 못 읽어도 보고서는 준다 */ }

  var prev = month.slice(0, 7);
  var py = y, pm = mo - 1;
  if (pm < 1) { pm = 12; py -= 1; }
  prev = py + '-' + isoPad2(pm);

  var idx = statIndexLoad();
  return { ok: true, month: month, total: runs.length, veh: statVehSlots(veh), people: po,
    inout: { in: inN, out: outN }, prevMonth: prev, prevTotal: monthTotal_(prev),
    runs: runs, calendar: cal, calTab: calTab, activity: act,
    source: { dates: idx.dates.length, latest: idx.dates.length ? idx.dates[idx.dates.length - 1] : '' } };
}

function adminYear(p) {
  var year = parseInt(normText(p && p.year), 10);
  if (!(year >= 2020 && year <= 2100)) year = parseInt(kstToday().slice(0, 4), 10);
  var idx = statIndexLoad(), dates = idx.dates, i, months = [], m, veh, k, snap, vv, no, runs, r;
  for (m = 1; m <= 12; m++) months.push({ m: m, month: year + '-' + isoPad2(m), total: 0, veh: {} });
  for (i = 0; i < dates.length; i++) {
    if (String(dates[i]).slice(0, 4) !== String(year)) continue;
    m = parseInt(String(dates[i]).slice(5, 7), 10);
    if (!(m >= 1 && m <= 12)) continue;
    snap = statSnapLoad(dates[i]);
    if (!snap) continue;
    vv = snap.v || {};
    for (k in vv) {
      if (!vv.hasOwnProperty(k)) continue;
      runs = vv[k] || [];
      months[m - 1].veh[k] = (months[m - 1].veh[k] || 0) + runs.length;
      months[m - 1].total += runs.length;
    }
  }
  var order = vehicleNumbers(), total = 0, has = false;
  for (i = 0; i < months.length; i++) {
    months[i].veh = statVehSlots(months[i].veh);
    total += months[i].total;
    if (months[i].total) has = true;
  }
  return { ok: true, year: year, startYear: 2027, note: '2026년 12월은 수집 시작 달입니다 — 2027년부터 1~12월 결산이 쌓입니다.',
    months: months, total: total, vehicles: order, has: has, source: { dates: dates.length } };
}

/* ═══════════ 배차 스냅샷 (stats.snap.v1.<날짜>) ═══════════
   시트에서 날짜 탭이 지워져도 통계를 낼 수 있게, 배차 탭을 읽거나(read) 배차를 쓰면(add/edit/del)
   그 날짜의 배차 목록을 스크립트 속성에 남긴다. 모양:
     {"d":"2026-12-14","tab":"12-14","at":"2026-12-13 13:40:00","n":13,
      "v":{"3329":[["09:05","김금숙","구교 주공 - 우리병원"], …], …}}
   크기는 stats.index.v1 이 날짜별로 들고 있어, 한도(STAT_BUDGET)를 넘으면 오래된 날짜부터 지운다. */

function isoPad2(n) { return (n < 10 ? '0' : '') + n; }

function isoOfDate(y, m, d) {
  return y + '-' + isoPad2(m) + '-' + isoPad2(d);
}

/* 한국 시간 오늘 (YYYY-MM-DD) */
function kstToday() {
  var d = new Date(Date.now() + 9 * 3600 * 1000);
  return d.getUTCFullYear() + '-' + isoPad2(d.getUTCMonth() + 1) + '-' + isoPad2(d.getUTCDate());
}

/* 연도가 없는 '12-14'·'12월 14일' 에 연도를 붙인다 — 오늘에서 가장 가까운 해 */
function inferYearNear(month, day) {
  var t = kstToday(), ty = parseInt(t.slice(0, 4), 10);
  var tm = parseInt(t.slice(5, 7), 10), td = parseInt(t.slice(8, 10), 10);
  var base = Date.UTC(ty, tm - 1, td), best = null, i, y, probe, dist;
  var ys = [ty - 1, ty, ty + 1];
  for (i = 0; i < ys.length; i++) {
    y = ys[i];
    probe = new Date(Date.UTC(y, month - 1, day));
    if (probe.getUTCMonth() !== month - 1 || probe.getUTCDate() !== day) continue;
    dist = Math.abs(probe.getTime() - base);
    if (best === null || dist < best[0]) best = [dist, y];
  }
  return best ? best[1] : ty;
}

/* 탭 이름에 적힌 날짜 — '12-14' · '12/10' · '12.15' · '12월 14일' (달력 탭 이름은 안 걸린다) */
function dateFromTabName(name) {
  var s = normText(name), re = /(\d{1,2})\s*[-\/.월]\s*(\d{1,2})\s*일?/g, m;
  while ((m = re.exec(s))) {
    var mo = parseInt(m[1], 10), dd = parseInt(m[2], 10);
    if (!(mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31)) continue;
    var probe = new Date(Date.UTC(2000, mo - 1, dd));
    if (probe.getUTCMonth() !== mo - 1 || probe.getUTCDate() !== dd) continue;
    return isoOfDate(inferYearNear(mo, dd), mo, dd);
  }
  return '';
}

/* 표 안의 제목('12월 14일 (월)')에서 날짜 — 연도는 가장 가까운 해 */
function dateFromTitle(grid) {
  var r, c, row, m, v;
  for (r = 0; r < Math.min(8, grid.length); r++) {
    row = grid[r] || [];
    for (c = 0; c < row.length; c++) {
      v = normText(row[c]);
      if (!v) continue;
      m = /(\d{1,2})\s*월\s*(\d{1,2})\s*일/.exec(v);
      if (!m) continue;
      var mo = parseInt(m[1], 10), dd = parseInt(m[2], 10);
      if (!(mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31)) continue;
      return isoOfDate(inferYearNear(mo, dd), mo, dd);
    }
  }
  return '';
}

/* 차량 번호가 2개 이상 있는 머리 행(배차 탭인지 판별) */
function gridVehHeader(grid) {
  var r, c, row, cols;
  for (r = 0; r < Math.min(8, grid.length); r++) {
    row = grid[r] || [];
    cols = [];
    for (c = 0; c < row.length; c++) if (isVehCell(row[c])) cols.push(c);
    if (cols.length >= 2) return { row: r, cols: cols };
  }
  return null;
}

function statSnapFromGrid(tabName, grid) {
  var hv = gridVehHeader(grid);
  if (!hv) return null;
  var v = {}, i, r, c, no, cur, sub, name, time, route, n = 0;
  for (i = 0; i < hv.cols.length; i++) {
    c = hv.cols[i];
    no = normText(grid[hv.row][c]).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(no)) continue;
    cur = no;
    if (!v[cur]) v[cur] = [];
    for (r = hv.row + 1; r < grid.length; r++) {
      sub = vehReplaceNo_((grid[r] || [])[c + 1]);
      if (sub) {                            /* 대체 차량 표기(5330 등) — 이 줄부터 이 블록은 대체 차량 것 */
        if (sub !== cur) cur = sub;
        if (!v[cur]) v[cur] = [];
        continue;
      }
      name = clipText((grid[r] || [])[c], 24);
      if (isCancelText((grid[r] || [])[c + 1]) || isCancelText((grid[r] || [])[c + 2])) continue;   /* 취소 건(시간 칸 또는 목적지 칸)은 운행 기록·통계에 세지 않는다 */
      time = normTime((grid[r] || [])[c + 1]);
      route = clipText((grid[r] || [])[c + 2], 60);
      if (!name && !time && !route) continue;
      if (!time) continue;                  /* 시간이 없는 줄은 전달사항 메모다 */
      v[cur].push([time, name, route]);
      n++;
      if (v[cur].length >= STAT_RUN_MAX) break;
    }
  }
  return { d: '', tab: normText(tabName), at: stampNow(), n: n, v: v };
}

function statIndexLoad() {
  var out = { v: 2, dates: [], size: {}, total: 0 };
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(STAT_IDX);
    if (!raw) return out;
    var o = JSON.parse(raw), i, ds, sz;
    if (Object.prototype.toString.call(o) === '[object Array]') {
      for (i = 0; i < o.length; i++) if (normText(o[i])) out.dates.push(normText(o[i]));
      out.dates.sort();
      return out;                        /* 옛 모양 — 크기는 다음 저장 때 다시 잰다 */
    }
    ds = (o && o.dates) ? o.dates : [];
    sz = (o && o.size) ? o.size : {};
    for (i = 0; i < ds.length; i++) if (normText(ds[i])) out.dates.push(normText(ds[i]));
    out.dates.sort();
    out.size = sz;
    out.total = parseInt(o && o.total, 10) || 0;
  } catch (err) { /* 빈 인덱스로 시작 */ }
  return out;
}

function statDrop(date, idx, props) {
  try { props.deleteProperty(STAT_PROP + date); } catch (err) { /* 이미 없음 */ }
  delete idx.size[date];
  var at = idx.dates.indexOf(date);
  if (at >= 0) idx.dates.splice(at, 1);
}

/* 날짜 수·전체 크기를 한도 안으로 — 오래된 날짜부터 지운다 */
function statPrune(idx, props) {
  var guard = 0;
  while (idx.dates.length > STAT_KEEP_DAYS && idx.dates.length && guard < 500) {
    guard++;
    statDrop(idx.dates[0], idx, props);
  }
  var total = 0, k, keep = {}, i;
  for (k in idx.size) if (idx.size.hasOwnProperty(k)) total += Number(idx.size[k]) || 0;
  guard = 0;
  while (total > STAT_BUDGET && idx.dates.length > 1 && guard < 500) {
    guard++;
    var d = idx.dates[0];
    total -= Number(idx.size[d]) || 0;
    statDrop(d, idx, props);
  }
  for (i = 0; i < idx.dates.length; i++) keep[idx.dates[i]] = Number(idx.size[idx.dates[i]]) || 0;
  idx.size = keep;
}

function statIndexSave(idx) {
  var total = 0, k;
  for (k in idx.size) if (idx.size.hasOwnProperty(k)) total += Number(idx.size[k]) || 0;
  idx.total = total;
  try {
    PropertiesService.getScriptProperties().setProperty(STAT_IDX,
      JSON.stringify({ v: 2, dates: idx.dates, size: idx.size, total: total }));
  } catch (err) { /* 한도 초과 — 다음 저장에서 다시 줄인다 */ }
}

/* 배차 탭 하나를 스냅샷으로 — 배차 탭이 아니거나 날짜를 못 읽으면 아무 것도 하지 않는다.
   바뀐 것이 없으면 속성을 다시 쓰지 않는다(5초 폴링마다 쓰지 않게). */
function statMaybeSave(tabName, grid) {
  if (!grid || !grid.length) return false;
  /* 날짜 탭만 — 탭 이름에 날짜가 있어야 한다(사본·달력·명부는 이름에 날짜가 없다). */
  var date = dateFromTabName(tabName);
  if (!date) return false;
  if (normText(tabName).indexOf('사본') >= 0) return false;   /* 복사해 둔 작업용 탭은 그 날짜의 정본이 아니다 */
  if (!gridVehHeader(grid)) return false;
  var snap = statSnapFromGrid(tabName, grid);
  if (!snap || !snap.n) return false;          /* 배차가 0건인 날은 스냅샷을 만들지 않는다 */
  snap.d = date;
  var raw = JSON.stringify(snap);
  var props = PropertiesService.getScriptProperties();
  var key = STAT_PROP + date;
  var old = null;
  try { old = props.getProperty(key); } catch (err) { old = null; }
  if (old === raw) return false;
  props.setProperty(key, raw);
  var idx = statIndexLoad();
  idx.size[date] = raw.length;
  if (idx.dates.indexOf(date) < 0) idx.dates.push(date);
  idx.dates.sort();
  statPrune(idx, props);
  statIndexSave(idx);
  return true;
}

function statSnapLoad(date) {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(STAT_PROP + date);
    if (!raw) return null;
    var o = JSON.parse(raw);
    return (o && o.v) ? o : null;
  } catch (err) { return null; }
}

/* 배차가 0건이거나 사라진 날짜의 스냅샷은 인덱스에서 지운다(통계 달 목록이 지저분해지지 않게) */
function statCleanStale() {
  var idx = statIndexLoad(), props = PropertiesService.getScriptProperties();
  var drop = [], i, snap;
  for (i = 0; i < idx.dates.length; i++) {
    snap = statSnapLoad(idx.dates[i]);
    if (!snap || !snap.n) drop.push(idx.dates[i]);
  }
  for (i = 0; i < drop.length; i++) statDrop(drop[i], idx, props);
  if (drop.length) statIndexSave(idx);
  return drop.length;
}

/* 살아 있는 날짜 탭을 모두 스냅샷으로 — 관리자 '시트 지금 동기화'와 매일 1회 트리거가 쓴다 */
function syncAllSnapshots() {
  try { statCleanStale(); } catch (err0) { /* 청소 실패는 무시하고 저장으로 */ }
  var names = tabNames(), saved = [], i, nm, grid;
  for (i = 0; i < names.length; i++) {
    nm = names[i];
    if (!dateFromTabName(nm)) continue;
    try { grid = tabGrid(nm); } catch (err) { continue; }
    if (!grid) continue;
    if (statMaybeSave(nm, grid)) saved.push(nm);
  }
  var idx = statIndexLoad();
  return { ok: true, saved: saved.length, tabs: saved, dates: idx.dates.length,
    latest: idx.dates.length ? idx.dates[idx.dates.length - 1] : '' };
}

/* 매일 새벽 3시에 살아 있는 배차 탭을 스냅샷으로 남기는 트리거 (편집기에서 한 번 실행) */
function setupDailySync() {
  try {
    var all = ScriptApp.getProjectTriggers(), i;
    for (i = 0; i < all.length; i++) {
      if (all[i].getHandlerFunction && all[i].getHandlerFunction() === 'syncAllSnapshots') {
        return { ok: true, existing: true };
      }
    }
    ScriptApp.newTrigger('syncAllSnapshots').timeBased().atHour(3).everyDays(1).create();
    return { ok: true, created: true };
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 편집기 전용 — 통계 스냅샷을 모두 지운다(잘못 쌓였을 때). 지운 뒤 관리자 화면의 `시트 지금 동기화` 로
   살아 있는 날짜 탭을 다시 채운다. 지워진 날짜 탭의 기록도 함께 사라지므로 정말 필요할 때만 쓴다. */
function resetStatsSnapshots() {
  var props = PropertiesService.getScriptProperties();
  var idx = statIndexLoad(), i;
  for (i = 0; i < idx.dates.length; i++) {
    try { props.deleteProperty(STAT_PROP + idx.dates[i]); } catch (err) {}
  }
  try { props.deleteProperty(STAT_IDX); } catch (err2) {}
  return { ok: true, cleared: idx.dates.length };
}

/* ═══════════ 달력 일정 작성자 (cal.owners.v1) ═══════════
   시트의 달력 칸에는 글자만 그대로 두고(서식 유지), 누가 적었는지는 스크립트 속성에 따로 남긴다.
     {"2026-12-16|김주임 연차": "김주임", …}
   · 앱에서 추가하면 그 직책이 작성자, 수정하면 새 글 키로 작성자를 옮기고, 지우면 키도 지운다.
   · 작성자가 기록된 일정은 본인(그 직책) 또는 관리자만 수정·삭제할 수 있다(doPost 에서 거부).
   · 시트에 원래 있던 일정(작성자 없음)은 예전처럼 누구나 고칠 수 있다. */

function calOwnersLoad() {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(CALOWN_PROP);
    if (!raw) return {};
    var o = JSON.parse(raw);
    return (o && typeof o === 'object') ? o : {};
  } catch (err) { return {}; }
}

function calOwnersSave(map) {
  try {
    var keys = [], k, i;
    for (k in map) if (map.hasOwnProperty(k)) keys.push(k);
    if (keys.length > CALOWN_MAX) {                /* 너무 많으면 오래된 것부터 지운다 */
      for (i = 0; i < keys.length - CALOWN_MAX; i++) delete map[keys[i]];
    }
    PropertiesService.getScriptProperties().setProperty(CALOWN_PROP, JSON.stringify(map));
    return true;
  } catch (err) { return false; }
}

/* ═══════════ 달력 일정 등록·수정 일시 (cal.meta.v1.YYYY-MM) ═══════════
   시트 달력 칸에는 글자만 그대로 두고(셀 모양·파서 그대로), 앱에서 적은 일정의 등록 일시(KST)와
   직책, 고친 적이 있으면 마지막 수정 일시·직책을 스크립트 속성에 따로 남긴다.
     {"2026-12-25|박대리연차": {"at":"2026-12-25 11:52","by":"대리","mat":"2026-12-25 13:01","mby":"대리"}, …}
   · 키는 cal.owners.v1 과 같다 — 'YYYY-MM-DD|공백을 뺀 글'(calOwnerKey).
   · 속성 값 한도(9KB)를 넘지 않게 달(YYYY-MM)마다 속성 하나로 나눠 담는다.
   · 수정해도 at·by(최초 등록)는 그대로 두고 mat·mby 만 새로 적는다.
   · 예전부터 시트에 있던 일정(기록 없음)은 수정해도 최초 등록 일시를 지어내지 않는다(at 없음). */

/* 지금 시각 KST 'YYYY-MM-DD HH:mm' — 등록·수정 일시 표기 */
function stampMinute_() { return String(stampNow()).slice(0, 16); }

function calMetaProp_(iso) { return CALMETA_PREFIX + String(iso || '').slice(0, 7); }
function calMetaKey_(iso, text) { return String(iso || '') + '|' + normKey(text); }

/* 모든 달의 등록·수정 일시를 한 덩어리로 — 앱 GET ?action=cal_owners 응답의 meta */
function calMetaLoadAll_() {
  var out = {}, props = {}, k, m, kk;
  try { props = PropertiesService.getScriptProperties().getProperties() || {}; } catch (err) { props = {}; }
  for (k in props) {
    if (!props.hasOwnProperty(k) || k.indexOf(CALMETA_PREFIX) !== 0) continue;
    try { m = JSON.parse(props[k]) || {}; } catch (err2) { m = {}; }
    for (kk in m) if (m.hasOwnProperty(kk)) out[kk] = m[kk];
  }
  return out;
}

function calMetaGet_(iso, text) {
  try {
    var raw = PropertiesService.getScriptProperties().getProperty(calMetaProp_(iso));
    if (!raw) return null;
    var m = JSON.parse(raw) || {};
    return m[calMetaKey_(iso, text)] || null;
  } catch (err) { return null; }
}

function calMetaPut_(iso, text, rec) {
  try {
    var props = PropertiesService.getScriptProperties(), k = calMetaProp_(iso), m = {};
    var raw = props.getProperty(k);
    if (raw) { try { m = JSON.parse(raw) || {}; } catch (e0) { m = {}; } }
    m[calMetaKey_(iso, text)] = rec;
    props.setProperty(k, JSON.stringify(m));
    return true;
  } catch (err) { return false; }
}

function calMetaDel_(iso, text) {
  try {
    var props = PropertiesService.getScriptProperties(), k = calMetaProp_(iso);
    var raw = props.getProperty(k);
    if (!raw) return false;
    var m = JSON.parse(raw) || {}, kk = calMetaKey_(iso, text), x, empty = true;
    if (!m.hasOwnProperty(kk)) return false;
    delete m[kk];
    for (x in m) if (m.hasOwnProperty(x)) { empty = false; break; }
    if (empty) props.deleteProperty(k); else props.setProperty(k, JSON.stringify(m));
    return true;
  } catch (err) { return false; }
}

/* 빈 칸은 빼고 담는다 — {at,by,mat,mby} */
function calMetaRec_(o) {
  var r = {};
  if (o && o.at) r.at = normText(o.at);
  if (o && o.by) r.by = normText(o.by);
  if (o && o.mat) r.mat = normText(o.mat);
  if (o && o.mby) r.mby = normText(o.mby);
  return r;
}

/* 그 달력 탭의 연도 — 제목의 '2026년', 없으면 탭 이름의 '27년', 그래도 없으면 가장 가까운 해 */
function calYearOf(grid, tabName, month) {
  var t = titleYearMonth(grid);
  if (t && t.y) return t.y;
  var m = /(\d{2,4})\s*년/.exec(normText(tabName));
  if (m) {
    var y = parseInt(m[1], 10);
    return y < 100 ? 2000 + y : y;
  }
  return inferYearNear(month || 1, 15);
}

/* 작성자 키 — 'YYYY-MM-DD|공백을 뺀 글' (앱도 같은 규칙으로 만든다) */
function calOwnerKey(grid, tabName, month, day, text) {
  var mo = parseInt(month, 10);
  if (!(mo >= 1 && mo <= 12)) { var t = titleYearMonth(grid); mo = t ? t.m : 1; }
  return isoOfDate(calYearOf(grid, tabName, mo), mo, parseInt(day, 10) || 1) + '|' + normKey(text);
}

/* ═══════════ 달력 탭 읽기 (연차 집계) ═══════════ */

/* 표 위쪽의 '2026년 12월' */
function titleYearMonth(grid) {
  var r, c, row, m, v;
  for (r = 0; r < Math.min(6, grid.length); r++) {
    row = grid[r] || [];
    for (c = 0; c < row.length; c++) {
      v = normText(row[c]);
      if (!v) continue;
      m = /(\d{4})\s*년\s*(\d{1,2})\s*월/.exec(v);
      if (m) return { y: parseInt(m[1], 10), m: parseInt(m[2], 10) };
    }
  }
  return null;
}

/* 달력 탭 이름의 '월' — '12월달력' → 12, '27년 01월' → 1 (모르면 0) */
function monthFromTabName(name) {
  var s = normText(name), m;
  m = /(\d{1,2})\s*월\s*달력/.exec(s);
  if (m) return parseInt(m[1], 10);
  m = /(?:\d{2,4})\s*년\s*(\d{1,2})\s*월/.exec(s);
  if (m) return parseInt(m[1], 10);
  m = /^(\d{1,2})\s*월$/.exec(s);
  if (m) return parseInt(m[1], 10);
  return 0;
}

/* 그 달의 달력 탭 그리드 — 제목의 연·월이 맞는 탭을 먼저, 없으면 이름의 월로 */
function calTabForMonth(year, month) {
  var names = tabNames(), i, nm, grid, t, best = null, byName = null;
  for (i = 0; i < names.length; i++) {
    nm = names[i];
    if (nm.indexOf('달력') < 0 && monthFromTabName(nm) !== month) continue;
    try { grid = tabGrid(nm); } catch (err) { continue; }
    if (!grid || !grid.length) continue;
    if (findCalHeader(grid) < 0) continue;
    t = titleYearMonth(grid);
    if (t && t.y === year && t.m === month) return { tab: nm, grid: grid };
    if (!byName && monthFromTabName(nm) === month) byName = { tab: nm, grid: grid };
  }
  return byName;
}

/* 달력 그리드 → {날짜: [그 칸의 글…]} */
function calDayEntries(grid) {
  var hdr = findCalHeader(grid);
  if (hdr < 0) return {};
  var weeks = calWeeks(grid, hdr), out = {}, i, j, w, end, r, v, nu;
  for (i = 0; i < weeks.length; i++) {
    w = weeks[i];
    end = (i + 1 < weeks.length) ? weeks[i + 1].row : grid.length;
    for (j = 0; j < w.nums.length; j++) {
      nu = w.nums[j];
      var list = [];
      for (r = w.row + 1; r < end; r++) {
        v = normText((grid[r] || [])[nu.col]);
        if (!v || v === '📝 공지사항') continue;
        if (list.indexOf(v) < 0) list.push(v);
      }
      if (list.length) out[nu.day] = list;
    }
  }
  return out;
}

/* 연차 칸에서 사람 이름 — '박대리 연차' → '박대리', '김주임, 위주임 연차' → 둘 */
function leaveNames(text) {
  var s = normText(text), parts, out = [], i, seg, toks;
  if (s.indexOf('연차') < 0) return out;
  parts = s.split(/[,、\/·]/);
  for (i = 0; i < parts.length; i++) {
    seg = parts[i];
    if (seg.indexOf('연차') < 0) continue;
    seg = seg.replace(/연차/g, ' ').replace(/[()[\]{}<>]/g, ' ')
      .replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
    toks = seg ? seg.split(' ') : [];
    out.push(toks.length ? toks[0].slice(0, 12) : '(이름 없음)');
  }
  return out;
}

/* ═══════════ 관리자 통계 (?action=admin_stats) ═══════════
   month=YYYY-MM (없으면 이번 달), sync=1 이면 먼저 살아 있는 날짜 탭을 모두 스냅샷으로.
   응답: {veh:{3329:n,…}, total, days:[[날짜,건수]…], people:[[이름,횟수,{차량:횟수}]…],
          leave:[[이름,횟수,[월/일…]]…], leaveTotal, leaveTab, months:[…], source:{dates,latest}}
   · people[2] 는 그 사람이 탄 차량별 횟수 — 스냅샷의 차량 칸(v)에서 그대로 세므로 과거 스냅샷도 된다.
     차량 3대(3329·5988·3439)는 0이어도 칸을 늘 만들어 내려준다(내려받는 CSV 열이 흔들리지 않게). */
/* 사람별 차량 횟수 칸 — 차량 3대는 0이어도 늘 넣는다(내려받는 CSV 열이 흔들리지 않게) */
function statVehSlots(obj) {
  var out = {}, order = vehicleNumbers(), i, k;
  for (i = 0; i < order.length; i++) out[order[i]] = parseInt(obj && obj[order[i]], 10) || 0;
  for (k in obj) {
    if (obj.hasOwnProperty(k) && !out.hasOwnProperty(k)) out[k] = parseInt(obj[k], 10) || 0;
  }
  return out;
}

function adminStats(p) {
  var res = { ok: true, month: '', months: [], veh: {}, total: 0, people: [], days: [],
    leave: [], leaveTotal: 0, leaveTab: '', leaveNote: '', source: { dates: 0, latest: '' } };
  if (normText(p && p.sync) === '1' || normText(p && p.sync) === 'true') {
    try { res.sync = syncAllSnapshots(); } catch (err) { res.sync = { ok: false, error: String(err) }; }
  }
  var idx = statIndexLoad(), dates = idx.dates, i, m, d, seen = {};
  res.source = { dates: dates.length, latest: dates.length ? dates[dates.length - 1] : '' };
  var months = [];
  for (i = dates.length - 1; i >= 0; i--) {
    m = String(dates[i]).slice(0, 7);
    if (/^\d{4}-\d{2}$/.test(m) && !seen[m]) { seen[m] = 1; months.push(m); }
  }
  var nowM = kstToday().slice(0, 7);
  if (!seen[nowM]) months.unshift(nowM);
  months.sort();
  months.reverse();
  res.months = months;
  var month = normText(p && p.month);
  if (!/^\d{4}-\d{2}$/.test(month)) month = nowM;
  res.month = month;

  var veh = {}, people = {}, order = [], days = [], total = 0, no, k, r, nm;
  /* 사람별로 {n:횟수, v:{차량:횟수}} 를 모은다 */
  for (i = 0; i < dates.length; i++) {
    d = dates[i];
    if (String(d).slice(0, 7) !== month) continue;
    var snap = statSnapLoad(d);
    if (!snap) continue;
    var vv = snap.v || {}, dayN = 0;
    for (k in vv) {
      if (!vv.hasOwnProperty(k)) continue;
      var runs = vv[k] || [];
      veh[k] = (veh[k] || 0) + runs.length;
      dayN += runs.length;
      total += runs.length;
      for (r = 0; r < runs.length; r++) {
        nm = normText(runs[r] && runs[r][1]);
        if (!nm) continue;
        if (!people.hasOwnProperty(nm)) { people[nm] = { n: 0, v: {} }; order.push(nm); }
        people[nm].n += 1;
        people[nm].v[k] = (people[nm].v[k] || 0) + 1;
      }
    }
    days.push([d, dayN]);
  }
  days.sort(function (a, b) { return a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0); });
  var pl = [], i2;
  for (i2 = 0; i2 < order.length; i2++) pl.push([order[i2], people[order[i2]].n, statVehSlots(people[order[i2]].v)]);
  pl.sort(function (a, b) {
    if (b[1] !== a[1]) return b[1] - a[1];
    return a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0);
  });
  res.veh = statVehSlots(veh);   /* 모든 차량을 0건이라도 칸으로 — 앱 차량 탭과 같은 순서 */
  res.total = total;
  res.days = days;
  res.people = pl;

  var y = parseInt(month.slice(0, 4), 10), mo = parseInt(month.slice(5, 7), 10);
  var cal = calTabForMonth(y, mo);
  if (!cal) {
    res.leaveNote = '이 달 달력 탭이 없습니다';
    return res;
  }
  res.leaveTab = cal.tab;
  var ent = calDayEntries(cal.grid), lv = {}, lorder = [], dayKeys = [], kk;
  for (kk in ent) if (ent.hasOwnProperty(kk)) dayKeys.push(parseInt(kk, 10));
  dayKeys.sort(function (a, b) { return a - b; });
  for (i = 0; i < dayKeys.length; i++) {
    var list = ent[dayKeys[i]] || [], j, names, n3, who;
    for (j = 0; j < list.length; j++) {
      names = leaveNames(list[j]);
      for (n3 = 0; n3 < names.length; n3++) {
        who = names[n3];
        if (!who || who === '(이름 없음)') continue;
        if (!lv.hasOwnProperty(who)) { lv[who] = []; lorder.push(who); }
        lv[who].push(isoPad2(mo) + '/' + isoPad2(dayKeys[i]));
        res.leaveTotal += 1;
      }
    }
  }
  var ll = [], i3;
  for (i3 = 0; i3 < lorder.length; i3++) ll.push([lorder[i3], lv[lorder[i3]].length, lv[lorder[i3]]]);
  ll.sort(function (a, b) {
    if (b[1] !== a[1]) return b[1] - a[1];
    return a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0);
  });
  res.leave = ll;
  return res;
}


/* ═══════════ 이용자별 배차 이용 통계 (?action=ride_stats) ═══════════
   연락처 화면이 숨긴 지난 날짜 탭까지 합쳐 '최근 이용 MM/DD · 총 N회' 와 '최근 배차 5건'을 보여 줄 때 쓴다.
   · 숨긴 지난 날짜 탭·지워진 탭의 배차는 스냅샷(stats.snap.v1.<날짜>)에서 센다.
   · 스냅샷이 없는 숨긴 날짜 탭은 그 탭을 직접 읽어 더한다(읽은 뒤 스냅샷으로도 남겨 둔다).
   · 지금 보이는 날짜 탭은 그 내용을 그대로 읽어 더한다(스냅샷보다 최신일 수 있다).
   · 같은 배차는 '날짜|시간|차량|이름' 키 하나로 센다 — 스냅샷과 탭이 겹쳐도 한 번만 센다.
   · 로그인한 직책이면 누구나 읽는다(관리자 전용 아님 — 연락처 화면이 쓰는 자료).
   응답: { ok:true, dates:[…], total, liveKeys:[…],
           people:{ '이름(공백 뺀 키)': { name, lastDate, totalCount,
                     recent:[{date, time, veh, route}, … 최대 5건(최신 날짜·늦은 시간부터)],
                     history:[{date, time, veh, route}, … 전체 배차 기록(최신 날짜·늦은 시간부터)] } }, … }
   · history — 연락처 검색의 '배차 기록 N' 목록이 숨긴 날짜 탭·스냅샷까지 포함해 전체 이력을
     보여 줄 때 쓴다(총 N회와 같은 수만큼 전부). recent 는 예전 화면 호환용 5건이다.
   · liveKeys — 지금 보이는 날짜 탭에서 센 배차 키 목록. 화면은 M.days 의 '오늘 이후' 기록을
     이 키와 대조해 이미 센 배차는 건너뛰고 새 배차만 더한다(중복 합산 방지). */

var RIDE_RECENT_MAX = 5;

/* 배차 한 줄의 중복 판정 키 — 날짜|시간|차량|이름 (화면 index.html 의 rideKeyOf 와 같은 모양) */
function rideKey_(date, veh, time, name) {
  return normText(date) + '|' + normTime(time) + '|' +
    normText(veh).replace(/\s+/g, '') + '|' + normKey(name);
}

function rideStatAdd_(st, date, veh, time, name, route, isLive) {
  date = normText(date);
  var nm = normKey(name);
  if (!nm || !date) return;
  var key = rideKey_(date, veh, time, name);
  if (isLive && !st.liveSeen[key]) { st.liveSeen[key] = 1; st.liveKeys.push(key); }
  if (st.seen[key]) return;
  st.seen[key] = 1;
  st.dates[date] = 1;
  var p = st.people[nm];
  if (!p) { p = st.people[nm] = { name: normText(name), lastDate: '', totalCount: 0, rides: [] }; }
  if (!p.name) p.name = normText(name);
  p.totalCount += 1;
  if (!p.lastDate || date > p.lastDate) p.lastDate = date;
  p.rides.push({ date: date, time: normTime(time) || normText(time), veh: normText(veh), route: normText(route) });
}

function rideStatsFromGrid_(st, date, grid, isLive) {
  if (!grid || !date) return;
  var s = statSnapFromGrid('__ride__', grid);
  if (!s || !s.v) return;
  var k, runs, r;
  for (k in s.v) {
    if (!s.v.hasOwnProperty(k)) continue;
    runs = s.v[k] || [];
    for (r = 0; r < runs.length; r++) {
      if (!runs[r]) continue;
      rideStatAdd_(st, date, k, runs[r][0], runs[r][1], runs[r][2], isLive);
    }
  }
}

function rideStats_() {
  var st = { people: {}, seen: {}, liveSeen: {}, liveKeys: [], dates: {} };
  var idx = statIndexLoad(), dates = idx.dates || [], i, d, snap, k, vv, runs, r;
  var ss = null, shs = [], nm, hid, dt, grid;
  var visTabs = [], hidTabs = [], visDate = {}, snapDate = {};
  try { ss = SpreadsheetApp.openById(SHEET_ID); shs = ss.getSheets(); } catch (err) { shs = []; }
  for (i = 0; i < shs.length; i++) {
    nm = shs[i].getName();
    if (sheetProtected_(nm)) continue;
    dt = dateFromTabName(nm);
    if (!dt) continue;
    hid = false;
    try { hid = (typeof shs[i].isSheetHidden === 'function') ? !!shs[i].isSheetHidden() : false; } catch (errH) { hid = false; }
    if (hid) hidTabs.push({ nm: nm, date: dt, sh: shs[i] });
    else { visTabs.push({ nm: nm, date: dt }); visDate[dt] = 1; }
  }
  /* 지난스케줄(앱연동)·지난달력 백업 보관 시트의 날짜 탭도 숨긴 날짜 탭처럼 본다 (스냅샷이 있으면 1)에서 이미 셌다) */
  var arcBooksR = [];
  try { arcBooksR = pastBooks_(); } catch (errArcR) { arcBooksR = []; }
  for (var abR = 0; abR < arcBooksR.length; abR++) {
    var ashR = null;
    try { ashR = arcBooksR[abR].getSheets(); } catch (errABR) { ashR = null; }
    if (!ashR) continue;
    var rnm, rdt;
    for (i = 0; i < ashR.length; i++) {
      rnm = ashR[i].getName();
      if (sheetProtected_(rnm)) continue;
      rdt = dateFromTabName(rnm);
      if (!rdt) continue;
      hidTabs.push({ nm: rnm, date: rdt, sh: ashR[i], arc: 1 });
    }
  }
  /* 1) 스냅샷 — 지금 보이는 날짜 탭이 아닌 날짜(숨긴 지난 날짜·지워진 탭)만. 보이는 날짜는 아래 3)에서 최신 내용으로 센다. */
  for (i = 0; i < dates.length; i++) {
    d = normText(dates[i]);
    if (!d || visDate[d]) continue;
    snapDate[d] = 1;
    snap = statSnapLoad(d);
    if (!snap || !snap.v) continue;
    vv = snap.v;
    for (k in vv) {
      if (!vv.hasOwnProperty(k)) continue;
      runs = vv[k] || [];
      for (r = 0; r < runs.length; r++) {
        if (!runs[r]) continue;
        rideStatAdd_(st, d, k, runs[r][0], runs[r][1], runs[r][2], false);
      }
    }
  }
  /* 2) 숨긴 날짜 탭 — 스냅샷이 없는 탭만 직접 읽어 더한다(스냅샷이 있으면 1)에서 이미 셌다) */
  for (i = 0; i < hidTabs.length; i++) {
    d = hidTabs[i].date;
    if (visDate[d] || snapDate[d]) continue;
    grid = null;
    try { grid = hidTabs[i].sh ? hidTabs[i].sh.getDataRange().getDisplayValues() : tabGrid(hidTabs[i].nm); } catch (errG) { grid = null; }
    if (!grid) continue;
    snapDate[d] = 1;
    rideStatsFromGrid_(st, d, grid, false);
    try { statMaybeSave(hidTabs[i].nm, grid); } catch (errS) { /* 저장 실패해도 이번 응답에는 이미 셌다 */ }
  }
  /* 3) 지금 보이는 날짜 탭 — 최신 내용을 그대로 읽어 더하고, 그 배차 키를 liveKeys 에 남긴다 */
  for (i = 0; i < visTabs.length; i++) {
    d = visTabs[i].date;
    grid = null;
    try { grid = tabGrid(visTabs[i].nm); } catch (errV) { grid = null; }
    if (!grid) continue;
    rideStatsFromGrid_(st, d, grid, true);
    try { statMaybeSave(visTabs[i].nm, grid); } catch (errS2) { /* 스냅샷 갱신 실패는 응답에 영향 없음 */ }
  }
  /* 사람별 최근 5건 — 최신 날짜부터, 같은 날은 늦은 시간부터 */
  function timeOrd_(t) {
    var s = normTime(t);
    return s || '00:00';
  }
  var people = {}, names = [], nk, p, rides, total = 0;
  for (nk in st.people) if (st.people.hasOwnProperty(nk)) names.push(nk);
  names.sort();
  for (i = 0; i < names.length; i++) {
    nk = names[i]; p = st.people[nk]; rides = p.rides || [];
    rides.sort(function (a, b) {
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      var ta = timeOrd_(a.time), tb = timeOrd_(b.time);
      if (ta !== tb) return ta < tb ? 1 : -1;
      if (a.veh !== b.veh) return a.veh < b.veh ? -1 : 1;
      return 0;
    });
    p.recent = rides.slice(0, RIDE_RECENT_MAX);
    p.history = rides;
    delete p.rides;
    people[nk] = p;
    total += p.totalCount;
  }
  var ds = [], dd;
  for (dd in st.dates) if (st.dates.hasOwnProperty(dd)) ds.push(dd);
  ds.sort();
  return { ok: true, dates: ds, total: total, liveKeys: st.liveKeys, people: people,
    source: { dates: dates.length, tabs: shs.length, latest: ds.length ? ds[ds.length - 1] : '' } };
}

/* ═══════════ 달력 시트 규격 통일 · 자동 생성 (v15) ═══════════
   사용자 요청: "달력시트는 니가 자동으로 만들고 규격화 시켜줘 사이즈가 재각각이네 같은규격으로
   해주고 빨간날 공휴일 니가 알아서 연동시키고 빨간숫자로 보이게 해줘"
   · 모든 달력 탭(10월달력 · 11월달력 · 12월달력 · 27년 01월 · 새로 만드는 달)의
     열 너비 · 행 높이 · 글꼴 · 정렬을 CAL_SPEC 하나로 맞춘다(적힌 일정 글은 건드리지 않는다).
   · 날짜 숫자 색 — 일요일과 법정공휴일(대체공휴일 포함)은 빨강, 토요일은 파랑, 평일은 검정.
     공휴일 이름은 날짜 칸 수식이 '공휴일' 탭에서 찾아 붙이므로 스크립트는 색만 칠한다.
   · ensureCalendarSheet(year, month) — 그 달 달력 탭이 없으면 표준 규격으로 새로 만들고,
     있으면 규격만 다시 맞춘다. 만들 때도 날짜 칸은 수식(=DAY(...)&공휴일 이름)으로 넣는다.
   · 앱이 탭 목록(?action=tabs)을 읽을 때 이번 달·다음 달을 자동으로 준비한다(6시간에 한 번).
   · 관리자 화면 [달력 시트] → POST {action:'calendar', op:'ensure', year, month}
   · 편집기에서 installCalendarTrigger() 를 한 번 실행하면 매일 한 번 다음 달을 준비한다. */

var HOLIDAY_TAB = '공휴일';
var CAL_ENSURE_CACHE = 'cal.ensure.v1';

/* 표준 규격 — 이 값 하나로 모든 달력 탭을 맞춘다(단위 px) */
var CAL_SPEC = {
  wD: 160,                                       /* 일~토 7열 모두 같은 너비 */
  h1: 12, h2: 40, h3: 30, h4: 8, h5: 34,         /* 행: 빈줄 / 제목 / 연도·월 / 빈줄 / 요일 */
  hD: 30, hDay: 25,                              /* 날짜 숫자 행 / 일정 칸 행(2행씩 병합) */
  font: 'Malgun Gothic',
  red: '#d93025', blue: '#1a73e8', ink: '#202124', grey: '#5f6368',
  sun: '#c00000', sat: '#1f4e78', dark: '#37474f',
  sunBg: '#fdf7f6', satBg: '#f4f8fd', gold: '#e6ce73',
  line: '#cbd0d6', dot: '#e0e4e8'
};

var CAL_NOTE = '※ 노란색 칸에 연도와 월을 넣으면 이 탭의 달력·공휴일 이름이 바로 바뀝니다. 일정은 날짜 칸 아래 빈 줄에 적으세요.';

/* 내장 공휴일(2025~2027) — '공휴일' 탭을 읽지 못해도 색을 칠할 수 있게 두는 최소 목록.
   탭에 같은 날짜가 있으면 탭의 이름이 이긴다(임시공휴일 등은 탭에만 있다). */
var CAL_HOLIDAYS = {
  '2025-01-01': '신정', '2025-01-27': '임시공휴일', '2025-01-28': '설날연휴', '2025-01-29': '설날',
  '2025-01-30': '설날연휴', '2025-03-01': '삼일절', '2025-03-03': '대체공휴일(삼일절)',
  '2025-05-05': '어린이날·부처님오신날', '2025-05-06': '대체공휴일', '2025-06-06': '현충일',
  '2025-08-15': '광복절', '2025-10-03': '개천절', '2025-10-05': '추석연휴', '2025-10-06': '추석',
  '2025-10-07': '추석연휴', '2025-10-08': '대체공휴일(추석)', '2025-10-09': '한글날',
  '2025-12-25': '크리스마스',
  '2026-01-01': '신정', '2026-02-16': '설날연휴', '2026-02-17': '설날', '2026-02-18': '설날연휴',
  '2026-03-01': '삼일절', '2026-03-02': '대체공휴일(삼일절)', '2026-05-01': '노동절',
  '2026-05-05': '어린이날', '2026-05-24': '부처님오신날', '2026-05-25': '대체공휴일(부처님오신날)',
  '2026-06-06': '현충일', '2026-07-17': '제헌절', '2026-08-15': '광복절',
  '2026-08-17': '대체공휴일(광복절)', '2026-09-24': '추석연휴', '2026-09-25': '추석',
  '2026-09-26': '추석연휴', '2026-10-03': '개천절', '2026-10-05': '대체공휴일(개천절)',
  '2026-10-09': '한글날', '2026-12-25': '크리스마스',
  '2027-01-01': '신정', '2027-02-06': '설날연휴', '2027-02-07': '설날', '2027-02-08': '설날연휴',
  '2027-02-09': '대체공휴일(설날)', '2027-03-01': '삼일절', '2027-05-01': '노동절',
  '2027-05-03': '대체공휴일(노동절)', '2027-05-05': '어린이날', '2027-05-13': '부처님오신날',
  '2027-06-06': '현충일', '2027-07-17': '제헌절', '2027-07-19': '대체공휴일(제헌절)',
  '2027-08-15': '광복절', '2027-08-16': '대체공휴일(광복절)', '2027-09-14': '추석연휴',
  '2027-09-15': '추석', '2027-09-16': '추석연휴', '2027-10-03': '개천절',
  '2027-10-04': '대체공휴일(개천절)', '2027-10-09': '한글날', '2027-10-11': '대체공휴일(한글날)',
  '2027-12-25': '크리스마스', '2027-12-27': '대체공휴일(크리스마스)'
};

/* '공휴일' 탭 → {'YYYY-MM-DD': 이름}. 탭이 없거나 비면 내장 목록 그대로. */
function calHolidayMap_() {
  var map = {}, k;
  for (k in CAL_HOLIDAYS) if (CAL_HOLIDAYS.hasOwnProperty(k)) map[k] = CAL_HOLIDAYS[k];
  try {
    var sh = findSheet(SpreadsheetApp.openById(SHEET_ID), HOLIDAY_TAB);
    if (!sh) return map;
    var g = sh.getDataRange().getDisplayValues(), r, d, n;
    for (r = 1; r < g.length; r++) {
      d = normText(g[r][0]); n = normText(g[r][1]);
      if (/^\d{4}-\d{2}-\d{2}$/.test(d) && n) map[d] = n;
    }
  } catch (err) {}
  return map;
}

/* 그 달 달력 탭의 이름 — 2026년(앱 시작 해)은 '12월달력', 2027년부터는 '27년 02월'.
   2026-12-18 (v38) 연도 전환 점검 — 예전에는 '올해'를 이름에 해를 쓰지 않았는데,
   해가 바뀌면 2027년 1월이 '1월달력' 이 되어 2028년 1월과 이름이 겹친다(그때 '(2028)' 을 붙이게 된다).
   그래서 2027년부터는 해를 이름에 박아 둔다 — 이미 쓰고 있는 '27년 01월'·'27년 02월' 과도 같은 규칙이다.
   (2026년 탭은 이미 만들어진 이름 그대로 두고, 다시 만들 때도 '12월달력' 으로 만든다) */
function calTabName_(year, month) {
  if (year <= 2026) return month + '월달력';
  var yy = String(year).slice(2);
  return yy + '년 ' + (month < 10 ? '0' + month : String(month)) + '월';
}

/* 탭 하나의 연·월 — 달력 탭이 아니면 null ('사본' 탭은 제외) */
/* 탭 이름만으로 연·월 — '27년 07월' → {y:2027, m:7}. 달력 탭 이름 규칙이 아니면 null. */
function calYearMonthFromName_(nm) {
  var s = normText(nm), m;
  if (!s || s.indexOf('사본') >= 0) return null;
  m = /(\d{4})\s*년\s*(\d{1,2})\s*월/.exec(s);
  if (m) return { y: parseInt(m[1], 10), m: parseInt(m[2], 10) };
  m = /^(\d{2})\s*년\s*(\d{1,2})\s*월/.exec(s);
  if (m) return { y: 2000 + parseInt(m[1], 10), m: parseInt(m[2], 10) };
  return null;
}

function calTabYearMonth_(sh) {
  var nm = sh.getName(), monthly, grid, t;
  if (nm.indexOf('사본') >= 0) return null;
  monthly = monthFromTabName(nm);
  if (nm.indexOf('달력') < 0 && !monthly) return null;
  try { grid = sh.getRange(1, 1, 6, 8).getDisplayValues(); } catch (err) { return null; }
  t = titleYearMonth(grid);
  if (t && t.y && t.m) return { y: t.y, m: t.m };
  if (monthly) return { y: calYearOf(grid, nm, monthly), m: monthly };
  return null;
}

/* 그 연·월의 달력 탭(없으면 null) */
function calSheetOfMonth_(ss, year, month) {
  var shs = ss.getSheets(), i, t;
  for (i = 0; i < shs.length; i++) {
    t = calTabYearMonth_(shs[i]);
    if (t && t.y === year && t.m === month) return shs[i];
  }
  return null;
}

/* 새 탭을 끼울 자리 — 같은 해 앞 달들 뒤(달력 탭 순서 유지) */
function calInsertIndex_(ss, year, month) {
  var shs = ss.getSheets(), i, t, key, want = year * 12 + month;
  var best = -1, bestKey = -1, lastCal = -1;
  for (i = 0; i < shs.length; i++) {
    t = calTabYearMonth_(shs[i]);
    if (!t) continue;
    lastCal = i;
    key = t.y * 12 + t.m;
    if (key < want && key > bestKey) { bestKey = key; best = i; }
  }
  if (best >= 0) return best + 1;
  return lastCal >= 0 ? lastCal + 1 : shs.length;
}

/* 날짜 칸 수식 — C3(연)·E3(월)에서 그 주 일요일을 기준으로 n번째 날.
   그 달이 아니면 "", 맞으면 '날짜' + ' 공휴일 이름'('공휴일' 탭에서 찾는다). */
function calDateFormula_(n) {
  var base = 'DATE($B$3,$D$3,1)-(WEEKDAY(DATE($B$3,$D$3,1),1)-1)+' + n;
  var tab = "'" + HOLIDAY_TAB + "'";
  return '=IF(MONTH(' + base + ')<>$D$3,"",DAY(' + base + ')&IFERROR(" "&INDEX(' + tab + '!$B:$B,MATCH(' + base + ',' + tab + '!$A:$A,0)),""))';
}

/* 새 달력 탭의 뼈대(값·수식·병합) — 5행 머리말 + 주마다 7행(날짜 1 + 일정 3칸×2행)
   A~G = 일~토. 비고 열과 오른쪽 공지 상자를 없앤 2026-12-14 정비 모양 그대로 만든다. */
function buildCalendarSheet_(sh, year, month) {
  var spec = CAL_SPEC;
  var dow = new Date(Date.UTC(year, month - 1, 1)).getUTCDay();
  var daysIn = new Date(Date.UTC(year, month, 0)).getUTCDate();
  var weeks = Math.ceil((dow + daysIn) / 7);
  var rows = 5 + weeks * 7;
  var vals = [], r, c, w, n, row, last, t, n2;

  for (r = 0; r < rows; r++) { row = []; for (c = 0; c < 7; c++) row.push(''); vals.push(row); }
  vals[1][0] = '=$B$3&"년 "&$D$3&"월 일정 및 예약 현황표"';
  vals[2][0] = '연도'; vals[2][1] = year; vals[2][2] = '월'; vals[2][3] = month;
  for (c = 0; c < 7; c++) vals[4][c] = CAL_WD[c];
  for (w = 0; w < weeks; w++) {
    for (c = 0; c < 7; c++) {
      n = w * 7 + c;
      if (n - dow + 1 >= 1 && n - dow + 1 <= daysIn) vals[5 + w * 7][c] = calDateFormula_(n);
    }
  }
  sh.getRange(1, 1, rows, 7).setValues(vals);
  last = rows;

  /* 병합 — 주마다 일정 3칸(2행씩), 제목 A2:G2 */
  for (w = 0; w < weeks; w++) {
    t = 6 + w * 7;
    for (c = 1; c <= 7; c++) {
      sh.getRange(t + 1, c, 2, 1).merge();
      sh.getRange(t + 3, c, 2, 1).merge();
      sh.getRange(t + 5, c, 2, 1).merge();
    }
  }
  sh.getRange(2, 1, 1, 7).merge();

  /* 열 너비·행 높이 */
  for (c = 1; c <= 7; c++) sh.setColumnWidth(c, spec.wD);
  sh.setRowHeight(1, spec.h1); sh.setRowHeight(2, spec.h2); sh.setRowHeight(3, spec.h3);
  sh.setRowHeight(4, spec.h4); sh.setRowHeight(5, spec.h5);
  for (w = 0; w < weeks; w++) {
    t = 6 + w * 7;
    sh.setRowHeight(t, spec.hD);
    for (r = t + 1; r <= t + 6; r++) sh.setRowHeight(r, spec.hDay);
  }

  /* 글꼴·정렬 */
  sh.getRange(1, 1, last, 7).setFontFamily(spec.font);
  sh.getRange(1, 1, last, 7).setVerticalAlignment('middle').setWrap(true);
  sh.getRange(2, 1, 1, 7).setFontSize(15).setFontWeight('bold').setFontColor(spec.ink)
    .setHorizontalAlignment('center').setVerticalAlignment('middle');
  sh.getRange(3, 1, 1, 1).setFontSize(10).setFontWeight('bold').setFontColor(spec.grey).setHorizontalAlignment('right');
  sh.getRange(3, 3, 1, 1).setFontSize(10).setFontWeight('bold').setFontColor(spec.grey).setHorizontalAlignment('right');
  sh.getRange(3, 2, 1, 1).setBackground(specYellow_()).setFontSize(12).setFontWeight('bold')
    .setFontColor(spec.ink).setHorizontalAlignment('center')
    .setBorder(true, true, true, true, null, null, spec.gold, SpreadsheetApp.BorderStyle.SOLID);
  sh.getRange(3, 4, 1, 1).setBackground(specYellow_()).setFontSize(12).setFontWeight('bold')
    .setFontColor(spec.ink).setHorizontalAlignment('center')
    .setBorder(true, true, true, true, null, null, spec.gold, SpreadsheetApp.BorderStyle.SOLID);

  /* 요일 머리말 */
  sh.getRange(5, 1, 1, 1).setBackground(spec.sun).setFontColor('#ffffff').setFontWeight('bold')
    .setFontSize(12).setHorizontalAlignment('center');
  sh.getRange(5, 2, 1, 5).setBackground(spec.dark).setFontColor('#ffffff').setFontWeight('bold')
    .setFontSize(12).setHorizontalAlignment('center');
  sh.getRange(5, 7, 1, 1).setBackground(spec.sat).setFontColor('#ffffff').setFontWeight('bold')
    .setFontSize(12).setHorizontalAlignment('center');

  /* 주말 열 옅은 바탕 + 일정 칸 글자 */
  sh.getRange(6, 1, last - 5, 1).setBackground(spec.sunBg);
  sh.getRange(6, 7, last - 5, 1).setBackground(spec.satBg);
  sh.getRange(6, 1, last - 5, 7).setFontSize(10).setFontColor('#333333').setHorizontalAlignment('center');

  /* 날짜 숫자 색 — 일 빨강 / 평일 검정 / 토 파랑 (굵게) */
  for (w = 0; w < weeks; w++) {
    t = 6 + w * 7;
    sh.getRange(t, 1, 1, 1).setFontColor(spec.red).setFontWeight('bold').setFontSize(11).setHorizontalAlignment('center');
    sh.getRange(t, 2, 1, 5).setFontColor(spec.ink).setFontWeight('bold').setFontSize(11).setHorizontalAlignment('center');
    sh.getRange(t, 7, 1, 1).setFontColor(spec.blue).setFontWeight('bold').setFontSize(11).setHorizontalAlignment('center');
  }

  /* 테두리 — 바깥·주 구분 진한 실선, 같은 날 안은 연한 점선 */
  sh.getRange(5, 1, last - 4, 7).setBorder(true, true, true, true, true, true, spec.line, SpreadsheetApp.BorderStyle.SOLID);
  sh.getRange(5, 1, last - 4, 7).setBorder(null, null, null, null, null, true, spec.dot, SpreadsheetApp.BorderStyle.DOTTED);
  sh.getRange(5, 1, last - 4, 7).setBorder(true, true, true, true, false, false, spec.dark, SpreadsheetApp.BorderStyle.SOLID_MEDIUM);
  for (w = 0; w < weeks; w++) {
    t = 6 + w * 7;
    if (w > 0) sh.getRange(t, 1, 1, 7).setBorder(true, null, null, null, null, null, spec.dark, SpreadsheetApp.BorderStyle.SOLID_MEDIUM);
    sh.getRange(t, 1, 1, 7).setBorder(null, null, true, null, null, null, spec.line, SpreadsheetApp.BorderStyle.SOLID);
  }
  sh.getRange(5, 1, 1, 7).setBorder(null, null, true, null, null, null, spec.dark, SpreadsheetApp.BorderStyle.SOLID_MEDIUM);

  /* 공휴일 이름이 붙은 날짜 숫자만 빨강 — 날짜 행에만 적용 */
  try {
    sh.setConditionalFormatRules([SpreadsheetApp.newConditionalFormatRule()
      .whenFormulaSatisfied('=AND(MOD(ROW()-6,7)=0,ISNUMBER(SEARCH(" ",$A6)))')
      .setFontColor(spec.red).setBold(true)
      .setRanges([sh.getRange(6, 1, last - 5, 7)])
      .build()]);
  } catch (errCF) { /* 조건부 서식은 없어도 동작한다 */ }

  sh.setFrozenRows(5);      /* 제목 병합을 가로지르는 열 고정은 구글이 거부하므로 열은 고정하지 않는다 */
  sh.setFrozenColumns(0);
  return { ok: true, weeks: weeks, rows: last };
}

function specYellow_() { return '#fff2cc'; }

/* 그 달의 주 행(우리가 만든 표준 규격에서 계산) — 날짜 칸이 수식이라 화면값을 못 읽을 때 쓴다 */
/* 그 달의 주 행(우리가 만든 표준 규격에서 계산) — 날짜 칸이 수식이라 화면값을 못 읽을 때 쓴다 */
function calWeeksFromYM_(grid, hdr, dow, daysIn, count) {
  var col0 = calDayCol0_(grid, hdr);
  if (col0 < 0) col0 = 0;
  var out = [], w, c, n, day, nums, rowsPer = 7;
  for (w = 0; w < count; w++) {
    nums = [];
    for (c = 0; c < 7; c++) {
      n = w * 7 + c;
      day = n - dow + 1;
      if (day >= 1 && day <= daysIn) nums.push({ row: hdr + 1 + w * rowsPer, col: col0 + c, day: day });
    }
    out.push({ row: hdr + 1 + w * rowsPer, nums: nums });
  }
  return out;
}

/* 규격 맞추기 — 열 너비·행 높이·글꼴·정렬·날짜 숫자 색(일요일·공휴일 빨강, 토요일 파랑)
   지금 모양(A~G = 일~토, 비고 없음)을 기준으로 맞춘다. 적힌 일정 글은 건드리지 않는다. */
function styleCalendarSheet_(sh, year, month) {
  var spec = CAL_SPEC, grid, hdr, weeks, t, y, mo, i, j, w, r, c, dow, daysIn, expect, col0, last;
  try { grid = sh.getDataRange().getDisplayValues(); } catch (err) { return { ok: false, error: String(err) }; }
  hdr = findCalHeader(grid);
  if (hdr < 0) return { ok: false, error: 'not a calendar tab' };
  col0 = calDayCol0_(grid, hdr);
  if (col0 < 0) col0 = 1;
  t = titleYearMonth(grid);
  y = parseInt(year, 10) || (t ? t.y : 0) || calYearOf(grid, sh.getName(), month);
  mo = parseInt(month, 10) || (t ? t.m : 0) || monthFromTabName(sh.getName());
  if (!(y && mo)) return { ok: false, error: 'year/month' };
  dow = new Date(Date.UTC(y, mo - 1, 1)).getUTCDay();
  daysIn = new Date(Date.UTC(y, mo, 0)).getUTCDate();
  expect = Math.ceil((dow + daysIn) / 7);
  weeks = calWeeks(grid, hdr);
  if (weeks.length !== expect) weeks = calWeeksFromYM_(grid, hdr, dow, daysIn, expect);
  last = grid.length;
  if (last < hdr + 1 + expect * 7) last = hdr + 1 + expect * 7;

  /* 1) 열 너비 — 일~토 7열을 전부 같게 */
  for (c = col0 + 1; c <= col0 + 7; c++) sh.setColumnWidth(c, spec.wD);

  /* 2) 행 높이 ─ 머리말·날짜 행·일정 칸 행을 탭마다 같은 값으로 */
  sh.setRowHeight(1, spec.h1); sh.setRowHeight(2, spec.h2); sh.setRowHeight(3, spec.h3);
  sh.setRowHeight(4, spec.h4); sh.setRowHeight(5, spec.h5);
  var dateRow = {};
  for (i = 0; i < weeks.length; i++) dateRow[weeks[i].row + 1] = true;
  for (r = 6; r <= last; r++) sh.setRowHeight(r, dateRow[r] ? spec.hD : spec.hDay);

  /* 3) 글꼴·정렬 */
  sh.getRange(1, col0 + 1, last, 7).setFontFamily(spec.font);
  sh.getRange(2, col0 + 1, 1, 7).setFontSize(15).setFontWeight('bold')
    .setFontColor(spec.ink).setHorizontalAlignment('center').setVerticalAlignment('middle');
  sh.getRange(5, col0 + 1, 1, 7).setFontSize(12).setFontWeight('bold')
    .setFontColor('#ffffff').setHorizontalAlignment('center').setVerticalAlignment('middle');
  for (i = 0; i < weeks.length; i++) {
    var top = weeks[i].row + 2;
    var bottom = (i + 1 < weeks.length) ? weeks[i + 1].row + 1 : last;
    if (bottom < top) continue;
    sh.getRange(top, col0 + 1, bottom - top + 1, 7).setFontSize(10)
      .setHorizontalAlignment('center').setVerticalAlignment('middle').setWrap(true);
  }

  /* 4) 날짜 숫자 색 — 일요일·공휴일 빨강, 토요일 파랑, 평일 검정(굵게) */
  var hol = calHolidayMap_(), nRed = 0, nBlue = 0;
  for (i = 0; i < weeks.length; i++) {
    w = weeks[i];
    for (j = 0; j < w.nums.length; j++) {
      var nu = w.nums[j], col = nu.col + 1, day = nu.day;
      var iso = isoOfDate(y, mo, day), hname = hol[iso] || '';
      var color = (nu.col === col0 || hname) ? spec.red : (nu.col === col0 + 6 ? spec.blue : spec.ink);
      if (color === spec.red) nRed++; else if (color === spec.blue) nBlue++;
      try {
        sh.getRange(nu.row + 1, col).setFontColor(color).setFontWeight('bold').setFontSize(11);
      } catch (err) {}
    }
  }
  return { ok: true, tab: sh.getName(), year: y, month: mo, weeks: weeks.length,
    red: nRed, blue: nBlue, col0: col0 };
}

/* 그 달 달력 탭을 준비한다 — 없으면 만들고, 있으면 규격만 맞춘다 */
function ensureCalendarSheet(year, month) {
  year = parseInt(year, 10); month = parseInt(month, 10);
  if (!(year >= 2000 && year <= 2100 && month >= 1 && month <= 12)) {
    return { ok: false, error: 'year/month' };
  }
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = calSheetOfMonth_(ss, year, month), created = false, name;
  if (!sh) {
    name = calTabName_(year, month);
    if (ss.getSheetByName(name)) name = name + ' (' + year + ')';
    sh = ss.insertSheet(name, calInsertIndex_(ss, year, month));
    buildCalendarSheet_(sh, year, month);
    created = true;
  }
  var st = styleCalendarSheet_(sh, year, month);
  return { ok: true, created: created, tab: sh.getName(), year: year, month: month, style: st };
}

/* 이번 달·다음 달(또는 넘겨받은 한 달) 준비 */
function calEnsure(b) {
  var list = [], done = [], i, t, y, m;
  if (b && b.year && b.month) {
    list.push([parseInt(b.year, 10), parseInt(b.month, 10)]);
  } else {
    t = kstToday(); y = parseInt(t.slice(0, 4), 10); m = parseInt(t.slice(5, 7), 10);
    list.push([y, m]);
    list.push(m === 12 ? [y + 1, 1] : [y, m + 1]);
  }
  for (i = 0; i < list.length; i++) done.push(ensureCalendarSheet(list[i][0], list[i][1]));
  return { ok: true, done: done };
}

/* 앱이 탭 목록을 읽을 때 — 6시간에 한 번만 이번 달·다음 달을 준비한다(느려지지 않게) */
function calAutoEnsure_() {
  try {
    var cache = CacheService.getScriptCache();
    if (cache.get(CAL_ENSURE_CACHE)) return null;
    cache.put(CAL_ENSURE_CACHE, '1', 21600);
    return calEnsure({});
  } catch (err) { return null; }
}

/* 모든 달력 탭 규격 맞추기(관리자 버튼·편집기) */
function formatAllCalendars() {
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets(), out = [], i, t;
  for (i = 0; i < shs.length; i++) {
    t = calTabYearMonth_(shs[i]);
    if (!t) continue;
    out.push(styleCalendarSheet_(shs[i], t.y, t.m));
  }
  return { ok: true, tabs: out };
}

/* 매일 한 번 다음 달을 준비하는 트리거 — 편집기에서 한 번만 실행하면 된다 */
function installCalendarTrigger() {
  var trs = ScriptApp.getProjectTriggers(), has = false, i;
  for (i = 0; i < trs.length; i++) if (trs[i].getHandlerFunction() === 'calDailyEnsure') has = true;
  if (!has) ScriptApp.newTrigger('calDailyEnsure').timeBased().everyDays(1).atHour(3).create();
  return { ok: true, installed: !has };
}

function removeCalendarTrigger() {
  var trs = ScriptApp.getProjectTriggers(), n = 0, i;
  for (i = 0; i < trs.length; i++) {
    if (trs[i].getHandlerFunction() === 'calDailyEnsure') { ScriptApp.deleteTrigger(trs[i]); n++; }
  }
  return { ok: true, removed: n };
}

function calDailyEnsure() { return calEnsure({}); }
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
    if (e.K === 'market') {
      if (!mktRoleOk_(subs[at].role)) continue;     /* 증시 알림(v44)은 「대리」 직책에만 */
    } else if (pushIsRemind_(e)) {
      if (!farRemindAllows_(subs[at], e.veh)) continue;   /* 출발 전 알림은 그 차량 담당 직책만(관리자·관제용·다른 차 제외, v45) */
    } else if (!e.T && !e.A && e.K !== 'notice' && !pushAllows_(subs[at], e.veh) && !(e.K === 'cancel' && subs[at].adm)) continue;   /* 그 차량 담당 직책(취소는 관리자도)에만 */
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
  /* v44 — 증시 하락 알림(대리 전용): 서버가 정한 제목·본문을 그대로 쓴다 */
  for (i = 0; i < evs.length; i++) {
    e = evs[i];
    if (e && (e.kind === 'market' || e.K === 'market')) {
      return { title: normText(e.name || e.title || ''), body: normText(e.route || e.body || '') };
    }
  }
  for (i = 0; i < evs.length; i++) if (evs[i] && evs[i].test) return { title: '배차 알림 시험', body: '이 알림이 보이면 알림 설정이 끝났습니다' };
  /* 출발 전 알림(v45) — 규칙별 고정 제목 「⏰ 15분 뒤 출발 / 1시간 30분 뒤 광주권 장거리 출발 …」 + 차량·시각·이름·구간 */
  var rems = [], jr, rk, rb;
  for (jr = 0; jr < evs.length; jr++) if (pushIsRemind_(evs[jr])) rems.push(evs[jr]);
  if (rems.length) {
    e = rems[0]; rk = e.kind || e.K || '';
    rb = normText((e.veh || '') + ' ' + (e.time ? e.time + ' ' : '') + (e.name || '') + (e.route ? ' · ' + e.route : ''));
    var rt = FAR_REMIND_TITLES[rk] || FAR_REMIND_TITLES.rem15i;
    if (rems.length > 1) return { title: normText(rt + ' 외 ' + (rems.length - 1) + '건'), body: normText(rb + ' 외 ' + (rems.length - 1) + '건').slice(0, 120) };
    return { title: rt, body: rb };
  }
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

/* ═══════════ 출발 전 알림 (v45, 2026-12-18 chris 님 지시) ═══════════
   당일 배차의 출발 시각을 기준으로, 그 차량 담당 직책의 구독 기기에만 미리 알린다.
     · 출발지(from)에 '해남' 이 있으면(해남·해남평동·해남내사리·해남읍…)  → 15분 전 「⏰ 15분 뒤 출발」
     · 그 밖의 출발 → 광주·화순 등 광주권/중장거리(nowWinMin 90분 기준)   → 90분 전 「⏰ 1시간 30분 뒤 광주권 장거리 출발」
     · 그 밖의 출발 → 목포·무안·신안·나주·함평 등 목포권(nowWinMin 60분)   → 60분 전 「⏰ 1시간 뒤 목포권/장거리 출발」
     · 그 밖의 출발 → 영암·은광·강진·완도·진도·장흥(nowWinMin 50분)        → 50분 전 「⏰ 50분 뒤 영암권 출발」
     · 그 밖의 출발 → 면 단위 관내(nowWinMin 20분)                        → 20분 전 「⏰ 20분 뒤 면단위 출발」
     · 그 밖의 출발 → 읍내 관내                                            → 15분 전 「⏰ 15분 뒤 관내 출발」
   · 취소된 배차는 보내지 않고, 출발 N분 전 ±5분 창에서 하루·배차당 1번만 보낸다.
   · 받는 기기는 그 차량의 **담당 직책**(pushVehRules_ 에서 관리자를 뺀 직책 — 3329→대리,
     5988→팀장, 3439→김주임, 5330→위주임)만. 관리자·관제용·다른 차 담당 직책에는 가지 않는다.
   · 관리자 [출발 전 알림] 에서 켜고 끈다(far.remind.v1, 없으면 켜짐). */
var FAR_REMIND_PROP = 'far.remind.v1';            /* {on:true|false, at:'', by:''} — 없으면 켜짐 */
var FAR_REMIND_SENT_PROP = 'far.remind.sent.v1';  /* {d:'YYYY-MM-DD', k:{배차키:1}} — 그날 이미 보낸 배차 */
var FAR_REMIND_WIN = 5;                           /* 출발 N분 전 창 ±5분 */
var FAR_REMIND_KINDS = ['rem15h', 'rem15i', 'rem20', 'rem50', 'rem60', 'rem90'];
var FAR_REMIND_TITLES = {
  rem15h: '⏰ 15분 뒤 출발',
  rem15i: '⏰ 15분 뒤 관내 출발',
  rem20: '⏰ 20분 뒤 면단위 출발',
  rem50: '⏰ 50분 뒤 영암권 출발',
  rem60: '⏰ 1시간 뒤 목포권/장거리 출발',
  rem90: '⏰ 1시간 30분 뒤 광주권 장거리 출발'
};
/* nowWinMin 의 지역 표 — 앱 index.html 의 NOW_* 표와 같다(한쪽을 고치면 다른 쪽도 같이) */
var FAR_WIN_FAR = ['광주', '화순', '전대', '조대', '보훈', '밝은안과', '보라안과', '시립요양원', '순천', '여수'];
var FAR_WIN_MYEON = ['삼산', '화산', '현산', '송지', '북평', '북일', '옥천', '계곡', '마산', '황산', '산이', '문내', '화원'];
var FAR_WIN_NEAR = ['영암', '은광', '강진', '완도', '진도', '장흥'];
var FAR_WIN_MOKPO = ['목포', '무안', '신안', '나주', '함평'];

/* 구간 글('출발 - 도착')을 출발·도착으로 — 앱 splitRoute 와 같은 규칙 */
function farSplitRoute_(s) {
  var t = normText(s).replace(/\s+/g, ' ');
  if (!t) return { from: '', to: '' };
  var m = /\s*(?:→|->|–|—|~|∼|-)\s*/.exec(t);
  if (m && m.index > 0) return { from: normText(t.slice(0, m.index)), to: normText(t.slice(m.index + m[0].length)) };
  return { from: t, to: '' };
}

/* nowWinMin(앱) 과 같은 5단계 창 — 90 광주권/중장거리 · 60 목포권 · 50 영암권 · 20 면 · 15 읍내 */
function farNowWin_(route) {
  var s = normText(route).replace(/\s+/g, ''), i, k;
  function hit(list) { for (var j = 0; j < list.length; j++) if (s.indexOf(list[j]) >= 0) return true; return false; }
  if (!s) return 15;
  if (hit(FAR_WIN_FAR)) return 90;
  for (i = 0; i < LONG_PLACES.length; i++) {
    k = LONG_PLACES[i];
    if (s.indexOf(k) >= 0 && FAR_WIN_NEAR.indexOf(k) < 0 && FAR_WIN_MOKPO.indexOf(k) < 0) return 90;
  }
  if (hit(FAR_WIN_MOKPO)) return 60;
  if (hit(FAR_WIN_NEAR)) return 50;
  if (s.indexOf('면') >= 0 || hit(FAR_WIN_MYEON)) return 20;
  return 15;
}

/* 배차 한 줄(구간 글) → 출발 전 알림 { kind, min, win, title } — 출발지에 해남이 있으면 언제나 15분 */
function farRemindRule_(route) {
  var raw = normText(route), sp = farSplitRoute_(raw), from = sp.from.replace(/\s+/g, '');
  var haenam = from.indexOf('해남') >= 0;
  var w = haenam ? 15 : farNowWin_(raw);
  var kind = w >= 80 ? 'rem90' : (w >= 55 ? 'rem60' : (w >= 45 ? 'rem50' : (w >= 20 ? 'rem20' : (haenam ? 'rem15h' : 'rem15i'))));
  var min = kind === 'rem90' ? 90 : (kind === 'rem60' ? 60 : (kind === 'rem50' ? 50 : (kind === 'rem20' ? 20 : 15)));
  return { kind: kind, min: min, win: FAR_REMIND_WIN, title: FAR_REMIND_TITLES[kind] };
}

/* 출발 전 알림 설정 — 없으면 켜짐(기본 ON) */
function farRemindSetting_() {
  var o = pushGetObj_(FAR_REMIND_PROP, null);
  if (!o || typeof o !== 'object') return { on: true, at: '', by: '' };
  return { on: o.on !== false, at: normText(o.at), by: normText(o.by) };
}
function farRemindSet_(on, by) {
  var o = { on: !!on, at: stampNow(), by: normText(by) || ADMIN_ROLE };
  pushSetObj_(FAR_REMIND_PROP, o);
  return o;
}
function farRemindAdminSet_(b) {
  var on = !(b && (b.on === false || b.on === 'false' || b.on === 0 || b.on === '0'));
  var by = normText(b && b.actor) || ADMIN_ROLE;
  var o = farRemindSet_(on, by);
  try { appendLog(SpreadsheetApp.openById(SHEET_ID), by, '알림 설정', '출발 전 알림', on ? '켬' : '끔'); } catch (err) {}
  return { ok: true, op: 'far_remind_set', on: o.on, at: o.at, by: o.by };
}
function farRemindGet_() {
  var s = farRemindSetting_(), rules = [], i;
  for (i = 0; i < FAR_REMIND_KINDS.length; i++) {
    rules.push({ kind: FAR_REMIND_KINDS[i], title: FAR_REMIND_TITLES[FAR_REMIND_KINDS[i]] });
  }
  return { ok: true, on: s.on, at: s.at, by: s.by, win: FAR_REMIND_WIN, rules: rules };
}

/* 출발 전 알림은 그 차량의 담당 직책만 받는다 — 관리자(adm)·관제용·다른 차 담당은 제외(v45 지시).
   pushVehRules_ 의 규칙에서 ADMIN_ROLE 을 뺀 직책과 구독의 role 이 맞아야 한다.
   3329→대리 · 5988→팀장 · 3439→김주임 · 5330→위주임 · 차량 관리의 담당 이름에서 뽑은 직책. */
function farRemindAllows_(sub, veh) {
  var no = normText(veh).replace(/\s+/g, ''), r = pushSubRole_(sub), i, j, x, rr, p, rules;
  if (!no || !r) return false;
  if (sub && sub.adm) return false;               /* 관리자 계정 기기에는 보내지 않는다 */
  if (r === ADMIN_ROLE) return false;
  try { rules = pushVehRules_(); } catch (err) { rules = PUSH_VEH_RULES; }
  for (i = 0; i < rules.length; i++) {
    x = rules[i];
    if (x.no !== no) continue;
    rr = x.roles || (x.role ? [x.role] : []);
    for (j = 0; j < rr.length; j++) {
      p = normText(rr[j]).replace(/\s+/g, '');
      if (!p || p === ADMIN_ROLE || p === '관제용') continue;
      if (r.indexOf(p) >= 0) return true;
    }
  }
  return false;
}
function pushIsRemind_(e) {
  if (!e) return false;
  var k = e.kind || e.K || '';
  return FAR_REMIND_KINDS.indexOf(k) >= 0;
}

/* 1분 틱 — 오늘 탭의 취소 아닌 배차 중 지금이 '출발 N분 전 ±5분' 창인 줄을 찾아
   그 차량 담당 직책에게만 한 번 보낸다. 보낸 배차는 far.remind.sent.v1 에 남겨 하루 1번만. */
function farRemindTick_(atMs) {
  try {
    var set = farRemindSetting_();
    if (!set.on) return { ok: true, off: true, n: 0 };
    var now = (typeof atMs === 'number') ? atMs : Date.now();
    var iso = kstToday();
    var loc = pushTodayTab_(iso);
    if (!loc) return { ok: true, n: 0, tab: '' };
    var grid;
    try { grid = loc.sh.getDataRange().getDisplayValues(); } catch (errG) { return { ok: false, n: 0 }; }
    var entries = pushEntriesFromGrid_(grid, loc.tab);
    var d = new Date(now + 9 * 3600 * 1000);
    var nowMin = d.getUTCHours() * 60 + d.getUTCMinutes();
    var sent = pushGetObj_(FAR_REMIND_SENT_PROP, null);
    if (!sent || sent.d !== iso || !sent.k) sent = { d: iso, k: {} };
    var evs = [], i, e, rule, tm, dep, diff, key;
    for (i = 0; i < entries.length; i++) {
      e = entries[i];
      if (!e || e.cancel || !e.name || !e.time) continue;
      tm = /^(\d{1,2}):(\d{2})$/.exec(String(e.time));
      if (!tm) continue;
      dep = parseInt(tm[1], 10) * 60 + parseInt(tm[2], 10);
      rule = farRemindRule_(e.route || '');
      diff = dep - nowMin;
      if (diff < rule.min - FAR_REMIND_WIN || diff > rule.min + FAR_REMIND_WIN) continue;
      key = e.veh + '|' + e.time + '|' + normKey(e.name) + '|' + rule.kind;
      if (sent.k[key]) continue;
      evs.push({ tab: loc.tab, veh: e.veh, time: e.time, name: e.name, route: e.route || '',
        kind: rule.kind, key: 'fr|' + iso + '|' + key });
      sent.k[key] = 1;
    }
    if (!evs.length) return { ok: true, n: 0 };
    pushEmit_(evs);
    pushSetObj_(FAR_REMIND_SENT_PROP, sent);
    return { ok: true, n: evs.length, keys: (function () { var o = [], j2; for (j2 = 0; j2 < evs.length; j2++) o.push(evs[j2].kind + ':' + evs[j2].veh + ' ' + evs[j2].name); return o; })() };
  } catch (err) { return { ok: false, error: String(err) }; }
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
  var hv = gridVehHeader(grid), out = [], i, r, c, no, cur, sub, name, rawTime, time, rawRoute, route, e, cxTime, cancel;
  if (!hv) return out;
  for (i = 0; i < hv.cols.length; i++) {
    c = hv.cols[i];
    no = normText((grid[hv.row] || [])[c]).replace(/\s+/g, '');
    if (!/^\d{4}$/.test(no)) continue;
    cur = no;
    for (r = hv.row + 1; r < grid.length; r++) {
      rawTime = (grid[r] || [])[c + 1];
      sub = vehReplaceNo_(rawTime);
      if (sub) { if (sub !== cur) cur = sub; continue; }      /* 대체 차량 표기 — 이 줄부터 대체 차량 것 */
      name = normText((grid[r] || [])[c]);
      if (!name) continue;
      rawRoute = (grid[r] || [])[c + 2];
      cxTime = isCancelText(rawTime);
      cancel = cxTime || isCancelText(rawRoute);
      time = cxTime ? '' : normTime(rawTime);
      route = normText(rawRoute);
      e = { tab: tab, veh: cur, time: time, name: name, route: route, cancel: cancel };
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
    /* 출발 전 알림(v45) — 그 차량 담당 직책에만. 시각이 정해진 알림이라 09~18시 밖(아침 이른 출발)에도 보낸다 */
    if (pushIsRemind_(e)) {
      if (farRemindAllows_(sub, e.veh)) out.push(e);
      continue;
    }
    if (onlyTest && !e.T && !pushIsVret_(e) && e.K !== 'market') continue;      /* 시간 밖에도 차량 복귀·증시 알림은 보낸다 */
    if (e.K === 'market') {
      if (!mktRoleOk_(sub.role)) continue;     /* 증시 알림(v44)은 「대리」 직책에만 */
      out.push(e);
      continue;
    }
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
  var trs = ScriptApp.getProjectTriggers(), hasChange = false, hasTick = false, hasEdit = false, i, h, made = 0;
  for (i = 0; i < trs.length; i++) {
    h = trs[i].getHandlerFunction();
    if (h === 'pushOnChange') hasChange = true;
    if (h === 'pushTick') hasTick = true;
    if (h === 'reserveOnEdit') hasEdit = true;
  }
  if (!hasChange) {
    ScriptApp.newTrigger('pushOnChange').forSpreadsheet(SHEET_ID).onChange().create();
    made++;
  }
  if (!hasTick) {
    ScriptApp.newTrigger('pushTick').timeBased().everyMinutes(1).create();
    made++;
  }
  /* v47 — 날짜 탭 O~R열을 고치면 그 자리에서 예약현황을 맞추는 설치형 편집(onEdit) 트리거 */
  if (!hasEdit) {
    ScriptApp.newTrigger('reserveOnEdit').forSpreadsheet(SHEET_ID).onEdit().create();
    made++;
  }
  return { installed: made, change: !hasChange, tick: !hasTick, edit: !hasEdit };
}

/* 시트가 바뀌면(사람이 직접 고쳐도) 부른다 — 오늘 탭만 본다 */
function pushOnChange(e) {
  try {
    /* v47 — 시트를 고치는 그 순간 읽기 캐시를 비워 웹·TV 다음 읽기에 바로 보이게 */
    try { readCacheBust_(); } catch (errB) { /* 캐시를 못 비워도 아래는 그대로 */ }
    var r = pushScan_({});
    if (r && (r.n || r.cancel)) pushFlush_(false);
    /* 날짜 탭 전달사항에 예약을 새로 적거나 고치면 바로 예약현황으로 — O~R 100% 단일 기준 동기화 */
    try { reserveSyncNotes_({ force: true, actor: '시트 편집' }); } catch (errR) { /* 연동 실패는 알림과 무관 */ }
    return r;
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 설치형 편집(onEdit) 트리거 — 일일 탭 O~R열을 고치면 그 자리에서 예약현황을 맞춘다 (v47).
   onChange(pushOnChange)보다 먼저·자주 불리므로 O~R열 편집만 골라 바로 동기화한다. */
function reserveOnEdit(e) {
  try {
    if (!e || !e.range) return { ok: false, error: 'no_range' };
    var sh = e.range.getSheet ? e.range.getSheet() : null;
    var nm = sh ? sh.getName() : '';
    if (!nm || sheetProtected_(nm) || !dateFromTabName(nm)) return { ok: true, skip: 'not_date_tab' };
    var c0 = e.range.getColumn(), c1 = c0 + e.range.getNumColumns() - 1;
    if (c1 < RESERVE_NOTE_COL0 || c0 > RESERVE_NOTE_COL0 + RESERVE_NOTE_COLS - 1) return { ok: true, skip: 'not_note_col' };
    try { readCacheBust_(); } catch (errB) { /* 캐시를 못 비워도 동기화는 그대로 */ }
    return reserveSyncNotes_({ force: true, actor: '시트 편집' });
  } catch (err) { return { ok: false, error: String(err) }; }
}

/* 편집기에서 한 번 — 설치형 onEdit(reserveOnEdit) 트리거를 건다. 이미 있으면 새로 만들지 않는다 */
function reserveInstallOnEditTrigger() {
  var name = 'reserveOnEdit', trs = ScriptApp.getProjectTriggers(), i, h, have = false, list = [];
  for (i = 0; i < trs.length; i++) {
    h = '';
    try { h = trs[i].getHandlerFunction(); } catch (err) { h = ''; }
    if (h === name) have = true;
    if (h) list.push(h);
  }
  if (!have) ScriptApp.newTrigger(name).forSpreadsheet(SHEET_ID).onEdit().create();
  return { ok: true, handler: name, created: !have, triggers: list };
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
    /* 출발 전 알림(v45) — 오늘 배차 중 출발 N분 전 창에 든 줄을 그 차량 담당 직책에게만 한 번 */
    var fr = 0;
    try { var frr = farRemindTick_(); fr = (frr && frr.n) || 0; } catch (errFR) { fr = 0; }
    if ((r && (r.n || r.cancel)) || nn || fr || Number(st.pending)) pushFlush_(false);
    /* 하루 한 번 — 내일 탭의 파란 장거리 3건 표를 맞춘다(하루 안에서는 캐시로 건너뛴다) */
    try { longTailDaily_({}); } catch (errT) { /* 알림과 무관 */ }
    /* 새벽 5시가 지난 뒤 하루 한 번 — 예약현황의 지난 줄 숨김(04:10 트리거가 놓쳤을 때의 안전망) */
    try { reserveHideSafety_(); } catch (errHd) { /* 알림과 무관 */ }
    /* 하루 한 번 — 오래된 날짜 탭을 지난스케줄(앱연동)으로 이관 (v39, 캐시로 하루 한 번만 실제로 돈다) */
    try { migratePastDateTabs_({ actor: '매일 자동' }); } catch (errPA2) { /* 알림과 무관 */ }
    /* 자정 안전망 — 날짜가 바뀌면 어제 복귀중(veh.return.v1)을 1분 안에 지운다(2026-12-18 지시) */
    try { vretPrune_(); } catch (errVR) { /* 알림과 무관 */ }
    /* 증시 하락 알림(v44, 「대리」 전용) — Yahoo 장애·오류가 배차 알림/틱에 번지지 않게 따로 감싼다 */
    try { marketTick_({}); } catch (errMkt) { /* 증시 알림 실패는 배차 알림과 무관 */ }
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

/* ═══════════════════════════════════════════════════════════════════════════
   증시 하락 알림 — 「대리」 직책 전용 (v44, 2026-12-18)
   ───────────────────────────────────────────────────────────────────────────
   지시: "코스피 코스닥 snp 나스닥 1프로 2프로 3프로 빠질때 박대리앱에만 알림설정 해줄수있냐?"
         "아니 미국장은 아침 8시에"
   · 한국장: 코스피(^KS11)·코스닥(^KQ11) — 평일 09:00~15:40 KST(공휴일 제외), 5분마다 Yahoo 일봉을
     읽어 전일 종가 대비 -1%·-2%·-3% 에 닿으면 **단계마다 그날 1번** 알린다.
     갭락(-2.5%로 시작)이면 그때 최고 단계(-2%) 알림 1번만, 뒤에 -3%에 닿으면 -3%를 1번 더.
   · 미국장: S&P500(^GSPC)·나스닥(^IXIC) — 매일 08:00~08:10 KST 에 직전 미국 정규장(세션 날짜)의
     마감 등락률을 보고 -1% 이하인 지수가 있으면 둘을 합쳐 1번. 같은 세션은 `mkt.us.<세션일>` 로
     한 번만 — 토요일 08:00(금요일 미국장)을 잡고 일·월요일 08:00 은 같은 세션을 다시 알리지 않는다.
   · 받는 곳: **직책이 정확히 `대리` 인 기기만**
       ① 웹푸시 구독(push.subs.v1) — push.queue.v1 에 kind:'market' 으로 넣고 pushFlush_.
          대리 구독이 없으면 깨우지 않는다(다른 직책 구독은 pushPendingFor_/pushPullFor_ 가 거른다).
       ② 네이티브 APK(v2.1.13)는 웹푸시/push_pull 을 쓰지 않고 평일 09:00~18:00 사이 30초마다
          ?action=notice 를 부른다 → 대리+devk=apk 요청에만 대기열(mkt.inbox.v1)의 증시 알림을
          notice.text 로 내려준다(marketNoticeFor_). 제목은 기존 APK 고정값 '📢 공지사항',
          본문이 '📉 코스피 -1.32% 하락 · …' 글자 그대로 알림이 된다.
          ※ 08:00 은 APK 절전 시간(SleepPolicy)이라 APK 는 09:00(주말이면 월요일 09:00)에 뜬다.
             웹푸시 구독이 있으면 sw.js 가 시간 제한 없이 08:00 정시에 띄운다.
   · 저장(스크립트 속성):
       mkt.kr.<YYYY-MM-DD>  { slot:'YYYY-MM-DD#123', ks:{lvl,pct,price,prev,day,at}, kq:{…} }
       mkt.us.done.v1       { kstDate:'YYYY-MM-DD', session:'YYYY-MM-DD', at }
       mkt.us.<세션일>      { session, sp:{ok,pct,…}, nd:{ok,pct,…}, lvl, alerted, at }
       mkt.inbox.v1         { v:1, list:[{id,market,at,atIso,text,title,body,exp}] }  ← APK 대기열
       mkt.apk.v1           { v:1, list:{ <dev>:{real,last:{text,at},at} } }          ← 기기별 서명
       mkt.log.v1           { v:1, list:[{at,atIso,market,title,body}] }              ← 최근 20건
   · 장애 방어: Yahoo 호출은 모두 try/catch + muteHttpExceptions, 5분 칸은 조회 전에 찍어 실패해도
     매분 두드리지 않는다. pushTick 에서 따로 try/catch 로 감싸 배차 알림을 절대 막지 않는다.
   ═══════════════════════════════════════════════════════════════════════════ */
var MKT_KR_INDICES = [
  { key: 'ks', sym: '^KS11', name: '코스피' },
  { key: 'kq', sym: '^KQ11', name: '코스닥' }
];
var MKT_US_INDICES = [
  { key: 'sp', sym: '^GSPC', name: 'S&P500' },
  { key: 'nd', sym: '^IXIC', name: '나스닥' }
];
var MKT_US_DONE_PROP = 'mkt.us.done.v1';
var MKT_INBOX_PROP = 'mkt.inbox.v1';
var MKT_APK_PROP = 'mkt.apk.v1';
var MKT_LOG_PROP = 'mkt.log.v1';
var MKT_KR_OPEN_MIN = 540;      /* 09:00 KST */
var MKT_KR_CLOSE_MIN = 940;     /* 15:40 KST */
var MKT_KR_STEP_MIN = 5;        /* 5분마다 1번 */
var MKT_US_FROM_MIN = 480;      /* 08:00 KST */
var MKT_US_TO_MIN = 490;        /* 08:10 KST */
var MKT_KR_KEEP_MS = 60 * 60 * 1000;       /* 한국장 알림 대기 유효 60분 */
var MKT_US_KEEP_MS = 80 * 3600 * 1000;     /* 미국장 알림 대기 유효 80시간(주말 → 월요일 09:00) */

/* 직책이 정확히 `대리` 인가 — 증시 알림은 이 직책에만 간다(관리자·김주임·팀장·위주임·관제용 제외) */
function mktRoleOk_(role) {
  return normText(role).replace(/\s+/g, '') === '대리';
}

function mktRound2_(v) {
  var n = Number(v);
  if (!isFinite(n)) return 0;
  return Math.round(n * 100) / 100;
}

function mktFmtPct_(v) {
  var n = Number(v);
  if (!isFinite(n)) return '';
  var r = mktRound2_(n);
  return (r > 0 ? '+' : '') + r.toFixed(2) + '%';
}

/* 한국 시간 기준 날짜·요일·분 */
function mktKstParts_(ms) {
  var now = (typeof ms === 'number') ? ms : Date.now();
  var d = new Date(now + 9 * 3600 * 1000);
  var iso = d.getUTCFullYear() + '-' + isoPad2(d.getUTCMonth() + 1) + '-' + isoPad2(d.getUTCDate());
  var dow = d.getUTCDay(), hh = d.getUTCHours(), mm = d.getUTCMinutes();
  return { ms: now, iso: iso, dow: dow, hh: hh, mm: mm, mins: hh * 60 + mm,
    hm: isoPad2(hh) + ':' + isoPad2(mm), weekday: (dow >= 1 && dow <= 5) };
}

/* 'YYYY-MM-DDTHH:MM:SS+09:00' — 앱 공지 서명(updatedAt)에 쓴다. 응답마다 달라지지 않게 초 단위 고정 */
function mktIsoStamp_(ms) {
  var now = (typeof ms === 'number') ? ms : Date.now();
  var d = new Date(now + 9 * 3600 * 1000);
  return d.getUTCFullYear() + '-' + isoPad2(d.getUTCMonth() + 1) + '-' + isoPad2(d.getUTCDate()) + 'T' +
    isoPad2(d.getUTCHours()) + ':' + isoPad2(d.getUTCMinutes()) + ':' + isoPad2(d.getUTCSeconds()) + '+09:00';
}

function mktWeekKor_(dow) { return ['일', '월', '화', '수', '목', '금', '토'][dow] || ''; }

/* 'YYYY-MM-DD' → 'M/D(요일)' — 미국장 세션 날짜 표시 */
function mktMonthDayKor_(iso) {
  var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
  if (!m) return String(iso || '');
  var d = new Date(Date.UTC(parseInt(m[1], 10), parseInt(m[2], 10) - 1, parseInt(m[3], 10)));
  return parseInt(m[2], 10) + '/' + parseInt(m[3], 10) + '(' + mktWeekKor_(d.getUTCDay()) + ')';
}

/* 공휴일(내장 CAL_HOLIDAYS + '공휴일' 탭) — 못 읽으면 휴일 아님으로 본다 */
function mktIsHoliday_(iso) {
  try {
    var h = pushHolidaysOut_();
    return !!(h && Object.prototype.hasOwnProperty.call(h, iso));
  } catch (err) { return false; }
}

/* 등락률 → 단계 (0 없음 · 1 -1% · 2 -2% · 3 -3%) */
function mktLevel_(pct) {
  var n = Number(pct);
  if (!isFinite(n)) return 0;
  if (n <= -3) return 3;
  if (n <= -2) return 2;
  if (n <= -1) return 1;
  return 0;
}

/* Yahoo Finance 공개 차트(일봉 1개월) — 지수 하나의 현재가·직전 거래일 종가·등락률.
   실패는 전부 { ok:false, err } 로 돌려준다(예외를 밖으로 던지지 않는다). */
function mktFetchQuote_(sym) {
  var res, raw, j, rr, code = 0;
  var url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + encodeURIComponent(sym) + '?interval=1d&range=1mo';
  try {
    res = UrlFetchApp.fetch(url, {
      muteHttpExceptions: true,
      followRedirects: true,
      headers: {
        'User-Agent': 'Mozilla/5.0 (Linux; Android 13; hn-puls) market-alert/1.0',
        'Accept': 'application/json,text/plain,*/*'
      }
    });
  } catch (err) { return { ok: false, sym: sym, err: 'fetch' }; }
  if (!res) return { ok: false, sym: sym, err: 'nores' };
  try { code = res.getResponseCode(); } catch (e0) { code = 0; }
  if (code !== 200) return { ok: false, sym: sym, code: code, err: 'http' };
  try { raw = res.getContentText(); j = JSON.parse(raw); } catch (e1) { return { ok: false, sym: sym, err: 'json' }; }
  rr = j && j.chart && j.chart.result && j.chart.result[0];
  if (!rr) return { ok: false, sym: sym, err: 'result' };
  return mktParseChart_(sym, rr);
}

/* 차트 응답 → { ok, price, prevClose, pct, sessionDay }
   · 직전 거래일 종가는 일봉 close[] 의 마지막·그 앞 값으로 계산한다.
     (meta.chartPreviousClose 는 range 시작 직전 종가라 1개월 범위에서는 전일 종가가 아니다 —
      예: 2026-12-18 ^GSPC chartPreviousClose 7340.53 vs 실제 전일 종가 6974.08) */
function mktParseChart_(sym, rr) {
  var meta = (rr && rr.meta) || {};
  var ts = (rr && rr.timestamp) || [];
  var q = rr && rr.indicators && rr.indicators.quote && rr.indicators.quote[0];
  var closes = (q && q.close) || [];
  var vals = [], i, c, t;
  for (i = 0; i < closes.length; i++) {
    c = closes[i];
    if (c === null || c === undefined || typeof c !== 'number' || !isFinite(c) || c <= 0) continue;
    t = Number(ts[i]) || 0;
    if (!t) continue;
    vals.push({ t: t, c: c });
  }
  if (vals.length < 2) return { ok: false, sym: sym, err: 'noclose' };
  var tzOffMs = (Number(meta.gmtoffset) || 0) * 1000;
  var last = vals[vals.length - 1], prev = vals[vals.length - 2];
  var lastDay = new Date(last.t * 1000 + tzOffMs).toISOString().slice(0, 10);
  var rmt = Number(meta.regularMarketTime) || 0;
  var metaDay = rmt ? new Date(rmt * 1000 + tzOffMs).toISOString().slice(0, 10) : lastDay;
  var mprice = Number(meta.regularMarketPrice);
  var price = last.c, prevClose = prev.c, sessionDay = lastDay;
  if (metaDay === lastDay) {
    if (isFinite(mprice) && mprice > 0) price = mprice;
  } else if (metaDay > lastDay) {
    prevClose = last.c;
    if (isFinite(mprice) && mprice > 0) price = mprice;
    sessionDay = metaDay;
  }
  if (!(prevClose > 0) || !(price > 0)) return { ok: false, sym: sym, err: 'badprice' };
  var pct = (price / prevClose - 1) * 100;
  return { ok: true, sym: sym, price: price, prevClose: prevClose, pct: pct,
    pctR: mktRound2_(pct), sessionDay: sessionDay, rmt: rmt,
    tz: normText(meta.exchangeTimezoneName || '') };
}

/* 한국장 알림 — 지수 하나가 단계에 처음 닿았을 때.
   제목 「📉 코스피 -1.32% 하락」 · 본문 「전일 종가 대비 · 1% 하락 기준 도달」 */
function mktKrOffer_(x, q, lvl, k, now) {
  var pctS = mktFmtPct_(q.pct);
  return { kind: 'market', market: 'kr', idx: x.key, level: lvl,
    title: '📉 ' + x.name + ' ' + pctS + ' 하락',
    body: '전일 종가 대비 · ' + lvl + '% 하락 기준 도달',
    key: 'mkt|kr|' + k.iso + '|' + x.key + '|' + lvl, at: now };
}

/* 미국장 알림 — 08:00 KST 에 직전 미국 정규장 마감을 1번(둘을 합쳐서).
   제목 「📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%」 · 본문 「12/17(목) 미국장 마감 · 전일 종가 대비」 */
function mktUsOffer_(drops, session, now) {
  var parts = [], lvl = 0, i;
  for (i = 0; i < drops.length; i++) {
    parts.push(drops[i].name + ' ' + mktFmtPct_(drops[i].pct));
    if (drops[i].lvl > lvl) lvl = drops[i].lvl;
  }
  return { kind: 'market', market: 'us', level: lvl,
    title: '📉 간밤 미국장 하락 · ' + parts.join(' / '),
    body: mktMonthDayKor_(session) + ' 미국장 마감 · 전일 종가 대비',
    key: 'mkt|us|' + session, at: now };
}

/* 알림 하나를 두 길로 보낸다 — ① 웹푸시 큐(kind:'market') ② APK 대기열(mkt.inbox.v1) + 기록 */
function mktEmit_(item, now) {
  if (!item) return false;
  var at = (typeof now === 'number') ? now : Date.now();
  var atIso = mktIsoStamp_(at);
  var text = item.title + ' · ' + item.body;
  try {
    pushEmit_([{ tab: '', veh: '', time: '', name: item.title, route: item.body, kind: 'market', key: item.key }]);
  } catch (err1) { /* 웹푸시 큐 실패가 APK 대기열을 막지 않는다 */ }
  try {
    var box = pushGetObj_(MKT_INBOX_PROP, { v: 1, list: [] });
    var list = (box && box.list) || [], keep = [], i;
    var exp = at + (item.market === 'us' ? MKT_US_KEEP_MS : MKT_KR_KEEP_MS);
    for (i = 0; i < list.length; i++) {
      var it = list[i];
      if (!it) continue;
      if (Number(it.exp || 0) <= at) continue;                  /* 지난 것 버림 */
      if (item.market === 'us' && it.market === 'us') continue; /* 미국장은 최신 1건만 */
      keep.push(it);
    }
    keep.push({ id: item.key, market: item.market || '', level: item.level || 0, at: at, atIso: atIso,
      text: text, title: item.title, body: item.body, exp: exp });
    while (keep.length > 20) keep.shift();
    pushSetObj_(MKT_INBOX_PROP, { v: 1, list: keep });
  } catch (err2) { /* 대기열 실패도 다음 알림을 막지 않는다 */ }
  try {
    var lg = pushGetObj_(MKT_LOG_PROP, { v: 1, list: [] });
    var ll = (lg && lg.list) || [];
    ll.push({ at: at, atIso: atIso, market: item.market || '', level: item.level || 0,
      title: item.title, body: item.body });
    while (ll.length > 20) ll.shift();
    pushSetObj_(MKT_LOG_PROP, { v: 1, list: ll });
  } catch (err3) {}
  return true;
}

/* 한국장 한 칸(5분) — 조회 전에 칸을 찍고, 지수마다 새 단계면 1번 알린다 */
function mktKrTick_(k, now) {
  var propKey = 'mkt.kr.' + k.iso;
  var slot = k.iso + '#' + Math.floor(k.mins / MKT_KR_STEP_MIN);
  var st = pushGetObj_(propKey, null);
  if (!st || typeof st !== 'object') st = { date: k.iso, ks: { lvl: 0 }, kq: { lvl: 0 } };
  if (st.slot === slot) return { skip: 'slot', slot: slot };
  if (!st.ks) st.ks = { lvl: 0 };
  if (!st.kq) st.kq = { lvl: 0 };
  st.date = k.iso; st.slot = slot; st.at = now;
  /* 조회 전에 칸을 찍는다 — Yahoo 가 느리거나 실패해도 1분 틱마다 다시 치지 않는다 */
  pushSetObj_(propKey, st);
  if ((Number(st.ks.lvl) || 0) >= 3 && (Number(st.kq.lvl) || 0) >= 3) return { skip: 'max', slot: slot };
  var offers = [], i, x, q, lvl, prevLvl;
  for (i = 0; i < MKT_KR_INDICES.length; i++) {
    x = MKT_KR_INDICES[i];
    if ((Number(st[x.key].lvl) || 0) >= 3) continue;        /* 이미 -3% 단계까지 알렸다 */
    q = mktFetchQuote_(x.sym);
    if (!q || !q.ok) { st[x.key].err = (q && q.err) || 'fail'; continue; }
    if (q.sessionDay !== k.iso) { st[x.key].wait = q.sessionDay || ''; continue; }  /* 오늘 봉이 아직 없다 */
    lvl = mktLevel_(q.pct);
    prevLvl = Number(st[x.key].lvl) || 0;
    st[x.key].pct = q.pctR; st[x.key].price = q.price; st[x.key].prev = q.prevClose;
    st[x.key].day = q.sessionDay; st[x.key].at = now;
    delete st[x.key].err; delete st[x.key].wait;
    if (lvl > prevLvl) {
      st[x.key].lvl = lvl; st[x.key].alertedAt = now;
      offers.push(mktKrOffer_(x, q, lvl, k, now));
    }
  }
  pushSetObj_(propKey, st);
  for (i = 0; i < offers.length; i++) mktEmit_(offers[i], now);
  return { slot: slot, sent: offers.length, levels: { ks: Number(st.ks.lvl) || 0, kq: Number(st.kq.lvl) || 0 } };
}

/* 미국장 08:00~08:10 KST — 직전 미국 정규장(세션 날짜)은 거래일마다 딱 1번 판정한다 */
function mktUsTick_(k, now) {
  var done = pushGetObj_(MKT_US_DONE_PROP, null);
  if (done && done.kstDate === k.iso) return { skip: 'done', kstDate: k.iso };
  var qs = [], i, x, q, okN = 0;
  for (i = 0; i < MKT_US_INDICES.length; i++) {
    x = MKT_US_INDICES[i];
    q = mktFetchQuote_(x.sym);
    if (q && q.ok) okN++;
    qs.push({ x: x, q: q });
  }
  if (!okN) return { err: 'fetch', at: now };      /* 둘 다 실패 — 08:10 까지 다음 분에 다시 */
  var session = '';
  for (i = 0; i < qs.length; i++) if (qs[i].q && qs[i].q.ok && qs[i].q.sessionDay > session) session = qs[i].q.sessionDay;
  if (!session) return { err: 'nosession' };
  if (session >= k.iso) return { wait: session };  /* 세션이 아직 오늘(KST)과 겹치면 미룸 */
  var sessKey = 'mkt.us.' + session;
  if (pushGetObj_(sessKey, null)) {                /* 이 세션은 이미 판정했다 — 같은 세션 중복 0건 */
    pushSetObj_(MKT_US_DONE_PROP, { kstDate: k.iso, session: session, at: now });
    return { skip: 'session', session: session };
  }
  var rec = { session: session, at: now, sp: null, nd: null, lvl: 0, alerted: false };
  var drops = [], maxLvl = 0, lvl;
  for (i = 0; i < qs.length; i++) {
    x = qs[i].x; q = qs[i].q;
    if (!q || !q.ok) { rec[x.key] = { ok: false, err: (q && q.err) || 'fail' }; continue; }
    lvl = mktLevel_(q.pct);
    rec[x.key] = { ok: true, pct: q.pctR, price: q.price, prev: q.prevClose, lvl: lvl };
    if (lvl > 0) drops.push({ key: x.key, name: x.name, pct: q.pct, lvl: lvl });
    if (lvl > maxLvl) maxLvl = lvl;
  }
  rec.lvl = maxLvl; rec.alerted = maxLvl >= 1;
  pushSetObj_(sessKey, rec);
  pushSetObj_(MKT_US_DONE_PROP, { kstDate: k.iso, session: session, at: now });
  var offer = null;
  if (maxLvl >= 1) {
    offer = mktUsOffer_(drops, session, now);
    mktEmit_(offer, now);
  }
  return { session: session, lvl: maxLvl, sent: offer ? 1 : 0, title: offer ? offer.title : '', body: offer ? offer.body : '' };
}

/* 오래된 날짜 상태(mkt.kr.<날짜> · mkt.us.<세션일>) 정리 — 10일 넘은 것 */
function mktPrune_(todayIso) {
  var cut = isoShiftDays_(todayIso, -10);
  var props = PropertiesService.getScriptProperties().getProperties(), k, del = 0;
  for (k in props) {
    if (!Object.prototype.hasOwnProperty.call(props, k)) continue;
    if (k.indexOf('mkt.kr.') === 0) {
      if (k.slice(7) < cut) { PropertiesService.getScriptProperties().deleteProperty(k); del++; }
    } else if (k.indexOf('mkt.us.') === 0 && k !== MKT_US_DONE_PROP) {
      if (k.slice(7) < cut) { PropertiesService.getScriptProperties().deleteProperty(k); del++; }
    }
  }
  return del;
}

/* pushTick(1분)이 부른다 — 어느 쪽도 예외를 밖으로 던지지 않는다 */
function marketTick_(opt) {
  opt = opt || {};
  var now = (typeof opt.now === 'number') ? opt.now : Date.now();
  var res = { ok: true, at: now, kr: null, us: null };
  var k = mktKstParts_(now);
  var sent = 0;
  try {
    if (k.weekday && k.mins >= MKT_KR_OPEN_MIN && k.mins <= MKT_KR_CLOSE_MIN && !mktIsHoliday_(k.iso)) {
      res.kr = mktKrTick_(k, now);
      if (res.kr && res.kr.sent) sent += res.kr.sent;
    }
  } catch (errK) { res.krErr = String(errK); }
  try {
    if (k.mins >= MKT_US_FROM_MIN && k.mins <= MKT_US_TO_MIN) {
      res.us = mktUsTick_(k, now);
      if (res.us && res.us.sent) sent += res.us.sent;
    }
  } catch (errU) { res.usErr = String(errU); }
  if (sent) { try { pushFlush_(true); } catch (errF) { /* 웹푸시 발송 실패는 다음 틱이 다시 */ } }
  if (res.us && !res.us.skip && !res.us.err) { try { mktPrune_(k.iso); } catch (errP) {} }
  return res;
}

/* 기기별 마지막 응답 서명 보관(최대 20대) */
function mktApkSave_(st) {
  try {
    var keys = [], k, map = (st && st.list) || {};
    for (k in map) if (Object.prototype.hasOwnProperty.call(map, k)) keys.push(k);
    if (keys.length > 20) {
      keys.sort(function (a, b) { return (Number(map[a].at) || 0) - (Number(map[b].at) || 0); });
      while (keys.length > 20) delete map[keys.shift()];
    }
    pushSetObj_(MKT_APK_PROP, st);
  } catch (err) {}
}

/* 앱(processNotice)의 서명과 같은 모양: updatedAt + '|' + 공백정리한 글 앞 300자 */
function mktNoticeSig_(text, at) {
  var t = String(text || '').replace(/\s+/g, ' ').replace(/^\s+|\s+$/g, '');
  if (t.length > 300) t = t.slice(0, 300);
  return String(at || '') + '|' + t;
}

function mktInboxPop_(now) {
  var box = pushGetObj_(MKT_INBOX_PROP, { v: 1, list: [] });
  var list = (box && box.list) || [], item = null, rest = [], i, it, changed = false;
  for (i = 0; i < list.length; i++) {
    it = list[i];
    if (!it) { changed = true; continue; }
    if (Number(it.exp || 0) <= now) { changed = true; continue; }     /* 만료는 버린다 */
    if (!item) { item = it; changed = true; continue; }                /* 가장 먼저 쌓인 1건 */
    rest.push(it);
  }
  if (changed) pushSetObj_(MKT_INBOX_PROP, { v: 1, list: rest });
  return item;
}

/* ?action=notice 응답을 「대리」 APK 에게만 증시 알림으로 바꿔 준다.
   · 대리가 아니거나(TV 관제용·관리자·김주임…) 앱(devk=apk)이 아니면 null → 실제 공지 그대로.
   · 첫 조회는 실제 공지를 기준선으로만 잡고(앱과 같은 규칙: 첫 응답은 알림 없음),
     실제 공지가 새로 바뀌면 그것을 먼저 내보낸다.
   · 새 알림이 없으면 지난번에 준 글을 그대로 다시 준다 — 앱의 서명(updatedAt|글)이 안 바뀌어
     실제 공지가 시장 알림 뒤로 돌아올 때 같은 공지가 두 번 울리지 않는다. */
function marketNoticeFor_(p) {
  try {
    if (!p) return null;
    var acc = accountByAuth(normText(p.auth).toLowerCase());
    if (!acc || acc.tv || !mktRoleOk_(acc.role)) return null;
    if (normText(p.devk).toLowerCase() !== 'apk') return null;
    var dev = normText(p.dev).replace(/[^A-Za-z0-9_.:-]/g, '').slice(0, 48) || 'apk';
    var real = noticeLoad() || {};
    var realText = normText(real.text), realAt = normText(real.updatedAt);
    var realSig = mktNoticeSig_(realText, realAt);
    var st = pushGetObj_(MKT_APK_PROP, { v: 1, list: {} });
    if (!st || typeof st !== 'object' || !st.list) st = { v: 1, list: {} };
    var now = Date.now();
    var d = st.list[dev];
    if (!d) {     /* 첫 조회 — 기준선만 */
      st.list[dev] = { real: realSig, last: null, at: now };
      mktApkSave_(st);
      return null;
    }
    if (realText && realSig !== d.real) {      /* 진짜 공지가 새로 생기면 그것을 먼저 */
      d.real = realSig; d.last = { text: realText, at: realAt }; d.at = now;
      mktApkSave_(st);
      return null;
    }
    if (!realText && d.real !== realSig) d.real = realSig;
    var item = mktInboxPop_(now);
    if (item) {
      d.last = { text: item.text, at: item.atIso }; d.at = now;
      mktApkSave_(st);
      return { text: item.text, updatedAt: item.atIso, by: '증시' };
    }
    d.at = now;
    mktApkSave_(st);
    if (d.last && d.last.text) return { text: d.last.text, updatedAt: d.last.at || '', by: '' };
    return null;
  } catch (err) { return null; }
}

/* 관리자 진단(?action=market_diag) — 저장된 상태만 본다(외부 호출 없음) */
function marketDiag_() {
  var k = mktKstParts_(Date.now());
  var out = { ok: true, build: BUILD, kst: k.iso + ' ' + k.hm, kr: null, usDone: null, usProps: [], inbox: null, apk: null, log: null };
  try { out.kr = pushGetObj_('mkt.kr.' + k.iso, null); } catch (e1) {}
  try { out.usDone = pushGetObj_(MKT_US_DONE_PROP, null); } catch (e2) {}
  try {
    var all = PropertiesService.getScriptProperties().getProperties(), ks = [], kk;
    for (kk in all) if (Object.prototype.hasOwnProperty.call(all, kk) && kk.indexOf('mkt.us.') === 0 && kk !== MKT_US_DONE_PROP) ks.push(kk);
    ks.sort();
    out.usProps = ks.slice(-5).map(function (p) { return { key: p, val: pushGetObj_(p, null) }; });
  } catch (e3) {}
  try { out.inbox = pushGetObj_(MKT_INBOX_PROP, null); } catch (e4) {}
  try { out.apk = pushGetObj_(MKT_APK_PROP, null); } catch (e5) {}
  try { out.log = pushGetObj_(MKT_LOG_PROP, null); } catch (e6) {}
  return out;
}

/* 편집기에서 한 번 실행하는 실제 조회 시험 — 4개 지수(Yahoo)를 지금 읽어 값·등락률·단계를 돌려준다 */
function marketProbe() {
  var k = mktKstParts_(Date.now());
  var out = { build: BUILD, at: new Date().toISOString(), kst: k.iso + ' ' + k.hm + ' (' + mktWeekKor_(k.dow) + ')', kr: {}, us: {}, krState: null, usDone: null };
  var i, x, q;
  for (i = 0; i < MKT_KR_INDICES.length; i++) {
    x = MKT_KR_INDICES[i]; q = mktFetchQuote_(x.sym);
    out.kr[x.key] = { name: x.name, sym: x.sym, ok: !!q.ok, pct: q.pctR, price: q.price ? Math.round(q.price * 100) / 100 : null,
      prevClose: q.prevClose ? Math.round(q.prevClose * 100) / 100 : null, sessionDay: q.sessionDay || '',
      level: q.ok ? mktLevel_(q.pct) : null, err: q.err || '' };
  }
  for (i = 0; i < MKT_US_INDICES.length; i++) {
    x = MKT_US_INDICES[i]; q = mktFetchQuote_(x.sym);
    out.us[x.key] = { name: x.name, sym: x.sym, ok: !!q.ok, pct: q.pctR, price: q.price ? Math.round(q.price * 100) / 100 : null,
      prevClose: q.prevClose ? Math.round(q.prevClose * 100) / 100 : null, sessionDay: q.sessionDay || '',
      level: q.ok ? mktLevel_(q.pct) : null, err: q.err || '' };
  }
  try { out.krState = pushGetObj_('mkt.kr.' + k.iso, null); } catch (e1) {}
  try { out.usDone = pushGetObj_(MKT_US_DONE_PROP, null); } catch (e2) {}
  Logger.log(JSON.stringify(out));
  return out;
}

/* ═══════════════════════════════════════════════════════════════════════════
   📉 증시 현황 조회 (?action=market, v46, 2026-12-18) — 대리 앱 「📉 증시」 확인창용
   ───────────────────────────────────────────────────────────────────────────
   · 코스피(^KS11)·코스닥(^KQ11)·S&P500(^GSPC)·나스닥(^IXIC) 현재 지수·전일 대비 등락률.
   · 기존 mktFetchQuote_ (Yahoo 일봉 1개월) 를 그대로 재사용한다.
   · 90초 캐시(스크립트 속성 mkt.quote.v1) — 여러 기기·잦은 열기가 Yahoo 를 반복 호출하지 않는다.
     fresh=1(새로고침)이면 캐시를 건너뛰지만, 방금(10초 안) 읽은 값이 있으면 그것을 그대로 준다.
   · 대리 직책 계정만 응답한다(다른 직책은 forbidden, 토큰 없음은 unauthorized).
   · 일부 지수 조회가 실패하면 직전 캐시 값(stale)으로 채우고, 없으면 그 지수만 ok:false.
   ═══════════════════════════════════════════════════════════════════════════ */
var MKT_QUOTE_PROP = 'mkt.quote.v1';
var MKT_QUOTE_TTL_MS = 90 * 1000;        /* 캐시 90초(1~2분 권장) */
var MKT_QUOTE_MIN_FRESH_MS = 10 * 1000;  /* 새로고침도 10초 안에는 Yahoo 재호출 안 함 */

/* 요청 토큰의 직책(계정이 아니면 '' — 서비스 토큰 등) */
function marketRoleOf_(tok) {
  var a = null;
  try { a = accountByAuth(normText(tok).toLowerCase()); } catch (e) { a = null; }
  return a ? normText(a.role) : '';
}

function marketQuoteBuild_(now, prevMap) {
  var indices = [], i, x, q, p, list = MKT_KR_INDICES.concat(MKT_US_INDICES);
  for (i = 0; i < list.length; i++) {
    x = list[i];
    q = mktFetchQuote_(x.sym);
    if (q && q.ok) {
      indices.push({ key: x.key, name: x.name, sym: x.sym, ok: true, price: q.price, prevClose: q.prevClose,
        pct: q.pctR, level: mktLevel_(q.pct), sessionDay: q.sessionDay, err: '' });
    } else {
      p = prevMap ? prevMap[x.key] : null;      /* 실패한 지수는 직전에 읽은 값으로 대신(있으면) */
      if (p && p.ok) {
        indices.push({ key: x.key, name: x.name, sym: x.sym, ok: true, price: p.price, prevClose: p.prevClose,
          pct: p.pct, level: p.level || 0, sessionDay: p.sessionDay || '', err: (q && q.err) || 'stale', stale: true });
      } else {
        indices.push({ key: x.key, name: x.name, sym: x.sym, ok: false, price: null, prevClose: null,
          pct: null, level: 0, sessionDay: '', err: (q && q.err) || 'fail' });
      }
    }
  }
  var live = 0;
  for (i = 0; i < indices.length; i++) if (indices[i].ok && !indices[i].stale) live++;
  return { ok: true, at: now, atIso: mktIsoStamp_(now), indices: indices, liveCount: live };
}

function marketQuote_(p) {
  var now = Date.now();
  var c = null;
  try { c = pushGetObj_(MKT_QUOTE_PROP, null); } catch (e0) { c = null; }
  var age = (c && c.at) ? (now - Number(c.at)) : -1;
  var fresh = !!(p && (p.fresh === '1' || p.fresh === 1 || p.fresh === true));
  var cacheOk = !!(c && c.ok && c.indices && age >= 0 && age < MKT_QUOTE_TTL_MS);
  /* 캐시가 살아 있고, 새로고침이 아니거나 방금(10초 안) 읽은 값이면 Yahoo 를 다시 치지 않는다 */
  if (cacheOk && (!fresh || age < MKT_QUOTE_MIN_FRESH_MS)) {
    return { ok: true, at: c.at, atIso: c.atIso || mktIsoStamp_(c.at), cached: true, ttlMs: MKT_QUOTE_TTL_MS,
      indices: c.indices, liveCount: Number(c.liveCount) || 0 };
  }
  var prevMap = {};
  if (c && c.indices) {
    for (var i = 0; i < c.indices.length; i++) {
      if (c.indices[i] && c.indices[i].ok) prevMap[c.indices[i].key] = c.indices[i];
    }
  }
  var out = marketQuoteBuild_(now, prevMap);
  try {
    if (out.liveCount > 0) {
      pushSetObj_(MKT_QUOTE_PROP, { v: 1, ok: true, at: out.at, atIso: out.atIso, indices: out.indices, liveCount: out.liveCount });
    }
  } catch (e1) {}
  out.cached = false; out.ttlMs = MKT_QUOTE_TTL_MS;
  return out;
}

/* 편집기에서 한 번 실행하는 증시 현황 API 시험 — ?action=market 응답을 그대로 돌려준다 */
function marketApiProbe() {
  var r = marketQuote_({ fresh: '1' });
  Logger.log(JSON.stringify(r));
  return r;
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
      holidays: (authOk(p.auth, p.ver) ? pushHolidaysOut_() : null), build: BUILD });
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
    if (p.action === 'market_diag') {
      /* v44 — 증시 하락 알림 상태(관리자만) */
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(marketDiag_());
    }
    if (p.action === 'market') {
      /* v46 — 대리 앱 「📉 증시」 확인창: 코스피·코스닥·S&P500·나스닥 현재 지수·등락률(대리 직책만) */
      if (!authOk(p.auth, p.ver)) return unauthorized();
      var mktRole = marketRoleOf_(p.auth);
      if (mktRole && !mktRoleOk_(mktRole)) return out({ ok: false, error: 'forbidden' });
      return out(marketQuote_(p));
    }
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
  return doGetMain(e);
}
