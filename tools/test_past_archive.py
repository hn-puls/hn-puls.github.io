#!/usr/bin/env python3
"""지난스케줄(앱연동) 이관·열람 시험 (v39, 2026-12-18) — dukpy + 가짜 SpreadsheetApp

검사하는 것
  · migratePastDateTabs_ : 7일 넘은 지난 날짜 탭만 보관 시트로 옮기고(내용 글자까지 같은지 확인 뒤 삭제)
    최근 7일(오늘 포함)·달력·예약현황·사본 탭은 건드리지 않는다. 옮기기 전 스냅샷을 남긴다.
  · adminPast 목록·하루 조회가 보관 시트(source:'archive')까지 읽는다.
  · rideStats_ 가 보관 시트의 배차도 이용자별 통계에 넣는다(스냅샷이 없어도 탭을 직접 읽는다).
  · doPost adminExtra 성공 뒤 readCacheBust_ 가 돌아 탭 목록 캐시가 즉시 풀린다.
  · ?action=read_many 가 여러 탭을 한 번에 CSV 로 돌려준다.
  · ?action=push_rules 응답에 공휴일(holidays)이 실리고, dev 하트비트가 admin_devices 현황에 남는다.
  · ?action=admin_devices 는 관리자만(일반 직책 forbidden).

    python3 tools/test_past_archive.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-14'

GRID_TODAY = [
    ['12월 14일 (월)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]
GRID_OLD = [
    ['12월 5일 (토)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['옛날사람', '09:05', '북일', '터미널', '오래된분', '10:10', '화산', '우리병원', '지난이', '11:20', '옥동', '복지관', ''],
]
GRID_RECENT = [
    ['12월 10일 (목)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['최근사람', '09:15', '북일', '터미널', '최근분', '10:20', '화산', '우리병원', '보도분', '11:30', '옥동', '복지관', ''],
]

PRE = r'''
var __ARC_SHEETS = [];
var __ARC_BOOK = {
  __add: function (ns) {
    try { delete __SHEETS[ns.getName()]; } catch (e) {}
    __ARC_SHEETS.push(ns);
  },
  getSheets: function () { return __ARC_SHEETS.slice(); },
  getSheetByName: function (n) {
    for (var i = 0; i < __ARC_SHEETS.length; i++) if (__ARC_SHEETS[i].getName() === n) return __ARC_SHEETS[i];
    return null;
  },
  insertSheet: function (n) { var ns = __mkSheet(n, [], []); delete __SHEETS[n]; __ARC_SHEETS.push(ns); return ns; },
  deleteSheet: function (sh) {
    for (var i = 0; i < __ARC_SHEETS.length; i++) if (__ARC_SHEETS[i] === sh) { __ARC_SHEETS.splice(i, 1); break; }
  },
  setActiveSheet: function (sh) { return sh; },
  moveActiveSheet: function (i) {},
  getId: function () { return 'ARCHIVEID'; },
  getUrl: function () { return 'https://docs.google.com/spreadsheets/d/ARCHIVEID/edit'; }
};
SpreadsheetApp.openById = function (id) {
  if (id === 'ARCHIVEID') return __ARC_BOOK;
  return __SHARED_BOOK;
};
__PROPS['past.sheet.v1'] = 'ARCHIVEID';
'''


def main():
    check = G.check
    gets = [
        # 0) 이관 실행 (오래된 12-05 만 — 오늘 12-14 기준 최근 7일은 본 시트에)
        "__G.push(JSON.stringify(migratePastDateTabs_({ force: true })));",
        # 1) 본 시트 탭 목록 — 이관 뒤에는 12-05 가 없어야 한다
        "__G.push(JSON.stringify(__SHARED_BOOK.getSheets().map(function(s){return s.getName();})));",
        # 2) 보관 시트 탭 목록·내용
        "__G.push(JSON.stringify(__ARC_BOOK.getSheets().map(function(s){return {n:s.getName(), grid:s.getDataRange().getDisplayValues()};})));",
        # 3) 스냅샷 존재 확인
        "__G.push(JSON.stringify({snap: !!statSnapLoad('2026-12-05'), idx: statIndexLoad().dates}));",
        # 4) admin_past 목록 (관리자 토큰)
        {'action': 'admin_past', 'auth': G.ADMIN_TOKEN},
        # 5) admin_past 하루 (보관 시트에서)
        {'action': 'admin_past', 'date': '2026-12-05', 'auth': G.ADMIN_TOKEN},
        # 6) admin_past 일반 직책 — forbidden
        {'action': 'admin_past', 'auth': G.TOKEN},
        # 7) ride_stats — 보관 시트의 옛날사람이 포함되어야 한다
        {'action': 'ride_stats', 'auth': G.TOKEN},
        # 8) read_many — 두 탭을 한 번에
        {'action': 'read_many', 'tabs': '12-14|12-10', 'auth': G.TOKEN},
        # 9) 탭 목록 첫 호출
        {'action': 'tabs'},
        # 10) 탭 목록 두 번째 호출 — cached:true
        {'action': 'tabs'},
        # 11) 관리자 작업(past_archive, 옮길 것 없음 — 내부에서 캐시를 비우지 않는다) 성공 → doPost 가 readCacheBust_ 를 불러야 한다
        "__GS_NOW += 5000; __R.push(doPost({postData:{contents:" + G.js(json.dumps({
            'auth': G.ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'past_archive', 'actor': '관리자'})) + "}}).text);",
        # 12) 캐시가 풀린 뒤 탭 목록 — cached:true 가 아니어야 한다
        {'action': 'tabs'},
        # 13) push_rules — holidays 포함
        {'action': 'push_rules', 'auth': G.TOKEN, 'dev': 'testdev1', 'devk': 'apk', 'appv': '2.1.13', 'devlbl': '테스트폰'},
        # 14) admin_devices — testdev1 이 남아야 한다
        {'action': 'admin_devices', 'auth': G.ADMIN_TOKEN},
        # 15) admin_devices 일반 직책 — forbidden
        {'action': 'admin_devices', 'auth': G.TOKEN},
    ]
    # 시트: 메인 — 오늘(12-14)·최근(12-10)·오래됨(12-05)·달력·사본·예약현황
    cal = [
        ['', '', '', '', '', '', '', ''],
        ['', '', '', '', '', '', '', ''],
        ['', '', '', '', '', '', '', ''],
        ['', '', '', '', '', '', '', ''],
        ['', '일', '월', '화', '수', '목', '금', '토'],
        ['', '', 1, 2, 3, 4, 5, 6],
        ['', '', '', '', '', '', '', ''],
    ]
    sheets = [
        ('12-05', GRID_OLD),
        ('12-10', GRID_RECENT),
        ('12월달력', cal),
        ('복사용의 사본', cal),
        ('예약현황', [['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태']]),
    ]
    r = G.block(GRID_TODAY, gets=gets, sheets=sheets, pre=PRE)
    g = r['g']
    posts = r['r']

    mv = json.loads(g[0]) if isinstance(g[0], str) else g[0]
    check('오래된 12-05 만 이관됨', mv.get('ok') is True and mv.get('moved') == ['12-05'], mv.get('moved'))
    check('최근 7일(12-10·12-14)은 본 시트에 남음', sorted(mv.get('kept') or []) == ['12-10', '12-14'], mv.get('kept'))
    check('보관 기간 7일', mv.get('keepDays') == 7)

    main_tabs = json.loads(g[1]) if isinstance(g[1], str) else g[1]
    check('본 시트에서 12-05 탭이 사라짐', '12-05' not in main_tabs, main_tabs)
    check('본 시트에 달력·사본·예약현황은 그대로',
          all(x in main_tabs for x in ('12월달력', '복사용의 사본', '예약현황')), main_tabs)

    arc = json.loads(g[2]) if isinstance(g[2], str) else g[2]
    arcs = {x['n']: x['grid'] for x in arc}
    check('보관 시트에 12-05 탭이 생김', '12-05' in arcs, list(arcs.keys()))
    check('보관 시트 12-05 내용이 원본과 글자까지 같다', arcs.get('12-05') == GRID_OLD,
          str(arcs.get('12-05'))[:120])

    snap = json.loads(g[3]) if isinstance(g[3], str) else g[3]
    check('이관 전에 12-05 스냅샷을 남김', snap.get('snap') is True and '2026-12-05' in (snap.get('idx') or []), snap)

    lst = json.loads(g[4]) if isinstance(g[4], str) else g[4]
    by_d = {d['d']: d for d in (lst.get('dates') or [])}
    check('admin_past 목록에 보관 날짜가 archive 로 나온다',
          by_d.get('2026-12-05', {}).get('source') == 'archive' and by_d['2026-12-05'].get('runs') == 3,
          by_d.get('2026-12-05'))
    check('admin_past 목록에 최근 날짜(탭)도 그대로 있다', by_d.get('2026-12-10', {}).get('source') == 'tab', by_d.get('2026-12-10'))

    day = json.loads(g[5]) if isinstance(g[5], str) else g[5]
    check('admin_past 하루 — 보관 시트에서 찾음', day.get('found') is True and day.get('source') == 'archive', day.get('source'))
    check('admin_past 하루 CSV 에 옛날사람이 있다', '옛날사람' in str(day.get('csv')), str(day.get('csv'))[:100])

    forb = json.loads(g[6]) if isinstance(g[6], str) else g[6]
    check('admin_past 일반 직책은 forbidden', forb.get('error') == 'forbidden', forb)

    rs = json.loads(g[7]) if isinstance(g[7], str) else g[7]
    people = rs.get('people') or {}
    check('ride_stats 에 보관 시트 배차(옛날사람)가 들어간다', '옛날사람' in people, list(people.keys())[:6])
    check('ride_stats 에 최근 탭 배차(최근사람)도 들어간다', '최근사람' in people, list(people.keys())[:6])
    p_old = people.get('옛날사람') or {}
    check('옛날사람 기록 날짜가 2026-12-05', any(x.get('date') == '2026-12-05' for x in (p_old.get('history') or p_old.get('recent') or [])), p_old)

    rm = json.loads(g[8]) if isinstance(g[8], str) else g[8]
    rm_tabs = (rm or {}).get('tabs') or {}
    check('read_many 가 두 탭을 한 번에 준다', set(rm_tabs.keys()) == {'12-14', '12-10'}, list(rm_tabs.keys()))
    check('read_many 12-14 내용', '김금숙' in rm_tabs.get('12-14', ''), rm_tabs.get('12-14', '')[:60])
    check('read_many 12-10 내용', '최근사람' in rm_tabs.get('12-10', ''), rm_tabs.get('12-10', '')[:60])

    tabs1 = json.loads(g[9]) if isinstance(g[9], str) else g[9]
    check('탭 목록 첫 호출은 캐시가 아니다', tabs1.get('ok') is True and tabs1.get('cached') is not True, tabs1.get('cached'))
    tabs2 = json.loads(g[10]) if isinstance(g[10], str) else g[10]
    check('두 번째 탭 목록은 캐시(cached:true)', tabs2.get('cached') is True, tabs2.get('cached'))

    post_hide = json.loads(posts[0]) if isinstance(posts[0], str) else posts[0]
    check('관리자 past_archive 성공', post_hide.get('ok') is True, post_hide)

    tabs3 = json.loads(g[11]) if isinstance(g[11], str) else g[11]
    check('관리자 작업 뒤 탭 목록 캐시가 풀렸다(cached 아님)', tabs3.get('cached') is not True, tabs3.get('cached'))

    pr = json.loads(g[12]) if isinstance(g[12], str) else g[12]
    hol = (pr or {}).get('holidays') or {}
    check('push_rules 응답에 holidays 가 실린다', pr.get('ok') is True and hol.get('2026-12-25') == '크리스마스' and hol.get('2027-01-01') == '신정', list(hol.items())[:4])
    check('push_rules 에 rules 도 그대로', any(r.get('no') == '3329' for r in (pr.get('rules') or [])), pr.get('rules'))

    dv = json.loads(g[13]) if isinstance(g[13], str) else g[13]
    devs = (dv or {}).get('devices') or []
    mine = [d for d in devs if d.get('id') == 'testdev1']
    check('admin_devices 에 dev 하트비트 기기가 남는다', len(mine) == 1, devs)
    if mine:
        d = mine[0]
        check('기기 정보 — kind apk·버전 2.1.13·직책 3329 받음',
              d.get('kind') == 'apk' and d.get('appv') == '2.1.13' and '3329' in (d.get('vehicles') or []) and d.get('role') == '대리', d)
        check('기기 온라인 표시', d.get('online') is True, d.get('online'))

    dvf = json.loads(g[14]) if isinstance(g[14], str) else g[14]
    check('admin_devices 일반 직책은 forbidden', dvf.get('error') == 'forbidden', dvf)

    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
