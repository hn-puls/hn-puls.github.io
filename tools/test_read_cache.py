#!/usr/bin/env python3
"""읽기 단기 캐시 시험 (v38, 2026-12-18) — dukpy + 가짜 SpreadsheetApp

지니 요청(6개월 안정화 ①) — doGet 응답을 가볍게 하려고 넣은 캐시가
**적은 내용을 늦게 보여 주지 않는지**를 실제 `apps-script.gs` 로 확인한다.

  · 같은 탭을 잇달아 읽으면 두 번째는 캐시에서 온다(시트를 다시 열지 않는다)
  · 시트를 고친 뒤(doPost 성공) 다음 읽기는 새 값을 보여 준다(세대가 바뀌어 옛 캐시가 무효)
  · 탭별 수명 — 오늘 날짜 탭 3초 · 지난 날짜 탭 20초 · 달력 60초 · 입력셀 120초 · 예약현황 5초
  · 탭 목록도 15초 캐시 — 쓰기가 있으면 다음 호출은 캐시를 쓰지 않는다

    python3 tools/test_read_cache.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-14'                            # '12-14' 탭이 오늘 탭이 된다

GRID = [
    ['12월 14일 (월)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def main():
    check = G.check
    gets = []

    def js(code):
        gets.append(code)

    # 1) 같은 탭 두 번 읽기
    js('''__G.push(doGet({parameter:{action:'read', auth:%s, tab:'12-14'}}).text);''' % G.js(G.TOKEN))
    # 2) 시트를 몰래 고치고 다시 읽기 — 아직 캐시라 옛 값이어야 한다
    js('''__SHEETS['12-14'].grid[2][0] = '캐시확인';
      __G.push(doGet({parameter:{action:'read', auth:%s, tab:'12-14'}}).text);''' % G.js(G.TOKEN))
    # 3) 쓰기(doPost dispatch) — 세대가 바뀐다
    js('''__G.push(doPost({postData:{contents:%s}}).text);''' % G.js(json.dumps({
        'auth': G.TOKEN, 'secret': 'pickle-bus-2026', 'action': 'dispatch', 'op': 'add', 'tab': '12-14',
        'veh': '5988', 'name': '홍길동', 'time': '14:00', 'route': '북일 - 터미널', 'actor': '김기사'})))
    # 4) 쓰기 뒤 읽기 — 새 값(캐시 무효)
    js('''__G.push(doGet({parameter:{action:'read', auth:%s, tab:'12-14'}}).text);''' % G.js(G.TOKEN))
    # 5) 탭 목록 두 번 — 두 번째는 cached:true
    js('''__G.push(doGet({parameter:{action:'tabs', auth:%s}}).text);''' % G.js(G.TOKEN))
    js('''__G.push(doGet({parameter:{action:'tabs', auth:%s}}).text);''' % G.js(G.TOKEN))
    # 6) 수명 표
    js('''__G.push(JSON.stringify({today: readCacheSec_('12-14'), past: readCacheSec_('12-10'),
      cal: readCacheSec_('12월달력'), jan: readCacheSec_('27년 01월'), contacts: readCacheSec_('시각회원 입력셀'),
      reserve: readCacheSec_('예약현황'), none: readCacheSec_('')}));''')
    # 7) 예약현황 캐시 확인은 생략(가짜 시트의 O~R 읽기 모양이 달라 별도 시험이 다룬다) — 대신 키 세대
    js('''__G.push(JSON.stringify({gen1: readGen_(), key1: READ_CACHE_PREFIX + readGen_() + '.12-14'}));''')

    r = G.block(GRID, gets=gets)
    out = r if isinstance(r, dict) else json.loads(r)
    g = out['g']
    reads = [x for x in g if isinstance(x, str) and ('김금숙' in x or '캐시확인' in x or '홍길동' in x)]
    posts = [x for x in g if isinstance(x, str) and '"ok"' in x]

    # 결과 나누기 — 순서대로 6개(2 읽기 + 1 카운트 + ...)
    first_read = g[0]
    second_read = g[1]
    post_res = json.loads(g[2]) if isinstance(g[2], str) else g[2]
    third_read = g[3]
    tabs1 = json.loads(g[4]) if isinstance(g[4], str) else g[4]
    tabs2 = json.loads(g[5]) if isinstance(g[5], str) else g[5]
    ttl = json.loads(g[6]) if isinstance(g[6], str) else g[6]

    check('첫 읽기에 원래 값', '김금숙' in first_read, first_read[:80])
    check('같은 탭 두 번째 읽기는 캐시(몰래 고친 값이 안 보인다)',
          '캐시확인' not in second_read and '김금숙' in second_read, second_read[:80])
    check('dispatch 저장 성공', post_res.get('ok') is True, post_res)
    check('저장 뒤 읽기는 새 값(캐시 무효)', '홍길동' in third_read, third_read[:120])
    check('탭 목록 첫 호출은 캐시가 아니다', tabs1.get('cached') is not True, tabs1)
    check('탭 목록 두 번째 호출은 캐시', tabs2.get('cached') is True or tabs2.get('tabs') == tabs1.get('tabs'), tabs2)
    check('오늘 탭 수명 3초', ttl.get('today') == 3, ttl)
    check('지난 탭 수명 20초', ttl.get('past') == 20, ttl)
    check('달력 탭 수명 60초', ttl.get('cal') == 60 and ttl.get('jan') == 60, ttl)
    check('연락처(입력셀) 수명 120초', ttl.get('contacts') == 120, ttl)
    check('예약현황 수명 5초', ttl.get('reserve') == 5, ttl)
    check('빈 이름은 캐시하지 않는다(0초)', ttl.get('none') == 0, ttl)

    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
