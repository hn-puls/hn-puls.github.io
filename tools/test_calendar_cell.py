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


def cell_of(html, day, ym='2026-12'):
    """그 날짜 칸(div.gd ... data-d="2026-12-XX") 하나의 HTML 을 잘라 온다."""
    key = 'data-d="%s-%02d"' % (ym, day)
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


def render(days, holidays=None, sel=None, fs='md', reserves=None, year=2026, month=12, wxf=None, temps=None):
    w = W.Web('index.html')
    w.set('M.today="2026-12-17"; S.calY=%d; S.calM=%d; S.sel=%s; M.reserves=%s; M.holidays=%s;'
          'M.cals=[{tab:"%d월",year:%d,month:%d,days:%s,boards:[]}]; WXF.days=%s; WXF.temps=%s; S.fs="%s";'
          % (year, month, ('null' if not sel else '"%d-%02d-%02d"' % (year, month, sel)),
             json.dumps(reserves or [], ensure_ascii=False),
             json.dumps(holidays or {}, ensure_ascii=False),
             month, year, month, json.dumps(days, ensure_ascii=False),
             json.dumps(wxf or {}, ensure_ascii=False),
             json.dumps(temps or {}, ensure_ascii=False), fs))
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
W.check('.lb 는 CSS 말줄임(ellipsis)을 쓰지 않는다 — 글자 수로 이미 잘랐으므로 clip', 'text-overflow:ellipsis' not in lb and 'text-overflow:clip' in lb, lb)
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
# 한 줄 글자 수(8·7·5)가 360px 폰 칸(안쪽 41.6·40.2·37.4px)에 들어가는 크기인지
# 글자당 폭은 Pretendard 실측 ≈ 글자크기 × 0.91 (한글 + letter-spacing -0.03em)
CAL_ADV = 0.91
for mode, fs_decl, chars, inner in (('sm', sm_fs, 8, 42.0), ('md', md_fs, 7, 41.0), ('lg', lg_fs, 7, 39.0)):
    root_px = {'sm': 14, 'md': 16, 'lg': 19}[mode]
    px = rem(fs_decl) * root_px
    W.check('%s 모드 %d자가 360px 칸 한 줄에 들어간다(글자 %.2fpx · 폭 %.1f ≤ %.1f)' % (
        mode, chars, px, px * CAL_ADV * chars, inner), px * CAL_ADV * chars <= inner, px * CAL_ADV * chars)
W.check('좁은 폰(≤340px)용으로 한 단계 더 줄인다',
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')) is not None, media_rule(340, 'html[data-fs="sm"] .gd .labs'))
W.check('좁은 폰 보정은 8자(작게 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')) * 14 * CAL_ADV * 8 <= 39.0,
        rem(media_rule(340, 'html[data-fs="sm"] .gd .labs')))
W.check('좁은 폰 보정은 7자(중간 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="md"] .gd .labs')) * 16 * CAL_ADV * 7 <= 38.0,
        rem(media_rule(340, 'html[data-fs="md"] .gd .labs')))
W.check('좁은 폰 보정은 7자(크게 모드)까지 들어간다',
        rem(media_rule(340, 'html[data-fs="lg"] .gd .labs')) * 19 * CAL_ADV * 7 <= 36.0,
        rem(media_rule(340, 'html[data-fs="lg"] .gd .labs')))
W.check('큰글씨(lg) 라벨 글씨는 중간(md)과 같은 px 수준 — 7자가 칸에 들어가는 크기(.31rem=5.89px vs md .39rem=6.24px)',
        abs(rem(lg_fs) * 19 - 5.89) <= 0.01 and rem(lg_fs) * 19 <= 6.24, [rem(lg_fs), rem(md_fs)])
gd = rule('.gd')
W.check('.gd 는 위에서부터 쌓는다(justify-content:flex-start)', 'justify-content:flex-start' in gd, gd)
W.check('.gd 에서 아래로 밀어 붙이지 않는다(margin-top:auto 없음)', 'margin-top:auto' not in gd, gd)
W.check('.gd 는 칸 밖으로 넘치지 않는다(min-width:0)', 'min-width:0' in gd, gd)
W.check('7열은 minmax(0,1fr) 로 칸 폭을 넘지 않는다', 'minmax(0,1fr)' in rule('.grid7'), rule('.grid7'))

# ── 2) 글자 수 제한 — 모드별 8 · 7 · 7, 말줄임표 없음 ───────────
W.check('소스에 모드별 글자 수표가 있다(8·7·7 — 큰글씨도 7자)',
        re.search(r'CAL_LAB_CHARS\s*=\s*\{\s*sm:\s*8,\s*md:\s*7,\s*lg:\s*7\s*\}', SRC) is not None, '')
long_text = '체육회송년의밤행사'
for fs, n, want in (('sm', 8, '체육회송년의밤행'), ('md', 7, '체육회송년의밤'), ('lg', 7, '체육회송년의밤')):
    got = cut(long_text, fs)
    W.check('%s 모드 — 최대 %d자로 말줄임표 없이 자른다(%s)' % (fs, n, got), got == want and len(got) <= n and '…' not in got, got)
short_text = '송년회'          # 3자 — 자를 필요 없음
W.check('짧은 글은 그대로 둔다(말줄임 없음)', cut(short_text, 'md') == short_text, cut(short_text, 'md'))
W.check('딱 맞는 길이도 그대로 둔다(7자)', cut('체육회송년의밤', 'md') == '체육회송년의밤', cut('체육회송년의밤', 'md'))
W.check('이모지도 한 글자로 센다', len(cut('🎄🎄🎄🎄🎄🎄🎄🎄', 'md')) == 7, cut('🎄🎄🎄🎄🎄🎄🎄🎄', 'md'))
W.check('앞뒤 공백·줄바꿈은 정리한다', cut('  송년회\n  ', 'md') == '송년회', cut('  송년회\n  ', 'md'))
W.check('자를 때 끝에 남는 공백은 뺀다(말줄임표 없음)', cut('해남군청 앞 청소', 'md') == '해남군청 앞', cut('해남군청 앞 청소', 'md'))
W.check('칸 글 어디에도 말줄임표(…)를 붙이지 않는다',
        all('…' not in cut(t, f) for t in (long_text, '광주전대병원환자', '체육회 송년의 밤 행사') for f in ('sm', 'md', 'lg')), '')

# ── 3) 칸 — 최대 3건 + 외 N건, 모드별로 잘린 글 ───────────────
days3 = {'17': ['3329 박대리 연차', '체육회 송년의 밤', '관광협회 출장']}
for fs, n in (('sm', 8), ('md', 7), ('lg', 7)):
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
W.check('공휴일 이름도 7자 제한을 받는다(크게 모드 — holShort 뒤 5자 그대로 기독탄신일)', '>기독탄신일<' in c25 and len('기독탄신일') <= 7, c25)
html = render({'25': []}, holidays={'2026-12-25': '현충일 기념식 및 추모'}, fs='lg')
W.check('긴 공휴일 이름도 7자 이하로 자른다(말줄임표 없음)', '>현충일 기념식<' in html and '>현충일…<' not in html, html[html.find('class="lb hol"') - 40:])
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

# ── 11) 예약현황 장거리 예약 — 달력 칸 글씨 라벨 ─────────────────
def resv(iso, name, time='09:00', kind='장거리', **kw):
    d = {'n': 1, 'date': iso, 'name': name, 'kind': kind, 'time': time,
         'from': '해남', 'to': '광주전대병원', 'veh': '미정', 'memo': '', 'status': '예약'}
    d.update(kw)
    return d


def lb_texts(cell):
    return re.findall(r'class="lb[^"]*">([^<]*)<', cell)


rv_css = rule('.gd .labs .lb.rv')
W.check('장거리 예약 라벨 색 규칙(.lb.rv — 주황 계열)', '#B54708' in rv_css, rv_css)
W.check('다크 테마 .lb.rv 색이 따로 있다',
        re.search(r'html\[data-theme="dark"\] \.gd \.labs \.lb\.rv\{color:#FFC46B\}', CSS) is not None, '')

# 2027년 1월 — 장거리 예약만 있는 날(4·6·14·18·19·20일)에 이름이 글씨로 보인다
jan_res = [
    resv('2027-01-04', '김계선', '10:00'),
    resv('2027-01-06', '박현자', '09:30'),
    resv('2027-01-14', '양기호', '11:00'),
    resv('2027-01-18', '정석기', '12:30'),
    resv('2027-01-19', '임상옥', '13:00'),
    resv('2027-01-20', '김석', '09:00'),
]
html = render({}, reserves=jan_res, year=2027, month=1)
for dd, nm in ((4, '김계선'), (6, '박현자'), (14, '양기호'), (18, '정석기'), (19, '임상옥'), (20, '김석')):
    cell = cell_of(html, dd, '2027-01')
    W.check('2027-01-%02d 칸에 장거리 예약 이름 라벨(%s)' % (dd, nm), 'class="lb rv">' + nm + '<' in cell, cell)
    W.check('2027-01-%02d 칸에 주황 점(rv)도 그대로' % dd, '<i class="rv"></i>' in cell, cell)
    W.check('2027-01-%02d 칸 숫자 → 점 → 글 순서' % dd,
            cell.find('class="n"') < cell.find('class="marks"') < cell.find('class="labs"'), cell)

# 연차 + 장거리 — 한 칸에 함께, 장거리 예약은 시간순(양기호 8:30 → 홍영묘 9:10)
jan_res11 = [resv('2027-01-11', '홍영묘', '9:10'), resv('2027-01-11', '양기호', '8:30')]
html = render({'11': ['박대리 연차']}, reserves=jan_res11, year=2027, month=1)
c11 = cell_of(html, 11, '2027-01')
W.check('11일 — 연차 이름과 장거리 예약 이름이 함께 3줄', lb_texts(c11) == ['박대리 연차', '양기호', '홍영묘'], lb_texts(c11))
W.check('11일 — 연차 줄은 lv 색, 장거리 줄은 rv 색',
        'class="lb lv">박대리 연차<' in c11 and 'class="lb rv">양기호<' in c11 and 'class="lb rv">홍영묘<' in c11, c11)
W.check('11일 — 초록 점(lv)과 주황 점(rv)이 모두 유지된다',
        '<i class="lv"></i>' in c11 and '<i class="rv"></i>' in c11, c11)

# 관내 예약은 달력 칸 글씨도 주황 점도 달지 않는다(장거리 예약만)
html = render({'6': []}, reserves=[resv('2027-01-06', '은광학교', '08:00', kind='관내')], year=2027, month=1)
c6 = cell_of(html, 6, '2027-01')
W.check('관내 예약만 있는 날은 글씨 라벨이 없다', 'class="labs"' not in c6, c6)
W.check('관내 예약만 있는 날은 주황 점도 없다', '<i class="rv"></i>' not in c6, c6)

# 일정·연차 + 장거리 합쳐 3줄 초과 — 앞 3줄 + '외 N건'
html = render({'11': ['연차', '행사']}, reserves=jan_res11, year=2027, month=1)
c11 = cell_of(html, 11, '2027-01')
W.check('일정 2 + 장거리 2 = 4건이면 3줄 + 외 1건',
        lb_texts(c11) == ['연차', '행사', '양기호', '외 1건'] and c11.count('class="lb') == 4, lb_texts(c11))
W.check('넘친 장거리(홍영묘)는 칸에 넣지 않는다', '홍영묘' not in c11, c11)
html = render({'11': ['연차', '행사', '출장']}, reserves=jan_res11 + [resv('2027-01-11', '김석', '14:00')], year=2027, month=1)
c11 = cell_of(html, 11, '2027-01')
W.check('일정 3 + 장거리 3 = 6건이면 3줄 + 외 3건',
        lb_texts(c11) == ['연차', '행사', '출장', '외 3건'], lb_texts(c11))

# 글씨 크기 모드별 1줄 글자 수 제한(작게 8 · 중간 7 · 크게 7)이 장거리 예약에도 적용된다
long_name = '광주전대병원환자'
for fs, n, want in (('sm', 8, '광주전대병원환자'), ('md', 7, '광주전대병원환'), ('lg', 7, '광주전대병원환')):
    html = render({'20': []}, reserves=[resv('2027-01-20', long_name)], fs=fs, year=2027, month=1)
    c20 = cell_of(html, 20, '2027-01')
    t = lb_texts(c20)
    W.check('%s 모드 — 장거리 이름이 %d자 이하(%s)' % (fs, n, want),
            t == [want] and len(t[0]) <= n, t)
    W.check('%s 모드 — 잘려도 rv 색 클래스 유지' % fs, 'class="lb rv">' + want + '<' in c20, c20)

# 날짜를 누르면 아래 상자에는 장거리 예약 전문이 그대로(칸 라벨과 별개)
html = render({'20': []}, reserves=[resv('2027-01-20', '김석', '09:00', **{'from': '해남평동', 'to': '광주전대병원'})],
              sel=20, year=2027, month=1)
box = html.split('class="daybox"')[-1]
W.check('20일 상자에 장거리 예약 전문(시간·이름·구간)',
        '장거리 예약 1' in box and '09:00 김석' in box and '해남평동 → 광주전대병원' in box, box[:300])
W.check('20일 칸에는 이름 라벨, 상자에는 전문', 'class="lb rv">김석<' in cell_of(html, 20, '2027-01'), cell_of(html, 20, '2027-01'))
W.check('장거리 예약 줄은 일정·연차 목록에 섞이지 않는다', '일정 · 연차 1' not in box and '적힌 일정·연차가 없습니다.' in box, box[:200])

# 이름이 빈 줄은 라벨을 만들지 않는다
html = render({'20': []}, reserves=[resv('2027-01-20', '  ', '09:00')], year=2027, month=1)
W.check('이름 없는 장거리 줄은 빈 라벨을 만들지 않는다', 'class="labs"' not in cell_of(html, 20, '2027-01'), cell_of(html, 20, '2027-01'))

# ── 12) 달력 칸 표시 순서 — ① 연차(lv) → ② 회사일정 → ③ 장거리 예약(rv) ──
# 시트에 회사일정이 연차보다 먼저 적혀 있어도 연차가 맨 위, 장거리 예약은 맨 아래
html = render({'18': ['체육회 송년의 밤', '박대리 연차']}, reserves=[resv('2026-12-18', '김석', '09:00')])
c18p = cell_of(html, 18)
t18p = lb_texts(c18p)
W.check('시트에 회사일정이 먼저여도 연차 → 회사일정 → 장거리 예약 순서',
        t18p == ['박대리 연차', '체육회 송년의', '김석'], t18p)
W.check('순서대로 색 클래스도 lv → ev → rv',
        c18p.find('class="lb lv">박대리 연차<') >= 0 and
        c18p.find('class="lb lv">') < c18p.find('class="lb ev">') < c18p.find('class="lb rv">'), c18p)

# 일반 회사일정·출장·행사 같은 묶음 안에서는 시트에 적힌 차례대로
html = render({'18': ['노래교실', '관광협회 출장', '행사 준비', '박대리 연차']}, reserves=[resv('2026-12-18', '양기호', '08:30')])
c18q = cell_of(html, 18)
W.check('연차 → 회사일정(시트 차례) → 장거리, 3줄 넘으면 우선순위대로 앞 3줄 + 외 N건',
        lb_texts(c18q) == ['박대리 연차', '노래교실', '관광협회 출장', '외 2건'], lb_texts(c18q))
W.check('3줄 제한에 밀린 장거리 예약은 칸에 넣지 않는다', '양기호' not in c18q and '행사 준비' not in c18q, c18q)
W.check('순서를 바꿔도 점 표시는 그대로(연차 점 lv · 장거리 점 rv)',
        '<i class="lv"></i>' in c18q and '<i class="rv"></i>' in c18q, c18q)

# 연차·회사일정·장거리 예약이 모두 있고 자리가 있으면 그대로 세 줄
html = render({'18': ['노래교실', '박대리 연차']}, reserves=[resv('2026-12-18', '김석', '09:00')])
W.check('세 종류가 다 있으면 연차 → 일반 일정 → 장거리 순',
        lb_texts(cell_of(html, 18)) == ['박대리 연차', '노래교실', '김석'], lb_texts(cell_of(html, 18)))

# 공휴일 이름은 그대로 첫 줄 — 그 뒤에도 연차가 회사일정보다 먼저, 장거리는 맨 뒤
html = render({'25': ['체육회 송년의 밤', '박대리 연차']}, holidays={'2026-12-25': '크리스마스'},
              reserves=[resv('2026-12-25', '김석', '09:00')])
c25p = cell_of(html, 25)
W.check('공휴일 첫 줄 유지 + 그 뒤 연차 → 회사일정 → 장거리 순서',
        lb_texts(c25p) == ['크리스마스', '박대리 연차', '체육회 송년의', '김석'], lb_texts(c25p))

# 글씨 크기 모드(작게·중간·크게)에서도 우선순위 유지, 각 줄은 모드별 글자 수 이하
for fs, n, sched_want in (('sm', 8, '체육회송년의밤행'), ('md', 7, '체육회송년의밤'), ('lg', 7, '체육회송년의밤')):
    html = render({'18': ['체육회송년의밤행사', '박대리 연차']}, fs=fs,
                  reserves=[resv('2026-12-18', '김석', '09:00')])
    tt = lb_texts(cell_of(html, 18))
    W.check('%s 모드 — 연차 → 회사일정 → 장거리 순서 유지 · %d자 이하' % (fs, n),
            tt == ['박대리 연차', sched_want, '김석'] and all(len(x) <= n for x in tt), tt)

# 2027년 1월 11일 — 시트에 행사가 연차보다 먼저 적혀 있어도 연차 → 행사 → 장거리(시간순)
html = render({'11': ['행사', '박대리 연차']}, reserves=jan_res11, year=2027, month=1)
c11p = cell_of(html, 11, '2027-01')
W.check('11일 — 연차 → 행사 → 장거리 시간순(양기호 → 홍영묘)',
        lb_texts(c11p) == ['박대리 연차', '행사', '양기호', '외 1건'], lb_texts(c11p))

# ── 13) 달력 탭 상단 제목·설정 줄 감춤 + 칸 높이 축소(v94) ──────
W.check('첫 헤더 줄(.hdrow)에 id=hRow1 이 있다', '<div class="hdrow" id="hRow1">' in SRC, '')
W.check('달력 탭에서는 제목·설정 줄을 통째로 감춘다(show(row1, S.tab !== \'cal\'))',
        "var row1 = byId('hRow1');" in SRC and "if (row1) show(row1, S.tab !== 'cal');" in SRC, '')
cal_branch = SRC[SRC.find("if (S.tab === 'cal') {", SRC.find('function renderHeader')):]
cal_branch = cal_branch[:cal_branch.find('return;')]
W.check('달력 탭 제목 글자(\'달력\')를 헤더에 넣지 않는다', "el.textContent = '달력'" not in cal_branch and "el.textContent = ''" in cal_branch, cal_branch[:300])
W.check('설정 단추(bSet)는 DOM 에 그대로 — 달력에서는 헤더 줄과 함께 숨어진다', 'id="bSet"' in SRC, '')
W.check('모든 주 행 높이를 grid-auto-rows:3.3rem 로 고정(5주·6주·모든 달 같은 간격)',
        'grid-auto-rows:3.3rem' in rule('.grid7') and 'grid-template-rows:auto' in rule('.grid7'), rule('.grid7'))
W.check('.gd 칸은 min-height:0 — 행 높이를 그대로 채운다(내용 줄 수로 주가 벌어지지 않음)',
        'min-height:0' in rule('.gd'), rule('.gd'))
W.check('날짜 숫자 배지 높이 1.2rem(칸 축소·동그라미 간격 확보에 맞춤)', 'height:1.2rem' in rule('.gd .n'), rule('.gd .n'))
# 색깔 동그라미(.marks) 아래 라벨 간격 확대(2026-12-18 지시) — 3.3rem 칸을 지키려고 다른 여백에서 덜어냈다
W.check('색깔 동그라미 아래 라벨 간격을 넓혔다(.gd .labs margin-top:.14rem)',
        'margin-top:.14rem' in rule('.gd .labs'), rule('.gd .labs'))
W.check('칸 자체 gap 은 0 · 위아래 여백을 줄여 간격 확보분을 마련',
        'gap:0' in rule('.gd') and 'padding:.03rem .12rem .01rem' in rule('.gd'), rule('.gd'))
W.check('라벨 줄높이·줄내 간격을 조금 줄여 4줄(3건+외 N건)도 3.3rem 안에 들어간다',
        'line-height:1;' in rule('.gd .labs') and 'gap:.01rem' in rule('.gd .labs'), rule('.gd .labs'))
W.check('행 높이는 그대로 3.3rem 유지', 'grid-auto-rows:3.3rem' in rule('.grid7'), rule('.grid7'))
W.check('하단 상세 카드(.daybox) 여백도 줄였다', 'margin:.4rem 0 0' in rule('.daybox'), rule('.daybox'))
W.check('추가/고치기 버튼(.daybox .btn)을 슬림하게(높이 2.38rem)',
        'height:2.38rem' in rule('.daybox .btn'), rule('.daybox .btn'))

# 상세 카드 — '일정 · 연차 N' / '장거리 예약 N' 소제목 줄을 날짜 헤더 한 줄로 합쳤다(2026-12-18 지시)
html = render({'17': six}, sel=17, reserves=[resv('2026-12-17', '김석', '09:00')])
box = html.split('class="daybox"')[-1]
W.check('상세 카드에 소제목 줄(.sect)을 따로 두지 않는다', 'class="sect"' not in box, box[:500])
W.check('날짜 헤더 한 줄에 건수 요약(일정 · 연차 6 · 장거리 예약 1)',
        '<span class="dsum">일정 · 연차 6 · 장거리 예약 1</span>' in box, box[:500])
W.check('요약은 날짜(.dtl) 오른쪽에 함께 온다', box.find('class="dtl"') < box.find('class="dsum"') < box.find('class="notes"'), box[:500])
W.check('소제목 없이 항목 줄이 바로 이어진다(6건 + 장거리 1건)',
        box.count('<li>') == 7 and all(t in box for t in six) and '김석' in box, box.count('<li>'))
# 장거리 예약만 있는 날 — 요약에도 장거리만, 일정·연차 없음 안내는 그대로
html = render({'20': []}, reserves=[resv('2027-01-20', '김석', '09:00')], sel=20, year=2027, month=1)
box20 = html.split('class="daybox"')[-1]
W.check('장거리만 있는 날 요약은 장거리 예약 1만 표시',
        '<span class="dsum">장거리 예약 1</span>' in box20 and '일정 · 연차' not in box20.split('class="dsum"')[1].split('</span>')[0], box20[:400])
W.check('일정 없는 안내(.dx)와 장거리 목록은 그대로', '적힌 일정·연차가 없습니다.' in box20 and '장거리 예약 1' in box20, box20[:400])
# CSS — 헤더 한 줄 정렬·컴팩트 목록
W.check('.daybox .dt 는 왼쪽 글 영역(.dtlw)과 오른쪽 날씨 블록(.dwx)을 좌우로 놓는 flex',
        'display:flex' in rule('.daybox .dt') and 'justify-content:space-between' in rule('.daybox .dt'), rule('.daybox .dt'))
W.check('.daybox .dtlw 는 날짜와 요약을 왼쪽에서 나란히, 부족하면 줄바꿈',
        'display:flex' in rule('.daybox .dtlw') and 'flex-wrap:wrap' in rule('.daybox .dtlw'), rule('.daybox .dtlw'))
W.check('.daybox .dsum 요약 글씨 규칙이 있다', 'font-size:.72rem' in rule('.daybox .dsum'), rule('.daybox .dsum'))
W.check('상세 목록은 들여쓰기·점 없이 촘촘히(line-height 1.4 이하)',
        'list-style:none' in rule('.daybox ul.notes') and 'line-height:1.4' in rule('.daybox ul.notes'), rule('.daybox ul.notes'))

# 상세 카드 오른쪽 위 — 선택한 날의 날씨 이모티콘을 크게 + 옆에 그날 기온(2026-12-18 지시)
html = render({'23': ['김재성연차']}, sel=23, reserves=[resv('2026-12-23', '강현수', '09:00')],
              wxf={'2026-12-23': 'rain'}, temps={'2026-12-23': {'lo': 3.4, 'hi': 8.2}})
box = html.split('class="daybox"')[-1]
W.check('예보 있는 날은 상세 카드에 큰 날씨 이모티콘(🌧️) + 기온(3°/8°)을 넣는다',
        'class="daybox has-wx"' in html and '<span class="dwx" aria-label="날씨">' in box
        and '<span class="dwxi">🌧️</span>' in box and '<span class="dwt">3°/8°</span>' in box, box[:400])
W.check('날짜·요약은 왼쪽(.dtlw), 날씨+기온은 오른쪽(.dwx) 독립 블록',
        box.find('class="dtlw"') < box.find('class="dsum"') < box.find('class="dwx"')
        and box.find('class="dwx"') < box.find('class="dwxi"') < box.find('class="dwt"'), box[:500])
html2 = render({'23': ['김재성연차']}, sel=23, wxf={}, temps={})
box2 = html2.split('class="daybox"')[-1]
W.check('예보 없는 날은 날씨 블록 자체가 없다(has-wx 없음)',
        'dwx' not in box2 and 'has-wx' not in box2, box2[:200])
# 기온 글 — 반올림 · 한쪽만 있을 때 · 없을 때
w = W.Web('index.html')
w.set('WXF.temps={"a":{lo:3.4,hi:8.2},"b":{lo:3.4,hi:null},"c":{lo:null,hi:8.2},"d":{lo:null,hi:null}};')
W.check('wxfTemp — 최저/최고 반올림(3°/8°)', w.raw('wxfTemp("a")') == '3°/8°', w.raw('wxfTemp("a")'))
W.check('wxfTemp — 최저만 있으면 최저만(3°)', w.raw('wxfTemp("b")') == '3°', w.raw('wxfTemp("b")'))
W.check('wxfTemp — 최고만 있으면 최고만(8°)', w.raw('wxfTemp("c")') == '8°', w.raw('wxfTemp("c")'))
W.check('wxfTemp — 값 없는 날·없는 날짜는 빈 문자열', w.raw('wxfTemp("d")') == '' and w.raw('wxfTemp("zz")') == '', '')
wx_css = rule('.daybox .dwxi')
W.check('.dwxi 는 큰 글씨(1.8rem 이상)', 'font-size:1.9rem' in wx_css, wx_css)
W.check('.dwx 는 오른쪽 고정 블록(flex:0 0 auto · margin-left:auto · nowrap)',
        'flex:0 0 auto' in rule('.daybox .dwx') and 'margin-left:auto' in rule('.daybox .dwx')
        and 'white-space:nowrap' in rule('.daybox .dwx'), rule('.daybox .dwx'))
W.check('.dtlw 왼쪽 영역은 남는 폭을 쓰고 줄어들 수 있다(flex:1 1 auto · min-width:0)',
        'flex:1 1 auto' in rule('.daybox .dtlw') and 'min-width:0' in rule('.daybox .dtlw'), rule('.daybox .dtlw'))
W.check('.dwt 기온 글씨 규칙(tabular-nums)', 'font-variant-numeric:tabular-nums' in rule('.daybox .dwt'), rule('.daybox .dwt'))
W.check('예보 URL 에 일별 최저·최고 기온을 함께 요청한다',
        'daily=weather_code,temperature_2m_min,temperature_2m_max' in SRC, '')
W.check('예보 캐시 v3(기온 포함) · 응답에서 temperature_2m_min/max 를 읽어 WXF.temps 에 저장',
        "var LS_WXF = 'ds.wxf.v3'" in SRC and 'd.temperature_2m_min' in SRC and 'd.temperature_2m_max' in SRC
        and 'WXF.temps = temps' in SRC and 'temps: temps' in SRC, '')
m_media = re.search(r'@media\s*\(max-width:\s*360px\)\s*\{[^}]*\.gd \.wxi\{[^}]*width:\.52rem', CSS)
W.check('좁은 폰(≤360px) 날씨 아이콘을 줄여 날짜 배지와 겹치지 않는다', m_media is not None, '')
W.check('그 축소 규칙이 기본 .gd .wxi 규칙 뒤에 있어 실제로 적용된다',
        m_media is not None and m_media.start() > CSS.find('.gd .wxi{'),
        [m_media.start() if m_media else -1, CSS.find('.gd .wxi{')])

# 상단 상태바 오른쪽 날씨 배지 — '해남' 글자를 빼고 이모지·기온만 크게(2026-12-18 지시)
wh = W.Web('index.html')
r = wh.val("""(function(){
  var attrs = {};
  var el = __el('hWx');
  el.setAttribute = function(k, v){ attrs[k] = String(v); };
  el.removeAttribute = function(k){ delete attrs[k]; };
  WX.t = 6; WX.code = 1;
  wxRender();
  var a = { html: el.innerHTML, hidden: el.hidden };
  for (var k in attrs) a[k] = attrs[k];
  return a;
})()""")
W.check('헤더 날씨는 지명(해남) 없이 이모지와 기온만 표시(🌤️ 6°)',
        r['html'] == '<span class="wxe">🌤️</span><span class="wxt">6°</span>' and '해남' not in r['html'], r)
W.check('헤더 날씨 배지가 숨겨지지 않는다(hidden=false)', r['hidden'] is False, r)
W.check('지명은 title·aria-label 로만 남긴다(해남 날씨 🌤️ 6°)',
        r.get('title') == '해남 날씨 🌤️ 6°' and r.get('aria-label') == '해남 날씨 🌤️ 6°', r)
r0 = wh.val("""(function(){
  var attrs = {};
  var el = __el('hWx');
  el.setAttribute = function(k, v){ attrs[k] = String(v); };
  el.removeAttribute = function(k){ delete attrs[k]; };
  WX.t = null; WX.code = null;
  wxRender();
  return { html: el.innerHTML, hidden: el.hidden, aria: attrs['aria-label'] || '', title: attrs['title'] || '' };
})()""")
W.check('날씨 값이 없으면 배지를 비우고 숨긴다(aria-label 도 지운다)',
        r0['html'] == '' and r0['hidden'] is True and r0['aria'] == '', r0)
W.check('헤더 날씨 이모지 글씨 1.3rem(기존 .74rem 의 약 1.75배)', 'font-size:1.3rem' in rule('.wx .wxe'), rule('.wx .wxe'))
W.check('헤더 날씨 기온 글씨 1.1rem 굵게(800)',
        'font-size:1.1rem' in rule('.wx .wxt') and 'font-weight:800' in rule('.wx .wxt'), rule('.wx .wxt'))
W.check('헤더 날씨 배지 자체 글씨·정렬 규칙(.wx)도 커진 기준으로 정리',
        'font-size:1.1rem' in rule('.wx') and 'align-items:center' in rule('.wx') and 'white-space:nowrap' in rule('.wx'), rule('.wx'))
W.check('지명을 표시했던 .wx i 규칙과 지명 span 을 더 이상 쓰지 않는다',
        'font-size:.66rem' not in rule('.wx i') and '<i>해남</i>' not in SRC, rule('.wx i'))

sys.exit(W.report())
