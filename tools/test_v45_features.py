#!/usr/bin/env python3
"""v45 — 관리자 5·6·8번 기능 시험 (dukpy — 실제 apps-script.gs · index.html · sw.js)

5번) 이용자 자주 가는 구간 자동 완성 (관리자 모드 · 배차 추가/수정 · 예약 추가/수정)
     · M.recent(서버 ride_stats + M.days)에서 이용자의 상위 3개 출발→도착 구간을 뽑는다(취소 제외, 최신순 tie-break)
     · 관리자에게만 칩이 뜨고, 칩을 누르면 출발·도착(예약은 구분 자동 재분류까지)이 채워진다
6번) 출발 전 알림 (서버 farRemindTick_ · farRemindRule_ · 관리자 ON/OFF · sw.js)
     · 출발지 해남 → 15분(rem15h) / 광주권 90 / 목포권·기타 장거리 60 / 영암·은광 50 / 면단위 20 / 읍내 15
     · 취소 제외, ±5분 창, 당일·배차당 1회, 켜짐 기본, 관리자가 끄고 켤 수 있음(직원은 forbidden)
     · 그 차량 담당 직책에게만 간다 — 3329→대리(관리자 아님!) · 5988→팀장 · 3439→김주임 · 5330→위주임
     · 09~18시 밖(아침 이른 출발)에도 출발 전 알림은 보낸다
8번) 월간 운행 통계 엑셀 (.xlsx) — 요약 · 차량별 · 이용자별 · 날짜별 · 상세내역 5장, 진짜 ZIP/OOXML

    python3 tools/test_v45_features.py
"""
import io
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402
import webtest as W                                  # noqa: E402
import dukpy                                         # noqa: E402

check = G.check
G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-18'
G.TAB = '12-18'

ADMIN = G.ADMIN_TOKEN
ROLES = [('관리자', G.ADMIN_TOKEN), ('대리', G.ROLE_TOKENS['대리']), ('팀장', G.ROLE_TOKENS['팀장']),
         ('김주임', G.ROLE_TOKENS['김주임']), ('위주임', G.ROLE_TOKENS['위주임']),
         ('센터장', G.ROLE_TOKENS['센터장']), ('국장', G.ROLE_TOKENS['국장'])]

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '구간', '비고', '5988', '시간', '구간', '비고', '3439', '시간', '구간', '비고',
     '5330', '시간', '구간', '비고'],
    ['김금숙', '10:00', '현산 - 광주보훈병원', '', '박일수', '11:00', '무안 - 목포', '',
     '이순자', '12:00', '구교 주공 - 우리병원', '', '최영희', '13:00', '화산 - 해남', ''],
    ['박취소', '15:00', '현산 - 광주보훈병원 취소', '', '', '', '', '',
     '', '', '', '', '', '', '', ''],
]

# 시험용 시각 — KST h:m 를 Date.now() 로. __CLK 는 시험 안에서 바꿔 쓴다.
PRE = (
    G.PUSH_STUB + '\n'
    'var __CLK = Date.UTC(2026, 11, 17, 15 + 8, 30, 0);\n'
    'Date.now = function () { return __CLK; };\n'
    'function __kst(h, m) { return Date.UTC(2026, 11, 17, 15 + h, m, 0); }\n'
    'function __pend(i) { return "https://fcm.googleapis.com/wp/" + (String(i) * 80); }\n'
)


def pend(i):
    return 'https://fcm.googleapis.com/wp/' + (str(i) * 80)


def sub_gets():
    gets = []
    for i, (_n, tok) in enumerate(ROLES):
        gets.append({'action': 'push_sub', 'end': pend(i + 1), 'label': _n, 'auth': tok})
    return gets


def server_checks():
    # ── 1) 규칙 함수 — 6단계 (출발지 해남 15분 우선) ──────────────────────
    rules = [
        ('해남 - 광주보훈병원', 'rem15h', 15, '⏰ 15분 뒤 출발'),
        ('해남평동 - 광주', 'rem15h', 15, '⏰ 15분 뒤 출발'),
        ('해남읍 - 영암', 'rem15h', 15, '⏰ 15분 뒤 출발'),
        ('화산 - 광주', 'rem90', 90, '⏰ 1시간 30분 뒤 광주권 장거리 출발'),
        ('삼산 - 광주전대병원', 'rem90', 90, '⏰ 1시간 30분 뒤 광주권 장거리 출발'),
        ('문내 - 목포치과', 'rem60', 60, '⏰ 1시간 뒤 목포권/장거리 출발'),
        ('현산 - 목포', 'rem60', 60, '⏰ 1시간 뒤 목포권/장거리 출발'),
        ('화산 - 영암', 'rem50', 50, '⏰ 50분 뒤 영암권 출발'),
        ('화산 - 은광학교', 'rem50', 50, '⏰ 50분 뒤 영암권 출발'),
        ('화산 - 강진', 'rem50', 50, '⏰ 50분 뒤 영암권 출발'),
        # 2026-12-30 — 출발지가 영암(은광)이면 50분 전 (캡처: 영암 은광 → 구교 공간 / 해리 주공)
        ('영암 은광 → 구교 공간', 'rem50', 50, '⏰ 50분 뒤 영암권 출발'),
        ('영암 은광 → 해리 주공', 'rem50', 50, '⏰ 50분 뒤 영암권 출발'),
        ('화산 - 해남', 'rem20', 20, '⏰ 20분 뒤 면단위 출발'),
        ('구교 주공 - 우리병원', 'rem15i', 15, '⏰ 15분 뒤 관내 출발'),
    ]
    expr = 'var __rr = {}, i, x; var L = %s;' % G.js(rules)
    expr += ('for (i = 0; i < L.length; i++) { x = farRemindRule_(L[i][0]); '
             '__rr[L[i][0]] = { kind: x.kind, min: x.min, title: x.title }; }')
    expr += '__R.push(JSON.stringify(__rr));'
    r = G.block(GRID, pre=PRE, extra=expr)
    rr = json.loads(r['r'][0])
    for route, kind, mn, title in rules:
        got = rr.get(route) or {}
        check('규칙 — %-14s → %s/%d분/%s' % (route, kind, mn, title),
              got.get('kind') == kind and got.get('min') == mn and got.get('title') == title, got)

    # ── 2) 서버 흐름 — 구독 7역할 · 창 · 1회 발송 · 해당 차량 담당 직함만 ──
    extra = '\n'.join([
        'var R = {}, S = pushLoadSubs_(), E = {}, i;',
        'for (i = 0; i < S.length; i++) E[S[i].role] = S[i].end;',
        'function who(f0) { var out = [], i2; for (i2 = f0; i2 < __FETCH.length; i2++) {',
        '  var u = String(__FETCH[i2].url); for (var k in E) if (E.hasOwnProperty(k) && u === E[k]) out.push(k); }',
        '  return out.join(","); }',
        'function drain() { var ss = pushLoadSubs_(); for (var j = 0; j < ss.length; j++) pushPullFor_(ss[j].end); }',
        '__CLK = __kst(8, 24); R.before = farRemindTick_();',  # diff 96 — 창 밖
        '__CLK = __kst(8, 25); R.first = farRemindTick_(); var f0 = __FETCH.length;',
        'R.sent1 = pushFlush_(false); R.who1 = who(f0);',  # 아침 08:25 — 09~18시 밖
        'R.dae = pushPullFor_(E["대리"]); R.adm = pushPullFor_(E["관리자"]); R.team = pushPullFor_(E["팀장"]);',
        'R.joo = pushPullFor_(E["김주임"]); R.wi = pushPullFor_(E["위주임"]);',
        'R.center = pushPullFor_(E["센터장"]); R.dir = pushPullFor_(E["국장"]);',
        '__CLK = __kst(8, 30); R.again = farRemindTick_();',  # 같은 배차 다시 — 0
        '__CLK = __kst(8, 36); R.late = farRemindTick_();',  # 창(95) 밖
        # 5988 11:00 목포권 60분 → 10:00 (diff 60, 창 55..65)
        '__CLK = __kst(9, 54); R.e5988pre = farRemindTick_();',  # diff 66 — 밖
        '__CLK = __kst(9, 55) + 20000; R.e5988 = farRemindTick_(); f0 = __FETCH.length;',
        'R.sent2 = pushFlush_(false); R.who2 = who(f0);',
        'R.team2 = pushPullFor_(E["팀장"]); R.dae2 = pushPullFor_(E["대리"]); R.adm2 = pushPullFor_(E["관리자"]);',  # 3439 12:00 읍내 관내 15분 → 11:45 (diff 15, 창 10..20)
        '__CLK = __kst(11, 45) + 40000; R.e3439 = farRemindTick_(); f0 = __FETCH.length;',
        'R.sent3 = pushFlush_(false); R.who3 = who(f0);',
        'R.joo3 = pushPullFor_(E["김주임"]); R.wi3 = pushPullFor_(E["위주임"]);',  # 5330 13:00 면단위 20분 → 12:40 (diff 20, 창 15..25)
        '__CLK = __kst(12, 40) + 60000; R.e5330 = farRemindTick_(); f0 = __FETCH.length;',
        'R.sent4 = pushFlush_(false); R.who4 = who(f0);',
        'R.wi4 = pushPullFor_(E["위주임"]); R.joo4 = pushPullFor_(E["김주임"]);',  # 취소 줄(박취소 15:00 현산-광주 → 90분 = 13:30) 은 보내지 않는다
        '__CLK = __kst(13, 30) + 80000; R.cancelRow = farRemindTick_();',
        '/* 관리자 설정 — 기본 켜짐 · 직원은 못 읽고 못 바꾼다 */',
        'R.get1 = doGet({parameter: {action: "far_remind", auth: %s}}).text;' % G.js(ADMIN),
        'R.getD = doGet({parameter: {action: "far_remind", auth: %s}}).text;' % G.js(G.TOKEN),
        'R.setOff = doPost({postData: {contents: %s}}).text;' % G.js(json.dumps({
            'auth': ADMIN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'far_remind_set',
            'on': False, 'actor': '관리자'})),
        'R.get2 = doGet({parameter: {action: "far_remind", auth: %s}}).text;' % G.js(ADMIN),
        'R.setBad = doPost({postData: {contents: %s}}).text;' % G.js(json.dumps({
            'auth': G.TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'far_remind_set',
            'on': True, 'actor': '대리'})),
        '/* 꺼 둔 상태에서는 새 시각이 되어도 보내지 않는다 — 표에 새 줄 하나 추가 */',
        'R.setOff2 = doPost({postData: {contents: %s}}).text;' % G.js(json.dumps({
            'auth': ADMIN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'far_remind_set',
            'on': False, 'actor': '관리자'})),
        'var g = __SHEETS["12-18"].grid, hv = gridVehHeader(g), c = hv.cols[0], r0 = g.length;',
        'g.push([]); for (var j = 0; j <= c + 3; j++) g[r0].push("");',
        'g[r0][c] = "꺼둔시험"; g[r0][c + 1] = "09:30"; g[r0][c + 2] = "현산 - 광주보훈병원";',
        '__CLK = __kst(8, 0) + 100000; R.offTick = farRemindTick_();',
        'R.setOn = doPost({postData: {contents: %s}}).text;' % G.js(json.dumps({
            'auth': ADMIN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'far_remind_set',
            'on': True, 'actor': '관리자'})),
        '__CLK = __kst(8, 0) + 120000; R.onTick = farRemindTick_();',
        'R.msg1 = pushMessage_([{kind: "rem90", veh: "3329", time: "10:00", name: "김금숙", route: "현산 - 광주보훈병원"}]);',
        'R.msg2 = pushMessage_([{kind: "rem20", veh: "5330", time: "13:00", name: "최영희", route: "화산 - 해남"}]);',
        '__R.push(JSON.stringify(R));',
    ])
    r = G.block(GRID, pre=PRE, gets=sub_gets(), extra=extra)
    R = json.loads(r['r'][0])

    check('창 전(95분 → 96분 전)에는 보내지 않는다', R['before'].get('n') == 0, R['before'])
    check('광주권 배차(현산→광주보훈병원)는 85~95분 창에서 1건', R['first'].get('n') == 1, R['first'])
    check('아침 08:25(09~18시 밖)에도 출발 전 알림은 나간다', R['sent1'].get('sent') == 1, R['sent1'])
    check('3329 알림은 대리 기기에만 간다(관리자 아님!)', R['who1'] == '대리', R['who1'])
    d = R['dae']
    check('대리 pull — 이벤트 1건 · kind rem90', d.get('n') == 1 and (d.get('events') or [{}])[0].get('kind') == 'rem90', d)
    check('대리 알림 제목 = 「⏰ 1시간 30분 뒤 광주권 장거리 출발」', d.get('title') == '⏰ 1시간 30분 뒤 광주권 장거리 출발', d.get('title'))
    check('본문에 차량·시각·이름·구간', '3329' in (d.get('body') or '') and '10:00' in (d.get('body') or '')
          and '김금숙' in (d.get('body') or '') and '현산' in (d.get('body') or ''), d.get('body'))
    check('관리자 기기에는 3329 출발 전 알림이 가지 않는다', R['adm'].get('n') == 0, R['adm'])
    check('팀장·김주임·위주임·센터장·국장에도 가지 않는다',
          all(R[k].get('n') == 0 for k in ('team', 'joo', 'wi', 'center', 'dir')),
          [R[k].get('n') for k in ('team', 'joo', 'wi', 'center', 'dir')])
    check('같은 배차는 다시 안 보낸다(08:30 중복 0)', R['again'].get('n') == 0, R['again'])
    check('창이 지나면(08:36, 84분 전) 안 보낸다', R['late'].get('n') == 0, R['late'])

    check('목포권 5988(무안→목포) 60분 — 66분 전엔 0', R['e5988pre'].get('n') == 0, R['e5988pre'])
    check('목포권 5988 — 55분 전(창 안)에 1건', R['e5988'].get('n') == 1, R['e5988'])
    check('5988 알림은 팀장 기기에만', R['who2'] == '팀장', R['who2'])
    check('팀장 pull — 제목 「⏰ 1시간 뒤 목포권/장거리 출발」', R['team2'].get('title') == '⏰ 1시간 뒤 목포권/장거리 출발'
          and R['team2'].get('n') == 1, R['team2'].get('title'))
    check('5988 알림은 대리·관리자에게 안 간다', R['dae2'].get('n') == 0 and R['adm2'].get('n') == 0,
          [R['dae2'].get('n'), R['adm2'].get('n')])

    check('3439 읍내 관내 15분 — 11:45(15분 전)에 1건', R['e3439'].get('n') == 1, R['e3439'])
    check('3439 알림은 김주임 기기에만', R['who3'] == '김주임', R['who3'])
    check('김주임 pull — 제목 「⏰ 15분 뒤 관내 출발」', R['joo3'].get('title') == '⏰ 15분 뒤 관내 출발', R['joo3'].get('title'))
    check('3439 알림은 위주임에게 안 간다', R['wi3'].get('n') == 0, R['wi3'])

    check('5330 면단위 20분 — 12:40(20분 전)에 1건', R['e5330'].get('n') == 1, R['e5330'])
    check('5330 알림은 위주임 기기에만', R['who4'] == '위주임', R['who4'])
    check('위주임 pull — 제목 「⏰ 20분 뒤 면단위 출발」', R['wi4'].get('title') == '⏰ 20분 뒤 면단위 출발', R['wi4'].get('title'))
    check('5330 알림은 김주임에게 안 간다', R['joo4'].get('n') == 0, R['joo4'])
    check('취소된 배차는 알리지 않는다', R['cancelRow'].get('n') == 0, R['cancelRow'])

    g1 = json.loads(R['get1'])
    check('관리자 설정 기본값 — 켜짐(on)', g1.get('ok') is True and g1.get('on') is True, g1)
    check('설정 규칙 6종을 함께 돌려준다', len(g1.get('rules') or []) == 6, g1.get('rules'))
    gd = json.loads(R['getD'])
    check('직원은 출발 전 알림 설정을 못 읽는다(forbidden)', gd.get('error') == 'forbidden', gd)
    so = json.loads(R['setOff'])
    check('관리자가 출발 전 알림을 끈다', so.get('ok') is True and so.get('on') is False, so)
    g2 = json.loads(R['get2'])
    check('끈 뒤 GET 은 on:false', g2.get('on') is False, g2)
    sb = json.loads(R['setBad'])
    check('직원은 출발 전 알림 설정을 못 바꾼다(forbidden)', sb.get('error') == 'forbidden', sb)
    check('꺼 둔 동안에는 창에 들어도 보내지 않는다', R['offTick'].get('off') is True and R['offTick'].get('n') == 0, R['offTick'])
    sn = json.loads(R['setOn'])
    check('다시 켜면 on:true', sn.get('ok') is True and sn.get('on') is True, sn)
    check('다시 켠 뒤에는 새 배차가 창에서 보낸다', R['onTick'].get('n') == 1, R['onTick'])
    check('pushMessage_ — 광주권 제목', R['msg1'].get('title') == '⏰ 1시간 30분 뒤 광주권 장거리 출발', R['msg1'])
    check('pushMessage_ — 면단위 제목', R['msg2'].get('title') == '⏰ 20분 뒤 면단위 출발', R['msg2'])

    # ── 3) 정적 점검 — pushTick 이 farRemindTick_ 을 부른다 · 일반 알림 규칙은 그대로 ──
    gs = open(G.GS_PATH, encoding='utf-8').read()
    i0 = gs.find('function pushTick() {')
    i1 = gs.find('function pushSetup()', i0)
    check('pushTick 안에 farRemindTick_ 호출이 있다', 'farRemindTick_()' in gs[i0:i1], gs[i0:i1][:200])

    # 일반 배차 추가 알림(pushAllows_)은 예전처럼 관리자·대리 모두 — 출발 전 알림 필터와 별개
    r = G.block(GRID, pre=PRE, gets=sub_gets(), extra='\n'.join([
        'var S = pushLoadSubs_(), E = {}, i;',
        'for (i = 0; i < S.length; i++) E[S[i].role] = S[i].end;',
        'pushEmit_([{tab: "12-18", veh: "3329", time: "16:00", name: "일반추가", route: "해남 - 해남", key: "add|t1"}]);',
        'var f0 = __FETCH.length, res = pushFlush_(true), who = [];',
        'for (i = f0; i < __FETCH.length; i++) { for (var k in E) if (E.hasOwnProperty(k) && String(__FETCH[i].url) === E[k]) who.push(k); }',
        'res.who = who.join(","); __R.push(JSON.stringify(res));',
    ]))
    ok = json.loads(r['r'][0])
    check('일반 배차 알림 규칙(pushAllows_)은 그대로 — 관리자·대리 모두 받는다',
          set((ok.get('who') or '').split(',')) == {'관리자', '대리'}, ok)


def web_checks():
    w = W.Web('index.html')
    w.login('관리자')

    # ── 5번) 자주 가는 구간 ────────────────────────────────────────────────
    w.set("""
      M.recent = {
        '김금숙': [
          {d:'2026-12-17', veh:'3329', run:{time:'09:00', name:'김금숙', route:'구교 주공 - 우리병원'}},
          {d:'2026-12-16', veh:'3329', run:{time:'09:10', name:'김금숙', route:'구교 주공 - 우리병원'}},
          {d:'2026-12-15', veh:'5988', run:{time:'10:00', name:'김금숙', route:'평동 - 복지관'}},
          {d:'2026-12-14', veh:'3329', run:{time:'11:00', name:'김금숙', route:'북일 - 터미널'}},
          {d:'2026-12-13', veh:'3329', run:{time:'11:00', name:'김금숙', route:'평동 - 복지관'}},
          {d:'2026-12-12', veh:'3329', run:{time:'12:00', name:'김금숙', route:'목포 - 광주', cancel:true}},
          {d:'2026-12-11', veh:'3329', run:{time:'12:00', name:'김금숙', route:'출발만'}}
        ]
      };
    """)
    fr = w.val("favRoutesFor('김금숙', 3)")
    check('자주 가는 구간 — 상위 3개(최대 3)', len(fr) == 3, fr)
    check('1위 구교 주공 → 우리병원 2회', fr[0] == {'key': '구교주공|우리병원', 'from': '구교 주공', 'to': '우리병원', 'n': 2, 'last': '2026-12-17'}, fr[0])
    check('2위 평동 → 복지관 2회(최근 12-15 이 12-13 보다 먼저)', fr[1]['from'] == '평동' and fr[1]['to'] == '복지관' and fr[1]['n'] == 2, fr[1])
    check('3위 북일 → 터미널 1회', fr[2]['from'] == '북일' and fr[2]['to'] == '터미널' and fr[2]['n'] == 1, fr[2])
    check('취소된 배차(목포→광주)는 추천에서 뺀다', all(x['from'] != '목포' for x in fr), fr)
    check('출발만 있는 줄도 뺀다', all(x['to'] != '' for x in fr), fr)
    check('이름 띄어쓰기가 달라도 같은 사람으로 찾는다', w.val("favRoutesFor('김 금 숙', 3)") == fr)
    check('기록 없는 이름은 빈 목록', w.val("favRoutesFor('없는사람', 3)") == [])

    w.set("byId('e_name').value = '김금숙'; renderFavRoutes('e');")
    eh = w.html("byId('e_routes').innerHTML")
    check('관리자 배차 폼 — 자주 가는 구간 칩(최대 3)', eh.count('data-act="efavr"') == 3, eh)
    check('칩 문구 — 출발 → 도착 + 횟수', '구교 주공 → 우리병원 <i>2회</i>' in eh and '자주 가는 구간' in eh, eh)
    check('칩에 출발·도착 data 속성', 'data-f="구교 주공"' in eh and 'data-t="우리병원"' in eh, eh)

    # 칩 누르기 → 출발·도착 채우기
    w.set("""
      byId('e_from').value = ''; byId('e_to').value = ''; EDIT.from = ''; EDIT.to = '';
      onAction('efavr', { getAttribute: function (k) { return k === 'data-f' ? '구교 주공' : (k === 'data-t' ? '우리병원' : ''); } });
    """)
    check('칩 탭 — 배차 출발/도착 칸이 한 번에 채워진다',
          w.val("byId('e_from').value") == '구교 주공' and w.val("byId('e_to').value") == '우리병원',
          [w.val("byId('e_from').value"), w.val("byId('e_to').value")])
    check('칩 탭 — EDIT.from/to 도 함께', w.val('EDIT.from') == '구교 주공' and w.val('EDIT.to') == '우리병원')

    # 예약 폼 — 칩 탭으로 구분 자동 재분류까지
    w.set("""
      M.cals = []; byId('r_name').value = '김금숙'; renderFavRoutes('r');
    """)
    rh = w.html("byId('r_routes').innerHTML")
    check('관리자 예약 폼 — 자주 가는 구간 칩', rh.count('data-act="rfavr"') == 3, rh)
    w.set("""
      RES.kindManual = true; RES.kind = '관내';
      byId('r_from').value = ''; byId('r_to').value = '';
      onAction('rfavr', { getAttribute: function (k) { return k === 'data-f' ? '현산' : (k === 'data-t' ? '광주보훈병원' : ''); } });
    """)
    check('예약 칩 탭 — 출발/도착이 채워진다', w.val("byId('r_from').value") == '현산' and w.val("byId('r_to').value") == '광주보훈병원')
    check('예약 칩 탭 — 수동 구분을 풀어 구간으로 자동 재분류(장거리)',
          w.val('RES.kindManual') is False and w.val('resKindNow()') == '장거리', w.val('resKindNow()'))

    # 직원에게는 안 보인다
    w2 = W.Web('index.html')
    w2.login('대리')
    w2.set("""
      M.recent = {'김금숙': [{d:'2026-12-17', run:{route:'구교 주공 - 우리병원'}}]};
      byId('e_name').value = '김금숙'; renderFavRoutes('e');
      byId('r_name').value = '김금숙'; renderFavRoutes('r');
    """)
    check('직원(비관리자)에게는 자주 가는 구간 칩을 그리지 않는다',
          w2.html("byId('e_routes').innerHTML") == '' and w2.html("byId('r_routes').innerHTML") == '')
    w2.set("byId('e_from').value = ''; byId('e_to').value = ''; onAction('efavr', { getAttribute: function () { return 'x'; } });")
    check('직원은 칩 동작(efavr)도 무시된다', w2.val("byId('e_from').value") == '' and w2.val("byId('e_to').value") == '')

    # ── 8번) 월간 운행 통계 엑셀 ────────────────────────────────────────────
    w = W.Web('index.html')
    w.login('관리자')
    w.set("""
      RP.month = '2026-12';
      RP.data = {
        month: '2026-12', total: 5, prevMonth: '2026-11', prevTotal: 4,
        inout: { in: 3, out: 2 },
        veh: { '3329': 3, '5988': 2 },
        people: [['김금숙', 3, { '3329': 2, '5988': 1 }], ['박일수', 2, { '3329': 1, '5988': 1 }]],
        runs: [
          { date: '2026-12-17', veh: '3329', time: '09:00', name: '김금숙', route: '구교 주공 - 우리병원' },
          { date: '2026-12-17', veh: '5988', time: '10:00', name: '박일수', route: '현산 - 광주보훈병원' },
          { date: '2026-12-18', veh: '3329', time: '09:10', name: '김금숙', route: '구교 주공 - 우리병원' },
          { date: '2026-12-18', veh: '3329', time: '10:00', name: '박일수', route: '해남 - 목포' },
          { date: '2026-12-18', veh: '5988', time: '11:00', name: '김금숙', route: '평동 - 복지관' }
        ]
      };
      VEH.list = []; M.vehicles = ['3329', '5988', '3439'];
    """)
    sheets = w.val('mstatSheets(RP.data)')
    names = [s['name'] for s in sheets]
    check('월간 통계 — 5장(요약·차량별·이용자별·날짜별·상세내역)', names == ['요약', '차량별통계', '이용자별통계', '날짜별통계', '상세내역'], names)
    s1 = sheets[0]['rows']
    check('요약 — 총 운행 5건 · 관내 3 · 장거리 2', any(r[:2] == ['총 운행', 5] for r in s1) and any(r[:2] == ['관내', 3] for r in s1)
          and any(r[:2] == ['장거리', 2] for r in s1), s1[:12])
    check('요약 — 차량별 3329 3건 60% · 5988 2건 40%(담당 박대리·김팀장)', any(r[:3] == ['3329', '박대리', 3] for r in s1)
          and any(r[:3] == ['5988', '김팀장', 2] for r in s1), [r for r in s1 if len(r) >= 3][-4:])
    s2 = sheets[1]['rows']
    check('차량별통계 — 3329 관내 2 · 장거리 1 · 날짜 2일', any(r[:5] == ['3329', '박대리', 3, 2, 1] for r in s2), s2)
    check('차량별통계 — 5988 관내 1 · 장거리 1', any(r[:5] == ['5988', '김팀장', 2, 1, 1] for r in s2), s2)
    s3 = sheets[2]['rows']
    check('이용자별통계 — 김금숙 3(3329 2 · 5988 1)', s3[0][:4] == ['이용자', '총 이용 횟수', '3329', '5988']
          and s3[1][:4] == ['김금숙', 3, 2, 1] and s3[2][:4] == ['박일수', 2, 1, 1], s3)
    s4 = sheets[3]['rows']
    check('날짜별통계 — 12-17/12-18 두 날 + 차량별·관내·장거리', s4[1][:8] == ['2026-12-17', '목', 2, 1, 1, 0, 1, 1]
          and s4[2][:8] == ['2026-12-18', '금', 3, 2, 1, 0, 2, 1] and s4[3][:3] == ['합계', '', 5], s4)
    s5 = sheets[4]['rows']
    check('상세내역 — 5건 + 구분(장거리/관내)', len(s5) == 6 and s5[0] == ['날짜', '요일', '차량', '시간', '이용자', '구간', '구분']
          and s5[2][6] == '장거리' and s5[1][6] == '관내', s5)

    # 진짜 xlsx(ZIP) 바이트인지 — 파이썬 zipfile 로 열어 OOXML 확인
    blist = w.val('xlsxBytes(mstatSheets(RP.data))')
    data = bytes(bytearray(blist))
    zf = zipfile.ZipFile(io.BytesIO(data))
    znames = zf.namelist()
    check('xlsx — ZIP 이고 5장 워크시트가 들어 있다',
          data[:2] == b'PK' and len([n for n in znames if n.startswith('xl/worksheets/sheet')]) == 5, znames)
    wb = zf.read('xl/workbook.xml').decode('utf-8')
    check('xlsx — 워크북에 시트 이름 5개(한글)', all(nm in wb for nm in names), wb[:300])
    sh1 = zf.read('xl/worksheets/sheet1.xml').decode('utf-8')
    sh4 = zf.read('xl/worksheets/sheet4.xml').decode('utf-8')
    check('xlsx — 요약 시트에 총 운행·이용자 수', '총 운행' in sh1 and '이용자 수' in sh1, sh1[:200])
    check('xlsx — 날짜별 시트에 2026-12-18 값', '2026-12-18' in sh4 and '12-18' not in sh4.replace('2026-12-18', ''), sh4[:200])

    # 미리보기 · 내려받기 버튼 HTML
    w.set("MSX.preview = ''; MSX.msg = '';")
    mh = w.html('mstatAdmHtml()')
    check('관리자 월간 통계 화면 — 내려받기 버튼 · 월 이동 · 자료 요약',
          'data-act="mstatdl"' in mh and '월간 운행 통계 .xlsx 내려받기' in mh and 'data-act="rpm"' in mh
          and '2026년 12월' in mh and '5건' in mh, mh[:400])
    w.set("MSX.preview = '<div>요약</div>';")
    check('미리보기 — 시트 5장 줄 수 표시', '요약' in w.html('mstatAdmHtml()'))

    # ── 6번) 관리자 [출발 전 알림] 화면 ─────────────────────────────────────
    secs = w.val('admSecList()')
    sv = {x['v']: x for x in secs}
    check('관리자 메뉴에 월간 통계 엑셀·출발 전 알림 타일이 있다', 'mstat' in sv and 'remind' in sv
          and sv['remind']['t'] == '출발 전 알림', list(sv))
    check('출발 전 알림 타일 설명 — 장거리 1시간 · 관내 15분 전', '장거리 1시간' in sv['remind']['s'] and '관내 15분' in sv['remind']['s'], sv['remind'])

    w.set("FARR.ok = true; FARR.on = true; FARR.at = ''; FARR.by = ''; FARR.msg = ''; FARR.err = '';")
    fh = w.html('farRemindAdmHtml()')
    check('설정 화면 — 켜짐 배지 + 알림 끄기 버튼', '켜짐' in fh and 'data-act="farremind"' in fh and '알림 끄기' in fh, fh[:400])
    check('설정 화면 — 안내 문구 「장거리 1시간 · 관내 15분 전 … 광주권 1시간 30분 · 영암 50분 · 면단위 20분」',
          '장거리 1시간 · 관내 15분 전' in fh and '광주권 1시간 30분' in fh and '영암 50분' in fh and '면단위 20분' in fh, fh[:500])
    check('설정 화면 — 해당 차량 담당 직책에게만 보낸다는 안내', '3329 대리' in fh and '관리자에게는 보내지 않습니다' in fh, fh[:300])
    w.set("FARR.ok = true; FARR.on = false; FARR.at = '2026-12-18 18:00:00'; FARR.by = '관리자';")
    fh2 = w.html('farRemindAdmHtml()')
    check('설정 화면 — 꺼짐 상태면 꺼짐 배지 + 알림 켜기 버튼 + 마지막 변경', '꺼짐' in fh2 and '알림 켜기' in fh2
          and '2026-12-18 18:00:00' in fh2 and '알림 끄기' not in fh2, fh2[:400])

    # 관리자 구역 전환(aseg)이 mstat·remind 를 받아들인다
    w.set("ADM.seg = 'log'; onAction('aseg', { getAttribute: function () { return 'mstat'; } });")
    check('aseg — mstat 구역으로 바뀐다', w.val('ADM.seg') == 'mstat', w.val('ADM.seg'))
    w.set("onAction('aseg', { getAttribute: function () { return 'remind'; } });")
    check('aseg — remind 구역으로 바뀐다', w.val('ADM.seg') == 'remind', w.val('ADM.seg'))
    check('admBodyHtml — remind 구역 본문이 출발 전 알림 화면', '출발 전 알림' in w.html('admBodyHtml()'))
    w.set("ADM.seg = 'mstat';")
    check('admBodyHtml — mstat 구역 본문이 월간 통계 화면', '월간 운행 통계 .xlsx' in w.html('admBodyHtml()'))

    # 큰글씨(lg) 차량 탭 세그먼트 바 — 건수·동그라미 겹침 방지 CSS (2026-12-18 지시)
    src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('lg 차량 탭 겹침 방지 CSS — .seg:not(.admseg) 버튼을 축소한다',
          'html[data-fs="lg"] .seg:not(.admseg) button{flex:1 1 0;gap:.1rem;padding:0 .08rem;font-size:.72rem' in src
          and 'html[data-fs="lg"] .seg:not(.admseg) button .vc{font-size:.56rem' in src
          and 'html[data-fs="lg"] .seg:not(.admseg) button .dot{width:.28rem' in src, '')


def sw_checks():
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    pre = "var self = { addEventListener: function () {}, registration: {} };\n"
    out = dukpy.evaljs(pre + sw + """
      ; JSON.stringify({
        one: pushText({events: [{kind: 'rem90', veh: '3329', time: '10:00', name: '김금숙', route: '현산 - 광주보훈병원'}]}),
        two: pushText({events: [{kind: 'rem15h', veh: '3329', time: '10:00', name: '김금숙', route: '해남 - 광주'},
                                 {kind: 'rem20', veh: '5330', time: '13:00', name: '최영희', route: '화산 - 해남'}]}),
        notice: pushText({events: [{kind: 'notice', name: '공지 테스트'}]}),
        add: pushText({events: [{veh: '3329', time: '09:30', name: '김금숙', route: '구교 - 우리병원'}]})
      })
    """)
    o = json.loads(out)
    check('sw.js — 광주권 출발 전 알림 제목', o['one'].get('title') == '⏰ 1시간 30분 뒤 광주권 장거리 출발'
          and o['one'].get('kind') == 'remind' and '3329 10:00 김금숙' in o['one'].get('body', ''), o['one'])
    check('sw.js — 여러 건이면 「… 외 1건」', o['two'].get('title') == '⏰ 15분 뒤 출발 외 1건' and o['two'].get('kind') == 'remind', o['two'])
    check('sw.js — 공지·일반 추가 알림은 그대로', o['notice'].get('kind') == 'notice' and o['add'].get('title') == '3329 09:30 김금숙', [o['notice'], o['add']])
    check('sw.js — 출발 전 알림은 시간 제한 밖에도 띄운다(코드 확인)',
          'isRem' in sw and 'pushTimeOk_' in sw and 'rem15h' in sw and 'rem90' in sw)


def main():
    server_checks()
    web_checks()
    sw_checks()
    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
