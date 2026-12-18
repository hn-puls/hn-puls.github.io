#!/usr/bin/env python3
"""TV 관제 — 날씨 배지 컬러 아이콘·날씨별 색상 테마 (2026-12-18 지시: "날씨 색상 입혀라").

  이모지(⛅ 등)는 OS·TV 글꼴에 따라 흑백 선처럼 보인다 → 어디서나 같은 컬러로 보이는
  인라인 SVG 아이콘(WX_SVG)으로 바꾸고, 날씨 상태별 배지·온도 색상 테마(#wx[data-wx])를 입힌다.
  크기(온도 3vw·최대 58px, 아이콘 3.35vw·최대 66px — 현재 시간 48px 보다 크게)는 그대로 둔다.

    python3 tools/test_tv_weather.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402

TV_PATH = os.path.join(ROOT, 'tv.html')
TV_SRC = open(TV_PATH, encoding='utf-8').read()
TV_IDX = open(os.path.join(ROOT, 'tv', 'index.html'), encoding='utf-8').read()


def main():
    tv = W.Web('tv.html')
    tv.set('T.lock = true; T.wx = { t: null, code: null, at: 0 };')
    tv.raw('var __ATTRS = {}; var __wx = $("wx"); __wx.setAttribute = function (k, v) { __ATTRS[k] = v; }; 1')

    # ── ① WMO 코드 → 날씨 종류 ──────────────────────────────────────
    cases = [
        (0, 'clear'), (1, 'partly'), (2, 'partly'), (3, 'cloudy'),
        (45, 'fog'), (48, 'fog'),
        (51, 'rain'), (53, 'rain'), (55, 'rain'), (56, 'rain'), (57, 'rain'),
        (61, 'rain'), (63, 'rain'), (65, 'rain'), (66, 'rain'), (67, 'rain'),
        (71, 'snow'), (73, 'snow'), (75, 'snow'), (77, 'snow'),
        (80, 'rain'), (81, 'rain'), (82, 'thunder'), (85, 'snow'), (86, 'snow'),
        (95, 'thunder'), (96, 'thunder'), (99, 'thunder'),
        (None, 'unknown'),
    ]
    for code, want in cases:
        got = tv.raw('wxType(%s)' % ('null' if code is None else code))
        W.check('① wxType(%s) → %s' % (code, want), got == want, got)
    # 맵에 없는 경계값 폴백
    for code, want in [(-1, 'clear'), (96, 'thunder'), (83, 'rain'), (78, 'snow'), (49, 'fog')]:
        got = tv.raw('wxType(%d)' % code)
        W.check('① 폴백 wxType(%d) → %s' % (code, want), got == want, got)

    # ── ② 컬러 SVG 아이콘 8종 ───────────────────────────────────────
    types = ['clear', 'partly', 'cloudy', 'rain', 'snow', 'thunder', 'fog', 'unknown']
    for t in types:
        svg = tv.raw('WX_SVG[%s] || ""' % json.dumps(t))
        W.check('② WX_SVG.%s — 인라인 SVG(viewBox 0 0 64 64)' % t,
                svg.startswith('<svg') and 'viewBox="0 0 64 64"' in svg and '</svg>' in svg, svg[:120])
        W.check('② WX_SVG.%s — 외부 이미지·링크 없이 인라인' % t,
                '<image' not in svg and 'href=' not in svg and 'url(http' not in svg, svg[:120])
    # 날씨별 색 구분(요구 색감): 맑음 골드 태양, 비 파랑, 눈 아이스블루, 천둥 노란 번개, 흐림 블루그레이
    W.check('② 맑음 — 황금·주황 태양(#FFD23F/#FF9A00)',
            '#FFD23F' in tv.raw('WX_SVG.clear') and '#FF9A00' in tv.raw('WX_SVG.clear'), '')
    W.check('② 구름 조금 — 주황 태양 + 하늘구름',
            '#FFD23F' in tv.raw('WX_SVG.partly') and '#CFE2F7' in tv.raw('WX_SVG.partly'), '')
    W.check('② 흐림 — 블루그레이 구름(#B3C7DF/#8199B8)',
            '#B3C7DF' in tv.raw('WX_SVG.cloudy') and '#8199B8' in tv.raw('WX_SVG.cloudy'), '')
    W.check('② 비 — 파란 구름 + 빗방울(#2E8BFF)',
            '#3F6FC0' in tv.raw('WX_SVG.rain') and '#2E8BFF' in tv.raw('WX_SVG.rain'), '')
    W.check('② 눈 — 밝은 아이스블루 눈송이(#1E9BE0)',
            '#1E9BE0' in tv.raw('WX_SVG.snow') and 'translate(21 47)' in tv.raw('WX_SVG.snow'), '')
    W.check('② 천둥 — 노란 번개(#FFF176/#FFB300)',
            '#FFF176' in tv.raw('WX_SVG.thunder') and '#FFB300' in tv.raw('WX_SVG.thunder'), '')
    W.check('② 안개 — 은은한 안개선(#7C93A6)', '#7C93A6' in tv.raw('WX_SVG.fog'), '')

    # ── ③ wxRender — 아이콘·테마·온도·접근성 ────────────────────────
    tv.set('T.wx = { t: 5.4, code: 2, at: 1 };')
    tv.set('__ATTRS = {}; wxRender();')
    html_e = tv.raw('__ELS["wxE"].innerHTML')
    W.check('③ wxE 에 컬러 SVG 아이콘이 들어간다(이모지가 아니다)',
            html_e.startswith('<svg') and '🌤' not in html_e and '⛅' not in html_e, html_e[:120])
    W.check('③ 구름 조금(2) → data-wx="partly"', tv.raw('__ATTRS["data-wx"]') == 'partly', tv.raw('__ATTRS["data-wx"]'))
    W.check('③ 온도 반올림 표시 = 5°', tv.raw('__ELS["wxT"].textContent') == '5°', tv.raw('__ELS["wxT"].textContent'))
    W.check('③ 배지 보임(hidden=false)', tv.raw('__ELS["wx"].hidden') is False, tv.raw('__ELS["wx"].hidden'))
    W.check('③ title·aria-label = 해남 날씨 구름 조금 5°',
            tv.raw('__ATTRS["title"]') == '해남 날씨 구름 조금 5°' and tv.raw('__ATTRS["aria-label"]') == '해남 날씨 구름 조금 5°',
            [tv.raw('__ATTRS["title"]'), tv.raw('__ATTRS["aria-label"]')])
    tm = {0: 'clear', 3: 'cloudy', 65: 'rain', 73: 'snow', 95: 'thunder', 45: 'fog', None: 'unknown'}
    ok_t = True
    for code, typ in tm.items():
        tv.set('T.wx = { t: 0, code: %s, at: 1 }; __ATTRS = {}; wxRender();' % ('null' if code is None else code))
        if tv.raw('__ATTRS["data-wx"]') != typ:
            ok_t = False
    W.check('③ 코드별 data-wx 테마가 모두 맞다', ok_t, '')
    tv.set('T.wx = { t: null, code: null, at: 0 }; wxRender();')
    W.check('③ 날씨 값이 없으면 배지 숨김', tv.raw('__ELS["wx"].hidden') is True, '')

    # ── ④ CSS — 테마 색·크기 유지 ───────────────────────────────────
    for t in ['clear', 'partly', 'cloudy', 'rain', 'snow', 'thunder', 'fog']:
        W.check('④ 테마 CSS .wx[data-wx="%s"] 배경·테두리' % t,
                ('.wx[data-wx="%s"]{background:' % t) in TV_SRC and
                ('.wx[data-wx="%s"] b{color:' % t) in TV_SRC, '')
    W.check('④ 테마는 배경(linear-gradient)·테두리 틴트를 함께 바꾼다',
            'linear-gradient' in re.search(r'\.wx\[data-wx="clear"\]\{([^}]*)\}', TV_SRC).group(1) and
            'border-color:rgba' in re.search(r'\.wx\[data-wx="clear"\]\{([^}]*)\}', TV_SRC).group(1), '')
    W.check('④ 온도 글씨 크기 유지 — clamp(36px,3vw,58px)',
            '.wx b{font-size:clamp(36px,3vw,58px)' in TV_SRC, '')
    W.check('④ 아이콘 크기 = 이모지 때와 같은 clamp(42px,3.35vw,66px)',
            '.wx .wxi{' in TV_SRC and 'width:clamp(42px,3.35vw,66px);height:clamp(42px,3.35vw,66px)' in TV_SRC, '')
    W.check('④ 720p(낮은 화면) 아이콘·온도 크기 유지',
            '.wx b{font-size:clamp(30px,2.6vw,40px)}' in TV_SRC and
            '.wx .wxi{width:clamp(32px,3vw,46px);height:clamp(32px,3vw,46px)}' in TV_SRC, '')
    W.check('④ SVG 는 .wxi 크기를 꽉 채운다(width/height 100%)',
            '.wx .wxi svg{display:block;width:100%;height:100%' in TV_SRC, '')
    W.check('④ 좁은 화면에서 배지 숨김 규칙 유지(.clockbox .wx{display:none})',
            '.clockbox .wx{display:none}' in TV_SRC, '')
    W.check('④ 옛 이모지 글씨 크기 규칙(.wx span{font-size...) 제거', '.wx span{font-size:' not in TV_SRC, '')

    # ── ⑤ 마크업·배포 파일 정합 ─────────────────────────────────────
    W.check('⑤ #wx 안에 이모지 대신 빈 .wxi span',
            '<div class="wx" id="wx" hidden><span id="wxE" class="wxi" aria-hidden="true"></span>' in TV_SRC, '')
    W.check('⑤ WX_CODE 이모지 맵 제거', 'WX_CODE' not in TV_SRC and 'wxEmoji' not in TV_SRC, '')
    W.check('⑤ tv/index.html — tv.html 과 바이트 동일', TV_SRC == TV_IDX, [len(TV_SRC), len(TV_IDX)])
    m = re.search(r"var TV_VER = '([^']+)';", TV_SRC)
    ver_json = json.load(open(os.path.join(ROOT, 'tv-ver.json'), encoding='utf-8'))
    W.check('⑤ TV_VER — tv-ver.json 값과 같다', bool(m) and m.group(1) == ver_json.get('v'),
            [m.group(1) if m else '', ver_json.get('v')])

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
