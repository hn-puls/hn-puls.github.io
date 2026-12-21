#!/usr/bin/env python3
"""증시 하락 알림(「대리」 전용, v44) 시험 — 2026-12-18 지시

지시: "코스피 코스닥 snp 나스닥 1프로 2프로 3프로 빠질때 박대리앱에만 알림설정 해줄수있냐?"
      "아니 미국장은 아침 8시에"

실제 apps-script.gs · sw.js 로 확인하는 것
  · 한국장(코스피·코스닥): 평일 09:00~15:40 KST 5분 칸마다 Yahoo 조회 → -1%/-2%/-3% 단계마다
    그날 1번. 같은 칸(09:01)은 다시 조회하지 않는다. 단계 중복 0, 회복 뒤 재하락 0.
  · 갭락(-2.5%로 시작)이면 최고 도달 단계(-2%) 알림 1번만(–1% 건너뜀), 뒤 -3% 닿으면 –3% 1번 더.
  · 주말·공휴일(12/25 크리스마스)·장외(15:41)는 조회하지 않는다.
  · 미국장(S&P500·나스닥): 매일 08:00~08:10 KST 1번, 직전 미국 거래일 세션 기준으로 합쳐 1번.
    같은 세션은 다시 알리지 않는다(일·월요일 08:00 → 토요일 08:00 이 이미 판정한 세션 → 0건).
    07:59·08:11 은 조회하지 않는다.
  · Yahoo 실패(HTTP 500·HTML·예외)에도 예외 없이 넘어가고, 한 지수가 실패해도 다른 지수는 알린다.
    실패한 5분 칸은 다음 1분에 다시 두드리지 않는다. pushTick 에서 marketTick_ 예외를 삼킨다.
  · 수신 대상은 정확히 「대리」 직책만 — 관리자·팀장·김주임·위주임·관제용·센터장·국장은 웹푸시
    깨우기 0, push_pull 0, APK 공지 통로 0.
  · 웹푸시 경로: 시각 제한(09:00~18:00) 밖 08:00 에도 kind:'market' 은 발송·수신된다.
    pushMessage_ 가 제목·본문을 그대로 돌려준다.
  · APK 경로(?action=notice, 대리+devk=apk): 첫 조회는 기준선만, 대기열 1건씩 전달, 같은 서명은
    반복 알림 0, 새 실제 공지는 먼저 전달·시장 알림 뒤로 실제 공지가 돌아와도 중복 알림 0.
  · sw.js: 증시 알림은 pushTimeOk_ 시간 제한 없이 뜨고, 제목·본문은 서버가 준 그대로.

    python3 tools/test_market_alert.py
"""
import json
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-18'

TOK_DAERI = G.ROLE_TOKENS['대리']
TOK_ADMIN = G.ADMIN_TOKEN
TOK_TEAM = G.ROLE_TOKENS['팀장']
TOK_KIM = G.ROLE_TOKENS['김주임']
TOK_WI = G.ROLE_TOKENS['위주임']
TOK_GWAN = '9' * 64          # 관제용 (시험에서 계정에 추가)

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]

PRE_JS = r"""
var __MKT = {};
var __YF = 0;
function __rep(ch, n) { var s = ''; while (s.length < n) s += ch; return s; }
function __mktChart(spec) {
  var offMin = Math.round((spec.gmtoffset || 0) / 60);
  function tsOf(day, hm) {
    var p = String(day).split('-'), h = String(hm || '09:30').split(':');
    return Math.floor(Date.UTC(parseInt(p[0], 10), parseInt(p[1], 10) - 1, parseInt(p[2], 10),
      parseInt(h[0], 10), parseInt(h[1], 10)) / 1000) - offMin * 60;
  }
  var ts = [], cl = [], i;
  for (i = 0; i < spec.series.length; i++) { ts.push(tsOf(spec.series[i].d, '09:30')); cl.push(spec.series[i].c); }
  var metaDay = spec.metaDay || spec.series[spec.series.length - 1].d;
  var price = (spec.price != null) ? spec.price : cl[cl.length - 1];
  return { chart: { result: [{ meta: { gmtoffset: spec.gmtoffset || 0,
      regularMarketTime: tsOf(metaDay, spec.metaHm || '15:30'),
      regularMarketPrice: price,
      chartPreviousClose: (spec.chartPrev != null ? spec.chartPrev : 99999),
      exchangeTimezoneName: spec.tz || '', symbol: spec.sym || '' },
    timestamp: ts, indicators: { quote: [{ close: cl }] } }], error: null } };
}
function __setQuote(sym, spec) { __MKT[sym] = spec; }
function __krQuote(iso, prevIso, prev, price) {
  return { gmtoffset: 32400, tz: 'Asia/Seoul', sym: 'KR', series: [{ d: prevIso, c: prev }, { d: iso, c: price }],
    price: price, metaDay: iso, chartPrev: 1 };
}
function __usQuote(sess, prevSess, prev, price) {
  return { gmtoffset: -18000, tz: 'America/New_York', sym: 'US', series: [{ d: prevSess, c: prev }, { d: sess, c: price }],
    price: price, metaDay: sess, chartPrev: 1 };
}
UrlFetchApp.fetch = function (url, opt) {
  var s = String(url);
  if (s.indexOf('finance.yahoo.com') >= 0) {
    __YF++;
    var sym = '';
    if (s.indexOf('%5EKS11') >= 0) sym = '^KS11';
    else if (s.indexOf('%5EKQ11') >= 0) sym = '^KQ11';
    else if (s.indexOf('%5EGSPC') >= 0) sym = '^GSPC';
    else if (s.indexOf('%5EIXIC') >= 0) sym = '^IXIC';
    var q = __MKT[sym];
    if (!q) return { getResponseCode: function () { return 404; }, getContentText: function () { return 'no'; } };
    if (q.fail === 'throw') throw new Error('yahoo down');
    if (q.fail === 'http') return { getResponseCode: function () { return 500; }, getContentText: function () { return 'err'; } };
    if (q.fail === 'json') return { getResponseCode: function () { return 200; }, getContentText: function () { return '<html>'; } };
    var body = JSON.stringify(__mktChart(q));
    return { getResponseCode: function () { return 200; }, getContentText: function () { return body; } };
  }
  __FETCH.push({ url: s, opt: opt || {} });
  return { getResponseCode: function () { return 201; }, getContentText: function () { return ''; }, getHeaders: function () { return {}; } };
};
function __setKst(iso, hm) {
  var p = String(iso).split('-'), h = String(hm).split(':');
  __GS_NOW = Date.UTC(parseInt(p[0], 10), parseInt(p[1], 10) - 1, parseInt(p[2], 10),
    parseInt(h[0], 10), parseInt(h[1], 10), 0) - 9 * 3600 * 1000;
  Date.now = function () { return __GS_NOW; };
}
function __seedSubs() {
  var roles = ['대리', '관리자', '팀장', '김주임', '위주임', '관제용'], list = [], i;
  for (i = 0; i < roles.length; i++) {
    list.push({ id: 's' + i, key: 'k' + i, end: 'https://fcm.googleapis.com/wp/' + __rep(String(i + 1), 80),
      label: roles[i], role: roles[i], adm: (roles[i] === '관리자' ? 1 : 0), seen: 0, at: '2026-12-18 08:00:00' });
  }
  __PROPS['push.subs.v1'] = JSON.stringify({ v: 1, list: list });
  var b = pushGetObj_('push.state.v1', { at: 0, pending: 0 }); b.at = 1;
  pushSetObj_('push.state.v1', b);
}
function __endOf(role) {
  var S = pushLoadSubs_(), i;
  for (i = 0; i < S.length; i++) if (S[i].role === role) return S[i].end;
  return '';
}
function __who(f0) {
  var out = [], i;
  for (i = f0; i < __FETCH.length; i++) out.push(String(__FETCH[i].url).replace('https://fcm.googleapis.com/wp/', '').charAt(0));
  return out.join(',');
}
function __inbox() { var b = pushGetObj_('mkt.inbox.v1', { v: 1, list: [] }); return (b && b.list) || []; }
function __ql() {
  var q = pushGetObj_('push.queue.v1', { seq: 0, list: [] }), o = [], i;
  for (i = 0; i < (q.list || []).length; i++) o.push({ s: q.list[i].s, K: q.list[i].K, name: q.list[i].name, route: q.list[i].route });
  return { seq: q.seq || 0, list: o };
}
"""

ADD_GWAN_JS = """
(function () {
  var st = accountsLoad();
  st.list.push({ id: 'a10', role: '관제용', hash: 'zz', auth: '%s', isAdmin: false, updatedAt: '2026-12-18 00:00:00' });
  accountsSave(st);
})();
""" % TOK_GWAN


def pre(extra=''):
    return PRE_JS + '\n' + G.PUSH_STUB + '\n' + ADD_GWAN_JS + '\n' + (extra or '')


def J(x):
    return json.dumps(x, ensure_ascii=False)


# ─────────────────────────────────────────────────────────────────────────────
def test_helpers():
    js = """
    var out = {};
    out.role = { daeri: mktRoleOk_('대리'), sp: mktRoleOk_(' 대리 '), adm: mktRoleOk_('관리자'),
      kim: mktRoleOk_('김주임'), team: mktRoleOk_('팀장'), wi: mktRoleOk_('위주임'),
      gwan: mktRoleOk_('관제용'), nim: mktRoleOk_('대리님'), empty: mktRoleOk_(''), none: mktRoleOk_(null) };
    out.lvl = { a: mktLevel_(-0.99), b: mktLevel_(-1.0), c: mktLevel_(-1.32), d: mktLevel_(-2.0),
      e: mktLevel_(-2.5), f: mktLevel_(-3.0), g: mktLevel_(-3.01), h: mktLevel_(1.5), i: mktLevel_('x') };
    out.fmt = { a: mktFmtPct_(-1.32), b: mktFmtPct_(-1.2), c: mktFmtPct_(0.5), d: mktFmtPct_(0), e: mktFmtPct_(-2.5) };
    out.md = { a: mktMonthDayKor_('2026-12-17'), b: mktMonthDayKor_('2026-12-18'), c: mktMonthDayKor_('2026-12-19'),
      d: mktMonthDayKor_('2026-12-21'), e: mktMonthDayKor_('bad') };
    out.kst = mktKstParts_(Date.UTC(2026, 11, 18, 0, 30, 0));
    // 차트 파싱: meta 가 마지막 봉과 같은 날 → 전일 종가 = 앞 봉 close, 현재가 = meta.regularMarketPrice
    var rr1 = { meta: { gmtoffset: 32400, regularMarketTime: Date.UTC(2026, 11, 18, 6, 30) / 1000,
        regularMarketPrice: 5085.6, chartPreviousClose: 4000 },
      timestamp: [Date.UTC(2026, 11, 15, 0, 30) / 1000, Date.UTC(2026, 11, 16, 0, 30) / 1000, Date.UTC(2026, 11, 17, 0, 30) / 1000],
      indicators: { quote: [{ close: [5000, 5153.66, null] }] } };
    out.p1 = mktParseChart_('^KS11', rr1);
    // meta 가 마지막 봉보다 다음 날(오늘 봉이 아직 없음) → 직전 종가 = 마지막 봉 close, 세션 = meta 날짜
    var rr2 = { meta: { gmtoffset: 32400, regularMarketTime: Date.UTC(2026, 11, 18, 1, 0) / 1000,
        regularMarketPrice: 5085.6 },
      timestamp: [Date.UTC(2026, 11, 15, 0, 30) / 1000, Date.UTC(2026, 11, 16, 0, 30) / 1000],
      indicators: { quote: [{ close: [5000, 5153.66] }] } };
    out.p2 = mktParseChart_('^KS11', rr2);
    // 봉이 하나뿐이면 실패
    out.p3 = mktParseChart_('^KS11', { meta: { gmtoffset: 0 }, timestamp: [1], indicators: { quote: [{ close: [10] }] } });
    // 미국 일봉 종가 배열로 등락률: 7000 → 6900 = -1.43%
    var rr4 = { meta: { gmtoffset: -18000, regularMarketTime: Date.UTC(2026, 11, 18, 21, 0) / 1000,
        regularMarketPrice: 6900, chartPreviousClose: 7340.53 },
      timestamp: [Date.UTC(2026, 11, 17, 14, 30) / 1000, Date.UTC(2026, 11, 18, 14, 30) / 1000],
      indicators: { quote: [{ close: [7000, 6900] }] } };
    out.p4 = mktParseChart_('^GSPC', rr4);
    __R.push(JSON.stringify(out));
    """
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    G.check('직책 판정 — 정확히 대리만 true', o['role'] == {'daeri': True, 'sp': True, 'adm': False, 'kim': False,
            'team': False, 'wi': False, 'gwan': False, 'nim': False, 'empty': False, 'none': False}, o['role'])
    G.check('단계 판정 — -0.99=0, -1.0=1, -1.32=1, -2.0=2, -2.5=2, -3.0=3, -3.01=3',
            [o['lvl'][k] for k in 'abcdefgh'] == [0, 1, 1, 2, 2, 3, 3, 0], o['lvl'])
    G.check('퍼센트 표기', o['fmt'] == {'a': '-1.32%', 'b': '-1.20%', 'c': '+0.50%', 'd': '0.00%', 'e': '-2.50%'}, o['fmt'])
    G.check('세션 날짜 표기 12/17(목)·12/18(금)·12/19(토)·12/21(월)',
            [o['md'][k] for k in 'abcd'] == ['12/17(목)', '12/18(금)', '12/19(토)', '12/21(월)'], o['md'])
    k = o['kst']
    G.check('KST 시각 분해 — 2026-12-18 00:30Z = 09:30 KST 금요일',
            k['iso'] == '2026-12-18' and k['hm'] == '09:30' and k['mins'] == 570 and k['weekday'] is True and k['dow'] == 5, k)
    p1 = o['p1']
    G.check('차트 파싱 — 전일 종가는 close[] 앞 값(5153.66), chartPreviousClose(4000) 무시',
            p1['ok'] and abs(p1['prevClose'] - 5153.66) < 0.01 and abs(p1['pct'] - (-1.3204)) < 0.01, p1)
    G.check('차트 파싱 — 오늘 봉이 없으면 meta 날짜를 세션일로, 마지막 봉 close 가 전일 종가',
            o['p2']['ok'] and o['p2']['sessionDay'] == '2026-12-18' and abs(o['p2']['prevClose'] - 5153.66) < 0.01, o['p2'])
    G.check('차트 파싱 — 봉이 1개면 실패', o['p3']['ok'] is False, o['p3'])
    p4 = o['p4']
    G.check('차트 파싱 — 미국 일봉 7000→6900 = -1.43% (chartPreviousClose 7340.53 무시)',
            p4['ok'] and abs(p4['pctR'] - (-1.43)) < 0.011 and p4['sessionDay'] == '2026-12-18', p4)


# ─────────────────────────────────────────────────────────────────────────────
def test_kr_levels():
    js = """
    __seedSubs();
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 1000));
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 992));
    var R = {}, f0, y0, i, S;
    __setKst('2026-12-18', '09:00');
    y0 = __YF; f0 = __FETCH.length;
    R.s0 = marketTick_({});
    R.s0yf = __YF - y0; R.s0fetch = __who(f0); R.s0q = __ql(); R.s0in = __inbox().length;
    // 같은 5분 칸(09:01) → 조회 자체를 건너뛴다
    __setKst('2026-12-18', '09:01');
    y0 = __YF; R.s1 = marketTick_({}); R.s1yf = __YF - y0;
    // 09:05 코스피 -1.20% → -1% 알림 1번
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 988));
    __setKst('2026-12-18', '09:05');
    y0 = __YF; f0 = __FETCH.length;
    R.s2 = marketTick_({}); R.s2yf = __YF - y0; R.s2fetch = __who(f0); R.s2q = __ql(); R.s2in = __inbox();
    // 웹푸시 수신자: 첫 알림은 대리만 받는다
    R.pullD1 = pushPullFor_(__endOf('대리'));
    R.pullA1 = pushPullFor_(__endOf('관리자'));
    R.pullT1 = pushPullFor_(__endOf('팀장'));
    R.pullK1 = pushPullFor_(__endOf('김주임'));
    R.pullW1 = pushPullFor_(__endOf('위주임'));
    R.pullG1 = pushPullFor_(__endOf('관제용'));
    // 09:10·09:15 같은 단계(-1.2%, -1.6%) → 추가 알림 0
    __setKst('2026-12-18', '09:10'); R.s3 = marketTick_({});
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 984));
    __setKst('2026-12-18', '09:15'); f0 = __FETCH.length; R.s4 = marketTick_({}); R.s4fetch = __who(f0); R.s4in = __inbox().length;
    // 09:20 코스피 -2.10% → -2% 알림 1번
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 979));
    __setKst('2026-12-18', '09:20'); R.s5 = marketTick_({}); R.s5in = __inbox();
    // 09:25 코스피 -3.10% → -3% 알림 1번
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 969));
    __setKst('2026-12-18', '09:25'); R.s6 = marketTick_({});
    // 09:30 코스피 -5% → 이미 -3% 단계 → 추가 0
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 950));
    __setKst('2026-12-18', '09:30'); R.s7 = marketTick_({});
    // 09:35 코스피 -1% 로 회복 → 다시 알리지 않는다
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 990));
    __setKst('2026-12-18', '09:35'); R.s8 = marketTick_({});
    // 09:40 코스닥 첫 하락이 -2.50% (갭락) → -2% 알림 1번만(-1% 건너뜀)
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 975));
    __setKst('2026-12-18', '09:40'); R.s9 = marketTick_({});
    // 09:45 코스닥 -3.05% → -3% 알림 1번 더
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 969.5));
    __setKst('2026-12-18', '09:45'); R.s10 = marketTick_({});
    // 둘 다 -3% 단계 뒤에는 조회하지 않는다
    __setKst('2026-12-18', '09:50'); y0 = __YF; R.s11 = marketTick_({}); R.s11yf = __YF - y0;
    R.state = pushGetObj_('mkt.kr.2026-12-18', null);
    R.q = __ql();
    R.inbox = __inbox();
    R.pullD2 = pushPullFor_(__endOf('대리'));
    R.pullA2 = pushPullFor_(__endOf('관리자'));
    R.pullT2 = pushPullFor_(__endOf('팀장'));
    R.pullK2 = pushPullFor_(__endOf('김주임'));
    R.pullW2 = pushPullFor_(__endOf('위주임'));
    R.pullG2 = pushPullFor_(__endOf('관제용'));
    // 관리자·다른 직책은 한 번도 깨우지 않았는지: 지금까지 push 발송은 전부 대리(end '1')만
    R.fetchAll = __who(0);
    __R.push(JSON.stringify(R));
    """
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    G.check('09:00 보합 → 알림 0·Yahoo 2회(코스피·코스닥)', o['s0']['kr'].get('sent') == 0 and o['s0yf'] == 2, o['s0'])
    G.check('09:00 보합 → push 발송 0·큐 0·대기열 0', o['s0fetch'] == '' and o['s0q']['seq'] == 0 and o['s0in'] == 0,
            (o['s0fetch'], o['s0q'], o['s0in']))
    G.check('09:01 같은 5분 칸 → Yahoo 재조회 0', o['s1']['kr'].get('skip') == 'slot' and o['s1yf'] == 0, (o['s1'], o['s1yf']))
    G.check('09:05 코스피 -1.20% → 알림 1건', o['s2']['kr'].get('sent') == 1 and o['s2']['kr'].get('levels') == {'ks': 1, 'kq': 0}, o['s2']['kr'])
    G.check('한국장 -1% 알림 제목 = 「📉 코스피 -1.20% 하락」',
            o['s2q']['list'][0]['name'] == '📉 코스피 -1.20% 하락', o['s2q'])
    G.check('한국장 -1% 알림 본문 = 「전일 종가 대비 · 1% 하락 기준 도달」',
            o['s2q']['list'][0]['route'] == '전일 종가 대비 · 1% 하락 기준 도달', o['s2q'])
    G.check('-1% 알림은 웹푸시로 대리 기기에만 발송(깨운 끝점 = 1)', o['s2fetch'] == '1', o['s2fetch'])
    G.check('-1% APK 대기열 1건 — 제목·본문을 합친 글',
            len(o['s2in']) == 1 and o['s2in'][0]['text'] == '📉 코스피 -1.20% 하락 · 전일 종가 대비 · 1% 하락 기준 도달', o['s2in'])
    G.check('09:10 같은 -1.x% → 추가 알림 0', o['s3']['kr'].get('sent') == 0, o['s3']['kr'])
    G.check('09:15 -1.60% 여전히 -1% 단계 → 발송 0·대기열 그대로 1건', o['s4']['kr'].get('sent') == 0 and o['s4fetch'] == '' and o['s4in'] == 1, (o['s4'], o['s4fetch'], o['s4in']))
    G.check('09:20 -2.10% → -2% 단계 알림 1건', o['s5']['kr'].get('sent') == 1 and o['s5']['kr'].get('levels') == {'ks': 2, 'kq': 0}, o['s5']['kr'])
    G.check('-2% 알림 제목 = 「📉 코스피 -2.10% 하락」', o['s5in'][1]['title'] == '📉 코스피 -2.10% 하락' and o['s5in'][1]['body'] == '전일 종가 대비 · 2% 하락 기준 도달', o['s5in'][1])
    G.check('09:25 -3.10% → -3% 단계 알림 1건', o['s6']['kr'].get('sent') == 1 and o['s6']['kr'].get('levels') == {'ks': 3, 'kq': 0}, o['s6']['kr'])
    G.check('09:30 -5% 이미 -3% → 추가 알림 0', o['s7']['kr'].get('sent') == 0, o['s7']['kr'])
    G.check('09:35 -1% 회복 뒤에도 재알림 0', o['s8']['kr'].get('sent') == 0, o['s8']['kr'])
    G.check('09:40 코스닥 갭락 -2.50% → -2% 알림 1건만(-1% 건너뜀)',
            o['s9']['kr'].get('sent') == 1 and o['s9']['kr'].get('levels') == {'ks': 3, 'kq': 2}, o['s9']['kr'])
    G.check('09:45 코스닥 -3.05% → -3% 알림 1건 더', o['s10']['kr'].get('sent') == 1 and o['s10']['kr'].get('levels') == {'ks': 3, 'kq': 3}, o['s10']['kr'])
    G.check('둘 다 -3% 단계 뒤 다음 칸은 Yahoo 조회 0', o['s11']['kr'].get('skip') == 'max' and o['s11yf'] == 0, (o['s11'], o['s11yf']))
    names = [x['name'] for x in o['q']['list']]
    G.check('큐에는 정확히 5건(코스피 -1/-2/-3 · 코스닥 -2/-3), 중복 없음', names == [
        '📉 코스피 -1.20% 하락', '📉 코스피 -2.10% 하락', '📉 코스피 -3.10% 하락',
        '📉 코스닥 -2.50% 하락', '📉 코스닥 -3.05% 하락'], names)
    G.check('큐 이벤트는 모두 kind:market', all(x['K'] == 'market' for x in o['q']['list']), o['q']['list'])
    st = o['state']
    G.check('상태 저장 mkt.kr.2026-12-18 — 코스피 3단계·코스닥 3단계',
            st and st['ks']['lvl'] == 3 and st['kq']['lvl'] == 3 and st['ks']['pct'] == -3.1, st)
    G.check('APK 대기열 5건 — 코스피 -3% 본문은 3% 기준', len(o['inbox']) == 5 and
            o['inbox'][2]['text'] == '📉 코스피 -3.10% 하락 · 전일 종가 대비 · 3% 하락 기준 도달', o['inbox'])
    G.check('웹푸시 발송은 5번 모두 대리(1)만 — 다른 직책 0', o['fetchAll'] == '1,1,1,1,1', o['fetchAll'])
    G.check('push_pull — 대리는 -1% 알림을 제목·본문 그대로 받는다',
            o['pullD1']['n'] == 1 and o['pullD1']['title'] == '📉 코스피 -1.20% 하락' and
            o['pullD1']['body'] == '전일 종가 대비 · 1% 하락 기준 도달' and
            o['pullD1']['events'][0]['kind'] == 'market', o['pullD1'])
    G.check('push_pull — 관리자·팀장·김주임·위주임·관제용은 0건',
            all(o[k]['n'] == 0 for k in ('pullA1', 'pullT1', 'pullK1', 'pullW1', 'pullG1')),
            {k: o[k]['n'] for k in ('pullA1', 'pullT1', 'pullK1', 'pullW1', 'pullG1')})
    G.check('push_pull — 대리는 그 뒤 남은 증시 알림도 제목·본문 그대로 받는다(2건: 코스닥 -2.50%, -3.05%)',
            o['pullD2']['n'] == 2 and o['pullD2']['events'][0]['name'] == '📉 코스닥 -2.50% 하락' and
            o['pullD2']['title'] == '📉 코스닥 -2.50% 하락' and
            o['pullD2']['body'] == '전일 종가 대비 · 2% 하락 기준 도달', o['pullD2'])
    G.check('push_pull — 그 뒤에도 관리자·팀장·김주임·위주임·관제용은 0건',
            all(o[k]['n'] == 0 for k in ('pullA2', 'pullT2', 'pullK2', 'pullW2', 'pullG2')),
            {k: o[k]['n'] for k in ('pullA2', 'pullT2', 'pullK2', 'pullW2', 'pullG2')})


# ─────────────────────────────────────────────────────────────────────────────
def test_kr_guards_and_failures():
    # 토·일·공휴일·장외 경계는 깨끗한 블록 하나로 더 검사한다
    js2 = """
    __seedSubs();
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 985));
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 995));
    var R = {}, y0;
    __setKst('2026-12-19', '10:00'); y0 = __YF; R.sat = marketTick_({}); R.satYf = __YF - y0;
    __setKst('2026-12-20', '10:00'); y0 = __YF; R.sun = marketTick_({}); R.sunYf = __YF - y0;
    // 크리스마스(2026-12-25 금요일, 공휴일) 10:00 → 조회 안 함
    __setKst('2026-12-25', '10:00'); y0 = __YF; R.xmas = marketTick_({}); R.xmasYf = __YF - y0;
    // 장 시작 전 08:59 · 장 마감 뒤 15:41 → 조회 안 함
    __setKst('2026-12-18', '08:59'); y0 = __YF; R.pre = marketTick_({}); R.preYf = __YF - y0;
    __setKst('2026-12-18', '15:41'); y0 = __YF; R.post = marketTick_({}); R.postYf = __YF - y0;
    // 15:40 경계 → 조회·알림
    __setKst('2026-12-18', '15:40'); R.last = marketTick_({});
    __R.push(JSON.stringify(R));
    """
    r = G.block(GRID, pre=pre(), extra=js2)
    o = json.loads(r['r'][0])
    G.check('토요일 10:00 → 한국장 조회 0', o['sat']['kr'] is None and o['satYf'] == 0, (o['sat'], o['satYf']))
    G.check('일요일 10:00 → 한국장 조회 0', o['sun']['kr'] is None and o['sunYf'] == 0, (o['sun'], o['sunYf']))
    G.check('크리스마스(공휴일) 10:00 → 한국장 조회 0', o['xmas']['kr'] is None and o['xmasYf'] == 0, (o['xmas'], o['xmasYf']))
    G.check('08:59 장 시작 전 → 한국장 조회 0', o['pre']['kr'] is None and o['preYf'] == 0, (o['pre'], o['preYf']))
    G.check('15:41 장 마감 뒤 → 한국장 조회 0', o['post']['kr'] is None and o['postYf'] == 0, (o['post'], o['postYf']))
    G.check('15:40 마감 경계는 조회하고 코스피 -1.5% 알림 1건', o['last']['kr'] and o['last']['kr'].get('sent') == 1, o['last'])

    # 장애 방어 — 한 지수 실패해도 다른 지수는 알림, 둘 다 실패·예외도 조용히 넘어감, 같은 칸 재시도 없음
    js3 = """
    __seedSubs();
    var R = {}, y0;
    __setQuote('^KS11', { fail: 'http' });
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 988));
    __setKst('2026-12-18', '10:00');
    R.a = marketTick_({});
    R.aIn = __inbox();
    R.aState = pushGetObj_('mkt.kr.2026-12-18', null);
    // 같은 칸(10:01) — 실패해도 다시 두드리지 않는다
    __setKst('2026-12-18', '10:01'); y0 = __YF; R.b = marketTick_({}); R.bYf = __YF - y0;
    // 다음 칸 10:05 — 코스피 HTTP 500, 코스닥 HTML 200(파싱 실패) → 예외 없이 0건
    __setQuote('^KQ11', { fail: 'json' });
    __setKst('2026-12-18', '10:05'); R.c = marketTick_({});
    __setQuote('^KQ11', { fail: 'throw' });
    __setKst('2026-12-18', '10:10'); R.d = marketTick_({});
    R.dIn = __inbox().length;
    // pushTick 안에서 marketTick_ 이 던져도 pushTick 은 정상 반환(배차 알림 영향 0)
    marketTick_ = function () { throw new Error('market boom'); };
    R.tick = pushTick();
    __R.push(JSON.stringify(R));
    """
    r = G.block(GRID, pre=pre(), extra=js3)
    o = json.loads(r['r'][0])
    G.check('코스피 HTTP 500 이어도 코스닥 -1.20% 알림은 나간다', o['a']['ok'] is True and o['a']['kr'] and o['a']['kr'].get('sent') == 1
            and len(o['aIn']) == 1 and o['aIn'][0]['title'] == '📉 코스닥 -1.20% 하락', (o['a'], o['aIn']))
    G.check('실패한 지수는 상태에 err 를 남긴다', o['aState']['ks'].get('err') == 'http', o['aState'])
    G.check('실패한 5분 칸은 다음 분(10:01)에 재조회하지 않는다', o['b']['kr'].get('skip') == 'slot' and o['bYf'] == 0, (o['b'], o['bYf']))
    G.check('HTTP 500 + HTML 응답 — 예외 없이 0건', o['c'].get('ok') is True and o['c']['kr'].get('sent') == 0, o['c'])
    G.check('Yahoo 예외(throw)도 삼키고 0건', o['d'].get('ok') is True and o['d']['kr'].get('sent') == 0 and o['dIn'] == 1, (o['d'], o['dIn']))
    G.check('pushTick 은 marketTick_ 이 던져도 정상 반환(배차 알림 무관)', isinstance(o['tick'], dict) and o['tick'].get('ok') is not False, o['tick'])


# ─────────────────────────────────────────────────────────────────────────────
def test_us_0800():
    js = """
    __seedSubs();
    // 2026-12-18(금) 미국 세션: S&P500 7000 → 6900 (-1.43%), 나스닥 24000 → 23470 (-2.21%)
    __setQuote('^GSPC', __usQuote('2026-12-18', '2026-12-17', 7000, 6900));
    __setQuote('^IXIC', __usQuote('2026-12-18', '2026-12-17', 24000, 23470));
    var R = {}, y0, f0;
    // 07:59 KST — 아직 08:00 아님 → 미국장 조회 0
    __setKst('2026-12-19', '07:59'); y0 = __YF; R.early = marketTick_({}); R.earlyYf = __YF - y0;
    // 토요일 08:00 KST — 금요일(12/18 EST) 마감을 1번 알린다
    __setKst('2026-12-19', '08:00'); y0 = __YF; f0 = __FETCH.length;
    R.us1 = marketTick_({}); R.us1yf = __YF - y0; R.us1fetch = __who(f0);
    R.us1q = __ql(); R.us1in = __inbox();
    R.pullD = pushPullFor_(__endOf('대리'));
    R.pullA = pushPullFor_(__endOf('관리자'));
    R.pullT = pushPullFor_(__endOf('팀장'));
    // 08:01 같은 날 이미 성공 → 조회 0·알림 0
    __setKst('2026-12-19', '08:01'); y0 = __YF; R.us1b = marketTick_({}); R.us1bYf = __YF - y0;
    // 08:11 은 창 밖 → 조회 0
    __setKst('2026-12-19', '08:11'); y0 = __YF; R.late = marketTick_({}); R.lateYf = __YF - y0;
    // 일요일 08:00 — 같은 12/18 세션 → 판정 완료, 알림 0·조회 1번(세션 확인)
    __setKst('2026-12-20', '08:00'); R.sun = marketTick_({});
    // 월요일 08:00 — 여전히 직전 미국 세션은 12/18(월 미국장은 한국 밤에 연다) → 중복 0
    __setKst('2026-12-21', '08:00'); R.mon = marketTick_({});
    R.qAfter = __ql(); R.inAfter = __inbox().length;
    // 화요일 08:00 — 월요일(12/21 EST) 세션: S&P -2.90%, 나스닥 -0.40% → S&P500 만 제목에
    __setQuote('^GSPC', __usQuote('2026-12-21', '2026-12-18', 6900, 6700));
    __setQuote('^IXIC', __usQuote('2026-12-21', '2026-12-18', 23470, 23376));
    __setKst('2026-12-22', '08:00'); R.tue = marketTick_({}); R.tueq = __ql(); R.tuein = __inbox();
    // 수요일 08:00 — 화요일(12/22 EST) 세션은 상승 → 알림 0, 그래도 판정 기록은 남는다
    __setQuote('^GSPC', __usQuote('2026-12-22', '2026-12-21', 6700, 6735));
    __setQuote('^IXIC', __usQuote('2026-12-22', '2026-12-21', 23376, 23500));
    __setKst('2026-12-23', '08:00'); R.wed = marketTick_({}); R.wedRec = pushGetObj_('mkt.us.2026-12-22', null);
    // 같은 날 다시 → skip done
    __setKst('2026-12-23', '08:05'); R.wed2 = marketTick_({});
    R.usDone = pushGetObj_('mkt.us.done.v1', null);
    R.fetchAll = __who(0);
    __R.push(JSON.stringify(R));
    """
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    G.check('07:59 KST — 미국장 조회 0', o['early'].get('us') is None and o['earlyYf'] == 0, (o['early'], o['earlyYf']))
    G.check('토요일 08:00 — 금요일 미국 세션(12/18)을 1번 알림', o['us1']['us'].get('sent') == 1 and o['us1']['us'].get('session') == '2026-12-18', o['us1'])
    G.check('미국장 알림 제목 = 「📉 간밤 미국장 하락 · S&P500 -1.43% / 나스닥 -2.21%」',
            o['us1q']['list'][0]['name'] == '📉 간밤 미국장 하락 · S&P500 -1.43% / 나스닥 -2.21%', o['us1q'])
    G.check('미국장 알림 본문 = 「12/18(금) 미국장 마감 · 전일 종가 대비」',
            o['us1q']['list'][0]['route'] == '12/18(금) 미국장 마감 · 전일 종가 대비', o['us1q'])
    G.check('미국장 08:00 알림도 웹푸시로 대리(1)에만 발송', o['us1fetch'] == '1', o['us1fetch'])
    G.check('미국장 APK 대기열 — 제목·본문 합친 글 1건',
            len(o['us1in']) == 1 and o['us1in'][0]['text'] == '📉 간밤 미국장 하락 · S&P500 -1.43% / 나스닥 -2.21% · 12/18(금) 미국장 마감 · 전일 종가 대비', o['us1in'])
    G.check('08:01 같은 날 이미 성공 — 조회 0·알림 0', o['us1b']['us'].get('skip') == 'done' and o['us1bYf'] == 0, (o['us1b'], o['us1bYf']))
    G.check('08:11 은 창 밖 — 조회 0', o['late'].get('us') is None and o['lateYf'] == 0, (o['late'], o['lateYf']))
    G.check('일요일 08:00 — 같은 세션(12/18)은 다시 알리지 않는다(중복 0)', o['sun']['us'].get('skip') == 'session' and o['sun']['us'].get('sent') is None, o['sun'])
    G.check('월요일 08:00 — 같은 세션(12/18)은 다시 알리지 않는다(중복 0)', o['mon']['us'].get('skip') == 'session', o['mon'])
    G.check('일·월요일 뒤에도 큐·대기열에 새 알림 0', o['qAfter']['seq'] == 1 and o['inAfter'] == 1, (o['qAfter'], o['inAfter']))
    G.check('새 세션(12/21 EST) — S&P500 -2.90%·나스닥 -0.40% → S&P500 만 제목에: 「📉 간밤 미국장 하락 · S&P500 -2.90%」',
            o['tueq']['list'][-1]['name'] == '📉 간밤 미국장 하락 · S&P500 -2.90%', o['tueq'])
    G.check('새 세션 본문 날짜 = 12/21(월)', o['tueq']['list'][-1]['route'] == '12/21(월) 미국장 마감 · 전일 종가 대비', o['tueq'])
    G.check('미국장 대기열은 최신 1건만 유지(이전 12/18 은 새것이 대체)', len(o['tuein']) == 1 and o['tuein'][0]['market'] == 'us' and o['tuein'][0]['title'].endswith('S&P500 -2.90%'), o['tuein'])
    G.check('상승 마감 세션 — 알림 0', o['wed']['us'].get('sent') == 0, o['wed'])
    G.check('상승 세션도 mkt.us.2026-12-22 에 lvl 0 으로 판정 기록', o['wedRec'] and o['wedRec'].get('lvl') == 0 and o['wedRec'].get('alerted') is False, o['wedRec'])
    G.check('판정한 날의 08:05 재틱 — skip done', o['wed2']['us'].get('skip') == 'done', o['wed2'])
    G.check('push_pull — 대리는 08:00 증시 알림을 시간 제한 없이 제목·본문 그대로 받는다',
            o['pullD']['n'] == 1 and o['pullD']['title'] == '📉 간밤 미국장 하락 · S&P500 -1.43% / 나스닥 -2.21%' and
            o['pullD']['body'] == '12/18(금) 미국장 마감 · 전일 종가 대비' and
            o['pullD']['events'][0]['kind'] == 'market', o['pullD'])
    G.check('push_pull — 관리자·팀장은 0건', o['pullA']['n'] == 0 and o['pullT']['n'] == 0, (o['pullA']['n'], o['pullT']['n']))
    G.check('웹푸시 발송은 모두 대리(1)만 — 다른 직책 0', o['fetchAll'] == '1,1', o['fetchAll'])


# ─────────────────────────────────────────────────────────────────────────────
def test_apk_notice_bridge():
    js = """
    __seedSubs();
    var R = {}, i;
    function N(tok, devk, dev) {
      var p = { action: 'notice', auth: tok, ver: '0', devlbl: 'x' };
      if (devk) p.devk = devk;
      if (dev) p.dev = dev;
      return JSON.parse(doGet({ parameter: p }).text);
    }
    // 대기열에 코스피 -1.32% 알림 하나 만들어 둔다(실제 mktEmit_ 경로)
    mktEmit_({ kind: 'market', market: 'kr', level: 1, title: '📉 코스피 -1.32% 하락',
      body: '전일 종가 대비 · 1% 하락 기준 도달', key: 'mkt|kr|2026-12-18|ks|1' }, Date.UTC(2026, 11, 18, 0, 5, 0));
    R.in0 = __inbox().length;
    // 첫 조회(대리·apk) — 기준선만 잡고 실제 공지(비어 있음)를 그대로 준다(앱과 같은 규칙: 첫 응답은 알림 없음)
    R.first = N('@DAERI@', 'apk', 'dev1');
    R.afterFirst = __inbox().length;
    // 두 번째 조회 — 대기열의 증시 알림 1건을 꺼내 준다
    R.alert = N('@DAERI@', 'apk', 'dev1');
    R.afterAlert = __inbox().length;
    // 같은 알림이 다시 나오지 않게, 지난번 글을 그대로 다시 준다(서명 같음 → 앱이 다시 울리지 않는다)
    R.repeat = N('@DAERI@', 'apk', 'dev1');
    // 다른 직책들 + 대리지만 웹(devk=web) — 실제 공지 그대로(증시 알림은 절대 새지 않는다), 대기열도 그대로
    mktEmit_({ kind: 'market', market: 'kr', level: 2, title: '📉 코스피 -2.10% 하락',
      body: '전일 종가 대비 · 2% 하락 기준 도달', key: 'mkt|kr|2026-12-18|ks|2' }, Date.UTC(2026, 11, 18, 0, 20, 0));
    R.inBefore = __inbox().length;
    R.adm = N('@ADMIN@', 'apk', 'dev2');
    R.team = N('@TEAM@', 'apk', 'dev3');
    R.kim = N('@KIM@', 'apk', 'dev4');
    R.wi = N('@WI@', 'apk', 'dev5');
    R.gwan = N('@GWAN@', 'apk', 'dev6');
    R.webDaeri = N('@DAERI@', 'web', 'dev7');
    R.inAfterOthers = __inbox().length;
    R.marketNoticeOther = marketNoticeFor_({ auth: '@ADMIN@', devk: 'apk', dev: 'x' });
    R.marketNoticeGwan = marketNoticeFor_({ auth: '@GWAN@', devk: 'apk', dev: 'x' });
    R.marketNoticeWeb = marketNoticeFor_({ auth: '@DAERI@', devk: 'web', dev: 'dev7' });
    // 새 실제 공지가 올라오면 대리 apk 에게 그것을 먼저 내보낸다(다음 조회에서 대기 중이던 증시 알림)
    noticeSave('내일 오전 차량 점검', '관리자');
    R.realNew = N('@DAERI@', 'apk', 'dev1');
    R.mkt2 = N('@DAERI@', 'apk', 'dev1');
    // 그 뒤에는 같은 증시 알림 글을 유지한다(서명 같음 → 추가 알림 0)
    R.mkt2b = N('@DAERI@', 'apk', 'dev1');
    R.inEnd = __inbox().length;
    // 실제 공지가 바뀌면 시장 알림 뒤라도 새 공지를 내보낸다
    noticeSave('오후 3시 정전 대비', '관리자');
    R.realNewer = N('@DAERI@', 'apk', 'dev1');
    // 새 기기 첫 조회는 실제 공지가 기준선(대기열이 있어도 첫 응답으로 바로 알리지 않는다)
    mktEmit_({ kind: 'market', market: 'kr', level: 3, title: '📉 코스피 -3.10% 하락',
      body: '전일 종가 대비 · 3% 하락 기준 도달', key: 'mkt|kr|2026-12-18|ks|3' }, Date.UTC(2026, 11, 18, 0, 30, 0));
    R.dev2first = N('@DAERI@', 'apk', 'dev9');
    R.dev2second = N('@DAERI@', 'apk', 'dev9');
    R.apkState = pushGetObj_('mkt.apk.v1', null);
    __R.push(JSON.stringify(R));
    """
    js = js.replace('@DAERI@', TOK_DAERI).replace('@ADMIN@', TOK_ADMIN).replace('@TEAM@', TOK_TEAM)
    js = js.replace('@KIM@', TOK_KIM).replace('@WI@', TOK_WI).replace('@GWAN@', TOK_GWAN)
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    at1 = o['alert']['notice']
    G.check('대기열에 증시 알림 1건 준비', o['in0'] == 1, o['in0'])
    G.check('대리 APK 첫 조회 — 기준선만 잡고 알림 없음(실제 공지 그대로)', o['first'].get('ok') is True and
            (o['first']['notice']['text'] or '') == '' and o['afterFirst'] == 1, (o['first'], o['afterFirst']))
    G.check('대리 APK 두 번째 조회 — 증시 알림 글을 그대로 받는다',
            at1['text'] == '📉 코스피 -1.32% 하락 · 전일 종가 대비 · 1% 하락 기준 도달' and
            at1['updatedAt'] == '2026-12-18T09:05:00+09:00', at1)
    G.check('증시 알림을 꺼낸 뒤 대기열에서 빠진다', o['afterAlert'] == 0, o['afterAlert'])
    G.check('다음 조회에는 같은 글을 다시 준다(서명 같음 → 앱 재알림 0)',
            o['repeat']['notice']['text'] == at1['text'] and o['repeat']['notice']['updatedAt'] == at1['updatedAt'], o['repeat'])
    G.check('관리자·팀장·김주임·위주임·관제용은 증시 알림을 받지 않는다(실제 공지 그대로)',
            all((o[k]['notice']['text'] or '') == '' for k in ('adm', 'team', 'kim', 'wi', 'gwan')),
            {k: o[k]['notice'] for k in ('adm', 'team', 'kim', 'wi', 'gwan')})
    G.check('대리라도 웹(devk=web) 공지 조회에는 증시 알림이 새지 않는다', (o['webDaeri']['notice']['text'] or '') == '', o['webDaeri'])
    G.check('다른 직책 요청은 대기열을 소비하지 않는다', o['inAfterOthers'] == 1 and o['inBefore'] == 1, (o['inBefore'], o['inAfterOthers']))
    G.check('marketNoticeFor_ — 관리자·관제용·웹에는 null',
            o['marketNoticeOther'] is None and o['marketNoticeGwan'] is None and o['marketNoticeWeb'] is None,
            (o['marketNoticeOther'], o['marketNoticeGwan'], o['marketNoticeWeb']))
    G.check('새 실제 공지가 오면 대리 APK 에게 실제 공지를 먼저 내보낸다',
            o['realNew']['notice']['text'] == '내일 오전 차량 점검' and o['realNew']['notice']['updatedAt'] != '', o['realNew'])
    G.check('그 다음 조회에서 대기 중이던 -2% 증시 알림이 나온다', o['mkt2']['notice']['text'] == '📉 코스피 -2.10% 하락 · 전일 종가 대비 · 2% 하락 기준 도달', o['mkt2'])
    G.check('그 뒤에는 같은 증시 알림 글을 유지(중복 알림 0)', o['mkt2b']['notice']['text'] == o['mkt2']['notice']['text'] and
            o['mkt2b']['notice']['updatedAt'] == o['mkt2']['notice']['updatedAt'], o['mkt2b'])
    G.check('대기열 끝 — 모두 소비됨', o['inEnd'] == 0, o['inEnd'])
    G.check('시장 알림 뒤에도 실제 공지가 또 바뀌면 새 공지를 내보낸다', o['realNewer']['notice']['text'] == '오후 3시 정전 대비', o['realNewer'])
    G.check('새 기기 첫 조회는 현재 실제 공지가 기준선(증시 알림을 바로 꺼내지 않음)', o['dev2first']['notice']['text'] == '오후 3시 정전 대비', o['dev2first'])
    G.check('새 기기 두 번째 조회에서 증시 알림을 받는다', o['dev2second']['notice']['text'] == '📉 코스피 -3.10% 하락 · 전일 종가 대비 · 3% 하락 기준 도달', o['dev2second'])


# ─────────────────────────────────────────────────────────────────────────────
def test_push_filters_and_sw():
    # pushPendingFor_ / pushPullFor_ / pushMessage_ 직접 점검 + sw.js 정적·실행 점검
    js = """
    __seedSubs();
    mktEmit_({ kind: 'market', market: 'kr', level: 1, title: '📉 코스피 -1.32% 하락',
      body: '전일 종가 대비 · 1% 하락 기준 도달', key: 'mkt|kr|2026-12-18|ks|1' }, Date.UTC(2026, 11, 18, 0, 5, 0));
    var R = {}, S = pushLoadSubs_(), i, sub = {};
    for (i = 0; i < S.length; i++) sub[S[i].role] = S[i];
    // onlyTest=true(조용한 시간) 여유 — 대리만 market 이벤트가 보인다
    R.pendD = pushPendingFor_(sub['대리'], true).length;
    R.pendA = pushPendingFor_(sub['관리자'], true).length;
    R.pendT = pushPendingFor_(sub['팀장'], true).length;
    R.pendK = pushPendingFor_(sub['김주임'], true).length;
    R.pendW = pushPendingFor_(sub['위주임'], true).length;
    R.pendG = pushPendingFor_(sub['관제용'], true).length;
    R.msg = pushMessage_(pushPullFor_(__endOf('대리')).events);
    R.msg1 = pushMessage_([{ kind: 'market', veh: '', time: '', name: '📉 코스피 -1.32% 하락', route: '전일 종가 대비 · 1% 하락 기준 도달' }]);
    __R.push(JSON.stringify(R));
    """
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    G.check('pushPendingFor_ — 조용한 시간에도 대리에게만 증시 이벤트 1건', o['pendD'] == 1, o['pendD'])
    G.check('pushPendingFor_ — 다른 직책 0건(관리자·팀장·김주임·위주임·관제용)',
            [o['pendA'], o['pendT'], o['pendK'], o['pendW'], o['pendG']] == [0, 0, 0, 0, 0], o)
    G.check('pushPullFor_ 응답의 제목·본문 — 서버 생성 문자열 그대로',
            o['msg']['title'] == '📉 코스피 -1.32% 하락' and o['msg']['body'] == '전일 종가 대비 · 1% 하락 기준 도달', o['msg'])
    G.check('pushMessage_ — kind:market 제목·본문을 그대로 돌려준다', o['msg1']['title'] == '📉 코스피 -1.32% 하락' and
            o['msg1']['body'] == '전일 종가 대비 · 1% 하락 기준 도달', o['msg1'])

    # sw.js: 증시 알림은 08:00에도 시간 제한 없이 pushText 로 제목·본문이 나와야 한다
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    G.check('sw.js — pushMarkets_ 헬퍼가 있다', 'function pushMarkets_' in sw)
    G.check('sw.js — pushHandle 이 mk 를 시간 제한(pushTimeOk_) 검사보다 먼저 처리한다',
            sw.find('var mk = pushMarkets_(o);') > 0 and
            sw.find('var mk = pushMarkets_(o);') < sw.find('if (!test && !isRem && !pushTimeOk_()) return null;'))
    G.check('sw.js — pushShow 가 증시 알림 전용 tag 를 쓴다', "hn-puls-market-" in sw)
    # dukpy 로 sw.js 의 pushMarkets_·pushText 를 실제로 돌려 본다
    import dukpy
    prelude = r"""
    var self = { addEventListener: function () {}, registration: {}, clients: {}, location: { origin: 'https://hn-puls.github.io' } };
    var caches = { open: function () { return Promise.resolve({ addAll: function () { return Promise.resolve(); }, put: function () {} }); }, keys: function () { return Promise.resolve([]); }, delete: function () { return Promise.resolve(); }, match: function () { return Promise.resolve(null); } };
    """
    prog = prelude + sw + r"""
    var o = { events: [{ kind: 'market', veh: '', time: '', name: '📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%', route: '12/17(목) 미국장 마감 · 전일 종가 대비' }] };
    var mk = pushMarkets_(o);
    var t = pushText(o);
    var t2 = pushText({ events: [{ veh: '3329', time: '09:10', name: '김금숙', route: '북일 - 터미널' }] });
    JSON.stringify({ n: mk.length, t: t, t2: t2 });
    """
    try:
        swres = json.loads(dukpy.evaljs(prog))
    except Exception as e:  # noqa: BLE001
        swres = {'err': str(e)[:200]}
    G.check('sw.js 실행 — 증시 이벤트를 찾고 제목·본문 그대로 pushText',
            swres.get('n') == 1 and swres.get('t', {}).get('title') == '📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%' and
            swres.get('t', {}).get('body') == '12/17(목) 미국장 마감 · 전일 종가 대비' and swres.get('t', {}).get('kind') == 'market', swres)
    G.check('sw.js 실행 — 기존 배차 알림 문구는 그대로', swres.get('t2', {}).get('title') == '3329 09:10 김금숙', swres)


# ─────────────────────────────────────────────────────────────────────────────
def test_static_wire():
    gs = open(G.GS_PATH, encoding='utf-8').read()
    m = re.search(r'function pushTick\(\) \{(.*?)\n\}', gs, re.S)
    G.check('pushTick 안에 marketTick_ 호출이 따로 try/catch 로 들어 있다',
            m is not None and 'marketTick_({})' in m.group(1) and "catch (errMkt)" in m.group(1), m and m.group(1)[-300:])
    G.check('BUILD 는 v47-2026-12-21a (v44 증시 위에 v46 ?action=market)', "var BUILD = 'v47-2026-12-21a';" in gs)
    G.check('push_key 응답에 build 가 실린다', 'holidays: (authOk(p.auth, p.ver) ? pushHolidaysOut_() : null), build: BUILD' in gs)
    G.check('doGetMain notice 는 marketNoticeFor_ 를 거친다', 'marketNoticeFor_(p)' in gs and
            "if (__mktN) return out({ ok: true, notice: __mktN });" in gs)


def main():
    test_helpers()
    test_kr_levels()
    test_kr_guards_and_failures()
    test_us_0800()
    test_apk_notice_bridge()
    test_push_filters_and_sw()
    test_static_wire()
    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
