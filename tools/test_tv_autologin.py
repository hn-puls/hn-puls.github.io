#!/usr/bin/env python3
"""v42 — TV 관제 `관제용` 자동 로그인 + 로그아웃 버튼 시험 (2026-12-18 지시).

  · 서버(?action=tv_login): 2026-12-18(KST) 하루만 관제용 읽기 전용 세션 토큰을 새로 내준다.
    - 발급 응답은 {ok, auth, role:'관제용', isAdmin:false, ro:true, auto:true} — 비밀번호·해시는 없다.
    - 그 토큰은 TV 가 쓰는 읽기(tabs·read·notice·vehicles·vnotes …)만 되고,
      admin_devices·presence·access·admin_logs·ride_stats·push_rules 와 모든 POST(쓰기·admin·self_password)는 거부된다.
    - 2026-12-19 부터 tv_login 은 tv_login_closed 로 거부되지만, 이미 발급한 토큰은 그대로 열린다(세션 유지).
    - 계정 저장소(accounts.v1)의 관제용 비밀번호·pwState 는 건드리지 않는다(계정 목록에 가상 계정이 끼지 않는다).
  · TV 페이지(tv.html·tv/index.html):
    - 2026-12-18 에는 비밀번호 없이 ?action=tv_login 으로 자동 로그인, 12-19 부터는 자동 로그인하지 않는다.
    - 이미 저장된 토큰은 날짜가 바뀌어도 그대로 열린다(로그아웃 전까지).
    - 아래 오른쪽 「로그아웃」 버튼: 누르면 저장 토큰을 지우고 로그아웃 플래그(tv.logout.v1)를 남겨
      같은 날 다시 자동 로그인하지 않고 비밀번호 화면으로 간다. 비밀번호로 직접 로그인하면 플래그를 지운다.

    python3 tools/test_tv_autologin.py
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402
import webtest as W                                  # noqa: E402

check = W.check
GS_PATH = os.path.join(ROOT, 'apps-script.gs')
GS = open(GS_PATH, encoding='utf-8').read()
TV = open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read()
TVIDX = open(os.path.join(ROOT, 'tv/index.html'), encoding='utf-8').read()
G.GS_PATH = GS_PATH
G.GS_TODAY = '2026-12-18'

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


DIGEST_STUB = r"""
Utilities.DigestAlgorithm = { SHA_256: 'SHA_256' };
Utilities.Charset = { UTF_8: 'UTF-8' };
Utilities.computeDigest = function (alg, str) {
  var s = String(str), out = [], h = 2166136261, i, c;
  for (i = 0; i < 32; i++) {
    c = s.charCodeAt(i % Math.max(1, s.length)) || 0;
    h = ((h ^ (c + i * 131)) * 33 + 17) >>> 0;
    out.push(h & 255);
  }
  return out;
};
"""


def server_checks():
    gets = []
    gets.append("kstToday = function () { return '2026-12-18'; };")
    gets.append("var __rawAcc = __PROPS['accounts.v1'] || '';")
    gets.append("var __tv1raw = doGet({parameter:{action:'tv_login'}}).text; var __tv1 = JSON.parse(__tv1raw); __G.push(__tv1raw);")
    gets.append("__G.push(doGet({parameter:{action:'tv_login'}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'tabs', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'notice', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'vehicles', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'vnotes', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'read', tab:'12-14', auth: __tv1.auth}}).text.length);")
    gets.append("__G.push(doGet({parameter:{action:'admin_devices', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'presence', nick:'관제용', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'access', role:'관제용', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'admin_logs', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'ride_stats', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'push_rules', auth: __tv1.auth}}).text);")
    gets.append("__G.push(doPost({postData:{contents: JSON.stringify({secret:'pickle-bus-2026', action:'dispatch', auth: __tv1.auth, tab:'12-14'})}}).text);")
    gets.append("__G.push(doPost({postData:{contents: JSON.stringify({secret:'pickle-bus-2026', action:'self_password', auth: __tv1.auth, newAuth:'%s', hash:'%s', pwdef:0})}}).text);" % ('d' * 64, 'e' * 64))
    gets.append("__G.push(doPost({postData:{contents: JSON.stringify({secret:'pickle-bus-2026', action:'admin', op:'admin_account_readonly', auth: __tv1.auth, id:'a1', readonly:true})}}).text);")
    gets.append("__G.push(JSON.stringify({same: (__PROPS['accounts.v1'] || '') === __rawAcc, accs: accountsPublic(), sess: (__PROPS['tv.sess.v1'] || '')}));")
    gets.append("__G.push(JSON.stringify({authOk: authOk(__tv1.auth), adminOk: adminOk(__tv1.auth), ro: readonlyTok(__tv1.auth), acct: accountByAuth(__tv1.auth)}));")
    gets.append("kstToday = function () { return '2026-12-19'; };")
    gets.append("__G.push(doGet({parameter:{action:'tv_login'}}).text);")
    gets.append("__G.push(doGet({parameter:{action:'tabs', auth: __tv1.auth}}).text);")

    ops = [{'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'admin_account_add', 'role': '관제용',
            'auth': G.ADMIN_TOKEN, 'newAuth': '9' * 64, 'hash': sha('tv-account-pw'), 'pwdef': 1, 'actor': '관리자'}]
    r = G.block(GRID, ops=ops, gets=gets, pre=DIGEST_STUB)
    g = r['g']
    add = json.loads(r['r'][0])
    check('준비 — 관제용 계정 추가(시험)', add.get('ok') is True and add.get('role') == '관제용', add)

    tv1raw = g[0]
    tv1 = json.loads(tv1raw)
    check('tv_login(12-18) — ok·role 관제용·읽기 전용(ro) 토큰 발급',
          tv1.get('ok') is True and tv1.get('role') == '관제용' and tv1.get('ro') is True and tv1.get('isAdmin') is False, tv1)
    check('tv_login — 64자리 hex 토큰', isinstance(tv1.get('auth'), str) and re.fullmatch(r'[0-9a-f]{64}', tv1.get('auth') or '') is not None, tv1.get('auth'))
    check('tv_login 응답에 비밀번호·해시가 없다', 'hash' not in tv1 and 'password' not in json.dumps(tv1).lower(), tv1)
    tv2 = json.loads(g[1])
    check('tv_login 다시 불러도 같은 토큰을 돌려준다(세션 하나)', tv2.get('auth') == tv1.get('auth'), tv2)
    t = json.loads(g[2])
    check('TV 토큰 — tabs 허용', t.get('ok') is True and 'tabs' in t, t)
    check('TV 토큰 — notice 허용', json.loads(g[3]).get('ok') is True, g[3][:120])
    check('TV 토큰 — vehicles 허용', json.loads(g[4]).get('ok') is True, g[4][:120])
    check('TV 토큰 — vnotes 허용', json.loads(g[5]).get('ok') is True, g[5][:120])
    check('TV 토큰 — read 허용', isinstance(g[6], int) and g[6] > 0, str(g[6])[:80])
    for i, label in [(7, 'admin_devices'), (8, 'presence'), (9, 'access'), (10, 'admin_logs'), (11, 'ride_stats'), (12, 'push_rules')]:
        j = json.loads(g[i])
        check('TV 토큰 — %s 거부(forbidden)' % label, j.get('ok') is False and j.get('error') == 'forbidden', j)
    for i, label in [(13, 'dispatch 쓰기'), (14, 'self_password'), (15, 'admin')]:
        j = json.loads(g[i])
        check('TV 토큰 — POST %s 거부(forbidden)' % label, j.get('ok') is False and j.get('error') == 'forbidden', j)
    st = json.loads(g[16])
    accs = {x['role']: x for x in st['accs']}
    check('tv_login 은 accounts.v1 을 바꾸지 않는다(관제용 비번·pwState 그대로)', st['same'] is True, '')
    check('계정 목록에 가상 TV 계정이 끼지 않는다(관제용 1개만)', len(st['accs']) == len(accs) and accs.get('관제용', {}).get('pwState') == 'default'
          and sum(1 for x in st['accs'] if x['role'] == '관제용') == 1, st['accs'])
    check('TV 세션은 tv.sess.v1 에만 저장된다(계정 토큰·해시 아님)',
          tv1['auth'] in st['sess'] and tv1['auth'] not in (json.dumps(st['accs'])), len(st['sess']))
    st2 = json.loads(g[17])
    check('TV 토큰 — authOk 참·adminOk 거짓·읽기 전용·가상 계정(tv)', st2.get('authOk') is True and st2.get('adminOk') is False
          and st2.get('ro') is True and st2.get('acct', {}).get('tv') is True and st2.get('acct', {}).get('role') == '관제용', st2)
    closed = json.loads(g[18])
    check('tv_login(12-19) — tv_login_closed 로 거부', closed.get('ok') is False and closed.get('error') == 'tv_login_closed', closed)
    t2 = json.loads(g[19])
    check('12-19 에도 이미 발급한 TV 토큰은 그대로 열린다(세션 유지)', t2.get('ok') is True and 'tabs' in t2, str(t2)[:120])


def client_checks():
    # ① 2026-12-18 — 비밀번호 없이 자동 로그인
    w = W.Web('tv.html')
    w.set('todayISO = function () { return "2026-12-18"; };')
    w.set('__started = 0; __reqs = []; __tvResp = {ok:true, auth:"%s", role:"관제용", isAdmin:false, ro:true, ver:0, auto:true};' % ('a' * 64))
    w.set('getJson = function (url, cb) { __reqs.push(url); if (url.indexOf("tv_login") >= 0) cb(__tvResp, null); };')
    w.set('start = function () { __started++; T.lock = false; show("lock", false); show("wrap", true); };')
    w.set('tvAutoLogin();')
    check('TV 자동 로그인(12-18) — ?action=tv_login 요청', len(w.val('__reqs')) == 1 and 'action=tv_login' in w.val('__reqs')[0], w.val('__reqs'))
    check('TV 자동 로그인 요청에 비밀번호·auth 를 싣지 않는다',
          'auth=' not in w.val('__reqs')[0] and 'pw' not in w.val('__reqs')[0], w.val('__reqs')[0])
    rec = json.loads(w.val('__LS["tv.auth.v1"]') or '{}')
    check('TV 자동 로그인 — 관제용 토큰을 tv.auth.v1 에 저장하고 화면 시작',
          rec.get('role') == '관제용' and rec.get('auth') == 'a' * 64 and rec.get('auto') == 1 and w.val('__started') == 1 and w.val('T.auth') == 'a' * 64, rec)
    check('TV 자동 로그인 — 저장소에 비밀번호 원문이 없다', 'password' not in json.dumps(rec).lower() and '8669' not in json.dumps(rec), '')

    # ② 2026-12-19 — 자동 로그인하지 않고 비밀번호 화면
    w2 = W.Web('tv.html')
    w2.set('todayISO = function () { return "2026-12-19"; };')
    w2.set('__started = 0; __reqs = []; getJson = function (url, cb) { __reqs.push(url); };')
    w2.set('start = function () { __started++; };')
    w2.set('tvAutoLogin();')
    check('TV 자동 로그인(12-19) — 요청 없음·비밀번호 잠금 화면', len(w2.val('__reqs')) == 0 and w2.val('__started') == 0 and w2.val('__ELS["lock"].hidden') is False, w2.val('__reqs'))

    # ③ 로그아웃 플래그가 있으면 같은 날에도 자동 로그인 안 함
    w3 = W.Web('tv.html')
    w3.set('todayISO = function () { return "2026-12-18"; };')
    w3.set('__LS["tv.logout.v1"] = "1"; __started = 0; __reqs = []; getJson = function (url, cb) { __reqs.push(url); };')
    w3.set('start = function () { __started++; };')
    w3.set('tvAutoLogin();')
    check('로그아웃 플래그 — 같은 날에도 자동 로그인하지 않고 잠금 화면', len(w3.val('__reqs')) == 0 and w3.val('__started') == 0 and w3.val('__ELS["lock"].hidden') is False, w3.val('__reqs'))

    # ④ 로그아웃 버튼 동작
    w4 = W.Web('tv.html')
    w4.set('__LS["tv.auth.v1"] = JSON.stringify({role:"관제용", auth:"%s", ver:0, isAdmin:false, auto:1}); T.auth = "%s"; T.role = "관제용";' % ('a' * 64, 'a' * 64))
    w4.set('T.pollTimer = 123; __cleared = 0; clearInterval = function (id) { __cleared++; }; show("wrap", true);')
    w4.set('tvLogout();')
    check('로그아웃 — 저장 토큰 삭제·로그아웃 플래그 저장·화면 잠금',
          w4.raw('__LS["tv.auth.v1"] === undefined') is True and w4.val('__LS["tv.logout.v1"]') == '1' and w4.val('T.auth') == ''
          and w4.val('__ELS["lock"].hidden') is False and w4.val('__ELS["wrap"].hidden') is True, [w4.val('__LS'), w4.val('T.auth')])
    check('로그아웃 — 폴링 타이머 정지', w4.val('T.pollTimer') is None and w4.val('__cleared') == 1, w4.val('T.pollTimer'))
    w4.set('__started = 0; __reqs = []; getJson = function (url, cb) { __reqs.push(url); }; start = function () { __started++; }; tvAutoLogin();')
    check('로그아웃 뒤에는 다시 자동 로그인되지 않는다', len(w4.val('__reqs')) == 0 and w4.val('__started') == 0 and w4.val('__ELS["lock"].hidden') is False, w4.val('__reqs'))

    # ⑤ 비밀번호로 직접 로그인하면 로그아웃 플래그를 지운다
    w5 = W.Web('tv.html')
    w5.set('__LS["tv.logout.v1"] = "1"; __started = 0;')
    w5.set('getJson = function (url, cb) { window.__loginUrl = url; cb({ok:true, role:"관제용", isAdmin:false, ver:0}, null); };')
    w5.set('start = function () { __started++; };')
    w5.set('$("lk").value = "manual-pw"; login();')
    check('비밀번호 직접 로그인 — 로그아웃 플래그 해제·토큰 저장·화면 시작',
          w5.raw('__LS["tv.logout.v1"] === undefined') is True and json.loads(w5.val('__LS["tv.auth.v1"]') or '{}').get('role') == '관제용'
          and w5.val('__started') == 1, w5.val('__LS'))

    # ⑥ 이미 저장된 TV 세션은 날짜가 바뀌어도 그대로 열린다 (boot)
    w6 = W.Web('tv.html')
    w6.set('todayISO = function () { return "2026-12-19"; };')
    w6.set('__LS["tv.auth.v1"] = JSON.stringify({role:"관제용", auth:"%s", ver:0, isAdmin:false, auto:1});' % ('a' * 64))
    w6.set('__started = 0; __reqs = []; getJson = function (url, cb) { __reqs.push(url); }; start = function () { __started++; };')
    w6.set('boot();')
    check('12-19 에도 저장된 TV 세션은 그대로 로그인 유지(자동 로그인 요청 없음)',
          w6.val('__started') == 1 and w6.val('T.auth') == 'a' * 64 and not any('tv_login' in u for u in w6.val('__reqs')), w6.val('__reqs'))

    # ⑦ 화면·버튼·스타일·동기화
    check('tv.html — 아래 오른쪽에 「로그아웃」 버튼(id=tvlogout)', 'id="tvlogout"' in TV and '>로그아웃</button>' in TV, '')
    check('tv.html — 로그아웃 버튼 스타일(.foot .tvlogout) 존재', '.foot .tvlogout{' in TV, '')
    check('tv.html — boot 에서 로그아웃 버튼 연결 + 자동 로그인 호출', 'lgo.onclick = tvLogout' in TV and 'tvAutoLogin();' in TV, '')
    check('tv.html — 저장된 auth 가 없으면 자동 로그인, 있으면 바로 시작(12-19 저장 세션 유지)', 'if (o && o.auth) {' in TV and 'tvAutoLogin();' in TV.split('if (o && o.auth) {')[1][:200], '')
    check('tv/index.html — tv.html 과 바이트 동일(TV_VER 포함)', TV == TVIDX, '')
    check('tv.html — 비밀번호 원문·고정 토큰이 없다(자동 로그인은 서버 tv_login 이 발급)',
          'action=tv_login' in TV and not re.search(r'[0-9a-f]{64}', TV), '')


def main():
    server_checks()
    client_checks()
    sys.exit(W.report())


if __name__ == '__main__':
    main()
