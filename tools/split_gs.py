#!/usr/bin/env python3
"""apps-script.gs(단일 파일)를 Apps Script 편집기용 4개 파일로 나눈다.

편집기(https://script.google.com/home/projects/19kE6WS7S35IMS3nooiJShgU8aACwXf_xyZQo6Y3YjUI3nxcbxa8cz62K/edit)는
152KB 짜리 한 파일을 저장하지 못하고 `프로젝트 저장 중…`에서 멈췄다(2026-12-14, 4회).
그래서 2026-12-14부터 편집기 프로젝트는 파일 4개로 되어 있다:

    Code.gs      ← part1.gs
    Calendar.gs  ← part2.gs
    Admin.gs     ← part3.gs
    More.gs      ← part4.gs

Apps Script 는 한 프로젝트의 .gs 파일들이 전역 스코프를 공유하고, 최상위 문장은
전부 리터럴 var 선언·함수 선언·주석이라 파일 순서와 무관하다(선언만 있고 실행문 없음).

사용법:
    python3 tools/split_gs.py            # apps-script.gs 를 4등분 → parts/part1..4.gs
    python3 tools/split_gs.py --check    # 지금 파일로 다시 나눠도 같은지 확인

나누는 자리: 목표 바이트(전체의 1/4·2/4·3/4)에서 가장 가까운 "빈 줄 다음의 최상위
`function ` 또는 `/**` 줄" 앞. 함수·주석 블록 중간을 자르지 않는다.
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'apps-script.gs')
OUT = os.path.join(ROOT, 'parts')
NAMES = ['Code.gs', 'Calendar.gs', 'Admin.gs', 'More.gs', 'Push.gs']
PARTS = ['part1.gs', 'part2.gs', 'part3.gs', 'part4.gs', 'part5.gs']
# `/* @PART push ... */` 한 줄이 있으면 그 줄부터 끝까지는 통째로 Push.gs 하나가 된다
# (v22 부터: 앞 4파일은 그대로 두고 Push.gs 만 새로 붙이면 된다).
MARKER = '/* @PART push'


def split(src_text, n=4):
    lines = src_text.split('\n')
    cum, t = [], 0
    for line in lines:
        t += len(line.encode()) + 1
        cum.append(t)
    cands = [i for i, line in enumerate(lines)
             if i > 0 and lines[i - 1].strip() == ''
             and (line.startswith('function ') or line.startswith('/**'))]
    # 자를 수 있는 자리(후보) + 양 끝에서, n조각의 '가장 큰 조각'을 가장 작게 만드는 조합을 고른다.
    # (2026-12-15: 목표 바이트에 가장 가까운 자리만 고르던 방식은 함수 경계 때문에 한 파일이 52KB 를 넘었다.)
    pts = [0] + sorted(set(cands)) + [len(lines)]
    size = lambda a, b: cum[b - 1] - (cum[a - 1] if a > 0 else 0)      # 조각 [a,b) 의 바이트
    INF = float('inf')
    best = [[INF] * len(pts) for _ in range(n + 1)]      # best[k][j] = 앞 k조각으로 pts[j] 까지 나눈 최대 조각
    back = [[-1] * len(pts) for _ in range(n + 1)]
    best[0][0] = 0
    for k in range(1, n + 1):
        for j in range(1, len(pts)):
            for i in range(j):
                if best[k - 1][i] == INF:
                    continue
                v = max(best[k - 1][i], size(pts[i], pts[j]))
                if v < best[k][j]:
                    best[k][j] = v
                    back[k][j] = i
    cuts, j = [], len(pts) - 1
    for k in range(n, 0, -1):
        i = back[k][j]
        if i < 0:
            break
        if k > 1:
            cuts.append(pts[i])
        j = i
    cuts.reverse()
    bounds = [0] + cuts + [len(lines)]
    return ['\n'.join(lines[bounds[i]:bounds[i + 1]]) for i in range(n)], bounds, lines


def main():
    check = '--check' in sys.argv
    src = open(SRC, encoding='utf-8').read()
    lines_all = src.split('\n')
    mark_at = next((i for i, ln in enumerate(lines_all) if ln.startswith(MARKER)), None)
    if mark_at is None:
        chunks, bounds, lines = split(src)
    else:
        head = '\n'.join(lines_all[:mark_at])
        tail = '\n'.join(lines_all[mark_at:])
        chunks4, bounds, lines = split(head)
        chunks = chunks4 + [tail]
    if not check:
        os.makedirs(OUT, exist_ok=True)
    total_bytes = len(src.encode())
    print(f'apps-script.gs  {len(lines)}행 {len(src)}자 {total_bytes:,}B')
    for i, chunk in enumerate(chunks):
        b = len(chunk.encode())
        if b > 52000:
            print(f'  !! {NAMES[i]} {b:,}B — 52KB 초과(저장이 느려질 수 있음)')
        if check:
            path = os.path.join(OUT, PARTS[i])
            old = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
            same = '같음' if old == chunk else '다름'
            print(f'  {PARTS[i]} → {NAMES[i]}  {b:,}B  {same}  md5 {hashlib.md5(chunk.encode()).hexdigest()[:10]}')
        else:
            path = os.path.join(OUT, PARTS[i])
            open(path, 'w', encoding='utf-8').write(chunk)
            print(f'  {path} → {NAMES[i]}  {b:,}B  md5 {hashlib.md5(chunk.encode()).hexdigest()[:10]}')
    if not check:
        re_ = '\n'.join(c for c in chunks)
        print('합치면 원본과 동일:', re_ == src)
    print('나눈 자리(1-based 행):', [bounds[i] + 1 for i in range(1, len(bounds) - 1)] +
          ([mark_at + 1] if mark_at is not None else []))


if __name__ == '__main__':
    main()
