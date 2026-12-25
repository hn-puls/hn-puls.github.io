#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""차량 대체 표기 자동 인식 시험 (2026-12-25) — 시간 칸 단독 4자리 차량번호(5330 등)

  chris 님 지시: 차량 블록(3329·5988·3439 등)의 **시간 칸에 단독 4자리 차량번호**(5330 등 대체 차량)가
  적혀 있으면, 그 줄부터 그 블록의 배차는 대체 차량 것으로 보고 원래 차량은 그날 쉬는 날(휴무·대체)로 처리한다.
  · 12/23 — 3439 칸 K6 에 `5330`, 그 아래(09:10) 배차 → 5330 이어받는다.
  · 12/24 — 3439 칸 L21 에 `5330`, 아래(14:20 두 줄) → 5330 / 위(08:25·13:00)는 3439 그대로.
  · 12/28 — 3329 칸 D8 에 `5330`, 아래(10:30) → 5330.
  · TV 관제: 쉬는 차량 칸을 대체 차량 칸(5330·위주임)으로 바꿔 **정확히 3칸** — 4번째 칸을 만들지 않는다.
  · 머리글 자체가 5330 인 날(12/18 모양)은 예전 그대로 깨지지 않는다.
  · 웹: 대체 배지(「3329 휴무 · 5330 대체」) · 파싱 결과.
  · Apps Script: statSnapFromGrid · pushEntriesFromGrid_ · longTailTripsOf_ · findVehColumn · applyDispatch(add/edit).

    python3 tools/test_veh_replace_5330.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

check = W.check


def grid_of(nrows, ncols=20):
    return [['' for _ in range(ncols)] for _ in range(nrows)]


def put(g, ref, val):
    m = re.match(r'^([A-Z]+)(\d+)$', ref)
    col = 0
    for ch in m.group(1):
        col = col * 26 + (ord(ch) - 64)
    g[int(m.group(2)) - 1][col - 1] = val


def put_row(g, row, col0, vals):
    for k, v in enumerate(vals):
        g[row - 1][col0 + k] = v


# ── 12/23 모양 — 3439 칸 시간 열 K6 에 5330 (그 아래 09:10 한 줄) ───────────────
def grid_1223():
    g = grid_of(30)
    put(g, 'B3', '3 3 2 9'); put(g, 'F3', '5 9 8 8'); put(g, 'J3', '3 4 3 9'); put(g, 'O3', '12월 23일 (수)')
    put_row(g, 4, 1, ['가나다', '09:00', '지회 - 광주조대병원'])
    put_row(g, 4, 5, ['라마바', '08:10', '구교 공간 - 영암 은광'])
    put(g, 'K6', '5330')                                     # 3439 블록 시간 칸 — 대체 표기
    put_row(g, 8, 9, ['사아자', '09:10', '주공 2차 - 우리 병원'])
    put(g, 'O4', '(매일) 차차차 오후 13:05 복지관 - 집')
    return g


# ── 12/24 모양 — 3439 칸 L21 에 5330 (위 08:25·13:00, 아래 14:20 두 줄) ─────────
def grid_1224():
    g = grid_of(30)
    put(g, 'C3', '3 3 2 9'); put(g, 'G3', '5 9 8 8'); put(g, 'K3', '3 4 3 9'); put(g, 'P3', '12월 24일 (목)')
    put_row(g, 4, 2, ['가나다', '08:30', '한자리 - 지회'])
    put_row(g, 4, 6, ['나다라', '08:10', '구교 공간 - 영암 은광'])
    put_row(g, 4, 10, ['라마바', '08:25', '현산 덕흥 - 지회'])     # 표기 위 — 3439
    put_row(g, 17, 10, ['사아자', '13:00', '해남 - 광주조대병원'])  # 표기 위 — 3439 (장거리)
    put(g, 'L21', '5330')                                     # 3439 블록 시간 칸 — 대체 표기
    put_row(g, 23, 10, ['차카타', '14:20', '지회 - 화산'])         # 표기 아래 — 5330
    put_row(g, 25, 10, ['파하가', '14:20', '지회 - 현산 덕흥'])     # 표기 아래 — 5330
    return g


# ── 12/28 모양 — 3329 칸 D8 에 5330 (그 아래 10:30 한 줄) ────────────────────
def grid_1228():
    g = grid_of(30)
    put(g, 'C3', '3 3 2 9'); put(g, 'G3', '5 9 8 8'); put(g, 'K3', '3 4 3 9'); put(g, 'P3', '12월 28일 (월)')
    put(g, 'D8', '5330')                                     # 3329 블록 시간 칸 — 대체 표기
    put_row(g, 4, 6, ['카타파', '09:10', '해남 - 완도농공단지'])
    put_row(g, 4, 10, ['하가나', '09:10', '주공 2차 - 우리 병원'])
    put_row(g, 10, 2, ['아자차', '10:30', '종합 병원 - 해리 주공'])
    return g


# ── 12/18 모양 — 머리글 자체가 5330 (예전 그대로) ────────────────────────────
def grid_1218():
    g = grid_of(20)
    put(g, 'B3', '5 3 3 0'); put(g, 'F3', '5 9 8 8'); put(g, 'J3', '3 4 3 9'); put(g, 'O3', '12월 18일 (금)')
    put_row(g, 8, 1, ['가나다', '08:10', '구교 공간 - 영암 은광'])
    put_row(g, 4, 5, ['라마바', '09:05', '구교 주공 - 우리 병원'])
    put_row(g, 4, 9, ['사아자', '09:05', '해남 평동 - 복지관'])
    return g


def runs_of(p, no):
    for v in p['vehicles']:
        if v['no'] == no:
            return v
    return None


def main():
    # ══ 1. 파서 — 웹(index.html)·TV(tv.html) 같은 결과 ═══════════════════════════
    for html, label in (('index.html', '웹'), ('tv.html', 'TV')):
        w = W.Web(html)

        # 12/23 — K6 5330 → 3439 는 쉬고(0건) 5330 이 09:10 을 이어받는다
        w.set('var __G = %s;' % json.dumps(grid_1223(), ensure_ascii=False))
        p = w.val('parseDispatch(__G)')
        check('%s 12/23 replaced = {3439: 5330}' % label, p.get('replaced') == {'3439': '5330'}, p.get('replaced'))
        v3439 = runs_of(p, '3439'); v5330 = runs_of(p, '5330')
        check('%s 12/23 원래 차량 3439 는 0건·by 5330' % label,
              v3439 is not None and len(v3439['runs']) == 0 and v3439.get('by') == '5330' and v3439['memos'] == [], v3439)
        check('%s 12/23 5330 이 09:10 사아자를 이어받는다(orig 3439)' % label,
              v5330 is not None and v5330.get('orig') == '3439'
              and [(r['time'], r['name']) for r in v5330['runs']] == [('09:10', '사아자')], v5330)
        check('%s 12/23 표기 줄(5330)은 배차·메모로 읽지 않는다' % label,
              all('5330' not in str(m) for m in (v3439['memos'] + v5330['memos'])), v3439['memos'])
        check('%s 12/23 다른 차량은 그대로(3329 1 · 5988 1)' % label,
              len(runs_of(p, '3329')['runs']) == 1 and len(runs_of(p, '5988')['runs']) == 1)

        # 12/24 — L21 5330: 위(08:25·13:00)는 3439, 아래(14:20 두 줄)는 5330
        w.set('var __G = %s;' % json.dumps(grid_1224(), ensure_ascii=False))
        p = w.val('parseDispatch(__G)')
        check('%s 12/24 replaced = {3439: 5330}' % label, p.get('replaced') == {'3439': '5330'}, p.get('replaced'))
        v3439 = runs_of(p, '3439'); v5330 = runs_of(p, '5330')
        check('%s 12/24 표기 위 두 줄은 3439 그대로' % label,
              [(r['time'], r['name']) for r in v3439['runs']] == [('08:25', '라마바'), ('13:00', '사아자')], v3439['runs'])
        check('%s 12/24 표기 아래 두 줄은 5330(orig 3439)' % label,
              v5330.get('orig') == '3439'
              and [(r['time'], r['name']) for r in v5330['runs']] == [('14:20', '차카타'), ('14:20', '파하가')], v5330['runs'])
        check('%s 12/24 3439.by = 5330' % label, v3439.get('by') == '5330')

        # 12/28 — D8 5330 → 3329 는 쉬고(0건) 5330 이 10:30 을 이어받는다
        w.set('var __G = %s;' % json.dumps(grid_1228(), ensure_ascii=False))
        p = w.val('parseDispatch(__G)')
        check('%s 12/28 replaced = {3329: 5330}' % label, p.get('replaced') == {'3329': '5330'}, p.get('replaced'))
        v3329 = runs_of(p, '3329'); v5330 = runs_of(p, '5330')
        check('%s 12/28 3329 는 0건·by 5330 · 5330 이 10:30 아자차(orig 3329)' % label,
              len(v3329['runs']) == 0 and v3329.get('by') == '5330' and v5330.get('orig') == '3329'
              and [(r['time'], r['name']) for r in v5330['runs']] == [('10:30', '아자차')],
              (v3329, v5330))

        # 숫자 칸(5330.0)으로 와도 인식
        gnum = grid_1228(); gnum[7][3] = '5330.0'
        w.set('var __G = %s;' % json.dumps(gnum, ensure_ascii=False))
        p = w.val('parseDispatch(__G)')
        check('%s 12/28 "5330.0" 표기도 인식' % label, p.get('replaced') == {'3329': '5330'}, p.get('replaced'))

        # 머리글 자체가 5330 인 날(12/18) — 예전 그대로
        w.set('var __G = %s;' % json.dumps(grid_1218(), ensure_ascii=False))
        p = w.val('parseDispatch(__G)')
        check('%s 12/18(머리글 5330) — replaced 없음' % label, p.get('replaced') == {}, p.get('replaced'))
        check('%s 12/18 — 5330·5988·3439 3대 그대로 (orig 없음)' % label,
              sorted(v['no'] for v in p['vehicles']) == ['3439', '5330', '5988']
              and runs_of(p, '5330')['runs'][0]['name'] == '가나다' and not runs_of(p, '5330').get('orig'),
              p['vehicles'])

    # ══ 2. TV 관제 — 쉬는 차량 칸을 5330 으로 바꿔 정확히 3칸 ═════════════════════
    tv = W.Web('tv.html')
    tv.set('T.vehs = [{no:"3329", driver:"박대리", color:1}, {no:"5988", driver:"김팀장", color:2}, '
           '{no:"3439", driver:"김주임", color:3}, {no:"5330", driver:"", color:1}];')
    tv.set('T.cal = {}; T.notes = {};')

    def tv_render(iso, g):
        tv.set('T.today = %s; T.gridISO = %s; T.wantISO = %s; T.grid = %s; T.auth = "x"; T.lock = 0;'
               % (json.dumps(iso), json.dumps(iso), json.dumps(iso), json.dumps(g, ensure_ascii=False)))
        tv.set('drawSummary(); drawCols();')
        cls = tv.raw("document.getElementById('cols').className")
        html = tv.raw("document.getElementById('cols').innerHTML")
        sumhtml = tv.raw("document.getElementById('sum').innerHTML")
        plates = re.findall(r'class="plate"><span class="dot v\d+"></span>(\d{4})</span>', html)
        return cls, html, sumhtml, plates

    # 12/23 — [3329, 5988, 5330] 3칸 (3439 칸이 5330 으로 대체)
    cls, html, sumhtml, plates = tv_render('2026-12-23', grid_1223())
    check('TV 12/23 — 정확히 3칸(n4+res · vcol 3 · rescol 1)', cls == 'cols n4 res' and html.count('class="vcol"') == 3
          and html.count('class="rescol"') == 1, (cls, html.count('class="vcol"')))
    check('TV 12/23 — 차량 칸 순서 3329·5988·5330', plates == ['3329', '5988', '5330'], plates)
    check('TV 12/23 — 5330 칸에 위주임 · 「3439 대체」 배지', '위주임' in html and '>3439 대체<' in html)
    check('TV 12/23 — 3439 칸은 없다', '>3439<' not in html)
    check('TV 12/23 — 5330 이 09:10 사아자를 이어받는다',
          [(r['time'], r['name']) for r in tv.val('dayRuns().byVeh["5330"]')] == [('09:10', '사아자')]
          and tv.val('dayRuns().byVeh["3439"].length') == 0)
    check('TV 12/23 — 요약 배지도 5330(3439 없음)', '5330 <b>1</b>' in sumhtml and '3439' not in sumhtml, sumhtml)

    # 12/24 — [3329, 5988, 5330] 3칸, 5330 칸에 표기 위 배차까지 모아 보여 준다(숨김 0)
    cls, html, sumhtml, plates = tv_render('2026-12-24', grid_1224())
    check('TV 12/24 — 정확히 3칸', cls == 'cols n4 res' and html.count('class="vcol"') == 3, (cls, html.count('class="vcol"')))
    check('TV 12/24 — 차량 칸 순서 3329·5988·5330', plates == ['3329', '5988', '5330'], plates)
    check('TV 12/24 — 5330 칸에 위주임 · 「3439 대체」 배지', '위주임' in html and '>3439 대체<' in html)
    check('TV 12/24 — 3439 칸은 없다', '>3439<' not in html)
    check('TV 12/24 — 5330 칸이 4줄 모두(08:25·13:00·14:20·14:20) 보여 준다',
          [(r['time'], r['name']) for r in tv.val('dayRuns().byVeh["5330"]')]
          == [('08:25', '라마바'), ('13:00', '사아자'), ('14:20', '차카타'), ('14:20', '파하가')]
          and tv.val('dayRuns().byVeh["3439"].length') == 0,
          tv.val('dayRuns().byVeh["5330"]'))
    check('TV 12/24 — 화면에 13:00 사아자·14:20 차카타가 모두 있다', '사아자' in html and '차카타' in html)
    check('TV 12/24 — 요약 배지 5330 4건', '5330 <b>4</b>' in sumhtml and '3439' not in sumhtml, sumhtml)

    # 12/28 — [5330, 5988, 3439] 3칸 (3329 칸 자리를 5330 이 대신)
    cls, html, sumhtml, plates = tv_render('2026-12-28', grid_1228())
    check('TV 12/28 — 정확히 3칸', cls == 'cols n4 res' and html.count('class="vcol"') == 3, (cls, html.count('class="vcol"')))
    check('TV 12/28 — 차량 칸 순서 5330·5988·3439 (3329 자리 대체)', plates == ['5330', '5988', '3439'], plates)
    check('TV 12/28 — 5330 칸에 위주임 · 「3329 대체」 배지', '위주임' in html and '>3329 대체<' in html)
    check('TV 12/28 — 3329 칸은 없다', '>3329<' not in html)
    check('TV 12/28 — 5330 이 10:30 아자차를 이어받는다',
          [(r['time'], r['name']) for r in tv.val('dayRuns().byVeh["5330"]')] == [('10:30', '아자차')]
          and tv.val('dayRuns().byVeh["3329"].length') == 0)
    check('TV 12/28 — 요약 배지 5330 1건', '5330 <b>1</b>' in sumhtml and '3329' not in sumhtml, sumhtml)

    # 12/18 — 머리글 자체가 5330 인 날: 예전처럼 3칸(5988·3439·5330), 대체 배지 없음
    cls, html, sumhtml, plates = tv_render('2026-12-18', grid_1218())
    check('TV 12/18(머리글 5330) — 3칸 유지', cls == 'cols n4 res' and html.count('class="vcol"') == 3, (cls, html.count('class="vcol"')))
    check('TV 12/18 — 5330·5988·3439 · 대체 배지 없음', sorted(plates) == ['3439', '5330', '5988'] and ' 대체<' not in html, plates)

    # 어떤 날이든 칸은 3칸을 넘지 않는다
    for iso, g in (('2026-12-23', grid_1223()), ('2026-12-24', grid_1224()), ('2026-12-28', grid_1228())):
        tv.set('T.grid = %s; T.gridISO = %s;' % (json.dumps(g, ensure_ascii=False), json.dumps(iso)))
        o = tv.val('orderVehs(dayRuns(), T.vehs)')
        check('TV %s — orderVehs 렌더 순서 3대' % iso[5:], len(o) == 3, o)

    # ══ 3. 웹 — replaced 전달 · 대체 배지 · 배차 0건 차량 안내 ═══════════════════
    w = W.Web('index.html')
    w.login('관리자')
    w.set('var __G = %s;' % json.dumps(grid_1228(), ensure_ascii=False))
    r = w.val("""(function(){
      var p = parseDispatch(__G);
      var cal = {year: 2026, month: 12, days: {'28': ['박대리 연차']}, boards: []};
      var m = buildModel({'12/28': {kind: 'dispatch', data: p}, '12월달력': {kind: 'calendar', data: cal}},
                         ['12/28', '12월달력'], '2026-12-25');
      var d = m.days[0];
      M.cals = m.cals; M.days = m.days; M.today = m.today; M.byName = m.byName;
      return { rep: d.replaced, badge: busExtras(d),
        veh: d.vehicles.map(function(v){ return [v.no, v.runs.length, v.orig || '', v.by || '']; }) };
    })()""")
    check('웹 12/28 — 하루 모델에 replaced {3329: 5330}', r['rep'] == {'3329': '5330'}, r['rep'])
    check('웹 12/28 — 대체 배지 「3329 박대리 휴무 · 5330 대체」', '3329 박대리 휴무 · 5330 대체' in r['badge'], r['badge'])
    check('웹 12/28 — 연차 배지도 그대로(3329 박대리 연차)', '3329 박대리 연차' in r['badge'], r['badge'])
    check('웹 12/28 — 3329 0건 · 5330 1건(orig 3329)', ['5330', 1, '3329', ''] in r['veh'] and ['3329', 0, '', '5330'] in r['veh'], r['veh'])

    # 12/24 — 웹은 행 단위 그대로(위 3439 2건 · 아래 5330 2건) + 대체 배지
    w.set('var __G = %s;' % json.dumps(grid_1224(), ensure_ascii=False))
    r = w.val("""(function(){
      var p = parseDispatch(__G);
      var m = buildModel({'12/24': {kind: 'dispatch', data: p}}, ['12/24'], '2026-12-25');
      var d = m.days[0];
      M.cals = m.cals; M.days = m.days; M.today = m.today; M.byName = m.byName;
      return { rep: d.replaced, badge: busExtras(d),
        veh: d.vehicles.map(function(v){ return [v.no, v.runs.length, v.orig || '', v.by || '']; }) };
    })()""")
    check('웹 12/24 — replaced {3439: 5330} · 배지 「3439 김주임 휴무 · 5330 대체」',
          r['rep'] == {'3439': '5330'} and '3439 김주임 휴무 · 5330 대체' in r['badge'], (r['rep'], r['badge']))
    check('웹 12/24 — 3439 2건(위) · 5330 2건(아래, orig 3439)',
          ['3439', 2, '', '5330'] in r['veh'] and ['5330', 2, '3439', ''] in r['veh'], r['veh'])

    # ══ 4. Apps Script — 통계·푸시·장거리·열 찾기·배차 쓰기 ═══════════════════════
    import gstest as G
    G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
    G.GS_TODAY = '2026-12-25'
    G.TAB = '12/28'

    g28 = grid_1228(); g28[19][15] = '12.21-5988 / 12.23 - 3329 / 12.24 - 3439'   # P16 장거리 3건 메모
    extra = (
        "__G.push(JSON.stringify(statSnapFromGrid('12/28', __SHEETS['12/28'].grid)));"
        "__G.push(JSON.stringify(pushEntriesFromGrid_(__SHEETS['12/28'].grid, '12/28')));"
        "__G.push(JSON.stringify(longTailTripsOf_(__SHEETS['12/28'])));"
        "__G.push(JSON.stringify(findVehColumn(__SHEETS['12/28'].grid, '5330')));"
        "__G.push(JSON.stringify(findVehColumn(__SHEETS['12/28'].grid, '3329')));"
    )
    res = G.block(g28, extra=extra)
    snap = json.loads(res['g'][0]); ent = json.loads(res['g'][1])
    longt = json.loads(res['g'][2]); loc_sub = json.loads(res['g'][3]); loc_orig = json.loads(res['g'][4])
    check('Apps Script statSnapFromGrid — 12/28 5330 이 10:30 아자차 · 3329 는 0건',
          snap['v'].get('5330') == [['10:30', '아자차', '종합 병원 - 해리 주공']] and snap['v'].get('3329') == [], snap.get('v'))
    check('Apps Script statSnapFromGrid — 표기 줄은 세지 않는다(n = 시간 있는 배차 3건)', snap['n'] == 3, snap['n'])
    e5330 = [e for e in ent if e['veh'] == '5330']; e3329 = [e for e in ent if e['veh'] == '3329']
    check('Apps Script pushEntriesFromGrid_ — 12/28 5330 줄 아자차 · 3329 줄 없음 · 표기 줄 없음',
          len(e5330) == 1 and e5330[0]['name'] == '아자차' and e5330[0]['time'] == '10:30' and not e3329
          and not any(e['name'] == '5330' for e in ent), ent)
    check('Apps Script longTailTripsOf_ — 12/28 5988 완도 장거리(대체 없는 블록)',
          longt == ['5988'], longt)
    check('Apps Script findVehColumn(5330) — 3329 블록 열 + 표기 행(from 7)',
          loc_sub['row'] == 2 and loc_sub['col'] == 2 and loc_sub['from'] == 7, loc_sub)
    check('Apps Script findVehColumn(3329) — 머리글 그대로(row 2 · col 2 · from 2)',
          loc_orig['row'] == 2 and loc_orig['col'] == 2 and loc_orig['from'] == 2, loc_orig)

    # 배차 추가(5330) — 표기 행(D8) 아래 빈 줄(row 9)에 넣는다. 위(1~7행)에 넣으면 3329 로 읽힌다.
    res = G.block(g28, ops=[G.body('add', '새이름', '16:00', '지회 - 화산', veh='5330', tab='12/28')])
    g = res['grid']
    check('Apps Script applyDispatch(add, 5330) — 표기 행 아래 row 9 에 넣는다(이름 C·시간 D·구간 E)',
          (G.cell(g, 9, 3), G.cell(g, 9, 4), G.cell(g, 9, 5)) == ('새이름', '16:00', '지회 - 화산'),
          (G.cell(g, 9, 3), G.cell(g, 9, 4), G.cell(g, 9, 5)))
    check('Apps Script applyDispatch(add, 5330) — 맨 위(빈 1~7행)에 넣지 않는다',
          not any(G.cell(g, rr, 3) == '새이름' for rr in range(1, 9)))

    # 배차 수정·삭제(5330) — 머리글에 없는 번호여도 3329 블록의 그 줄을 찾는다
    res = G.block(g28, ops=[
        G.body('edit', '아자차', '10:30', '종합 병원 - 해리 주공 2', veh='5330', tab='12/28'),
        G.body('del', '아자차', '10:30', '종합 병원 - 해리 주공 2', veh='5330', tab='12/28'),
    ])
    g = res['grid']
    check('Apps Script applyDispatch(edit·del, 5330) — 3329 블록 10행(이름 C·시간 D·구간 E) 수정·삭제 성공',
          G.cell(g, 10, 3) == '' and G.cell(g, 10, 4) == '' and G.cell(g, 10, 5) == ''
          and G.cell(g, 8, 4) == '5330', (G.cell(g, 10, 3), G.cell(g, 10, 4), G.cell(g, 10, 5)))
    rs = [json.loads(x) for x in res['r']]
    check('Apps Script applyDispatch — 두 응답 모두 ok', all(x.get('ok') for x in rs), rs)

    # 12/23 모양 — 3439 블록이 통째로 5330 으로 스냅샷(3439 0건)
    G.TAB = '12/23'
    res = G.block(grid_1223(),
                  extra="__G.push(JSON.stringify(statSnapFromGrid('12/23', __SHEETS['12/23'].grid)));"
                        "__G.push(JSON.stringify(longTailTripsOf_(__SHEETS['12/23'])));")
    snap = json.loads(res['g'][0]); longt = json.loads(res['g'][1])
    check('Apps Script statSnapFromGrid 12/23 — 5330 09:10 사아자 · 3439 0건',
          snap['v'].get('5330') == [['09:10', '사아자', '주공 2차 - 우리 병원']] and snap['v'].get('3439') == [], snap.get('v'))
    check('Apps Script longTailTripsOf_ 12/23 — 3329 가 광주조대병원 장거리(5330 은 관내)',
          longt == ['3329'], longt)

    # 12/24 모양 — 표기 위 13:00 장거리는 3439 · 아래 14:20 은 5330
    G.TAB = '12/24'
    res = G.block(grid_1224(),
                  extra="__G.push(JSON.stringify(statSnapFromGrid('12/24', __SHEETS['12/24'].grid)));"
                        "__G.push(JSON.stringify(longTailTripsOf_(__SHEETS['12/24'])));")
    snap = json.loads(res['g'][0]); longt = json.loads(res['g'][1])
    check('Apps Script statSnapFromGrid 12/24 — 3439 위 2줄(08:25·13:00) · 5330 아래 2줄(14:20)',
          [x[0] for x in snap['v'].get('3439', [])] == ['08:25', '13:00']
          and [x[0] for x in snap['v'].get('5330', [])] == ['14:20', '14:20'], snap.get('v'))
    check('Apps Script longTailTripsOf_ 12/24 — 표기 위 13:00 장거리는 3439', longt == ['3439'], longt)

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
