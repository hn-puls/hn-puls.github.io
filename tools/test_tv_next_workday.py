#!/usr/bin/env python3
"""TV 관제 — 17:30 다음 스케줄 자동 전환: 주말·공휴일 건너뛰고 다음 근무일 탭 선택 (2026-12-18 지시).

  증상: 금요일(12/18) 17:58 에 TV 가 12/18 금요일 표를 그대로 보여 줬다.
  원인: targetISO() 가 17:30 뒤 무조건 내일(12/19 토)만 원했고, 그 탭이 없으면 오늘로 폴백했다.
  수정:
   · 토·일요일과 공휴일(HOLIDAYS 2025~2027 + 달력 탭 T.cal.holidays)은 센터가 쉰다 — 건너뛴다.
   · 근무일 17:30~23:59 → 다음 근무일(금 17:30 → 월, 목 17:30 + 금 공휴일 → 다음 주 월).
   · 토·일·공휴일 당일 → 시각과 무관하게 다음 근무일.
   · 그 날짜 탭이 없으면 시트 탭 중 오늘보다 뒤인 가장 가까운 **근무일** 탭, 그것도 없을 때만 오늘 탭.
   · 스케줄 날짜 배지는 1일 뒤 '내일', 2일 이상 뒤 '다음 배차'.

    python3 tools/test_tv_next_workday.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

TV_PATH = os.path.join(ROOT, 'tv.html')
TV_SRC = open(TV_PATH, encoding='utf-8').read()


def main():
    tv = W.Web('tv.html')
    tv.set('T.lock = true; T.cal = {}; T.vehs = []; T.notes = {}; T.grid = null; T.gridISO = ""; T.wantISO = "";')

    def at(day, hhmm):
        """KST 기준 시각 — kstNow() 가 그 시각의 UTC 필드를 돌려주게 바꾼다(TV 코드가 그렇게 읽는다)."""
        y, mo, d = [int(x) for x in day.split('-')]
        hh, mm = [int(x) for x in hhmm.split(':')]
        tv.set('kstNow = function () { return new Date(Date.UTC(%d, %d - 1, %d, %d, %d)); };' % (y, mo, d, hh, mm))

    def target(day, hhmm, holidays=None):
        at(day, hhmm)
        tv.set('T.cal = %s;' % json.dumps({'holidays': holidays} if holidays else {}, ensure_ascii=False))
        return tv.raw('targetISO()')

    # ── ① isWorkdayISO — 주말·공휴일 판별 ────────────────────────────
    tv.set('T.cal = {};')
    for iso, want in [('2026-12-18', True), ('2026-12-19', False), ('2026-12-20', False),
                      ('2026-12-21', True), ('2026-12-25', False), ('2026-12-28', True),
                      ('2026-12-24', True), ('2026-06-06', False), ('2027-01-01', False),
                      ('2027-01-04', True), ('2026-10-05', False)]:
        got = tv.raw('isWorkdayISO(%s)' % json.dumps(iso))
        W.check('① isWorkdayISO(%s) → %s' % (iso, want), got is want, got)
    # 달력 탭에서만 오는 임시공휴일(T.cal.holidays)도 쉬는 날로 본다
    tv.set('T.cal = {"holidays": {"2026-12-24": "임시공휴일"}};')
    W.check('① T.cal.holidays 임시공휴일 — 12/24 는 쉬는 날', tv.raw('isWorkdayISO("2026-12-24")') is False,
            tv.raw('isWorkdayISO("2026-12-24")'))
    tv.set('T.cal = {};')

    # ── ② targetISO — 17:30 전환·주말/공휴일 건너뛰기 ────────────────
    cases = [
        ('2026-12-18', '09:00', '2026-12-18', '금요일 17:30 전 — 오늘'),
        ('2026-12-18', '17:29', '2026-12-18', '금요일 17:29 — 아직 오늘'),
        ('2026-12-18', '17:30', '2026-12-21', '금요일 17:30 — 토·일 건너뛰고 월요일'),
        ('2026-12-18', '23:59', '2026-12-21', '금요일 23:59 — 월요일'),
        ('2026-12-16', '17:30', '2026-12-17', '수요일 17:30 — 내일(목) 그대로(기존 동작)'),
        ('2026-12-17', '17:30', '2026-12-18', '목요일 17:30 — 내일(금) 그대로(기존 동작)'),
        ('2026-12-24', '09:00', '2026-12-24', '목요일 17:30 전 — 오늘'),
        ('2026-12-24', '17:30', '2026-12-28', '목요일 17:30 + 다음 날(12/25) 크리스마스 → 12/28 월요일'),
        ('2026-12-18', '10:00', '2026-12-18', '금요일 낮 — 오늘'),
        ('2026-12-19', '10:00', '2026-12-21', '토요일 당일 — 다음 근무일 월요일'),
        ('2026-12-19', '18:00', '2026-12-21', '토요일 18:00 — 월요일'),
        ('2026-12-20', '10:00', '2026-12-21', '일요일 당일 — 월요일'),
        ('2026-12-25', '10:00', '2026-12-28', '크리스마스 당일 — 다음 근무일 월요일'),
        ('2026-12-21', '09:00', '2026-12-21', '월요일 아침 — 오늘'),
        ('2026-12-31', '17:30', '2027-01-04', '12/31 17:30 — 1/1 신정·주말 건너뛰고 1/4 월요일'),
    ]
    for day, hhmm, want, label in cases:
        got = target(day, hhmm)
        W.check('② %s → %s' % (label, want), got == want, got)
    # 달력 공휴일(T.cal.holidays) 임시공휴일: 수요일 17:30 → 목(임시공휴일) → 금(크리스마스) → 월(12/28)
    got = target('2026-12-23', '17:30', {'2026-12-24': '임시공휴일'})
    W.check('② 수요일 17:30 + 목 임시공휴일·금 크리스마스 → 12/28 월요일', got == '2026-12-28', got)

    # 2026-12-01 ~ 2027-02-28 모든 날의 17:30·10:00 목표는 언제나 근무일
    bad = []
    import datetime
    d = datetime.date(2026, 12, 1)
    end = datetime.date(2027, 2, 28)
    tv.set('T.cal = {};')
    while d <= end:
        iso = d.isoformat()
        for hhmm in ('10:00', '17:30'):
            got = target(iso, hhmm)
            if not tv.raw('isWorkdayISO(%s)' % json.dumps(got)):
                bad.append((iso, hhmm, got))
        d += datetime.timedelta(days=1)
    W.check('② 2026-12 ~ 2027-02 매일 10:00·17:30 목표는 항상 근무일', not bad, bad[:5])

    # ── ③ pickTab — 탭 선택(다음 근무일 → 미래 근무일 최소 → 오늘 폴백) ──
    def pick(day, hhmm, tabs, holidays=None):
        at(day, hhmm)
        tv.set('T.cal = %s;' % json.dumps({'holidays': holidays} if holidays else {}, ensure_ascii=False))
        want = tv.raw('targetISO()')
        return tv.html('pickTab(%s, %s, %s)' % (json.dumps(tabs, ensure_ascii=False), json.dumps(want),
                                                json.dumps(day)))

    # 금요일 12/18 17:30 — 12/18 · 12/21 탭 중 12/21
    W.check('③ 금 17:30 — 12월 21일 (월) 탭 선택',
            pick('2026-12-18', '17:30', ['12월달력', '12월 18일 (금)', '12월 21일 (월)']) == '12월 21일 (월)')
    # 토·일 탭이 시트에 있어도 건너뛴다
    W.check('③ 금 17:30 — 토·일 탭이 있어도 건너뛰고 12월 21일 (월)',
            pick('2026-12-18', '17:30', ['12월 18일 (금)', '12월 19일 (토)', '12월 20일 (일)', '12월 21일 (월)'])
            == '12월 21일 (월)')
    # 목요일 17:30 + 금요일 크리스마스 → 12/28 월요일 (12/25 탭이 있어도 건너뛴다)
    W.check('③ 목 17:30 + 12/25 크리스마스 탭 → 건너뛰고 12월 28일 (월)',
            pick('2026-12-24', '17:30', ['12월 24일 (목)', '12월 25일 (금)', '12월 28일 (월)']) == '12월 28일 (월)')
    # 원하는 날(12/28) 탭이 아직 없으면 그 다음 미래 근무일 탭
    W.check('③ 목 17:30 + 12/28 탭 없음, 12/29 탭 있음 → 12월 29일 (화)',
            pick('2026-12-24', '17:30', ['12월 24일 (목)', '12월 22일 (화)', '12월 29일 (화)'])
            == '12월 29일 (화)')
    # 미래 근무일 탭이 하나도 없을 때만 오늘 탭 폴백
    W.check('③ 금 17:30 + 미래 탭 없음 → 오늘(12월 18일) 탭으로 폴백',
            pick('2026-12-18', '17:30', ['12월 18일 (금)']) == '12월 18일 (금)')
    W.check('③ 금 17:30 + 날짜 탭이 아예 없음 → 빈 문자열',
            pick('2026-12-18', '17:30', ['12월달력', '공휴일']) == '')
    # 17:30 전 근무일 — 오늘 탭 그대로(기존 동작)
    W.check('③ 금 09:00 — 오늘(12월 18일) 탭 그대로',
            pick('2026-12-18', '09:00', ['12월 18일 (금)', '12월 21일 (월)']) == '12월 18일 (금)')
    # 17:30 전에 오늘 탭이 없으면 미래 탭으로 건너뛰지 않는다(기존 동작)
    W.check('③ 금 09:00 + 오늘 탭 없음 → 빈 문자열(미래 탭으로 안 건너뜀)',
            pick('2026-12-18', '09:00', ['12월 21일 (월)']) == '')
    # 토요일 당일 — 오늘(12/19) 탭이 있어도 다음 근무일(12/21)
    W.check('③ 토 10:00 — 토요일 탭은 건너뛰고 12월 21일 (월)',
            pick('2026-12-19', '10:00', ['12월 18일 (금)', '12월 19일 (토)', '12월 21일 (월)']) == '12월 21일 (월)')
    # 탭 이름 모양(12/21 · 12-21)도 같은 날짜로 읽는다
    W.check('③ 금 17:30 — 12/21 이름 탭도 12월 21일로 읽어 선택',
            pick('2026-12-18', '17:30', ['12/18', '12/21']) == '12/21')
    # 달력 임시공휴일(T.cal.holidays)도 건너뛴다 — 수 17:30, 12/24 탭이 있어도 12/28
    W.check('③ 수 17:30 + 12/24 임시공휴일 탭 → 건너뛰고 12월 28일 (월)',
            pick('2026-12-23', '17:30', ['12월 23일 (수)', '12월 24일 (목)', '12월 28일 (월)'],
                 {'2026-12-24': '임시공휴일'}) == '12월 28일 (월)')

    # ── ④ 배지·요약 문구 — 1일 뒤 '내일', 2일 이상 뒤 '다음 배차' ──────
    def render_sched(day, hhmm, tab):
        at(day, hhmm)
        tv.set('T.tabs = %s; T.wantISO = targetISO(); T.tab = pickTab(T.tabs, T.wantISO, %s);'
               % (json.dumps(tab, ensure_ascii=False), json.dumps(day)))
        tv.set('T.wantISO = dayFromName(T.tab) || T.wantISO; T.gridISO = dayFromName(T.tab); T.grid = null; T.lock = false;')
        tv.set('drawSched();')
        return (tv.raw("document.getElementById('schedD').textContent"),
                tv.raw("document.getElementById('schedB').textContent"),
                tv.raw("document.getElementById('sched').hidden"),
                tv.raw("document.getElementById('schedB').hidden"),
                tv.raw("document.getElementById('dt').hidden"))

    d_, b_, hid, bhid, dthid = render_sched('2026-12-18', '17:30', ['12월 18일 (금)', '12월 21일 (월)'])
    W.check('④ 금 17:30 — 날짜 2026년 12월 21일 (월)', d_ == '2026년 12월 21일 (월)', d_)
    W.check('④ 금 17:30 — 2일 이상 뒤 배지 「다음 배차」', b_ == '다음 배차' and bhid is False, [b_, bhid])
    W.check('④ 금 17:30 — 스케줄 날짜 카드 보이고 오른쪽 날짜 시계는 숨김', hid is False and dthid is True, [hid, dthid])

    d_, b_, hid, bhid, dthid = render_sched('2026-12-17', '17:30', ['12월 17일 (목)', '12월 18일 (금)'])
    W.check('④ 목 17:30 — 내일 날짜 2026년 12월 18일 (금)', d_ == '2026년 12월 18일 (금)', d_)
    W.check('④ 목 17:30 — 1일 뒤 배지 「내일」', b_ == '내일' and bhid is False, [b_, bhid])

    d_, b_, hid, bhid, dthid = render_sched('2026-12-18', '09:00', ['12월 18일 (금)', '12월 21일 (월)'])
    W.check('④ 금 09:00 — 오늘이면 날짜 카드 숨김', hid is True and bhid is True and dthid is False, [hid, bhid, dthid])

    # 요약 알림 문구 — '오늘/내일/다음 배차 탭 없음'
    tv.set('T.grid = null; T.cal = {}; T.vehs = []; T.notes = {}; T.lock = false;')
    at('2026-12-18', '17:30')
    tv.set('T.wantISO = "2026-12-21"; T.gridISO = ""; drawSummary();')
    s = tv.raw("document.getElementById('sum').innerHTML")
    W.check('④ 요약 — 다음 근무일 탭 없음은 「다음 배차 탭 없음」', '다음 배차 탭 없음' in s, s)
    at('2026-12-17', '17:30')
    tv.set('T.wantISO = "2026-12-18"; T.gridISO = ""; drawSummary();')
    s = tv.raw("document.getElementById('sum').innerHTML")
    W.check('④ 요약 — 내일 탭 없음은 「내일 배차 탭 없음」', '내일 배차 탭 없음' in s, s)
    at('2026-12-18', '09:00')
    tv.set('T.wantISO = "2026-12-18"; T.gridISO = ""; drawSummary();')
    s = tv.raw("document.getElementById('sum').innerHTML")
    W.check('④ 요약 — 오늘 탭 없음은 「오늘 배차 탭 없음」', '오늘 배차 탭 없음' in s, s)

    # ── ⑤ 배포 파일 정합 — tv.html = tv/index.html, TV_VER = tv-ver.json ──
    tv_idx = open(os.path.join(ROOT, 'tv', 'index.html'), encoding='utf-8').read()
    W.check('⑤ tv/index.html — tv.html 과 바이트 동일', TV_SRC == tv_idx)
    ver_json = json.loads(open(os.path.join(ROOT, 'tv-ver.json'), encoding='utf-8').read())
    import re
    m = re.search(r"var TV_VER = '([^']+)';", TV_SRC)
    W.check('⑤ TV_VER — tv-ver.json 값과 같다', bool(m) and m.group(1) == ver_json.get('v'),
            [m and m.group(1), ver_json])

    sys.exit(W.report())


if __name__ == '__main__':
    main()
