#!/usr/bin/env python3
"""뒤로 가기로 열린 시트 닫기 시험 (2026-12-18 지시)

    python3 tools/test_back_sheet.py

시트를 열면 history.pushState 로 한 칸 쌓고, 폰 뒤로 가기(popstate)가 오면 맨 위 시트 하나만
닫고 앱 화면은 그대로 둔다. 직접 닫으면(닫기·저장·배경 탭·Esc) 쌓은 칸만큼 history.go(-N) 로
되돌려 다음 진짜 뒤로 가기가 꼬이지 않게 한다. 중첩 시트·다른 탭·pushState 불가 환경도 본다.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                   # noqa: E402

check = W.check
ROOT = os.path.dirname(HERE)

MOCK = r"""
window.__pops = [];
window.addEventListener = function (t, fn) { if (t === 'popstate') window.__pops.push(fn); };
window.history = (function () {
  var h = { stack: [{ state: null }], idx: 0, pushers: 0, goes: [], to: null };
  h.pushState = function (st) {
    h.stack.length = h.idx + 1;
    h.stack.push({ state: st });
    h.idx = h.stack.length - 1;
    h.pushers++;
  };
  h.replaceState = function (st) { h.stack[h.idx] = { state: st }; };
  h.go = function (d) {
    h.goes.push(d);
    var to = h.idx + d;
    if (to >= 0 && to < h.stack.length) h.to = to;
  };
  h.back = function () { h.go(-1); };
  return h;
})();
window.__fire = function () {
  var h = window.history, ev = { state: h.stack[h.idx] ? h.stack[h.idx].state : null }, i;
  for (i = 0; i < window.__pops.length; i++) window.__pops[i](ev);
};
/* 진짜 뒤로 가기 — 히스토리 한 칸 뒤로 가며 popstate 를 쏜다 */
window.__back = function () {
  var h = window.history;
  if (h.idx <= 0) return false;
  h.idx--;
  window.__fire();
  return true;
};
/* 직접 닫은 뒤 브라우저가 history.go(-N) 를 마치고 popstate 를 쏘는 것 */
window.__flushGo = function () {
  var h = window.history;
  if (h.to == null) return false;
  h.idx = h.to; h.to = null;
  window.__fire();
  return true;
};
sheetHistBind_();
"""


def mk():
    w = W.Web('index.html')
    w.login('관리자')
    w.set(MOCK)
    return w


def st(w, js):
    """JS 식을 실행하고 JSON 값을 돌려받는다."""
    return w.val('(function(){ %s })()' % js)


def main():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    src = '\n'.join(W.scripts_of(os.path.join(ROOT, 'index.html')))

    # ── 1. 정적 검사 ──────────────────────────────────────────────────────
    sheet_ids = st(mk(), 'return SHEET_IDS.slice();')
    html_ids = re.findall(r'<section class="sheet" id="([A-Za-z0-9_]+)"', html)
    check('HTML 의 시트 섹션 = SHEET_IDS (17개)', sorted(html_ids) == sorted(sheet_ids) and len(sheet_ids) == 17,
          [len(html_ids), html_ids])
    op = src[src.find('function openSheet(id)'):src.find('function openSheet(id)') + 250]
    check('openSheet 가 히스토리 칸을 쌓는다(sheetHistPush_)', 'sheetHistPush_(id)' in op, op[:160])
    cl = src[src.find('function closeSheets()'):src.find('function closeSheets()') + 320]
    check('closeSheets 가 쌓은 칸을 되돌린다(sheetHistBack_)', 'sheetHistBack_(n)' in cl and 'SHEET_HIST.stack.length' in cl, cl[:200])
    bd = src[src.find('function bindEvents()'):src.find('function bindEvents()') + 12000]
    check('bindEvents 가 popstate 연결(sheetHistBind_)', 'sheetHistBind_();' in bd)
    check('popstate 핸들러는 sheetHistPop_', 'addEventListener(\'popstate\', sheetHistPop_' in src)
    check('sheetHistPop_ 가 맨 위 시트 하나만 닫는다', '.pop();' in src[src.find('function sheetHistPop_'):src.find('function sheetHistPop_') + 400])

    # ── 2. 기본 — 시트 열기 → 뒤로 가기 한 번이면 시트만 닫힌다 ─────────────
    w = mk()
    r = st(w, """
      S.tab = 'bus';
      openSheet('dSheet');
      var h = window.history;
      return { stack: SHEET_HIST.stack.slice(), idx: h.idx, len: h.stack.length, pushers: h.pushers,
               state: h.stack[h.idx].state, hidden: byId('dSheet').hidden, veil: byId('veil').hidden,
               veilCls: byId('veil').className, so: SHEET_OPEN, overflow: document.body.style.overflow,
               tab: S.tab, pops: window.__pops.length };
    """)
    check('시트를 열면 pushState 1회', r['pushers'] == 1 and r['len'] == 2 and r['idx'] == 1, r)
    check('히스토리 상태에 hnSheet 토큰과 id 를 남긴다', isinstance(r['state'], dict) and r['state'].get('hnSheet') == 1 and r['state'].get('id') == 'dSheet', r['state'])
    check('시트·배경이 보이고 스크롤을 잠근다', r['hidden'] is False and r['veil'] is False and 'on' in r['veilCls'] and r['so'] is True and r['overflow'] == 'hidden', r)
    check('popstate 핸들러 1개 연결', r['pops'] == 1, r['pops'])

    r2 = st(w, """
      var moved = window.__back();
      var h = window.history;
      return { moved: moved, stack: SHEET_HIST.stack.slice(), idx: h.idx, hidden: byId('dSheet').hidden,
               veil: byId('veil').hidden, veilCls: byId('veil').className, so: SHEET_OPEN,
               overflow: document.body.style.overflow, tab: S.tab, skip: SHEET_HIST.skip };
    """)
    check('뒤로 가기 — 시트가 닫힌다', r2['moved'] is True and r2['hidden'] is True and r2['stack'] == [], r2)
    check('뒤로 가기 — 배경·스크롤 잠금도 풀리고 SHEET_OPEN=false', r2['veil'] is True and r2['so'] is False and r2['overflow'] == '', r2)
    check('뒤로 가기 — 앱 화면(배차 탭)은 그대로', r2['tab'] == 'bus' and r2['idx'] == 0 and r2['skip'] == 0, r2)

    # ── 3. 모든 시트(15개) 각각: 열기 → push, 뒤로 → 그 시트만 닫힘 ─────────
    w = mk()
    bad = []
    for sid in sheet_ids:
        a = st(w, "openSheet('%s'); var h = window.history; return {stack: SHEET_HIST.stack.slice(), pushers: h.pushers, hidden: byId('%s').hidden};" % (sid, sid))
        b = st(w, "var mv = window.__back(); return {moved: mv, stack: SHEET_HIST.stack.slice(), hidden: byId('%s').hidden, veil: byId('veil').hidden, so: SHEET_OPEN};" % sid)
        if not (a['stack'] == [sid] and a['hidden'] is False and b['moved'] and b['stack'] == [] and b['hidden'] is True and b['veil'] is True and b['so'] is False):
            bad.append((sid, a, b))
    check('모든 시트(15개) — 열면 칸 1개, 뒤로 가기면 그 시트만 닫힘', not bad, bad[:2])
    check('모든 시트 — 15개를 열고 닫은 뒤 기준 상태(idx 0 · state null)로 돌아온다',
          st(w, 'return window.history.idx;') == 0 and st(w, 'return window.history.stack[0].state;') is None)

    # ── 4. 중첩 시트 — 뒤로 가기는 맨 위 하나만, 한 번 더 누르면 아래 것도 ──
    w = mk()
    r = st(w, """
      openSheet('dSheet');
      openSheet('eSheet');
      var h = window.history;
      return { stack: SHEET_HIST.stack.slice(), idx: h.idx, len: h.stack.length, d: byId('dSheet').hidden, e: byId('eSheet').hidden, so: SHEET_OPEN };
    """)
    check('중첩 — 시트 둘이면 히스토리 칸 2개', r['stack'] == ['dSheet', 'eSheet'] and r['idx'] == 2 and r['len'] == 3, r)
    check('중첩 — 둘 다 보인다', r['d'] is False and r['e'] is False and r['so'] is True, r)
    r2 = st(w, """
      window.__back();
      var h = window.history;
      return { stack: SHEET_HIST.stack.slice(), idx: h.idx, d: byId('dSheet').hidden, e: byId('eSheet').hidden,
               veil: byId('veil').hidden, veilCls: byId('veil').className, so: SHEET_OPEN, overflow: document.body.style.overflow };
    """)
    check('중첩 — 뒤로 가기 한 번은 맨 위(eSheet)만 닫는다', r2['e'] is True and r2['d'] is False and r2['stack'] == ['dSheet'], r2)
    check('중첩 — 아래 시트가 남아 있으면 배경·잠금·SHEET_OPEN 유지', r2['veil'] is False and 'on' in r2['veilCls'] and r2['so'] is True and r2['overflow'] == 'hidden', r2)
    r3 = st(w, """
      window.__back();
      var h = window.history;
      return { stack: SHEET_HIST.stack.slice(), idx: h.idx, d: byId('dSheet').hidden, veil: byId('veil').hidden, so: SHEET_OPEN, overflow: document.body.style.overflow };
    """)
    check('중첩 — 뒤로 가기를 한 번 더 누르면 아래 시트도 닫히고 원래 화면', r3['d'] is True and r3['veil'] is True and r3['so'] is False and r3['stack'] == [] and r3['idx'] == 0 and r3['overflow'] == '', r3)

    # 3단 중첩 (설정 → 계정 관리 → 비밀번호 확인)
    w = mk()
    r = st(w, """
      openSheet('setSheet'); openSheet('acctSheet'); openSheet('pwCheckSheet');
      var out = [], h = window.history;
      out.push([SHEET_HIST.stack.length, h.idx]);
      window.__back(); out.push([byId('pwCheckSheet').hidden, byId('acctSheet').hidden, byId('setSheet').hidden, SHEET_HIST.stack.slice()]);
      window.__back(); out.push([byId('acctSheet').hidden, byId('setSheet').hidden, SHEET_HIST.stack.slice()]);
      window.__back(); out.push([byId('setSheet').hidden, SHEET_OPEN, SHEET_HIST.stack.length, h.idx]);
      return out;
    """)
    check('3단 중첩 — 열면 칸 3개', r[0] == [3, 3], r[0])
    check('3단 중첩 — 뒤로 가기 1: pwCheckSheet 만', r[1] == [True, False, False, ['setSheet', 'acctSheet']], r[1])
    check('3단 중첩 — 뒤로 가기 2: acctSheet 만', r[2] == [True, False, ['setSheet']], r[2])
    check('3단 중첩 — 뒤로 가기 3: setSheet 닫고 기준 상태', r[3] == [True, False, 0, 0], r[3])

    # ── 5. 같은 시트를 두 번 열어도 칸을 또 쌓지 않는다 ─────────────────────
    w = mk()
    r = st(w, """
      openSheet('dSheet'); openSheet('dSheet');
      var p = window.history.pushers, n = SHEET_HIST.stack.length;
      window.__back();
      return { pushers: p, stackLen: n, hidden: byId('dSheet').hidden, after: SHEET_HIST.stack.length };
    """)
    check('이미 열린 시트를 다시 openSheet 해도 pushState·칸은 1개', r['pushers'] == 1 and r['stackLen'] == 1, r)
    check('그 상태에서 뒤로 가기 한 번이면 닫힌다', r['hidden'] is True and r['after'] == 0, r)

    # ── 6. 직접 닫기 — 쌓은 칸만큼 history.go(-N), 그 popstate 는 건너뛴다 ──
    w = mk()
    r = st(w, """
      openSheet('dSheet');
      closeSheets();
      var h = window.history;
      return { hidden: byId('dSheet').hidden, veil: byId('veil').hidden, so: SHEET_OPEN, stack: SHEET_HIST.stack.slice(),
               goes: h.goes.slice(), skip: SHEET_HIST.skip, idx: h.idx, to: h.to };
    """)
    check('직접 닫기 — 시트·배경 즉시 닫힘', r['hidden'] is True and r['veil'] is True and r['so'] is False and r['stack'] == [], r)
    check('직접 닫기 — history.go(-1) 로 더미 칸을 되돌린다', r['goes'] == [-1] and r['to'] == 0 and r['idx'] == 1, r)
    check('직접 닫기 — 돌아오는 popstate 를 한 번 건너뛸 준비(skip=1)', r['skip'] == 1, r)
    r2 = st(w, """
      var f = window.__flushGo();
      var h = window.history;
      return { fired: f, skip: SHEET_HIST.skip, idx: h.idx, stack: SHEET_HIST.stack.slice(), so: SHEET_OPEN, d: byId('dSheet').hidden };
    """)
    check('직접 닫은 뒤 popstate — 건너뛰고 기준 상태(idx 0)', r2['fired'] is True and r2['skip'] == 0 and r2['idx'] == 0 and r2['stack'] == [] and r2['so'] is False and r2['d'] is True, r2)
    # 그 다음에 새 시트를 열고 뒤로 가기 → 정상 동작
    r3 = st(w, """
      openSheet('eSheet');
      var h = window.history;
      var a = { idx: h.idx, stack: SHEET_HIST.stack.slice() };
      window.__back();
      return { a: a, d: byId('eSheet').hidden, idx: h.idx, stack: SHEET_HIST.stack.slice() };
    """)
    check('직접 닫기 뒤에도 다음 시트 열기→뒤로 가기가 정상', r3['a']['idx'] == 1 and r3['a']['stack'] == ['eSheet'] and r3['d'] is True and r3['idx'] == 0 and r3['stack'] == [], r3)
    check('열기·닫기를 반복해도 기준 위치(idx 0)에 쌓인 칸은 없다',
          st(w, 'return window.history.idx;') == 0 and st(w, 'return window.history.stack[0].state;') is None)

    # 중첩 상태에서 직접 닫기 → 두 칸 모두 되돌린다
    w = mk()
    r = st(w, """
      openSheet('dSheet'); openSheet('eSheet');
      closeSheets();
      var h = window.history;
      h.to = h.to;
      return { d: byId('dSheet').hidden, e: byId('eSheet').hidden, goes: h.goes.slice(), to: h.to, skip: SHEET_HIST.skip, stack: SHEET_HIST.stack.slice() };
    """)
    check('중첩 직접 닫기 — 둘 다 닫고 history.go(-2)', r['d'] is True and r['e'] is True and r['goes'] == [-2] and r['to'] == 0 and r['skip'] == 1 and r['stack'] == [], r)
    r2 = st(w, "window.__flushGo(); return {skip: SHEET_HIST.skip, idx: window.history.idx};")
    check('중첩 직접 닫기 — popstate 한 번 건너뛰고 기준 상태', r2 == {'skip': 0, 'idx': 0}, r2)

    # ── 7. 시트가 없을 때 뒤로 가기 — 아무 일도 하지 않는다(원래대로 앱 이탈) ──
    w = mk()
    r = st(w, """
      S.tab = 'cal';
      var h = window.history;
      var before = { len: h.stack.length, idx: h.idx, tab: S.tab, so: SHEET_OPEN, skip: SHEET_HIST.skip };
      window.__fire();   /* 시트 없는 상태의 popstate */
      return { before: before, after: { len: h.stack.length, idx: h.idx, tab: S.tab, so: SHEET_OPEN, skip: SHEET_HIST.skip } };
    """)
    check('시트 없이 다른 탭(달력) — popstate 가 와도 부작용 없음', r['before'] == r['after'] and r['after']['tab'] == 'cal' and r['after']['so'] is False, r)

    # 시트가 없을 때 closeSheets() 는 히스토리를 건드리지 않는다
    r = st(w, "closeSheets(); return {goes: window.history.goes.slice(), skip: SHEET_HIST.skip};")
    check('시트가 없을 때 closeSheets() — history.go 를 부르지 않는다', r['goes'] == [] and r['skip'] == 0, r)

    # ── 8. 뒤로 가기로 닫은 뒤 다시 열기 — 새 토큰으로 다시 쌓는다 ──────────
    w = mk()
    r = st(w, """
      openSheet('dSheet'); window.__back();
      openSheet('dSheet');
      var h = window.history;
      return { stack: SHEET_HIST.stack.slice(), idx: h.idx, state: h.stack[h.idx].state, hidden: byId('dSheet').hidden };
    """)
    check('뒤로 닫은 뒤 다시 열기 — 칸 1개를 새 토큰으로 다시 쌓는다', r['stack'] == ['dSheet'] and r['idx'] == 1 and isinstance(r['state'], dict) and r['state'].get('hnSheet') == 2 and r['hidden'] is False, r)

    # ── 9. pushState 가 없는/던지는 환경에서도 앱이 멈추지 않는다 ──────────
    w = W.Web('index.html')
    w.login('관리자')
    w.set("""
      window.__pops = [];
      window.addEventListener = function (t, fn) { if (t === 'popstate') window.__pops.push(fn); };
      window.history = { pushState: function () { throw new Error('no history'); }, go: function () { throw new Error('no go'); } };
      sheetHistBind_();
    """)
    r = st(w, """
      var ok = true;
      try { openSheet('dSheet'); window.__pops[0]({ state: null }); closeSheets(); } catch (e) { ok = false; }
      return { ok: ok, stack: SHEET_HIST.stack.slice(), hidden: byId('dSheet').hidden, so: SHEET_OPEN, skip: SHEET_HIST.skip };
    """)
    check('pushState·go 가 오류를 내도 시트 열기·닫기·popstate 가 멈추지 않는다', r == {'ok': True, 'stack': [], 'hidden': True, 'so': False, 'skip': 0}, r)

    w = W.Web('index.html')
    w.login('관리자')
    w.set("window.history = undefined; sheetHistBind_();")
    r = st(w, "openSheet('dSheet'); var a = byId('dSheet').hidden; closeSheets(); return {a: a, b: byId('dSheet').hidden, stack: SHEET_HIST.stack.length};")
    check('history 객체가 없어도(구형 웹뷰) 시트는 그대로 열고 닫힌다', r == {'a': False, 'b': True, 'stack': 0}, r)

    # ── 10. 버전·파일 ─────────────────────────────────────────────────────
    import json
    w = mk()
    swjs = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    bjson = json.load(open(os.path.join(ROOT, 'build.json'), encoding='utf-8'))
    check('sw v107 · HN_SW · build.json 이 같다',
          st(w, 'return HN_SW;') == 'hn-puls-shell-v107' and "var CACHE = 'hn-puls-shell-v107';" in swjs
          and bjson.get('sw') == 'hn-puls-shell-v107' and bjson.get('build') == st(w, 'return HN_BUILD;'), bjson)

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
