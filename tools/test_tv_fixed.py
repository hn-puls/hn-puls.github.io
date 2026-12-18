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


def today_day():
    """오늘(2026-12-18) 예약 2건(지난 시각·이미 배차됨) + 장거리 1건 + 전달 1건."""
    return {
        'dow': 5,
        'fixed': [FIXED_LINE],
        'notes': [
            '12/18(금) 김일호 09:30 문내외암길44 - 광주보훈병원 (재가)',
            '12/18(금) 송철섭 09:50 현산 - 우리병원 (재가)',
            '12/21(월) 박현자 09:30 현산 - 목포치과 (재가)',
            '손춘남 (입원)',
        ],
        'vehicles': [
            {'no': '3439', 'runs': [{'time': '09:30', 'name': '김일호', 'route': '문내외암길44 - 광주보훈병원'}]},
            {'no': '5988', 'runs': [{'time': '09:50', 'name': '송철섭', 'route': '현산 - 우리병원'}]},
        ],
        'gridISO': '2026-12-18',
    }


def main():
    w = W.Web('tv.html')
    w.set('todayISO = function(){ return "2026-12-18"; }; T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {};')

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
    W.check('TV 화면 — 오늘 요일(금) 줄 앞에도 요일 태그 (금,월) 를 맨 앞 칸에',
            '<span class="rd">(금,월)</span><span class="rtm">10:00, 15:40</span>' in h, h)
    W.check('TV 화면 — 배차됨은 구간 오른쪽 배지(b-done)로 그대로',
            '<i class="b-done">배차됨</i>' in h, h)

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
    W.check('한 시각만 — 오늘 요일 줄에도 요일 태그 (금,월) 맨 앞',
            '<span class="rd">(금,월)</span>' in h2, h2)
    W.check('내부 — fixedMissing 이 15:40 한 건', w.val('fixedMissing(__D2, 5)') == [
        {'name': '박일수', 'time': '15:40', 'route': '우리병원 - 화산 월호', 'raw': FIXED_LINE}],
        w.val('fixedMissing(__D2, 5)'))

    # ── ④ 다른 요일 줄 ──────────────────────────────────────
    w.set('var __D3 = %s;' % json.dumps(day(dow=2), ensure_ascii=False))   # 화요일 — (금,월) 줄은 오늘 것이 아니다
    fx3 = w.val('reserveModel(__D3)')['fixed']
    W.check('다른 요일 — today=false, 배차됨 아님', fx3 and fx3[0]['today'] is False and fx3[0]['done'] is False, fx3)
    W.check('다른 요일 — 요일 태그 (금,월)', fx3 and fx3[0]['dayTag'] == '(금,월)', fx3 and fx3[0].get('dayTag'))
    W.check('다른 요일 — 화면 왼쪽 칸에 요일 태그', '(금,월)' in w.html('reserveHtml(reserveModel(__D3))'), w.html('reserveHtml(reserveModel(__D3))')[:300])
    W.check('다른 요일 — 요일 태그가 맨 앞 칸에 그대로',
            '<span class="rd">(금,월)</span><span class="rtm">10:00, 15:40</span>' in w.html('reserveHtml(reserveModel(__D3))'),
            w.html('reserveHtml(reserveModel(__D3))'))

    # ── ④b 오늘 요일 (매일) 줄도 태그를 그대로 보여 준다 · 앞 공백 허용 ──
    w.set('var __D5 = %s;' % json.dumps(day(both=False, one=True, extra_fixed=['(매일) 박찬영 오후 13:05 복지관 - 집']), ensure_ascii=False))
    fx5 = w.val('reserveModel(__D5)')['fixed']
    daily = [x for x in fx5 if x['name'] == '박찬영']
    W.check('TV (매일) 줄 — 금요일에 today=true · dayTag=(매일)',
            daily and daily[0]['today'] is True and daily[0]['dayTag'] == '(매일)', daily)
    h5 = w.html('reserveHtml(reserveModel(__D5))')
    W.check('TV (매일) 줄 화면 — 태그 (매일) 맨 앞 칸',
            '<span class="rd">(매일)</span><span class="rtm">13:05</span>' in h5, h5)

    # ── ⑤ 여러 줄이면 줄 수만큼 ─────────────────────────────
    w.set('var __D4 = %s;' % json.dumps(day(extra_fixed=['(금) 이성근 9시 해남-화산']), ensure_ascii=False))
    fx4 = w.val('reserveModel(__D4)')['fixed']
    W.check('고정 운행 2줄이면 2항목', len(fx4) == 2, fx4)
    W.check('한 시각짜리는 times 하나', fx4 and fx4[1]['times'] == ['09:00'], fx4 and fx4[1].get('times'))
    h4 = w.html('reserveHtml(reserveModel(__D4))')
    W.check('TV 2줄 모두 요일 태그를 앞 칸에 (금,월)·(금)',
            '<span class="rd">(금,월)</span>' in h4 and '<span class="rd">(금)</span>' in h4, h4)

    # ── ⑥ 오늘 예약 비숨김 — 지난 시각·배차됨이어도 오늘 예약은 접지(숨기지) 않는다 ──
    w.set('todayISO = function(){ return "2026-12-18"; }; T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.notes = {};')
    w.set('var __DT = %s;' % json.dumps(today_day(), ensure_ascii=False))
    rvT = w.val('reserveModel(__DT)')
    W.check('오늘 예약 — 지난·배차된 건 포함 2건 모두 모델에 남는다',
            len(rvT['today']) == 2 and [x['name'] for x in rvT['today']] == ['김일호', '송철섭'], rvT['today'])
    W.check('오늘 예약 — 배차됨(done)과 hide 순번(>=0)은 모델에 그대로',
            rvT['today'][0]['done'] is True and rvT['today'][0]['hide'] >= 0 and rvT['today'][1]['hide'] >= 0, rvT['today'])
    hT = w.html('reserveHtml(reserveModel(__DT))')
    W.check('오늘 예약 줄 2개 모두 그려진다', hT.count('class="rrow today"') == 2, hT.count('class="rrow today"'))
    W.check('오늘 예약 줄 — data-hide 없음(접기 대상에서 제외)', 'data-hide' not in hT, hT)
    W.check('오늘 구역 머리글 — 2 (1/2 아님)', '<span>오늘</span><span class="ln"></span><b>2</b>' in hT, hT)
    W.check('패널 건수 — 3건 그대로 (2/3 아님)', '<span class="rcnt">3건</span>' in hT, hT)

    # 오늘 줄에 data-hide 가 얹혀 있어도 panelHideOrder 는 오늘(today) 줄을 절대 고르지 않는다
    w.set("var __h1={className:'rrow today', getAttribute:function(k){return k==='data-hide'?'570':null;}};"
          "var __h2={className:'rrow today', getAttribute:function(k){return k==='data-hide'?'590':null;}};"
          "var __h3={className:'rrow', getAttribute:function(k){return k==='data-hide'?'120':null;}};"
          "var __h4={className:'rrow dim', getAttribute:function(k){return null;}};"
          "var __hcol={querySelectorAll:function(){return [__h1,__h2,__h3,__h4];}};")
    pick = w.raw('(function(){ var l=panelHideOrder(__hcol); return l.length + ":" + (l[0]===__h3); })()')
    W.check('panelHideOrder — 오늘 줄은 건너뛰고 다른 구역 data-hide 줄만 고른다', pick == '1:true', pick)

    # resRowHtml 직접 — today + hide 여도 data-hide 미출력, 다른 구역이면 data-hide 유지
    hNow = w.html("resRowHtml({date:'2026-12-18',name:'김일호',time:'09:30',route:'문내외암길44 - 광주보훈병원',memo:'재가',done:true,hide:570}, 'today')")
    hOth = w.html("resRowHtml({date:'2026-12-18',name:'홍길동',time:'09:30',route:'해남 - 우리병원',memo:'',done:false,hide:120}, '')")
    W.check('resRowHtml(today) — data-hide 없음', 'data-hide' not in hNow and 'rrow today' in hNow, hNow)
    W.check('resRowHtml(다른 구역) — data-hide 유지', 'data-hide="120"' in hOth, hOth)

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
