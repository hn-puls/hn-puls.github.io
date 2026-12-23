#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v104 — 일반 직원 웹 알림 허용 안내·재표시 시험 (dukpy — 실제 index.html 실행)

chris 님 지시(2026-12-19, 지니 전달):
  · 관리자(isAdmin) · 관제용 · 네이티브 APK(HnNative) · /tv 관제판은 예외.
  · 일반 직원이 웹에 로그인했을 때 알림 허용이 안 되어 있거나(Notification 없음 ·
    permission !== 'granted') 웹 푸시 구독이 없으면 메인 화면에 안내 창(#permask)과
    상단 배너(#noti_bar)를 보여 준다.
  · [알림 켜기] → 권한 요청 → pushManager.subscribe(pushSub) → 서버 등록.
  · 닫기를 눌러도 상단 배너는 남고, 탭 이동 · 날짜 이동 · 앱 재진입 · 새로고침 ·
    배너 클릭 때 안내 창이 다시 뜬다(같은 화면에서 1초마다 되풀이되지 않는다).
  · 차단(denied) · 미지원(아이폰 Safari 탭 등)에는 안드로이드 · PC · 아이폰/iPad
    설정 방법을 창 안에 쉬운 말로 안내한다.

    python3 tools/test_web_notif_guide.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

check = W.check

SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
SW_JS = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
BUILD_JSON = json.load(open(os.path.join(ROOT, 'build.json'), encoding='utf-8'))

UA_ANDROID = 'Mozilla/5.0 (Linux; Android 14; SM-G991N) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36'
UA_IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1'
UA_PC = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'


def mk(role='대리', perm='default', sub=None, ua=UA_ANDROID,
       req=None, no_notification=False, supported=True, login=True, sub_fail=False):
    """직원 웹 화면 하나 — Notification · serviceWorker · PushManager 를 흉내 낸다."""
    w = W.Web('index.html')
    if login:
        w.login(role)
    sub_js = 'null' if sub is None else ('{ endpoint: %s, toJSON: function(){ return { endpoint: %s }; } }'
                                        % (json.dumps(sub), json.dumps(sub)))
    req_js = json.dumps(req) if req is not None else 'null'
    setup = """
    navigator.userAgent = %s;
    __NOTIF = { permission: %s, requestPermission: function(cb){
      window.__askCalls = (window.__askCalls || 0) + 1;
      var r = %s;
      if (r) { __NOTIF.permission = r; }
      var p = Promise.resolve(r || __NOTIF.permission);
      if (cb) p.then(cb);
      return p;
    } };
    window.__askCalls = 0; window.__subCalls = 0; window.__regCalls = [];
    window.__hasSub = %s;
    """ % (json.dumps(ua), json.dumps(perm), req_js, 'true' if sub is not None else 'false')
    if no_notification:
        setup += "Notification = undefined; window.PushManager = undefined; navigator.serviceWorker = undefined;\n"
    else:
        setup += "Notification = __NOTIF;\n"
        if supported:
            setup += """
            window.PushManager = function(){};
            var __subObj = { endpoint: 'https://push.example/abc', toJSON: function(){ return { endpoint: 'https://push.example/abc' }; } };
            navigator.serviceWorker = { getRegistration: function(){ return Promise.resolve({ pushManager: {
              getSubscription: function(){ return Promise.resolve(window.__hasSub ? __subObj : null); },
              subscribe: function(o){ window.__subCalls++; if (window.__subFail) return Promise.reject(new Error('push unavailable')); window.__hasSub = true; return Promise.resolve(__subObj); } } }); } };
            window.__subFail = %s;
            """ % ('true' if sub_fail else 'false')
        else:
            setup += "window.PushManager = undefined; navigator.serviceWorker = undefined;\n"
    setup += """
    notiKey = function (cb) { cb('BOrSomeTestKey'); };
    notiRegister = function (sub, force) { window.__regCalls.push([sub && (sub.endpoint || ''), !!force]); };
    STARTED = true;
    """
    w.set(setup)
    return w


def info(w):
    return w.val("""({
      open: WNOTI.open, st: WNOTI.st, busy: WNOTI.busy,
      maskHidden: __ELS['permask'] ? __ELS['permask'].hidden : null,
      barHidden: __ELS['noti_bar'] ? __ELS['noti_bar'].hidden : null,
      tx: __ELS['noti_bar_tx'] ? __ELS['noti_bar_tx'].textContent : '',
      cls: __ELS['noti_bar_btn'] ? __ELS['noti_bar_btn'].className : '',
      title: __ELS['permask_t'] ? __ELS['permask_t'].textContent : '',
      body: __ELS['permask_m'] ? __ELS['permask_m'].innerHTML : '',
      ok: __ELS['permask_ok'] ? __ELS['permask_ok'].textContent : '',
      okHidden: __ELS['permask_ok'] ? __ELS['permask_ok'].hidden : null,
      no: __ELS['permask_no'] ? __ELS['permask_no'].textContent : '',
      toast: __ELS['toast'] ? __ELS['toast'].textContent : ''
    })""")


def static_checks():
    # ── 1. 마크업 ────────────────────────────────────────────────────────
    check('안내 창 #permask 마크업 · [알림 켜기](#permask_ok) · [닫기](#permask_no)',
          'id="permask"' in SRC and 'id="permask_ok"' in SRC and 'id="permask_no"' in SRC
          and 'data-act="permok"' in SRC and 'data-act="permno"' in SRC
          and '>알림 켜기</button>' in SRC and '>닫기</button>' in SRC)
    check('옛 차단 화면 #permblock · 「알림을 허용해야 사용할 수 있습니다」 제거',
          'id="permblock"' not in SRC and '알림을 허용해야 사용할 수 있습니다' not in SRC
          and 'permBlock' not in SRC and 'permRetry' not in SRC and 'data-act="permon"' not in SRC)
    check('상단 배너 #noti_bar · data-act="notihome" 그대로',
          'id="noti_bar"' in SRC and 'id="noti_bar_btn"' in SRC and 'data-act="notihome"' in SRC)
    check('차단 상태 배너 색(.notibar>button.warn) CSS',
          '.notibar>button.warn{' in SRC and '.notibar>button.warn:active' in SRC)
    check('안내 카드(.permask-m .wgd) CSS — 차단/아이폰 설정 방법',
          '.permask-m .wgd{' in SRC and '.permask-m .wgd-h{' in SRC and '.permask-m .wgd-b{' in SRC)
    check('안내 본문 스크롤(max-height) — 390px 에서 넘치지 않게',
          '.permask-m{' in SRC and 'max-height:58vh;overflow-y:auto' in SRC)

    # ── 2. 함수 ──────────────────────────────────────────────────────────
    for fn in ('function pushSub()', 'function wnotiCheck(show, force)', 'function wnotiOpen_(st)',
               'function wnotiClose_()', 'function wnExempt_()', 'function wnotiReentry_()',
               'function wnState_(cb)', 'function wnGuideHtml_(kind)', 'function wnotiPaint_(st)',
               'function wnSubscribe_(reg, finish)'):
        check('함수 있음 — ' + fn, fn in SRC)
    check('pushSub 는 [알림 켜기] → permOk → pushSub',
          'function permOk() { pushSub(); }' in SRC and "else if (act === 'permok') permOk();" in SRC)
    check('닫기(permNo)는 안내 창을 닫고 자동 재표시를 억제한다(차단·window.close 없음)',
          'function permNo() { wnSuppressSet_(); wnotiClose_(); }' in SRC and 'window.close' not in SRC[SRC.find('function permNo()'):SRC.find('function notiAfterGrant')])

    # ── 3. 예외 조건 ────────────────────────────────────────────────────
    ex = SRC[SRC.find('function wnExempt_()'):SRC.find('function permAskable()')]
    for tok, label in [('isNativeApp()', '네이티브 APK'), ('isAdmin()', '관리자'),
                       ('wnRoleTv_()', '관제용'), ('permIsTv()', '/tv 관제판')]:
        check('wnExempt_ — 예외 ' + label, tok in ex)
    check("wnRoleTv_ 는 roleNow() === '관제용'", "function wnRoleTv_() { return roleNow() === '관제용'; }" in SRC)
    pa = SRC[SRC.find('function permAskable()'):SRC.find('function wnPerm_()')]
    check('permAskable — 네이티브 앱은 웹 안내를 묻지 않음(기존 test_notif_gate 유지)',
          'if (isNativeApp()) return false;' in pa)
    check('permAskable — 관리자·관제용·/tv 예외', 'return !wnExempt_();' in pa)

    # ── 4. 재표시 연결 ──────────────────────────────────────────────────
    st = SRC[SRC.find('function startApp()'):SRC.find('/* ── 새 화면으로 저절로 바뀌기')]
    check('startApp — 로그인 직후·메인 진입 시 wnotiCheck(true)', 'wnotiCheck(true);' in st)
    check('startApp — notiCap 뒤 wnotiCheck(false) 로 완료 상태 반영', 'wnotiCheck(false)' in st)
    tab = SRC[SRC.find('function setTab(t)'):SRC.find('function onAction(act, el)')]
    check('setTab — 탭 이동 시 wnotiCheck(true)', 'wnotiCheck(true);' in tab)
    gd = SRC[SRC.find('function goDate(iso, key)'):SRC.find('function stepDate(n)')]
    check('goDate — 날짜 이동(go) 시 wnotiCheck(true) (배차 상세 열 때는 제외)', 'if (!key) wnotiCheck(true);' in gd)
    check('visibilitychange — 재진입 시 wnotiReentry_()', "wnotiReentry_();                   /* v104" in SRC)
    check('pageshow — 뒤로 가기·탭 복원 시 wnotiReentry_()',
          "window.addEventListener('pageshow', function () { wnotiReentry_(); }, false);" in SRC)
    check('boot 에서 옛 첫 실행 차단 팝업(permGateCheck) 제거', 'permGateCheck' not in SRC)
    lo = SRC[SRC.find('function logoutTap()'):SRC.find('function authLost()')]
    al = SRC[SRC.find('function authLost()'):SRC.find('function sha256Hex(')]
    check('로그아웃·인증 만료 시 알림 배너·안내 창 닫기',
          'notiHomeShow(false); wnotiClose_();' in lo and 'notiHomeShow(false); wnotiClose_();' in al)
    check('notiHomeTap(배너 클릭) — 웹은 안내 창을 연다(억제 무시 force)', 'if (wnExempt_()) return;\n  wnotiCheck(true, true);' in SRC)
    hs = SRC[SRC.find('function notiHomeShow'):SRC.find('function notiHomeBusy')]
    check('notiHomeShow — 관리자 모드 숨김 가드 유지', 'isAdmin()' in hs)
    sy = SRC[SRC.find('function notiHomeSync'):SRC.find('function notiHomeTap')]
    check('notiHomeSync — 관리자 즉시 return 유지', 'if (isAdmin()) return;' in sy)
    check('notiHomeSync — 웹은 wnState_ 로 배너만 맞춘다(안내 창을 저절로 다시 열지 않음)',
          'wnState_(function (st) {' in sy and 'wnotiOpen_(st)' not in sy and 'wnotiCheck(true)' not in sy)
    check('notiHomeSync — 차단·꺼짐·미구독·미지원도 배너를 숨기지 않는다(옛 denied/LS_PUSH_OFF 가드 제거)',
          "permission || '') === 'denied') return;" not in sy and 'LS_PUSH_OFF' not in sy and 'notiCapCached()' not in sy)

    # ── 5. 안내 문구 — 차단 · 아이폰/iPad · PC ──────────────────────────
    gd_html = SRC[SRC.find('function wnGuideHtml_(kind)'):SRC.find('function permPaint(id, on)')]
    for tok, label in [('안드로이드', '안드로이드 폰'), ('크롬 · 삼성 인터넷', '크롬·삼성 인터넷'),
                       ('자물쇠', '주소창 자물쇠'), ('PC 브라우저', 'PC 브라우저'),
                       ('주소창 왼쪽의 <b>아이콘</b>', 'PC 주소창 왼쪽 아이콘'),
                       ('아이폰 · 아이패드', '아이폰·아이패드'), ('<b>공유</b>', '공유'),
                       ('<b>홈 화면에 추가</b>', '홈 화면에 추가'),
                       ('<b>앱으로 열기</b>', '홈 화면 앱으로 열기'),
                       ('<b>알림 허용</b>', '알림 허용')]:
        check('설정 안내 문구 — ' + label, tok in gd_html)
    check('차단 상태 — 「알림이 차단되어 있어요」 · [다시 확인]',
          "title = '알림이 차단되어 있어요';" in SRC and "okLabel = '다시 확인';" in SRC)

    # ── 6. 버전 v104 ────────────────────────────────────────────────────
    w = W.Web('index.html')
    check('웹 sw v111 — HN_SW · sw.js CACHE · build.json sw',
          w.val('HN_SW') == 'hn-puls-shell-v111' and "var CACHE = 'hn-puls-shell-v111';" in SW_JS
          and BUILD_JSON.get('sw') == 'hn-puls-shell-v111')
    check('build.json build = HN_BUILD · apk v2.1.18 배포',
          BUILD_JSON.get('build') == w.val('HN_BUILD') and BUILD_JSON.get('apk') == 'v2.1.18')
    check('v107 — PC 웹 달력 한 화면 배치(달력 좌 + 상세 우 2단 · 768px 이상 · calPcFit) · 자동 재표시 억제 저장(ds.wnoti.sup.v1)',
          'body.tabcal .hd, body.tabcal .tabbar, body.tabcal main{max-width:90rem}' in SRC
          and 'grid-template-columns:minmax(0,1fr) 22rem' in SRC
          and 'grid-auto-rows:minmax(0,1fr)' in SRC
          and 'function calPcFit()' in SRC and '--calH' in SRC
          and "var LS_WNOTI_SUP = 'ds.wnoti.sup.v1';" in SRC
          and 'if (!force && wnSuppressed_()) return;' in SRC)


def exempt_checks():
    wa = mk('관리자', 'default'); wa.set('wnotiCheck(true);')
    ia = info(wa)
    check('관리자 — 안내 창·배너 모두 숨김', ia['maskHidden'] is True and ia['barHidden'] is True and ia['open'] is False, ia)
    check('관리자 — permAskable false', wa.val('permAskable()') is False)
    wa.set('notiHomeSync();')
    check('관리자 — notiHomeSync 도 숨김 유지', info(wa)['barHidden'] is True)

    wb = mk('관제용', 'default'); wb.set('wnotiCheck(true);')
    ib = info(wb)
    check('관제용 — 안내 창·배너 모두 숨김', ib['maskHidden'] is True and ib['barHidden'] is True and ib['open'] is False, ib)
    check('관제용 — permAskable false', wb.val('permAskable()') is False)

    wc = mk('대리', 'default')
    wc.set("window.HnNative = { isNativeApp: function(){ return true; }, notifStatus: function(){ return 'default'; } }; wnotiCheck(true);")
    ic = info(wc)
    check('네이티브 APK — 웹 안내 창을 띄우지 않는다', ic['maskHidden'] is True and ic['open'] is False, ic)
    check('네이티브 APK — permAskable false', wc.val('permAskable()') is False)
    wc.set('notiHomeSync();')
    check('네이티브 APK — 배너는 기존 네이티브 경로 그대로(미허용이면 표시)', info(wc)['barHidden'] is False)

    wd = mk('대리', 'default'); wd.set("location.href = 'https://hn-puls.github.io/tv/index.html'; location.pathname = '/tv/index.html'; wnotiCheck(true);")
    check('/tv 관제판 — 안내 창 숨김', info(wd)['maskHidden'] is True and wd.val('wnExempt_()') is True)


def employee_checks():
    # default — 안내 창 + 배너
    w = mk('대리', 'default'); w.set('wnotiCheck(true);')
    i = info(w)
    check('직원 default — 상단 배너 표시 · 「알림이 꺼져 있어요」', i['barHidden'] is False and '알림이 꺼져 있어요' in i['tx'], i)
    check('직원 default — 안내 창 표시(open)', i['open'] is True and i['maskHidden'] is False and i['st'] == 'default', i)
    check('직원 default — 제목 「배차 알림을 켜 주세요」 · 버튼 [알림 켜기] · [닫기]',
          i['title'] == '배차 알림을 켜 주세요' and i['ok'] == '알림 켜기' and i['no'] == '닫기', i)
    check('직원 default — 본문에 알림 켜기 안내', '알림 켜기' in i['body'] and '알림 허용' in i['body'], i['body'])
    check('직원 default — permAskable true', w.val('permAskable()') is True)

    # 닫기 → 배너는 남고, 자동 재표시는 억제된다(v106 — 2026-12-21 chris 님 지시: 반복 노출 금지)
    w.set('permNo();')
    i = info(w)
    check('닫기 — 안내 창만 닫히고 상단 배너는 그대로 남는다', i['open'] is False and i['maskHidden'] is True and i['barHidden'] is False, i)
    check('닫기 — 재표시 억제를 localStorage(ds.wnoti.sup.v1)에 저장', w.raw("localStorage.getItem('ds.wnoti.sup.v1')") == '1')
    check('닫기 — 앱을 막지 않는다(차단 화면 없음)', 'permblock' not in w.raw("Object.keys(__ELS).join(',')"))
    w.set("setTab('res');")
    i = info(w)
    check('닫은 뒤 탭 이동(setTab) — 안내 창이 다시 뜨지 않는다(배너만 유지)', i['open'] is False and i['maskHidden'] is True and i['barHidden'] is False, i)
    w.set('wnotiReentry_();')
    i = info(w)
    check('닫은 뒤 앱 재진입(visibilitychange/pageshow) — 안내 창이 다시 뜨지 않는다', i['open'] is False and i['maskHidden'] is True, i)
    w.set("goDate('2026-12-21');")
    i = info(w)
    check('닫은 뒤 날짜 이동(goDate) — 안내 창이 다시 뜨지 않는다', i['open'] is False and i['maskHidden'] is True, i)
    w.set('notiHomeTap();')
    i = info(w)
    check('닫은 뒤 배너 클릭(notiHomeTap) — 직접 누르면 안내 창이 다시 열린다(force)', i['open'] is True and i['maskHidden'] is False, i)
    w.set('permNo(); wnotiCheck(false);')
    i = info(w)
    check('주기 갱신(wnotiCheck(false))은 닫힌 안내 창을 다시 열지 않고 배너만 맞춘다',
          i['open'] is False and i['maskHidden'] is True and i['barHidden'] is False, i)
    w.set("setTab('bus');")
    i = info(w)
    check("닫은 뒤 탭 이동('bus')도 다시 띄우지 않는다", i['open'] is False and i['maskHidden'] is True)

    # granted + 구독 없음
    w2 = mk('김주임', 'granted', sub=None); w2.set('wnotiCheck(true);')
    i = info(w2)
    check('직원 granted · 미구독 — 안내 창 [알림 켜기] · 배너 표시', i['st'] == 'nosub' and i['open'] is True
          and i['barHidden'] is False and i['ok'] == '알림 켜기', i)
    check('직원 granted · 미구독 — 본문에 구독 안내', '구독' in i['body'], i['body'])

    # granted + 구독 완료 → 바로 숨김
    w3 = mk('김주임', 'granted', sub='https://push.example/abc'); w3.set('wnotiCheck(true);')
    i = info(w3)
    check('직원 granted · 구독 완료 — 안내 창·배너 즉시 숨김',
          i['st'] == 'ok' and i['open'] is False and i['maskHidden'] is True and i['barHidden'] is True, i)
    w3.set('notiHomeSync();')
    check('구독 완료 상태에서 notiHomeSync — 배너 숨김 유지', info(w3)['barHidden'] is True)

    # 차단(denied)
    w4 = mk('대리', 'denied'); w4.set('wnotiCheck(true);')
    i = info(w4)
    check('직원 denied — 상태 denied · 제목 「알림이 차단되어 있어요」 · [다시 확인]',
          i['st'] == 'denied' and i['title'] == '알림이 차단되어 있어요' and i['ok'] == '다시 확인', i)
    check('직원 denied — 상단 배너 표시(빨간 warn) · 「차단되어 있어요」',
          i['barHidden'] is False and i['cls'] == 'warn' and '차단' in i['tx'], i)
    for tok, label in [('안드로이드 폰', '안드로이드 안내'), ('자물쇠', '자물쇠 → 알림 허용'),
                       ('크롬 · 삼성 인터넷', '크롬/삼성 인터넷'), ('PC 브라우저', 'PC 안내'),
                       ('주소창 왼쪽의', '주소창 왼쪽 아이콘'), ('아이폰 · 아이패드', '아이폰/iPad 안내'),
                       ('홈 화면에 추가', '홈 화면에 추가'), ('앱으로 열기', '홈 화면 앱으로 열기')]:
        check('차단 안내 — ' + label, tok in i['body'], i['body'][:120])
    w4.set('notiHomeSync();')
    check('차단 상태에서도 notiHomeSync 배너 숨김 없음', info(w4)['barHidden'] is False)

    # Notification 없음 — 아이폰 Safari
    w5 = mk('대리', 'denied', no_notification=True, ua=UA_IPHONE)
    w5.set('wnotiCheck(true);')
    i = info(w5)
    check('아이폰 Safari(Notification 없음) — 상태 nosupport · 홈 화면 추가 안내',
          i['st'] == 'nosupport' and '홈 화면' in i['title'] and '공유' in i['body']
          and '홈 화면에 추가' in i['body'] and '앱으로 열기' in i['body'], i)
    check('미지원 — [알림 켜기] 버튼 숨김 · 배너는 표시',
          i['okHidden'] is True and i['barHidden'] is False and '방법 보기' in i['tx'], i)

    # Notification 없음 — PC/안드로이드 최신 브라우저
    w6 = mk('대리', 'default', no_notification=True, ua=UA_PC)
    w6.set('wnotiCheck(true);')
    i = info(w6)
    check('Notification 없는 PC 브라우저 — 상태 nosupport · 최신 브라우저 안내',
          i['st'] == 'nosupport' and '이 브라우저에서는 알림을 켤 수 없어요' in i['title'] and '크롬' in i['body'], i)

    # granted 인데 PushManager/serviceWorker 없음 → nosupport
    w7 = mk('대리', 'granted', supported=False); w7.set('wnotiCheck(true);')
    check('granted · 푸시 미지원 — 상태 nosupport 로 안내', info(w7)['st'] == 'nosupport')


def push_sub_checks():
    # 허용 → 구독 → 서버 등록 → 완료되면 사라짐
    w = mk('대리', 'default', sub=None, req='granted')
    w.set('wnotiCheck(true);')
    w.set('permOk();')
    i = info(w)
    check('알림 켜기 — 권한 요청(requestPermission) 1회', w.val('window.__askCalls') == 1)
    check('알림 켜기 — pushManager.subscribe 호출', w.val('window.__subCalls') == 1)
    check('알림 켜기 — 서버 등록(notiRegister)까지 이어짐',
          w.val('window.__regCalls') == [['https://push.example/abc', True]], w.val('window.__regCalls'))
    check('알림 켜기 — 완료 후 상태 ok · 안내 창·배너 즉시 숨김',
          i['st'] == 'ok' and i['open'] is False and i['maskHidden'] is True and i['barHidden'] is True, i)
    check('알림 켜기 — 완료 안내 toast', '켰습니다' in i['toast'], i['toast'])

    # 이미 구독이 있으면 (구독 완료) 안내 창이 뜨지 않는다
    w0 = mk('대리', 'granted', sub='https://push.example/abc'); w0.set('wnotiCheck(true);')
    check('이미 허용·구독된 기기 — 로그인해도 안내 창이 뜨지 않는다', info(w0)['open'] is False)

    # granted · 미구독 — 권한 창 없이 바로 구독
    w2 = mk('김주임', 'granted', sub=None)
    w2.set('wnotiCheck(true); permOk();')
    i = info(w2)
    check('granted·미구독 — 권한 요청 없이 바로 구독(pushSub)',
          w2.val('window.__askCalls') == 0 and w2.val('window.__subCalls') == 1
          and i['st'] == 'ok' and i['maskHidden'] is True and i['barHidden'] is True, i)

    # 거절 → 차단 안내로 바뀜 · 배너 유지
    w3 = mk('위주임', 'default', sub=None, req='denied')
    w3.set('wnotiCheck(true); permOk();')
    i = info(w3)
    check('권한 창에서 거절 — 상태 denied · 차단 안내 창으로 바뀜 · 배너 유지',
          i['st'] == 'denied' and i['title'] == '알림이 차단되어 있어요' and i['ok'] == '다시 확인'
          and i['open'] is True and i['barHidden'] is False, i)

    # 권한 창 닫기(default) → 안내 창·배너 유지
    w4 = mk('팀장', 'default', sub=None, req=None)
    w4.set('wnotiCheck(true); permOk();')
    i = info(w4)
    check('권한 창을 그냥 닫으면(default) — 안내 창·배너 유지 · 다시 시도 가능',
          i['st'] == 'default' and i['open'] is True and i['barHidden'] is False
          and i['ok'] == '알림 켜기' and i['busy'] is False, i)

    # 다시 확인(denied → 설정에서 허용됨) → 구독까지 이어짐
    w5 = mk('대리', 'denied', sub=None)
    w5.set('wnotiCheck(true);')
    w5.set("__NOTIF.permission = 'granted';")
    w5.set('permOk();')
    i = info(w5)
    check('차단 안내 [다시 확인] — 설정에서 허용되면 구독으로 이어져 완료',
          w5.val('window.__subCalls') == 1 and i['st'] == 'ok' and i['maskHidden'] is True and i['barHidden'] is True, i)

    # denied 상태에서 [다시 확인] 눌러도 아직 denied 면 그대로 안내
    w6 = mk('대리', 'denied', sub=None)
    w6.set('wnotiCheck(true); permOk();')
    i = info(w6)
    check('차단 상태에서 [다시 확인] — 아직 차단이면 안내 유지(권한 창 강요 없음)',
          i['st'] == 'denied' and i['open'] is True and i['barHidden'] is False, i)


def pc_nosub_checks():
    # PC 브라우저: granted 인데 구독 없음(nosub) → [알림 켜기] → subscribe 실패.
    # v106: 실패 후 무조건 wnotiCheck(true)로 다시 열지 않고, 실패 이유를 창 안에 보여 주며
    #       자동 재표시를 억제한다(반복 노출 금지). 배너 클릭(force)으로만 다시 연다.
    w = mk('김주임', 'granted', sub=None, ua=UA_PC, sub_fail=True)
    w.set('wnotiCheck(true);')
    i = info(w)
    check('PC granted·미구독 — nosub 안내 창', i['st'] == 'nosub' and i['open'] is True and i['barHidden'] is False, i)
    w.set('permOk();')
    i = info(w)
    check('PC 구독 실패 — subscribe 시도 1회 · busy 해제', w.val('window.__subCalls') == 1 and i['busy'] is False, i)
    check('PC 구독 실패 — 상태 nosub 그대로 · 창은 반복 재호출 없이 열린 채', i['st'] == 'nosub' and i['open'] is True and i['maskHidden'] is False, i)
    check('PC 구독 실패 — 실패 이유를 창 안에 자연스럽게 표시(.werr)', 'werr' in i['body'] and '구독' in i['body'], i['body'])
    check('PC 구독 실패 — 자동 재표시 억제 저장(ds.wnoti.sup.v1)', w.raw("localStorage.getItem('ds.wnoti.sup.v1')") == '1')
    check('PC 구독 실패 — 실패 안내 toast', '구독' in i['toast'] or '알림' in i['toast'], i['toast'])
    w.set('wnotiClose_(); setTab(\'res\');')
    i = info(w)
    check('PC 구독 실패 뒤 탭 이동 — 안내 창이 다시 뜨지 않는다', i['open'] is False and i['maskHidden'] is True and i['barHidden'] is False, i)
    w.set('wnotiReentry_();')
    i = info(w)
    check('PC 구독 실패 뒤 재진입(wnotiReentry_) — 안내 창이 다시 뜨지 않는다', i['open'] is False and i['maskHidden'] is True, i)
    w.set('notiHomeTap();')
    i = info(w)
    check('PC 구독 실패 뒤 배너 클릭 — 직접 누르면 다시 열려 재시도 가능', i['open'] is True and i['maskHidden'] is False, i)
    w.set('window.__subFail = false; permOk();')
    i = info(w)
    check('PC 재시도 성공 — 상태 ok · 안내 창·배너 숨김 · 억제 해제',
          w.val('window.__subCalls') == 2 and i['st'] == 'ok' and i['open'] is False
          and i['maskHidden'] is True and i['barHidden'] is True
          and w.raw("localStorage.getItem('ds.wnoti.sup.v1')") is None, i)

    # PC 브라우저 granted·nosub 에서 [닫기] → 자동 재표시 억제
    w2 = mk('김주임', 'granted', sub=None, ua=UA_PC)
    w2.set('wnotiCheck(true); permNo();')
    i = info(w2)
    check('PC nosub [닫기] — 창 닫힘 · 배너 유지 · 억제 저장',
          i['open'] is False and i['barHidden'] is False and w2.raw("localStorage.getItem('ds.wnoti.sup.v1')") == '1', i)
    w2.set('setTab(\'cal\'); wnotiReentry_();')
    i = info(w2)
    check('PC nosub [닫기] 뒤 탭 이동·재진입 — 팝업 반복 없음', i['open'] is False and i['maskHidden'] is True, i)
    w2.set('notiHomeTap();')
    check('PC nosub [닫기] 뒤 배너 클릭 — 다시 열림', info(w2)['open'] is True)

    # 모바일(안드로이드) 정상 구독 흐름 — v106 변경에도 그대로 성공
    w3 = mk('대리', 'granted', sub=None, ua=UA_ANDROID)
    w3.set('wnotiCheck(true); permOk();')
    i = info(w3)
    check('모바일 정상 구독 흐름 — 영향 없음(구독 성공·안내 숨김)',
          w3.val('window.__subCalls') == 1 and i['st'] == 'ok' and i['open'] is False
          and i['maskHidden'] is True and i['barHidden'] is True, i)
    check('모바일 라벨 글자 수 — 768px 미만은 기존 7자(중간 모드)', w3.val('calLabChars()') == 7)


def main():
    static_checks()
    exempt_checks()
    employee_checks()
    push_sub_checks()
    pc_nosub_checks()
    return W.report()


if __name__ == '__main__':
    sys.exit(main())
