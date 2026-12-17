#!/usr/bin/env python3
"""웹 앱(index.html) 쪽 은광학교 규칙 검증 — 함수 본문만 떼어 가짜 환경에서 돌린다.

  ① inPlaceHit · longPlaceHit · reserveKind — 은광학교는 관외 지명이 함께 있어도 관내
  ② eungwangVeh — 월 5988 · 화 없음 · 수 3439 · 목(그 주 화요일 산이·마산 다녀온 차) · 금 3329
  ③ eungwangPlanFill — 은광 관내 예약 줄에 '○○ 예정' 차량을 채우고, 다른 줄·이미 차량 있는 줄은 건드리지 않는다

    python3 tools/test_eungwang_web.py
"""
import json
import os
import re
import sys

import dukpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HTML = os.path.join(ROOT, 'index.html')

NAMES = ['inPlaceHit', 'longPlaceHit', 'reserveKind', 'eungwangTueVeh', 'eungwangVeh', 'eungwangPlanFill']


def grab(src, name):
    """`function name(...) { … }` 본문을 중괄호 짝으로 떼어 낸다."""
    m = re.search(r'\nfunction\s+' + name + r'\s*\(', src)
    if not m:
        raise SystemExit('함수를 찾지 못함: ' + name)
    i = src.index('{', m.end())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[m.start() + 1:j + 1]
    raise SystemExit('본문이 닫히지 않음: ' + name)


def const_block(src, name):
    """`var NAME = …;` 선언(여러 줄일 수 있음)을 그대로 가져온다."""
    m = re.search(r'\nvar ' + re.escape(name) + r'\s*=.*?;', src, re.S)
    if not m:
        raise SystemExit('상수를 찾지 못함: ' + name)
    return m.group(0).strip()


STUB = r"""
var WD = ['일', '월', '화', '수', '목', '금', '토'];
function isoOf(y, m, d) { return y + '-' + (m < 10 ? '0' : '') + m + '-' + (d < 10 ? '0' : '') + d; }
function dateParts(iso) {
  var p = String(iso).split('-'), y = parseInt(p[0], 10), m = parseInt(p[1], 10), d = parseInt(p[2], 10);
  var dow = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return { y: y, m: m, d: d, dow: dow, w: WD[dow] };
}
function addDays(iso, n) {
  var p = dateParts(iso), t = Date.UTC(p.y, p.m - 1, p.d) + n * 86400000, dt = new Date(t);
  return isoOf(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate());
}
function todayISO() { return M.today; }
function resDoneAt() { return false; }
var M = { today: '2026-12-17', days: [
  { id: '2026-12-15', vehicles: [
    { no: '3329', runs: [{ time: '9:00', route: '해남 - 문내' }] },
    { no: '3439', runs: [{ time: '10:00', route: '해남 - 산이 노래교실' }] },
    { no: '5988', runs: [{ time: '9:00', route: '해남 - 북평' }] } ] } ] };
"""

CASES = r"""
var OUT = [];
function T(k, v) { OUT.push([k, v]); }
T('hit_은광목포', longPlaceHit('은광학교 - 목포평화광장'));
T('hit_목포', longPlaceHit('해남 - 목포'));
T('in_은광', inPlaceHit('은광학교'));
T('kind_은광목포', reserveKind('', '은광학교', '목포평화광장→해남'));
T('kind_강제장거리', reserveKind('장거리', '은광학교', '해남우리병원'));
T('kind_관외', reserveKind('', '해남', '광주조대병원'));
T('veh_월', eungwangVeh('2026-12-14'));
T('veh_화', eungwangVeh('2026-12-15'));
T('veh_수', eungwangVeh('2026-12-16'));
T('veh_목', eungwangVeh('2026-12-17'));   /* 그 주 화요일 = 12/15 */
T('veh_금', eungwangVeh('2026-12-18'));
T('veh_토', eungwangVeh('2026-12-19'));
T('veh_금_1월', eungwangVeh('2027-01-08'));
var plan = {};
eungwangPlanFill(plan, [
  { n: 16, date: '2026-12-18', kind: '관내', veh: '미정', from: '은광학교', to: '해남우리병원' },
  { n: 14, date: '2027-01-06', kind: '관내', veh: '미정', from: '은광학교', to: '목포평화광장→해남' },
  { n: 13, date: '2027-01-04', kind: '장거리', veh: '미정', from: '해남', to: '광주시립요양원' },
  { n: 12, date: '2026-12-18', kind: '관내', veh: '미정', from: '현산', to: '우리병원' },
  { n: 11, date: '2026-12-18', kind: '관내', veh: '3439', from: '은광학교', to: '해남우리병원' },
  { n: 10, date: '2026-12-15', kind: '관내', veh: '미정', from: '은광학교', to: '해남' }
], '2026-12-17', 600);
T('plan', plan);
JSON.stringify(OUT);
"""


def main():
    src = open(HTML, encoding='utf-8').read()
    prog = [STUB,
            const_block(src, 'IN_PLACES'),
            const_block(src, 'LONG_PLACES'),
            const_block(src, 'EUNGWANG_VEH'),
            const_block(src, 'EUNGWANG_ROUTE_RE')]
    for n in NAMES:
        prog.append(grab(src, n))
    prog.append(CASES)
    out = json.loads(dukpy.evaljs('\n'.join(prog)))
    got = {k: v for k, v in out}

    fails, oks = [], 0
    def check(label, cond, extra=''):
        nonlocal oks
        if cond:
            oks += 1
        else:
            fails.append(label)
            print('FAIL  %s  %s' % (label, extra))

    check('앱 longPlaceHit — 은광학교 구간은 관외 아님', got['hit_은광목포'] == '', got['hit_은광목포'])
    check('앱 longPlaceHit — 목포는 관외', got['hit_목포'] == '목포', got['hit_목포'])
    check('앱 inPlaceHit — 은광', got['in_은광'] == '은광', got['in_은광'])
    check('앱 reserveKind — 은광+목포 → 관내', got['kind_은광목포'] == '관내', got['kind_은광목포'])
    check('앱 reserveKind — 고른 장거리도 은광이면 관내', got['kind_강제장거리'] == '관내', got['kind_강제장거리'])
    check('앱 reserveKind — 광주는 장거리', got['kind_관외'] == '장거리', got['kind_관외'])
    check('앱 요일 — 월 5988', got['veh_월'] == '5988', got['veh_월'])
    check('앱 요일 — 화 운행 없음', got['veh_화'] == '', got['veh_화'])
    check('앱 요일 — 수 3439', got['veh_수'] == '3439', got['veh_수'])
    check('앱 요일 — 목은 그 주 화요일 산이 다녀온 3439', got['veh_목'] == '3439', got['veh_목'])
    check('앱 요일 — 금 3329', got['veh_금'] == '3329', got['veh_금'])
    check('앱 요일 — 토 운행 없음', got['veh_토'] == '', got['veh_토'])
    check('앱 요일 — 1/8(금) 3329', got['veh_금_1월'] == '3329', got['veh_금_1월'])
    plan = got['plan']
    check('앱 plan — 12/18(금) 은광 3329 예정', plan.get('16') == '3329', plan)
    check('앱 plan — 1/6(수) 은광 3439 예정', plan.get('14') == '3439', plan)
    check('앱 plan — 장거리 줄은 순번에 맡긴다', '13' not in plan, plan)
    check('앱 plan — 은광 아닌 관내 줄은 그대로', '12' not in plan, plan)
    check('앱 plan — 이미 차량 있는 줄은 그대로', '11' not in plan, plan)
    check('앱 plan — 지난 날짜 줄은 넣지 않는다', '10' not in plan, plan)

    print('\n결과: %d 통과 / %d 실패' % (oks, len(fails)))
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
