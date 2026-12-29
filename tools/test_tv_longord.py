#!/usr/bin/env python3
"""TV 관제 — 하단 상태 줄 가운데 「장거리 순서」 자동 연동 (2026-12-29 지시).

chris 님 요청: "이거 자동연동되게 넣어줘 티비용에다가 하단중앙부분 장거리 순서 연동"
시안(1483×900): 하단 상태 줄 가운데 파란 굵은 글씨 `12.23-3329 / 12.24-3439 / 12.28-5988`.

  ① longRunHit — 앱 index.html 과 같은 규칙: 관외 지명(longPlaceHit)이 있고 은광 통학·취소가 아닌 줄만 실제 장거리.
  ② longOrderTokens — O~R열 「장거리 3건」 표(예: '12.23-3329 / 12.24-3439 / 12.28-5988')를 앱과 같은 정규식으로 읽고,
     기본 순환(3329·5988·3439) 밖(5330 등)·다른 전달사항·두 번째 표는 뺀다.
  ③ longOrderText — 차량마다 가장 최근 날짜 → 오래된 날짜부터 `M.D-차량번호` 를 ' / ' 로 잇는다.
     · 중복 차량은 최근 것만, 이력 없는 차량은 빼고, 이력이 하나도 없으면 ''(숨김 — 날짜를 지어내지 않는다)
     · 내일 이후 날짜 토큰은 이력으로 치지 않는다 · 연도 넘김 · 앞자리 0 없이 · 같은 날짜는 기본 순환 순서
     · 화면에 걸린 배차표가 오늘이면 그 탭의 실제 장거리 운행(관외·은광 제외·취소 제외)을 오늘 날짜로 반영
  ④ drawFoot — #longord 글자를 설정(이력 없으면 빈 글자), foot 안에 #conn·#upd·#tver·#role·#tvlogout 그대로.
  ⑤ CSS — 파란 굵은 글씨(#1d4ed8 · 900), 가운데 정렬, 넘침 방지(nowrap·min-width:0·overflow hidden), :empty 숨김.
  ⑥ 배포 정합 — tv.html = tv/index.html, TV_VER = tv-ver.json, 판 이름 tv261214 유지.

    python3 tools/test_tv_longord.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

SRC = open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read()
CSS = re.search(r'<style>(.*?)</style>', SRC, re.S).group(1)

# 실제 시트와 같은 배치: 차량 머리 2·6·10열(0부터), 전달사항은 14열부터(장거리 표는 15열 = P열)
HEAD = ['', '', '3 3 2 9', '', '', '', '5 9 8 8', '', '', '', '3 4 3 9', '', '', '', '', '']
TITLE = ['', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '12월 29일 (화)']


def grid(rows, memo=''):
    out = [['', '.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''], [], TITLE, HEAD]
    for r in rows:
        out.append(r)
    if memo:
        m = ['', '', '', '', '', '', '', '', '', '', '', '', '', '', '', memo, '']
        out.append(m)
        out.append(['', '', '이름5', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
    return out


def row(no, name, time='', route=''):
    r = [''] * 17
    col = {'3329': 2, '5988': 6, '3439': 10}[no]
    r[col] = name
    r[col + 1] = time
    r[col + 2] = route
    return r


def main():
    w = W.Web('tv.html')
    w.set('todayISO = function () { return "2026-12-29"; };')
    w.set('T.today = "2026-12-29"; T.gridISO = "2026-12-29"; T.wantISO = "2026-12-29"; T.cal = {}; T.vehs = []; T.notes = {}; T.vret = {}; T.role = "위주임"; T.at = 0; T.bad = false;')

    # ── ① longRunHit — 앱 index.html 과 같은 규칙 ─────────────
    cases = [
        ({'route': '해남 - 광주조대병원'}, True),
        ({'route': '지회 - 목포평화광장'}, True),
        ({'route': '구교 공간 - 영암 은광'}, False),              # 은광 통학 제외
        ({'route': '해남 - 광주조대병원', 'cancel': True}, False),  # 취소 제외
        ({'route': '지회 - 해남종합병원'}, False),                 # 관내
        ({'route': ''}, False),
        (None, False),
    ]
    for run, want in cases:
        got = w.raw('longRunHit(%s)' % json.dumps(run, ensure_ascii=False))
        W.check('① longRunHit %r → %r' % (run, want), got == want, got)
    W.check('① 기본 순환 — 앱과 같은 3439 → 5988 → 3329',
            w.val('LONG_CYCLE') == ['3439', '5988', '3329'], w.val('LONG_CYCLE'))

    # ── ② longOrderTokens ───────────────────────────────────
    notes = ['(월,금) 박일수 10시 화산', '12.23-3329 / 12.24-3439 / 12.28-5988', '1/4(월) 김계선 10:00 해남 - 광주시립요양원']
    tk = w.val('longOrderTokens(%s)' % json.dumps(notes, ensure_ascii=False))
    W.check('② 「장거리 3건」 표를 토큰 3개로 읽는다', [(t['mo'], t['dd'], t['no']) for t in tk]
            == [(12, 23, '3329'), (12, 24, '3439'), (12, 28, '5988')], tk)
    W.check('② 표가 아닌 전달사항·두 번째 표는 안 본다 — 첫 표 하나만',
            w.val('longOrderTokens(%s)' % json.dumps(notes + ['12.01-3329 / 12.02-5988'], ensure_ascii=False)).__len__() == 3, '')
    W.check('② 5330 대체 차량 토큰은 뺀다',
            w.val('longOrderTokens(["12.29-5330 / 12.28-5988"])') == [{'mo': 12, 'dd': 28, 'no': '5988'}],
            w.val('longOrderTokens(["12.29-5330 / 12.28-5988"])'))
    W.check('② 표가 없으면 빈 배열', w.val('longOrderTokens(["전달사항만"])') == [], w.val('longOrderTokens(["전달사항만"])'))
    W.check('② 슬래시·쉼표·가운뎃점 구분 모두 읽는다',
            len(w.val('longOrderTokens(["12.23-3329, 12.24-3439 · 12.28-5988"])')) == 3, '')

    # ── ③ longOrderText ─────────────────────────────────────
    def order(memo_notes, grid_obj=None, grid_iso='2026-12-29', today='2026-12-29'):
        w.set('todayISO = function () { return %s; };' % json.dumps(today))
        w.set('var __N = %s;' % json.dumps(memo_notes, ensure_ascii=False))
        w.set('var __G = %s;' % json.dumps(grid_obj, ensure_ascii=False))
        w.set('var __O = longOrderText(__N, __G, %s, %s);' % (json.dumps(grid_iso), json.dumps(today)))
        return w.raw('__O')

    # 시안 그대로 — 12.23-3329 / 12.24-3439 / 12.28-5988
    o = order(['(월,금) 고정', '12.23-3329 / 12.24-3439 / 12.28-5988'])
    W.check('③ 시안 — 12.23-3329 / 12.24-3439 / 12.28-5988', o == '12.23-3329 / 12.24-3439 / 12.28-5988', o)
    # 같은 차량이 두 번 — 가장 최근 것만, 없는 차량은 빼고
    o = order(['12.20-3329 / 12.21-3329 / 12.22-3439'])
    W.check('③ 중복 차량은 최근 것만 · 이력 없는 차량은 빼고', o == '12.21-3329 / 12.22-3439', o)
    # 이력이 전혀 없으면 빈 글자(숨김) — 날짜를 지어내지 않는다
    for nn in ([], ['전달사항만'], ['12.30-3329 / 12.31-3439']):
        o = order(nn)
        W.check('③ 이력 없음 %r → 빈 글자' % (nn,), o == '', o)
    # 내일 이후 토큰은 빼고 어제·오늘은 넣는다
    o = order(['12.28-5988 / 12.29-3329 / 12.30-3439'])
    W.check('③ 내일(12.30) 토큰은 이력에서 빼고 오늘(12.29)까지 쓴다', o == '12.28-5988 / 12.29-3329', o)
    # 연도 넘김 — 1.2 가 12.30 보다 뒤(2027년)
    o = order(['12.30-3329 / 1.2-5988'], today='2027-01-02')
    W.check('③ 연도 넘김 — 12.30-3329 / 1.2-5988', o == '12.30-3329 / 1.2-5988', o)
    # 앞자리 0 없이
    o = order(['12.03-5988 / 12.04-3329'])
    W.check('③ 앞자리 0 없이 — 12.3-5988 / 12.4-3329', o == '12.3-5988 / 12.4-3329', o)
    # 같은 날짜 — 기본 순환 순서(3439 · 5988 · 3329)
    o = order(['12.28-3329 / 12.28-5988 / 12.28-3439'])
    W.check('③ 같은 날짜는 기본 순환 순서', o == '12.28-3439 / 12.28-5988 / 12.28-3329', o)

    # 오늘 탭의 실제 장거리 운행 — 3329 광주 → 오늘 날짜로 맨 뒤(다음 차례에서 빠짐)
    g1 = grid([row('3329', '이름1', '10:00', '해남 - 광주조대병원')], memo='12.23-3329 / 12.24-3439 / 12.28-5988')
    o = order(['12.23-3329 / 12.24-3439 / 12.28-5988'], grid_obj=g1, grid_iso='2026-12-29')
    W.check('③ 오늘 탭 실제 장거리(3329 광주) → 12.24-3439 / 12.28-5988 / 12.29-3329',
            o == '12.24-3439 / 12.28-5988 / 12.29-3329', o)
    # 오늘 탭이지만 은광·관내·취소는 세지 않는다
    g2 = grid([row('3329', '이름1', '08:10', '구교 공간 - 영암 은광'),
               row('5988', '이름3', '09:10', '지회 - 해남종합병원'),
               row('3439', '이름4', '10:00', '해남 - 목포 취소')])
    o = order(['12.23-3329 / 12.24-3439 / 12.28-5988'], grid_obj=g2, grid_iso='2026-12-29')
    W.check('③ 은광·관내·취소 줄은 오늘 장거리로 세지 않는다', o == '12.23-3329 / 12.24-3439 / 12.28-5988', o)
    # 내일(12/30) 탭을 걸었을 때는 그 탭의 배차를 오늘 이력으로 세지 않는다
    g3 = grid([row('3329', '이름1', '10:00', '해남 - 광주조대병원')], memo='12.23-3329 / 12.24-3439 / 12.28-5988')
    o = order(['12.23-3329 / 12.24-3439 / 12.28-5988'], grid_obj=g3, grid_iso='2026-12-30')
    W.check('③ 내일 탭 배차는 아직 이력이 아니다', o == '12.23-3329 / 12.24-3439 / 12.28-5988', o)
    # 오늘 탭에서 5330 대체 차량의 장거리는 3대 순서에 넣지 않는다 (시간 얼에 단독 5330 = 그 줄부터 대체 차량)
    r_sub = [''] * 17
    r_sub[3] = '5330'
    r_after = [''] * 17
    r_after[2] = '이름5'
    r_after[3] = '10:00'
    r_after[4] = '해남 - 광주조대병원'
    g4 = grid([r_sub, r_after], memo='12.23-3329 / 12.24-3439 / 12.28-5988')
    o = order(['12.23-3329 / 12.24-3439 / 12.28-5988'], grid_obj=g4, grid_iso='2026-12-29')
    W.check('③ 5330 대체 차량 장거리는 순서에 넣지 않는다', o == '12.23-3329 / 12.24-3439 / 12.28-5988', o)

    # ── ④ drawFoot — #longord ───────────────────────────────
    w.set('todayISO = function () { return "2026-12-29"; };')
    g5 = grid([row('5988', '이름2', '13:20', '지회 - 해남종합병원')], memo='12.23-3329 / 12.24-3439 / 12.28-5988')
    w.set('T.grid = %s; T.gridISO = "2026-12-29"; T.at = Date.now(); T.bad = false; T.role = "위주임";' % json.dumps(g5, ensure_ascii=False))
    w.set('drawFoot();')
    lt = w.raw("document.getElementById('longord').textContent")
    W.check('④ drawFoot — #longord 에 장거리 순서 글자', lt == '12.23-3329 / 12.24-3439 / 12.28-5988', lt)
    W.check('④ drawFoot — title 안내', '왼쪽이 다음 차례' in w.raw("document.getElementById('longord').title"), '')
    W.check('④ drawFoot — 왼쪽 상태·직책 글자는 그대로',
            w.raw("document.getElementById('conn').textContent") == '연결됨 · 5초마다 자동 갱신'
            and w.raw("document.getElementById('role').textContent") == '접속 직책 · 위주임', '')
    g6 = grid([row('5988', '이름2', '13:20', '지회 - 해남종합병원')], memo='')
    w.set('T.grid = %s;' % json.dumps(g6, ensure_ascii=False))
    w.set('drawFoot();')
    W.check('④ 표가 없으면 #longord 는 빈 글자(숨김)', w.raw("document.getElementById('longord').textContent") == '', '')
    w.set('T.grid = null; drawFoot();')
    W.check('④ 배차표가 없어도 오류 없이 빈 글자', w.raw("document.getElementById('longord').textContent") == '', '')

    # ── ⑤ 마크업·CSS ────────────────────────────────────────
    foot = re.search(r'<div class="foot">(.*?)</div>', SRC, re.S).group(1)
    W.check('⑤ foot 안에 #longord — 왼쪽 상태(#conn·#upd·#tver) 뒤, #role 앞',
            'id="longord"' in foot and foot.index('id="tver"') < foot.index('id="longord"') < foot.index('id="role"'), foot[:200])
    W.check('⑤ 기존 하단 부품 그대로 — #led·#conn·#upd·#tver·#role·#tvlogout',
            all(x in foot for x in ('id="led"', 'id="conn"', 'id="upd"', 'id="tver"', 'id="role"', 'id="tvlogout"')), '')
    rule = re.search(r'\.foot \.longord\{([^{}]*)\}', CSS, re.S)
    body = rule.group(1) if rule else ''
    W.check('⑤ .foot .longord 규칙 존재', bool(rule), '')
    W.check('⑤ 파란 굵은 글씨 — #1d4ed8 · font-weight:900', 'color:#1d4ed8' in body and 'font-weight:900' in body, body)
    W.check('⑤ 상태 줄 정가운데 — left:50% + translate(-50%,-50%) 절대 배치',
            'position:absolute' in body and 'left:50%' in body and 'translate(-50%,-50%)' in body, body)
    W.check('⑤ .foot 에 position:relative — 가운데 배치의 기준', '.foot{position:relative}' in CSS, '')
    W.check('⑤ 글자 크기 clamp(15px,1.55vw,30px) — 1483px 에서 약 23px(시안 22~24px)',
            'font-size:clamp(15px,1.55vw,30px)' in body, body)
    W.check('⑤ 이력 없으면 숨김 — .foot .longord:empty{display:none}', '.foot .longord:empty{display:none}' in CSS, '')
    W.check('⑤ 좁은 화면(≤760px) — 아래 줄 가운데로 내려온다(static)',
            '@media (max-width:760px)' in CSS and '.foot .longord{position:static;transform:none;order:10;flex:1 1 100%;text-align:center}' in CSS, '')
    W.check('⑤ 기존 하단 상태 줄 규칙 그대로 — .foot{...gap:.8rem...}', '.foot{flex:0 0 auto;display:flex;align-items:center;gap:.8rem;' in CSS, '')
    W.check('⑤ drawFoot 에서 fitLongord 호출 — 좌우 문구와 겹치면 그 자리에서 글씨를 줄임',
            'fitLongord();' in SRC and 'function fitLongord()' in SRC, '')
    W.check('⑤ fitLongord — 양옆 남는 폭의 작은 쪽을 보고 줄인다',
            'Math.min(cx - leftEnd, rightStart - cx)' in SRC and 'lo.style.fontSize = fs' in SRC, '')
    # 시험 틀(rect 0)에서는 아무것도 안 한다 — drawFoot 뒤 inline font-size 없음
    W.check('⑤ 그림 없는 시험 틀에서는 inline font-size 를 안 건드린다',
            not w.raw("String(document.getElementById('longord').style.fontSize || '')"), w.raw("String(document.getElementById('longord').style.fontSize || '')"))

    # ── ⑥ 배포 정합 ─────────────────────────────────────────
    tv_idx = open(os.path.join(ROOT, 'tv', 'index.html'), encoding='utf-8').read()
    W.check('⑥ tv/index.html — tv.html 과 바이트 동일', SRC == tv_idx, '')
    ver_json = json.loads(open(os.path.join(ROOT, 'tv-ver.json'), encoding='utf-8').read())
    m = re.search(r"var TV_VER = '([^']+)';", SRC)
    W.check('⑥ TV_VER = tv-ver.json', bool(m) and m.group(1) == ver_json.get('v'), [m and m.group(1), ver_json])
    W.check('⑥ 판 이름 tv261214 유지', bool(m) and m.group(1).startswith('tv261214-'), m and m.group(1))
    W.check('⑥ 비밀번호 원문·64자리 해시 없음', not re.search(r'[0-9a-f]{64}', SRC), '')

    sys.exit(W.report())


if __name__ == '__main__':
    main()
