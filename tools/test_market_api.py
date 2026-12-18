#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📉 증시 현황 조회 API (?action=market, Apps Script v46) 시험 — 2026-12-18 추가

    python3 tools/test_market_api.py

  · 대리 앱 「📉 증시」 확인창이 부르는 ?action=market 응답을 실제 apps-script.gs 로 검증.
  · 코스피·코스닥·S&P500·나스닥 4개 지수 — 현재가·전일 종가·등락률(pct)·세션 날짜·알림 단계(level).
  · 90초 캐시 — 두 번째 호출은 Yahoo 를 다시 치지 않는다(cached:true).
    fresh=1(새로고침)은 캐시를 건너뛰되 10초 안에는 Yahoo 를 다시 치지 않는다.
  · 직책 필터 — 정확히 「대리」 계정만 응답한다(관리자·팀장·김주임·위주임·관제용 forbidden, 토큰 없음 unauthorized).
  · 일부 지수 실패 — 직전 캐시가 있으면 stale 값으로, 없으면 그 지수만 ok:false(다른 지수는 정상).
  · BUILD v46 · 편집기용 marketApiProbe() · doGet 배선 정적 검사.
"""
import json
import os
import re
import sys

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

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]

PRE_JS = r"""
var __MKT = {};
var __YF = 0;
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
      chartPreviousClose: 99999,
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
function __callMarket(tok, extra) {
  var p = { action: 'market' };
  if (tok) { p.auth = tok; p.ver = '0'; }
  if (extra) for (var k in extra) p[k] = extra[k];
  return JSON.parse(doGet({ parameter: p }).text);
}
"""


def pre(extra=''):
    return PRE_JS + '\n' + G.PUSH_STUB + '\n' + (extra or '')


def J(x):
    return json.dumps(x, ensure_ascii=False)


def test_market_endpoint():
    js = """
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 988));
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 1005));
    __setQuote('^GSPC', __usQuote('2026-12-17', '2026-12-16', 7000, 6944));
    __setQuote('^IXIC', __usQuote('2026-12-17', '2026-12-16', 24000, 23472));
    __setKst('2026-12-18', '19:00');
    var R = {}, y0;
    R.noauth = __callMarket('');
    R.admin = __callMarket('@ADMIN@');
    R.team = __callMarket('@TEAM@');
    R.kim = __callMarket('@KIM@');
    R.wi = __callMarket('@WI@');
    R.yfAfterOthers = __YF;
    y0 = __YF;
    R.m1 = __callMarket('@DAERI@');
    R.yf1 = __YF - y0;
    // 같은 시각 두 번째 — 90초 캐시
    y0 = __YF;
    R.m2 = __callMarket('@DAERI@');
    R.yf2 = __YF - y0;
    // fresh=1 이지만 10초 안 — 캐시 그대로
    y0 = __YF;
    R.m3 = __callMarket('@DAERI@', { fresh: '1' });
    R.yf3 = __YF - y0;
    // 30초 뒤 fresh=1 — 캐시를 건너뛰고 새로 조회
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 979));
    __setKst('2026-12-18', '19:00');
    __GS_NOW += 30 * 1000; Date.now = function () { return __GS_NOW; };
    y0 = __YF;
    R.m4 = __callMarket('@DAERI@', { fresh: '1' });
    R.yf4 = __YF - y0;
    // 90초 캐시 지나면 fresh 없이도 새로 조회
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 950));
    __GS_NOW += 91 * 1000; Date.now = function () { return __GS_NOW; };
    y0 = __YF;
    R.m5 = __callMarket('@DAERI@');
    R.yf5 = __YF - y0;
    R.stored = pushGetObj_('mkt.quote.v1', null);
    __R.push(JSON.stringify(R));
    """
    js = js.replace('@DAERI@', TOK_DAERI).replace('@ADMIN@', TOK_ADMIN).replace('@TEAM@', TOK_TEAM)
    js = js.replace('@KIM@', TOK_KIM).replace('@WI@', TOK_WI)
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    G.check('토큰 없음 → unauthorized', o['noauth'].get('ok') is False and o['noauth'].get('error') == 'unauthorized', o['noauth'])
    G.check('관리자·팀장·김주임·위주임 → forbidden (다른 직책 차단)',
            all(o[k].get('ok') is False and o[k].get('error') == 'forbidden' for k in ('admin', 'team', 'kim', 'wi')),
            {k: o[k] for k in ('admin', 'team', 'kim', 'wi')})
    G.check('차단된 요청은 Yahoo 를 부르지 않는다', o['yfAfterOthers'] == 0, o['yfAfterOthers'])
    m1 = o['m1']
    G.check('대리 → ok:true · 4개 지수 · cached:false · liveCount 4',
            m1.get('ok') is True and len(m1.get('indices') or []) == 4 and m1.get('cached') is False and m1.get('liveCount') == 4, m1)
    G.check('첫 조회는 Yahoo 4회(코스피·코스닥·S&P500·나스닥)', o['yf1'] == 4, o['yf1'])
    ks, kq, sp, nd = m1['indices']
    G.check('지수 순서·이름·심볼 — 코스피/코스닥/S&P500/나스닥',
            [x['name'] for x in m1['indices']] == ['코스피', '코스닥', 'S&P500', '나스닥']
            and [x['sym'] for x in m1['indices']] == ['^KS11', '^KQ11', '^GSPC', '^IXIC']
            and [x['key'] for x in m1['indices']] == ['ks', 'kq', 'sp', 'nd'], m1['indices'])
    G.check('코스피 -1.20% · 현재 988 · 전일 1000 · 단계 1',
            ks['ok'] and abs(ks['price'] - 988) < 0.01 and abs(ks['prevClose'] - 1000) < 0.01
            and abs(ks['pct'] - (-1.2)) < 0.011 and ks['level'] == 1, ks)
    G.check('코스닥 +0.50% · 단계 0', kq['ok'] and abs(kq['pct'] - 0.5) < 0.011 and kq['level'] == 0, kq)
    G.check('S&P500 -0.80% · 세션 2026-12-17 · 단계 0',
            sp['ok'] and abs(sp['pct'] - (-0.8)) < 0.011 and sp['sessionDay'] == '2026-12-17' and sp['level'] == 0, sp)
    G.check('나스닥 -2.20% · 단계 2', nd['ok'] and abs(nd['pct'] - (-2.2)) < 0.011 and nd['level'] == 2, nd)
    G.check('응답에 조회 시각(atIso +09:00) · 캐시 90초(ttlMs)',
            re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00$', m1.get('atIso', '')) is not None
            and m1.get('ttlMs') == 90000, (m1.get('atIso'), m1.get('ttlMs')))
    G.check('90초 캐시 — 두 번째 호출은 cached:true · Yahoo 재호출 0',
            o['m2'].get('cached') is True and o['yf2'] == 0 and o['m2']['indices'][0]['price'] == 988, (o['m2'].get('cached'), o['yf2']))
    G.check('fresh=1 이어도 10초 안에는 캐시 그대로(Yahoo 0)',
            o['m3'].get('cached') is True and o['yf3'] == 0, (o['m3'].get('cached'), o['yf3']))
    G.check('30초 뒤 fresh=1 새로고침 — Yahoo 4회 · cached:false · 코스피 -2.10%(단계 2)',
            o['yf4'] == 4 and o['m4'].get('cached') is False and abs(o['m4']['indices'][0]['pct'] - (-2.1)) < 0.011
            and o['m4']['indices'][0]['level'] == 2, (o['yf4'], o['m4']['indices'][0]))
    G.check('90초 지나면 fresh 없이도 새로 조회 — 코스닥 -5.00% · Yahoo 4회',
            o['yf5'] == 4 and o['m5'].get('cached') is False and abs(o['m5']['indices'][1]['pct'] - (-5.0)) < 0.011
            and o['m5']['indices'][1]['level'] == 3, (o['yf5'], o['m5']['indices'][1]))
    G.check('캐시 저장 mkt.quote.v1 — 4개 지수 · liveCount 4',
            o['stored'] and return_ok(o['stored']) is True and len(o['stored']['indices']) == 4 and o['stored'].get('liveCount') == 4, o['stored'])


def return_ok(x):
    return isinstance(x, dict) and x.get('v') == 1 and bool(x.get('indices'))


def test_market_failures():
    js = """
    // 첫 조회부터 S&P500 이 HTTP 500 — 그 지수만 ok:false, 나머지는 정상
    __setQuote('^KS11', __krQuote('2026-12-18', '2026-12-17', 1000, 990));
    __setQuote('^KQ11', __krQuote('2026-12-18', '2026-12-17', 1000, 995));
    __setQuote('^GSPC', { fail: 'http' });
    __setQuote('^IXIC', __usQuote('2026-12-17', '2026-12-16', 24000, 23880));
    __setKst('2026-12-18', '19:00');
    var R = {};
    R.a = __callMarket('@DAERI@');
    // 90초 뒤 코스피가 실패하면 직전 캐시 값(stale)으로 채운다
    __setQuote('^KS11', { fail: 'throw' });
    __GS_NOW += 100 * 1000; Date.now = function () { return __GS_NOW; };
    R.b = __callMarket('@DAERI@');
    // 전부 실패해도 예외 없이 응답한다(직전 캐시로 모두 채워짐)
    __setQuote('^KQ11', { fail: 'json' });
    __setQuote('^IXIC', { fail: 'http' });
    __GS_NOW += 100 * 1000; Date.now = function () { return __GS_NOW; };
    R.c = __callMarket('@DAERI@');
    __R.push(JSON.stringify(R));
    """
    js = js.replace('@DAERI@', TOK_DAERI)
    r = G.block(GRID, pre=pre(), extra=js)
    o = json.loads(r['r'][0])
    a = o['a']
    G.check('S&P500 만 실패 → 전체 ok:true · 그 지수만 ok:false(err http) · liveCount 3',
            a.get('ok') is True and a['indices'][2]['ok'] is False and a['indices'][2].get('err') == 'http'
            and a.get('liveCount') == 3 and a['indices'][0]['ok'] is True, a)
    b = o['b']
    G.check('90초 뒤 코스피 예외 → 직전 캐시 값(stale:true · 990 · err fetch)으로 채움',
            b.get('ok') is True and b['indices'][0]['ok'] is True and b['indices'][0].get('stale') is True
            and abs(b['indices'][0]['price'] - 990) < 0.01 and b['indices'][0].get('err') == 'fetch'
            and b.get('liveCount') == 2, b['indices'][0])
    c = o['c']
    G.check('여러 지수 실패에도 예외 없이 ok:true 응답(캐시로 채움)',
            c.get('ok') is True and len(c.get('indices') or []) == 4, c)


def test_static_wire():
    gs = open(G.GS_PATH, encoding='utf-8').read()
    G.check('BUILD v46', "var BUILD = 'v46-2026-12-18a';" in gs)
    G.check('doGet 에 action=market 문 — authOk → 직책 대리 확인 → marketQuote_',
            "if (p.action === 'market')" in gs and 'marketRoleOf_(p.auth)' in gs
            and 'mktRoleOk_(mktRole)' in gs and 'marketQuote_(p)' in gs)
    G.check('marketQuote_ · marketQuoteBuild_ · marketApiProbe · 캐시 속성 mkt.quote.v1 (90초)',
            'function marketQuote_(' in gs and 'function marketQuoteBuild_(' in gs
            and 'function marketApiProbe()' in gs and "var MKT_QUOTE_PROP = 'mkt.quote.v1'" in gs
            and 'var MKT_QUOTE_TTL_MS = 90 * 1000' in gs)
    G.check('Yahoo 조회는 기존 mktFetchQuote_ 재사용', 'q = mktFetchQuote_(x.sym)' in gs)
    # 조립본과 편집기 조각(PushTrigger.gs)이 같은 코드를 담는다
    pt = os.path.join(ROOT, 'parts', 'push_trigger.gs')
    if os.path.exists(pt):
        txt = open(pt, encoding='utf-8').read()
        G.check('parts/push_trigger.gs 도 ?action=market · marketQuote_ 포함',
                "if (p.action === 'market')" in txt and 'function marketQuote_(' in txt)
    p1 = os.path.join(ROOT, 'parts', 'part1.gs')
    if os.path.exists(p1):
        G.check('parts/part1.gs(Code.gs) BUILD v46', "var BUILD = 'v46-2026-12-18a';" in open(p1, encoding='utf-8').read())


def main():
    test_market_endpoint()
    test_market_failures()
    test_static_wire()
    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
