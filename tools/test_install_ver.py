#!/usr/bin/env python3
"""설치 안내 페이지(/install) APK 최신 버전 표시 시험

    python3 tools/test_install_ver.py

- install/index.html 과 install.html 이 바이트까지 같다(같은 페이지 두 벌 주소).
- 상단 배지와 다운로드 버튼(#btn-apk) 안에 `최신 버전 vX.Y.Z` 가 보이고,
  [data-apk-ver] 기본값이 build.json 의 apk · android/app/build.gradle.kts versionName 과 같다.
- 페이지는 /build.json 의 apk 값을 읽어 [data-apk-ver] 를 자동으로 맞춘다.
- 사이트 루트 경로만 쓴다(./app.apk 같은 상대 경로 금지 — /install/ 에서 깨짐).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = []
oks = [0]


def check(name, cond, detail=''):
    if cond:
        oks[0] += 1
        print('OK   ' + name)
    else:
        fails.append(name)
        print('FAIL ' + name + (('  ' + str(detail)[:300]) if detail else ''))


def main():
    idx = open(os.path.join(ROOT, 'install', 'index.html'), 'rb').read()
    dup = open(os.path.join(ROOT, 'install.html'), 'rb').read()
    html = idx.decode('utf-8')
    bj = json.load(open(os.path.join(ROOT, 'build.json'), encoding='utf-8'))
    gradle = open(os.path.join(ROOT, 'android', 'app', 'build.gradle.kts'), encoding='utf-8').read()
    vname = (re.search(r'versionName\s*=\s*"([^"]+)"', gradle) or [None, ''])[1]
    want = 'v' + vname
    shown = str(bj.get('apk') or '')

    def vtuple(v):
        return tuple(int(x) for x in str(v).lstrip('v').split('.'))

    # v2.1.16 전환기: build.gradle 은 빌드할 다음 버전(2.1.16)을 먼저 올려 두고, app.apk 실물과
    # build.json apk·설치 안내 표시는 지니가 publishApks 로 빌드하기 전까지 직전 배포본(v2.1.15)을 가리킨다.
    # 같은 major.minor 안에서 gradle 이 정확히 한 패치 앞서면 '빌드 대기'로 허용한다(빌드 후에는 같아야 한다).
    pending = False
    try:
        sv, gv = vtuple(shown), vtuple(want)
        pending = (sv[0] == gv[0] and sv[1] == gv[1] and gv[2] == sv[2] + 1)
    except Exception:
        pass

    check('install/index.html = install.html (바이트 동일)', idx == dup)
    check('build.json apk = build.gradle versionName (v%s) 또는 빌드 대기 한 패치 전(%s)' % (vname, shown),
          shown == want or pending, bj.get('apk'))
    check('설치 안내 기본 표시 버전 [data-apk-ver] = build.json apk(%s) (2곳 이상)' % shown,
          len(re.findall(r'data-apk-ver[^>]*>%s<' % re.escape(shown), html)) >= 2,
          re.findall(r'data-apk-ver[^>]*>([^<]*)<', html))
    check('상단 최신 버전 배지', 'badge-ver' in html and '최신 버전 <b data-apk-ver>' in html)
    btn = re.search(r'id="btn-apk".*?</a>', html, re.S)
    check('#btn-apk 버튼 안에 최신 버전 표시', bool(btn) and '최신 버전' in btn.group(0) and 'data-apk-ver' in btn.group(0))
    check('/build.json apk 자동 최신화 스크립트', "fetch('/build.json?t=' + Date.now()" in html
          and "document.querySelectorAll('[data-apk-ver]')" in html)
    check('상대 경로 ./ 없음(사이트 루트 경로만)', './app.apk' not in html and 'src="./' not in html and 'href="./' not in html)
    check('버전 표시 외 기존 구성 유지(다운로드·아이폰 안내)',
          'id="btn-apk" href="/app.apk"' in html and 'id="ios-sheet"' in html and 'id="box-kakao"' in html)

    print('\n결과: %d 통과 / %d 실패' % (oks[0], len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
