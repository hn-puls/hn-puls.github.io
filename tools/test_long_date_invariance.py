#!/usr/bin/env python3
"""장거리 예약 순번 — **날짜 탭 전환·오늘 탭 사라짐에도 순번 고정** 검증 (2026-12-23 chris님 지시).

실제 시트 상황(2026-12-23 저녁):
  · 본 시트 날짜 탭은 '12/24' 하나만 남았다 — '12/23' 탭은 사라져 오늘 다녀온 강현수 3329 실제 운행이
    날짜 탭에는 없다. 그 기록은 12/24 탭 O~R열 '장거리 3건' 메모 `12.21-5988 / 12.23 - 3329 / 12.24 - 3439`
    에만 남아 있다.
  · v109 는 이 메모에서 `iso >= today` (오늘 포함)를 잘라 버려 12.23-3329 앵커를 잃었다 →
    1/4 김계선이 3329 예정(틀림), 1/6 양기호 5988(틀림) 로 한 칸씩 밀렸다.
  · 규칙은 LRU 큐: 3439→5988→3329 기본 순환에서 다녀온 차를 맨 뒤로 보낸다.
    어제까지 3439·5988 → 오늘 3329 → 내일 12/24 3439 배차 → 다음은 반드시 5988.
  · 어느 날짜 탭(12/23·12/24·1/4…)을 보고 있든 예약 탭 순번은 한 가지로 같아야 한다.

  python3 tools/test_long_date_invariance.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W  # noqa: E402

TODAY = '2026-12-23'
NOWM_MORNING = 8 * 60 + 25      # 08:25 — 09:00 강현수 예약 전
NOWM_EVENING = 19 * 60 + 46     # 19:46 — 강현수 60분 지나 예약완료


def res(n, date, time, name, veh='미정', status='예약', kind='장거리', frm='해남', to='광주조대병원'):
    return ('{n:%d,date:"%s",time:"%s",name:"%s",veh:"%s",status:"%s",kind:"%s",from:"%s",to:"%s"}'
            % (n, date, time, name, veh, status, kind, frm, to))


def build(w, days, reserves, cals, today=TODAY):
    w.set('''
var __DAYS = %s;
var __RES = %s;
var __CALS = %s;
M.today = %s;
M.days = __DAYS;
M.reserves = __RES;
M.cals = __CALS;
''' % (days, reserves, cals, '"%s"' % today))


# 실제 12/24 탭(2026-12-23 19:46 읽기)의 장거리 관련 부분 — 3439 김정남 13:00 해남-광주조대병원,
# O~R열 메모 '12.21-5988 / 12.23 - 3329 / 12.24 - 3439' (칸 사이에 공백이 있는 그대로)
TAB_1224 = ('[{id:"2026-12-24",notes:["1/4(월)까지  은광학교 이용(1/6방학)",'
            '"1/6(수) 08:10,08:20 전예은,김성님 - 은광학교",'
            '"12.21-5988 / 12.23 - 3329 / 12.24 - 3439",'
            '"12/24(목) 김정남 13:00 해남 - 광주조대병원"],vehicles:[')
# 차량 순서·줄은 실제 탭처럼: 3329(관내만) · 5988(은광 통학) · 3439(장거리 김정남 + 관내)
TAB_1224 += ('{no:"3329",runs:[{name:"윤은혜",time:"8:30",route:"한자리 - 지회"},{name:"이동재",time:"14:15",route:"지회 - 해남터미널"}]},'
             '{no:"5988",runs:[{name:"전예은",time:"8:10",route:"구교 공간 - 영암 은광"},{name:"김성님",time:"8:20",route:"해리 주공 - 영암 은광"},{name:"김성님",time:"14:00",route:"영암 은광 - 해리 주공"}]},'
             '{no:"3439",runs:[{name:"서달막",time:"8:25",route:"현산 덕흥 - 지회"},{name:"김정남",time:"13:00",route:"해남 - 광주조대병원"}]}'
             ']}]')

# 오늘(12/23) 탭 — 저녁에 본 시트에서 사라졌지만 아침에는 있던 탭
TAB_1223 = ('[{id:"2026-12-23",notes:["12.18-3439 / 12.21-3329 / 12.21-5988"],vehicles:['
            '{no:"3329",runs:[{name:"강현수",time:"9:00",route:"지회 - 광주조대병원"}]},'
            '{no:"5988",runs:[{name:"전예은",time:"8:10",route:"구교 공간 - 영암 은광"},{name:"김성님",time:"8:20",route:"해리 주공 - 영암 은광"},{name:"김금숙",time:"9:10",route:"주공 2차 - 우리 병원"}]},'
            '{no:"3439",runs:[{name:"5330",time:"",route:""}]}]}]')

CALS = ('[{tab:"12월달력",year:2026,month:12,days:{"23":["김재성연차"],"28":["박대리 연차"],"30":["김재성연차"],"31":["김재성연차"]}},'
        '{tab:"27년 01월",year:2027,month:1,days:{"11":["박대리 연차"]}}]')

# 실제 예약현황(2026-12-23 19:46 읽기)의 장거리 예약 그대로 — 오늘 이후 것만(지난 건·관내 제외)
RES_LIVE = ('[' + ','.join([
    res(6, '2026-12-23', '09:00', '강현수', frm='지회', to='광주조대병원'),
    res(12, '2026-12-24', '13:00', '김정남', frm='해남', to='광주조대병원'),
    res(11, '2027-01-04', '10:00', '김계선', frm='해남', to='광주시립요양원'),
    res(17, '2027-01-06', '09:00', '양기호', frm='지회', to='화순전대병원'),
    res(15, '2027-01-06', '09:30', '박현자', frm='현산', to='목포치과'),
    res(14, '2027-01-06', '14:00', '전예은,김성님', frm='목포평화광장', to='해남'),
    res(7, '2027-01-11', '09:10', '홍영묘', frm='해남', to='광주밝은안과'),
    res(16, '2027-01-13', '13:00', '양기호', frm='지회', to='화순전대병원'),
    res(8, '2027-01-18', '12:30', '정석기', frm='해남', to='광주조대병원'),
    res(9, '2027-01-19', '13:00', '임상옥', frm='해남내사', to='광주보라안과'),
    res(2, '2027-01-20', '09:00', '김석', frm='해남평동', to='광주전대병원'),
]) + ']')

# LRU 규칙대로면: 12/24 3439 배차 → 1/4 5988 → 1/6 3329·3439·5988 → 1/11 3439(3329 연차) → ...
EXPECT_AFTER_1224 = [
    ('12', {'no': '3439', 'actual': True}),   # 12/24 김정남 = 3439 배차됨
    ('11', '5988'),    # 1/4 김계선
    ('17', '3329'),    # 1/6 09:00 양기호
    ('15', '3439'),    # 1/6 09:30 박현자
    ('14', '5988'),    # 1/6 14:00 전예은,김성님
    ('7', '3439'),     # 1/11 홍영묘 — 3329 박대리 연차라 건너뜀
    ('16', '3329'),    # 1/13 양기호
    ('8', '5988'),     # 1/18 정석기
    ('9', '3439'),     # 1/19 임상옥
    ('2', '3329'),     # 1/20 김석
]



def main():
    w = W.Web('index.html')

    # ── ① 실제 저녁 상황: 12/23 탭이 사라지고 12/24 탭만 — 메모의 오늘(12.23-3329)을 이력으로 ──
    build(w, TAB_1224, RES_LIVE, CALS)
    w.set('var QA = longQueueFromTail(M.days, "2026-12-23");')
    W.check('① 장거리 3건 메모 — 오늘(12.23-3329) 포함 [3439,5988,3329]',
            w.val('QA') == ['3439', '5988', '3329'], w.val('QA'))
    w.set('var P1 = longPlanMap(M.reserves, M.days, "2026-12-23", %d);' % NOWM_EVENING)
    for key, want in EXPECT_AFTER_1224:
        got = w.val('(P1["%s"] === undefined ? null : P1["%s"])' % (key, key))
        W.check('① 저녁 19:46 12/23 탭 없음 — %s = %s' % (key, want), got == want, got)
    W.check('① 12/23 강현수(60분 지남) plan 없음 · 예약완료',
            w.val('P1["6"] === undefined') and '예약완료' in w.html(
                'resCard((function(){for(var i=0;i<M.reserves.length;i++)if(M.reserves[i].n===6)return M.reserves[i];})(), P1, "2026-12-23", %d)' % NOWM_EVENING),
            '')
    h12 = w.html('resCard((function(){for(var i=0;i<M.reserves.length;i++)if(M.reserves[i].n===12)return M.reserves[i];})(), P1, "2026-12-23", %d)' % NOWM_EVENING)
    h11 = w.html('resCard((function(){for(var i=0;i<M.reserves.length;i++)if(M.reserves[i].n===11)return M.reserves[i];})(), P1, "2026-12-23", %d)' % NOWM_EVENING)
    W.check('① 카드 — 12/24 김정남 「3439 배차됨」', '<span class="rveh ok">3439 배차됨</span>' in h12 and '예정' not in h12, h12[-200:])
    W.check('① 카드 — 1/4 김계선 「5988 예정」', '<span class="rveh plan">5988 예정</span>' in h11, h11[-200:])

    # ── ② 아침 상황: 12/23 탭이 아직 있고 08:25(강현수 예약 전) + 12/24 탭에 김정남 3439 배차 ──
    days_both = '[' + TAB_1223[1:-1] + ',' + TAB_1224[1:-1] + ']'
    build(w, days_both, RES_LIVE, CALS)
    w.set('var P2 = longPlanMap(M.reserves, M.days, "2026-12-23", %d);' % NOWM_EVENING)
    for key, want in EXPECT_AFTER_1224:
        got = w.val('(P2["%s"] === undefined ? null : P2["%s"])' % (key, key))
        W.check('② 저녁 19:46 12/23 탭 있음 — %s = %s' % (key, want), got == want, got)
    w.set('var P2m = longPlanMap(M.reserves, M.days, "2026-12-23", %d);' % NOWM_MORNING)
    W.check('② 아침 — 12/23 강현수 3329 배차됨', w.val('P2m["6"]') == {'no': '3329', 'actual': True}, w.val('P2m["6"]'))
    for key, want in EXPECT_AFTER_1224:
        got = w.val('(P2m["%s"] === undefined ? null : P2m["%s"])' % (key, key))
        W.check('② 아침 08:25 — %s = %s' % (key, want), got == want, got)

    # ①(탭 없음)과 ②(탭 있음)의 미래 순번이 완전히 같은가 — 탭 전환·탭 사라짐 불변성
    w.set('var FUT1 = JSON.stringify(["11","17","15","14","7","16","8","9","2"].map(function(k){return P1[k];}));')
    w.set('var FUT2 = JSON.stringify(["11","17","15","14","7","16","8","9","2"].map(function(k){return P2[k];}));')
    W.check('③ 12/23 탭 유무와 관계없이 미래 순번 동일', w.val('FUT1') == w.val('FUT2'), w.val('FUT1') + ' vs ' + w.val('FUT2'))
    w.set('var FUT2m = JSON.stringify(["11","17","15","14","7","16","8","9","2"].map(function(k){return P2m[k];}));')
    W.check('③ 아침(08:25)·저녁(19:46) 미래 순번 동일', w.val('FUT1') == w.val('FUT2m'), w.val('FUT2m'))

    # ── ④ 배차 탭에서 보는 날짜(S.date)를 바꿔도 예약 탭 순번 목록은 같다 ──
    build(w, TAB_1224, RES_LIVE, CALS)
    w.set('''
S.date = "2026-12-24"; S.tab = "res"; S.sel = "2026-12-23"; RES.fil = "all"; RES.past = false;
renderRes();
var H_A = byId("pRes").innerHTML; H_A = H_A.slice(H_A.indexOf("rlist"));
S.date = "2027-01-04";
renderRes();
var H_B = byId("pRes").innerHTML; H_B = H_B.slice(H_B.indexOf("rlist"));
S.date = "2026-12-23";
renderRes();
var H_C = byId("pRes").innerHTML; H_C = H_C.slice(H_C.indexOf("rlist"));
''')
    W.check('④ 보는 날짜 12/24 ↔ 1/4 ↔ 12/23 — 예약 목록 HTML 완전히 동일',
            w.html('H_A') == w.html('H_B') == w.html('H_C') and w.html('H_A') != '',
            w.html('H_A')[:120])
    W.check('④ 예약 탭 화면에 「5988 예정」·「3329 예정」·「3439 배차됨」이 보인다',
            '5988 예정' in w.html('H_A') and '3329 예정' in w.html('H_A') and '3439 배차됨' in w.html('H_A'), '')

    # ── ⑤ 메모의 내일 이후(12.24-3439)는 이력으로 쓰지 않는다 ──
    days_note_only = ('[{id:"2026-12-24",notes:["12.21-5988 / 12.23 - 3329 / 12.24 - 3439"],vehicles:['
                      '{no:"3329",runs:[]},{no:"5988",runs:[]},{no:"3439",runs:[]}]}]')
    res5 = '[' + res(51, '2026-12-24', '13:00', '김정남') + ',' + res(52, '2027-01-04', '10:00', '김계선') + ']'
    build(w, days_note_only, res5, CALS)
    w.set('var P5 = longPlanMap(M.reserves, M.days, "2026-12-23", %d);' % NOWM_EVENING)
    W.check('⑤ 12/24 실제 배차 없이 메모만 — 김정남 3439 예정(메모의 12.24-3439를 미리 당기지 않음)',
            w.val('P5["51"]') == '3439', w.val('P5["51"]'))
    W.check('⑤ 그 다음 1/4 김계선 5988 예정', w.val('P5["52"]') == '5988', w.val('P5["52"]'))

    # ── ⑥ 어제 탭(12/22)이 남아 있어도 오늘 탭(12/23)이 없으면 3건 메모를 이력으로 ──
    days_prev = ('[{id:"2026-12-22",notes:[],vehicles:['
                 '{no:"3329",runs:[{name:"박현자",time:"9:30",route:"현산 - 목포치과"}]},'
                 '{no:"5988",runs:[{name:"김세진",time:"8:30",route:"해남 내사 - 목포이봉섭내과"}]},'
                 '{no:"3439",runs:[]}]},' + TAB_1224[1:-1] + ']')
    build(w, days_prev, RES_LIVE, CALS)
    w.set('var P6 = longPlanMap(M.reserves, M.days, "2026-12-23", %d);' % NOWM_EVENING)
    for key, want in EXPECT_AFTER_1224:
        got = w.val('(P6["%s"] === undefined ? null : P6["%s"])' % (key, key))
        W.check('⑥ 어제 탭 남아 있음 + 오늘 탭 없음 — %s = %s' % (key, want), got == want, got)

    # ── ⑦ LRU 기본 규칙 확인 — 어제 3439 · 오늘 3329 다녀왔고 내일 3439 배차 → 다음은 5988 ──
    w.set('var Q7 = longQueue([{id:"2026-12-22",vehicles:[{no:"3439",runs:[{name:"김일호",time:"9:30",route:"문내 - 광주보훈병원"}]}]},'
          '{id:"2026-12-23",vehicles:[{no:"3329",runs:[{name:"강현수",time:"9:00",route:"해남 - 광주조대병원"}]}]}], "2026-12-23");')
    W.check('⑦ LRU — 어제 3439 · 오늘 3329 → 대기열 맨 앞은 5988 ([5988,3439,3329])',
            w.val('Q7') == ['5988', '3439', '3329'] and w.val('Q7[0]') == '5988', w.val('Q7'))

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
