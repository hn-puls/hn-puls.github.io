#!/usr/bin/env python3
"""TV 관제 — 시트에 새 차량(5330 등)이 들어와도 자동 인식하되 **차량 칸은 최대 3칸** 유지(2026-12-18 지시).

  ① parseDispatch 가 시트 머리글의 4자리 차량 번호를 모두 읽는다(3329·5988·3439 만이 아니다).
  ② 4대가 잡히면 **배차 0건 차량을 빼고** 배차 있는 3대만 3칸으로 — 오른쪽 예약·전달 칸 폭 유지(n4 + res).
  ③ 배차 있는 차량이 3대 미만이면 기본 3대(3329·5988·3439)로 3칸을 채운다.
  ④ 새 차량 담당 이름(5330 → 위주임)·색(보라 4)이 헤더에 붙는다.

    python3 tools/test_tv_5330.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

HEAD = ['', '3329', '시간', '이용자', '구간',
        '5988', '시간', '이용자', '구간',
        '3439', '시간', '이용자', '구간',
        '5330', '시간', '이용자', '구간',
        '전달사항']
# 3329 는 배차 0건, 나머지 셋은 배차가 있다 — 라이브 TV 증상(4칸·예약 칸 좁아짐)과 같은 모양
ROWS = [
    ['', '', '', '', '', '박금순', '10:00', '현산 - 우리병원', '', '', '', '', '',
     '최영수', '11:00', '해남 - 광주조대병원', ''],
    ['', '', '', '', '', '이순자', '13:00', '평동 - 우체국', '', '한정희', '12:30', '산이 - 해남', '',
     '', '', '', '', '(월,금) 박일수 10시 화산 월호-우리병원'],
]
GRID = [['2026-12-18(금) 배차'], [], HEAD] + ROWS

# 네 대 모두 배차가 있는 날
GRID_ALL = [['2026-12-18(금) 배차'], [], HEAD,
            ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '',
             '한정희', '12:30', '산이 - 해남', '', '최영수', '11:00', '해남 - 광주조대병원', '']]

# 5988 한 대만 배차가 있는 날
GRID_ONE = [['2026-12-18(금) 배차'], [], HEAD,
            ['', '', '', '', '', '박금순', '10:00', '현산 - 우리병원', '', '', '', '', '', '', '', '', '', '']]

# 3대(기본)만 있는 날 — 예전 그대로
GRID3 = [['2026-12-18(금) 배차'], [], HEAD[:13] + ['전달사항'],
         ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '',
          '한정희', '12:30', '산이 - 해남', '']]


def counts(p):
    return {v['no']: len([r for r in v['runs'] if not r.get('cancel')]) for v in p['vehicles']}


def main():
    w = W.Web('tv.html')
    w.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.vehs = []; T.notes = {};')
    w.set('T.auth = ""; T.lock = 1;')

    # ── ① 파서 ─────────────────────────────────────────────
    w.set('var __G = %s;' % json.dumps(GRID, ensure_ascii=False))
    p = w.val('parseDispatch(__G)')
    nos = sorted(v['no'] for v in p['vehicles'])
    W.check('① 네 대 모두 읽는다(3329·5988·3439·5330)', nos == ['3329', '3439', '5330', '5988'], nos)
    c = counts(p)
    W.check('① 3329 는 0건 · 5988 2건 · 3439 1건 · 5330 1건', c == {'3329': 0, '5988': 2, '3439': 1, '5330': 1}, c)

    # ── ② 4대 → 배차 있는 3대만, 칸 수 3+1 ───────────────────
    w.set('T.grid = __G;')
    day = w.val('dayRuns()')
    order = w.val('orderVehs(dayRuns(), T.vehs)')
    W.check('② 4대여도 3칸 — 0건 3329 를 빼고 5988·3439·5330', order == ['5988', '3439', '5330'], order)

    w.set('drawCols();')
    cls = w.raw("document.getElementById('cols').className")
    html = w.raw("document.getElementById('cols').innerHTML")
    W.check('② 칸 클래스 n4 + res (예약 칸 폭 그대로)', cls == 'cols n4 res', cls)
    W.check('② 차량 칸 3개만 그려진다', html.count('class="vcol"') == 3, html.count('class="vcol"'))
    W.check('② 3329 칸은 없다', '>3329<' not in html, '3329 칸이 남아 있음')
    W.check('② 5330 칸·담당자 위주임 표시', '5330' in html and '위주임' in html, html[:200])
    W.check('② 예약·전달 칸은 하나', html.count('class="rescol"') == 1, html.count('class="rescol"'))

    # ── ③ 3대 미만이면 기본 3대로 채움 ───────────────────────
    w.set('T.grid = %s;' % json.dumps(GRID_ONE, ensure_ascii=False))
    o1 = w.val('orderVehs(dayRuns(), T.vehs)')
    W.check('③ 배차 1대뿐이어도 3칸(5988 + 기본 3329·3439)', o1 == ['5988', '3329', '3439'], o1)

    w.set('T.grid = %s;' % json.dumps(GRID_ALL, ensure_ascii=False))
    o2 = w.val('orderVehs(dayRuns(), T.vehs)')
    W.check('③ 네 대 모두 배차가 있으면 앞 3대까지만', len(o2) == 3 and o2 == ['3329', '5988', '3439'], o2)

    # ── ④ 3대뿐인 날은 예전 그대로 ───────────────────────────
    w.set('T.grid = %s;' % json.dumps(GRID3, ensure_ascii=False))
    o3 = w.val('orderVehs(dayRuns(), T.vehs)')
    W.check('④ 3대면 그대로 3칸', o3 == ['3329', '5988', '3439'], o3)
    w.set('drawCols();')
    cls3 = w.raw("document.getElementById('cols').className")
    W.check('④ 3대일 때 n4 + res (예전과 같음)', cls3 == 'cols n4 res', cls3)

    # ── ⑤ 담당·색 ───────────────────────────────────────────
    W.check('⑤ 담당 — 5330 위주임', w.raw("drvOf('5330')") == '위주임', w.raw("drvOf('5330')"))
    W.check('⑤ 색 — 5330 보라(4)', w.raw("vcol('5330')") == 4, w.raw("vcol('5330')"))
    w.set('T.vehs = [{no:"5330", driver:"위주임", color:2}];')
    W.check('⑤ 차량 목록(vehicles.v1) 값이 이긴다', w.raw("vcol('5330')") == 2, w.raw("vcol('5330')"))
    # 실제 vehicles.v1 모양 — 5330 이 목록에 있지만 담당 칸이 비어 있다
    w.set('T.vehs = [{no:"3329", driver:"박대리", color:1}, {no:"5988", driver:"김팀장", color:2}, {no:"3439", driver:"김주임", color:3}, {no:"5330", driver:"", color:1}];')
    W.check('⑤ 목록의 담당이 비어도 5330 → 위주임', w.raw("drvOf('5330')") == '위주임', w.raw("drvOf('5330')"))
    W.check('⑤ 목록의 담당이 있으면 그 이름', w.raw("drvOf('5988')") == '김팀장', w.raw("drvOf('5988')"))
    w.set('T.grid = %s;' % json.dumps(GRID, ensure_ascii=False))
    w.set('drawCols();')
    h2 = w.raw("document.getElementById('cols').innerHTML")
    W.check('⑤ 실제 목록 모양에서도 5330 헤더에 위주임', '5330' in h2 and '위주임' in h2, h2[:200])

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
