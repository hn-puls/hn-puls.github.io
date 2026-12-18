#!/usr/bin/env python3
"""초기 비밀번호(8669…) 미변경 경고 · 관리자 통합 현황 시험 (2026-12-18 지시)

  · Apps Script: 로그인·본인 변경·관리자 변경에서 앱이 알려 준 `pwdef`(1=초기 비번 86690000~86699999, 0=개인 비번)만으로
    계정의 pwState(default/changed)·시각을 기록한다. 비밀번호 원문·해시는 응답·계정 현황에 넣지 않는다.
    presence 응답에 내 pwState 가 실리고, access 는 초기비번 계정의 마지막 접속 시각을 남긴다.
    admin_devices 는 직책별 pwState 목록과 기기별 알림 허용(noti) 상태를 돌려준다.
  · index.html: 입력한 비밀번호가 8669 로 시작하면 화면에 「초기 비밀번호를 변경해 주세요」 배너 +
    비밀번호 변경 화면으로 바로 가기. 개인 비번으로 바꾼 계정(state 0)에는 배너가 없다.
    예전 자동 로그인 기기(pwdef 모름)는 한 번 현재 비밀번호로 확인(원문 미저장) 후 상태를 기록한다.
    관리자 [폰별 알림 현황] 맨 위에 직책별 비밀번호 변경 여부 + 알림 허용 여부를 나란히 보여 준다.
  · tv.html·android/: TV 는 로그인 대상이 아니어서 경고 없음, APK 는 네이티브 vret 알림만 오늘 날짜로
    거르므로 수정 없이 웹+서버만으로 동작(소스 확인).

    python3 tools/test_pw_default.py
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402
import webtest as W                                  # noqa: E402

check = W.check
GS_PATH = os.path.join(ROOT, 'apps-script.gs')
GS = open(GS_PATH, encoding='utf-8').read()
INDEX = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
TV = open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read()
SALT = ':hn-puls-auth-2026'
BASE_NOW = 1797217200000            # gstest 가 고정한 2026-12-14 12:00 KST (ms)
G.GS_PATH = GS_PATH
G.GS_TODAY = '2026-12-14'


def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def esc_js(s):
    return json.dumps(s, ensure_ascii=False)


GRID = [
    ['12월 14일 (월)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def server_checks():
    T = G.js(G.TOKEN)
    ADM = G.js(G.ADMIN_TOKEN)
    NEWTOK = 'd' * 64            # 대리 개인 비번 토큰(시험용 가짜)
    NEWHASH = 'e' * 64
    TEAMTOK = G.ROLE_TOKENS['팀장']
    gets = []

    def js(code):
        gets.append(code)

    # 1) pwdef 없이 로그인(옛 앱) → 상태는 그대로 unknown
    js("__G.push(doGet({parameter:{action:'login', auth:%s}}).text);" % T)
    # 2) 8669 로 시작하는 초기 비번(pwdef=1)으로 로그인 → default + 마지막 접속 시각
    js("__G.push(doGet({parameter:{action:'login', auth:%s, pwdef:'1'}}).text);" % T)
    js("__G.push(JSON.stringify({accs: accountsPublic(), raw: (__PROPS['accounts.v1']||'')}));")
    # 3) presence 응답에 내 pwState 가 실린다
    js("__G.push(JSON.stringify(presencePing('대리', %s, '', '')));" % T)
    # 4) access — 초기비번 계정의 마지막 접속 시각을 새 시각으로 남긴다
    js('''var __oldNow = Date.now; Date.now = function () { return %d; };
      __G.push(JSON.stringify(accessPing('대리', %s)));
      Date.now = __oldNow;''' % (BASE_NOW + 600000, T))
    js("__G.push(JSON.stringify(accountsPublic()));")
    # 5) 본인 비밀번호 변경 → 개인 비번(pwdef=0) 으로 changed
    js("__G.push(doPost({postData:{contents:%s}}).text);" % esc_js(json.dumps({
        'secret': 'pickle-bus-2026', 'action': 'self_password', 'auth': G.TOKEN,
        'newAuth': NEWTOK, 'hash': NEWHASH, 'pwdef': 0, 'actor': '대리'})))
    js("__G.push(JSON.stringify(accountsPublic()));")
    js("__G.push(JSON.stringify({raw: (__PROPS['accounts.v1']||''), log: ((__SHEETS['활동기록']||{}).grid||[])}));")
    # 6) 새 비번 토큰으로 로그인(개인 비번 유지)
    js("__G.push(doGet({parameter:{action:'login', auth:%s, pwdef:'0'}}).text);" % esc_js(NEWTOK))
    # 7) 새 계정 추가 — 개인 비번(pwdef=0) 이면 changed
    js("__G.push(doPost({postData:{contents:%s}}).text);" % esc_js(json.dumps({
        'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'admin_account_add', 'role': '테스트주임',
        'auth': G.ADMIN_TOKEN, 'newAuth': 'b' * 64, 'hash': 'c' * 64, 'pwdef': 0, 'actor': '관리자'})))
    # 8) devPing 알림 허용(noti) — 보내고, 미허용으로 바꾸고, 안 보내면 이전 값 유지
    js("__G.push(doGet({parameter:{action:'tabs', auth:%s, dev:'wtest1', devk:'web', appv:'', devlbl:'브라우저 대리', noti:'1'}}).text.length);" % esc_js(NEWTOK))
    js("__G.push(doGet({parameter:{action:'admin_devices', auth:%s}}).text);" % ADM)
    js('''var __o2 = Date.now; Date.now = function () { return %d; };
      __G.push(doGet({parameter:{action:'tabs', auth:%s, dev:'wtest1', devk:'web', noti:'0'}}).text.length);
      Date.now = __o2;''' % (BASE_NOW + 60000, esc_js(NEWTOK)))
    js("__G.push(doGet({parameter:{action:'admin_devices', auth:%s}}).text);" % ADM)
    js('''var __o3 = Date.now; Date.now = function () { return %d; };
      __G.push(doGet({parameter:{action:'tabs', auth:%s, dev:'wtest1', devk:'apk'}}).text.length);
      Date.now = __o3;''' % (BASE_NOW + 130000, esc_js(NEWTOK)))
    js("__G.push(doGet({parameter:{action:'admin_devices', auth:%s}}).text);" % ADM)
    # 9) 일반 직책은 admin_devices 거부(기존 보안 유지)
    js("__G.push(doGet({parameter:{action:'admin_devices', auth:%s}}).text);" % esc_js(NEWTOK))

    r = G.block(GRID, gets=gets)
    g = r['g']

    l0 = json.loads(g[0])
    check('옛 로그인(pwdef 없음) — 상태를 바꾸지 않는다(unknown)', l0.get('pwState') == 'unknown', l0)
    l1 = json.loads(g[1])
    check('초기비번(pwdef=1) 로그인 — 응답 pwState default', l1.get('pwState') == 'default', l1)
    a1 = json.loads(g[2])
    d1 = next(x for x in a1['accs'] if x['role'] == '대리')
    check('계정 상태 — 대리 default', d1['pwState'] == 'default', d1)
    check('계정 상태 — 초기비번 접속 시각 남김', d1['pwDefaultSeenAt'] == BASE_NOW, d1)
    check('계정 공개 목록에 해시·토큰이 없다', not any(k in d1 for k in ('hash', 'auth')), d1)
    check('계정 저장소에 비밀번호 원문이 없다(8669… 없음)', '8669' not in a1.get('raw', ''), '')
    p1 = json.loads(g[3])
    check('presence 응답에 내 pwState default', p1.get('pwState') == 'default', p1.get('pwState'))
    ap = json.loads(g[4])
    check('access 기록 성공', ap.get('ok') is True, ap)
    a2 = json.loads(g[5])
    d2 = next(x for x in a2 if x['role'] == '대리')
    check('access — 초기비번 계정의 마지막 접속 시각 갱신', d2['pwDefaultSeenAt'] == BASE_NOW + 600000, d2)
    sp = json.loads(g[6])
    check('본인 비밀번호 변경(현재 비번 없이 auth 토큰만) 성공·changed', sp.get('ok') is True and sp.get('pwState') == 'changed', sp)
    check('self_password 응답에 새 비밀번호·토큰·해시가 없다',
          NEWTOK not in g[6] and NEWHASH not in g[6] and '\"hash\"' not in g[6] and '\"newAuth\"' not in g[6], g[6])
    a3 = json.loads(g[7])
    d3 = next(x for x in a3 if x['role'] == '대리')
    check('본인 변경 뒤 계정 — changed + 변경 시각', d3['pwState'] == 'changed' and d3['pwChangedAt'] > 0, d3)
    raw3 = json.loads(g[8])
    check('활동기록에 비밀번호 값이 없다', NEWTOK not in json.dumps(raw3.get('log', []), ensure_ascii=False)
          and NEWHASH not in json.dumps(raw3.get('log', []), ensure_ascii=False), '')
    l2 = json.loads(g[9])
    check('새 비번 토큰 로그인 — changed 유지', l2.get('ok') is True and l2.get('pwState') == 'changed', l2)

    # 팀장 비번을 관리자가 초기비번(8669…)으로 재설정한 경우 — 별도 함수에서 확인
    check('관리자 비밀번호 변경이 pwStateApply_ 로 상태를 기록한다',
          'pwStateApply_(a3, b.pwdef, Date.now(), false)' in GS, '')
    check('새 계정 추가가 pwStateApply_ 로 상태를 기록한다',
          'pwStateApply_(acct, b.pwdef, Date.now(), false)' in GS, '')
    add_res = json.loads(g[10])
    check('관리자 계정 추가 — ok', add_res.get('ok') is True and add_res.get('role') == '테스트주임', add_res)
    adm1 = json.loads(g[12])
    acc_adm = {x['role']: x for x in adm1.get('accounts', [])}
    check('admin_devices — 계정 현황에 pwState 가 있다', acc_adm.get('대리', {}).get('pwState') == 'changed', acc_adm.get('대리'))
    check('admin_devices — 계정 현황에 hash/auth 가 없다',
          all(not any(k in x for k in ('hash', 'auth')) for x in adm1.get('accounts', [])), list(acc_adm.values())[:1])
    check('admin_devices — 대리 초기비번 마지막 접속 시각', acc_adm.get('대리', {}).get('pwDefaultSeenAt') == BASE_NOW + 600000,
          acc_adm.get('대리'))
    check('admin_devices — 새 계정(테스트주임) changed', acc_adm.get('테스트주임', {}).get('pwState') == 'changed',
          acc_adm.get('테스트주임'))
    check('admin_devices 응답에 토큰·해시 값이 없다',
          NEWTOK not in g[12] and NEWHASH not in g[12] and ('b' * 64) not in g[12] and ('c' * 64) not in g[12], '')
    wdev1 = next((x for x in adm1.get('devices', []) if x.get('id') == 'wtest1'), None)
    check('admin_devices — 기기 알림 허용(noti=1) 기록', wdev1 is not None and wdev1.get('noti') == 1, wdev1)
    adm2 = json.loads(g[14])
    wdev2 = next((x for x in adm2.get('devices', []) if x.get('id') == 'wtest1'), None)
    check('admin_devices — 알림 미허용(noti=0)으로 바뀜', wdev2 is not None and wdev2.get('noti') == 0, wdev2)
    adm3 = json.loads(g[16])
    wdev3 = next((x for x in adm3.get('devices', []) if x.get('id') == 'wtest1'), None)
    check('admin_devices — noti 없는 하트비트에도 이전 알림 상태 유지', wdev3 is not None and wdev3.get('noti') == 0, wdev3)
    forb = json.loads(g[17])
    check('admin_devices — 일반 직책은 거부(기존 보안 유지)', forb.get('ok') is False and forb.get('error') == 'forbidden', forb)


def server_admin_reset_check():
    """관리자가 비번을 초기비번(8669…)으로 재설정하면 default 로 바뀌는지 — 팀장 계정으로 별도 실행"""
    gets = []

    def js(code):
        gets.append(code)

    js("var __tp = accountsPublic(); var __tid = ''; for (var __i=0; __i<__tp.length; __i++) if (__tp[__i].role==='팀장') __tid=__tp[__i].id;")
    js("__G.push(JSON.stringify(__tid));")
    js("var __body = %s; __body.id = __tid; __body.auth = %s; __G.push(doPost({postData:{contents:JSON.stringify(__body)}}).text);" % (json.dumps(
        {'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'admin_account_password',
                    'newAuth': 'f' * 64, 'hash': 'a' * 64, 'pwdef': 1, 'actor': '관리자'}, ensure_ascii=False), G.js(G.ADMIN_TOKEN)))
    js("__G.push(JSON.stringify(accountsPublic()));")
    js("__G.push(doPost({postData:{contents:JSON.stringify({secret:'pickle-bus-2026',action:'self_password',auth:'%s',newAuth:'%s',hash:'%s',pwdef:0})}}).text);" % ('0'*64, 'e'*64, 'd'*64))
    r = G.block(GRID, gets=gets)
    g = r['g']
    res = json.loads(g[1])
    check('관리자 비번 재설정(초기비번) — 응답 ok·default', res.get('ok') is True and res.get('pwState') == 'default', res)
    accs = json.loads(g[2])
    t = next(x for x in accs if x['role'] == '팀장')
    check('관리자 재설정 뒤 팀장 — default', t['pwState'] == 'default' and t['pwDefaultSeenAt'] == 0, t)
    check('관리자 재설정 응답에 새 해시·토큰이 없다', ('f' * 64) not in g[1] and ('a' * 64) not in g[1] and '\"hash\"' not in g[1], g[1])
    bad = json.loads(g[3])
    check('self_password — 유효하지 않은 auth 토큰이면 현재 비번 없이도 거부', bad.get('ok') is False and bad.get('error') in ('no_account', 'unauthorized'), bad)


def app_checks():
    # ① 초기 비번 판정 — 초기 비번은 86690000~86699999 뿐이다(v43: '8669 로 시작' 접두만 보지 않는다)
    #    관제용이 개인 비번으로 바꿨는데도 초기비번(8669)로 표시된 원인이 접두 판정(8669 로 시작이면 default)이었다.
    w = W.Web('index.html')
    w.login('대리')
    w.set('window.__TODAY = "2026-12-18";')
    cases = [('86690005', True), ('86690001', True), (' 86691234 ', True), ('86699999', True),
             ('8669', False), ('8669abc', False), ('8669000', False), ('866900000', False), ('8669 1234', False),
             ('!86693062', False), ('12345678', False), ('28669000', False), ('', False), ('866', False)]
    for pw, want in cases:
        got = w.val('pwIsDefault_(%s)' % json.dumps(pw))
        check('pwIsDefault_(%r) → %r' % (pw, want), got == want, got)
    check('pwStateNum_ default/changed/unknown', w.val('[pwStateNum_("default"), pwStateNum_("changed"), pwStateNum_("unknown"), pwStateNum_("")]') == [1, 0, -1, -1],
          w.val('[pwStateNum_("default"), pwStateNum_("changed"), pwStateNum_("unknown"), pwStateNum_("")]'))

    # ② 배너 상태 — 초기비번(1) / 변경완료(0) / 모름(-1)
    w.set('STARTED = true; PWS.state = 1; pwWarnPaint_();')
    h1 = w.html("byId('pwwarn').innerHTML")
    check('초기비번 배너 — 「초기 비밀번호를 변경해 주세요」', '초기 비밀번호를 변경해 주세요' in h1 and '8669' in h1, h1)
    check('초기비번 배너 — 「비밀번호 변경」 바로가기 버튼(data-act=pwchange)', 'data-act="pwchange"' in h1, h1)
    check('초기비번 배너 — 보인다(hidden=false)', w.val("byId('pwwarn').hidden") is False, '')
    w.set('PWS.state = 0; pwWarnPaint_();')
    check('변경 완료(0) — 배너 숨김·내용 비움', w.val("byId('pwwarn').hidden") is True and w.html("byId('pwwarn').innerHTML") == '', '')
    w.set('PWS.state = -1; pwWarnPaint_();')
    h2 = w.html("byId('pwwarn').innerHTML")
    check('상태 모름(-1) — 한 번 확인 안내 배너', '비밀번호 확인이 필요합니다' in h2 and 'data-act="pwcheck"' in h2, h2)
    w.set('STARTED = false; pwWarnPaint_();')
    check('잠금 화면(로그인 전) — 배너 숨김', w.val("byId('pwwarn').hidden") is True, '')

    # ③ 서버 presence pwState 반영
    w.set('STARTED = true; PWS.state = 1;')
    w.set('applyPresMeta({pwState:"changed"});')
    check('presence changed → 배너 즉시 숨김(로컬 pwdef 0 저장)', w.val('PWS.state') == 0 and
          w.val("byId('pwwarn').hidden") is True and w.val('authRecord().pwdef') == 0, w.val('authRecord()'))
    w.set('applyPresMeta({pwState:"default"});')
    check('presence default → 경고 배너 표시(로컬 pwdef 1 저장)', w.val('PWS.state') == 1 and
          w.val("byId('pwwarn').hidden") is False and '초기 비밀번호를 변경해 주세요' in w.html("byId('pwwarn').innerHTML")
          and w.val('authRecord().pwdef') == 1, '')
    w.set('applyPresMeta({pwState:"unknown"});')
    check('presence unknown → 기존 상태 유지', w.val('PWS.state') == 1, w.val('PWS.state'))

    # ④ saveAuth — pwdef 저장·보존
    w.set('saveAuth("h1", "대리", "%s", 0, false, 1);' % ('a' * 64))
    check('saveAuth(..., 1) — pwdef 1 저장', w.val('authRecord().pwdef') == 1, w.val('authRecord()'))
    w.set('saveAuth("h1", "대리", "%s", 0, true);' % ('a' * 64))
    check('같은 토큰으로 ro 만 바꾸면 pwdef 유지', w.val('authRecord().pwdef') == 1 and w.val('authRecord().ro') is True,
          w.val('authRecord()'))
    w.set('saveAuth("h2", "대리", "%s", 0, false);' % ('b' * 64))
    check('토큰이 바뀌고 pwdef 를 안 주면 모름(-1)', w.val('authRecord().pwdef') == -1, w.val('authRecord()'))
    w.set('authSetPwdef(0);')
    check('authSetPwdef(0) — 저장', w.val('authRecord().pwdef') == 0, w.val('authRecord()'))

    # ⑤ 로그인 — 8669 로 시작하면 pwdef=1 을 서버에 보내고, 응답 pwState 로 상태 저장
    w2 = W.Web('index.html')
    w2.set('SCRIPT_URL = DEFAULT_SCRIPT_URL; startApp = function () {}; toast = function () {};')
    w2.set('__uR = "";')
    w2.set('xhrText = function (url, cb) { __uR = url; cb(JSON.stringify({ok:true, role:"대리", ver:0, ro:false, pwState:"default"})); };')
    w2.set('loginAsk("h", "%s", 1);' % ('a' * 64))
    check('loginAsk — 로그인 요청에 pwdef=1 을 싣는다', 'pwdef=1' in w2.val('__uR') and 'action=login' in w2.val('__uR'), w2.val('__uR'))
    check('로그인 응답 default — auth 레코드 pwdef 1', w2.val('authRecord().pwdef') == 1, w2.val('authRecord()'))
    w2.set('loginAsk("h", "%s", 0);' % ('b' * 64))
    check('loginAsk — 개인 비번이면 pwdef=0 을 싣는다', 'pwdef=0' in w2.val('__uR'), w2.val('__uR'))
    # 개인 비번으로 로그인한 응답(pwState changed)이면 배너가 즉시 사라진다
    w2.set('xhrText = function (url, cb) { __uR = url; cb(JSON.stringify({ok:true, role:"대리", ver:0, ro:false, pwState:"changed"})); };')
    w2.set('loginAsk("h", "%s", 0);' % ('b' * 64))
    w2.set('PWS.state = pwStateFromAuth_(); pwWarnPaint_();')
    check('개인 비번 로그인 응답 — 배너 없음(pwdef 0)', w2.val('authRecord().pwdef') == 0 and
          w2.val("byId('pwwarn').hidden") is True and w2.html("byId('pwwarn').innerHTML") == '', w2.val('authRecord()'))

    # ⑥ 예전 자동 로그인 기기 — 확인 시트로 현재 비밀번호 한 번 확인(원문 미저장)
    w3 = W.Web('index.html')
    w3.set('SCRIPT_URL = DEFAULT_SCRIPT_URL; window.__TODAY = "2026-12-18"; toast = function () {}; closeSheets = function () {};')
    w3.set('__h = "%s"; __t = "%s";' % (sha('86690005'), sha('86690005' + SALT)))
    w3.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:__h, nick:"대리", auth:__t, ver:0, ro:false});')
    w3.set('STARTED = true; PWS.state = -1; __rep = ""; xhrText = function (url, cb) { __rep = url; };')
    w3.set('pwwarn = byId("pwwarn"); pwwarn.hidden = false;')
    w3.set('byId("pwchk_in").value = "86690005"; pwVerifyTap();')
    check('비밀번호 확인(일치·8669…) — 상태 1·서버에 pwdef=1 보고', w3.val('PWS.state') == 1 and
          w3.val('authRecord().pwdef') == 1 and 'pwdef=1' in w3.val('__rep'), [w3.val('__rep'), w3.val('PWS.state')])
    check('비밀번호 확인 뒤 경고 배너 표시', w3.val("byId('pwwarn').hidden") is False and
          '초기 비밀번호를 변경해 주세요' in w3.html("byId('pwwarn').innerHTML"), '')
    check('확인 뒤 비밀번호 원문을 기기에 남기지 않는다', '86690005' not in json.dumps(w3.val('__LS'), ensure_ascii=False), '')
    # 개인 비번(8669 아님) 이면 changed
    w3.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:"%s", nick:"대리", auth:"%s", ver:0, ro:false});'
           % (sha('personal1'), sha('personal1' + SALT)))
    w3.set('PWS.state = -1; byId("pwchk_in").value = "personal1"; pwVerifyTap();')
    check('비밀번호 확인(개인 비번) — 상태 0·경고 없음', w3.val('PWS.state') == 0 and w3.val('authRecord().pwdef') == 0 and
          w3.val("byId('pwwarn').hidden") is True, [w3.val('PWS.state'), w3.val("byId('pwwarn').hidden")])
    # 틀린 비번이면 거부
    w3.set('PWS.state = -1; byId("pwchk_in").value = "nope1234"; pwVerifyTap();')
    check('비밀번호 확인(틀림) — 상태 유지 + 오류 문구', w3.val('PWS.state') == -1 and
          '다릅니다' in w3.val("byId('pwchk_msg').textContent"), w3.val("byId('pwchk_msg').textContent"))

    # ⑦ 본인 비밀번호 변경 — 새 비번의 8669 여부를 서버에 보내고, 바꾼 뒤 배너 상태가 바뀐다
    w4 = W.Web('index.html')
    cur, newpw = '86690005', 'personal1'
    w4.set('SCRIPT_URL = DEFAULT_SCRIPT_URL; window.__TODAY = "2026-12-18"; toast = function () {}; renderNick = function () {};')
    w4.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:"%s", nick:"대리", auth:"%s", ver:0, ro:false, pwdef:1});'
           % (sha(cur), sha(cur + SALT)))
    w4.set('STARTED = true; PWS.state = 1; __pp = null;')
    w4.set('postScript = function (p, cb) { __pp = p; cb("ok", {ok:true, action:"self_password", role:"대리", pwState:"changed", ver:0, ro:false}); };')
    w4.set('byId("set_pw1").value = %s; byId("set_pw2").value = %s; selfPwTap();'
           % (json.dumps(newpw), json.dumps(newpw)))
    check('비밀번호 변경 창 — 현재 비밀번호 칸(set_pw0)이 없다', 'set_pw0' not in INDEX and '현재 비밀번호' not in INDEX.split('set_pwbtn')[0].split('비밀번호 변경')[-1], '')
    check('self_password 요청 — auth 로 이미 로그인, curAuth 없이 보낸다', w4.val('__pp') and ('curAuth' not in w4.val('__pp')) and w4.val('__pp').get('newAuth') == sha(newpw + SALT), w4.val('__pp'))
    check('self_password 요청에 pwdef=0 (개인 비번)', w4.val('__pp') and w4.val('__pp').get('pwdef') == 0, w4.val('__pp'))
    check('self_password 요청에 새 비번 원문이 없다', newpw not in json.dumps(w4.val('__pp'), ensure_ascii=False), '')
    check('변경 성공 — 상태 0·경고 배너 숨김', w4.val('PWS.state') == 0 and w4.val('authRecord().pwdef') == 0 and
          w4.val("byId('pwwarn').hidden") is True, [w4.val('PWS.state'), w4.val('authRecord()')])
    check('변경 뒤 저장 토큰이 새 비번의 토큰', w4.val('authRecord().auth') == sha(newpw + SALT), w4.val('authRecord().auth'))
    # 새 비번도 8669 로 시작하면 경고 유지
    w4.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:"%s", nick:"대리", auth:"%s", ver:0, ro:false, pwdef:1});'
           % (sha(cur), sha(cur + SALT)))
    w4.set('PWS.state = 1; STARTED = true;')
    w4.set('postScript = function (p, cb) { __pp = p; cb("ok", {ok:true, action:"self_password", role:"대리", pwState:"default", ver:0, ro:false}); };')
    w4.set('byId("set_pw1").value = "86691111"; byId("set_pw2").value = "86691111"; selfPwTap();')
    check('새 비번도 8669… — pwdef=1 전송·경고 유지', w4.val('__pp').get('pwdef') == 1 and w4.val('PWS.state') == 1 and
          w4.val("byId('pwwarn').hidden") is False, [w4.val('__pp'), w4.val('PWS.state')])
    # 칸 확인 — 새 비번·확인 두 칸만, 빈 값·불일치 거부
    w4.set('byId("set_pw1").value = ""; byId("set_pw2").value = ""; selfPwTap();')
    check('빈 새 비번 거부', '새 비밀번호를 넣어' in w4.val("byId('set_pwmsg').textContent"), w4.val("byId('set_pwmsg').textContent"))
    w4.set('byId("set_pw1").value = "personal1"; byId("set_pw2").value = "personal2"; selfPwTap();')
    check('두 번 넣은 새 비번 불일치 거부', '다릅니다' in w4.val("byId('set_pwmsg').textContent"), w4.val("byId('set_pwmsg').textContent"))

    # ⑦-b 예전 자동 로그인 기기 — 저장된 해시로 자동 대조(확인 버튼 없이)
    wA = W.Web('index.html')
    wA.set('SCRIPT_URL = DEFAULT_SCRIPT_URL; window.__TODAY = "2026-12-18"; STARTED = true; toast = function () {};')
    wA.set('PW_SCAN_FROM = 86690000; PW_SCAN_TO = 86690005;')
    wA.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:"%s", nick:"대리", auth:"%s", ver:0, ro:false});'
           % (sha('86690005'), sha('86690005' + SALT)))
    wA.set('__rep = ""; xhrText = function (url, cb) { __rep = url; }; PWS.state = -1; pwAutoCheck_();')
    check('자동 대조 — 8669… 초기 비번이면 상태 1·경고 배너 표시', wA.val('PWS.state') == 1 and
          wA.val('authRecord().pwdef') == 1 and wA.val("byId('pwwarn').hidden") is False and
          '초기 비밀번호를 변경해 주세요' in wA.html("byId('pwwarn').innerHTML"), [wA.val('PWS.state'), wA.html("byId('pwwarn').innerHTML")[:80]])
    check('자동 대조 — 초기 비번이면 서버에 pwdef=1 보고', 'action=login' in wA.val('__rep') and 'pwdef=1' in wA.val('__rep'), wA.val('__rep'))
    wB = W.Web('index.html')
    wB.set('SCRIPT_URL = DEFAULT_SCRIPT_URL; window.__TODAY = "2026-12-18"; STARTED = true; toast = function () {};')
    wB.set('PW_SCAN_FROM = 86690000; PW_SCAN_TO = 86690010;')
    wB.set('__LS["ds.auth.v1"] = JSON.stringify({v:5, hash:"%s", nick:"대리", auth:"%s", ver:0, ro:false});'
           % (sha('personal1'), sha('personal1' + SALT)))
    wB.set('__rep = ""; xhrText = function (url, cb) { __rep = url; }; PWS.state = -1; pwAutoCheck_();')
    check('자동 대조 — 개인 비번이면 확인 버튼 없이 즉시 상태 0·배너 숨김', wB.val('PWS.state') == 0 and
          wB.val('authRecord().pwdef') == 0 and wB.val("byId('pwwarn').hidden") is True and
          wB.html("byId('pwwarn').innerHTML") == '', [wB.val('PWS.state'), wB.val('authRecord().pwdef')])
    check('자동 대조 — 개인 비번이면 서버에도 변경 완료(pwdef=0) 보고', 'action=login' in wB.val('__rep') and 'pwdef=0' in wB.val('__rep'), wB.val('__rep'))
    check('시작(startApp)·presence(applyPresMeta)에서 상태를 모르면 자동 대조를 부른다',
          INDEX.count('if (PWS.state === -1) pwAutoCheck_();') >= 2, INDEX.count('pwAutoCheck_()'))
    check('자동 대조는 비밀번호 원문을 저장하지 않는다(password 미포함)',
          'personal1' not in json.dumps(wB.val('__LS'), ensure_ascii=False) and '86690005' not in json.dumps(wB.val('__LS'), ensure_ascii=False), '')

    # ⑧ 관리자 계정 추가·비번 변경 요청에도 pwdef 가 실린다(소스 확인 — sha256Hex 비동기 경로는 테스트에서 콜백 대기 불가)
    check('관리자 계정 저장(saveAcct) — pwdef 를 함께 보낸다', 'pwdef: pdef' in INDEX and 'var pdef = pwIsDefault_(pw)' in INDEX, '')

    # ⑨ 관리자 통합 현황 — 직책별 비밀번호 변경 여부 + 알림 허용 여부 나란히
    w5 = W.Web('index.html')
    w5.login('관리자')
    w5.set('window.__TODAY = "2026-12-18";')
    w5.set('''
      DEV.ok = true; DEV.err = ''; DEV.now = %d;
      DEV.accounts = [
        {id:'a1', role:'관리자', isAdmin:true,  pwState:'changed', pwChangedAt:%d, pwDefaultSeenAt:0},
        {id:'a2', role:'대리',   isAdmin:false, pwState:'default', pwChangedAt:0, pwDefaultSeenAt:%d},
        {id:'a3', role:'김주임', isAdmin:false, pwState:'unknown', pwChangedAt:0, pwDefaultSeenAt:0},
        {id:'a4', role:'팀장',   isAdmin:false, pwState:'changed', pwChangedAt:%d, pwDefaultSeenAt:0}
      ];
      DEV.list = [
        {id:'sub:1', kind:'webpush', role:'관리자', adm:true,  vehicles:['3329'], noti:1, at:'2026-12-18 12:00:00', lastMs:0},
        {id:'d1', kind:'apk', role:'대리', adm:false, vehicles:['3329'], noti:0, at:%d, lastMs:%d, online:true},
        {id:'d2', kind:'apk', role:'팀장', adm:false, vehicles:['5988'], noti:1, at:%d, lastMs:%d, online:true},
        {id:'d3', kind:'web', role:'김주임', adm:false, vehicles:['3439'], at:%d, lastMs:%d, online:false}
      ];
    ''' % (BASE_NOW, BASE_NOW - 3600000, BASE_NOW - 60000, BASE_NOW - 7200000,
           BASE_NOW - 30000, BASE_NOW - 30000, BASE_NOW - 50000, BASE_NOW - 50000, BASE_NOW - 90000, BASE_NOW - 90000))
    check('devRoleNoti_ — 웹 푸시 구독은 허용됨(on)', w5.val('devRoleNoti_("관리자", true)') == 'on', w5.val('devRoleNoti_("관리자", true)'))
    check('devRoleNoti_ — 대리 기기 모두 미허용(off)', w5.val('devRoleNoti_("대리", false)') == 'off', w5.val('devRoleNoti_("대리", false)'))
    check('devRoleNoti_ — 팀장 허용(on)', w5.val('devRoleNoti_("팀장", false)') == 'on', w5.val('devRoleNoti_("팀장", false)'))
    check('devRoleNoti_ — 김주임 알림 기록 없음(none)', w5.val('devRoleNoti_("김주임", false)') == 'none', w5.val('devRoleNoti_("김주임", false)'))
    h = w5.html('devicesAdmHtml()')
    check('관리자 카드 — 직책별 비밀번호·알림 현황 제목', '직책별 비밀번호·알림 현황' in h, h[:200])
    check("관리자 카드 — 「비번 바뀜 완료」 표시", h.count('비번 바뀜 완료') >= 2, h.count('비번 바뀜 완료'))
    check('관리자 카드 — 「초기비번(8669)」 표시 + 미변경·마지막 접속', '초기비번(8669)' in h and '미변경 · 마지막 접속' in h, '')
    check('관리자 카드 — 「미확인」 표시', '미확인' in h, '')
    check("관리자 카드 — 알림 「구독중」·「알림 꺼짐」·「기록 없음」 표시",
          '구독중' in h and '알림 꺼짐' in h and '기록 없음' in h, '')
    check('관리자 카드 — 「계정 목록이 없습니다」가 없다', '계정 목록이 없습니다' not in h and '계정 목록을 불러오지 못했습니다' not in h, '')
    import re
    drows = re.findall(r'<div class="devrow">(.*?)</div></div>', h, re.S)
    d_apk_off = next((x for x in drows if '대리' in x and '앱(APK)' in x), '')
    d_apk_on = next((x for x in drows if '팀장' in x and '앱(APK)' in x), '')
    d_web_unknown = next((x for x in drows if '김주임' in x), '')
    check('앱(APK) 기기 카드 — 알림 미허용이면 「알림 꺼짐」 배지', '알림 꺼짐' in d_apk_off and 'devsub' in d_apk_off, d_apk_off[:260])
    check('앱(APK) 기기 카드 — 알림 허용이면 「구독중」 배지', '구독중' in d_apk_on and 'devsub' in d_apk_on, d_apk_on[:260])
    check('기기 카드 — 알림 상태를 모르면 구독 배지를 붙이지 않는다', '구독중' not in d_web_unknown and '알림 꺼짐' not in d_web_unknown, d_web_unknown[:260])
    check('관리자 카드 — 비밀번호 원문·해시 안내 문구', '비밀번호 원문·해시는 표시하지 않습니다' in h, '')
    check('관리자 카드 — 비밀번호 값 자체는 없다', '86690005' not in h and ('a' * 64) not in h, '')
    # 계정 순서대로 한 행에 비밀번호와 알림이 함께(같은 .pwrow 안에)
    row_daeri = next((m.group(0) for m in re.finditer(r'<div class="pwrow">.*?</div></div>', h, re.S) if '>대리<' in m.group(0)), '')
    check('관리자 카드 — 대리 한 줄에 비밀번호(초기비번)·알림(알림 꺼짐) 나란히',
          '초기비번(8669)' in row_daeri and 'pwrow-n' in row_daeri and '알림 꺼짐' in row_daeri, row_daeri)
    # 서버 accounts 가 비어 있어도(옛 서버·캐시) 기기 목록의 직책으로 현황을 채운다
    w5.set('var __accs = DEV.accounts; DEV.accounts = [];')
    h2 = w5.html('devicesAdmHtml()')
    check('계정 목록이 비어도 기기 목록 직책으로 현황을 채운다(계정 목록이 없습니다 없음)',
          '계정 목록이 없습니다' not in h2 and '계정 목록을 불러오지 못했습니다' not in h2 and
          '>대리<' in h2 and '>팀장<' in h2 and '미확인' in h2, h2[:300])
    w5.set('DEV.accounts = __accs;')

    # ⑩ 기기 하트비트에 알림 허용 상태(noti=)를 싣는다
    w6 = W.Web('index.html')
    w6.login('대리')
    w6.set('__LS["ds.dev.id.v1"] = "wdevx"; Notification = {permission:"granted"};')
    dp1 = w6.html('devParams_()')
    check('devParams_ — 알림 허용이면 noti=1', '&noti=1' in dp1 and 'dev=wdevx' in dp1, dp1)
    w6.set('Notification.permission = "denied";')
    dp2 = w6.html('devParams_()')
    check('devParams_ — 알림 미허용이면 noti=0', '&noti=0' in dp2, dp2)
    w6.set('Notification = {permission:"default"};')
    check('notiPermState_ — 기본(미결정)은 미허용(0)', w6.val('notiPermState_()') == 0, w6.val('notiPermState_()'))
    check('accessPing 요청 주소에 devParams_(noti 포함)를 싣는다',
          'verParam() + devParams_()' in INDEX[INDEX.index('function accessPing'):INDEX.index('function accessPing') + 700], '')

    # ⑪ 화면·시트 구성
    check('index.html — 경고 배너 요소 id="pwwarn"', 'id="pwwarn"' in INDEX, '')
    check('index.html — 확인 시트 id="pwCheckSheet" + SHEET_IDS 포함',
          'id="pwCheckSheet"' in INDEX and "'pwCheckSheet'" in INDEX, '')
    check('index.html — 경고 배너 CSS(.pwwarn)·관리자 현황 CSS(.pwsum)', '.pwwarn{' in INDEX and '.pwsum{' in INDEX, '')
    check('index.html — 비밀번호 변경 바로가기(pwchange→onAction settings)', "act === 'pwchange'" in INDEX and 'function pwGotoChange_' in INDEX, '')

    # ⑫ TV 는 경고 대상 아님
    check('tv.html — 초기 비밀번호 경고·비밀번호 변경 UI 가 없다', 'pwwarn' not in TV and '초기 비밀번호' not in TV and 'pwchange' not in TV, '')
    check('tv.html — TV 잠금은 비밀번호 확인(login)만 한다(경고 없음)', 'action=login' in TV or 'action: \'login\'' in TV or 'login' in TV, '')

    # ⑬ Android 소스 — 네이티브 vret 알림은 이미 오늘 날짜만 · 비밀번호/PW 상태 처리 없음 → APK 수정 불필요
    base = os.path.join(ROOT, 'android', 'app', 'src', 'main', 'java', 'io', 'github', 'hn_puls', 'app')
    svc = open(os.path.join(base, 'DispatchMonitorService.kt'), encoding='utf-8').read()
    rule = open(os.path.join(base, 'ReturnAlertRule.kt'), encoding='utf-8').read()
    check('Android — vret 는 date != today 면 무시(어제 값 알림 없음)', 'date != today' in svc and 'e.date != today' in rule, '')
    check('Android — 날짜가 바뀌면 복귀 스냅샷 기준선만 다시 잡는다(savedDate != today)',
          'savedDate != today' in svc, '')
    android_all = ''
    for root, _, files in os.walk(os.path.join(ROOT, 'android')):
        for fn in files:
            if fn.endswith(('.kt', '.java', '.xml', '.kts')):
                try:
                    android_all += open(os.path.join(root, fn), encoding='utf-8').read()
                except Exception:
                    pass
    check('Android — 초기 비밀번호(8669)/pwState 로직이 없다(웹+서버만으로 충분)', '8669' not in android_all and 'pwState' not in android_all, '')


def main():
    server_checks()
    server_admin_reset_check()
    app_checks()
    sys.exit(W.report())


if __name__ == '__main__':
    main()
