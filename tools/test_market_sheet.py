#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📉 증시 현황 확인창 · ⏰ 알람 버튼 등 대리 전용 메인 버튼 시험 (v2.1.16)

    python3 tools/test_market_sheet.py

  · index.html — 대리 로그인일 때만 배차 상단 액션 줄(#vbar)에 「⏰ 알람」(#bMorning) · 「📉 증시」(#bMarket) 버튼이 보인다.
    다른 직책(관리자·김주임·위주임·팀장·관제용·빈 값)에서는 두 버튼 모두 hidden.
  · ⏰ 알람 버튼 → #morningSheet (다음 알람 예정·켜짐/꺼짐·알람음 선택·10초 뒤 테스트).
  · 📉 증시 버튼 → #marketSheet — 코스피·코스닥·S&P500·나스닥 현재 지수·등락률·최근 조회 시각·알림 기준(-1/-2/-3%)·새로고침.
  · marketLoad 가 ?action=market(&fresh=1) 을 부르고 응답을 그린다. 다른 직책에서는 열리지 않는다.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                   # noqa: E402

check = W.check
SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()

# ── 1. 정적 ────────────────────────────────────────────────────────────────
check('메인 버튼 HTML — ⏰ 알람 · 📉 증시 가 #vbar 로 그려진다',
      'id="bMorning"' in SRC and 'id="bMarket"' in SRC and '⏰ 알람' in SRC and '📉 증시' in SRC)
check('#morningSheet · #marketSheet 마크업 + SHEET_IDS 포함',
      'id="morningSheet"' in SRC and 'id="marketSheet"' in SRC
      and "'morningSheet'" in SRC and "'marketSheet'" in SRC)
check('증시 시트 — 코스피·코스닥·S&P500·나스닥 · 알림 기준 -1% / -2% / -3% · 새로고침 버튼',
      '코스피 · 코스닥 · S&P500 · 나스닥' in SRC and '-1% / -2% / -3%' in SRC
      and 'data-act="marketrefresh">새로고침' in SRC)

# ── 2. 메인 버튼 — 대리에게만 ────────────────────────────────────────────────
w = W.Web()
for role in ['관리자', '김주임', '위주임', '팀장', '관제용', '센터장', '']:
    w.login(role)
    bar = w.html("(function(){ renderVBar(); return byId('vbar').innerHTML; })()")
    check('직책 %s — ⏰ 알람·📉 증시 버튼 hidden' % (role or '(없음)'),
          'id="bMorning"' in bar and 'id="bMorning" data-act="morningsheet" hidden' in bar
          and 'id="bMarket" data-act="marketsheet" hidden' in bar, bar[-260:])
w.login('대리')
bar = w.html("(function(){ renderVBar(); return byId('vbar').innerHTML; })()")
check('대리 — ⏰ 알람·📉 증시 버튼 보임(hidden 없음) + 차량 메모·복귀 유지',
      'id="bMorning" data-act="morningsheet" aria-label="3329 기상 알람">⏰ 알람</button>' in bar
      and 'id="bMarket" data-act="marketsheet" aria-label="증시 현황">📉 증시</button>' in bar
      and '차량 메모' in bar, bar[-320:])

# ── 3. ⏰ 알람 버튼 → 시트 ──────────────────────────────────────────────────
w.set("window.__opened = []; openSheet = function (id) { window.__opened.push(id); };")
w.set("M.byId = {}; M.loaded = true; window.__TODAY = '2026-12-18'; window.__NOWMIN = 1110; morningSync();")
w.set("onAction('morningsheet');")
check('⏰ 알람 버튼 → #morningSheet 열림', w.val('window.__opened') == ['morningSheet'], w.val('window.__opened'))
check('알람 시트 내용 — 다음 알람(요일별 알람) · 알람음 · 10초 테스트 버튼',
      w.val("byId('ms_st').textContent") not in ('', '—')
      and '요일별 알람' in w.val("byId('ms_st').textContent")
      and w.val("byId('ms_next').hidden") is True
      and w.val("byId('ms_snd_sel').value") == '0' and
      'id="ms_test"' in SRC and '10초 뒤 테스트' in SRC,
      (w.val("byId('ms_st').textContent"), w.val("byId('ms_next').textContent")))
w.login('관리자')
w.set("window.__opened = []; onAction('morningsheet'); onAction('marketsheet');")
check('다른 직책 — 알람·증시 시트 열기 무시', w.val('window.__opened') == [], w.val('window.__opened'))

# ── 4. 📉 증시 시트 — 응답 그리기 ────────────────────────────────────────────
w.login('대리')
w.set("window.__opened = []; SCRIPT_URL = 'https://script.example/exec';")
w.set("""
window.__murl = '';
xhrText = function (url, cb, ms) {
  window.__murl = url;
  cb(JSON.stringify({ ok: true, at: 1766000000000, atIso: '2026-12-18T19:40:00+09:00', cached: false, ttlMs: 90000,
    indices: [
      { key: 'ks', name: '코스피', sym: '^KS11', ok: true, price: 5150.48, prevClose: 5153.66, pct: -0.06, level: 0, sessionDay: '2026-12-18', err: '' },
      { key: 'kq', name: '코스닥', sym: '^KQ11', ok: true, price: 746.92, prevClose: 743.46, pct: 0.47, level: 0, sessionDay: '2026-12-18', err: '' },
      { key: 'sp', name: 'S&P500', sym: '^GSPC', ok: true, price: 6944, prevClose: 7000, pct: -0.8, level: 0, sessionDay: '2026-12-17', err: '' },
      { key: 'nd', name: '나스닥', sym: '^IXIC', ok: true, price: 23472, prevClose: 24000, pct: -2.2, level: 2, sessionDay: '2026-12-17', err: '' }
    ] }), null);
};
MKT.busy = false; MKT.ok = false; MKT.data = null;
marketSheetOpen();
""")
mi = w.html("byId('mk_list').innerHTML")
check('marketSheetOpen → #marketSheet 열림', w.val('window.__opened') == ['marketSheet'], w.val('window.__opened'))
check('요청 URL — SCRIPT_URL?action=market&auth=…&ver=…', 'action=market' in w.val('window.__murl')
      and 'auth=' in w.val('window.__murl') and 'ver=' in w.val('window.__murl'), w.val('window.__murl'))
check('4개 지수 카드 — 이름·현재 지수·등락률 표시',
      all(k in mi for k in ['코스피', '코스닥', 'S&amp;P500', '나스닥']), mi[:200])
check('코스피 5,150.48 · -0.06% / 코스닥 746.92 · +0.47%',
      '5,150.48' in mi and '-0.06%' in mi and '746.92' in mi and '+0.47%' in mi, mi)
check('하락 카드 down · 상승 카드 up (한국식 빨강/파랑 클래스)', 'mkrow down' in mi and 'mkrow up' in mi, mi[:200])
check('-2% 이하 나스닥 카드에 "-2% 기준 도달" 표시', '-2% 기준 도달' in mi, mi)
check('최근 조회 시각 표시 — 12-18 19:40', '최근 조회 12-18 19:40' in w.val("byId('mk_meta').textContent"),
      w.val("byId('mk_meta').textContent"))
check('알림 기준 문구가 화면에 있다(-1% / -2% / -3%)', '-1% / -2% / -3%' in SRC)

# 새로고침 → fresh=1
w.set("window.__murl = ''; xhrText = function (url, cb, ms) { window.__murl = url; cb('', new Error('network')); }; MKT.busy = false; MKT.ok = false; marketLoad(true);")
check('새로고침은 fresh=1 을 붙여 부른다', 'action=market' in w.val('window.__murl') and 'fresh=1' in w.val('window.__murl'), w.val('window.__murl'))
check('네트워크 실패 — 오류 안내(지수 카드 없이)', '연결을 확인해 주세요' in w.html("byId('mk_list').innerHTML"), w.html("byId('mk_list').innerHTML")[:200])

# forbidden · 직접 호출 차단
w.set("xhrText = function (url, cb) { cb(JSON.stringify({ ok: false, error: 'forbidden' }), null); }; MKT.busy = false; MKT.ok = false; marketLoad(false);")
check('forbidden — "대리 직책만 볼 수 있습니다" 안내', '대리 직책만' in w.html("byId('mk_list').innerHTML"), w.html("byId('mk_list').innerHTML")[:200])
w.login('김주임')
w.set("window.__murl = 'X'; MKT.busy = false; marketLoad(false);")
check('다른 직책 — marketLoad 자체가 요청하지 않는다', w.val('window.__murl') == 'X', w.val('window.__murl'))

print('\n결과: %d 통과 / %d 실패' % (W.OKS[0], len(W.FAILS)))
sys.exit(1 if W.FAILS else 0)
