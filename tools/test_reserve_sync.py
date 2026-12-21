#!/usr/bin/env python3
"""예약현황 ↔ 최신 일일 탭 O~R열 100% 단일 기준 동기화 시험 (v47, 2026-12-21) — dukpy + 가짜 SpreadsheetApp

실제 2026-12-21 시트 상태(12/21·12/22 탭 O~R, 예약현황 20줄)를 그대로 옮겨 확인한다.
  · 12/21 O21 `1/6(수) 박현자 09:30 …` → 예약현황 `10:30` 이 `09:30` 으로 고쳐진다(시간 변경).
  · 12/21 O~R에 없는 앞으로의 5줄(양기호 1/11·1/14 가예약, 윤은혜 1/6·1/13, 은광학교 08:00)이 지워진다.
  · 12/21 O26 `1/20(수) 김석09:00 …` (이름·시간 붙여쓰기) 가 그대로 파싱된다.
  · 지난 날짜 탭(12-16·12/17·12/18)의 옛 메모(양기호 1/11·1/14, 08:00 은광학교)는 기준에서 빠진다.
  · 오늘·지난 날짜 줄과 상태가 '예약'이 아닌 줄(배차완료·취소)은 지우지 않는다(보호).
  · 오늘 이후 탭(12/22)에 같은 사람 노트가 있으면 더 새 탭의 노트가 이긴다.
  · 노트를 새로 적으면 추가, 시간을 바꾸면 수정, 지우면 삭제 — 각각 즉시.
  · 바뀐 게 있으면 readCacheBust_ 로 읽기 캐시 세대(read.gen)가 바뀐다.
  · 앱에서 지운 줄(reserveApply del)은 같은 메모가 시트에 남아 있는 동안 되살아나지 않는다.

    python3 tools/test_reserve_sync.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-21'

HEAD = ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태']

# 2026-12-21 아침 실시트 예약현황 (A~I)
RES_ROWS = [
    ['2027-01-20', '장거리', '9:00', '김석', '해남평동', '광주전대병원', '미정', '', '예약'],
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
    ['2027-01-06', '관내', '8:00', '은광학교', '은광학교', '목포평화광장→해남', '미정', '14:00 목포평화광장-해남', '예약'],
    ['2026-12-24', '장거리', '13:00', '김정남', '해남', '광주조대병원', '미정', '', '예약'],
    ['2026-12-18', '관내', '14:00', '전예은,김성님', '은광학교', '해남우리병원', '미정', '', '예약'],
    ['2027-01-06', '장거리', '14:00', '전예은,김성님', '목포평화광장', '해남', '미정', '', '예약'],
    ['2027-01-06', '장거리', '10:30', '박현자', '현산', '목포치과', '미정', '재가', '예약'],
    ['2027-01-06', '관내', '9:00', '윤은혜', '사무실', '전대', '미정', '', '예약'],
    ['2027-01-13', '관내', '9:00', '윤은혜', '', '', '미정', '', '예약'],
    ['2027-01-13', '장거리', '13:00', '양기호', '지회', '화순전대병원', '미정', '편도', '예약'],
]

# 12/21 탭 O~R열 (실제 값)
NOTES_1221 = {
    3: '12월  21일  (월)',
    4: '(월,금) 박일수 10시,15:40 화산 월호-우리병원',
    5: '(매일) 박찬영 오후 13:05 복지관 - 집',
    6: '1/4(월)까지  은광학교 이용(1/6방학)',
    7: '손춘남 (입원)',
    8: '1/6(수) 08:10,08:20 전예은,김성님 - 은광학교',
    16: '12.14-3439 / 12.16-5988 / 12.18-3439',
    17: '12/23(수) 강현수 09:00 지회 - 광주조대병원',
    18: '12/24(목) 김정남 13:00 해남 - 광주조대병원',
    19: '1/4(월) 김계선 10:00 해남 - 광주시립요양원',
    20: '1/6(수) 전예은,김성님 14:00 목포평화광장 - 해남',
    21: '1/6(수) 박현자 09:30 현산 - 목포치과 (재가)',
    22: '1/11(월) 홍영묘 09:10 해남 - 광주밝은안과',
    23: '1/13(수) 양기호 13:00 지회 - 화순전대병원 (편도)',
    24: '1/18(월) 정석기 12:30 해남 - 광주조대병원',
    25: '1/19(화) 임상옥 13:00 해남내사 - 광주보라안과',
    26: '1/20(수) 김석09:00 해남평동 - 광주전대병원',
    29: '연차사항 12월23일 12월28일 12월30일 12월31일',
    30: '1월11일',
}

# 지난 날짜 탭(12-16·12/17·12/18)의 옛 메모 — 기준에 쓰이면 안 된다
NOTES_OLD = {
    8: '1/6(수) 08:00은광학교 14:00목포평화광장-해남',
    17: '12/23(수) 강현수 09:00 지회 - 광주조대병원',
    24: '1/11(월) 양기호 08:30 지회 - 화순전대병원',
    25: '1/14(목) 양기호 10:30 지회 - 화순전대병원',
    26: '1/18(월) 정석기 12:30 해남 - 광주조대병원',
    27: '1/19(화) 임상옥 13:00 해남내사 - 광주보라안과',
    28: '1/20(수) 김석09:00 해남평동 - 광주전대병원',
}


def note_grid(notes, title=''):
    rows = [[''] * 19 for _ in range(max(list(notes) + [1]))]
    if title:
        rows[0][0] = title
    for r, v in notes.items():
        rows[r - 1][14] = v
    return rows


def sheet_rows(grid):
    return [r for r in grid[1:] if r and any(str(c).strip() for c in r[:9])]


def main():
    check = G.check
    base_sheets = [
        ('예약현황', [HEAD] + [r[:] for r in RES_ROWS]),
        ('12/22', note_grid(NOTES_1221, '12월 22일 (화)')),
        ('12-16', note_grid(NOTES_OLD, '12월 16일 (수)')),
        ('12/17', note_grid(NOTES_OLD, '12월 17일 (목)')),
        ('12/18', note_grid(NOTES_OLD, '12월 18일 (금)')),
    ]

    # ── 1) 실제 12/21 상태 그대로 동기화 ─────────────────────────────
    r = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=base_sheets,
        pre=("__mkSheet('12/21', %s, []);\nvar __T = {};\n"
             "__T.parseKim = reserveNoteParse_('1/20(수) 김석09:00 해남평동 - 광주전대병원');\n"
             "__T.parseEung = reserveNoteParse_('1/6(수) 08:10,08:20 전예은,김성님 - 은광학교');\n")
            % G.js(note_grid(NOTES_1221, '12월 21일 (월)')),
        extra="__CACHE['read.gen'] = 'OLDO';\n__G.push(JSON.stringify(reserveSyncNow('시험')));\n"
              "__T.gen = __CACHE['read.gen'];\n__T.sheet = __SHEETS['예약현황'].grid;\n"
              "__G.push(JSON.stringify(__T));\n",
    )
    sync = json.loads(r['g'][0])
    T = json.loads(r['g'][1])
    grid = T['sheet']
    rows = sheet_rows(grid)

    check('동기화 성공', sync.get('ok') is True, sync)
    check('삭제 5건 — 양기호 2·윤은혜 2·은광학교 08:00', sync.get('deleted') == 5, sync)
    check('수정 1건 — 박현자 시간', sync.get('updated') == 1, sync)
    check('추가 0건', sync.get('added') == 0, sync)

    def find(name, date=None, time=None):
        out = []
        for x in rows:
            if x[3] != name:
                continue
            if date and x[0] != date:
                continue
            if time and x[2] != time:
                continue
            out.append(x)
        return out

    check('김석09:00 파싱 — 이름 김석 · 시간 09:00', T['parseKim'] and T['parseKim']['name'] == '김석'
          and T['parseKim']['time'] == '09:00', T['parseKim'])
    check('O8 은광학교 줄은 예약으로 파싱하지 않는다(현행 그대로)', T['parseEung'] is None, T['parseEung'])
    check('1/6 박현자 시간이 09:30 으로 고쳐졌다', any(x[2] == '09:30' for x in find('박현자', '2027-01-06')), find('박현자', '2027-01-06'))
    check('1/6 박현자 10:30 줄은 없다', not any(x[2] == '10:30' for x in find('박현자', '2027-01-06')), find('박현자', '2027-01-06'))
    check('1/11 양기호(가예약) 삭제', not find('양기호', '2027-01-11'), find('양기호'))
    check('1/14 양기호(가예약) 삭제', not find('양기호', '2027-01-14'), find('양기호'))
    check('1/13 양기호 13:00 은 남는다', len(find('양기호', '2027-01-13')) == 1, find('양기호'))
    check('1/6 윤은혜 삭제', not find('윤은혜', '2027-01-06'), find('윤은혜'))
    check('1/13 윤은혜 삭제', not find('윤은혜', '2027-01-13'), find('윤은혜'))
    check('1/6 은광학교 08:00 삭제', not find('은광학교'), find('은광학교'))
    check('1/20 김석 09:00 줄은 남는다', any(x[2] in ('9:00', '09:00') for x in find('김석', '2027-01-20')), find('김석'))
    check('1/11 홍영묘 남음(비고 가예약 유지)', len(find('홍영묘', '2027-01-11')) == 1 and find('홍영묘', '2027-01-11')[0][7] == '가예약', find('홍영묘'))
    check('1/18 정석기 남음', len(find('정석기', '2027-01-18')) == 1, find('정석기'))
    check('오늘(12/21) 박현자·김세진 줄은 보존', len(find('박현자', '2026-12-21')) == 1 and len(find('김세진', '2026-12-21')) == 1, rows[:6])
    check('지난(12/18) 김일호·송철섭·전예은 줄은 보존',
          len(find('김일호', '2026-12-18')) == 1 and len(find('송철섭', '2026-12-18')) == 1
          and len(find('전예은,김성님', '2026-12-18')) == 1, rows)
    check('최종 줄 수 — 머리 + 15줄', len(rows) == 15 and len(grid) >= 16, len(rows))
    check('바뀐 게 있으면 읽기 캐시 세대가 바뀐다', T['gen'] != 'OLDO', T['gen'])

    # 다시 돌리면 아무것도 안 바뀐다(멱등)
    r2 = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + rows), ('12/22', note_grid(NOTES_1221, '12월 22일 (화)')),
                ('12-16', note_grid(NOTES_OLD, '12월 16일 (수)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(NOTES_1221, '12월 21일 (월)')),
        extra="__CACHE['read.gen'] = 'OLDO';\n__G.push(JSON.stringify(reserveSyncNow('시험')));\n"
              "__G.push(String(__CACHE['read.gen'] === 'OLDO'));\n",
    )
    s2 = json.loads(r2['g'][0])
    check('멱등 — 두 번째 동기화는 추가·수정·삭제 0', s2.get('added') == 0 and s2.get('updated') == 0 and s2.get('deleted') == 0, s2)
    check('변경이 없으면 캐시 세대도 그대로', r2['g'][1] == 'true', r2['g'][1])

    # ── 2) 추가 / 시간수정 / 삭제 가 즉시 반영 ────────────────────────
    notes_changed = dict(NOTES_1221)
    notes_changed[26] = '1/20(수) 김석10:00 해남평동 - 광주전대병원'     # 시간 변경
    notes_changed[28] = '1/25(월) 새예약 09:00 해남 - 광주조대병원'      # 새 예약
    notes_changed[22] = ''                                            # 홍영묘 노트 삭제
    r3 = G.block(
        note_grid(notes_changed, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + rows), ('12/22', note_grid(notes_changed, '12월 22일 (화)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(notes_changed, '12월 21일 (월)')),
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n__G.push(JSON.stringify(__SHEETS['예약현황'].grid));\n",
    )
    s3 = json.loads(r3['g'][0])
    g3 = json.loads(r3['g'][1])
    r3rows = sheet_rows(g3)
    check('노트 한 줄 변경으로 추가·수정·삭제가 함께 맞는다',
          s3.get('added') == 1 and s3.get('updated') == 1 and s3.get('deleted') == 1, s3)
    check('1/20 김석 시간이 10:00 으로 바뀐다', any(x[3] == '김석' and x[2] == '10:00' for x in r3rows), [x for x in r3rows if x[3] == '김석'])
    check('1/25 새예약이 들어온다', any(x[0] == '2027-01-25' and x[3] == '새예약' for x in r3rows), r3rows[-2:])
    check('1/11 홍영묘 줄은 지워진다', not any(x[3] == '홍영묘' for x in r3rows), [x for x in r3rows if x[3] == '홍영묘'])

    # ── 3) 상태 보호 — 배차완료·취소 줄은 기준에 없어도 지우지 않는다 ──
    prot = [r[:] for r in rows]
    prot.append(['2027-02-01', '장거리', '09:00', '배차된사람', '해남', '광주', '3329', '', '배차완료'])
    prot.append(['2027-02-02', '관내', '09:00', '취소된사람', '해남', '우리병원', '미정', '', '취소'])
    r4 = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + prot), ('12/22', note_grid(NOTES_1221, '12월 22일 (화)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(NOTES_1221, '12월 21일 (월)')),
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n__G.push(JSON.stringify(__SHEETS['예약현황'].grid));\n",
    )
    s4 = json.loads(r4['g'][0])
    g4 = json.loads(r4['g'][1])
    n4 = [x[3] for x in sheet_rows(g4) if x[3] in ('배차된사람', '취소된사람')]
    check('배차완료·취소 줄은 보호(삭제 0)', s4.get('deleted') == 0 and sorted(n4) == ['배차된사람', '취소된사람'], (s4, n4))

    # ── 4) 오늘 이후 탭에 같은 사람 노트가 있으면 더 새 탭(12/22) 노트가 이긴다 ──
    n21 = dict(NOTES_1221); n21[21] = '1/6(수) 박현자 09:30 현산 - 목포치과 (재가)'
    n22 = dict(NOTES_1221); n22[21] = '1/6(수) 박현자 11:00 현산 - 목포치과 (재가)'
    r5 = G.block(
        note_grid(n21, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + RES_ROWS), ('12/22', note_grid(n22, '12월 22일 (화)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(n21, '12월 21일 (월)')),
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n__G.push(JSON.stringify(__SHEETS['예약현황'].grid));\n",
    )
    g5 = json.loads(r5['g'][1])
    check('같은 노트가 두 탭에 다르면 더 새 탭(12/22)의 시간(11:00)을 쓴다',
          any(x[3] == '박현자' and x[0] == '2027-01-06' and x[2] == '11:00' for x in sheet_rows(g5)),
          [x for x in sheet_rows(g5) if x[3] == '박현자'])

    # ── 5) 지난 날짜 탭의 옛 메모는 되살리지 않는다 ──────────────────
    r6 = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + rows), ('12-16', note_grid(NOTES_OLD, '12월 16일 (수)')),
                ('12/17', note_grid(NOTES_OLD, '12월 17일 (목)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(NOTES_1221, '12월 21일 (월)')),
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n",
    )
    s6 = json.loads(r6['g'][0])
    check('옛 탭(12-16·12/17)의 양기호·은광 옛 메모는 기준이 아니다(추가 0)', s6.get('added') == 0, s6)

    # ── 6) 오늘 이후 탭에 예약 메모가 없으면 가장 최근 지난 일일 탭 하나를 본다 ──
    r7 = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + rows), ('12/22', [['', '', '']]), ('12/21', note_grid(NOTES_1221, '12월 21일 (월)'))],
        pre='',
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n",
    )
    s7 = json.loads(r7['g'][0])
    # 12/21 이 오늘(<= today) 이고 메모가 있으니 그것을 기준으로 쓴다 → 변화 없음
    check('오늘 탭이 있으면 오늘 탭 메모가 기준(변화 0)', s7.get('added') == 0 and s7.get('deleted') == 0, s7)

    # ── 7) 앱에서 지운 줄은 같은 메모가 남아 있는 동안 되살아나지 않는다 ──
    r8 = G.block(
        note_grid(NOTES_1221, '12월 21일 (월)'),
        sheets=[('예약현황', [HEAD] + rows), ('12/22', note_grid(NOTES_1221, '12월 22일 (화)'))],
        pre="__mkSheet('12/21', %s, []);\n" % G.js(note_grid(NOTES_1221, '12월 21일 (월)')),
        ops=[{'auth': G.TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'del',
              'matchDate': '2027-01-04', 'matchTime': '10:00', 'matchName': '김계선', 'actor': '관리자'}],
        extra="__G.push(JSON.stringify(reserveSyncNow('시험')));\n"
              "__G.push(JSON.stringify(__SHEETS['예약현황'].grid));\n"
              "var __p = PropertiesService.getScriptProperties().getProperty('reserve.appdel.v1');\n"
              "__G.push(String(__p));\n",
    )
    s8 = json.loads(r8['g'][0])
    g8 = json.loads(r8['g'][1])
    check('앱에서 지운 김계선 줄은 노트가 그대로인 동안 다시 붙지 않는다(추가 0)',
          s8.get('added') == 0 and not any(x[3] == '김계선' for x in sheet_rows(g8)), s8)
    check('앱 삭제 표(reserve.appdel.v1)에 남는다', '2027-01-04|김계선|10:00' in (r8['g'][2] or ''), r8['g'][2])

    print('\n결과: %d 통과 / %d 실패' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
