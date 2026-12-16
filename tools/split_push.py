#!/usr/bin/env python3
"""part5.gs(푸시 모듈 한 덩어리)를 편집기에 붙이기 좋은 3개 파일로 나눈다.

2026-12-16: 28KB 를 한 번에 붙이면 Apps Script 편집기 저장이 멈춰(3회) 배포를 못 했다.
그래서 함수 경계에서 약 9KB 씩 셋으로 나눈다 — 편집기에서는 하나씩 붙이고 저장한다.

  parts/push_crypto.gs   PushCrypto.gs  (저장·바이트·P-256·VAPID·서명)
  parts/push_core.gs     PushCore.gs    (구독·큐·오늘 탭 비교)
  parts/push_trigger.gs  PushTrigger.gs (발송·트리거·doGet 입구)

세 파일을 이어 붙이면 part5.gs 와 바이트까지 같다(머리 주석은 첫 파일에만).
사용: python3 tools/split_push.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'parts', 'part5.gs')

# 나누는 자리 — 이 함수부터 새 파일이 시작된다
CUTS = [
    ('push_crypto.gs', 'PushCrypto.gs', None),                    # 맨 앞(머리 주석 포함)
    ('push_core.gs', 'PushCore.gs', 'function pushSubscribe_'),
    ('push_trigger.gs', 'PushTrigger.gs', 'function pushDeliver_'),
]

HEAD = ('/* @PART %s — part5.gs(푸시 모듈)를 함수 경계에서 나눈 조각이다.\n'
        '   이어 붙이면 part5.gs 와 같아진다(tools/split_push.py). 편집기에서는 이 파일 하나만 붙인다. */\n')


def main():
    src = open(SRC, encoding='utf-8').read()
    starts = []
    for _, _, fn in CUTS:
        if fn is None:
            starts.append(0)
            continue
        i = src.find('\n' + fn)
        if i < 0:
            raise SystemExit('not found: ' + fn)
        starts.append(i + 1)
    starts.append(len(src))
    total = 0
    for k, (fname, gsname, _) in enumerate(CUTS):
        chunk = src[starts[k]:starts[k + 1]]
        if k > 0:
            chunk = (HEAD % gsname) + chunk
        path = os.path.join(ROOT, 'parts', fname)
        open(path, 'w', encoding='utf-8', newline='').write(chunk)
        n = len(chunk.encode('utf-8'))
        total += n
        print('%-18s %-16s %6d B  %4d lines' % (fname, gsname, n, chunk.count('\n')))
    print('합계 %d B (part5.gs %d B + 머리 2개)' % (total, len(src.encode('utf-8'))))


if __name__ == '__main__':
    main()
