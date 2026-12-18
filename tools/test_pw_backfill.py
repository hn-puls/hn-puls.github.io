#!/usr/bin/env python3
"""v42 — 서버 측 비밀번호 상태 대조(백필) + 구버전 APK 알림 상태 보완 시험 (2026-12-18).

  ① 서버: unknown(빈 값) pwState 계정은 저장된 비밀번호 해시 SHA-256(비번)을
     86690000~86699999 해시와 대조해 default(초기비번)/changed(개인 비번)로 채운다.
     v43 — 처음 한 번은 default 로 이미 판정된 계정까지 전부 다시 대조한다(잘못 default 로 남은 관제용을 changed 로 바로잡음).
     전수 재검증은 세대 표시(pw.verify.v1)를 남겨 한 번만 돌고, 그 뒤에는 unknown 계정만 본다.
     비밀번호 원문·해시는 어디에도 남기지 않는다. admin_devices 를 부를 때도 unknown 계정이 있으면 자동으로 채운다.
  ② 웹(관리자 현황): 구버전 APK(v2.1.10·2.1.11)는 noti 를 보내지 않는다 →
     그 직책에 확실한 기록(알림 꺼짐 등)이 없으면 구독중(on)으로 보고, 확실한 기록이 있으면 그쪽을 우선한다.

    python3 tools/test_pw_backfill.py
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
G.GS_PATH = GS_PATH
G.GS_TODAY = '2026-12-18'

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def digest_stub():
    """gstest 에는 Utilities.computeDigest 가 없다 — 시험용 후보 번호(86690000~86690005·86699999)만
    실제 SHA-256 값을 돌려주고 나머지는 입력에 따라 달라지는 더미 32바이트를 돌려준다."""
    cand = {str(n): sha(str(n)) for n in list(range(86690000, 86690006)) + [86699999]}
    return r"""
Utilities.DigestAlgorithm = { SHA_256: 'SHA_256' };
Utilities.Charset = { UTF_8: 'UTF-8' };
(function () {
  var cand = %s;
  function bytes(h) { var a = [], i; for (i = 0; i < h.length; i += 2) a.push(parseInt(h.substr(i, 2), 16)); return a; }
  Utilities.computeDigest = function (alg, str) {
    var s = String(str);
    if (cand[s]) return bytes(cand[s]);
    var out = [], h = 2166136261, i, c;
    for (i = 0; i < 32; i++) {
      c = s.charCodeAt(i %% Math.max(1, s.length)) || 0;
      h = ((h ^ (c + i * 131)) * 33 + 17) >>> 0;
      out.push(h & 255);
    }
    return out;
  };
})();
""" % json.dumps(cand)


def accounts_pre(rows):
    return "__PROPS['accounts.v1'] = %s;\n" % json.dumps(json.dumps({'seq': len(rows), 'list': rows}, ensure_ascii=False), ensure_ascii=False)


def server_backfill_checks():
    rows = [
        {'id': 'a1', 'role': '관리자', 'hash': sha('adminpw'), 'auth': 'c' * 64, 'isAdmin': True, 'pwState': ''},
        {'id': 'a2', 'role': '센터장', 'hash': sha('86690005'), 'auth': '1' * 64, 'pwState': ''},
        {'id': 'a3', 'role': '김주임', 'hash': sha('personal1'), 'auth': '4' * 64, 'pwState': ''},
        {'id': 'a4', 'role': '대리', 'hash': sha('daeripw'), 'auth': 'a' * 64, 'pwState': 'changed', 'pwChangedAt': 123456},
        {'id': 'a5', 'role': '관제용', 'hash': sha('tvpassword'), 'auth': '9' * 64, 'pwState': 'default'},
        {'id': 'a6', 'role': '팀장', 'hash': sha('86699999'), 'auth': '8' * 64, 'pwState': 'default'},
    ]
    gets = []

    def js(code):
        gets.append(code)

    js("__G.push(JSON.stringify({n: pwBackfill_()}));")
    js("__G.push(JSON.stringify(accountsPublic()));")
    js("__G.push(JSON.stringify({n: pwBackfill_()}));")
    js("__G.push(JSON.stringify({raw: (__PROPS['accounts.v1'] || ''), ver: (__PROPS['pw.verify.v1'] || '')}));")
    # 전수 재검증 뒤에 새로 생긴 unknown 계정만 한 번 더 대조한다(이미 판정한 계정은 다시 안 본다)
    js('''(function () { var st = accountsLoad(); st.list.push({id:'a9', role:'새주임', hash:'%s', auth:'%s', isAdmin:false, updatedAt:''}); accountsSave(st); })();''' % (sha('86690001'), '7' * 64))
    js("__G.push(JSON.stringify({n: pwBackfill_()}));")
    js("__G.push(JSON.stringify(accountsPublic()));")

    r = G.block(GRID, gets=gets, pre=digest_stub() + accounts_pre(rows))
    g = r['g']
    n1 = json.loads(g[0])['n']
    accs = {x['role']: x for x in json.loads(g[1])}
    n2 = json.loads(g[2])['n']
    meta = json.loads(g[3])
    raw = meta['raw']
    n3 = json.loads(g[4])['n']
    accs3 = {x['role']: x for x in json.loads(g[5])}

    check('백필(v43 전수 재검증) — unknown 3개 + 잘못 default 1개를 바로잡는다', n1 == 4, n1)
    check('백필 — 초기비번(8669… 해시) 계정은 default', accs.get('센터장', {}).get('pwState') == 'default', accs.get('센터장'))
    check('백필 — 개인 비번 해시 계정(김주임)은 changed(비번 바뀜 완료)', accs.get('김주임', {}).get('pwState') == 'changed', accs.get('김주임'))
    check('백필 — 관리자(개인 비번)도 changed', accs.get('관리자', {}).get('pwState') == 'changed', accs.get('관리자'))
    check('백필 — 이미 맞게 changed 인 대리·시각은 그대로 둔다',
          accs.get('대리', {}).get('pwState') == 'changed' and accs.get('대리', {}).get('pwChangedAt') == 123456, accs.get('대리'))
    check('백필 — 해시가 8669 범위 밖인데 default 로 남아 있던 관제용을 changed 로 바로잡는다',
          accs.get('관제용', {}).get('pwState') == 'changed', accs.get('관제용'))
    check('백필 — 실제 8669 해시인 팀장 default 는 그대로 둔다', accs.get('팀장', {}).get('pwState') == 'default', accs.get('팀장'))
    check('백필 — 백필로 바꾼 계정의 변경 시각은 지어내지 않는다(0)', accs.get('김주임', {}).get('pwChangedAt') == 0, accs.get('김주임'))
    check('백필 — 전수 재검증을 마치면 세대 표시(pw.verify.v1)를 남긴다', meta.get('ver') == 'v43-2026-12-18', meta.get('ver'))
    check('백필 — 두 번째 호출은 할 일이 없어 0(10,000회 연산 반복 없음)', n2 == 0, n2)
    check('백필 — 새 unknown 계정만 1개 판정한다', n3 == 1 and accs3.get('새주임', {}).get('pwState') == 'default', [n3, accs3.get('새주임')])
    check('백필 — 세대 표시 뒤에도 이미 changed/default 인 계정은 다시 대조하지 않는다',
          accs3.get('관제용', {}).get('pwState') == 'changed' and accs3.get('대리', {}).get('pwState') == 'changed',
          [accs3.get('관제용'), accs3.get('대리')])
    check('백필 — 계정 저장소에 비밀번호 원문이 없다', '86690005' not in raw and 'personal1' not in raw and 'tvpassword' not in raw, '')
    check('백필 — 계정 공개 목록에 해시·토큰이 없다',
          all(not any(k in x for k in ('hash', 'auth')) for x in accs.values()), list(accs.values())[:1])

    # admin_devices 를 부를 때도 unknown 계정은 자동 판정된다
    rows2 = [
        {'id': 'a1', 'role': '관리자', 'hash': sha('adminpw'), 'auth': 'c' * 64, 'isAdmin': True, 'pwState': 'changed', 'pwChangedAt': 1},
        {'id': 'a3', 'role': '김주임', 'hash': sha('personal1'), 'auth': '4' * 64, 'pwState': ''},
        {'id': 'a6', 'role': '위주임', 'hash': sha('86690005'), 'auth': '5' * 64, 'pwState': ''},
    ]
    gets2 = []
    gets2.append("__G.push(doGet({parameter:{action:'admin_devices', auth:%s}}).text);" % G.js('c' * 64))
    r2 = G.block(GRID, gets=gets2, pre=digest_stub() + accounts_pre(rows2))
    adm = json.loads(r2['g'][0])
    acc2 = {x['role']: x for x in adm.get('accounts', [])}
    check('admin_devices — unknown 계정을 부를 때 자동으로 default/changed 로 채운다',
          acc2.get('김주임', {}).get('pwState') == 'changed' and acc2.get('위주임', {}).get('pwState') == 'default',
          [acc2.get('김주임'), acc2.get('위주임')])
    check('admin_devices 응답에 해시·비밀번호 원문이 없다',
          sha('personal1') not in json.dumps(adm, ensure_ascii=False) and 'personal1' not in json.dumps(adm, ensure_ascii=False), '')
    check('adminDevices_ 가 pwBackfill_ 을 부른다', 'function adminDevices_() {\n  try { pwBackfill_(); }' in GS, '')


def client_legacy_noti_checks():
    w = W.Web('index.html')
    w.login('관리자')
    w.set('window.__TODAY = "2026-12-18";')
    w.set('''
      DEV.ok = true; DEV.err = ''; DEV.now = 1797578000000;
      DEV.accounts = [
        {id:'a1', role:'관리자', isAdmin:true,  pwState:'changed', pwChangedAt:1797577548657, pwDefaultSeenAt:0},
        {id:'a2', role:'김주임', isAdmin:false, pwState:'changed', pwChangedAt:0, pwDefaultSeenAt:0},
        {id:'a3', role:'위주임', isAdmin:false, pwState:'default', pwChangedAt:0, pwDefaultSeenAt:0}
      ];
      DEV.list = [
        {id:'d1', kind:'apk', label:'앱 김주임', role:'김주임', adm:false, vehicles:['3439'], appv:'2.1.10', at:1797577919000, lastMs:1797577919000, online:false},
        {id:'d2', kind:'apk', label:'앱 관리자(구)', role:'관리자', adm:true, vehicles:['3329'], appv:'2.1.11', at:1797574260000, lastMs:1797574260000, online:false},
        {id:'d3', kind:'apk', label:'앱 관리자', role:'관리자', adm:true, vehicles:['3329'], appv:'2.1.13', noti:0, at:1797578100000, lastMs:1797578100000, online:true},
        {id:'d4', kind:'web', label:'브라우저 위주임', role:'위주임', adm:false, vehicles:['5330'], at:1797578000000, lastMs:1797578000000, online:true}
      ];
    ''')
    check('구버전 APK(noti 없음)만 있는 김주임 — 구독중(on)으로 판정', w.val('devRoleNoti_("김주임", false)') == 'on', w.val('devRoleNoti_("김주임", false)'))
    check('확실한 기록(noti=0)이 있는 관리자 — 구버전 기기가 있어도 알림 꺼짐(off)', w.val('devRoleNoti_("관리자", true)') == 'off', w.val('devRoleNoti_("관리자", true)'))
    check('구버전 APK 가 아닌 웹 기기(noti 없음)만 있으면 기록 없음(none) 그대로', w.val('devRoleNoti_("위주임", false)') == 'none', w.val('devRoleNoti_("위주임", false)'))
    h = w.html('devicesAdmHtml()')
    import re
    rows = re.findall(r'<div class="devrow">(.*?)</div></div>', h, re.S)
    d_kim = next((x for x in rows if '김주임' in x and '앱(APK)' in x), '')
    d_adm_old = next((x for x in rows if '앱 관리자(구)' in x), '')
    check('김주임 구버전 APK 기기 카드에도 「구독중」 배지', '구독중' in d_kim and 'devsub' in d_kim, d_kim[:260])
    check('관리자 구버전 기기 카드는 확실한 알림 꺼짐이 있으므로 구독중 배지를 달지 않는다', '구독중' not in d_adm_old, d_adm_old[:260])
    row_kim = next((m.group(0) for m in re.finditer(r'<div class="pwrow">.*?</div></div>', h, re.S) if '>김주임<' in m.group(0)), '')
    check('김주임 한 줄 — 비번 바뀜 완료 + 구독중 나란히', '비번 바뀜 완료' in row_kim and '구독중' in row_kim, row_kim)


def main():
    server_backfill_checks()
    client_legacy_noti_checks()
    sys.exit(W.report())


if __name__ == '__main__':
    main()
