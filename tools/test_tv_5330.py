#!/usr/bin/env python3
"""TV 관제 — 시트에 새 차량 번호(5330 등)가 들어와도 자동으로 칸을 만들고 담당·색을 붙이는지 검증.

  ① parseDispatch 가 시트 머리글에서 **모든** 4자리 차량 번호를 읽는다(고정 3329·5988·3439 만이 아니다).
  ② 칸 수는 **실제 차량 수 + 오른쪽 예약·전달 칸 하나** — 차량이 늘어도 빈 칸을 만들지 않는다(n5 + res).
  ③ 담당 이름·색 — 5330 은 위주임·보라(4). 목록(vehicles.v1)에 있으면 그 값이 이긴다.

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
ROWS = [
    ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '', '', '', '', '',
     '최영수', '11:00', '해남 - 광주조대병원', ''],
    ['', '이순자', '13:00', '평동 - 우체국', '', '', '', '', '', '한정희', '12:30', '산이 - 해남', '',
     '', '', '', '', '(월,금) 박일수 10시 화산 월호-우리병원'],
]
GRID = [['2026-12-18(금) 배차'], [], HEAD] + ROWS


def main():
    w = W.Web('tv.html')
    w.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.vehs = []; T.notes = {};')

    w.set('var __G = %s;' % json.dumps(GRID, ensure_ascii=False))
    p = w.val('parseDispatch(__G)')
    nos = sorted(v['no'] for v in p['vehicles'])
    W.check('① 네 대 모두 인식(3329·5988·3439·5330)', nos == ['3329', '3439', '5330', '5988'], nos)
    v5330 = [v for v in p['vehicles'] if v['no'] == '5330'][0]
    W.check('① 5330 배차 1건', len(v5330['runs']) == 1 and v5330['runs'][0]['name'] == '최영수', v5330['runs'])
    W.check('① 고정 운행 줄은 배차가 아니다', p['fixed'] and '박일수' in p['fixed'][0], p.get('fixed'))

    w.set('T.grid = __G;')
    day = w.val('dayRuns()')
    W.check('② 5330 이 차량 집계에 들어간다', '5330' in day['byVeh'] and len(day['byVeh']['5330']) == 1, day['vehs'])
    W.check('② 차량 수 4 · 칸 수는 차량+1', len(day['vehs']) == 4, day['vehs'])

    order = w.val('orderVehs(dayRuns(), T.vehs)')
    W.check('② 순서 — 목록이 없으면 기본 순서 뒤에 5330', order == ['3329', '5988', '3439', '5330'], order)

    # 칸 클래스 — 실제로 drawCols 를 돌려 본다(DOM 은 webtest 스텁)
    w.set('T.auth = ""; T.lock = 1;')          # drawCols 안에서 다시 그리기·요청이 일어나지 않게
    w.set('drawCols();')
    cls = w.raw("document.getElementById('cols').className")
    W.check('② 칸 클래스 n5 + res (빈 칸 없음)', cls == 'cols n5 res', cls)
    html = w.raw("document.getElementById('cols').innerHTML")
    W.check('② 5330 칸이 화면에 그려진다', '5330' in html and '최영수' in html, html[:160])
    W.check('② 예약·전달 칸은 하나뿐', html.count('class="rescol"') == 1, html.count('class="rescol"'))

    W.check('③ 담당 — 5330 위주임', w.raw("drvOf('5330')") == '위주임', w.raw("drvOf('5330')"))
    W.check('③ 색 — 5330 보라(4)', w.raw("vcol('5330')") == 4, w.raw("vcol('5330')"))
    W.check('③ 목록(vehicles.v1) 값이 이긴다',
           (w.set('T.vehs = [{no:"5330", driver:"위주임", color:2}];'),
            w.raw("drvOf('5330')") == '위주임' and w.raw("vcol('5330')") == 2)[1])

    # 차량이 3대뿐이면 예전 그대로 n4 + res
    w.set('T.vehs = [];')
    w.set('T.grid = [["2026-12-18(금) 배차"], [], %s];' % json.dumps(HEAD[:13] + ['전달사항'], ensure_ascii=False))
    w.set('drawCols();')
    cls3 = w.raw("document.getElementById('cols').className")
    W.check('3대일 때는 예전과 같은 n4 + res', cls3 == 'cols n4 res', cls3)

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
