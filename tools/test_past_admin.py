#!/usr/bin/env python3
"""관리자 「지난 날짜 스케줄표 보기」 · 과거 검색(차량번호 포함) 검증 — dukpy + 가짜 SpreadsheetApp

2026-12-17 chris(@chrischan) 님 지시(지니 전달)로 추가한 서버 동작을 실제 `apps-script.gs` 로 확인한다.

  ① ?action=admin_past        — 오늘 이전 날짜 탭(**숨김 탭 포함**) + 저장된 스냅샷(stats.snap.v1.*) 목록
  ② ?action=admin_past&date=  — 그 날짜 배차표를 화면 그대로 CSV 로(숨김 탭도 읽고, 탭이 지워졌으면 스냅샷으로 되살린다)
  ③ ?action=admin_search      — 이용자 이름·목적지에 더해 **차량 번호**로도 찾는다
  ④ 권한 — 무인증은 unauthorized, 일반 직책은 forbidden (숨긴 지난 날짜가 직원에게 새지 않는다)

    python3 tools/test_past_admin.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402  (가짜 시트·doGet 틀)

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-17'                            # 오늘 = 목요일


def date_grid(title, veh_runs, notes=()):
    """날짜 탭 모양 — 제목줄 + 차량 머리행(1·5·9열) + (이름, 시간, 목적지) 줄 + O열 전달사항."""
    cols = ['3329', '3439', '5988']
    pos = [1, 5, 9]
    width = 19
    head = [''] * width
    for i, no in enumerate(cols):
        head[pos[i]] = no
    grid = [[title] + [''] * (width - 1), head]
    n = max([len(v) for v in veh_runs.values()] + [0])
    for r in range(n):
        row = [''] * width
        for i, no in enumerate(cols):
            runs = veh_runs.get(no) or []
            if r < len(runs):
                row[pos[i]] = runs[r][1]             # 이름
                row[pos[i] + 1] = runs[r][0]         # 시간
                row[pos[i] + 2] = runs[r][2]         # 목적지
        if r < len(notes):
            row[14] = notes[r]
        grid.append(row)
    for i in range(n, len(notes)):
        row = [''] * width
        row[14] = notes[i]
        grid.append(row)
    return grid


TAB_1214 = date_grid('12월 14일 (월)', {
    '3329': [('9:00', '김금숙', '해남 - 우리병원'), ('15:40', '김금숙', '우리병원 - 해남')],
    '3439': [('10:00', '박일수', '화산 월호 - 우리병원')],
})
TAB_1215 = date_grid('12월 15일 (화)', {
    '3329': [('8:30', '이성근', '해남 - 화산')],
    '5988': [('13:00', '전예은', '해남 - 우리병원')],
}, ['(월,금) 박일수 10시,15:40 화산 월호-우리병원'])
TAB_1217 = date_grid('12월 17일 (목)', {'3329': [('9:00', '김정남', '해남 - 군청')]})

SNAP_1210 = {
    'd': '2026-12-10', 'tab': '12-10', 'at': '2026-12-10 18:00', 'n': 3,
    'v': {'3329': [['09:00', '김금숙', '해남 - 우리병원'], ['15:40', '김금숙', '우리병원 - 해남']],
          '3439': [['10:00', '박현자', '해남 - 광주']]},
}
SNAP_1215 = {
    'd': '2026-12-15', 'tab': '12-15', 'at': '2026-12-15 18:00', 'n': 2,
    'v': {'3329': [['08:30', '이성근', '해남 - 화산']], '5988': [['13:00', '전예은', '해남 - 우리병원']]},
}

PROBE = """
__SHEETS['12-15'].hideSheet();
__PROPS[%s] = %s;
__PROPS[%s] = %s;
__PROPS[%s] = %s;
var __ADM = %s, __STAFF = %s;
function __g(p) { return doGet({parameter: p}).text; }
var __T = {};
__T.list = __g({action:'admin_past', auth:__ADM});
__T.noauth = __g({action:'admin_past'});
__T.staff = __g({action:'admin_past', auth:__STAFF});
__T.day15 = __g({action:'admin_past', auth:__ADM, date:'2026-12-15'});
__T.day10 = __g({action:'admin_past', auth:__ADM, date:'2026-12-10'});
__T.day17 = __g({action:'admin_past', auth:__ADM, date:'2026-12-17'});
__T.noday = __g({action:'admin_past', auth:__ADM, date:'2026-12-01'});
__T.baddate = __g({action:'admin_past', auth:__ADM, date:'12-15'});
__T.s_veh = __g({action:'admin_search', auth:__ADM, q:'3329'});
__T.s_name = __g({action:'admin_search', auth:__ADM, q:'김금숙'});
__T.s_route = __g({action:'admin_search', auth:__ADM, q:'우리병원'});
__T.s_noauth = __g({action:'admin_search', q:'3329'});
__T.s_staff = __g({action:'admin_search', auth:__STAFF, q:'3329'});
__G.push(JSON.stringify(__T));
"""


def main():
    pre = PROBE % (G.js('stats.snap.v1.2026-12-10'), G.js(json.dumps(SNAP_1210, ensure_ascii=False)),
                   G.js('stats.snap.v1.2026-12-15'), G.js(json.dumps(SNAP_1215, ensure_ascii=False)),
                   G.js('stats.index.v1'),
                   G.js(json.dumps({'v': 2, 'dates': ['2026-12-10', '2026-12-14', '2026-12-15'], 'size': {}, 'total': 0})),
                   G.js(G.ADMIN_TOKEN), G.js(G.ROLE_TOKENS['대리']))
    r = G.block(TAB_1214, extra=pre, sheets=[('12-15', TAB_1215), ('12-17', TAB_1217),
                                             ('공휴일', [['날짜', '이름']])])
    T = json.loads(r['g'][-1])

    lst = json.loads(T['list'])
    dates = {x['d']: x for x in (lst.get('dates') or [])}

    # ── ① 목록 ───────────────────────────────────────────────
    G.check('관리자 목록 — ok', lst.get('ok') is True, lst.get('error'))
    G.check('오늘은 2026-12-17', lst.get('today') == '2026-12-17', lst.get('today'))
    G.check('숨긴 지난 날짜 탭(12-15)이 목록에 있다', '2026-12-15' in dates, sorted(dates))
    G.check('숨김 표시(hidden)가 실린다', (dates.get('2026-12-15') or {}).get('hidden') is True, dates.get('2026-12-15'))
    G.check('지난 날짜 탭(12-14)도 목록에 있다', '2026-12-14' in dates, sorted(dates))
    G.check('탭이 지워지고 스냅샷만 남은 날(12-10)도 목록에 있다', '2026-12-10' in dates, sorted(dates))
    G.check('스냅샷만 남은 날은 source=snap', (dates.get('2026-12-10') or {}).get('source') == 'snap', dates.get('2026-12-10'))
    G.check('오늘 탭(12-17)은 지난 날짜 목록에 없다', '2026-12-17' not in dates, sorted(dates))
    G.check('목록은 최신 날짜부터', [x['d'] for x in (lst.get('dates') or [])][:2] == ['2026-12-15', '2026-12-14'],
            [x['d'] for x in (lst.get('dates') or [])])
    G.check('건수가 실린다(12-15 는 2건)', (dates.get('2026-12-15') or {}).get('runs') == 2, dates.get('2026-12-15'))

    # ── ② 하루 배차표 ────────────────────────────────────────
    d15 = json.loads(T['day15'])
    G.check('숨긴 탭 12-15 — found', d15.get('found') is True, d15.get('error'))
    G.check('숨긴 탭 12-15 — hidden=true', d15.get('hidden') is True, d15.get('hidden'))
    G.check('숨긴 탭 12-15 — source=tab', d15.get('source') == 'tab', d15.get('source'))
    G.check('숨긴 탭 12-15 — CSV 에 3329', '3329' in (d15.get('csv') or ''), (d15.get('csv') or '')[:120])
    G.check('숨긴 탭 12-15 — CSV 에 이용자·구간', '이성근' in (d15.get('csv') or '') and '화산' in (d15.get('csv') or ''),
            (d15.get('csv') or '')[:200])
    G.check('숨긴 탭 12-15 — CSV 줄이 머리 2줄 + 배차 2줄', len((d15.get('csv') or '').split('\n')) >= 3,
            len((d15.get('csv') or '').split('\n')))

    d10 = json.loads(T['day10'])
    G.check('스냅샷만 있는 12-10 — found', d10.get('found') is True, d10.get('error'))
    G.check('스냅샷만 있는 12-10 — source=snap', d10.get('source') == 'snap', d10.get('source'))
    G.check('스냅샷으로 되살린 CSV 에 차량 머리 3329·3439',
            '3329' in (d10.get('csv') or '') and '3439' in (d10.get('csv') or ''), (d10.get('csv') or '')[:160])
    G.check('스냅샷으로 되살린 CSV 에 시각·이름·구간',
            '09:00' in (d10.get('csv') or '') and '김금숙' in (d10.get('csv') or '') and '우리병원' in (d10.get('csv') or ''),
            (d10.get('csv') or '')[:200])
    rows10 = {x['v']: x['r'] for x in (d10.get('rows') or [])}
    G.check('스냅샷 rows — 3329 에 2줄', len(rows10.get('3329') or []) == 2, rows10.get('3329'))
    G.check('스냅샷 rows — 3439 첫 줄 시각 10:00', (rows10.get('3439') or [['']])[0][0] == '10:00', rows10.get('3439'))

    d17 = json.loads(T['day17'])
    G.check('오늘(12-17)도 열린다(날짜 직접 이동)', d17.get('found') is True and d17.get('past') is False, d17.get('past'))

    nd = json.loads(T['noday'])
    G.check('자료 없는 날짜 — ok 지만 found=false', nd.get('ok') is True and nd.get('found') is False, nd)

    bad = json.loads(T['baddate'])
    G.check('날짜 모양이 틀리면 date_invalid', bad.get('ok') is False and bad.get('error') == 'date_invalid', bad)

    # ── ③ 권한 ───────────────────────────────────────────────
    na = json.loads(T['noauth'])
    G.check('무인증 admin_past → unauthorized', na.get('ok') is False and na.get('error') == 'unauthorized', na)
    st = json.loads(T['staff'])
    G.check('일반 직책 admin_past → forbidden', st.get('ok') is False and st.get('error') == 'forbidden', st)
    G.check('무인증 admin_search → unauthorized',
            json.loads(T['s_noauth']).get('error') == 'unauthorized', T['s_noauth'][:120])
    G.check('일반 직책 admin_search → forbidden',
            json.loads(T['s_staff']).get('error') == 'forbidden', T['s_staff'][:120])

    # ── ④ 과거 검색 — 차량번호 ───────────────────────────────
    sv = json.loads(T['s_veh'])
    G.check('차량번호 3329 로 검색 — ok', sv.get('ok') is True, sv.get('error'))
    G.check('차량번호 3329 로 검색 — 결과가 있다', (sv.get('total') or 0) >= 1, sv.get('total'))
    G.check('차량번호 3329 로 검색 — 전부 3329', all(x[1] == '3329' for x in (sv.get('items') or [])),
            [x[1] for x in (sv.get('items') or [])])
    G.check('차량번호 3329 로 검색 — 스냅샷만 있는 날(12-10)도 나온다',
            any(x[0] == '2026-12-10' for x in (sv.get('items') or [])), [x[0] for x in (sv.get('items') or [])])
    G.check('차량번호 3329 로 검색 — 숨긴 날(12-15)도 나온다',
            any(x[0] == '2026-12-15' for x in (sv.get('items') or [])), [x[0] for x in (sv.get('items') or [])])

    sn = json.loads(T['s_name'])
    G.check('이름 김금숙 검색 — 결과 전부 김금숙', (sn.get('total') or 0) >= 2 and
            all('김금숙' in x[3] for x in (sn.get('items') or [])), sn.get('items'))
    sr = json.loads(T['s_route'])
    G.check('목적지 우리병원 검색 — 구간에 우리병원', (sr.get('total') or 0) >= 3 and
            all('우리병원' in (x[4] or '') for x in (sr.get('items') or [])), sr.get('items'))
    G.check('검색 결과에 날짜·차량·시각·이름·구간·출처 6칸', all(len(x) == 6 for x in (sn.get('items') or [])),
            (sn.get('items') or [])[:2])

    return G.report_simple() if hasattr(G, 'report_simple') else _done()


def _done():
    print('\n결과: %d 통과 / %d 실패' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
