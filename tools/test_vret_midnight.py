#!/usr/bin/env python3
"""복귀중(vret) 자정 자동 해제 시험 (2026-12-18 지시) — Apps Script · 웹/앱 · TV

  · Apps Script: 날짜가 지난 복귀 항목은 응답에서 빠질 뿐 아니라 저장소(veh.return.v1)에서도 지운다.
    `?action=vret` · `?action=tabs` · presence 응답 모두 오늘(KST) 것만 준다.
    자정이 지나 날짜(today)가 바뀌면 첫 조회에서 바로 빈 상태가 되고 저장소도 비워진다.
    pushTick 안전망(vretPrune_)과 veh_return 저장 시 지난 값 정리.
  · index.html: vretMap·vretOf 가 어제 값을 무시하고, 자정이 지나면 vretDayTick 이
    RET.map 을 비워 상단 「복귀」 칩·황금 배너를 해제한다(앱이 열려 있거나 응답이 늦어도).
  · tv.html: 1초 시계 틱(drawClock)이 날짜가 바뀐 순간 T.vret 을 비우고 배너를 다시 그린다.

    python3 tools/test_vret_midnight.py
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

check = W.check
GS_PATH = os.path.join(ROOT, 'apps-script.gs')
GS = open(GS_PATH, encoding='utf-8').read()
INDEX = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
TV = open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read()

G.GS_PATH = GS_PATH
G.GS_TODAY = '2026-12-14'          # 12-14 탭이 오늘 탭 · 가짜 시계는 2026-12-14 12:00 KST

GRID = [
    ['12월 14일 (월)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def server_checks():
    T = G.js(G.TOKEN)
    gets = []

    def js(code):
        gets.append(code)

    # 1) 어제 + 오늘 + 깨진 항목이 섞여 있을 때 — 오늘 것만 응답하고 저장소에서도 지운다
    js("__G.push(doGet({parameter:{action:'vret', auth:%s}}).text);" % T)
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : JSON.parse(__PROPS['veh.return.v1'])}));")
    # 2) 자정이 지났다(2026-12-15) — 오늘 것도 어제 것이 되어 응답이 비고 저장소도 사라진다
    js('''kstToday = function () { return '2026-12-15'; };
      __G.push(doGet({parameter:{action:'vret', auth:%s}}).text);
      __G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : __PROPS['veh.return.v1']}));''' % T)
    # 3) 새 날(12-15)에 어제(12-14) + 오늘(12-15) 이 섞여 있으면 tabs·presence 모두 오늘 것만
    js('''__PROPS['veh.return.v1'] = JSON.stringify({
        '3329': {date:'2026-12-14', time:'18:10', at:1, by:'대리'},
        '5988': {date:'2026-12-15', time:'09:00', at:2, by:'팀장'}});''')
    js("__G.push(doGet({parameter:{action:'tabs', auth:%s}}).text);" % T)
    js("__G.push(JSON.stringify(presencePing('대리', %s, '', '')));" % T)
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : JSON.parse(__PROPS['veh.return.v1'])}));")
    # 4) pushTick 안전망 — 날짜가 바뀐 뒤 1분 틱에서도 어제 복귀중이 지워진다
    js('''__PROPS['veh.return.v1'] = JSON.stringify({'3329': {date:'2026-12-14', time:'18:10', at:1, by:'대리'}});''')
    js("__G.push(JSON.stringify(vretPrune_()));")
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : __PROPS['veh.return.v1']}));")
    # 5) 정리할 것이 없으면 저장소를 건드리지 않는다(false)
    js("__G.push(JSON.stringify(vretPrune_()));")
    # 6) veh_return 저장 때도 지난 값은 함께 정리
    js('''__PROPS['veh.return.v1'] = JSON.stringify({
        '3439': {date:'2026-12-14', time:'11:00', at:3, by:'김주임'},
        '5988': {date:'2026-12-15', time:'09:00', at:2, by:'팀장'}});''')
    js("__G.push(doPost({postData:{contents:%s}}).text);" % G.js(json.dumps({
        'secret': 'pickle-bus-2026', 'action': 'veh_return', 'op': 'set', 'veh': '3329',
        'auth': G.TOKEN, 'actor': '대리'})))
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : JSON.parse(__PROPS['veh.return.v1'])}));")

    pre = ("__PROPS['veh.return.v1'] = JSON.stringify({\n"
           "  '3329': {date:'2026-12-13', time:'18:10', at:1, by:'대리'},\n"
           "  '5988': {date:'2026-12-14', time:'14:30', at:2, by:'팀장'},\n"
           "  '3439': {date:'', time:'', at:0, by:''}});\n")
    r = G.block(GRID, gets=gets, pre=pre)
    g = r['g']

    v1 = json.loads(g[0])
    check('vret 조회 — 오늘(12-14) 것만 응답', list(v1.get('returns', {}).keys()) == ['5988'], v1)
    check('vret 조회 — date 가 오늘', v1.get('date') == '2026-12-14', v1.get('date'))
    check('vret 조회 — 어제·깨진 항목은 저장소에서도 지운다', list((json.loads(g[1])['prop'] or {}).keys()) == ['5988'], g[1])

    v2 = json.loads(g[2])
    check('자정 뒤(12-15) vret 조회 — 어제 값이 사라져 빈 상태', v2.get('date') == '2026-12-15' and v2.get('returns') == {}, v2)
    check('자정 뒤 vret 조회 — 저장소 속성도 지워진다', json.loads(g[3])['prop'] is None, g[3])

    tabs = json.loads(g[4])
    check('tabs 응답 vret — 오늘(12-15) 5988 만', list((tabs.get('vret') or {}).keys()) == ['5988'], tabs.get('vret'))
    pres = json.loads(g[5])
    check('presence 응답 vret — 오늘(12-15) 5988 만', list((pres.get('vret') or {}).keys()) == ['5988'], pres.get('vret'))
    check('tabs/presence 조회 뒤 저장소에도 오늘 것만', list((json.loads(g[6])['prop'] or {}).keys()) == ['5988'], g[6])

    check('pushTick 안전망 — vretPrune_ 이 어제 항목을 지운다', json.loads(g[7]) is True, g[7])
    check('pushTick 안전망 — 어제 항목만 있으면 저장소가 비워진다', json.loads(g[8])['prop'] is None, g[8])
    check('vretPrune_ — 정리할 것이 없으면 false(무의미한 쓰기 없음)', json.loads(g[9]) is False, g[9])
    veh = json.loads(g[10])
    check('veh_return(set) 저장 결과 ok', veh.get('ok') is True and veh.get('op') == 'set', veh)
    check('veh_return 저장 시 지난 날짜 항목도 정리', sorted((json.loads(g[11])['prop'] or {}).keys()) == ['3329', '5988'],
          g[11])

    # pushTick 코드 안에 vretPrune_ 호출이 있는지(1분 주기 안전망)
    import re
    m = re.search(r'function pushTick\(\) \{(.*?)\n\}', GS, re.S)
    check('pushTick 안에 vretPrune_() 호출이 있다', m is not None and 'vretPrune_()' in m.group(1), m and m.group(1)[-200:])


def app_checks():
    w = W.Web('index.html')
    w.login('대리')
    w.set('window.__TODAY = "2026-12-18";')
    w.set('RET = { map: {}, busy: "", raw: "{}", arm: "", armT: 0, day: "" }; VRET_SEEN = null; VRET_MINE = {};')

    m = w.val('vretMap({"3329":{date:"2026-12-17",time:"18:00"},"5988":{date:"2026-12-18",time:"14:30"}})')
    check('앱 vretMap — 어제 값은 빼고 오늘 값만', list(m.keys()) == ['5988'], m)
    m2 = w.val('vretMap({"3329":{date:"2026-12-18",time:""}})')
    check('앱 vretMap — 시각이 비면 제외', m2 == {}, m2)

    ch1 = w.val('applyVRet({"3329":{date:"2026-12-17",time:"18:00"}})')
    check('앱 applyVRet — 어제 값만 오면 빈 상태(변화 없음)', ch1 is False and w.val('RET.map') == {}, ch1)
    ch2 = w.val('applyVRet({"5988":{date:"2026-12-18",time:"14:30"}})')
    check('앱 applyVRet — 오늘 값이 오면 반영', ch2 is True and list(w.val('RET.map').keys()) == ['5988'], ch2)
    check('앱 applyVRet — RET.day 가 오늘로 맞춰진다', w.val('RET.day') == '2026-12-18', w.val('RET.day'))

    # 같은 날에는 아무 것도 하지 않는다
    w.set('window.__TODAY = "2026-12-18";')
    check('앱 vretDayTick — 날짜 그대로면 false·유지', w.val('vretDayTick()') is False and
          list(w.val('RET.map').keys()) == ['5988'], w.val('RET.map'))

    # 자정이 지나 2026-12-19 — 요청이 오지 않아도 vretDayTick 이 스스로 해제
    w.set('S.tab = "bus"; SHEET_OPEN = false; STARTED = true; __LS["ds.ret.veh.v1"] = "5988"; '
          'RET.raw = JSON.stringify(RET.map); VRET_SEEN = RET.raw;')
    check('자정 전 vretOf — 오늘 값 있음', w.val('vretOf("5988")') is not None, w.val('vretOf("5988")'))
    w.set('window.__TODAY = "2026-12-19";')
    tick = w.val('vretDayTick()')
    check('자정 뒤 vretDayTick — true 반환(해제함)', tick is True, tick)
    check('자정 뒤 vretDayTick — RET.map 비움', w.val('RET.map') == {}, w.val('RET.map'))
    check('자정 뒤 vretDayTick — RET.day 새 날짜', w.val('RET.day') == '2026-12-19', w.val('RET.day'))
    check('자정 뒤 vretDayTick — RET.raw·VRET_SEEN 초기화', w.val('RET.raw') == '{}' and w.val('VRET_SEEN') == '{}',
          [w.val('RET.raw'), w.val('VRET_SEEN')])
    check('자정 뒤 vretOf — null(어제 값 무시)', w.val('vretOf("5988")') is None, w.val('vretOf("5988")'))
    bar = w.html('vretBarHtml()')
    check('자정 뒤 상단 복귀 칩 — 활성(on) 아님', 'vretb"' in bar and 'vretb on' not in bar, bar)
    check('자정 뒤 복귀중 배너 — 없음', w.html('vretBannerHtml()') == '', w.html('vretBannerHtml()'))

    # 응답이 늦게 와도(서버가 빈 vret) applyVRet 이 비워 준다
    w.set('RET.map = {"5988":{date:"2026-12-18",time:"14:30"}}; RET.raw = JSON.stringify(RET.map); '
          'window.__TODAY = "2026-12-19";')
    ch3 = w.val('applyVRet({})')
    check('자정 뒤 빈 vret 응답 — applyVRet 이 map 을 비운다', ch3 is True and w.val('RET.map') == {}, ch3)
    # 자정 전 오늘 값이 그대로면 날짜 변경 없음
    w.set('window.__TODAY = "2026-12-18"; RET.day = "2026-12-18"; RET.map = {"5988":{date:"2026-12-18",time:"14:30"}};')
    check('같은 날 새 값은 유지', w.val('vretDayTick()') is False and list(w.val('RET.map').keys()) == ['5988'],
          w.val('RET.map'))

    # 폴링 두 곳(presenceTick·pollTick)에서 날짜를 확인한다
    check('presenceTick 에서 vretDayTick 호출', 'function presenceTick()' in INDEX and
          'vretDayTick();' in INDEX[INDEX.index('function presenceTick()'):INDEX.index('function presenceTick()') + 1200],
          '')
    check('pollTick 에서 vretDayTick 호출', 'function pollTick()' in INDEX and
          'vretDayTick();' in INDEX[INDEX.index('function pollTick()'):INDEX.index('function pollTick()') + 700],
          '')


def tv_checks():
    tv = W.Web('tv.html')
    tv.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.vehs = []; '
           'T.notes = {}; T.calCsv = ""; T.grid = %s; T.lock = false; T.bad = false; T.at = Date.now(); '
           'todayISO = function () { return window.__TT || "2026-12-18"; }; window.__TT = "2026-12-18";' % json.dumps(
               [['2026-12-18(금) 배차'], [], ['', '3329', '시간', '이용자', '구간', '5988', '시간', '이용자', '구간',
                                              '3439', '시간', '이용자', '구간', '전달사항'],
                ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '',
                 '한정희', '12:30', '산이 - 해남', '']], ensure_ascii=False))
    tv.set('T.daySeen = ""; T.vret = {"5988": {time: "14:30", date: "2026-12-18"}}; T.lock = false;')
    tv.set('drawClock();')
    check('TV drawClock 첫 틱 — 기준날짜만 잡고 기존 vret 유지', tv.val('T.daySeen') == '2026-12-18' and
          list(tv.val('T.vret').keys()) == ['5988'], tv.val('T.vret'))
    tv.set('drawCols();')
    cols0 = tv.raw("document.getElementById('cols').innerHTML")
    check('TV 자정 전 — 복귀중 배너가 보인다', 'class="vret"' in cols0, cols0.count('class="vret"'))

    # 날짜가 2026-12-19 로 바뀐다(서버 응답 없이 1초 시계 틱만)
    tv.set('window.__TT = "2026-12-19";')
    tv.set('drawClock();')
    check('TV 자정 뒤 drawClock — 날짜 변경 감지', tv.val('T.daySeen') == '2026-12-19', tv.val('T.daySeen'))
    check('TV 자정 뒤 drawClock — T.vret 비움', tv.val('T.vret') == {}, tv.val('T.vret'))
    cols1 = tv.raw("document.getElementById('cols').innerHTML")
    check('TV 자정 뒤 — 「복귀중」 배너가 사라진다', 'class="vret"' not in cols1 and '복 귀 중' not in cols1,
          cols1.count('class="vret"'))
    check('TV 자정 뒤 — 차량 칸·배차 목록은 그대로', '박금순' in cols1 and 'class="vbody"' in cols1, cols1[:200])
    check('TV vretOf — 자정 뒤 어제 값은 null', tv.val('vretOf("5988")') is None, tv.val('vretOf("5988")'))


def server_ttl_checks():
    """v43 — 복귀중 2시간(120분) 자동 해제 (자정 해제와 함께 먼저 오는 쪽)."""
    T = G.js(G.TOKEN)
    gets = []

    def js(code):
        gets.append(code)

    js("__G.push(JSON.stringify({ttl: VRET_TTL_MS}));")
    # 1) 살아 있음(2시간 - 1초) · 정확히 2시간(해제) · 3시간(해제)
    js('''__PROPS['veh.return.v1'] = JSON.stringify({
        '3329': {date:'2026-12-14', time:'10:02', at: Date.now() - (120 * 60 * 1000) + 1000, by:'대리'},
        '5988': {date:'2026-12-14', time:'10:00', at: Date.now() - (120 * 60 * 1000), by:'팀장'},
        '3439': {date:'2026-12-14', time:'09:00', at: Date.now() - (3 * 60 * 60 * 1000), by:'김주임'}});''')
    js("__G.push(doGet({parameter:{action:'vret', auth:%s}}).text);" % T)
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : JSON.parse(__PROPS['veh.return.v1'])}));")
    # 2) 2시간 지난 것만 있으면 vretPrune_ 이 저장소에서 지운다
    js('''__PROPS['veh.return.v1'] = JSON.stringify({'5988': {date:'2026-12-14', time:'09:00', at: Date.now() - 7200000, by:'팀장'}});''')
    js("__G.push(JSON.stringify(vretPrune_()));")
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : __PROPS['veh.return.v1']}));")
    # 3) presence·tabs 응답에서도 2시간 지난 복귀중은 빠진다
    js('''__PROPS['veh.return.v1'] = JSON.stringify({
        '3329': {date:'2026-12-14', time:'11:59', at: Date.now() - 60000, by:'대리'},
        '3439': {date:'2026-12-14', time:'09:00', at: Date.now() - 7200001, by:'김주임'}});''')
    js("__G.push(JSON.stringify(presencePing('대리', %s, '', '')));" % T)
    js("__G.push(doGet({parameter:{action:'tabs', auth:%s}}).text);" % T)
    # 4) veh_return set 저장 때 2시간 지난 값도 함께 정리
    js('''__PROPS['veh.return.v1'] = JSON.stringify({'5988': {date:'2026-12-14', time:'09:00', at: Date.now() - 7200000, by:'팀장'}});''')
    js("__G.push(doPost({postData:{contents:%s}}).text);" % G.js(json.dumps({
        'secret': 'pickle-bus-2026', 'action': 'veh_return', 'op': 'set', 'veh': '3329',
        'auth': G.TOKEN, 'actor': '대리'})))
    js("__G.push(JSON.stringify({prop: __PROPS['veh.return.v1'] == null ? null : JSON.parse(__PROPS['veh.return.v1'])}));")

    r = G.block(GRID, gets=gets)
    g = r['g']
    check('TTL 상수 — 2시간(120분) = 7,200,000ms', json.loads(g[0]).get('ttl') == 7200000, g[0])
    v1 = json.loads(g[1])
    check('vret 조회 — 2시간이 안 지난 복귀중만 응답', list((v1.get('returns') or {}).keys()) == ['3329'], v1)
    check('vret 조회 — 정확히 2시간·3시간 지난 항목은 저장소에서도 지운다',
          list((json.loads(g[2])['prop'] or {}).keys()) == ['3329'], g[2])
    check('vretPrune_ — 2시간 지난 항목을 지우고 true', json.loads(g[3]) is True, g[3])
    check('vretPrune_ — 2시간 지난 것만 있으면 저장소가 비워진다', json.loads(g[4])['prop'] is None, g[4])
    pres = json.loads(g[5])
    check('presence 응답 vret — 2시간 지난 3439 는 빠지고 3329 만', list((pres.get('vret') or {}).keys()) == ['3329'], pres.get('vret'))
    tabs = json.loads(g[6])
    check('tabs 응답 vret — 2시간 지난 3439 는 빠지고 3329 만', list((tabs.get('vret') or {}).keys()) == ['3329'], tabs.get('vret'))
    veh = json.loads(g[7])
    check('veh_return(set) — 2시간 지난 값이 있어도 새 set 성공', veh.get('ok') is True and veh.get('op') == 'set', veh)
    check('veh_return 저장 시 2시간 지난 항목도 정리', sorted((json.loads(g[8])['prop'] or {}).keys()) == ['3329'], g[8])


def app_ttl_checks():
    w = W.Web('index.html')
    w.login('대리')
    w.set('window.__TODAY = "2026-12-18";')
    w.set('RET = { map: {}, busy: "", raw: "{}", arm: "", armT: 0, day: "" }; VRET_SEEN = null; VRET_MINE = {};')
    m = w.val('vretMap({"3329":{date:"2026-12-18",time:"10:00",at:Date.now()-60000},"5988":{date:"2026-12-18",time:"09:00",at:Date.now()-7200000},"3439":{date:"2026-12-18",time:"08:00",at:Date.now()-7200001}})')
    check('앱 vretMap — 켠 지 2시간 지난 복귀중은 뺀다', list(m.keys()) == ['3329'], m)
    w.set('RET.day = "2026-12-18"; RET.map = {"3329":{date:"2026-12-18",time:"10:00",at:Date.now()-60000,by:"대리"},"5988":{date:"2026-12-18",time:"09:00",at:Date.now()-7200000,by:"팀장"}}; '
          'RET.raw = JSON.stringify(RET.map); VRET_SEEN = RET.raw;')
    check('앱 vretOf — 2시간 지난 복귀중은 null, 살아 있는 것은 그대로',
          w.val('vretOf("3329")') is not None and w.val('vretOf("5988")') is None,
          [w.val('vretOf("3329")'), w.val('vretOf("5988")')])
    tick = w.val('vretDayTick()')
    check('앱 vretDayTick(같은 날) — 2시간 지난 복귀중을 해제하고 true', tick is True, tick)
    check('앱 vretDayTick — 2시간 지난 항목만 빠지고 남은 것은 유지', list(w.val('RET.map').keys()) == ['3329'], w.val('RET.map'))
    check('앱 vretDayTick — 해제 뒤 RET.raw·VRET_SEEN 도 남은 것만',
          list(json.loads(w.val('RET.raw')).keys()) == ['3329'] and w.val('VRET_SEEN') == w.val('RET.raw'), w.val('RET.raw'))
    bar = w.html('vretBarHtml()')
    check('앱 2시간 해제 뒤 상단 복귀 칩 — 5988 은 활성 아님', 'data-v="5988"' not in bar or 'class="vretb on" data-v="5988"' not in bar, bar)
    # 아직 2시간이 안 지난 값만 있으면 아무 것도 하지 않는다
    tick2 = w.val('vretDayTick()')
    check('앱 vretDayTick — 아직 2시간 안 지났으면 false·유지', tick2 is False and list(w.val('RET.map').keys()) == ['3329'],
          [tick2, w.val('RET.map')])
    # 서버가 2시간 지난 값만 보내도(응답 늦음·옛 서버) applyVRet 이 비운다
    w.set('RET.map = {"5988":{date:"2026-12-18",time:"09:00",at:Date.now()-7200000}}; RET.raw = JSON.stringify(RET.map);')
    ch = w.val('applyVRet({"5988":{date:"2026-12-18",time:"09:00",at:Date.now()-7200000}})')
    check('앱 applyVRet — 2시간 지난 값만 오면 빈 상태', ch is True and w.val('RET.map') == {}, ch)


def tv_ttl_checks():
    tv = W.Web('tv.html')
    tv.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.vehs = []; '
           'T.notes = {}; T.calCsv = ""; T.grid = %s; T.lock = false; T.bad = false; T.at = Date.now(); '
           'todayISO = function () { return window.__TT || "2026-12-18"; }; window.__TT = "2026-12-18";' % json.dumps(
               [['2026-12-18(금) 배차'], [], ['', '3329', '시간', '이용자', '구간', '5988', '시간', '이용자', '구간',
                                              '3439', '시간', '이용자', '구간', '전달사항'],
                ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '',
                 '한정희', '12:30', '산이 - 해남', '']], ensure_ascii=False))
    tv.set('T.daySeen = "2026-12-18"; T.vret = {"5988": {time: "10:00", date: "2026-12-18", at: Date.now() - 60000}, '
           '"3439": {time: "09:00", date: "2026-12-18", at: Date.now() - 7200000}}; T.lock = false;')
    check('TV vretOf — 2시간 지난 복귀중은 null, 살아 있는 것은 그대로',
          tv.val('vretOf("5988")') is not None and tv.val('vretOf("3439")') is None,
          [tv.val('vretOf("5988")'), tv.val('vretOf("3439")')])
    tv.set('drawClock();')
    check('TV drawClock(같은 날) — 2시간 지난 3439 만 해제하고 5988 유지', list(tv.val('T.vret').keys()) == ['5988'], tv.val('T.vret'))
    tv.set('drawCols();')
    cols = tv.raw("document.getElementById('cols').innerHTML")
    m = re.search(r'<div class="vret"[^>]*aria-label="([^"]*)"', cols)
    check('TV 2시간 해제 뒤 — 5988 복귀중 배너만 남는다', m is not None and '10:00' in m.group(1) and '09:00' not in cols, m and m.group(1))
    # 아직 2시간 안 지났으면 아무 것도 지우지 않는다
    tv.set('T.vret = {"5988": {time: "10:00", date: "2026-12-18", at: Date.now() - 60000}}; T.daySeen = "2026-12-18"; drawClock();')
    check('TV drawClock — 2시간 안 지난 복귀중은 유지', list(tv.val('T.vret').keys()) == ['5988'], tv.val('T.vret'))


def main():
    server_checks()
    server_ttl_checks()
    app_checks()
    app_ttl_checks()
    tv_checks()
    tv_ttl_checks()
    sys.exit(W.report())


if __name__ == '__main__':
    main()
