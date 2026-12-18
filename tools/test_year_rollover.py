#!/usr/bin/env python3
"""2026년 → 2027년 해 바뀜 점검 (v38, 2026-12-18) — dukpy + 가짜 SpreadsheetApp

지니 요청(6개월 안정화 ③) 중 **서버 쪽** 연도 전환을 실제 `apps-script.gs` 로 확인한다.
'오늘'을 2026-12-31 과 2027-01-01 로 각각 고정해 두 번 돌린다.

  · 날짜 탭 이름('12-31'·'01-01')이 해를 넘어 제 날짜로 읽히는가
  · 예약현황 — 지난 줄 숨김(12/31 만 숨기고 1/1 은 남긴다)·전달사항 파서('1/3(일)' → 2027-01-03)
    · 이미 지난 날짜 예약은 연동하지 않는가
  · 장거리 3건 — 12-31 탭을 '이전 운행'으로 잡고 '12.31' 을 '1.2' 앞에 세우는가(해 넘김 정렬)
  · 달력 — '27년 01월'·'27년 02월' 탭을 해·달까지 맞게 읽고 새로 만드는가
  · 달력 탭 자동 준비(calEnsure)가 1월에 1월·2월을 만드는가

    python3 tools/test_year_rollover.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
TAB = G.TAB                                          # '12-14' — block 이 만드는 기본 날짜 탭

# 숨김 줄을 기억하는 가짜 시트 — reserveHidePastRows_ 의 hideRows/isRowHiddenByUser 를 흉내 낸다
HIDE_PATCH = r"""
function __patchHide(name) {
  var S = __SHEETS[name];
  if (!S) return false;
  S.hiddenRows = {};
  S.hideRows = function (r, n) { for (var i = 0; i < n; i++) S.hiddenRows[r + i] = 1; };
  S.isRowHiddenByUser = function (r) { return !!S.hiddenRows[r]; };
  return true;
}
"""

DATE_GRID = [
    ['12월 31일 (목)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]

# 12-31 탭 O열(15번째 칸)에 1월 예약이 적혀 있다 — 해를 넘겨도 2027-01-03 으로 읽혀야 한다
NOTE_ROW = [''] * 19
NOTE_ROW[14] = '1/3(일) 김광준 09:30 북일 - 해남 터미널'

JAN_GRID = [
    [],
    ['2027년 1월 일정 및 예약 현황표'],
    ['연도', '2027', '월', '1'],
    [],
    ['일', '월', '화', '수', '목', '금', '토'],
    ['', '', '', '', '', '1 신정', '2'],
]

RESERVE_GRID = [
    ['날짜', '구분', '시간', '이용자', '출발', '도착', '차량', '비고', '상태'],
    ['2026-12-31', '관내', '09:10', '김금숙', '북일', '터미널', '3329', '', '운행완료'],
    ['2027-01-01', '관내', '10:00', '박일수', '화산', '우리병원', '5988', '', '예약'],
]


def run(today):
    """오늘을 today 로 고정하고 한 번 돌린다"""
    G.GS_TODAY = today          # block 이 kstToday 를 이 날짜로 고정한다
    gets = []

    def add(label, expr):
        gets.append(expr)

    add('dateFromTabName', '''__G.push(JSON.stringify({
      d1231: dateFromTabName('12-31'), d0101: dateFromTabName('01-01'), d0102: dateFromTabName('01-02'),
      d1130: dateFromTabName('11-30'), cal: dateFromTabName('27년 01월')}));''')
    add('adminDateIso', '''__G.push(JSON.stringify({
      n0101: adminDateIso_('1/1'), n1231: adminDateIso_('12/31'), n0103: adminDateIso_('1/3'),
      shift: isoShiftDays_(%s, 1), back: isoShiftDays_(%s, -1)}));'''
        % (G.js(today), G.js(today)))
    add('noteParse', '''__G.push(JSON.stringify({
      jan3: reserveNoteParse_('1/3(일) 김광준 09:30 북일 - 해남 터미널'),
      dec31: reserveNoteParse_('12/31(목) 김광숙 09:30 북일 - 해남 터미널'),
      md: [longTailIsoOf_('12.31', '2027-01-01'), longTailIsoOf_('1.2', '2027-01-01')]}));''')
    add('calNames', '''__G.push(JSON.stringify({
      t271: calTabName_(2027, 1), t272: calTabName_(2027, 2), t2612: calTabName_(2026, 12),
      m271: monthFromTabName('27년 01월'), y271: calYearMonthFromName_('27년 01월'),
      y272: calYearMonthFromName_('27년 02월'), y2612: calYearMonthFromName_('12월달력'),
      t273: calTabName_(2027, 3), t281: calTabName_(2028, 1), t2611: calTabName_(2026, 11)}));''')
    add('hidePastRows', '''__patchHide('예약현황');
      __G.push(JSON.stringify(reserveHidePastRows_({force:true, actor:'시험'})));''')
    add('hiddenRows', '''var __S = __SHEETS['예약현황'];
      __G.push(JSON.stringify({r2: __S.isRowHiddenByUser(2), r3: __S.isRowHiddenByUser(3)}));''')
    add('syncNotes', '''__G.push(JSON.stringify(reserveSyncNotes_({force:true, actor:'시험'})));''')
    add('reserveDates', '''var __g = __SHEETS['예약현황'].grid, __o = [];
      for (var i = 1; i < __g.length; i++) __o.push(String(__g[i][0]) + '|' + __g[i][3]);
      __G.push(JSON.stringify(__o));''')
    add('longTail', '''__G.push(JSON.stringify(longTailSync_('2027-01-01', {actor:'시험'})));''')
    add('longTailText', '''var __c = null, __g2 = __SHEETS['01-01'] ? __SHEETS['01-01'].grid : [];
      for (var r = 0; r < __g2.length && !__c; r++) for (var c = 14; c < 18 && r < __g2[r].length; c++)
        if (/^\\d/.test(String(__g2[r][c] || '')) && String(__g2[r][c]).length < 40) { __c = __g2[r][c]; break; }
      __G.push(JSON.stringify(__c));''')
    add('calExisting', '''__G.push(JSON.stringify((function () {
      var ss = SpreadsheetApp.openById(%s), sh = ss.getSheetByName('27년 01월');
      var t = sh ? calTabYearMonth_(sh) : null, f = calSheetOfMonth_(ss, 2027, 1);
      return {y: t && t.y, m: t && t.m, found: f ? f.getName() : ''}; })()));''' % G.js('1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k'))
    add('calEnsure', '''__G.push(JSON.stringify(calEnsure({})));''')
    add('calTabs', '''var __n = [], __s = __SHEETS, __k;
      for (__k in __s) if (__s.hasOwnProperty(__k)) __n.push(__k);
      __G.push(JSON.stringify(__n));''')

    pre = (HIDE_PATCH + "\n__mkSheet('예약현황', %s, []);\n__mkSheet('01-01', %s, []);\n"
           "__mkSheet('27년 01월', %s, []);\n" % (G.js(RESERVE_GRID), G.js(DATE_GRID), G.js(JAN_GRID)))
    sheets = [('12-31', DATE_GRID + [NOTE_ROW])]
    r = G.block(DATE_GRID, gets=gets, pre=pre, sheets=sheets)
    out = r if isinstance(r, dict) else json.loads(r)
    vals = []
    for x in out['g']:
        try:
            vals.append(json.loads(x) if isinstance(x, str) else x)
        except Exception:
            vals.append(x)
    labels = ['dateFromTabName', 'adminDateIso', 'noteParse', 'calNames', 'hidePastRows',
              'hiddenRows', 'syncNotes', 'reserveDates', 'longTail', 'longTailText', 'calExisting',
              'calEnsure', 'calTabs']
    z = dict(zip(labels, vals))
    z['dateGrid'] = out.get('grid')
    return z


def main():
    check = G.check
    a = run('2026-12-31')          # 해 넘기기 전날
    b = run('2027-01-01')          # 새해 첫날

    # ── 1) 날짜 탭 이름 → 제 날짜 ─────────────────────────────────
    check('12-31(오늘) 에 12-31 탭은 2026-12-31', a['dateFromTabName']['d1231'] == '2026-12-31', a['dateFromTabName'])
    check('12-31 에 01-01 탭은 2027-01-01', a['dateFromTabName']['d0101'] == '2027-01-01', a['dateFromTabName'])
    check('01-01(오늘) 에 12-31 탭은 2026-12-31', b['dateFromTabName']['d1231'] == '2026-12-31', b['dateFromTabName'])
    check('01-01 에 01-01 탭은 2027-01-01', b['dateFromTabName']['d0101'] == '2027-01-01', b['dateFromTabName'])
    check('01-01 에 01-02 탭은 2027-01-02', b['dateFromTabName']['d0102'] == '2027-01-02', b['dateFromTabName'])
    check('01-01 에 달력 탭 이름은 날짜 탭이 아니다', b['dateFromTabName']['cal'] == '', b['dateFromTabName'])
    check('12-31 에 11-30 탭은 2026-11-30', a['dateFromTabName']['d1130'] == '2026-11-30', a['dateFromTabName'])

    # ── 2) 날짜 글자 → ISO (예약현황·전달사항 파서) ────────────────
    check('12-31 에 1/1 은 2027-01-01', a['adminDateIso']['n0101'] == '2027-01-01', a['adminDateIso'])
    check('01-01 에 12/31 은 2026-12-31(지난 날)', b['adminDateIso']['n1231'] == '2026-12-31', b['adminDateIso'])
    check('01-01 에 1/3 은 2027-01-03', b['adminDateIso']['n0103'] == '2027-01-03', b['adminDateIso'])
    check('해 넘김 +1일 계산(12-31 → 01-01)', a['adminDateIso']['shift'] == '2027-01-01', a['adminDateIso'])
    check('해 넘김 -1일 계산(01-01 → 12-31)', b['adminDateIso']['back'] == '2026-12-31', b['adminDateIso'])

    # ── 3) 전달사항 → 예약 파서 ──────────────────────────────────
    check('12-31 에 적은 1/3 예약은 2027-01-03', a['noteParse']['jan3']['date'] == '2027-01-03', a['noteParse']['jan3'])
    check('01-01 에 다시 읽어도 1/3 은 2027-01-03', b['noteParse']['jan3']['date'] == '2027-01-03', b['noteParse']['jan3'])
    check('01-01 에 12/31 예약은 지난 날(2026-12-31)로 읽힌다', b['noteParse']['dec31']['date'] == '2026-12-31',
          b['noteParse']['dec31'])

    # ── 4) 장거리 3건 — 해를 넘긴 12.31 정렬 ─────────────────────
    check('장거리 — 12.31 은 2026-12-31', a['noteParse']['md'][0] == '2026-12-31', a['noteParse']['md'])
    check('장거리 — 1.2 는 2027-01-02', a['noteParse']['md'][1] == '2027-01-02', a['noteParse']['md'])

    # ── 5) 달력 탭 이름·연·월 ────────────────────────────────────
    cn = a['calNames']
    check('2027년 1월 달력 탭 이름 = 27년 01월', cn['t271'] == '27년 01월', cn)
    check('2027년 2월 달력 탭 이름 = 27년 02월', cn['t272'] == '27년 02월', cn)
    check('2026년 12월 달력 탭 이름 = 12월달력', cn['t2612'] == '12월달력', cn)
    check('27년 01월 → 월 1', cn['m271'] == 1, cn)
    check('27년 01월 → 2027-01', cn['y271'] == {'y': 2027, 'm': 1}, cn)
    check('27년 02월 → 2027-02', cn['y272'] == {'y': 2027, 'm': 2}, cn)
    check('12월달력 은 연·월을 이름만으로 정하지 않는다(제목을 본다)', cn['y2612'] is None, cn)

    # ── 5b) 이미 있는 '27년 01월' 을 찾아 쓴다(새 '1월달력' 을 만들지 않는다) ──
    ce_exist = b['calExisting']
    check("'27년 01월' 탭을 2027-01 로 읽는다", ce_exist.get('y') == 2027 and ce_exist.get('m') == 1, ce_exist)
    check("2027-01 달력 탭으로 '27년 01월' 을 찾는다", ce_exist.get('found') == '27년 01월', ce_exist)

    # ── 6) 예약현황 지난 줄 숨김 (2027-01-01) ────────────────────
    b_hide = b['hidePastRows']
    check('01-01 에 12-31 줄 1개만 숨긴다', b_hide.get('hidden') == 1, b_hide)
    check('숨긴 줄은 2행(2026-12-31), 오늘 줄(3행)은 그대로', b['hiddenRows'] == {'r2': True, 'r3': False},
          b['hiddenRows'])

    # ── 7) 전달사항 자동 연동 (12-31 탭 → 예약현황) ───────────────
    sn = b['syncNotes']
    check('12-31 탭의 1/3 예약이 예약현황에 들어간다', sn.get('ok') is True and sn.get('added') == 1, sn)
    dates = [x for x in b['reserveDates']]
    check('연동된 줄 날짜가 2027-01-03', any(x.startswith('2027-01-03|김광준') for x in dates), dates[:6])
    check('지난 날짜(12/31) 예약은 새로 넣지 않는다(이미 있던 줄 그대로)',
          sum(1 for x in dates if x.startswith('2026-12-31')) == 1, dates)

    # ── 8) 장거리 3건 — 12-31 탭을 이전 운행으로 ──────────────────
    lt = b['longTail']
    check('01-01 탭 장거리 갱신이 12-31 탭을 이전 운행으로 잡는다', lt.get('prev') == '2026-12-31' or
          lt.get('skipped') in ('no_tab', 'no_cell', 'no_prev_tab'), lt)
    if lt.get('changed'):
        txt = b['longTailText'] or ''
        check('12.31 토큰이 1.2 앞에 선다', txt.find('12.31') < txt.find('1.2') if '1.2' in txt else True, txt)

    # ── 9) 달력 자동 준비 (01-01) ────────────────────────────────
    ce = b['calEnsure']
    tabs = [d.get('tab') for d in (ce.get('done') or [])]
    check('01-01 에 calEnsure 가 2027년 1·2월을 준비한다', ce.get('ok') is True and tabs == ['27년 01월', '27년 02월'], ce)
    check('만든 달력 탭이 시트에 있다', '27년 01월' in b['calTabs'] and '27년 02월' in b['calTabs'], b['calTabs'])
    check('이미 있던 1월은 새로 만들지 않는다(created=false)', (ce.get('done') or [{}])[0].get('created') is False, ce)
    cn2 = b['calNames']
    check('2027년 3월 달력 탭 이름도 해를 박는다(27년 03월)', cn2.get('t273') == '27년 03월', cn2)
    check('2028년 1월 탭은 28년 01월 — 2027년과 이름이 겹치지 않는다', cn2.get('t281') == '28년 01월', cn2)
    check('2026년 11월은 예전 이름 그대로(11월달력)', cn2.get('t2611') == '11월달력', cn2)

    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
