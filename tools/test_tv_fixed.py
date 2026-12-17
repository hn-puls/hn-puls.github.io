#!/usr/bin/env python3
"""TV 관제 — 오른쪽 「고정 운행」 칸의 왕복 고정 운행 1줄 표시 검증 (dukpy 로 실제 tv.html 스크립트 실행)

  ① 시트에 `(금,월) 박일수 10시,15:40 화산 월호-우리병원` 처럼 2시각이 적힌 줄은 화면에서도 **1줄**.
  ② 안쪽 배차됨 판정·배차 연동(fixedRunDone·fixedMissing)은 시각마다 그대로 — 두 건 매칭이 유지된다.
  ③ 한 시각만 배차되면 '1/2' 로 알린다(정보를 잃지 않는다).

    python3 tools/test_tv_fixed.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

FIXED_LINE = '(금,월) 박일수 10시,15:40 화산 월호-우리병원'


def day(both=True, one=False, extra_fixed=None, dow=5):
    runs = []
    if both or one:
        runs.append({'time': '10:00', 'name': '박일수', 'route': '화산 월호 - 우리병원'})
    if both:
        runs.append({'time': '15:40', 'name': '박일수', 'route': '우리병원 - 화산 월호'})
    fixed = [FIXED_LINE] + (extra_fixed or [])
    return {'dow': dow, 'fixed': fixed, 'notes': [], 'vehicles': [{'no': '3329', 'runs': runs}],
            'gridISO': '2026-12-18'}


def main():
    w = W.Web('tv.html')
    w.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {};')

    # ── ① 한 줄로 묶인다 ────────────────────────────────────
    w.set('var __D1 = %s;' % json.dumps(day(), ensure_ascii=False))
    rv = w.val('reserveModel(__D1)')
    fx = rv['fixed']
    W.check('TV 고정 운행 — 왕복 2시각이 1항목', len(fx) == 1, fx)
    W.check('TV 고정 운행 — times 두 개', fx and fx[0]['times'] == ['10:00', '15:40'], fx and fx[0].get('times'))
    W.check('TV 고정 운행 — 구간은 적힌 방향 그대로', fx and fx[0]['route'] == '화산 월호-우리병원', fx and fx[0].get('route'))
    W.check('TV 고정 운행 — 두 건 다 배차되면 done', fx and fx[0]['done'] is True and fx[0]['part'] is False, fx)
    W.check('TV 고정 운행 — 오늘 요일이면 today', fx and fx[0]['today'] is True, fx)

    h = w.html('reserveHtml(reserveModel(__D1))')
    W.check('TV 화면 — 고정 운행 줄이 1개', h.count('class="rrow') == 1, h.count('class="rrow'))
    W.check('TV 화면 — 시간이 「10:00, 15:40」 한 칸', 'class="rtm">10:00, 15:40<' in h, h)
    W.check('TV 화면 — 방향 반전 줄(우리병원 - 화산)이 없다', '우리병원 - 화산' not in h, h)
    W.check('TV 화면 — 배차됨 표시', '배차됨' in h and '1/2' not in h, h)

    # ── ② 내부 판정은 두 건 그대로 ──────────────────────────
    W.check('내부 — fixedRunDone 10:00 참', w.val('fixedRunDone(__D1,"박일수","10:00")') is True)
    W.check('내부 — fixedRunDone 15:40 참', w.val('fixedRunDone(__D1,"박일수","15:40")') is True)
    W.check('내부 — fixedDone(두 시각 전부) 참', w.val('fixedDone(__D1, parseFixedRun(%s))' % json.dumps(FIXED_LINE, ensure_ascii=False)) is True)
    W.check('내부 — fixedMissing 비어 있음(둘 다 배차됨)', w.val('fixedMissing(__D1, 5)') == [])

    # ── ③ 한 시각만 배차 ────────────────────────────────────
    w.set('var __D2 = %s;' % json.dumps(day(both=False, one=True), ensure_ascii=False))
    rv2 = w.val('reserveModel(__D2)')
    fx2 = rv2['fixed']
    W.check('한 시각만 — 여전히 1항목', len(fx2) == 1, fx2)
    W.check('한 시각만 — done=false, doneN=1, part=true', fx2 and fx2[0]['done'] is False and fx2[0]['doneN'] == 1
            and fx2[0]['part'] is True, fx2)
    h2 = w.html('reserveHtml(reserveModel(__D2))')
    W.check('한 시각만 — 「1/2」 표시', 'b-pre">1/2<' in h2, h2)
    W.check('내부 — fixedMissing 이 15:40 한 건', w.val('fixedMissing(__D2, 5)') == [
        {'name': '박일수', 'time': '15:40', 'route': '우리병원 - 화산 월호', 'raw': FIXED_LINE}],
        w.val('fixedMissing(__D2, 5)'))

    # ── ④ 다른 요일 줄 ──────────────────────────────────────
    w.set('var __D3 = %s;' % json.dumps(day(dow=2), ensure_ascii=False))   # 화요일 — (금,월) 줄은 오늘 것이 아니다
    fx3 = w.val('reserveModel(__D3)')['fixed']
    W.check('다른 요일 — today=false, 배차됨 아님', fx3 and fx3[0]['today'] is False and fx3[0]['done'] is False, fx3)
    W.check('다른 요일 — 요일 태그 (금,월)', fx3 and fx3[0]['dayTag'] == '(금,월)', fx3 and fx3[0].get('dayTag'))
    W.check('다른 요일 — 화면 왼쪽 칸에 요일 태그', '(금,월)' in w.html('reserveHtml(reserveModel(__D3))'), w.html('reserveHtml(reserveModel(__D3))')[:300])

    # ── ⑤ 여러 줄이면 줄 수만큼 ─────────────────────────────
    w.set('var __D4 = %s;' % json.dumps(day(extra_fixed=['(금) 이성근 9시 해남-화산']), ensure_ascii=False))
    fx4 = w.val('reserveModel(__D4)')['fixed']
    W.check('고정 운행 2줄이면 2항목', len(fx4) == 2, fx4)
    W.check('한 시각짜리는 times 하나', fx4 and fx4[1]['times'] == ['09:00'], fx4 and fx4[1].get('times'))

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
