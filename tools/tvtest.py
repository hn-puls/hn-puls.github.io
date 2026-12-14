#!/usr/bin/env python3
"""TV 관제 화면(tv.html · /tv/index.html) 검증 — dukpy DOM 스텁에서 실제 스크립트를 돌린다.

    python3 work/standalone/tools/tvtest.py

확인하는 것
  · 두 파일(tv.html, tv/index.html)이 바이트까지 같고, 공개 금지 값(관리자 비밀번호·64자리 토큰)이 없다.
  · 첫 진입은 잠금 화면 → 직책 비밀번호로 로그인해야 열린다(토큰은 저장, 다음에는 바로 열림).
  · 배차는 **한 줄**(시간·이름·구간)이고 글씨가 세 단계 — 지난 < 보통 < 지금(골드 반짝임·파랑 없음).
  · 오른쪽 **예약·전달 칸** — **오늘 배차 탭 오른쪽 전달사항(O~R열)만** 읽어 한 줄씩(예약현황 탭은 읽지 않는다).
  · 상단 **글씨 크기**(가−/가+/보통·크게·특대)가 기기에 저장되고 새로고침해도 유지된다.
  · 끊김 방어(마지막 화면 캐시) — 배차·달력·공지·차량 메모·예약현황까지.
"""
import datetime
import json
import os
import re
import sys

import dukpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # work/standalone
TV = os.path.join(ROOT, 'tv.html')
TVI = os.path.join(ROOT, 'tv', 'index.html')

FAILS = []
OKS = [0]


def ok(cond, label, extra=''):
    if cond:
        OKS[0] += 1
    else:
        FAILS.append(label)
        print('FAIL  ' + label + (('  ' + str(extra)[:240]) if extra else ''))


def script_of(html, sid):
    m = re.search(r'<script id="%s">([\s\S]*?)</script>' % sid, html)
    if not m:
        raise SystemExit('script %s 없음' % sid)
    return m.group(1)


def block(h, sel):
    """CSS 규칙 본문 — sel 다음 '}' 까지"""
    i = h.find(sel)
    if i < 0:
        return ''
    return h[i + len(sel):h.find('}', i)]


# 예약현황 탭 — 2026-12-14 사용자 지시로 TV 는 이 탭을 **읽지 않는다**.
# (서버에는 남아 있지만 패널에 쓰지 않는지 확인하려고 스텁만 둔다 — 양관영은 여기에만 있는 옛 줄)
RES = {"ok": True, "tab": "예약현황", "rows": [
    {"row": 2, "date": "2026-12-14", "kind": "관내", "time": "", "name": "양관영", "from": "", "to": "",
     "veh": "미정", "memo": "", "status": "예약"},
    {"row": 3, "date": "2027-01-20", "kind": "장거리", "time": "09:00", "name": "김석", "from": "해남평동",
     "to": "광주전대병원", "veh": "미정", "memo": "", "status": "예약"},
    {"row": 4, "date": "2026-12-16", "kind": "관내", "time": "13:30", "name": "김광준", "from": "북일",
     "to": "해남 터미널", "veh": "미정", "memo": "15:30 종료 · (수)", "status": "예약"},
    {"row": 5, "date": "2026-12-18", "kind": "장거리", "time": "09:30", "name": "김일호", "from": "문내면 외암길44",
     "to": "광주보훈병원", "veh": "미정", "memo": "재가", "status": "예약"},
    {"row": 6, "date": "2026-12-21", "kind": "장거리", "time": "09:30", "name": "박현자", "from": "현산",
     "to": "목포치과", "veh": "미정", "memo": "", "status": "예약"},
    {"row": 7, "date": "2026-12-21", "kind": "장거리", "time": "08:30", "name": "김세진", "from": "해남내사리",
     "to": "목포이봉섭내과", "veh": "미정", "memo": "", "status": "예약"},
    {"row": 8, "date": "2026-12-23", "kind": "장거리", "time": "09:00", "name": "강현수", "from": "지회",
     "to": "광주조대병원", "veh": "미정", "memo": "", "status": "예약"},
    {"row": 9, "date": "2027-01-11", "kind": "장거리", "time": "09:10", "name": "홍영묘", "from": "해남",
     "to": "광주밝은안과", "veh": "미정", "memo": "가예약", "status": "예약"},
    {"row": 10, "date": "2027-01-11", "kind": "장거리", "time": "08:30", "name": "양기호", "from": "지회",
     "to": "화순전대병원", "veh": "미정", "memo": "가예약", "status": "예약"},
    {"row": 11, "date": "2027-01-14", "kind": "장거리", "time": "11:00", "name": "양기호", "from": "지회",
     "to": "화순전대병원", "veh": "미정", "memo": "가예약", "status": "예약"},
    {"row": 12, "date": "2027-01-18", "kind": "장거리", "time": "12:30", "name": "정석기", "from": "해남",
     "to": "광주조대병원", "veh": "미정", "memo": "가예약", "status": "예약"},
    {"row": 13, "date": "2027-01-19", "kind": "장거리", "time": "13:00", "name": "임상옥", "from": "해남내사",
     "to": "광주보라안과", "veh": "미정", "memo": "", "status": "예약"},
]}

PRELUDE = r"""
var __els = {}, __store = {}, __reqs = [], __loginOk = true, __notice = { text: '폭설 예보 · 오전 배차 10분 일찍 출발' };
function __El(id) {
  return { id: id, innerHTML: '', textContent: '', hidden: false, className: '', value: '', disabled: false,
    onclick: null, onkeydown: null, focus: function () {} };
}
var document = {
  readyState: 'complete',
  getElementById: function (id) { if (!__els[id]) __els[id] = __El(id); return __els[id]; },
  addEventListener: function () {}
};
var window = { localStorage: {
    getItem: function (k) { return (__store[k] == null) ? null : __store[k]; },
    setItem: function (k, v) { __store[k] = String(v); },
    removeItem: function (k) { delete __store[k]; } } };
var localStorage = window.localStorage;
var setInterval = function () { return 1; }, clearInterval = function () {};
/* 네트워크 끊김 재현 — 첫 로딩·갱신 중 script.google.com 응답이 실패하는 상황 */
var __FAIL_TABS = false, __FAIL_READ = false, __NO_TAB = false, __FAIL_META = false, __RES_FAIL = false;
var __TABS = ["12-14", "12월달력", "27년 01월", "예약현황", "시각회원 입력셀", "이용자 입력셀", "공휴일"];
var __TAB_CSV = null, __CAL_CSV = null, __RES = null;
var __VEHS = [{ no: '3329', color: 1, driver: '박대리' }, { no: '5988', color: 2, driver: '김팀장' }, { no: '3439', color: 3, driver: '김주임' }];
var __VNOTES = { '3329': { text: '금요일 주유' } };
function XMLHttpRequest() { this.readyState = 0; this.status = 0; this.responseText = ''; }
XMLHttpRequest.prototype.open = function (m, u) { this.url = String(u); };
XMLHttpRequest.prototype.send = function () {
  var self = this, u = this.url, body = null;
  __reqs.push(u);
  function j(o) { body = JSON.stringify(o); }
  if (__FAIL_TABS && u.indexOf('action=tabs') >= 0) {
    self.status = 0; self.responseText = ''; self.readyState = 4;
    if (self.onreadystatechange) self.onreadystatechange();
    return;
  }
  if (__FAIL_READ && u.indexOf('action=read') >= 0) {
    self.status = 0; self.responseText = ''; self.readyState = 4;
    if (self.onreadystatechange) self.onreadystatechange();
    return;
  }
  if (__FAIL_META && (u.indexOf('action=notice') >= 0 || u.indexOf('action=vnotes') >= 0 || u.indexOf('action=vehicles') >= 0)) {
    self.status = 0; self.responseText = ''; self.readyState = 4;
    if (self.onreadystatechange) self.onreadystatechange();
    return;
  }
  var __au = (/([?&]auth=([^&]*))/.exec(u) || [])[2] || '';
  try { __au = decodeURIComponent(__au); } catch (e0) { __au = ''; }
  if (u.indexOf('action=login') < 0 && __au.indexOf('yyyy') === 0) j({ ok: false, error: 'unauthorized' });
  else if (u.indexOf('open-meteo.com') >= 0) j({ current: { temperature_2m: 3.6, weather_code: 3 } });
  else if (u.indexOf('action=login') >= 0) j(__loginOk ? { ok: true, role: '김주임', isAdmin: false, ver: 0 } : { ok: false, error: 'invalid_password' });
  else if (u.indexOf('action=tabs') >= 0) j({ ok: true, tabs: __NO_TAB ? ["12월달력", "공휴일"] : __TABS });
  else if (u.indexOf('action=reserve') >= 0) { if (__RES_FAIL) { self.status = 0; self.responseText = ''; self.readyState = 4; if (self.onreadystatechange) self.onreadystatechange(); return; } j(__RES); }
  else if (u.indexOf('action=read') >= 0) {
    if (u.indexOf(encodeURIComponent('12월달력')) >= 0) body = __CAL_CSV;
    else body = __TAB_CSV;
  }
  else if (u.indexOf('action=notice') >= 0) j({ ok: true, notice: __notice });
  else if (u.indexOf('action=vehicles') >= 0) j({ ok: true, vehicles: __VEHS });
  else if (u.indexOf('action=vnotes') >= 0) j({ ok: true, notes: __VNOTES });
  else j({ ok: false, error: 'unknown' });
  self.status = 200; self.responseText = (body == null ? '' : String(body)); self.readyState = 4;
  if (self.onreadystatechange) self.onreadystatechange();
};
"""


def main():
    h1 = open(TV, encoding='utf-8').read()
    h2 = open(TVI, encoding='utf-8').read()

    # ── 0) 파일 ──
    ok(h1 == h2, 'tv.html 과 tv/index.html 이 바이트까지 같다')
    ok('noindex' in h1, '검색엔진 차단(noindex)')
    ok('!86693062' not in h1, '관리자 평문 비밀번호 없음')
    ok(not re.findall(r'[0-9a-f]{64}', h1), '64자리 토큰·해시 없음', re.findall(r'[0-9a-f]{64}', h1)[:1])
    ok('id="lk"' in h1 and 'type="password"' in h1, '첫 진입 잠금(비밀번호 입력)')
    ok('hn-puls TV 관제' in h1, '화면 제목')
    ok('data-act' not in h1, 'TV 화면에는 앱 버튼 동작을 섞지 않는다')
    ok('orientation:portrait' in h1 and 'orientation:landscape' in h1,
      '반응형 — 가로/세로 화면을 나눠 배치한다')
    ok(h1.count('.cols.n') >= 6 and '.cols.n6' in h1, '차량 수(1~6)+예약 칸만큼 컬럼 클래스')
    ok('repeat(2,1fr)' in h1 and '(max-width:760px)' in h1 and 'grid-template-columns:1fr' in h1,
      '세로·좁은 화면은 1~2단')

    # ── 라이트 모드 ──
    ok('--bg:#F5F7FA' in h1 and 'background:var(--bg)' in h1, '밝은 라이트 모드 — 연회색 바탕')
    ok('#0B1220' not in h1 and 'rgba(7,11,20,.86)' not in h1, '다크 모드 색이 남아 있지 않다')
    ok('name="theme-color" content="#F5F7FA"' in h1, 'theme-color 도 라이트')
    ok('--card:#FFFFFF' in h1 and 'box-shadow:var(--sh)' in h1, '흰 카드 + 옅은 그림자(앱과 같은 톤)')

    # ── 1) 배차 카드 — 한 줄 (2줄 구조 제거) ──
    run = block(h1, '.run{')
    ok('display:grid' in run, '배차 카드가 그리드', run[:120])
    ok('grid-template-columns:2.6em minmax(0,auto) minmax(0,1fr) auto' in run,
      '한 줄 = 시간 · 이름 · 구간 · (오른쪽) 배지 4칸 (시간 칸은 em — 글씨 배율을 따라간다)', run[:200])
    ok('grid-template-rows' not in run, '2줄(시간·이름 / 목적지) 구조를 없앴다', run[:200])
    ok('.run .tm{' in h1 and '.run .nm{' in h1 and '.run .rt{' in h1
       and 'grid-area' not in h1[h1.find('.run .tm{'):h1.find('.run .rt{')],
      '시간·이름·구간을 grid-area 로 나누지 않는다(자리 순서대로 한 줄)')
    ok('font-size:calc(var(--r)*var(--k,1)*var(--l,1)*var(--fs,1))' in run,
      '한 줄 전체가 --r(단계)·--k(줄마다 배율)·--l(칸 단계)·--fs(글씨 설정)로 그려진다', run[:220])
    ok('.run .nm{' in h1 and 'white-space:nowrap' in block(h1, '.run .nm{')
       and 'text-overflow' not in block(h1, '.run .nm{'), '이름은 한 줄이되 …로 생략하지 않는다(배율로 맞춤)')
    ok('white-space:nowrap' in block(h1, '.run .rt{') and 'text-overflow' not in block(h1, '.run .rt{'),
      '구간도 한 줄이되 절대 자르지 않는다')

    def rmax(sel):
        m = re.search(r'--r:clamp\((\d+)px,([\d.]+)vw,(\d+)px\)', block(h1, sel))
        return (int(m.group(1)), float(m.group(2)), int(m.group(3))) if m else (0, 0, 0)

    base_r, now_r = rmax('.run{'), rmax('.run.now{')
    ok(base_r[2] >= 27, '배차 행 — 1920 가로에서 27px 이상(전부 큰 글씨)', base_r)
    ok(rmax('.run.old{')[2] == 0, '지난 배차도 같은 크기 — 따로 작게 줄이지 않는다(2026-12-14 지시)', rmax('.run.old{'))
    ok(rmax('.run.next{')[2] == 0, '다음 배차도 같은 크기 — 테두리로만 구분', rmax('.run.next{'))
    ok(now_r[2] >= base_r[2] + 9, '해당 시간(지금) 이용자만 확실히 더 크다', (now_r, base_r))
    ok(now_r[1] * 19.2 >= 36, '1920 가로에서 지금 배차가 36px 이상', now_r)

    # ── 2) 지금 강조 — 파랑 없이 골드 반짝임 ──
    ok('#2563EB' not in block(h1, '.run.now{') + block(h1, '.run.next{') + block(h1, '.tag{')
       and '#1D4ED8' not in h1 and '#E3EEFF' not in h1 and '#EDF4FF' not in h1
       and 'var(--acc)' not in block(h1, '.run.now{') + block(h1, '.tag{'),
      '지금·다음 배차의 파란 강조가 남아 있지 않다')
    nowc = block(h1, '.run.now{')
    ok('linear-gradient(105deg,#FFFCF3' in nowc and '#FFF4D9' in nowc, '지금 배차는 따뜻한 골드 그라데이션', nowc[:200])
    ok('animation:nowGlow' in nowc and 'nowSheen' in nowc, '지금 배차에 은은한 반짝임 애니메이션', nowc[:220])
    ok('@keyframes nowGlow' in h1 and '@keyframes nowSweep' in h1 and '@keyframes nowSheen' in h1,
      '반짝임 키프레임(숨쉬는 빛 · 지나가는 광택 · 천천히 흐르는 배경)')
    ok('.run.now::after{' in h1 and 'nowSweep' in block(h1, '.run.now::after{'),
      '카드 위로 빛이 지나가는 반짝임(::after)', block(h1, '.run.now::after{')[:160])
    ok('prefers-reduced-motion:reduce' in h1 and '.run.now{animation:none}' in h1,
      '동작 줄이기 설정이면 반짝임을 끈다')
    ok('color:#6A4200' in block(h1, '.run.now .tm,.run.now .nm{'), '골드 바탕 위 글씨는 진한 갈색(고대비)')
    ok("다음" in h1 and "cls === 'now' ? '<span class=\"tag\">지금</span>' : ''" in h1,
      "'다음' 은 배지 없이 테두리로만 구분(폭을 아낀다)")
    ok('linear-gradient(180deg,#FBD863,#E9B01F)' in h1 and '.run.now .tag{' in h1, '지금 배지는 골드')

    # ── 3) 오른쪽 예약·전달 칸 ──
    ok('<div class="cols n3" id="cols">' in h1 or 'class="cols n3" id="cols"' in h1, '컬럼 그리드 자리')
    ok('.rescol{' in h1 and 'function reserveHtml' in h1 and 'function reserveModel' in h1,
      '오른쪽 예약·전달 칸(예약현황 연동) 코드')
    ok('.cols.res.n4{grid-template-columns:repeat(3,minmax(0,1fr)) minmax(0,1.06fr)' in h1,
      '차량 3대 + 예약 칸 = 4칸(예약 칸은 조금 넓게)')
    ok('grid-template-columns:auto auto minmax(0,auto) minmax(0,1fr)' in block(h1, '.rrow{'),
      '예약 한 건은 **한 줄**(날짜·시간·이름·구간)', block(h1, '.rrow{')[:180])
    rr = block(h1, '.rrow{')
    ok('font-size:calc(clamp(12px,.94vw,18px)*var(--k,1)*var(--fs,1))' in rr,
      '예약 줄도 칸 배율·글씨 설정을 따른다', rr[:200])
    ok('.rrow .rr{' in h1 and 'text-overflow' not in block(h1, '.rrow .rr{'),
      '예약 구간도 …로 생략하지 않는다(배율로 맞춤)')
    ok('function fitPanel' in h1 and "setProperty('--k'" in h1, '예약 칸도 넘치면 글씨를 줄여 맞춘다')
    ok('function setCells' in h1 and 'over(setCells(' in h1,
      '줄 맞춤이 재는 칸 목록을 setCells() 로 만들어 넘긴다(undefined 로 넘어가 터지지 않게)')
    ok('function fitCol' in h1 and 'function colOver' in h1 and 'function fitNowRoute' in h1,
      '한 칸을 통째로 맞추는 fitCol — 세로·가로를 함께 본다')
    ok('function colTall' in h1 and 'if (colTall(col, rows, body)) {' in h1
       and 'if (!colTall(col, rows, body)) break;' in h1,
      '가로만 넘칠 때는 지난 배차를 걷어 내지 않는다(세로일 때만)')
    ok('function fitRows' not in h1 and 'function fitColScale' not in h1,
      '옛 맞춤(fitRows·fitColScale)은 없앴다')
    ok('function textW' in h1 and 'measureText' not in h1 and 'left:-99999px' in h1,
      '글자 폭은 보이지 않는 칸에 찍어 잰다 — 잘린 칸(scrollWidth)으로는 넘침을 못 찾는다')
    ok('function over' in h1 and "c.className === 'rt'" in h1,
      '구간 칸은 여백을 두고, 이름 칸은 글자가 칸보다 길 때만 줄인다')
    # 2026-12-14 사용자 확정 규칙: 접지도 숨기지도 않는다
    ok('data-min' not in h1 and "style.display = 'none'" in h1,
      '예약 칸은 줄을 접지 않는다(data-min 접기 없음)')
    ok("contains('old')" in h1 and 'olds.push' in h1 and 'for (i = 0; i < olds.length; i++)' in h1,
      '세로가 모자라면 **지난 배차만** 맨 위부터 걷어 낸다(현재·예정은 건드리지 않는다)')
    ok('function syncPastHead' in h1 and "'지난 ' + n + '건'" in h1,
      '걷어 낸 만큼 “지난 N건” 머리글도 맞춘다')

    core = script_of(h1, 'core')
    tv = script_of(h1, 'tv')

    tab = open(os.path.join(HERE, 'fixtures', 'tab-12-14.csv'), encoding='utf-8').read()
    cal = open(os.path.join(HERE, 'fixtures', 'calendar-12월달력.csv'), encoding='utf-8').read()

    def run_tv(pw='86690005', now_hm=(9, 12), seed=None, cache=None, flags=None, after=None, fs=None):
        hh, mm = now_hm
        d = datetime.datetime(2026, 12, 14, hh, mm, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
        ms = int(d.timestamp() * 1000)
        prog = [PRELUDE,
                '__TAB_CSV = %s;' % json.dumps(tab),
                '__CAL_CSV = %s;' % json.dumps(cal),
                '__RES = %s;' % json.dumps(RES, ensure_ascii=False),
                'Date.now = function () { return %d; };' % ms,
                core, tv]
        if seed:
            prog.insert(4, '__store["tv.auth.v1"] = %s;' % json.dumps(json.dumps(seed)))
        else:
            prog.append('document.getElementById("lk").value = %s;' % json.dumps(pw))
            prog.append('login();')
        if cache is not None:
            prog.insert(4, '__store["tv.data.v1"] = %s;' % json.dumps(json.dumps(cache, ensure_ascii=False)))
        if fs is not None:
            prog.insert(4, '__store["tv.fs.v2"] = %s;' % json.dumps(str(fs)))
        for k, v in (flags or {}).items():
            prog.insert(4, 'var %s = %s;' % (k, 'true' if v else 'false'))
        for line in (after or []):
            prog.append(line)
        prog.append('JSON.stringify({els: __els, reqs: __reqs, store: __store, lock: T.lock, '
                    'auth: T.auth, role: T.role, tab: T.tab, vehs: T.vehs, cal: T.cal, '
                    'fs: T.fs, at: T.at, bad: T.bad, grid: (T.grid ? T.grid.length : 0), '                    'lkmsg: document.getElementById("lkmsg").textContent});')
        return json.loads(dukpy.evaljs('\n'.join(prog)))

    # ── 4) 잠금 → 로그인 ──
    r = run_tv(pw='')
    ok(r['els']['lock']['hidden'] is False and r['els']['wrap']['hidden'] is True, '비밀번호 없이 열리지 않는다(잠금 화면)')
    ok(r['els']['lkmsg']['textContent'] != '', '빈 비밀번호는 안내', r['els']['lkmsg']['textContent'])

    prelude_saved = PRELUDE
    globals()['PRELUDE'] = PRELUDE.replace('var __TABS', 'var __loginOk = false;\nvar __TABS', 1)
    r = run_tv(pw='0000')
    ok(r['els']['wrap']['hidden'] is True, '틀린 비밀번호로는 열리지 않는다')
    ok('맞지 않습니다' in r['els']['lkmsg']['textContent'], '틀린 비밀번호 안내', r['els']['lkmsg']['textContent'])
    globals()['PRELUDE'] = prelude_saved

    # ── 5) 맞는 비밀번호 → 오늘 화면 ──
    r = run_tv(pw='86690005')
    ok(r['els']['wrap']['hidden'] is False and r['els']['lock']['hidden'] is True, '로그인하면 관제 화면이 열린다')
    ok(r['store'].get('tv.auth.v1', '').startswith('{'), '기기에 로그인을 저장한다(다음부터 바로)')
    ok(any('action=tabs' in u for u in r['reqs']), '탭 목록을 읽는다')
    ok(not any('action=reserve' in u for u in r['reqs']),
      '예약현황 탭(action=reserve)은 읽지 않는다 — 오늘 배차 탭 O~R열만', [u for u in r['reqs'] if 'action=' in u][:4])
    ok(r['tab'] == '12-14', '오늘(12-14) 탭을 찾는다', r['tab'])

    cols = r['els']['cols']['innerHTML']
    ok(cols.count('class="vcol"') == 3, '차량 3단 컬럼', cols.count('class="vcol"'))
    ok(cols.count('class="rescol"') == 1, '오른쪽에 예약·전달 칸 하나', cols.count('class="rescol"'))
    ok(cols.find('3329') < cols.find('5988') < cols.find('3439') < cols.find('class="rescol"'),
      '컬럼 순서는 3329·5988·3439 다음에 예약 칸(맨 오른쪽)',
      re.findall(r'class="plate"><span class="dot[^"]*"></span>([^<]+)<', cols))
    ok('김금숙' in cols and '박찬영' in cols, '오늘 배차 이름이 보인다')
    ok('run now' in cols and 'tag">지금' in cols, '09:12 기준 진행 중 배차 강조(골드 카드)',
      re.findall(r'class="run [^"]*"', cols)[:4])
    ok('run next' in cols and 'tag nx' not in cols, '바로 다음 배차는 테두리로 강조(배지 없음)')
    # 2026-12-14: 지금 창이 -10분~+10분이라 09:12 에는 09:05·09:10 둘 다 지금, 지난 줄은 08:00·08:10·08:20
    ok(cols.count('class="run now"') == 3, '09:12 — 지금 창(-10~+10) 안의 배차 3건이 모두 지금(3329 09:05·09:10 · 3439 09:05)',
      re.findall(r'<div class="run ([a-z]+)"><span class="tm">([^<]*)', cols))
    ok(cols.count('class="run old"') == 3, '09:12 — 08:00~08:20 지난 배차 3건도 카드로', cols.count('class="run old"'))
    ok('<span class="tm">09:10</span>' in cols and 'run now' in cols, '09:12 — 09:10 도 지금 카드')

    # 한 줄 구조 — 카드마다 tm → nm → rt 순서, 목적지가 별도 줄이 아니다
    card = re.compile(r'<div class="run( [a-z]+)?"><span class="tm">[^<]*</span><span class="nm">[^<]*</span>'
                      r'<span class="rt">[^<]*</span>(<span class="tag[^"]*">[^<]*</span>)?</div>')
    ok(len(card.findall(cols)) == cols.count('class="run'), '모든 배차 카드가 한 줄(시간·이름·구간) 모양',
      card.findall(cols)[:2])
    ok('<span class="rt">구교 주공→우리병원</span>' in cols, '구간은 출발→도착으로 한 줄에 붙는다',
      cols[cols.find('09:05'):cols.find('09:05') + 200])
    ok('style="--vc:#' in cols, '차량 색상 바가 컬럼마다 붙는다')
    ok('금요일 주유' in cols, '차량 전달사항(메모)도 보인다')
    ok('박대리' in cols and '김팀장' in cols and '김주임' in cols, '차량 머리에 담당 이름')

    # ── 6) 예약·전달 칸 — **오늘 배차 탭 오른쪽 전달사항(O~R열)만** ──
    panel = cols[cols.find('class="rescol"'):]
    ok('예약 · 전달' in panel, '패널 제목')
    ok('>13건<' in panel, '상단 건수 배지 — 오늘·장거리·관내 예약 13건', panel[:240])
    # 오늘 = 12/14(월) 이진택 09:05 — 배차표에 이미 있어도 O~R열에 적힌 그대로 보인다
    ok('rrow today' in panel and '>오늘<' in panel and '이진택' in panel and '해남→광주세계로탑치과' in panel,
      '오늘 예약 — 12/14(월) 이진택 09:05 해남→광주세계로탑치과', panel[panel.find('>오늘<'):panel.find('>오늘<') + 320])
    ok('b-done">배차됨' in panel, '오늘 배차표에 이미 든 예약은 배차됨 배지로')
    # 장거리 10 — 해남 관외(광주·목포·화순)
    ok('장거리 예약' in panel and '<b>10</b>' in panel and '김일호' in panel
       and '문내면외암길44→광주보훈병원' in panel, '장거리 예약 10건 — 김일호(12/18) 줄까지 한 줄로',
      re.findall(r'<div class="rsh"><span>([^<]*)</span><span class="ln"></span><b>([^<]*)</b>', panel))
    ok('(재가)' in panel, '끝에 붙은 괄호는 배지로((재가))')
    ok('12/18(금)' in panel and '09:30' in panel, '예약 날짜·시간이 그대로 보인다')
    ok('박현자' in panel and '김세진' in panel and '임상옥' in panel and '김석' in panel,
      '장거리 예약이 하나도 빠지지 않는다(박현자·김세진·임상옥·김석)')
    ok('가예약' in panel and panel.count('b-pre">가예약') == 4, '가예약 네 건 표시', panel.count('b-pre'))
    # 관내 2 — 해남 안(우리병원·해남 터미널)
    ok('관내 예약' in panel and '<b>2</b>' in panel and '김광준' in panel and '북일→해남 터미널' in panel,
      '관내 예약 — 12/16 김광준 13:30 북일→해남 터미널')
    ok('~15:30 종료' in panel, '두 번째 시간은 끝나는 시간으로')
    ok('송철섭' in panel and '현산→우리병원' in panel, '관내 예약 — 12/18 송철섭(현산→우리병원)')
    # 고정 운행 3 — 오늘(월) 요일
    ok('고정 운행' in panel and '이성근' in panel and '11:00·15:30' in panel and '황산 옥동→우리병원' in panel,
      '고정 운행 — 오늘(월) 해당 줄을 시간·이름·구간으로')
    ok('박일수' in panel and '10:00·15:40' in panel, '박일수 (월,금) 고정 운행도')
    ok('박찬영' in panel and 'rrow dim' in panel, '이미 배차된 고정 운행(박찬영 13:05)은 배차됨으로 흐리게')
    # 전달 4 — 기간·안내·이름 없는 줄
    ok('>전달<' in panel and '손춘남 (입원)' in panel, '전달 — 손춘남 (입원)')
    ok('12월17일 오전 X' in panel, '"12월17일 오전 X" 는 예약이 아니라 전달(이름 없는 줄)')
    ok('은광학교' in panel and '12.4-3439' in panel, '전달 — 1/4까지 은광학교 · 차량 기록')
    ok(panel.find('은광학교') > panel.find('>전달<') and panel.find('12.4-3439') > panel.find('>전달<'),
      '날짜 뒤에 까지·부터·~·- 가 붙은 줄은 예약이 아니라 전달 칸에')
    # 연차 5 — 다음 줄로 이어지는 12월31일까지
    ok('>연차<' in panel and '<span>12/18</span>' in panel and '<span>12/23</span>' in panel
       and '<span>12/28</span>' in panel and '<span>12/30</span>' in panel and '<span>12/31</span>' in panel,
      '연차 날짜 칩 — 다음 줄 12월31일까지')
    # 예약현황 탭에만 있던 옛 줄(양관영)은 이제 뜨지 않는다
    ok('양관영' not in panel, '예약현황 탭에만 있던 양관영은 뜨지 않는다(사용자 지시)')
    ok(panel.count('이진택') == 1, '이진택 줄은 한 번만(오늘 예약)', panel.count('이진택'))
    ok(panel.count('김광준') == 1, '김광준 줄은 한 번만(관내 예약)', panel.count('김광준'))

    # ── 6c) 오직 오늘 배차 탭 O~R열 — 고치면 다음 폴링에 그대로, 지우면 사라진다 ──
    ok('function loadReserve' not in h1 and '&action=reserve' not in h1 and 'T.reserves' not in h1,
      '예약현황 탭을 읽는 코드(loadReserve·T.reserves)가 아예 없다 — 소스가 O~R열 하나')

    # O~R열에 새 예약을 적으면 다음 폴링(5초)에 바로 뜬다
    def note_row(text, ncol=26):
        cells = ['""'] * ncol
        cells[14] = '"%s"' % text
        return '\n' + ','.join(cells)

    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        '__TAB_CSV = __TAB_CSV + %s;' % json.dumps(note_row('12/17(목) 오수민 14:10 해남 - 우리병원'), ensure_ascii=False),
        'loadAll();'])
    cols = r['els']['cols']['innerHTML']
    ok('오수민' in cols and '12/17(목)' in cols and '14:10' in cols,
      '시트 O~R열에 적은 예약이 다음 폴링(5초)에 그대로 뜬다', cols[-420:])

    # 지운 줄은 다음 폴링에 사라진다 — 시트와 화면이 어긋나지 않게
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        '__TAB_CSV = __TAB_CSV.replace("12/18(금) 송철섭 09:40 현산 - 우리병원 (재가)", "");',
        'loadAll();'])
    ok('송철섭' not in r['els']['cols']['innerHTML'], '시트에서 지운 줄은 다음 폴링에 사라진다')

    # 배차 탭 오른쪽 전달사항도 한 번의 폴링에 바뀐다
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        '__TAB_CSV = __TAB_CSV.replace("손춘남 (입원)", "손춘남 (퇴원)");',
        'loadAll();'])
    panel2 = r['els']['cols']['innerHTML']
    panel2 = panel2[panel2.find('class="rescol"'):]
    ok('손춘남 (퇴원)' in panel2 and '손춘남 (입원)' not in panel2,
      '배차 탭 전달사항 수정도 다음 폴링에 바로 반영', panel2[:200])

    ok('폭설 예보' in r['els']['noticeTx']['textContent'], '긴급 공지 배너', r['els']['noticeTx']['textContent'])
    ok('3°' in r['els']['wxT']['textContent'] or '4°' in r['els']['wxT']['textContent'], '해남 날씨(온도)')
    ok(r['els']['wxE']['textContent'] == '☁️', '날씨 코드 3 → ☁️')
    ok('12월 14일' in r['els']['dt']['innerHTML'], '오늘 날짜')
    ok(re.match(r'\d{2}:\d{2}:\d{2}', r['els']['clk']['textContent']) is not None, '실시간 시계')
    ok('3329 <b>9</b>' in r['els']['sum']['innerHTML'] and '5988 <b>5</b>' in r['els']['sum']['innerHTML'],
      '차량별 건수 요약')
    ok(r['els']['sum']['innerHTML'].find('3329') < r['els']['sum']['innerHTML'].find('5988')
       < r['els']['sum']['innerHTML'].find('3439'), '요약 배지 순서도 컬럼과 같다')
    ok(any('12%EC%9B%94%EB%8B%AC%EB%A0%A5' in u or '12월달력' in u for u in r['reqs']), '이 달 달력 탭을 함께 읽는다')
    ok((r.get('cal') or {}).get('days', {}).get('18'), '달력 일정(12/18 박대리 연차)도 파싱')
    ok('5초마다' in r['els']['conn']['textContent'], '연결 상태·자동 갱신 표시')

    # ── 6b) 09:17 — 지금 창(-10~+10) 밖으로 나간 앞 배차는 지난 줄로 ──
    r = run_tv(pw='86690005', now_hm=(9, 17))
    cols = r['els']['cols']['innerHTML']
    ok('<span class="tm">9:10</span>' in cols or '<span class="tm">09:10</span>' in cols, '09:17 — 지금 배차는 9:10')
    ok('<span class="tm">09:05</span>' in cols and 'class="run old"' in cols,
      '09:17 — 09:05 는 창을 지나 지난 줄이지만 **화면에 그대로 남는다**')

    # ── 6c) 지금 창 경계 — -11분(꺼짐) / -10분(켜짐) / 0분(켜짐) / +10분(켜짐) / +11분(꺼짐) ──
    def cls_at(tm, nm, cols):
        m = re.search(r'<div class="run([^"]*)"><span class="tm">' + re.escape(tm) +
                      r'</span><span class="nm">' + re.escape(nm), cols)
        return (m.group(1).strip() if m else None)

    for (hh, mm), want, label in [((9, 39), 'next', '-11분 — 아직 안 켜짐'),
                                  ((9, 40), 'now', '-10분 — 켜짐'),
                                  ((9, 50), 'now', '0분 — 켜짐'),
                                  ((10, 0), 'now', '+10분 — 켜짐'),
                                  ((10, 1), 'old', '+11분 — 꺼짐')]:
        r = run_tv(pw='86690005', now_hm=(hh, mm))
        got = cls_at('09:50', '박일수', r['els']['cols']['innerHTML'])
        ok(got is not None and want in got.split(), '09:50 배차 지금 창 %02d:%02d — %s' % (hh, mm, label), got)

    # ── 6d) 같은 시간대 여러 건이면 **모두** 지금 — 13:30 김창수 · 13:30 강현수 · 13:30 황복자 ──
    # (오늘 시트에 이미 김창수·강현수 13:30 이 있어 황복자 한 줄만 더한다)
    extra = ('\n"","황복자","13:30","우리병원 - 마산","","","","","","","","","","",""')
    r = run_tv(pw='86690005', now_hm=(13, 30), after=['__TAB_CSV = __TAB_CSV + %s; loadAll();'
                                                     % json.dumps(extra, ensure_ascii=False)])
    cols = r['els']['cols']['innerHTML']
    col3329 = cols[cols.find('3329'):cols.find('5988')]
    ok(cls_at('13:30', '김창수', cols) == 'now' and cls_at('13:30', '강현수', cols) == 'now'
       and cls_at('13:30', '황복자', cols) == 'now',
      '같은 13:30 배차 세 건이 **모두 지금(골드)** 으로 강조 — 한 건만 고르지 않는다',
      re.findall(r'<div class="run ([a-z]+)"><span class="tm">([^<]*)</span><span class="nm">([^<]*)', col3329))
    ok(col3329.count('class="run now"') == 3 and col3329.count('>지금<') == 3,
      '한 칸에 지금 배지가 세 개(같은 시각 전부)', (col3329.count('class="run now"'), col3329.count('>지금<')))

    # ── 7) 18:30 — 지난 배차도 한 건도 접지 않고 전부 보여 준다 ──
    r = run_tv(pw='86690005', now_hm=(18, 30), seed={'role': '김주임', 'auth': 'x' * 64, 'ver': 0})
    cols = r['els']['cols']['innerHTML']
    ok('class="past"' in cols, '18:30 — 지난 배차 묶음')
    ok('prow' not in cols and '건 더' not in cols, '“… N건 더” 줄이 없다', cols[cols.find('건 더') - 60:cols.find('건 더') + 20] if '건 더' in cols else '')
    ok(len(re.findall(r'<div class="run', cols)) == 15, '18:30 — 배차 15건이 한 건도 빠지지 않고 전부 그려진다',
      len(re.findall(r'<div class="run', cols)))
    ok('run now' not in cols, '18:30 — 지금 배차 없음')
    ok(r['els']['wrap']['hidden'] is False, '저장된 로그인으로는 잠금 없이 바로 열린다')

    # ── 7b) 배차가 10건 넘는 차량도 전부 — 긴 하루(15건) 모양 ──
    many = (''.join('"","%s","%02d:%02d","%s - 우리병원","","","","","","","","","","",""\n'
                    % (nm, 8 + i // 2, 10 * (i % 2), nm) for i, nm in enumerate(
                        ['김일호', '박현자', '김세진', '강현수', '홍영묘', '양기호', '정석기', '임상옥',
                         '송철섭', '황복자', '김광준', '김금숙', '박찬영', '박일수', '이진택'])))
    r = run_tv(pw='86690005', now_hm=(11, 0), after=['__TAB_CSV = __TAB_CSV + %s; loadAll();'
                                                    % json.dumps('\n' + many, ensure_ascii=False)])
    cols = r['els']['cols']['innerHTML']
    ok('prow' not in cols and '건 더' not in cols, '15건짜리 날도 “… N건 더” 없이', '')
    ok(cols.count('<span class="nm">양기호</span>') >= 1 and '임상옥' in cols and '이진택' in cols,
      '15건 모두 화면에 그려진다')
    ok(cols.count('class="run now"') >= 2, '15건 날에도 같은 시간대 배차는 모두 지금',
      cols.count('class="run now"'))

    # ── 8) 글씨 크기 설정 ──
    ok('id="fszDn"' in h1 and 'id="fszUp"' in h1 and 'id="fszLb"' in h1, '상단에 가− · 가+ · 현재 단계')
    ok('id="fsz"' in h1 and h1.find('id="fsz"') < h1.find('id="dt"'), '글씨 설정은 상단 바(날짜·시계 앞)')
    ok('.fsb{' in h1 and 'min-width:clamp(40px,2.7vw,54px)' in block(h1, '.fsb{'),
      '버튼이 크다(리모컨·터치로 누르기 쉽게)')
    ok("var FS_STEPS = [['-25%', 0.75], ['-20%', 0.80], ['-15%', 0.85], ['-10%', 0.90], ['-5%', 0.95], ['기본', 1.00]," in h1
       and "['+35%', 1.35]]" in h1 and 'var FS_BASE = 5' in h1,
      '글씨를 5% 간격 13단계(75%~135%)로 미세조정', h1[h1.find('var FS_STEPS'):h1.find('var FS_STEPS') + 200])
    fs_m = re.search(r'var FS_STEPS = \[(.*?)\];', h1, re.S)
    fs_steps = re.findall(r"\['([^']+)', ([\d.]+)\]", fs_m.group(1)) if fs_m else []
    ok(len(fs_steps) == 13 and fs_steps[0][0] == '-25%' and fs_steps[5][0] == '기본'
       and fs_steps[-1][0] == '+35%' and float(fs_steps[5][1]) == 1.0, '단계 13개 · 가운데가 기본(100%)', fs_steps)
    ok(all(abs((float(fs_steps[i + 1][1]) - float(fs_steps[i][1])) - 0.05) < 1e-6 for i in range(len(fs_steps) - 1)),
      '모든 단계가 5% 간격', [float(s[1]) for s in fs_steps])
    ok("var LS_FS = 'tv.fs.v2'" in h1 and 'function fsStep' in h1 and "lsSet(LS_FS" in h1,
      '고른 단계를 기기(localStorage)에 저장한다')
    ok("setProperty('--fs'" in h1, '고른 배율을 화면 변수(--fs)에 적용')
    ok('function fsLabel' in h1 and "if (i === FS_BASE) return '기본'" in h1, '가운데 라벨이 현재 단계를 보여 준다')

    r = run_tv(pw='86690005', fs=None)
    ok(r['els']['fszLb']['textContent'] == '기본', '처음에는 기본(100%)', r['els']['fszLb']['textContent'])
    r = run_tv(pw='86690005', fs=None, after=['fsStep(1);'])
    ok(r['els']['fszLb']['textContent'] == '+5%' and r['store'].get('tv.fs.v2') == '6',
      '가+ → +5%, 기기에 저장', (r['els']['fszLb']['textContent'], r['store'].get('tv.fs.v2')))
    r = run_tv(pw='86690005', fs=6, after=['fsStep(-1); fsStep(-1);'])
    ok(r['els']['fszLb']['textContent'] == '-5%' and r['store'].get('tv.fs.v2') == '4',
      '가− 두 번 → -5%', (r['els']['fszLb']['textContent'], r['store'].get('tv.fs.v2')))
    r = run_tv(pw='86690005', fs=12, after=['fsStep(1); fsStep(1);'])
    ok(r['els']['fszLb']['textContent'] == '+35%' and r['store'].get('tv.fs.v2') == '12',
      '+35% 에서 더 키우지 않는다(끝)', (r['els']['fszLb']['textContent'], r['store'].get('tv.fs.v2')))
    ok(r['els']['fszUp']['disabled'] is True and r['els']['fszDn']['disabled'] is False, '+35% 에서는 가+ 를 끈다')
    r = run_tv(pw='86690005', fs=0, after=['fsStep(-1); fsStep(-1);'])
    ok(r['els']['fszLb']['textContent'] == '-25%' and r['store'].get('tv.fs.v2') == '0', '가− → -25%(끝)')
    ok(r['els']['fszDn']['disabled'] is True, '-25% 에서는 가− 를 끈다')
    r = run_tv(pw='', fs=9)
    ok(r['els']['fszLb']['textContent'] == '+20%', '저장된 단계가 잠금 화면에서도 유지(새로고침해도 그대로)',
      r['els']['fszLb']['textContent'])

    # ── 8b) 칸 너비 조절 — 저장·드래그·초기화 ──
    ok('id="colRst"' in h1 and 'aria-label="칸 너비 초기화"' in h1, '상단에 칸 초기화(↺) 버튼')
    ok(".split{position:absolute" in h1 and 'cursor:col-resize' in h1 and 'touch-action:none' in h1,
      '칸 경계마다 드래그 손잡이(마우스·터치)')
    ok('.split:hover::before' in h1 and 'background:#3182F6' in block(h1, '.split:hover::before,'),
      '손잡이에 마우스를 올리면 강조')
    ok("var LS_COLS = 'tv.cols.v1'" in h1 and 'function colsSave' in h1 and 'function colsWidths' in h1,
      '칸 너비를 기기에 저장한다(tv.cols.v1)')
    ok('function dragWidths' in h1 and 'function splitDown' in h1 and 'function layoutSplits' in h1,
      '끌어서 너비를 바꾸는 코드')
    ok('var COL_MIN = 150' in h1, '칸 최소 너비 제한', h1[h1.find('var COL_MIN'):h1.find('var COL_MIN') + 40])
    ok('function colsReset' in h1 and "lsSet(LS_COLS, '')" in h1, '초기화하면 저장한 너비를 지운다')
    ok("setAttribute('role', 'separator')" in h1 and "setAttribute('aria-label', '칸 너비 조절')" in h1
       and 'd.tabIndex = 0' in h1, '손잡이는 키보드로도 잡을 수 있다(role=separator)')
    ok('function splitKey' in h1 and "key === 'ArrowRight'" in h1, '← → 키로도 칸 너비 조절')
    ok("box.querySelectorAll('.split')" in h1 and 'box.appendChild(keep[i])' in h1,
      '5초마다 다시 그려도 손잡이 요소를 그대로 다시 붙인다(끄는 중·초점 유지)')
    ok('colsApplySaved(box)' in h1 and 'fitCols();' in h1.split('function colsReset')[1][:80],
      '너비를 바꾸면 바로 다시 맞춘다(fitCols)')

    # 드래그 계산(순수 함수) — 합을 유지하고 최소 너비를 지킨다
    probe = '\n'.join([PRELUDE, 'Date.now = function () { return 0; };', core, tv,
                       'JSON.stringify({' +
                       'a: dragWidths([450,450,450,480], 0, 100),' +
                       'b: dragWidths([450,450,450,480], 0, -400),' +
                       'c: dragWidths([450,450,450,480], 3, 400),' +
                       'd: dragWidths([100,100], 0, 50),' +
                       'e: (function(){ colsSave([410,430,450,470]); return colsWidths(); })()' +
                       '});'])
    g = json.loads(dukpy.evaljs(probe))
    ok(g['a'] == [550, 350, 450, 480], '왼쪽으로 100px 늘리면 옆 칸이 그만큼 줄어든다', g['a'])
    ok(g['b'] == [150, 750, 450, 480], '최소 너비(150px) 아래로는 줄지 않는다', g['b'])
    ok(g['c'] == [450, 450, 450, 480], '마지막 칸은 오른쪽 이웃이 없어 그대로', g['c'])
    ok(g['d'] == [100, 100], '두 칸 합이 너무 좁으면 반반(짐작으로 터지지 않음)', g['d'])
    ok(g['e'] == [410, 430, 450, 470], '저장한 너비를 그대로 되살린다', g['e'])

    # 같은 내용이면 칸 DOM 을 다시 그리지 않는다(깜빡임·손잡이 초점 끊김 방지)
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        'document.getElementById("cols").innerHTML = "SENTINEL";', 'loadAll();',
        'document.getElementById("probe").textContent = (document.getElementById("cols").innerHTML === "SENTINEL") ? "skip" : "redraw";'])
    ok(r['els']['probe']['textContent'] == 'skip', '내용이 그대로면 칸을 다시 그리지 않는다(5초 깜빡임 없음)',
      r['els']['probe']['textContent'])
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        'document.getElementById("cols").innerHTML = "SENTINEL";',
        '__TAB_CSV = __TAB_CSV.replace("김금숙", "김금숙B");', 'loadAll();',
        'document.getElementById("probe").textContent = (document.getElementById("cols").innerHTML.indexOf("김금숙B") >= 0) ? "redraw" : "skip";'])
    ok(r['els']['probe']['textContent'] == 'redraw', '시트가 바뀌면 그때는 다시 그린다', r['els']['probe']['textContent'])

    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        'colsSave([410, 430, 450, 470]);',
        'document.getElementById("probe").textContent = __store["tv.cols.v1"];'])
    ok('"w":[410,430,450,470]' in r['els']['probe']['textContent'],
      '새로고침해도 남도록 localStorage 에 적힌다', r['els']['probe']['textContent'])
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        'colsSave([410, 430, 450, 470]);', 'colsReset();',
        'document.getElementById("probe").textContent = (colsWidths() === null) ? "none" : "kept";'])
    ok(r['els']['probe']['textContent'] == 'none', '↺ 초기화하면 저장된 너비가 사라진다(기본 비율로)')
    # 칸 수가 바뀌면(차량 1대 등)저장값을 적용하지 않는다
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        'colsSave([410, 430, 450, 470]);',
        'document.getElementById("probe").textContent = (colsWidths().length === 4) ? "four" : "?";'])
    ok(r['els']['probe']['textContent'] == 'four', '칸 수와 함께 저장한다')

    # ── 7c) 세로가 모자랄 때 — 지난 배차부터 하나씩, 그래도 모자라면 그때만 글씨 축소 ──
    fit_probe = '\n'.join([PRELUDE, 'Date.now = function () { return 0; };', core, tv, r"""
function __mkStyle(){ var m={}; return {display:'', setProperty:function(k,v){ m[k]=String(v); },
  getPropertyValue:function(k){ return m[k]||''; }, removeProperty:function(k){ delete m[k]; if(k==='display') this.display=''; }}; }
function __row(kind,h){ var st=__mkStyle(); return { kind:kind, style:st, h:h, scrollHeight:h, clientHeight:h,
  classList:{ contains:function(c){ return c===kind; } }, querySelector:function(){ return null; } }; }
function __try(spec, bodyH){
  var rows=[], i, col, lb={textContent:''}, head={ style:{display:''}, querySelector:function(){ return lb; } }, body={ clientHeight:bodyH };
  for (i=0;i<spec.length;i++) rows.push(__row(spec[i][0], spec[i][1]));
  col={ __rows:rows, className:'', style:__mkStyle() };
  Object.defineProperty(body,'scrollHeight',{ configurable:true, get:function(){
    var k=parseFloat(col.style.getPropertyValue('--k')||'1')||1, n=0, j;
    for (j=0;j<rows.length;j++) if (rows[j].style.display!=='none') n+=rows[j].h*k;
    return Math.round(n); }});
  col.querySelector=function(sel){ if(sel==='.vbody') return body; if(sel==='.past') return head; return null; };
  col.querySelectorAll=function(sel){
    if(sel==='.run.old') return rows.filter(function(r){ return r.kind==='old'; });
    if(sel==='.run.now') return rows.filter(function(r){ return r.kind==='now'; });
    return rows; };
  fitCol(col);
  var vis=[]; for (i=0;i<rows.length;i++) vis.push(rows[i].style.display==='none' ? rows[i].kind : '+');
  var shown=0; for (i=0;i<rows.length;i++) if (rows[i].style.display!=='none') shown++;
  return { vis:vis, shown:shown, k:col.style.getPropertyValue('--k'), past:lb.textContent, head:head.style.display };
}
JSON.stringify({
  a: __try([['old',100],['old',100],['old',100],['old',100],['old',100],['now',100],['',100],['',100]], 500),
  b: __try([['now',100],['',100],['',100],['',100],['',100],['',100]], 500),
  c: __try([['now',100],['',100],['',100]], 500),
  d: __try([['old',100],['old',100],['now',100]], 500)
});
"""])
    f = json.loads(dukpy.evaljs(fit_probe))
    ok(f['a']['vis'] == ['old', 'old', 'old', '+', '+', '+', '+', '+'],
      '세로가 모자라면 **맨 위 지난 배차부터 1개씩** 걷어 낸다(3개 숨김)', f['a'])
    ok(f['a']['past'] == '지난 2건', '걷어 낸 만큼 “지난 2건”으로 머릿글을 고친다', f['a']['past'])
    ok(f['a']['k'] == '1', '지난 배차만 걷어 내서 맞으면 글씨는 그대로', f['a']['k'])
    ok(all(f['a']['vis'][i] == '+' for i in (5, 6, 7)), '지금·예정 배차는 하나도 숨기지 않는다', f['a']['vis'])
    ok(f['b']['shown'] == 6 and float(f['b']['k']) < 1 and f['b']['head'] == 'none',
      '지난 배차를 다 뺐는데도 넘치면 — 머릿글을 감추고 글씨를 즐인다', f['b'])
    ok('now' not in f['b']['vis'] and '+' in f['b']['vis'], '그때도 지금·예정 배차는 전부 남긴다', f['b']['vis'])
    ok(f['c']['k'] == '1' and f['c']['shown'] == 3, '들어가면 글씨를 줄이지 않는다', f['c'])
    ok(f['d']['vis'] == ['+', '+', '+'] and f['d']['k'] == '1',
      '조금만 넘으면 지난 줄을 접지 않고 그대로 둔다(3건이면 들어간다)', f['d'])

    # ── 9) 저장된 로그인이 서버에서 거부되면 다시 잠금 ──
    globals()['PRELUDE'] = PRELUDE.replace('var __TABS', 'var __loginOk = false;\nvar __TABS', 1)
    r = run_tv(pw='', seed={'role': '김주임', 'auth': 'y' * 64, 'ver': 0})
    ok(r['els']['lock']['hidden'] is False, '서버가 거부하면 잠금 화면으로 돌아간다')
    ok('다시' in (r.get('lkmsg') or ''), '다시 로그인 안내', repr(r.get('lkmsg')))
    globals()['PRELUDE'] = prelude_saved

    # ── 10) 네트워크 끊김 방어 — 마지막 정상 화면 캐시 ──
    ok('var LS_CACHE' in h1 and 'function cacheSave' in h1 and 'function cacheLoad' in h1,
      '성공한 마지막 화면을 기기(localStorage)에 저장하는 캐시 코드가 있다')
    ok('마지막 화면 유지' in h1 and '다시 연결 중' in h1, '끊긴 동안 조용한 안내(하단 상태 줄)')
    ok('String(o.date) !== sheetISO()' in h1.split('function cacheLoad')[1].split('function cacheSave')[0],
      '지금 보여야 하는 날짜(16:30 이후에는 내일)의 캐시만 복원한다')
    ok('res:' not in h1.split('function cacheSave')[1].split('function cacheDrop')[0],
      '예약현황은 캐시에 담지 않는다 — 배차 CSV(O~R열 포함)만 저장')

    ms12 = int(datetime.datetime(2026, 12, 14, 9, 12, tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp() * 1000)

    def cache_obj(date='2026-12-14'):
        return {'v': 1, 'date': date, 'at': ms12, 'tab': '12-14', 'csv': tab.replace('김금숙', '캐시금숙'),
                'calTab': '12월달력', 'calCsv': cal, 'notice': {'text': '캐시 공지 · 아침에 등록'},
                'vehs': [{'no': '3329', 'color': 1, 'driver': '박대리'},
                         {'no': '5988', 'color': 2, 'driver': '김팀장'},
                         {'no': '3439', 'color': 3, 'driver': '김주임'}],
                'notes': {'3329': '캐시 메모'}}

    r = run_tv(pw='86690005', now_hm=(9, 12), cache=cache_obj(),
               flags={'__FAIL_TABS': True, '__FAIL_READ': True, '__FAIL_META': True, '__RES_FAIL': True})
    cols = r['els']['cols']['innerHTML']
    ok(cols.count('class="vcol"') == 3 and '캐시금숙' in cols,
      '첫 로딩이 끊겨도 캐시의 배차로 화면을 그린다', cols[:140])
    ok('15' in r['els']['sum']['innerHTML'] and '오늘 배차 탭 없음' not in r['els']['sum']['innerHTML'],
      '0건으로 비우지 않는다(캐시 건수 그대로)')
    ok('마지막 화면 유지' in r['els']['conn']['textContent'], '하단 상태 줄에만 재연결 중으로 조용히')
    ok(r['els']['led']['className'] == 'led bad', '연결 표시등은 끊김')
    ok('캐시 공지' in r['els']['noticeTx']['textContent'], '긴급 공지도 캐시로 유지')
    ok('캐시 메모' in cols, '차량 메모도 캐시로 유지')
    ok('class="rescol"' in cols and '김일호' in cols, '예약·전달 칸도 캐시로 유지', cols[-300:])
    ok(any('action=tabs' in u for u in r['reqs']) and r['grid'] > 0, '끊겨도 5초 폴링이 계속 다시 시도한다')

    r = run_tv(pw='86690005', now_hm=(9, 12), flags={'__FAIL_TABS': True, '__FAIL_READ': True})
    ok(r['grid'] == 0 and '다시 시도 중' in r['els']['conn']['textContent'],
      '캐시가 없을 때만 다시 시도 중으로 표시')

    r = run_tv(pw='86690005', now_hm=(9, 12))
    stored = json.loads(r['store'].get('tv.data.v1', '{}'))
    ok(stored.get('date') == '2026-12-14' and stored.get('tab') == '12-14', '정상 로딩은 오늘 날짜로 캐시')
    ok('김금숙' in (stored.get('csv') or ''), '배차 CSV 를 저장')
    ok(bool(stored.get('calCsv')) and (stored.get('notice') or {}).get('text'), '달력·공지도 함께 저장')
    ok(stored.get('vehs') and len(stored['vehs']) == 3, '차량 목록도 저장')
    ok('res' not in stored, '저장된 캐시에 예약현황 키가 없다(배차 CSV 하나로 그린다)')

    r = run_tv(pw='86690005', now_hm=(9, 12), after=['__FAIL_TABS = true; __FAIL_READ = true; loadAll();'])
    cols = r['els']['cols']['innerHTML']
    ok('김금숙' in cols and r['grid'] > 0, '갱신 중 끊겨도 마지막 배차가 그대로')
    ok('마지막 화면 유지' in r['els']['conn']['textContent'], '그때도 하단에만 재연결 중')

    r = run_tv(pw='86690005', now_hm=(9, 12), cache=cache_obj(), flags={'__NO_TAB': True})
    ok(r['grid'] == 0 and '오늘 배차 탭 없음' in r['els']['sum']['innerHTML'],
      '오늘 탭이 없다는 정상 응답이면 비우고 그렇게 알린다')
    ok('tv.data.v1' not in r['store'], '그때는 캐시도 지운다')

    r = run_tv(pw='86690005', now_hm=(9, 12), cache=cache_obj(date='2026-12-13'),
               flags={'__FAIL_TABS': True, '__FAIL_READ': True})
    ok(r['grid'] == 0 and '김금숙' not in r['els']['cols']['innerHTML'],
      '날짜가 지난 캐시는 복원하지 않는다(어제 배차를 오늘로 보이지 않게)')

    # ── 11) 예약 줄 해석 단위 검증 ──
    probe = '\n'.join([PRELUDE,
                       'Date.now = function () { return %d; };' % ms12,
                       core, tv,
                       'JSON.stringify({'
                       'd1: noteDated("12/18(금) 송철섭 09:40 현산 - 우리병원 (재가)"),'
                       'd2: noteDated("12/18(금) 김일호09:30문내면외암길44-광주보훈병원(재가)"),'
                       'd3: noteDated("1/4(월)까지  은광학교 이용(1/6방학)"),'
                       'd4: noteDated("12월17일 오전 X"),'
                       'd5: noteDated("12/16(수) 김광준 13:30 15:30 북일 - 해남 터미널"),'
                       'd6: noteDated("1/20 (수) 김석09:00 해남평동 - 광주전대병원"),'
                       'd7: noteDated("12.4-3439/12.10-3329 / 12.14-3439"),'
                       'd8: noteDated("1/11(월) 홍영묘 09:10 해남 - 광주밝은안과(가예약)"),'
                       'ser: serialIso("46387"),'
                       'p: parseFixedRun("(월,금) 박일수 10시, 15:40 화산 월호 - 우리병원"),'
                       'k1: reserveKind("", "현산 - 목포치과", ""),'
                       'k2: reserveKind("", "북일 - 해남 터미널", ""),'
                       'hh: padHHMM("9:5") + "|" + padHHMM("09:05")});'])
    g = json.loads(dukpy.evaljs(probe))
    ok(g['d1']['iso'] == '2026-12-18' and g['d1']['name'] == '송철섭', '전달사항의 날짜·이름 읽기', g['d1'])
    ok(g['d2']['name'] == '김일호', '붙여 쓴 날짜 줄도 이름을 읽는다', g['d2'])
    ok(g['d3']['name'] == '', '"까지"는 이름으로 보지 않는다', g['d3'])
    ok(g['d4']['iso'] == '2026-12-17' and g['d4']['name'] == '', '"12월17일 오전 X"는 예약이 아니라 전달', g['d4'])
    ok(g['d5']['name'] == '김광준' and g['d5']['time'] == '13:30' and g['d5']['end'] == '15:30'
       and g['d5']['route'] == '북일 - 해남 터미널', '시간이 둘이면 앞이 출발·뒤가 끝나는 시간', g['d5'])
    ok(g['d6']['name'] == '김석' and g['d6']['time'] == '09:00' and g['d6']['route'] == '해남평동 - 광주전대병원',
      '"1/20 (수)" 처럼 띄어 쓴 요일도, "김석09:00" 처럼 붙은 이름도 읽는다', g['d6'])
    ok(g['d7']['period'] is True, '"12.4-3439/…" 는 날짜 뒤에 - 가 붙은 차량 기록 — 예약이 아니라 전달', g['d7'])
    ok(g['d8']['memo'] == '가예약' and g['d8']['route'] == '해남 - 광주밝은안과',
      '끝의 (가예약)은 구간에서 떼어 배지로', g['d8'])
    ok(g['k1'] == '장거리' and g['k2'] == '관내', '관외 지명(목포)은 장거리 · 해남 안(북일·터미널)은 관내', (g['k1'], g['k2']))
    ok(g['ser'] == '2026-12-31', '시트가 날짜를 46387 같은 숫자로 남겨도 12/31 로 읽는다', g['ser'])
    ok(g['p'] and g['p']['days'] == [1, 5] and g['p']['times'] == ['10:00', '15:40'], '고정 운행 요일·시간', g['p'])
    ok(g['hh'] == '|09:05', '시간은 HH:MM 으로 다듬는다', g['hh'])

    # ── 12) 화요일 노래교실(12-15 실제 시트) — 시간·구간 없이 이름만 · 2열 동승자 · 구분선 아래 오후 줄 ──
    tab15 = open(os.path.join(HERE, 'fixtures', 'tab-12-15.csv'), encoding='utf-8').read()
    T15 = ["12-14", "12-15", "12월달력", "27년 01월", "예약현황", "시각회원 입력셀", "공휴일"]
    ms15 = int(datetime.datetime(2026, 12, 15, 15, 0,
                                 tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp() * 1000)

    def run_tv15(extra=None):
        """12-15 15:00 시각으로 폴링 한 번 — 오늘 탭이 12-15 로 바뀐 뒤의 화면"""
        after = ['__TABS = %s;' % json.dumps(T15),
                 '__TAB_CSV = %s;' % json.dumps(tab15),
                 'Date.now = function () { return %d; };' % ms15,
                 'loadAll();'] + list(extra or [])
        return run_tv(pw='86690005', now_hm=(9, 12), after=after)

    r = run_tv15()
    ok(r['tab'] == '12-15', '12-15 탭을 오늘로 고른다', r['tab'])
    cols = r['els']['cols']['innerHTML']
    ok(cols.count('class="vcol"') == 3, '노래교실 날도 차량 3단 컬럼', cols.count('class="vcol"'))
    ok('<b>15</b>건 배차' in r['els']['sum']['innerHTML'], '요약 배지는 15건(3329 5 · 5988 7 · 3439 3)',
      r['els']['sum']['innerHTML'][:200])
    for nm in ('서달막', '김안자', '김덕모', '박찬영', '김창수'):
        ok(nm in cols, '3329 이름만 줄이 보인다 — %s' % nm)
    for nm in ('장금자', '박금안', '박종신', '박정순', '임평규'):
        ok(nm in cols, '5988 이름만 줄이 보인다 — %s' % nm)
    for nm in ('김광자', '정창진'):
        ok(nm in cols, '3439 이름만 줄이 보인다 — %s' % nm)
    ok('유미대자 · 김동호' in cols and '박금안 · 정영례' in cols and '박종신 · 임경주' in cols
       and '박정순 · 홍영묘' in cols,
      '2열 동승자 이름은 한 사람처럼 붙여 보인다(유미대자 · 김동호)')
    ok('class="run notime"' in cols, '시간 없는 줄은 지난 줄(old)이 아니라 시간없음 줄로 그린다')
    ok(cols.count('class="run notime"') == 13, '시간 없는 줄 13건(3329 5 · 5988 5 · 3439 3)이 모두 그려진다',
      cols.count('class="run notime"'))
    ok(cols.count('<div class="run') == 15, '노래교실 날 배차 15건이 한 건도 빠지지 않는다(10:00·13:00 포함)',
      cols.count('<div class="run'))
    ok('<span class="tm">10:00</span>' in cols and '<span class="tm">13:00</span>' in cols,
      '시간이 적힌 줄(임평규 10:00·13:00)은 시간 그대로')
    ok(cols.count('class="run old"') == 2, '15:00 — 지난 줄은 10:00·13:00 두 건뿐(이름 줄은 지난 줄이 아니다)',
      cols.count('class="run old"'))
    ok('지난 2건' in cols, '“지난 N건”도 시간 있는 두 건만 센다')
    ok('class="run now"' not in cols, '15:00 — 지금 강조는 없다(시간 있는 배차가 창 밖)')
    ok(cols.find('서달막') < cols.find('김안자') < cols.find('김덕모') < cols.find('박찬영') < cols.find('김창수'),
      '이름 줄은 시트 위→아래 순서 그대로(구분선 아래 김창수도 맨 끝)')
    ok(cols.find('임평규') < cols.find('장금자') and cols.find('장금자') < cols.find('유미대자'),
      '5988 — 시간 있는 줄(10:00·13:00)이 먼저, 이름 줄이 시트 순서대로')
    ok('--:--' not in cols, '시간 없는 줄에 --:-- 같은 빈 시간 글자를 찍지 않는다')

    # ── 13) 자정이 지나면 새로고침 없이 다음 날 탭으로 바뀐다 ──
    ms_next = int(datetime.datetime(2026, 12, 15, 0, 0, 20,
                                    tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp() * 1000)
    r = run_tv(pw='86690005', now_hm=(23, 59), after=[
        '__TABS = %s;' % json.dumps(T15),
        'Date.now = function () { return %d; };' % ms_next,
        '__TAB_CSV = %s;' % json.dumps(tab15),
        'window.__TODAY = undefined;',
        'loadAll();'])
    ok(r['tab'] == '12-15', '자정이 지나면 5초 폴링(loadAll)이 다음 날 탭(12-15)으로 바꾼다', r['tab'])
    ok('서달막' in r['els']['cols']['innerHTML'], '자정 뒤 화면은 15일 노래교실 배차', r['els']['cols']['innerHTML'][:200])
    ok(r['els']['dt']['innerHTML'].find('12월 15일') >= 0, '상단 날짜도 12월 15일로 바뀐다', r['els']['dt']['innerHTML'])
    # 어제 화면 캐시가 오늘 화면을 덮지 않는다
    ms_prev = int(datetime.datetime(2026, 12, 14, 23, 59, tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp() * 1000)
    r = run_tv(pw='86690005', now_hm=(23, 59), after=[
        '__TABS = %s;' % json.dumps(T15),
        'Date.now = function () { return %d; };' % ms_next,
        '__FAIL_TABS = true; __FAIL_READ = true;',
        'window.__TODAY = undefined;',
        'loadAll();'])
    ok('서달막' not in r['els']['cols']['innerHTML'],
      '자정 직후 서버가 잠깐 끊겨도 어제(14일) 캐시를 오늘처럼 걸지 않는다')

    # ── 14) 16:30 자동 전환 — 16:29 오늘 / 16:30 내일(내일 배차는 전부 예정, 지금·지난 없음) ──
    ok('var NEXT_AT = 16 * 60 + 30' in h1 and 'function targetISO' in h1 and 'function sheetISO' in h1,
      '16:30 전환 시각(NEXT_AT)과 보는 날짜 규칙(targetISO·sheetISO)이 있다')
    ok('if (future) up.push(runs[j]);' in h1 and 'var future = (sheetISO() > todayISO());' in h1,
      '내일 배차표는 지난·지금 판정 없이 모든 배차를 예정으로 그린다')
    ok('id="sched"' in h1 and 'id="schedD"' in h1 and 'id="schedB"' in h1 and '.sched .sbd{' in h1,
      '상단에 보는 스케줄 날짜 + 내일 배지 자리')
    ok('function drawSched' in h1 and 'drawSched();' in h1.split('function drawClock')[1][:400],
      '시계 틱(1초)마다 스케줄 날짜·배지를 칠한다')

    D15 = ["12-14", "12-15", "12월달력", "27년 01월", "예약현황", "시각회원 입력셀", "공휴일"]

    def ms_at(hh, mm):
        return int(datetime.datetime(2026, 12, 14, hh, mm,
                                     tzinfo=datetime.timezone(datetime.timedelta(hours=9))).timestamp() * 1000)

    def run_at(hh, mm, tabs, csv, extra=None, cache=None, flags=None, now_hm=None):
        after = ['__TABS = %s;' % json.dumps(tabs),
                 '__TAB_CSV = %s;' % json.dumps(csv),
                 'Date.now = function () { return %d; };' % ms_at(hh, mm),
                 'window.__TODAY = undefined;',
                 'loadAll();'] + list(extra or [])
        return run_tv(pw='86690005', now_hm=(now_hm or (9, 12)), after=after, cache=cache, flags=flags)

    # 16:29 — 아직 오늘
    r = run_at(16, 29, D15, tab)
    ok(r['tab'] == '12-14', '16:29 — 아직 오늘(12-14) 배차표', r['tab'])
    ok(r['els']['sched']['hidden'] is True, '16:29 — 오늘 배차표라 스케줄 날짜 카드는 숨김')
    ok('12월 14일' in r['els']['dt']['innerHTML'], '16:29 — 오른쪽 시계는 오늘 날짜 그대로')
    ok('class="run old"' in r['els']['cols']['innerHTML'] and 'class="run now"' not in r['els']['cols']['innerHTML'],
      '16:29 — 오늘 기준으로 지난 배차가 정상으로 회색 처리')

    # 16:30 — 내일(12-15 화요일 노래교실)
    r = run_at(16, 30, D15, tab15)
    ok(r['tab'] == '12-15', '16:30 — 5초 폴링이 내일(12-15) 배차표로 넘긴다', r['tab'])
    cols = r['els']['cols']['innerHTML']
    ok('2026년 12월 15일 (화)' in r['els']['schedD']['textContent'],
      '상단에 보는 스케줄 날짜가 2026년 12월 15일 (화)로 보인다', r['els']['schedD']['textContent'])
    ok(r['els']['sched']['hidden'] is False and r['els']['schedB']['hidden'] is False
       and '<span class="sbd" id="schedB" hidden>내일</span>' in h1, "오늘이 아니므로 '내일' 배지가 붙는다",
      (r['els']['sched']['hidden'], r['els']['schedB']['hidden']))
    ok(r['els']['dt']['hidden'] is True, '내일을 걸었을 때는 오른쪽 시계의 오늘 날짜를 감춘다(날짜는 하나만)')
    ok(r['els']['clk']['textContent'].startswith('16:30') and '12월 14일' in r['els']['dt']['innerHTML'],
      '오른쪽 실시간 시계는 지금 시각(16:30)·오늘 날짜 그대로', (r['els']['clk']['textContent'], r['els']['dt']['innerHTML']))
    ok('class="run old"' not in cols and 'class="past"' not in cols and '지난' not in cols,
      '내일 배차는 하나도 지난 줄·지난 N건으로 접히지 않는다', re.findall(r'class="run [a-z]+"', cols)[:6])
    ok('class="run now"' not in cols and '>지금<' not in cols,
      '내일 16:30 배차가 지금으로 반짝이지 않는다', cols.count('class="run now"'))
    ok(cols.count('<div class="run') == 15, '내일 배차 15건이 모두 예정으로 그려진다', cols.count('<div class="run'))
    ok(cls_at('10:00', '임평규', cols) == cls_at('13:00', '임평규', cols) == '',
      '내일 배차는 첫 줄도 테두리 강조 없이 모두 같은 예정 줄', (cls_at('10:00', '임평규', cols), cls_at('13:00', '임평규', cols)))
    ok('<b>15</b>건 배차' in r['els']['sum']['innerHTML'] and '내일 배차 탭 없음' not in r['els']['sum']['innerHTML'],
      '요약도 내일 배차표 15건', r['els']['sum']['innerHTML'][:160])
    stored = json.loads(r['store'].get('tv.data.v1', '{}'))
    ok(stored.get('date') == '2026-12-15' and stored.get('tab') == '12-15',
      '캐시도 내일 날짜(2026-12-15)로 저장한다', (stored.get('date'), stored.get('tab')))

    # 새로고침 없이 — 같은 화면에서 16:29 → 16:30
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        '__TABS = %s;' % json.dumps(D15),
        '__TAB_CSV = %s;' % json.dumps(tab15),
        'Date.now = function () { return %d; };' % ms_at(16, 29),
        'window.__TODAY = undefined;', 'loadAll();', 'var __at29 = T.tab;',
        'Date.now = function () { return %d; };' % ms_at(16, 30), 'loadAll();',
        'document.getElementById("probe").textContent = __at29 + ">" + T.tab;'])
    ok(r['els']['probe']['textContent'] == '12-14>12-15',
      '새로고침 없이 16:29 → 16:30 에 5초 폴링만으로 내일 배차표로 바뀐다', r['els']['probe']['textContent'])

    # 내일 탭이 아직 없으면(주말·생성 전) — 빈 화면이 아니라 오늘 배차표로 폴백
    r = run_at(16, 30, ["12-14", "12월달력", "27년 01월", "예약현황", "공휴일"], tab)
    ok(r['tab'] == '12-14', '16:30 이어도 내일 탭이 없으면 오늘 배차표로 폴백(빈 화면 아님)', r['tab'])
    ok(r['els']['sched']['hidden'] is True and '12월 14일' in r['els']['dt']['innerHTML'],
      '폴백이면 상단도 오늘 날짜 그대로(내일로 표시하지 않는다)')
    cols = r['els']['cols']['innerHTML']
    ok(cols.count('class="vcol"') == 3 and '<b>15</b>건 배차' in r['els']['sum']['innerHTML'],
      '폴백 화면은 오늘 배차 15건 그대로', r['els']['sum']['innerHTML'][:140])
    ok('내일 배차 탭 없음' not in r['els']['sum']['innerHTML'],
      '폴백일 때 "내일 배차 탭 없음" 으로 겁주지 않는다')
    ok(cls_at('09:50', '박일수', cols) == 'old', '폴백 화면은 오늘 기준 판정(09:50 은 지난 배차)', cls_at('09:50', '박일수', cols))

    # 캐시도 보는 날짜 기준 — 16:30 전환 뒤 오늘 캐시가 내일 화면을 덮지 않는다(16:35 에 새로 켜진 TV)
    r = run_at(16, 35, D15, tab15, cache=cache_obj(date='2026-12-14'), now_hm=(16, 35),
               flags={'__FAIL_TABS': True, '__FAIL_READ': True, '__FAIL_META': True})
    ok(r['grid'] == 0 and '캐시금숙' not in r['els']['cols']['innerHTML'],
      '16:35 — 오늘(12-14) 캐시는 내일 화면으로 복원하지 않는다')
    ok('2026년 12월 15일 (화)' in r['els']['schedD']['textContent'] and r['els']['schedB']['hidden'] is False,
      '16:35 끊김 — 화면은 내일 날짜(내일 배지)로 표시', r['els']['schedD']['textContent'])
    r = run_at(16, 35, D15, tab15, cache=dict(cache_obj(date='2026-12-15'), tab='12-15'), now_hm=(16, 35),
               flags={'__FAIL_TABS': True, '__FAIL_READ': True, '__FAIL_META': True})
    ok(r['grid'] > 0 and '캐시금숙' in r['els']['cols']['innerHTML'],
      '16:35 — 내일(12-15) 캐시는 그대로 복원(끊겨도 벽 화면이 비지 않는다)')
    ok('class="run old"' not in r['els']['cols']['innerHTML'], '복원한 내일 화면도 지난 줄 없이')
    ok('2026년 12월 15일 (화)' in r['els']['schedD']['textContent'], '복원해도 상단은 내일 날짜')

    # 16:30 이 지나 계속 끊겨도 아침부터 걸어 둔 오늘 화면을 내일로 둔갑시키지 않는다
    r = run_tv(pw='86690005', now_hm=(9, 12), after=[
        '__FAIL_TABS = true; __FAIL_READ = true; __FAIL_META = true;',
        'Date.now = function () { return %d; };' % ms_at(16, 40), 'loadAll();'])
    ok(r['grid'] > 0 and '2026년 12월 14일 (월)' in r['els']['schedD']['textContent'],
      '9시에 열어 둔 TV 가 16:40 에 끊겨도 화면은 오늘(12-14) 날짜 그대로', r['els']['schedD']['textContent'])
    ok(r['els']['sched']['hidden'] is True, '떠 있는 배차가 오늘 것이면 내일 배지를 붙이지 않는다')

    print('\n결과: %d 통과 / %d 실패' % (OKS[0], len(FAILS)))
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
