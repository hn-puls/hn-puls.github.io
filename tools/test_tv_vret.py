#!/usr/bin/env python3
"""TV 관제 — 차량 칸 「복귀중」 위아래 2줄 대형 배너 (+ 골드 글로우·shimmer) 검증 (2026-12-18 지시).

  ① vretOf — 오늘(KST) 값만, 다른 날짜·빈 값은 무시.
  ② vretWide — '14:30' → '14 : 30' (한 자리 시각도 그대로, 형식이 다르면 원문 그대로).
  ③ drawCols — 복귀중인 차량 칸에만 `.vret` 배너가 `.vbody`(배차 목록) **위**에 그려진다.
     구조: shimmer(.vret-sh) + 위줄(.vret-ln.vret-top: 골드 도트 .vret-ic + 시각 .vret-t) + 아랫줄(.vret-ln.vret-w: 「복 귀 중」).
     aria-label 은 예전처럼 '14:30 복귀중'.
  ④ CSS — 2줄 세로 배치, 3px 골드 테두리, 맥동 글로우(vretPulse)·shimmer(vretShimmer)·
     도트 맥박(vretDot)·금빛 글씨(vretTSheen·vretWGlow), shimmer 는 글자 아래(z-index 0),
     prefers-reduced-motion 에서 정지. 모바일 앱 index.html 은 건드리지 않는다(1줄 배너 그대로).
  ⑤ fitVret — 위아래 두 줄 중 넓은 줄 기준으로 --vk 를 줄여(최소 0.50) 배너만 폭에 맞춘다.

    python3 tools/test_tv_vret.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

HEAD = ['', '3329', '시간', '이용자', '구간',
        '5988', '시간', '이용자', '구간',
        '3439', '시간', '이용자', '구간',
        '전달사항']
ROWS = [
    ['', '김일호', '09:40', '해남 - 우리병원', '', '박금순', '10:00', '현산 - 우리병원', '',
     '한정희', '12:30', '산이 - 해남', ''],
]
GRID = [['2026-12-18(금) 배차'], [], HEAD] + ROWS

CSS = re.search(r'<style>(.*?)</style>', open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read(), re.S).group(1)
# reduced-motion 블록은 따로 검사하므로 규칙 추출에서는 걷어 낸다(안쪽 `.vret{animation:none}` 이 먼저 잡히지 않게)
CSS_NO_RM = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
CSS_NO_RM = re.sub(r'@media \(prefers-reduced-motion:reduce\)\{(?:[^{}]*\{[^{}]*\})*\}', '', CSS_NO_RM).strip()


def rule(sel):
    """CSS 블록에서 선택자 `sel` 의 규칙 본문들을 모아 돌려준다."""
    out = []
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', CSS_NO_RM):
        if '{' in m.group(1):
            continue
        if sel in [x.strip() for x in m.group(1).split(',')]:
            out.append(m.group(2))
    return '\n'.join(out)


def main():
    w = W.Web('tv.html')
    w.set('T.today = "2026-12-18"; T.gridISO = "2026-12-18"; T.wantISO = "2026-12-18"; T.cal = {}; T.vehs = []; T.notes = {}; T.vret = {};')
    w.set('T.auth = ""; T.lock = 1;')
    w.set('todayISO = function () { return "2026-12-18"; };')

    # ── ① vretOf — 오늘 값만 ─────────────────────────────────
    w.set('T.vret = {"5988": {time: "14:30", date: "2026-12-18"}};')
    v = w.val('vretOf("5988")')
    W.check('① vretOf — 오늘 복귀중 값 반환', v and v['time'] == '14:30', v)
    W.check('① vretOf — 없는 차량은 null', w.val('vretOf("3439")') is None, w.val('vretOf("3439")'))
    w.set('T.vret = {"5988": {time: "14:30", date: "2026-12-17"}};')
    W.check('① vretOf — 어제 날짜 값은 무시', w.val('vretOf("5988")') is None, w.val('vretOf("5988")'))
    w.set('T.vret = {"5988": {time: "", date: "2026-12-18"}};')
    W.check('① vretOf — 시각이 비면 무시', w.val('vretOf("5988")') is None, w.val('vretOf("5988")'))

    # ── ② vretWide — 「14 : 30」 ─────────────────────────────
    cases = [('14:30', '14 : 30'), ('9:05', '9 : 05'), (' 14:30 ', '14 : 30'), ('14 : 30', '14 : 30'),
             ('점심', '점심'), ('', ''), (None, '')]
    for src, want in cases:
        got = w.raw('vretWide(%s)' % json.dumps(src))
        W.check('② vretWide(%r) → %r' % (src, want), got == want, got)

    # ── ③ drawCols — 2줄 배너 마크업 ─────────────────────────
    w.set('T.grid = %s;' % json.dumps(GRID, ensure_ascii=False))
    w.set('T.vret = {"5988": {time: "14:30", date: "2026-12-18"}};')
    w.set('drawCols();')
    html = w.raw("document.getElementById('cols').innerHTML")
    W.check('③ 배너 1개만 그려진다(복귀중 5988 한 대)', html.count('class="vret"') == 1, html.count('class="vret"'))

    m = re.search(r'<div class="vret"[^>]*>.*?</div>\s*(?=<div class="vbody")', html, re.S)
    W.check('③ 배너가 그 차량 칸의 .vbody(배차 목록) 바로 위에 있다', m is not None, html[:600])
    b = m.group(0) if m else ''
    W.check('③ role=status · aria-label 은 「14:30 복귀중」 그대로', 'role="status"' in b and 'aria-label="14:30 복귀중"' in b, b)
    W.check('③ 위아래 2줄 — .vret-ln 이 정확히 2개', b.count('class="vret-ln') == 2, b)
    W.check('③ 윗줄 = .vret-ln.vret-top (골드 도트 .vret-ic + 시각 .vret-t)',
            '<span class="vret-ln vret-top"><span class="vret-ic" aria-hidden="true"></span>' in b, b)
    W.check('③ 윗줄 시각은 「14 : 30」', '<span class="vret-t">14 : 30</span>' in b, b)
    W.check('③ 아랫줄 = .vret-ln.vret-w 「복 귀 중」', '<span class="vret-ln vret-w">복 귀 중</span>' in b, b)
    W.check('③ shimmer 장식 .vret-sh (aria-hidden)', '<span class="vret-sh" aria-hidden="true"></span>' in b, b)
    W.check('③ 배너 안에 1줄짜리 옛 문구(복귀중)가 없다', '복귀중</span>' not in b, b)

    # 복귀중이 아닌 다른 칸에는 배너가 없다 — 5988 칸 안에만
    cols = html.split('class="vcol"')
    W.check('③ 3칸 모두 그대로 + 예약·전달 칸 하나', len(cols) == 4 and html.count('class="rescol"') == 1, len(cols))
    with_banner = [i for i, c in enumerate(cols) if 'class="vret"' in c]
    W.check('③ 배너는 5988 칸(두 번째 차량 칸)에만', with_banner == [2], with_banner)  # cols[0] = 앞부분, cols[1..3] = 3329·5988·3439
    W.check('③ 5988 칸에 박금순 배차 목록이 그대로 보인다', '박금순' in cols[2] and 'class="vbody"' in cols[2], cols[2][:200])

    # 다른 날짜 · 복귀중 없음 → 배너 없음
    w.set('T.vret = {"5988": {time: "14:30", date: "2026-12-17"}};')
    w.set('drawCols();')
    h2 = w.raw("document.getElementById('cols').innerHTML")
    W.check('③ 다른 날짜 복귀 값이면 배너 없음', 'class="vret"' not in h2, h2.count('class="vret"'))
    w.set('T.vret = {};')
    w.set('drawCols();')
    h3 = w.raw("document.getElementById('cols').innerHTML")
    W.check('③ 복귀중 없으면 배너 없음', 'class="vret"' not in h3, h3.count('class="vret"'))

    # ── ④ CSS — 2줄 대형 + 반짝임/글로우 ─────────────────────
    r = rule('.vret')
    W.check('④ .vret 세로 2줄(flex-direction:column)', 'flex-direction:column' in r, r[:200])
    W.check('④ .vret 3px 골드 테두리', 'border:3px solid #D9A82C' in r, r[:300])
    W.check('④ .vret 맥동 글로우 vretPulse', 'animation:vretPulse' in r, r[-200:])
    W.check('④ .vret 바탕은 샴페인 아이보리', '#FFFEF8' in r and '#FFF1C2' in r, r[:200])
    ln = rule('.vret .vret-ln')
    W.check('④ .vret-ln 은 글자 위(z-index:1) — shimmer 에 가리지 않는다', 'z-index:1' in ln and 'position:relative' in ln, ln)
    t = rule('.vret .vret-t')
    W.check('④ 시각 글씨 — 기본 글씨의 1.75배(큼직) · 금빛 발광(drop-shadow) · 진한 골드브라운 기본색',
            'font-size:1.75em' in t and 'drop-shadow' in t and 'color:#7A5200' in t, t)
    sup = next((m.group(1) for m in re.finditer(r'@supports \(-webkit-background-clip:text\)[^{]*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}', CSS) if '.vret .vret-t' in m.group(1)), None)
    W.check('④ 시각 글씨 — 금빛 그라데이션 배경 클립 + vretTSheen 반짝임',
            sup is not None and 'background-clip:text' in sup and 'vretTSheen' in sup, sup and sup[:200])
    wgl = rule('.vret .vret-w')
    W.check('④ 「복 귀 중」 — 1.16배 · 자간 .42em 으로 넓게 + 금빛 발광 vretWGlow',
            'font-size:1.16em' in wgl and 'letter-spacing:.42em' in wgl and 'text-shadow' in wgl and 'animation:vretWGlow' in wgl, wgl)
    ic = rule('.vret .vret-ic')
    W.check('④ 골드 도트 — 맥박 vretDot + 골드 그라디언트', 'animation:vretDot' in ic and 'radial-gradient' in ic, ic)
    sh = rule('.vret .vret-sh')
    W.check('④ shimmer 오버레이 — position:absolute · inset:0 · z-index:0(글자 아래) · vretShimmer',
            'position:absolute' in sh and 'inset:0' in sh and 'z-index:0' in sh and 'animation:vretShimmer' in sh, sh)
    for kf in ('vretPulse', 'vretDot', 'vretShimmer', 'vretTwinkle', 'vretTSheen', 'vretWGlow'):
        W.check('④ @keyframes %s 있음' % kf, ('@keyframes ' + kf) in CSS, '')
    tw = rule('.vret .vret-sh::before')
    W.check('④ 별빛 반짝임 — vret-sh::before/::after 두 점 + vretTwinkle', 'vretTwinkle' in tw and '.vret .vret-sh::after' in CSS_NO_RM, tw)
    rm = next((m.group(1) for m in re.finditer(r'@media \(prefers-reduced-motion:reduce\)\{((?:[^{}]*\{[^{}]*\})*)\}', CSS) if '.vret' in m.group(1)), None)
    W.check('④ prefers-reduced-motion 에서 배너·도트·shimmer·별빛·글씨 정지',
            rm is not None and all(s in rm for s in ('.vret', '.vret .vret-ic', '.vret .vret-sh', '.vret .vret-w', '.vret .vret-t', '.vret .vret-sh::before', '.vret .vret-sh::after')), rm)

    # 모바일 앱 index.html 은 그대로 — 1줄 황금빛 배너(vretbn)
    app = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    W.check('④ 모바일 앱 index.html 은 1줄 배너 그대로 (.vretbn · 복귀중 문구)', 'vretbn' in app and 'vretBannerHtml' in app, '')
    W.check('④ 모바일 앱 index.html 에는 TV 2줄 배너(.vret-sh / 복 귀 중)가 없다', 'vret-sh' not in app and '복 귀 중' not in app, '')

    # ── ⑤ fitVret — 넓은 줄 기준 --vk ────────────────────────
    w.set("""
    var __vkLog = [];
    var __fakeEl = { clientWidth: 200, style: { _v: {}, setProperty: function (k, v) { this._v[k] = v; }, getPropertyValue: function (k) { return this._v[k] || ''; }, removeProperty: function (k) { delete this._v[k]; } },
      querySelectorAll: function (sel) {
        if (sel !== '.vret-ln') return [];
        var sc = function () { return parseFloat(__fakeEl.style._v['--vk']) || 1; };
        return [ { getBoundingClientRect: function () { return { width: 100 * sc() }; } },
                 { getBoundingClientRect: function () { return { width: 300 * sc() }; } } ]; } };
    var __fakeCol = { querySelector: function () { return __fakeEl; } };
    window.getComputedStyle = function () { return { paddingLeft: '10px', paddingRight: '10px', borderLeftWidth: '3px', borderRightWidth: '3px' }; };
    fitVret(__fakeCol);
    """)
    vk = float(w.raw("__fakeEl.style._v['--vk'] || '1'"))
    # avail = 200 - 20 - 6 = 174 ; 넓은 줄 300 → 174/300 = 0.58
    W.check('⑤ fitVret — 넓은 줄(300px) 기준으로 --vk 0.58', abs(vk - 0.58) < 0.015, vk)

    w.set("""
    var __fakeEl2 = { clientWidth: 400, style: { _v: {}, setProperty: function (k, v) { this._v[k] = v; }, getPropertyValue: function (k) { return this._v[k] || ''; }, removeProperty: function (k) { delete this._v[k]; } },
      querySelectorAll: function () { return [ { getBoundingClientRect: function () { return { width: 120 }; } }, { getBoundingClientRect: function () { return { width: 140 }; } } ]; } };
    fitVret({ querySelector: function () { return __fakeEl2; } });
    """)
    W.check('⑤ fitVret — 충분히 넓으면 --vk 를 건드리지 않는다', w.raw("__fakeEl2.style._v['--vk'] === undefined"), w.raw("__fakeEl2.style._v['--vk']"))

    w.set("""
    var __fakeEl3 = { clientWidth: 50, style: { _v: {}, setProperty: function (k, v) { this._v[k] = v; }, getPropertyValue: function (k) { return this._v[k] || ''; }, removeProperty: function (k) { delete this._v[k]; } },
      querySelectorAll: function () { return [ { getBoundingClientRect: function () { return { width: 10000 }; } } ]; } };
    fitVret({ querySelector: function () { return __fakeEl3; } });
    """)
    W.check('⑤ fitVret — 하한 0.50 아래로는 줄이지 않는다', float(w.raw("__fakeEl3.style._v['--vk']")) == 0.5, w.raw("__fakeEl3.style._v['--vk']"))

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
