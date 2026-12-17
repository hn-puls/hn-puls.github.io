#!/usr/bin/env python3
"""달력 날짜 칸 글 — 글씨 크기 모드별 1줄 글자 수 제한 · 하루 6건 읽기 · 세부사항 전체 표시.

    python3 tools/test_calendar_cell.py

화면은 renderCal() 이 byId('pCal').innerHTML 로 그린다. 시험 틀(tools/webtest.py)은
document 를 흉내 내므로 그 HTML 을 그대로 읽어 확인한다. CSS 는 index.html 의 <style> 글을 읽어 본다.
"""
import json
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


def media_rule(maxw, sel):
    """@media (max-width:…) 안의 그 선택자 선언부."""
    out = []
    for m in re.finditer(r'@media\s*\(max-width:\s*(\d+)px\)\s*\{', CSS):
        if int(m.group(1)) != maxw:
            continue
        # 중괄호 짝을 세어 블록 끝을 찾는다
        i, depth = m.end(), 1
        while i < len(CSS) and depth:
            if CSS[i] == '{':
                depth += 1
            elif CSS[i] == '}':
                depth -= 1
            i += 1
        body = CSS[m.end():i - 1]
        for mm in re.finditer(r'([^{}]+)\{([^{}]*)\}', body):
            sels = [x.strip() for x in mm.group(1).split(',')]
            if sel in sels:
                out.append(mm.group(2))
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


def make_grid(entries_by_day, year=2026, month=12, days_in=31, rows_per_day=6):
    """시트 달력 탭 모양 — 제목 / 연도·월 / 요일 줄 / 날짜 숫자 줄 + 그 날 칸 6줄 / 다음 주 …
    entries_by_day: {날짜: [글, …]}  (칸에 적히는 그대로, 위에서부터)"""
    grid = []
    grid.append([('%d년 %d월 일정 및 예약 현황표' % (year, month))])
    grid.append(['연도', str(year), '월', str(month)])
    grid.append(['일', '월', '화', '수', '목', '금', '토'])
    d = 1
    # 2026-12-01 은 화요일(0=일)
    first_dow = 2
    while d <= days_in:
        nums = [''] * 7
        col = first_dow if d == 1 else 0
        day_row = [''] * 7
        while col < 7 and d <= days_in:
            day_row[col] = str(d)
            col += 1
            d += 1
        grid.append(day_row)
        for k in range(rows_per_day):            # 하루 칸(기본 6줄)
            line = [''] * 7
            for c in range(7):
                if not day_row[c]:
                    continue
                day = int(day_row[c])
                labs = entries_by_day.get(str(day)) or entries_by_day.get(day) or []
                if k < len(labs):
                    line[c] = labs[k]
            grid.append(line)
        first_dow = 0
    return grid


def grid_to_csv(grid):
    def cell(v):
        s = '' if v is None else str(v)
        if '"' in s or ',' in s or '\n' in s:
            return '"' + s.replace('"', '""') + '"'
        return s
    return '\n'.join(','.join(cell(v) for v in row) for row in grid)


def render(days, holidays=None, sel=None, fs='md'):
    w = W.Web('index.html')
    w.set('M.today="2026-12-17"; S.calY=2026; S.calM=12; S.sel=%s; M.reserves=[]; M.holidays=%s;'
          'M.cals=[{tab:"12월",year:2026,month:12,days:%s,boards:[]}]; WXF.days={}; S.fs="%s";'
          % ('null' if not sel else '"2026-12-%02d"' % sel,
             json.dumps(holidays or {}, ensure_ascii=False),
             json.dumps(days, ensure_ascii=False), fs))
    w.set('renderCal()')
    return w.raw('byId("pCal").innerHTML')


def parse(csv):
    w = W.Web('index.html')
    w.set('var __g = gridFromCsv(%s); var __cal = parseCalendar(__g);' % json.dumps(csv))
    return w.val('__cal')


def cut(text, fs='md'):
    w = W.Web('index.html')
    w.set('S.fs="%s";' % fs)
    return w.raw('calCut(%s, calLabChars())' % json.dumps(text, ensure_ascii=False))


# ── 1) CSS — 한 줄 고정 · 모드별 글자 크기 ─────────────────────
lb = rule('.gd .labs .lb')
labs = rule('.gd .labs')
W.check('.lb 는 한 줄 고정(white-space:nowrap)', 'white-space:nowrap' in lb, lb)
W.check('.lb 는 넘치면 숨긴다(overflow:hidden)', 'overflow:hidden' in lb, lb)
W.check('.lb 는 넘치면 말줄임(text-overflow:ellipsis) — 아주 좁은 폰 안전장치', 'text-overflow:ellipsis' in lb, lb)
W.check('.lb 는 더 이상 두 줄로 꺾지 않는다(keep-all·anywhere 없음)',
        'word-break:keep-all' not in lb and 'overflow-wrap:anywhere' not in lb, lb)
W.check('.labs 는 세로로 쌓는 상자다', 'flex-direction:column' in labs, labs)
W.check('.labs 는 칸 폭 안에 머문다(width:100%·min-width:0)', 'width:100%' in labs and 'min-width:0' in labs, labs)
sm_fs = rule('html[data-fs="sm"] .gd .labs')
md_fs = rule('html[data-fs="md"] .gd .labs')
lg_fs = rule('html[data-fs="lg"] .gd .labs')


def rem(decl):
    m = re.search(r'font-size:\s*([\d.]+)rem', decl)
    return float(m.group(1)) if m else None


W.check('작게 모드 글자 크기가 따로 있다', rem(sm_fs) is not None, sm_fs)
W.check('중간 모드 글자 크기가 따로 있다', rem(md_fs) is not None, md_fs)
W.check('크게 모드 글자 크기가 따로 있다', rem(lg_fs) is not None, lg_fs)
# 한 줄 글자 수(8·6·5)가 360px 폰 칸(안쪽 41.6·40.2·37.4px)에 들어가는 크기인지
# 글자당 폭은 Pretendard 실측 ≈ 글자크기 × 0.91 (한글 + letter-spacing -0.03em)
CAL_ADV = 0.91
for mode, fs_decl, chars, inner in (('sm', sm_fs, 8, 41.64), ('md', md_fs, 6, 40.16), ('lg', lg_fs, 5, 37.44)):
    root_px = {'sm': 14, 'md': 16, 'lg': 19}[mode]
    px = rem(fs_decl) * root_px
    W.check('%s 모드 %d자가 360px 칸 한 줄에 들어간다(글자 %.2fpx · 폭 %.1f ≤ %.1f)' % (
        mode, chars, px, px * CAL_ADV * chars, inner), px * CAL_ADV * chars <= inner, px * CAL_ADV * chars)
W.check('좁은 폰(≤340px)용으로 한 단계 더 줄인다',
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')) is not None, media_rule(340, 'html[data-fs="sm"] .gd .labs'))
W.check('좁은 폰 보정은 8자(작게 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')) * 14 * CAL_ADV * 8 <= 35.64,
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')))
W.check('좁은 폰 보정은 6자(중간 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="md"] .gd .labs')) * 16 * CAL_ADV * 6 <= 34.16,
        rem(media_rule(340, 'html[data-fs="md"] .gd .labs')))
W.check('좁은 폰 보정은 5자(크게 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="lg"] .gd .labs')) * 19 * CAL_ADV * 5 <= 32.44,
        rem(media_rule(340, 'html[data-fs="lg"] .gd .labs')))
gd = rule('.gd')
W.check('.gd 는 위에서부터 쌓는다(justify-content:flex-start)', 'justify-content:flex-start' in gd, gd)
W.check('.gd 에서 아래로 밀어 붙이지 않는다(margin-top:auto 없음)', 'margin-top:auto' not in gd, gd)
W.check('.gd 는 칸 밖으로 넘치지 않는다(min-width:0)', 'min-width:0' in gd, gd)
W.check('7열은 minmax(0,1fr) 로 칸 폭을 넘지 않는다', 'minmax(0,1fr)' in rule('.grid7'), rule('.grid7'))

# ── 2) 글자 수 제한 — 모드별 8 · 6 · 5 ────────────────────────
W.check('소스에 모드별 글자 수표가 있다(8·6·5)',
        re.search(r'CAL_LAB_CHARS\s*=\s*\{\s*sm:\s*8,\s*md:\s*6,\s*lg:\s*5\s*\}', SRC) is not None, '')
long_text = '체육회 송년의 밤 행사'
for fs, n, want in (('sm', 8, '체육회 송년의…'), ('md', 6, '체육회 송…'), ('lg', 5, '체육회…')):
    got = cut(long_text, fs)
    W.check('%s 모드 — 최대 %d자로 자른다(%s)' % (fs, n, got), got == want and len(got) <= n, got)
short_text = '송년회'          # 3자 — 자를 필요 없음
W.check('짧은 글은 그대로 둔다(말줄임 없음)', cut(short_text, 'md') == short_text, cut(short_text, 'md'))
W.check('딱 맞는 길이도 그대로 둔다(6자)', cut('체육회송년회', 'md') == '체육회송년회', cut('체육회송년회', 'md'))
W.check('이모지도 한 글자로 센다', len(cut('🎄🎄🎄🎄🎄🎄🎄', 'md')) == 6, cut('🎄🎄🎄🎄🎄🎄🎄', 'md'))
W.check('앞뒤 공백·줄바꿈은 정리한다', cut('  송년회\n  ', 'md') == '송년회', cut('  송년회\n  ', 'md'))
W.check('자를 때 낱말 사이 공백이 … 앞에 남지 않는다', cut('관광협회 출장', 'md') == '관광협회…', cut('관광협회 출장', 'md'))

# ── 3) 칸 — 최대 3건 + 외 N건, 모드별로 잘린 글 ───────────────
days3 = {'17': ['3329 박대리 연차', '체육회 송년의 밤', '관광협회 출장']}
for fs, n in (('sm', 8), ('md', 6), ('lg', 5)):
    html = render({'17': days3['17']}, fs=fs)
    c17 = cell_of(html, 17)
    texts = re.findall(r'class="lb[^"]*">([^<]*)<', c17)
    W.check('%s 모드 — 칸에 3줄' % fs, len(texts) == 3, texts)
    W.check('%s 모드 — 모든 줄이 %d자 이하' % (fs, n), all(len(t) <= n for t in texts), texts)
    W.check('%s 모드 — 숫자 → 점 → 글 순서' % fs,
            c17.find('class="n"') < c17.find('class="marks"') < c17.find('class="labs"'), c17)

html = render({'18': ['연차', '행사', '출장', '마을회의', '노래교실', '월례회']})
c18 = cell_of(html, 18)
W.check('6건이면 3건 + 외 3건', c18.count('class="lb') == 4 and '외 3건' in c18, c18)
W.check('칸에 넣은 3건은 앞에서부터', c18.find('연차') < c18.find('행사') < c18.find('출장'), c18)
W.check('넘친 일정 글은 칸에 넣지 않는다', '노래교실' not in c18 and '월례회' not in c18, c18)
html = render({'19': ['연차', '행사', '출장', '마을회의']})
c19 = cell_of(html, 19)
W.check('4건이면 3건 + 외 1건', c19.count('class="lb') == 4 and '외 1건' in c19, c19)
W.check('연차 줄 색(lv)이 유지된다', 'class="lb lv"' in cell_of(render({'17': ['3329 박대리 연차']}), 17), '')
W.check('출장 줄 색(bs)이 유지된다', 'class="lb bs"' in cell_of(render({'17': ['관광협회 출장']}), 17), '')

# ── 4) 공휴일 — 이름도 글자 수 제한을 받고 첫 줄에 온다 ──────────
html = render({'25': ['체육회 송년의 밤']}, holidays={'2026-12-25': '기독탄신일(성탄절)'}, fs='lg')
c25 = cell_of(html, 25)
W.check('공휴일 이름이 첫 줄', 'class="lb hol"' in c25 and c25.find('lb hol') < c25.find('lb ev'), c25)
W.check('공휴일 줄은 헤더(.hd) 클래스를 쓰지 않는다 — 앱 헤더 서식(회색 상자·아래 선)이 따라오지 않게',
        'lb hd' not in c25 and '.gd .labs .lb.hd{' not in CSS and '.gd .labs .lb.hol{' in CSS, '')
W.check('공휴일 이름도 5자로 자른다(크게 모드)', '>기독탄신일<' in c25, c25)
html = render({'25': []}, holidays={'2026-12-25': '현충일 기념식 및 추모'}, fs='lg')
W.check('긴 공휴일 이름도 5자 이하로 줄인다', '>현충일…<' in html, html[html.find('class="lb hol"') - 40:])
W.check('공휴일 칸은 빨간 숫자 클래스를 유지한다', 'hday' in c25, c25)

# ── 5) 하루 6건 — 시트 그리드에서 6건을 모두 읽는다 ──────────────
six = ['체육회 송년의 밤', '관광협회 출장', '마을회의', '노래교실', '월례회', '건강검진']
grid = make_grid({'17': six})
cal = parse(grid_to_csv(grid))
got = cal['days'].get('17') or []
W.check('시트에서 하루 6건을 모두 읽는다(몇 건도 빠지지 않음)', got == six, got)
W.check('달력 연·월을 제목에서 읽는다', cal['year'] == 2026 and cal['month'] == 12, cal.get('year'))
W.check('다른 날은 그대로 비어 있다', not (cal['days'].get('16') or []) and not (cal['days'].get('18') or []), cal['days'].get('16'))

# 8건이어도 빠짐없이
eight = six + ['행사 준비', '차량 점검']
cal8 = parse(grid_to_csv(make_grid({'17': eight}, rows_per_day=8)))
W.check('8건도 모두 읽는다(개수 제한 없음)', (cal8['days'].get('17') or []) == eight, cal8['days'].get('17'))

# ── 6) 날짜를 고르면 세부사항에 6건 전부 ────────────────────────
html = render({'17': six}, sel=17)
box = html.split('class="daybox"')[-1]
W.check('세부사항 머리에 건수가 나온다(일정 · 연차 6)', '일정 · 연차 6' in box, box[:200])
W.check('세부사항에 6건이 전부 나온다(8건 제한 없음)', all(t in box for t in six), box[:600])
W.check('세부사항은 자르지 않고 전문을 쓴다', '체육회 송년의 밤' in box and '…' not in box, box[:400])
W.check('칸은 여전히 3건 + 외 3건', '외 3건' in cell_of(html, 17), cell_of(html, 17))

# 9건도 전부
nine = six + ['행사 준비', '차량 점검', '추가 일정']
html = render({'17': nine}, sel=17)
box = html.split('class="daybox"')[-1]
W.check('세부사항은 9건도 전부 나온다', all(t in box for t in nine) and '일정 · 연차 9' in box, box[:300])

# ── 7) 일정 없는 날 · 빈 칸 그대로 ────────────────────────────
html = render({'20': []})
c20 = cell_of(html, 20)
W.check('일정 없는 날은 labs 상자가 없다', 'class="labs"' not in c20, c20)
W.check('일정 없는 날도 숫자는 그대로', 'class="n">20<' in c20, c20)
W.check('빈 칸은 .gd.out 그대로', '<div class="gd out"></div>' in html, '')

# ── 8) 글씨 모드를 바꾸면 달력을 바로 다시 그린다 ─────────────
W.check('글씨 모드 단추가 달력을 다시 그린다', "act === 'fs'" in SRC and 'try { renderCal(); } catch (e) {}' in SRC, '')

# ── 9) 칸이 다 찼을 때(6건) 알림 문구 ──────────────────────
W.check('칸이 다 차면 서버 영어 오류를 쉬운 말로 바꾼다',
        "/cell full/i.test(errTxt)" in SRC and '그 날 칸이 모두 찼어요' in SRC, '')

# ── 10) 날짜를 누르면 그 날 상자가 열린다(동작 유지) ────────────
html = render({'17': ['3329 박대리 연차']}, sel=17)
W.check('칸은 여전히 누를 수 있다(data-act=calday)', 'data-act="calday" data-d="2026-12-17"' in html, html[:300])

sys.exit(W.report())
