#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지난달력 백업 시험 (v48, 2026-12-22) — dukpy + 가짜 SpreadsheetApp

검사하는 것
  · syncPastCalendarBackup_ : 오늘 이전 날짜 탭(일일 배차)과 지난 달의 월 달력 탭(11월·10월)을
    '지난달력 백업' 시트로 탭 통째 복사 → 글자까지 같은지 확인 → 본 시트에서 삭제.
  · 오늘(12/22) 탭·이번 달 달력(12월달력)·앞 날짜 달력(27년 01월)·예약현황·사본·공휴일 탭은 그대로 둔다.
  · '백업요약' 탭: 지난 달력 일정·예약·배차·전달사항을 날짜 오름차순으로, 같은 줄은 한 번만.
  · '탭목록' 탭: 복사한 탭 이름·유형·기간·행수·원본삭제 여부.
  · 두 번째 실행은 멱등(복사 0·삭제 0·요약 추가 0).
  · 옮긴 뒤에도 admin_past · admin_search · ride_stats 가 백업 시트의 지난 날짜 탭을 읽는다.
  · tabNames/tabGrid 가 백업 시트의 지난 달 달력 탭을 읽는다(달력 화면·월간 통계 유지).
  · reserveHidePastRows() 가 지난달력 백업을 함께 부른다(하루 한 번 캐시).

    python3 tools/test_past_cal_backup.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-22'
G.TAB = '12/22'


def note(text):
    """O열(15번째 칸)에 전달사항을 넣은 18칸짜리 줄"""
    row = [''] * 18
    row[14] = text
    return row


TODAY_GRID = [
    ['12월 22일 (화)', '', '', '', '', '', '', '', '', '', '', '', '', '', '12월  22일  (화)'],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착'],
    ['김광자', '9:00', '해남', '지회', '박평동', '10:00', '평동', '복지관', '장금자', '11:00', '지회', '해남'],
    note('12/23(수) 강현수 09:00 지회 - 광주조대병원'),
]

GRID_16 = [
    ['12월 16일 (수)'] + [''] * 13 + ['12월  16일  (수)'],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착'],
    ['김금숙', '9:10', '주공 2차 - 우체국', '', '박찬영', '9:05', '평동 - 복지관', '', '전예은', '8:10', '구교 공간 - 영암 은광', ''],
    ['김금숙', '9:30', '우체국 - 우리 병원', '', '', '', '', '', '', '', '', ''],
    note('(월,금) 박일수 10시,15:40 화산 월호-우리병원'),
    note('12.14-3439 / 12.16-5988 / 12.18-3439'),
]

GRID_17 = [
    ['12월 17일 (목)'] + [''] * 13 + ['12월  17일  (목)'],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착'],
    ['박찬영', '9:05', '취소', '', '김형주', '9:00', '건강검진', '', '', '', '', ''],
    note('12/18(금) 송철섭 09:40 현산 - 우리병원 (재가)'),
]

DEC_CAL = [
    [],
    ['2026년 12월 일정 및 예약 현황표'],
    ['연도', '2026', '월', '12'],
    [],
    ['일', '월', '화', '수', '목', '금', '토'],
    ['', '', '1', '2', '3', '4', '5'],
    ['', '', '', '', '박대리 건강검진 오전 예정', '', ''],
    ['6', '7', '8', '9', '10', '11', '12'],
    ['', '박대리 연차', '체육회 송년의 밤', '', '', '', ''],
    ['', '', '카멜리아웨딩홀 5시30분', '', '', '', ''],
    ['13', '14', '15', '16', '17', '18', '19'],
    ['', '', '', '', '', '박대리 연차', ''],
    ['20', '21', '22', '23', '24', '25 크리스마스', '26'],
    ['', '/', '전남지부 행운권 라이브', '', '', '', ''],
    ['27', '28', '29', '30', '31'],
    ['', '박대리 연차', '', '', '김재성연차', '', ''],
]

NOV_CAL = [
    [],
    ['2026년 11월 일정 및 예약 현황표'],
    ['연도', '2026', '월', '11'],
    [],
    ['일', '월', '화', '수', '목', '금', '토'],
    ['1', '2', '3', '4', '5', '6', '7'],
    ['', '박대리 연차', '점자의 날', '김팀장 연차', '', '', ''],
    ['8', '9', '10', '11', '12', '13', '14'],
    ['', '', '', '', '', '김재성', ''],
    ['15', '16', '17', '18', '19', '20', '21'],
    ['', '', '해외연수', '해외연수', '해외연수', '해외연수', ''],
    ['22', '23', '24', '25', '26', '27', '28'],
    ['', '', '', '', '', '박대리 연차', ''],
    ['29', '30'],
    ['', '김주임 연차'],
]

OCT_CAL = [
    [],
    ['2026년 10월 일정 및 예약 현황표'],
    ['연도', '2026', '월', '10'],
    [],
    ['일', '월', '화', '수', '목', '금', '토'],
    ['', '', '', '', '1', '2', '3 개천절'],
    ['4', '5 대체공휴일(개천절)', '6', '7', '8', '9 한글날', '10'],
    ['11', '12', '13', '14', '15', '16', '17'],
    ['', '박대리 연차', '', '중앙회 방문', '', '', ''],
    ['18', '19', '20', '21', '22', '23', '24'],
    ['25', '26', '27', '28', '29', '30', '31'],
]

JAN_GRID = [
    [],
    ['2027년 1월 일정 및 예약 현황표'],
    ['연도', '2027', '월', '1'],
    [],
    ['일', '월', '화', '수', '목', '금', '토'],
    ['', '', '', '', '', '1 신정', '2'],
    ['3', '4', '5', '6', '7', '8', '9'],
    ['', '박대리 연차', '', '', '', '', ''],
]

RESERVE_GRID = [
    ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태'],
    ['2026-12-18', '장거리', '9:30', '김일호', '문내외암길44', '광주보훈병원', '미정', '재가', '예약'],
    ['2026-12-21', '장거리', '9:30', '박현자', '현산', '목포치과', '미정', '', '예약'],
    ['2026-12-22', '관내', '9:00', '김광자', '해남', '지회', '3329', '', '배차완료'],
    ['2027-01-05', '장거리', '10:00', '홍길동', '해남', '광주', '미정', '', '예약'],
]

GS = open(os.path.join(ROOT, 'apps-script.gs'), encoding='utf-8').read()

PRE = r"""
var __BK_SHEETS = [], __PB_SHEETS = [];
function __mkInBook(list, name, rows) { var s = __mkSheet(name, rows, []); delete __SHEETS[name]; list.push(s); return s; }
function __mkBookStub(list, id) {
  return {
    __isStub: true,
    __add: function (ns) { try { delete __SHEETS[ns.getName()]; } catch (e) {} list.push(ns); },
    getSheets: function () { return list.slice(); },
    getSheetByName: function (n) { for (var i = 0; i < list.length; i++) if (list[i].getName() === n) return list[i]; return null; },
    insertSheet: function (n) { var ns = __mkSheet(n, [], []); delete __SHEETS[n]; list.push(ns); return ns; },
    deleteSheet: function (sh) { for (var i = 0; i < list.length; i++) if (list[i] === sh) { list.splice(i, 1); break; } },
    getId: function () { return id; },
    getUrl: function () { return 'https://docs.google.com/spreadsheets/d/' + id + '/edit'; }
  };
}
var __BK_BOOK = __mkBookStub(__BK_SHEETS, 'BACKUPID');
var __PB_BOOK = __mkBookStub(__PB_SHEETS, 'PASTBOOKID');
SpreadsheetApp.openById = function (id) {
  if (id === 'BACKUPID') return __BK_BOOK;
  if (id === 'PASTBOOKID') return __PB_BOOK;
  return __SHARED_BOOK;
};
__PROPS['pastcal.backup.v1'] = 'BACKUPID';
__PROPS['past.sheet.v1'] = 'PASTBOOKID';
__mkInBook(__BK_SHEETS, '백업요약', [['날짜', '요일', '구분', '내용/이름', '세부내용', '출처탭', '백업일시']]);
__mkInBook(__BK_SHEETS, '탭목록', [['탭이름', '유형', '기간', '행수', '열수', '내용해시', '원본삭제', '백업일시']]);
__mkInBook(__PB_SHEETS, '시트1', [['지난스케줄(앱연동)']]);
"""


def main():
    check = G.check
    gets = [
        # 0) 첫 실행 — 복사·삭제·요약
        "__G.push(JSON.stringify(syncPastCalendarBackup_({force:true, actor:'시험'})));",
        # 1) 본 시트 탭 목록 (삭제 뒤)
        "__G.push(JSON.stringify(__SHARED_BOOK.getSheets().map(function(s){return s.getName();}).sort()));",
        # 2) 백업 시트 탭 목록과 내용
        "__G.push(JSON.stringify(__BK_SHEETS.map(function(s){return {n:s.getName(), grid:s.getDataRange().getDisplayValues()};})));",
        # 3) 요약 탭 (헤더 + 줄들)
        "__G.push(JSON.stringify(__BK_BOOK.getSheetByName('백업요약').getDataRange().getDisplayValues()));",
        # 4) 탭목록 탭
        "__G.push(JSON.stringify(__BK_BOOK.getSheetByName('탭목록').getDataRange().getDisplayValues()));",
        # 5) 두 번째 실행 — 멱등
        "__G.push(JSON.stringify(syncPastCalendarBackup_({force:true, actor:'시험'})));",
        # 6) 탭 목록(doGet tabs) — 지난 달 달력 탭(백업)이 올라오고, 지난 날짜 탭은 안 올라온다
        {'action': 'tabs'},
        # 7) read — 백업 시트의 지난 달 달력 탭을 읽는다
        {'action': 'read', 'tab': '11월달력'},
        # 8) admin_past 목록
        {'action': 'admin_past', 'auth': G.ADMIN_TOKEN},
        # 9) admin_past 하루 — 백업 탭에서
        {'action': 'admin_past', 'date': '2026-12-16', 'auth': G.ADMIN_TOKEN},
        # 10) admin_search — 백업 탭의 배차 찾기
        {'action': 'admin_search', 'q': '김금숙', 'auth': G.ADMIN_TOKEN},
        # 11) ride_stats — 백업 탭의 배차가 들어간다
        {'action': 'ride_stats', 'auth': G.TOKEN},
        # 12) dateTabAnywhere_ — 백업 시트에서 찾는다
        "__G.push(JSON.stringify((function(){ var h = dateTabAnywhere_('2026-12-16'); return h ? {name: h.name} : null; })()));",
        # 13) reserveHidePastRows() — 지난달력 백업을 함께 부른다(오늘 이미 했으니 cached)
        "__G.push(JSON.stringify(reserveHidePastRows()));",
    ]
    sheets = [
        ('12-16', GRID_16),
        ('12/17', GRID_17),
        ('11월달력', NOV_CAL),
        ('10월달력', OCT_CAL),
        ('예약현황', RESERVE_GRID),
    ]
    r = G.block(TODAY_GRID, gets=gets, sheets=sheets, cal=DEC_CAL, jan=JAN_GRID, pre=PRE)
    g = r['g']

    def J(x):
        return json.loads(x) if isinstance(x, str) else x

    res = J(g[0])
    check('첫 실행 ok', res.get('ok') is True, res.get('error'))
    check('지난 일일 탭 2개 + 지난 달 달력 2개를 복사', sorted(res.get('copied') or []) == ['10월달력', '11월달력', '12-16', '12/17'], res.get('copied'))
    check('같은 4개를 본 시트에서 삭제', sorted(res.get('deleted') or []) == ['10월달력', '11월달력', '12-16', '12/17'], res.get('deleted'))
    check('오늘(12/22) 탭은 남긴다', '12/22' in (res.get('kept') or []), res.get('kept'))
    check('실패 없음', not (res.get('failed') or []), res.get('failed'))
    check('요약이 추가됐다', (res.get('summary') or {}).get('added', 0) > 10, res.get('summary'))

    tabs1 = J(g[1])
    check('본 시트에서 지난 탭 4개가 사라졌다', not any(x in tabs1 for x in ('12-16', '12/17', '11월달력', '10월달력')), tabs1)
    check('본 시트에 오늘 탭·12월달력·27년 01월·예약현황이 남는다',
          all(x in tabs1 for x in ('12/22', '12월달력', '27년 01월', '예약현황')), tabs1)

    bk = {x['n']: x['grid'] for x in J(g[2])}
    check('백업 시트에 12-16·12/17·11월달력·10월달력 탭이 생겼다',
          all(x in bk for x in ('12-16', '12/17', '11월달력', '10월달력')), list(bk.keys()))
    check('백업 12-16 내용이 원본과 글자까지 같다', bk.get('12-16') == GRID_16, str(bk.get('12-16'))[:120])
    check('백업 11월달력 내용이 원본과 글자까지 같다', bk.get('11월달력') == NOV_CAL, str(bk.get('11월달력'))[:120])
    check('백업 10월달력 내용이 원본과 글자까지 같다', bk.get('10월달력') == OCT_CAL, str(bk.get('10월달력'))[:120])
    check('백업 시트에 공휴일 탭(월 달력 수식용)이 같게 있다', bk.get('공휴일') == [['날짜', '이름']], bk.get('공휴일'))

    summ = J(g[3])
    check('백업요약 머리줄', summ[0] == ['날짜', '요일', '구분', '내용/이름', '세부내용', '출처탭', '백업일시'], summ[0])
    rows = summ[1:]
    dates = [x[0] for x in rows]
    check('백업요약 날짜 오름차순', dates == sorted(dates), dates[:8])
    keys = [x[0] + '|' + x[2] + '|' + x[3] + '|' + x[4] for x in rows]
    check('백업요약 중복 없음', len(keys) == len(set(keys)), len(keys) - len(set(keys)))
    check('오늘 이후 날짜는 없다', all(d < '2026-12-22' for d in dates), [d for d in dates if d >= '2026-12-22'][:5])

    def has_row(pred):
        return any(pred(x) for x in rows)

    check('달력 연차(12-07 박대리 연차)', has_row(lambda x: x[0] == '2026-12-07' and x[2] == '연차' and x[3] == '박대리 연차' and x[5] == '12월달력'))
    check('달력 회사일정(12-08 체육회 송년의 밤)', has_row(lambda x: x[0] == '2026-12-08' and x[2] == '회사일정' and x[3] == '체육회 송년의 밤'))
    check('달력 기타(12-21 /)', has_row(lambda x: x[0] == '2026-12-21' and x[2] == '기타' and x[3] == '/'))
    check('달력 출장·교육(11-17 해외연수)', has_row(lambda x: x[0] == '2026-11-17' and x[2] == '출장·교육' and x[3] == '해외연수' and x[5] == '11월달력'))
    check('달력 연차(10-12 박대리 연차)', has_row(lambda x: x[0] == '2026-10-12' and x[2] == '연차' and x[3] == '박대리 연차' and x[5] == '10월달력'))
    check('예약현황 지난 예약(12-18 김일호)', has_row(lambda x: x[0] == '2026-12-18' and x[2] == '예약' and x[3] == '김일호' and '장거리' in x[4] and x[5] == '예약현황'))
    check('예약현황 오늘·앞날 예약은 없다', not has_row(lambda x: x[0] >= '2026-12-22' and x[2] == '예약'))
    check('일일 탭 배차(12-16 김금숙 9:10)', has_row(lambda x: x[0] == '2026-12-16' and x[2] == '배차' and x[3] == '김금숙' and '3329' in x[4] and '9:10' in x[4] and x[5] == '12-16'))
    check('일일 탭 취소 배차(12-17 박찬영 취소)', has_row(lambda x: x[0] == '2026-12-17' and x[2] == '배차' and x[3] == '박찬영' and '취소' in x[4]))
    check('일일 탭 전달사항(12-16 박일수)', has_row(lambda x: x[0] == '2026-12-16' and x[2] == '전달사항' and '박일수' in x[3] and x[5] == '12-16'))
    check('일일 탭 장거리표', has_row(lambda x: x[0] == '2026-12-16' and x[2] == '장거리표'))
    check('제목 줄(12월 16일)은 전달사항에 없다', not has_row(lambda x: x[2] == '전달사항' and x[3].startswith('12월')))

    idx = J(g[4])
    check('탭목록 머리줄', idx[0] == ['탭이름', '유형', '기간', '행수', '열수', '내용해시', '원본삭제', '백업일시'], idx[0])
    idxd = {x[0]: x for x in idx[1:]}
    check('탭목록에 4개 탭', set(idxd.keys()) == {'12-16', '12/17', '11월달력', '10월달력'}, list(idxd.keys()))
    check('탭목록 12-16 유형·기간·원본삭제', idxd.get('12-16', [''] * 8)[1:3] == ['일일배차', '2026-12-16'] and idxd['12-16'][6] == '삭제', idxd.get('12-16'))
    check('탭목록 11월달력 유형·기간', idxd.get('11월달력', [''] * 8)[1:3] == ['월달력', '2026-11'] and idxd['11월달력'][6] == '삭제', idxd.get('11월달력'))
    check('탭목록 행수 = 12-16 줄 수', int(idxd.get('12-16', [0] * 8)[3] or 0) == len(GRID_16), idxd.get('12-16'))

    res2 = J(g[5])
    check('두 번째 실행 — 복사 0', (res2.get('copied') or []) == [], res2.get('copied'))
    check('두 번째 실행 — 삭제 0·요약 추가 0 (할 일이 없다)', (res2.get('deleted') or []) == [] and (res2.get('summary') or {}).get('added', 0) == 0, res2.get('summary'))

    tb = J(g[6])
    tl = tb.get('tabs') or []
    check('tabs 에 지난 달 달력(백업)이 올라온다', '11월달력' in tl and '10월달력' in tl, tl)
    check('tabs 에 지난 날짜 탭(백업)은 없다', '12-16' not in tl and '12/17' not in tl, tl)
    check('tabs 에 오늘 탭·12월달력이 있다', '12/22' in tl and '12월달력' in tl, tl)

    rd = g[7] if isinstance(g[7], str) else ''
    check('read 11월달력 — 백업 시트에서 CSV 로 읽는다', '2026년 11월' in rd and '해외연수' in rd, rd[:80])

    ap = J(g[8])
    byd = {d['d']: d for d in (ap.get('dates') or [])}
    check('admin_past 목록에 12-16 이 archive 로 나온다', byd.get('2026-12-16', {}).get('source') == 'archive', byd.get('2026-12-16'))
    check('admin_past 목록에 12-17 도 archive', byd.get('2026-12-17', {}).get('source') == 'archive', byd.get('2026-12-17'))

    apd = J(g[9])
    check('admin_past 12-16 하루 — found·archive', apd.get('found') is True and apd.get('source') == 'archive', apd.get('source'))
    check('admin_past 12-16 CSV 에 김금숙', '김금숙' in str(apd.get('csv')), str(apd.get('csv'))[:80])

    sr = J(g[10])
    items = sr.get('items') or []
    check('admin_search 김금숙 — 지난 날짜 탭에서 찾는다', any(i[0] == '2026-12-16' and i[3] == '김금숙' and i[5] in ('snap', 'archive') for i in items), items[:3])

    rs = J(g[11])
    check('ride_stats 에 백업 탭 배차(김금숙)가 들어간다', '김금숙' in (rs.get('people') or {}), list((rs.get('people') or {}).keys())[:6])

    da = J(g[12]) or {}
    check('dateTabAnywhere_(12-16) → 백업 탭', da.get('name') == '12-16', da)

    hid = J(g[13]) or {}
    check('reserveHidePastRows() 가 지난달력 백업을 함께 부른다', isinstance(hid.get('pastCalBackup'), dict) and hid['pastCalBackup'].get('ok') is True, str(hid.get('pastCalBackup'))[:120])

    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
