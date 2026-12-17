#!/usr/bin/env python3
"""달력 날짜 칸 레이아웃 시험 — 위쪽 기준 세로 정렬 · 다건 일정 줄별 표시 · 글자 잘림 없음.

    python3 tools/test_calendar_cell.py

화면은 renderCal() 이 byId('pCal').innerHTML 로 그린다. 시험 틀(tools/webtest.py)은
document 를 흉내 내므로 그 HTML 을 그대로 읽어 확인한다. CSS 는 index.html 의 <style> 글을 읽어 본다.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import webtest as W  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
CSS = '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', SRC, re.S))


def rule(sel):
    """CSS 에서 선택자 하나의 선언부를 모아 돌려준다(여러 번 적혔으면 이어 붙인다).
    선택자는 쉼표로 나눈 조각이 정확히 같을 때만 고른다(.gd .labs 와 .gd .labs .lb 를 섞지 않게)."""
    out = []
    for m in re.finditer(r'(^|\n)\s*([^{}\n]*?)\s*\{([^}]*)\}', CSS):
        sels = [x.strip() for x in m.group(2).split(',')]
        if sel in sels:
            out.append(m.group(3))
    return ';'.join(out)


def cell_of(html, day):
    """그 날짜 칸(div.gd ... data-d="2026-12-XX") 하나의 HTML 을 잘라 온다."""
    key = 'data-d="2026-12-%02d"' % day
    i = html.find(key)
    if i < 0:
        return ''
    start = html.rfind('<div class="gd', 0, i)
    end = html.find('</div>', i)
    return html[start:end + 6]


def render(days, holidays=None, sel=None):
    w = W.Web('index.html')
    w.set('M.today="2026-12-17"; S.calY=2026; S.calM=12; S.sel=%s; M.reserves=[]; M.holidays=%s;'
          'M.cals=[{tab:"12월",year:2026,month:12,days:%s,boards:[]}]; WXF.days={};'
          % ('null' if not sel else '"2026-12-%02d"' % sel,
             __import__('json').dumps(holidays or {}, ensure_ascii=False),
             __import__('json').dumps(days, ensure_ascii=False)))
    w.set('renderCal()')
    return w.raw('byId("pCal").innerHTML')


# ── 1) 위쪽 기준 세로 정렬 (CSS) ─────────────────────────────
gd = rule('.gd')
W.check('.gd 는 위에서부터 쌓는다(justify-content:flex-start)', 'justify-content:flex-start' in gd, gd)
W.check('.gd 에서 아래로 밀어 붙이지 않는다(margin-top:auto 없음)', 'margin-top:auto' not in gd, gd)
W.check('.gd 는 정사각형 고정(aspect-ratio)을 쓰지 않는다', 'aspect-ratio:1/1' not in gd, gd)
W.check('.gd 에 최소 높이가 있다(세 칸이 넉넉히 들어가는 높이)', re.search(r'min-height:\s*[\d.]+rem', gd) is not None, gd)
W.check('.gd 는 세로 flex 컬럼이다', 'flex-direction:column' in gd, gd)
W.check('.gd 는 칸 밖으로 넘치지 않는다(min-width:0)', 'min-width:0' in gd, gd)
W.check('.gd > * 는 줄어들지 않는다(flex:0 0 auto)', 'flex:0 0 auto' in rule('.gd > *'), rule('.gd > *'))

labs = rule('.gd .labs')
lb = rule('.gd .labs .lb')
W.check('.labs 는 세로로 쌓는 상자다', 'flex-direction:column' in labs, labs)
W.check('.labs 는 칸 폭 안에 머문다(width:100%·min-width:0)', 'width:100%' in labs and 'min-width:0' in labs, labs)
W.check('.lb 는 말줄임 없이 여러 줄을 허용한다(text-overflow 없음)', 'text-overflow' not in lb, lb)
W.check('.lb 는 한 줄 고정(nowrap)을 쓰지 않는다', 'white-space:nowrap' not in lb, lb)
W.check('.lb 는 단어 단위로 줄을 바꾼다(word-break:keep-all)', 'word-break:keep-all' in lb, lb)
W.check('.lb 는 낱말이 길 때만 글자 사이에서 꺾는다(overflow-wrap:anywhere)', 'overflow-wrap:anywhere' in lb, lb)
W.check('.labs 에 높이·말줄임 고정 슬롯이 남아 있지 않다',
        'text-overflow' not in labs and re.search(r'(^|;)\s*height:', labs) is None, labs)
W.check('옛 .gd .hol 슬롯 규칙은 없어졌다', rule('.gd .hol') == '', rule('.gd .hol'))
W.check('7열은 minmax(0,1fr) 로 칸 폭을 넘지 않는다', 'minmax(0,1fr)' in rule('.grid7'), rule('.grid7'))
W.check('날씨 아이콘은 칸 위 오른쪽(자리 차지 없음)', 'position:absolute' in rule('.gd .wxi'), rule('.gd .wxi'))
W.check('달력 칸의 날짜 숫자는 가운데 정렬 그대로', 'align-self:center' in rule('.gd .n'), rule('.gd .n'))

# ── 2) 한 날 여러 건 — 줄별로 차례로, 잘리지 않고 ─────────────
html = render({'17': ['3329 박대리 연차', '체육회 송년회', '관광협회 출장']})
c17 = cell_of(html, 17)
W.check('17일 칸이 그려진다', c17 != '', html[:200])
W.check('숫자 → 점 → 글이 위에서부터 차례로 놓인다',
        c17.find('class="n"') < c17.find('class="marks"') < c17.find('class="labs"'), c17)
W.check('셋 다 한 줄씩 따로 나온다', c17.count('class="lb') == 3, c17)
W.check('연차가 통째로 나온다(잘리지 않음)', '>3329 박대리 연차<' in c17, c17)
W.check('행사가 통째로 나온다(예전 5자 자르기 없음)', '>체육회 송년회<' in c17, c17)
W.check('출장이 통째로 나온다', '>관광협회 출장<' in c17, c17)
W.check('글은 쌓인 순서 그대로다',
        c17.find('박대리') < c17.find('체육회') < c17.find('관광협회'), c17)
W.check('연차 줄은 연차 색(lv)', 'class="lb lv">3329 박대리 연차<' in c17, c17)
W.check('행사 줄은 행사 색(ev)', 'class="lb ev">체육회 송년회<' in c17, c17)
W.check('출장 줄은 출장 색(bs)', 'class="lb bs">관광협회 출장<' in c17, c17)
W.check('점은 그대로 점 슬롯 안에만 있다', c17.count('<i ') <= 4 and c17.count('class="marks"') == 1, c17)

# 예전에 잘리던 두 글자 예시 — 5자 잘림이 사라졌는지 소스에서도 확인
W.check('소스에 labels[0].slice(0, 5) 잘라 쓰기가 없다', 'labels[0].slice(0, 5)' not in SRC, '')

# ── 3) 4건 이상 — 마지막 줄은 '외 N건' ────────────────────────
html = render({'18': ['3329 박대리 연차', '체육회 송년회', '관광협회 출장', '마을회의', '노래교실']})
c18 = cell_of(html, 18)
W.check('5건이면 3줄까지만 보여 준다', c18.count('class="lb') == 3, c18)
W.check('마지막 줄이 남은 건수를 알린다(외 3건)', '외 3건' in c18, c18)
W.check('넘친 일정 글은 칸에 넣지 않는다', '노래교실' not in c18, c18)

# ── 4) 4건 — 앞 2건 + 외 2건 ────────────────────────────────
html = render({'19': ['3329 박대리 연차', '체육회 송년회', '관광협회 출장', '마을회의']})
c19 = cell_of(html, 19)
W.check('4건이면 앞 2건 + 외 2건', c19.count('class="lb') == 3 and '외 2건' in c19 and '관광협회 출장' not in c19, c19)

# ── 5) 공휴일 — 이름과 일정을 함께 보여 준다 ─────────────────
html = render({'25': ['3329 박대리 연차']}, holidays={'2026-12-25': '기독탄신일(성탄절)'})
c25 = cell_of(html, 25)
W.check('공휴일 이름이 첫 줄에 나온다', 'class="lb hd">기독탄신일<' in c25, c25)
W.check('공휴일 날에도 일정이 함께 나온다', '>3329 박대리 연차<' in c25, c25)
W.check('공휴일 칸은 빨간 숫자 클래스를 유지한다', 'hday' in c25, c25)

# ── 6) 일정 없는 날 — 빈 글 상자를 그리지 않는다 ──────────────
html = render({'20': []})
c20 = cell_of(html, 20)
W.check('일정 없는 날은 labs 상자가 없다', 'class="labs"' not in c20, c20)
W.check('일정 없는 날도 숫자는 그대로 있다', 'class="n">20<' in c20, c20)

# ── 7) 흐린 날(달 시작 전 빈 칸)은 그대로 ────────────────────
W.check('빈 칸은 .gd.out 그대로', '<div class="gd out"></div>' in html, '')

# ── 8) 날짜를 누르면 그 날 상자가 열린다(동작 유지) ────────────
html = render({'17': ['3329 박대리 연차']}, sel=17)
W.check('칸은 여전히 누를 수 있다(data-act=calday)', 'data-act="calday" data-d="2026-12-17"' in html, html[:300])
W.check('고른 날 상자에 일정 전문이 나온다', '3329 박대리 연차' in html.split('daybox')[-1], '')

sys.exit(W.report())
