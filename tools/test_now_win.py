#!/usr/bin/env python3
"""'지금' 강조 시간 창 nowWinMin(route) — 앱(index.html)·TV(tv.html) 공통 5단계 검증.

  ① 해남 읍내(기본) ±15
  ② 해남 면단위 ±20 (삼산·화산·현산·송지·북평·북일·옥천·계곡·마산·황산·산이·문내·화원 또는 '~면')
  ③ 영암(은광학교·영암 포함)·강진·완도·진도·장흥 ±50
  ④ 목포·무안·신안·나주·함평 ±60
  ⑤ 광주·화순(전대·조대·보훈·밝은안과·보라안과·시립요양원 등)·순천·여수 등 전남 중장거리
     및 그 밖의 장거리(longPlaceHit/ LONG_PLACES) 기본 ±90 — 최대 ±90 (±120 없음)
  · 여러 지역이 섞인 구간은 가장 넓은 창(예: 현산 - 목포치과 60 · 문내 - 광주보훈병원 90)
  · 경계값(15/16 · 20/21 · 50/51 · 60/61 · 90/91)에서 nowKeys() 강조가 맞게 바뀐다
  · longRunHit 의 은광학교 제외는 기존 그대로 유지(index.html) · index.html 과 tv.html 결과가 같다

    python3 tools/test_now_win.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W  # noqa: E402

MYEON = ['삼산', '화산', '현산', '송지', '북평', '북일', '옥천', '계곡', '마산', '황산', '산이', '문내', '화원']

# 구간 → 기대 창(분)
CASES = [
    # ① 해남 읍내 ±15
    (15, ['해남 평동 - 복지관', '구교 주공 - 우리 병원', '우리 병원 - 주공 2차', '복지관 - 해남 평동',
          '지회 - 우리병원', '해남내사리 - 해남우리병원', '', None, '해남 - 해남']),
    # ② 해남 면단위 ±20
    (20, ['%s - 우리 병원' % n for n in MYEON] + ['%s 우리 병원' % n for n in MYEON] +
         ['산이면초두길83-28 - 가나안요양원', '화산 월호 - 우리 병원', '우리 병원 - 화산 월호',
          '현산 - 우리병원(재가)', '지회 - 화산', '송지면 - 해남', '○○면 - 우리병원']),
    # ③ 영암(은광학교·영암 포함) · 강진·완도·진도·장흥 ±50
    (50, ['영암 은광 - 우리 병원', '은광학교 - 해남우리병원', '구교 공간 - 영암 은광', '해리 주공 - 영암 은광',
          '영암 - 우리병원', '강진 - 해남', '강진읍 - 우리병원', '완도 - 해남', '진도 - 해남', '장흥 - 해남',
          '은광학교 - 은광학교']),
    # ④ 목포·무안·신안·나주·함평 ±60
    (60, ['현산 - 목포치과', '해남내사리 - 목포이봉섭내과', '지회 - 목포', '목포평화광장 - 해남',
          '무안 - 해남', '신안 - 해남', '나주 - 해남', '함평 - 해남']),
    # ⑤ 광주·화순(전대·조대·보훈·밝은안과·보라안과·시립요양원)·순천·여수·그 밖의 장거리 ±90
    (90, ['문내외암길44 - 광주보훈병원', '해남 - 광주전대병원', '지회 - 광주조대병원', '지회 - 화순전대병원',
          '해남 - 광주밝은안과', '해남 - 광주보라안과', '해남 - 광주시립요양원', '지회 - 전대병원', '지회 - 조대병원',
          '지회 - 보훈병원', '해남 - 밝은안과', '해남 - 보라안과', '해남 - 시립요양원', '해남 - 광주', '화순 - 해남',
          '순천 - 해남', '여수 - 해남',
          # 그 밖의 장거리(LONG_PLACES 기본값) — 타 시도도 ±120 이 아니라 최대 ±90
          '담양 - 해남', '보성 - 해남', '장성 - 해남', '곡성 - 해남', '구례 - 해남', '고흥 - 해남', '광양 - 해남',
          '전주 - 해남', '남원 - 해남', '순창 - 해남', '부산 - 해남', '서울 - 해남', '대구 - 해남', '대전 - 해남',
          '울산 - 해남', '제주 - 해남', '창원 - 해남', '진주 - 해남', '김해 - 해남', '익산 - 해남', '군산 - 해남',
          '정읍 - 해남', '보령 - 해남']),
    # 섞인 구간 — 더 넓은 창
    (60, ['영암 - 목포', '현산 - 목포', '삼산 - 무안', '은광학교 - 목포평화광장→해남']),
    (90, ['영암 - 광주', '문내 - 순천', '삼산 - 광주전대병원', '현산 - 여수', '강진 - 서울']),
]


def web(name):
    return W.Web(name)


def main():
    ws = {'index.html': web('index.html'), 'tv.html': web('tv.html')}

    # ── ① 상수 5단계 (최대 ±90 · ±120 없음) ───────────────────
    for nm, w in ws.items():
        cs = w.val('[NOW_WIN_IN, NOW_WIN_MYEON, NOW_WIN_NEAR, NOW_WIN_MOKPO, NOW_WIN_FAR]')
        W.check('%s — 창 상수 15·20·50·60·90' % nm, cs == [15, 20, 50, 60, 90], cs)
        src = open(os.path.join(ROOT, nm), encoding='utf-8').read()
        body = re.search(r'var NOW_WIN_IN = .*?function nowWinMin\(route\)\s*\{.*?\n\}', src, re.S)
        W.check('%s — nowWinMin 에 ±120 창이 없다(최대 90)' % nm,
                body is not None and '120' not in body.group(0) and 'NOW_WIN_FAR = 90' in body.group(0),
                body and body.group(0)[:200])

    # ── ② 구간별 5단계 ───────────────────────────────────────
    for nm, w in ws.items():
        for want, routes in CASES:
            bad, allr = [], []
            for r in routes:
                got = w.val('nowWinMin(%s)' % json.dumps(r, ensure_ascii=False))
                allr.append(got)
                if got != want:
                    bad.append((r, got))
            W.check('%s — ±%d분 구간 %d건' % (nm, want, len(routes)),
                    not bad and len(allr) == len(routes), bad[:5] if bad else allr[:5])

    # ── ③ index.html 과 tv.html 결과 일치 ────────────────────
    flat = [r for _, rs in CASES for r in rs]
    wi, wt = ws['index.html'], ws['tv.html']
    diff = []
    for r in flat:
        q = json.dumps(r, ensure_ascii=False)
        a, b = wi.val('nowWinMin(%s)' % q), wt.val('nowWinMin(%s)' % q)
        if a != b:
            diff.append((r, a, b))
    W.check('index.html · tv.html — nowWinMin 결과가 모든 구간에서 같다(%d건)' % len(flat), not diff, diff[:5])

    # ── ④ 경계값 — index.html nowKeys() 로 실제 강조 판정 ──────
    day = {'id': '2026-12-18', 'vehicles': [{'no': '3329', 'runs': [
        {'key': 'a', 'time': '10:00', 'name': '읍내', 'route': '해남 평동 - 복지관'},
        {'key': 'b', 'time': '10:00', 'name': '면단위', 'route': '현산 - 우리병원'},
        {'key': 'c', 'time': '10:00', 'name': '인근', 'route': '영암 은광 - 우리 병원'},
        {'key': 'd', 'time': '10:00', 'name': '목포', 'route': '해남 - 목포치과'},
        {'key': 'e', 'time': '10:00', 'name': '광주', 'route': '해남 - 광주전대병원'},
        {'key': 'x', 'time': '10:00', 'name': '취소', 'route': '해남 - 광주전대병원', 'cancel': True},
    ]}]}
    wi.set('var __DAY = %s;' % json.dumps(day, ensure_ascii=False))
    for hm, want in [('10:00', ['a', 'b', 'c', 'd', 'e']),
                     ('10:15', ['a', 'b', 'c', 'd', 'e']),   # 읍내 15분 경계 포함
                     ('10:16', ['b', 'c', 'd', 'e']),        # 읍내만 빠짐
                     ('10:20', ['b', 'c', 'd', 'e']),        # 면 20분 경계 포함
                     ('10:21', ['c', 'd', 'e']),             # 면단위 빠짐
                     ('10:50', ['c', 'd', 'e']),             # 인근 50분 경계 포함
                     ('10:51', ['d', 'e']),                  # 인근 빠짐
                     ('11:00', ['d', 'e']),                  # 목포 60분 경계 포함
                     ('11:01', ['e']),                       # 목포 빠짐
                     ('11:30', ['e']),                       # 광주 90분 경계 포함
                     ('11:31', [])]:                         # 광주 90분 넘으면 강조 없음(±120 없음)
        hh, mm = [int(x) for x in hm.split(':')]
        got = wi.val('Object.keys(nowKeys(__DAY, %d)).sort()' % (hh * 60 + mm))
        W.check('index.html nowKeys %s — 지금 강조 %s' % (hm, want), got == want, got)

    # ── ⑤ longRunHit 은광학교 제외 유지 ───────────────────────
    W.check('index.html — longPlaceHit(은광학교 구간) 은 기존처럼 비어 있다(관내 우선)',
            wi.val('longPlaceHit("영암 은광 - 우리 병원")') == '' and
            wi.val('longPlaceHit("은광학교 - 해남우리병원")') == '', wi.val('longPlaceHit("영암 은광 - 우리 병원")'))
    W.check('index.html — longRunHit 은광학교(영암 은광 포함)는 실제 장거리 운행이 아니다(장거리 순번 제외 유지)',
            wi.val('longRunHit({route:"영암 은광 - 우리 병원"})') is False and
            wi.val('longRunHit({route:"은광학교 - 해남우리병원"})') is False and
            wi.val('longRunHit({route:"구교 공간 - 영암 은광"})') is False, '')
    W.check('index.html — longRunHit 해남→광주전대병원 같은 실제 장거리는 그대로 참',
            wi.val('longRunHit({route:"해남 - 광주전대병원"})') is True and
            wi.val('longRunHit({route:"해남 - 목포치과"})') is True, '')
    W.check('index.html — longQueue 장거리 이력에서 은광학교 운행은 빠진다',
            wi.val('longQueue([{id:"2026-12-17",vehicles:[{no:"3439",runs:[{time:"08:00",route:"영암 은광 - 우리 병원"}]},{no:"5988",runs:[{time:"09:00",route:"해남 - 광주전대병원"}]}]}], "2026-12-18")')
            == ['3439', '3329', '5988'], '')

    # ── ⑥ 앱·TV 가 같은 함수를 쓴다(사용처 확인) ──────────────
    si = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    st = open(os.path.join(ROOT, 'tv.html'), encoding='utf-8').read()
    W.check('index.html — nowKeys 가 줄마다 nowWinMin(runs[j].route) 를 쓴다',
            'win = nowWinMin(runs[j].route);' in si and 'm >= nowMin - win && m <= nowMin + win' in si, '')
    W.check('tv.html — drawCols 가 줄마다 nowWinMin(runs[j].route) 로 지금/지난을 나눈다',
            'var win = nowWinMin(runs[j].route);' in st and 'else if (m < now - win) bk.past.push(runs[j]);' in st
            and 'else if (m <= now + win) bk.nows.push(runs[j]);' in st, '')
    # tv/index.html 은 tv.html 과 같은 내용
    W.check('tv/index.html — tv.html 과 같은 내용(TV_VER 포함)',
            open(os.path.join(ROOT, 'tv', 'index.html'), encoding='utf-8').read() == st, '')

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
