#!/usr/bin/env python3
"""은광학교 관내 통일 · 요일별 담당 차량 검증 (dukpy + 가짜 SpreadsheetApp)

2026-12-17 chris 님 지시로 바뀐 두 가지를 실제 apps-script.gs 로 확인한다.

  ① 은광/은광학교 줄은 목포·광주 같은 관외 지명이 함께 적혀도 **관내**이고 장거리 순번에서 빠진다.
     - reserveKind_ · longPlaceHit_ · 예약현황 14행(장거리 → 관내) 자동 정정(reserveSyncNotes_)
  ② 은광학교 요일별 담당 차량 — 월 5988 · 화 없음 · 수 3439 · 목(그 주 화요일 산이·마산 다녀온 차) · 금 3329
     - eungwangVeh_ · reserveLoad 의 eplan

    python3 tools/test_eungwang.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402  (가짜 시트·doGet/doPost 틀을 그대로 쓴다)

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-17'                            # 오늘 = 목요일(은광 3439)

RES_HEAD = ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태']
# 지금 시트 그대로(2026-12-17 10:2x gviz 확인) — 14행 2027-01-06 은광학교는 아직 '장거리'
RES_ROWS = [
    ['', '장거리', '9:00', '김석', '해남평동', '광주전대병원', '미정', '', '예약'],
    ['2026-12-18', '장거리', '9:30', '김일호', '문내면 외암길44', '광주보훈병원', '미정', '재가', '예약'],
    ['2026-12-21', '장거리', '9:30', '박현자', '현산', '목포치과', '미정', '', '예약'],
    ['2026-12-21', '장거리', '8:30', '김세진', '해남내사리', '목포이봉섭내과', '미정', '', '예약'],
    ['2026-12-23', '장거리', '9:00', '강현수', '지회', '광주조대병원', '미정', '', '예약'],
    ['2027-01-11', '장거리', '9:10', '홍영묘', '해남', '광주밝은안과', '미정', '가예약', '예약'],
    ['2027-01-11', '장거리', '8:30', '양기호', '지회', '화순전대병원', '미정', '가예약', '예약'],
    ['2027-01-14', '장거리', '11:00', '양기호', '지회', '화순전대병원', '미정', '가예약', '예약'],
    ['2027-01-18', '장거리', '12:30', '정석기', '해남', '광주조대병원', '미정', '가예약', '예약'],
    ['2027-01-19', '장거리', '13:00', '임상옥', '해남내사', '광주보라안과', '미정', '', '예약'],
    ['2026-12-18', '관내', '9:40', '송철섭', '현산', '우리병원', '미정', '재가', '예약'],
    ['2027-01-04', '장거리', '10:00', '김계선', '해남', '광주시립요양원', '미정', '', '예약'],
    ['2027-01-06', '장거리', '8:00', '은광학교', '은광학교', '목포평화광장→해남', '미정',
     '14:00 목포평화광장-해남', '예약'],                                    # 시트 14행
    ['2026-12-24', '장거리', '13:00', '김정남', '해남', '광주조대병원', '미정', '', '예약'],
    ['2026-12-18', '관내', '14:00', '전예은,김성님', '은광학교', '해남우리병원', '미정', '', '예약'],  # 시트 16행
]


def date_grid(veh_runs, notes):
    """날짜 탭 모양 — 차량 머리행 + (이름, 시간, 목적지) 줄 + O~R열 전달사항.

    실제 시트처럼 차량 칸은 넓게(1·5·9열), 그 차량 블록은 (이름, 시간, 목적지) 세 칸이다.
    veh_runs: {'3329': [('9:00', '해남 - 화산')], …}
    notes:    [O열 글, …]  (줄마다 하나씩)
    """
    cols = ['3329', '3439', '5988']
    pos = [1, 5, 9]                                  # 실제 탭과 같은 차량 열(0부터)
    width = 19
    head = [''] * width
    for i, no in enumerate(cols):
        head[pos[i]] = no
    grid = [head]
    n = max([len(v) for v in veh_runs.values()] + [0])
    for r in range(n):
        row = [''] * width
        for i, no in enumerate(cols):
            runs = veh_runs.get(no) or []
            if r < len(runs):
                row[pos[i] + 1] = runs[r][0]         # 시간
                row[pos[i] + 2] = runs[r][1]         # 목적지
        if r < len(notes):
            row[14] = notes[r]                       # O열
        grid.append(row)
    for i in range(n, len(notes)):                   # 전달사항만 있는 줄
        row = [''] * width
        row[14] = notes[i]
        grid.append(row)
    return grid


NOTES_1216 = [
    '12/18(금) 전예은,김성님 14:00 은광학교 - 해남우리병원',
    '1/6(수) 은광학교 14:00 은광학교 - 목포평화광장',
]


def run(extra_js, sheets, tab_grid=None):
    return G.block(tab_grid or [['12월 14일 (월)'] + [''] * 17], extra=extra_js, sheets=sheets)


def main():
    tab_1214 = date_grid({'3329': [('9:00', '해남 - 화산')], '3439': [('9:30', '해남 - 산이')]},
                         ['12/18(금) 전예은,김성님 14:00 은광학교 - 해남우리병원'])
    # 화요일(12/16) — 3439 가 산이(노래교실) 다녀옴 → 목요일(12/24) 은광 담당은 3439
    tab_1216 = date_grid({'3329': [('9:00', '해남 - 문내')], '3439': [('10:00', '해남 - 산이 노래교실')],
                          '5988': [('9:00', '해남 - 북평')]}, NOTES_1216)
    sheets = [('예약현황', [RES_HEAD] + RES_ROWS), ('12-16', tab_1216),
              ('12-22', date_grid({'3329': [('9:00', '해남 - 화산')], '3439': [('10:00', '해남 - 마산 노래교실')]}, []))]

    js_probe = """
var __T = {};
__T.kindEungwangMokpo = reserveKind_('', '은광학교', '목포평화광장→해남');
__T.kindEungwangForce = reserveKind_('장거리', '은광학교', '해남우리병원');
__T.hitEungwang = longPlaceHit_('은광학교 - 목포평화광장');
__T.hitMokpo = longPlaceHit_('해남 - 목포');
__T.hitIn = longPlaceHit_('해남 - 우리병원');
__T.vehMon = eungwangVeh_('2026-12-14');
__T.vehTue = eungwangVeh_('2026-12-15');
__T.vehWed = eungwangVeh_('2026-12-16');
__T.vehThu = eungwangVeh_('2026-12-17');
__T.vehFri = eungwangVeh_('2026-12-18');
__T.vehSat = eungwangVeh_('2026-12-19');
__T.vehWedJan = eungwangVeh_('2027-01-06');
__T.vehThuNoTab = eungwangVeh_('2026-12-31');
__T.vehThuTab = eungwangVeh_('2026-12-24');
/* v47 — 동기화 전 원래 줄의 eplan(요일 규칙 차량)을 먼저 확인한다 */
var __pre = reserveRows_(__SHEETS['예약현황']), __pi, __pm = {};
for (__pi = 0; __pi < __pre.length; __pi++) __pm[String(__pre[__pi].row)] = __pre[__pi];
__T.preRow16 = __pm['16'] || null;
__T.preRow14 = __pm['14'] || null;
__T.preRow13 = __pm['13'] || null;
__T.preRow15 = __pm['15'] || null;
var __sync = reserveSyncNow('시험');
__T.sync = {added: __sync.added, updated: __sync.updated, deleted: __sync.deleted, corrected: __sync.corrected, rows: (__sync.rows || []).length};
__T.sheet = __SHEETS['예약현황'].grid;
__T.load = reserveLoad();
__G.push(JSON.stringify(__T));
"""

    r = run(js_probe, sheets, tab_1214)
    T = json.loads(r['g'][-1])
    sheet = T['sheet']

    G.check('은광학교 + 목포 → 관내로 분류', T['kindEungwangMokpo'] == '관내', T['kindEungwangMokpo'])
    G.check('사람이 고른 장거리도 은광학교면 관내', T['kindEungwangForce'] == '관내', T['kindEungwangForce'])
    G.check('longPlaceHit_ — 은광학교 구간은 관외 아님', T['hitEungwang'] == '', T['hitEungwang'])
    G.check('longPlaceHit_ — 목포는 그대로 관외', T['hitMokpo'] == '목포', T['hitMokpo'])
    G.check('longPlaceHit_ — 관내 지명은 그대로', T['hitIn'] == '', T['hitIn'])

    G.check('요일 규칙 — 월 5988', T['vehMon'] == '5988', T['vehMon'])
    G.check('요일 규칙 — 화 운행 없음', T['vehTue'] == '', T['vehTue'])
    G.check('요일 규칙 — 수 3439', T['vehWed'] == '3439', T['vehWed'])
    G.check('요일 규칙 — 목은 그 주 화요일 산이·마산 차량(3439)', T['vehThu'] == '', T['vehThu'])   # 12/17 주 화요일 탭 없음
    G.check('요일 규칙 — 금 3329', T['vehFri'] == '3329', T['vehFri'])
    G.check('요일 규칙 — 토 운행 없음', T['vehSat'] == '', T['vehSat'])
    G.check('요일 규칙 — 수(1/6) 3439', T['vehWedJan'] == '3439', T['vehWedJan'])
    G.check('요일 규칙 — 화요일 탭이 없는 목요일은 빈 값', T['vehThuNoTab'] == '', T['vehThuNoTab'])
    G.check('요일 규칙 — 목(12/24)은 그 주 화요일(12/22) 마산 다녀온 3439', T['vehThuTab'] == '3439', T['vehThuTab'])

    # v47 — 기준 노트(오늘 12/17: 12-22 탭엔 메모가 없어 가장 최근 지난 탭 12-16 의 메모)와 맞추는 O~R 단일 기준 동기화
    #   12-16 탭 메모: 12/18 전예은,김성님 14:00 은광학교-해남우리병원 (1/6 은광학교 줄은 파서가 예약으로 보지 않는다)
    #   → 기준에 있는 12/18 전예은,김성님 줄만 남고, 기준에 없는 앞으로의 줄(은광학교 포함)은 지워진다.
    G.check('은광 구간 관내 정정이 sync 응답에 잡힌다(정정 1)', (T['sync'] or {}).get('corrected') == 1, T['sync'])
    G.check('기준 노트에 없는 앞으로의 줄은 지운다(삭제 13)', (T['sync'] or {}).get('deleted') == 13, T['sync'])
    G.check('sync 가 줄을 새로 붙이지 않는다', (T['sync'] or {}).get('added') == 0, T['sync'])
    left = [r for r in sheet[1:] if r and any(str(c).strip() for c in r)]
    G.check('남은 줄 — 날짜 없는 김석 줄 + 12/18 전예은,김성님 줄 (머리 + 2줄)', len(left) == 2, left)
    G.check('기준 노트에 있는 12/18 전예은,김성님 줄은 관내로 남는다',
            any(r[3] == '전예은,김성님' and r[1] == '관내' and r[0] == '2026-12-18' for r in left), left)
    G.check('기준에 없던 13행 김계선·14행 은광학교·12행 송철섭 줄은 삭제', all(
            not any(x[3] == n for x in left) for n in ('김계선', '은광학교', '송철섭')), left)

    # eplan — 은광 관내 줄에 요일 규칙 차량(줄마다 붙는다) — 동기화 전 원래 줄로 확인
    G.check('eplan — 12/18(금) 은광 줄은 3329', (T.get('preRow16') or {}).get('eplan') == '3329', T.get('preRow16'))
    G.check('eplan — 1/6(수) 은광 줄은 3439', (T.get('preRow14') or {}).get('eplan') == '3439', T.get('preRow14'))
    G.check('eplan — 은광 아닌 줄에는 붙지 않는다', 'eplan' not in (T.get('preRow13') or {}) and 'eplan' not in (T.get('preRow15') or {}),
            (T.get('preRow13'), T.get('preRow15')))

    # 앱에서 새로 추가하는 은광 예약도 관내
    r2 = run('', sheets, tab_1214)  # 이 실행은 시트를 새로 만든다(상태 초기화) — 아래 ops 로 확인
    body = {'auth': G.TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add', 'actor': '대리',
            'date': '2026-12-18', 'name': '시험은광', 'time': '10:00',
            'from': '은광학교', 'to': '목포평화광장', 'memo': ''}
    r3 = G.block(tab_1214, ops=[body], sheets=sheets + [])
    resp = json.loads(r3['r'][-1])
    G.check('앱 예약 추가 — 은광학교+목포도 관내로 저장',
            resp.get('ok') is True and (resp.get('vals') or ['', ''])[1] == '관내', resp)

    print('\n결과: %d 통과 / %d 실패' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
