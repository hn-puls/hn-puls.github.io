#!/usr/bin/env python3
"""🕒 달력 일정(연차)·예약현황 등록 일시 기록·표시 (v50 · sw v114)

chris 님 요청(지니 전달): 연차·장거리 예약 선착순 확인용 등록 일시 기록·표시.
  · 달력 일정을 넣으면 등록 일시(KST YYYY-MM-DD HH:mm)·등록자 직책을 서버 속성 cal.meta.v1.YYYY-MM 에 남긴다.
    시트 달력 칸 글자는 그대로(셀 모양·파서·TV·앱 호환 그대로) — 상세보기·고치기 목록에 '등록 … · 직책' 표시.
  · 예약현황 탭은 A~I열 그대로 두고 J~M열(등록일시·등록자·수정일시·수정자)을 더한다(머리글이 없으면 자동으로 붙인다).
  · 수정(달력) / 수정·배차넣기(예약) 해도 최초 등록 일시·등록자는 그대로 두고 수정 일시·수정자만 새로 적는다.
  · 예전부터 있던 일정·예약(기록 없음)은 수정해도 등록 일시를 지어내지 않는다.
  · 웹: parseReserve 가 J~M열을 읽고, 달력 상세·예약 카드·예약 수정 창·달력 고치기 목록에 표시한다.

    python3 tools/test_reg_meta.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402
import webtest as W                                  # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-25'

SEC = 'pickle-bus-2026'
HEAD9 = ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태']
HEAD13 = HEAD9 + ['등록일시', '등록자', '수정일시', '수정자']
SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
SW_JS = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
BUILD_JSON = json.load(open(os.path.join(ROOT, 'build.json'), encoding='utf-8'))
GS = open(os.path.join(ROOT, 'apps-script.gs'), encoding='utf-8').read()

check = W.check


def cal_grid(year, month, days_in, first_dow, entries=None):
    """달력 탭 모양 — 제목 / 연도·월 / 요일 / 날짜 숫자 줄 + 3줄 칸 …"""
    entries = entries or {}
    grid = [[], ['%d년 %d월 일정 및 예약 현황표' % (year, month)],
            ['연도', str(year), '월', str(month)], [],
            ['일', '월', '화', '수', '목', '금', '토']]
    d, dow = 1, first_dow
    while d <= days_in:
        row = [''] * 7
        col = dow if d == 1 else 0
        while col < 7 and d <= days_in:
            row[col] = str(d)
            col += 1
            d += 1
        grid.append(row)
        for k in range(3):
            line = [''] * 7
            for c in range(7):
                if row[c]:
                    labs = entries.get(row[c]) or []
                    if k < len(labs):
                        line[c] = labs[k]
            grid.append(line)
        dow = 0
    return grid


# 2026-12-01 은 화요일(0=일 → 2)
DEC_CAL = cal_grid(2026, 12, 31, 2, {
    '21': ['박대리 연차'],
    '25': [],                                  # 비어 있는 날 — 시험에서 일정을 넣는다
    '30': ['김재성연차'],                       # 예전부터 있던 일정(등록 기록 없음)
})

# 시험용 시각 — stampNow 를 차례로 돌려준다(등록 → 활동기록 → 수정 → 활동기록 …)
STAMPS_JS = """
var __STAMPS = ['2026-12-25 11:52:10', '2026-12-25 11:52:11', '2026-12-25 13:01:20', '2026-12-25 13:01:21',
  '2026-12-25 14:05:30', '2026-12-25 14:05:31', '2026-12-25 15:10:00', '2026-12-25 15:10:01'];
var __SI = 0;
stampNow = function () { var s = __STAMPS[Math.min(__SI, __STAMPS.length - 1)]; __SI++; return s; };
"""


def main():
    # ════════ ① 달력 일정 — 추가하면 등록 일시·등록자 직책이 기록된다 ════════
    add_op = {'auth': G.TOKEN, 'secret': SEC, 'action': 'calendar', 'op': 'add',
              'tab': '12월달력', 'year': 2026, 'month': 12, 'day': 25,
              'text': '박대리 연차', 'actor': '대리'}
    r = G.block([['']], cal=DEC_CAL, ops=[add_op],
                gets=[{'action': 'cal_owners'}], pre=STAMPS_JS,
                extra="__G.push(JSON.stringify((__SHEETS['12월달력'] || {}).grid || null));")
    res = json.loads(r['r'][0])
    own = json.loads(r['g'][0])
    calgrid = json.loads(r['g'][1])
    key25 = '2026-12-25|박대리연차'
    check('① 달력 추가 성공', res.get('ok') is True and res.get('op') == 'add', res)
    check('① 추가 응답에 등록 일시·등록자', res.get('regAt') == '2026-12-25 11:52' and res.get('regBy') == '대리', res)
    mt = (own.get('meta') or {}).get(key25) or {}
    check('① cal_owners meta — 등록 2026-12-25 11:52 · 대리',
          mt.get('at') == '2026-12-25 11:52' and mt.get('by') == '대리' and not mt.get('mat'), mt)
    check('① 작성자(owners)도 그대로 기록', (own.get('owners') or {}).get(key25) == '대리', own.get('owners'))
    cell25 = None
    for row in calgrid:
        if len(row) > 5 and row[5] == '박대리 연차':
            cell25 = row
    check('① 달력 칸 글자는 그대로(등록 일시를 셀에 적지 않는다)',
          cell25 is not None and not any('등록' in str(v) for v in cell25), cell25)
    check('① 달력 탭 구조 그대로 — 7열(일~토)만, 칸 줄 수 같음', all(len(x) <= 7 for x in calgrid) if calgrid else False,
          [len(x) for x in (calgrid or [])][:10])

    # ════════ ② 달력 일정 수정 — 최초 등록 일시·등록자 보존, 수정 일시만 새로 ════════
    edit_op = {'auth': G.TOKEN, 'secret': SEC, 'action': 'calendar', 'op': 'edit',
               'tab': '12월달력', 'year': 2026, 'month': 12, 'day': 25,
               'text': '박대리 연차(오전)', 'matchText': '박대리 연차', 'actor': '대리'}
    r = G.block([['']], cal=DEC_CAL, ops=[add_op, edit_op], gets=[{'action': 'cal_owners'}], pre=STAMPS_JS)
    res_e = json.loads(r['r'][1])
    own_e = json.loads(r['g'][0])
    meta_e = own_e.get('meta') or {}
    newkey = '2026-12-25|박대리연차(오전)'
    mt2 = meta_e.get(newkey) or {}
    check('② 달력 수정 성공', res_e.get('ok') is True and res_e.get('op') == 'edit', res_e)
    check('② 수정해도 최초 등록 일시·등록자 그대로(at=11:52 · 대리)',
          mt2.get('at') == '2026-12-25 11:52' and mt2.get('by') == '대리', mt2)
    check('② 수정 일시·수정자 새로 기록(mat=13:01 · 대리)',
          mt2.get('mat') == '2026-12-25 13:01' and mt2.get('mby') == '대리', mt2)
    check('② 옛 글 키의 meta 는 지워진다', '2026-12-25|박대리연차' not in meta_e, list(meta_e.keys()))
    check('② 응답에 보존된 최초 등록 일시', res_e.get('regAt') == '2026-12-25 11:52' and res_e.get('modAt') == '2026-12-25 13:01', res_e)
    check('② 작성자도 새 글 키로 옮김', (own_e.get('owners') or {}).get(newkey) == '대리', own_e.get('owners'))

    # ════════ ③ 달력 일정 삭제 — meta 도 지운다 ════════
    del_op = {'auth': G.TOKEN, 'secret': SEC, 'action': 'calendar', 'op': 'del',
              'tab': '12월달력', 'year': 2026, 'month': 12, 'day': 25,
              'matchText': '박대리 연차', 'actor': '대리'}
    r = G.block([['']], cal=DEC_CAL, ops=[add_op, del_op], gets=[{'action': 'cal_owners'}], pre=STAMPS_JS)
    own_d = json.loads(r['g'][0])
    check('③ 달력 삭제 — meta 에서도 지워진다', '2026-12-25|박대리연차' not in (own_d.get('meta') or {}), own_d.get('meta'))

    # ════════ ④ 예전부터 시트에 있던 일정(기록 없음)은 등록 일시를 지어내지 않는다 ════════
    leg_op = {'auth': G.TOKEN, 'secret': SEC, 'action': 'calendar', 'op': 'edit',
              'tab': '12월달력', 'year': 2026, 'month': 12, 'day': 30,
              'text': '김재성 연차', 'matchText': '김재성연차', 'actor': '대리'}
    r = G.block([['']], cal=DEC_CAL, ops=[leg_op], gets=[{'action': 'cal_owners'}], pre=STAMPS_JS)
    own_l = json.loads(r['g'][0])
    mt_l = (own_l.get('meta') or {}).get('2026-12-30|김재성연차') or {}
    check('④ 옛 일정 수정 — 등록 일시(at) 없음(지어내지 않음)', not mt_l.get('at') and not mt_l.get('by'), mt_l)
    check('④ 옛 일정 수정 — 수정 일시만 기록', mt_l.get('mat') == '2026-12-25 11:52' and mt_l.get('mby') == '대리', mt_l)

    # ════════ ⑤ 예약현황 추가 — J~M열(등록일시·등록자) 기록 + 머리글 자동 ════════
    base_res = [HEAD9,
                ['2026-12-18', '장거리', '9:30', '김가람', '해남', '광주', '미정', '재가', '예약'],
                ['2027-01-06', '장거리', '9:30', '이하늘', '해남', '목포', '미정', '재가', '예약']]
    add_r = {'auth': G.TOKEN, 'secret': SEC, 'action': 'reserve', 'op': 'add',
             'date': '2027-01-05', 'time': '09:30', 'name': '홍길동', 'from': '해남', 'to': '광주',
             'memo': '보호자 동행', 'actor': '대리'}
    edit_r = {'auth': G.TOKEN, 'secret': SEC, 'action': 'reserve', 'op': 'edit',
              'date': '2027-01-05', 'time': '10:00', 'name': '홍길동', 'from': '해남', 'to': '광주',
              'memo': '보호자 동행', 'kind': '장거리',
              'matchDate': '2027-01-05', 'matchTime': '09:30', 'matchName': '홍길동', 'actor': '김주임'}
    dump = ("__R.push(JSON.stringify((__SHEETS['예약현황'] || {}).grid || null));")
    r = G.block([['']], sheets=[('예약현황', [x[:] for x in base_res])], ops=[add_r, edit_r],
                pre=STAMPS_JS, extra=dump)
    a1 = json.loads(r['r'][0])
    a2 = json.loads(r['r'][1])
    rg = json.loads(r['r'][2])
    check('⑤ 예약 추가 응답에 등록 일시·등록자', a1.get('ok') is True and a1.get('regAt') == '2026-12-25 11:52'
          and a1.get('regBy') == '대리', a1)
    check('⑤ 예약현황 머리글 J~M 자동 추가', rg[0][:13] == HEAD13, rg[0])
    check('⑤ 기존 A~I열 머리글 그대로', rg[0][:9] == HEAD9, rg[0][:9])
    hrow = [x for x in rg[1:] if len(x) > 3 and x[3] == '홍길동']
    check('⑤ 새 예약 줄 — 등록일시 11:52 · 등록자 대리', len(hrow) == 1 and hrow[0][9] == '2026-12-25 11:52' and hrow[0][10] == '대리', hrow)
    check('⑤ 수정해도 등록 칸은 그대로, 수정 칸만 13:01 · 김주임',
          hrow and hrow[0][11] == '2026-12-25 13:01' and hrow[0][12] == '김주임', hrow)
    check('⑤ 수정 내용(시간 10:00)은 A~I열에 그대로', hrow and hrow[0][2] == '10:00', hrow)
    check('⑤ reserveRows_/GET reserve 행에도 등록·수정 칸이 실린다(reserveLoad·앱 네이티브가 읽는 모양)',
          any(x.get('name') == '홍길동' and x.get('regAt') == '2026-12-25 11:52' and x.get('regBy') == '대리'
              and x.get('modAt') == '2026-12-25 13:01' and x.get('modBy') == '김주임' for x in (a2.get('rows') or [])), a2.get('rows'))
    oldrow = [x for x in rg[1:] if len(x) > 3 and x[3] == '김가람']
    check('⑤ 예전 줄은 그대로(등록 칸 비어 있음 — 지어내지 않음)',
          oldrow and oldrow[0][:9] == base_res[1] and all((oldrow[0][9:13] + ['', '', '', ''])[i] == '' for i in range(4)), oldrow)

    # ════════ ⑥ 예약현황 배차넣기(dispatch) — 등록 칸 보존, 수정 칸 갱신 ════════
    seeded = base_res + [['2027-01-05', '장거리', '09:30', '홍길동', '해남', '광주', '미정', '보호자 동행', '예약',
                          '2026-12-25 11:52', '대리', '', '']]
    mg = [(['등록일시', '등록자', '수정일시', '수정자'] if i == 0 else x) for i, x in enumerate(seeded)]
    disp = {'auth': G.TOKEN, 'secret': SEC, 'action': 'reserve', 'op': 'dispatch',
            'date': '2027-01-05', 'time': '09:30', 'name': '홍길동', 'from': '해남', 'to': '광주',
            'veh': '5988', 'matchDate': '2027-01-05', 'matchTime': '09:30', 'matchName': '홍길동', 'actor': '김주임'}
    date_tab = [['12월 14일 (월)'] + [''] * 12,
                ['', '3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착']]
    r = G.block(date_tab, sheets=[('예약현황', mg)], ops=[disp], pre=STAMPS_JS, extra=dump)
    dp = json.loads(r['r'][0])
    dg = json.loads(r['r'][1])
    drow = [x for x in dg[1:] if len(x) > 3 and x[3] == '홍길동']
    check('⑥ 배차넣기 성공', dp.get('ok') is True and dp.get('dispatch', {}).get('ok') is True, dp)
    check('⑥ 배차넣기 — 등록 칸(11:52 · 대리) 그대로', drow and drow[0][9] == '2026-12-25 11:52' and drow[0][10] == '대리', drow)
    check('⑥ 배차넣기 — 수정 칸 새로 기록(13:01 · 김주임)', drow and drow[0][11] == '2026-12-25 13:01' and drow[0][12] == '김주임', drow)
    check('⑥ 차량·상태는 A~I열 그대로 적힌다', drow and drow[0][6] == '5988' and drow[0][8] == '배차완료', drow)
    check('⑥ 배차넣기 응답에 보존된 등록 일시', dp.get('regAt') == '2026-12-25 11:52' and dp.get('regBy') == '대리', dp)

    # ════════ ⑦ 예약현황 — 예전(9열) 시트에 J~M 머리글이 없으면 머리글만 붙는다 ════════
    r = G.block([['']], sheets=[('예약현황', [x[:] for x in base_res])],
                ops=[{'auth': G.TOKEN, 'secret': SEC, 'action': 'reserve', 'op': 'edit',
                      'date': '2027-01-06', 'time': '10:30', 'name': '이하늘', 'from': '해남', 'to': '목포',
                      'memo': '재가', 'matchDate': '2027-01-06', 'matchTime': '09:30', 'matchName': '이하늘', 'actor': '대리'}],
                pre=STAMPS_JS, extra=dump)
    eg = json.loads(r['r'][0])
    egr = json.loads(r['r'][1])
    check('⑦ 9열 예약현황에 머리글 J~M 자동 추가', egr[0][:13] == HEAD13, egr[0])
    check('⑦ 옛 줄 수정 — 등록 칸은 비워 두고(지어내지 않음) 수정 칸만 기록',
          any(x[3] == '이하늘' and x[2] == '10:30' and x[9] == '' and x[10] == '' and x[11] == '2026-12-25 11:52' and x[12] == '대리'
              for x in egr[1:] if len(x) > 3), [x for x in egr[1:] if len(x) > 3 and x[3] == '이하늘'])
    check('⑦ 응답에 등록 일시 없음(빈 값)', eg.get('regAt') == '' and eg.get('modAt') == '2026-12-25 11:52', eg)

    # ════════ ⑧ 예약현황 자동연동(시트 전달사항 → 예약현황) — 새 줄에 등록 일시, 고친 줄은 보존 ════════
    def note_grid(notes, title=''):
        rows = [[''] * 19 for _ in range(max(list(notes) + [1]))]
        if title:
            rows[0][0] = title
        for rr, vv in notes.items():
            rows[rr - 1][14] = vv
        return rows

    note1 = note_grid({2: '1/5(화) 홍길동 09:30 해남 - 광주', 3: '1/6(수) 이하늘 09:30 해남 - 목포'}, '12월 25일 (금)')
    sync_js = """
__G.push(JSON.stringify(reserveSyncNow('시트 편집')));
var __r1 = (__SHEETS['예약현황'] || {}).grid || null;
__G.push(JSON.stringify(__r1));
/* 1/5 홍길동 시간을 10:00 으로 고쳐 다시 연동 */
var __sh = __SHEETS['12/25']; __sh.grid[1][14] = '1/5(화) 홍길동 10:00 해남 - 광주';
__G.push(JSON.stringify(reserveSyncNow('시트 편집')));
__G.push(JSON.stringify((__SHEETS['예약현황'] || {}).grid || null));
"""
    r = G.block([['']], sheets=[('예약현황', [HEAD9[:]]), ('12/25', note1)], pre=STAMPS_JS, extra=sync_js)
    sy1 = json.loads(r['g'][0])
    sg1 = json.loads(r['g'][1])
    sy2 = json.loads(r['g'][2])
    sg2 = json.loads(r['g'][3])
    check('⑧ 시트 전달사항 → 예약현황 2건 추가', sy1.get('ok') is True and sy1.get('added') == 2, sy1)
    check('⑧ 자동연동으로 생긴 줄에 등록일시·등록자(시트 편집)', sg1 and any(x[3] == '홍길동' and x[9] == '2026-12-25 11:52' and x[10] == '시트 편집'
                                                              for x in sg1[1:] if len(x) > 3), [x for x in (sg1 or [])[1:] if len(x) > 3])
    h1 = [x for x in sg1[1:] if len(x) > 3 and x[3] == '홍길동'][0]
    h2 = [x for x in sg2[1:] if len(x) > 3 and x[3] == '홍길동'][0]
    check('⑧ 시트 쪽 시간 변경(10:00) → 수정 내용 반영', sy2.get('updated') == 1 and h2[2] == '10:00', (sy2, h2))
    check('⑧ 시트 쪽 변경에도 등록일시·등록자는 처음 그대로', h2[9] == h1[9] and h2[10] == h1[10] and h2[9] == '2026-12-25 11:52', (h1, h2))
    check('⑧ 수정일시·수정자 새로 기록(2차 연동 시각 13:01 · 시트 편집)', h2[11] == '2026-12-25 13:01' and h2[12] == '시트 편집', h2)

    # ════════ ⑨ 웹 — parseReserve 가 J~M열을 읽는다(옛 9열 시트도 그대로) ════════
    w = W.Web('index.html')
    w.login('대리')
    w.set("""
var __G13 = [%s,
  ['2027-01-05', '장거리', '9:30', '홍길동', '해남', '광주', '미정', '', '예약', '2026-12-25 11:52', '대리', '', ''],
  ['2027-01-06', '장거리', '9:30', '이하늘', '해남', '목포', '미정', '재가', '예약', '2026-12-24 09:10', '김주임', '2026-12-25 13:01', '대리']];
var __G9 = [%s, ['2027-01-05', '장거리', '9:30', '홍길동', '해남', '광주', '미정', '', '예약']];
var __P13 = parseReserve(__G13, '2026-12-25');
var __P9 = parseReserve(__G9, '2026-12-25');
""" % (json.dumps(HEAD13, ensure_ascii=False), json.dumps(HEAD9, ensure_ascii=False)))
    p13 = w.val('__P13')
    p9 = w.val('__P9')
    a = [x for x in p13 if x['name'] == '홍길동'][0]
    b = [x for x in p13 if x['name'] == '이하늘'][0]
    check('⑨ parseReserve — 등록일시·등록자 읽음', a.get('regAt') == '2026-12-25 11:52' and a.get('regBy') == '대리'
          and a.get('modAt') == '' and a.get('modBy') == '', a)
    check('⑨ parseReserve — 수정일시·수정자 읽음', b.get('regAt') == '2026-12-24 09:10' and b.get('regBy') == '김주임'
          and b.get('modAt') == '2026-12-25 13:01' and b.get('modBy') == '대리', b)
    check('⑨ 9열 옛 시트도 그대로 읽힌다(등록 칸 빈 값)', len(p9) == 1 and p9[0]['name'] == '홍길동'
          and p9[0].get('regAt') == '' and p9[0].get('regBy') == '' and p9[0].get('memo') == '', p9)

    # ════════ ⑩ 웹 — 달력 상세·예약 카드·고치기 목록·예약 수정 창에 표시 ════════
    w.set("""
M.today = '2026-12-25'; M.holidays = {}; M.byId = {}; M.byName = {}; M.byNm = {}; M.days = [];
M.vehicles = ['3329', '5988', '3439'];
M.cals = [{ tab: '12월달력', year: 2026, month: 12,
  days: { '25': ['박대리 연차'], '28': ['박대리 연차', '김재성연차'], '30': ['체육회 송년의 밤'] }, boards: [] }];
M.reserves = [{ n: 2, date: '2026-12-28', name: '홍길동', kind: '장거리', time: '9:10', from: '해남', to: '완도농공단지',
  veh: '미정', memo: '', status: '예약', regAt: '2026-12-25 11:52', regBy: '대리', modAt: '', modBy: '' }];
CALOWN.map = { '2026-12-25|박대리연차': '대리' };
CALOWN.meta = { '2026-12-25|박대리연차': { at: '2026-12-25 11:52', by: '대리' },
  '2026-12-28|박대리연차': { at: '2026-12-24 09:10', by: '김주임', mat: '2026-12-25 13:01', mby: '대리' } };
S.tab = 'cal'; S.sel = '2026-12-28'; S.calY = 2026; S.calM = 12; S.fs = 'md';
renderCal();
var __calHtml = byId('pCal').innerHTML;
CAL.date = '2026-12-28'; renderCalSheet();
var __sheetHtml = byId('cal_list').innerHTML;
var __card = resCard(M.reserves[0], null, '2026-12-25', 600);
""")
    cal_html = w.raw('__calHtml')
    sheet_html = w.raw('__sheetHtml')
    card = w.raw('__card')
    check('⑩ 달력 상세 — 연차 줄에 등록·수정 일시 표시',
          '박대리 연차' in cal_html and '등록 2026-12-24 09:10 · 김주임 · 수정 2026-12-25 13:01 · 대리' in cal_html, cal_html[cal_html.find('daybox'):][:300])
    check('⑩ 달력 상세 — 장거리 예약 줄에 등록 일시 표시',
          '등록 2026-12-25 11:52 · 대리' in cal_html, cal_html[cal_html.find('notes-rv'):][:300])
    check('⑩ 기록 없는 일정(김재성연차)에는 표시하지 않는다', '김재성연차<span' not in cal_html.replace('김재성연차</li>', ''), cal_html[-600:])
    check('⑩ 달력 고치기 목록 — 등록·수정 일시 표시', '등록 2026-12-24 09:10 · 김주임 · 수정 2026-12-25 13:01 · 대리' in sheet_html, sheet_html[:300])
    check('⑩ 예약 카드 — 등록 일시·직책 표시', '<div class="rmeta">등록 2026-12-25 11:52 · 대리</div>' in card, card[:600])

    # 예약 수정 창(r_meta) — openResEdit 이 r_meta 에 표시
    w.set("""
byId('r_eb').textContent=''; byId('r_ttl').textContent=''; byId('r_date').value=''; byId('r_time').value='';
byId('r_name').value=''; byId('r_from').value=''; byId('r_to').value=''; byId('r_memo').value='';
RES.kindManual=false; RES.kind=''; RES.msg='';
openResEdit(2);
var __rm = byId('r_meta').textContent; var __rmHidden = byId('r_meta').hidden;
""")
    check('⑩ 예약 수정 창 — 등록 일시·직책 한 줄', w.raw('__rm') == '등록 2026-12-25 11:52 · 대리' and w.raw('__rmHidden') is False,
          (w.raw('__rm'), w.raw('__rmHidden')))
    check('⑩ 예약 입력 시트에 r_meta 칸이 있다', 'id="r_meta"' in SRC)

    # ════════ ⑪ CSS · 버전 ════════
    check('⑪ .cmeta·.rmeta CSS 규칙', '.cmeta' in SRC and '.rmeta{' in SRC)
    check('⑪ 웹 버전 — sw v114 · HN_SW · build.json 일치',
          w.val('HN_SW') == 'hn-puls-shell-v114' and "var CACHE = 'hn-puls-shell-v114';" in SW_JS
          and BUILD_JSON.get('sw') == 'hn-puls-shell-v114' and BUILD_JSON.get('build') == w.val('HN_BUILD'),
          (w.val('HN_SW'), BUILD_JSON.get('sw')))

    # ════════ ⑫ 서버 배선 (정적) ════════
    check('⑫ cal_owners 응답에 meta 가 실린다', "owners: calOwnersLoad(), meta: calMetaLoadAll_()" in GS)
    check('⑫ 달력 시트 칸에는 등록 일시를 쓰지 않는다(applyCalendar 에 writeCell(text) 그대로)',
          "writeCell(sh, r, col1, text);" in GS and "calMetaPut_(isoForMeta, text" in GS)
    check('⑫ 예약현황 머리글 A~I 그대로 + J~M 추가', "var RESERVE_META_HEAD = ['등록일시', '등록자', '수정일시', '수정자'];" in GS
          and "var RESERVE_ALL_HEAD = RESERVE_HEAD.concat(RESERVE_META_HEAD);" in GS)
    check('⑫ tv.html 은 안 바꿔도 호환 — parseReserve 는 머리글 이름으로만 찾는다',
          "else if (v === '상태') { has.status = c; n++; }" in open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read())

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
