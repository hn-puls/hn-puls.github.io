#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔔 알림 왼쪽 큰 원 아이콘 수정 정적 검증 (앱 v2.1.10)

이 환경에는 JDK·안드로이드 SDK 가 없어 APK 빌드(`gradlew`)를 돌릴 수 없다.
그래서 빌드가 도는 곳(지니/chris님 쪽)에서 바로 실패할 수 있는 것들을 소스·리소스 수준에서 미리 본다.

  · `Notifier.kt` 의 알림 6가지가 모두 큰 아이콘(`largeAppIcon` → `AppIcon.large`)을 넣는지
  · 큰 아이콘에 **비트맵**이 들어가는지(리소스 id 를 넣으면 안 된다)
  · `AppIcon` 이 null-safe·OOM-safe 이고 적응형(AdaptiveIconDrawable) 아이콘을 다루는지
  · 갈래(standard/admin)마다 `mipmap-*/ic_launcher.png` 가 5밀도 모두 있고, 실제로 그릴 수 있는 그림인지
  · Kotlin 이 R 로 참조하는 리소스가 전부 있는지(빌드에서 R 상수가 없으면 컴파일 실패)
  · 적응형 아이콘 자르기 계산(108 중 72)이 맞는지 — `AdaptiveFitTest` 와 같은 값을 파이썬으로 다시 센다
  · 버전이 두 갈래 함께 올라갔는지, 웹의 앱 버전 판정(`sndNativeAlarm30`)이 2.1.10 을 읽는지

사용: python3 tools/test_notifier_icon.py
"""
import hashlib
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AND = os.path.join(ROOT, "android")
APP = os.path.join(AND, "app")
SRC = os.path.join(APP, "src")
PKG = os.path.join(SRC, "main", "java", "io", "github", "hn_puls", "app")

ok = 0
bad = []


def check(cond, label):
    global ok
    if cond:
        ok += 1
    else:
        bad.append(label)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


# ── 1. 파일 ────────────────────────────────────────────────────────────
notifier_path = os.path.join(PKG, "Notifier.kt")
icon_path = os.path.join(PKG, "AppIcon.kt")
test_path = os.path.join(SRC, "test", "java", "io", "github", "hn_puls", "app", "AdaptiveFitTest.kt")
check(os.path.isfile(notifier_path), "Notifier.kt 있음")
check(os.path.isfile(icon_path), "AppIcon.kt 있음")
check(os.path.isfile(test_path), "AdaptiveFitTest.kt 있음")
if not (os.path.isfile(notifier_path) and os.path.isfile(icon_path)):
    print("소스 파일이 없어 중단")
    sys.exit(1)

notifier = read(notifier_path)
icon = read(icon_path)
test = read(test_path)
gradle = read(os.path.join(APP, "build.gradle.kts"))

# ── 2. 알림 6가지가 모두 큰 아이콘을 넣는가 ─────────────────────────────
builders = notifier.split("NotificationCompat.Builder(")[1:]
check(len(builders) == 6, "알림 생성 6가지 (찾은 수 %d)" % len(builders))
for i, seg in enumerate(builders, 1):
    chain = seg.split(".build()")[0]
    check(".largeAppIcon(ctx)" in chain, "알림 %d번: largeAppIcon 있음" % i)
    check(".setSmallIcon(R.drawable.ic_stat_notify)" in chain, "알림 %d번: 작은 아이콘 유지" % i)
    # 큰 아이콘은 반드시 비트맵 — 리소스 id 를 넣으면 컴파일·런타임 오류
    check("setLargeIcon(R." not in chain, "알림 %d번: 큰 아이콘에 리소스 id 를 넣지 않음" % i)
check("setLargeIcon(it)" in notifier, "헬퍼가 Bitmap(it) 을 setLargeIcon 에 넣음")
check(re.search(r"private fun NotificationCompat\.Builder\.largeAppIcon\(ctx: Context\)", notifier) is not None,
      "largeAppIcon 확장 함수 정의")
check("AppIcon.large(ctx)?.let" in notifier, "헬퍼가 null 이면 큰 아이콘 없이 넘어감")

# 알림을 만드는 다른 파일이 없는지 (Notifier 밖에서 만들면 큰 아이콘을 빠뜨린다)
others = []
for name in sorted(os.listdir(PKG)):
    if not name.endswith(".kt") or name == "Notifier.kt":
        continue
    t = read(os.path.join(PKG, name))
    if "NotificationCompat.Builder(" in t or re.search(r"\bNotification\.Builder\(", t):
        others.append(name)
check(not others, "알림을 만드는 곳은 Notifier.kt 하나 (다른 파일: %s)" % (others or "없음"))

# ── 3. AppIcon 안전장치 ────────────────────────────────────────────────
for token, label in [
    ("R.mipmap.ic_launcher", "이 앱의 런처 아이콘(R.mipmap.ic_launcher) 사용"),
    ("getApplicationIcon", "리소스가 없을 때 시스템 앱 아이콘으로 대체"),
    ("is AdaptiveIconDrawable", "적응형 아이콘 분기"),
    ("clipPath(", "적응형 아이콘을 둥글게 자름"),
    ("catch (t: Throwable)", "그리기 실패·OOM 을 삼킴"),
    ("@Volatile", "비트맵 캐시(앱마다 한 번만 변환)"),
    ("synchronized(this)", "캐시 이중 확인 잠금"),
    ("coerceIn(MIN_PX, MAX_PX)", "크기 상한(메모리 보호)"),
    ("notification_large_icon_width", "안드로이드 규격 큰 아이콘 크기 사용"),
    ("Bitmap.createBitmap", "비트맵으로 변환"),
    ("d.bounds = old", "원래 bounds 복원"),
]:
    check(token in icon, label)
check(len(re.findall(r"fun ", icon)) >= 5, "AppIcon 함수 구성")
check("import android.graphics.Bitmap" in icon and "import android.graphics.Canvas" in icon
      and "import android.graphics.Path" in icon and "import android.graphics.Rect" in icon
      and "import android.graphics.drawable.AdaptiveIconDrawable" in icon
      and "import android.os.Build" in icon, "AppIcon import 완비")
check("minSdk" not in icon, "AppIcon 에 빌드 설정 변경 없음")
check(all(k in icon for k in ("LAYER = 108f", "VISIBLE = 72f")), "적응형 아이콘 108/72 상수")

# ── 4. Kotlin 문법 최소 검사 (괄호·주석·문자열 균형) ────────────────────
def balance(text):
    """문자열·주석을 걷어낸 뒤 괄호 짝을 센다."""
    i, n = 0, len(text)
    stack = []
    pairs = {")": "(", "}": "{", "]": "["}
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith('"""', i):
            j = text.find('"""', i + 3)
            i = n if j < 0 else j + 3
        elif c == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
        elif c == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
        elif c in "({[":
            stack.append(c)
            i += 1
        elif c in ")}]":
            if not stack or stack.pop() != pairs[c]:
                return False
            i += 1
        else:
            i += 1
    return not stack


for p in [notifier_path, icon_path, test_path]:
    t = read(p)
    check(balance(t), "괄호 균형: %s" % os.path.basename(p))
    check(t.endswith("\n"), "끝줄 개행: %s" % os.path.basename(p))
    check("\t" not in t, "탭 없음: %s" % os.path.basename(p))
    check(t.startswith("package io.github.hn_puls.app"), "패키지 선언: %s" % os.path.basename(p))

# 금지 패턴 (컴파일이 깨지는 흔한 실수)
check(".setLargeIcon(R.mipmap" not in notifier, "큰 아이콘에 mipmap id 직접 대입 없음")
check("setLargeIcon(AppIcon" not in notifier, "헬퍼 밖에서 큰 아이콘 직접 호출 없음")
for fn in re.findall(r"fun (\w+)\(", icon):
    check(fn not in ("main", "run"), "함수 이름 정상: %s" % fn)

# ── 4b. Kotlin 문법 파서(tree-sitter-kotlin) — 있으면 진짜 문법 검사 ─────
try:
    from tree_sitter import Language, Parser
    import tree_sitter_kotlin as _tsk

    _parser = Parser(Language(_tsk.language()))
    _kt = sorted(os.path.join(PKG, n) for n in os.listdir(PKG) if n.endswith(".kt"))
    _kt += [test_path]
    _kt += sorted(os.path.join(SRC, "test", "java", "io", "github", "hn_puls", "app", n)
                  for n in os.listdir(os.path.join(SRC, "test", "java", "io", "github", "hn_puls", "app"))
                  if n.endswith(".kt") and os.path.join(SRC, "test", "java", "io", "github", "hn_puls", "app", n) != test_path)
    for f in _kt:
        _src = open(f, "rb").read()
        _tree = _parser.parse(_src)
        _label = "Kotlin 문법 통과: " + os.path.basename(f)
        check(not _tree.root_node.has_error, _label)
        if _tree.root_node.has_error:
            stack, errs = [_tree.root_node], []
            while stack:
                nd = stack.pop()
                if nd.type == "ERROR" or nd.is_missing:
                    errs.append(nd)
                stack.extend(nd.children)
            for nd in errs[:3]:
                print("    %s:%d %s" % (os.path.basename(f), nd.start_point[0] + 1,
                                        _src[nd.start_byte:nd.end_byte][:60]))
except ImportError:
    print("ℹ️  tree-sitter-kotlin 없음 — 문법 파서 검사는 건너뜀(pip install tree_sitter tree_sitter_kotlin)")

# ── 5. 리소스 참조 ─────────────────────────────────────────────────────
# R.<type>.<name> 참조 수집
refs = set()
for name in sorted(os.listdir(PKG)):
    if name.endswith(".kt"):
        for m in re.finditer(r"(?<![\w.])R\.(drawable|mipmap|raw|color|string|layout|xml|style|dimen|integer|bool|id)\.(\w+)", read(os.path.join(PKG, name))):
            refs.add((m.group(1), m.group(2)))
check(len(refs) >= 6, "Kotlin 의 R 참조를 찾음 (%d개)" % len(refs))

res_dirs = {
    "main": os.path.join(SRC, "main", "res"),
    "admin": os.path.join(SRC, "admin", "res"),
}
# resValue 로 만드는 문자열
res_values = set()
for m in re.finditer(r'resValue\("string",\s*"(\w+)"', gradle):
    res_values.add(("string", m.group(1)))
check(("string", "app_name") in res_values, "두 갈래 모두 app_name 을 resValue 로 만든다 (%d개)" % len(res_values))
_strings = os.path.join(SRC, "main", "res", "values", "strings.xml")
if os.path.isfile(_strings):
    _t = re.sub(r"<!--.*?-->", "", read(_strings), flags=re.S)
    check('name="app_name"' not in _t, "values/strings.xml 에 app_name 중복 없음")


def res_files(res_root, kind, name):
    """리소스 종류·이름으로 실제 파일 찾기 (mipmap/drawable/raw/layout/xml/values)"""
    hits = []
    for d in sorted(os.listdir(res_root)) if os.path.isdir(res_root) else []:
        full = os.path.join(res_root, d)
        if not os.path.isdir(full):
            continue
        if kind in ("mipmap", "drawable"):
            if not (d.startswith(kind) or d.startswith("mipmap") and kind == "mipmap"):
                continue
            if os.path.isfile(os.path.join(full, name + ".png")) or os.path.isfile(os.path.join(full, name + ".xml")):
                hits.append(d)
        elif kind == "id":
            if d == "layout":
                for x in os.listdir(full):
                    if x.endswith(".xml") and ('@+id/%s"' % name) in read(os.path.join(full, x)):
                        hits.append(os.path.join(d, x))
        elif kind in ("raw",):
            if d == "raw" and os.path.isfile(os.path.join(full, name + ".mp3")):
                hits.append(d)
            elif d == "raw" and os.path.isfile(os.path.join(full, name + ".wav")):
                hits.append(d)
        elif kind in ("layout", "xml"):
            if os.path.isfile(os.path.join(full, name + ".xml")):
                hits.append(d)
        elif kind in ("color", "dimen", "integer", "bool", "string"):
            if d.startswith("values"):
                for x in os.listdir(full):
                    if x.endswith(".xml"):
                        t = read(os.path.join(full, x))
                        if re.search(r'<%s\s+name="%s"' % (kind, re.escape(name)), t):
                            hits.append(os.path.join(d, x))
    return hits


for kind, name in sorted(refs):
    if kind == "string" and (kind, name) in res_values:
        check(True, "resValue 문자열 %s" % name)
        continue
    found_main = res_files(res_dirs["main"], kind, name)
    found_admin = res_files(res_dirs["admin"], kind, name)
    # 갈래별 res 는 같은 이름이면 덮어쓰므로, 둘 중 하나에 있으면 R 상수가 생긴다
    check(bool(found_main or found_admin), "리소스 있음: %s/%s" % (kind, name))
    if kind == "mipmap" and name == "ic_launcher":
        check(bool(found_main) and bool(found_admin), "ic_launcher 가 일반용·관리자용 양쪽에 있음")

# ── 6. 아이콘 PNG (갈래 × 5밀도) ───────────────────────────────────────
DENS = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
try:
    from PIL import Image
except Exception:
    Image = None

icon_md5 = {}
for flavor, res_root in res_dirs.items():
    for dens, px in DENS.items():
        for nm in ("ic_launcher.png", "ic_launcher_round.png"):
            p = os.path.join(res_root, "mipmap-" + dens, nm)
            label = "%s %s/%s" % (flavor, dens, nm)
            if not os.path.isfile(p):
                check(False, "아이콘 파일 있음: " + label)
                continue
            data = open(p, "rb").read()
            check(data[:8] == b"\x89PNG\r\n\x1a\n", "PNG 헤더: " + label)
            w, h = struct.unpack(">II", data[16:24])
            check(w == px and h == px, "크기 %dx%d: %s" % (px, px, label))
            check(len(data) > 500, "파일이 비어 있지 않음: " + label)
            icon_md5[(flavor, dens, nm)] = hashlib.md5(data).hexdigest()
            if Image is not None:
                im = Image.open(p).convert("RGBA")
                a = im.split()[3]
                # 알림 큰 원은 가운데를 보여 준다 — 가운데가 불투명해야 아이콘이 보인다
                check(a.getpixel((px // 2, px // 2)) > 200, "가운데 불투명: " + label)
                # 모서리는 투명하거나 밝은 한 색이어야 한다 — 둥근 원으로 잘라도 사각 테두리가 보이지 않는다
                c = im.getpixel((0, 0))
                check(c[3] < 20 or (c[0] >= 235 and c[1] >= 235 and c[2] >= 235),
                      "모서리가 투명하거나 밝은 바탕: %s (%s)" % (label, c))
                bbox = a.getbbox()
                check(bbox is not None, "그림 있음: " + label)
                if bbox:
                    wid = (bbox[2] - bbox[0]) / px
                    check(wid >= 0.6, "아이콘이 원을 채움(가로 %.2f): %s" % (wid, label))
            # 원형 자르기 시뮬레이션 — 알림 큰 원 안에서 보이는 픽셀 비율
            if Image is not None:
                im = Image.open(p).convert("RGBA")
                cx = cy = px / 2.0
                r = px / 2.0
                inside = opaque = 0
                step = max(1, px // 48)
                for y in range(0, px, step):
                    for x in range(0, px, step):
                        if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                            inside += 1
                            if im.getpixel((x, y))[3] > 128:
                                opaque += 1
                ratio = opaque / inside if inside else 0
                check(0.35 <= ratio <= 1.0, "둥근 원 채움 비율 %.2f: %s" % (ratio, label))

# 일반용과 관리자용 아이콘이 서로 달라야 홈 화면에서 구분된다
for dens in DENS:
    a = icon_md5.get(("main", dens, "ic_launcher.png"))
    b = icon_md5.get(("admin", dens, "ic_launcher.png"))
    check(a is not None and b is not None and a != b, "관리자용 아이콘이 일반용과 다름: " + dens)
    # round 아이콘도 같은 그림이어야 홈 화면·알림이 어긋나지 않는다
    check(icon_md5.get(("main", dens, "ic_launcher_round.png")) == a, "round 아이콘이 ic_launcher 와 같음: main " + dens)

# ── 7. 적응형 자르기 계산 (AdaptiveFitTest 와 같은 값) ──────────────────
def visible_side(s):
    return s * 72.0 / 108.0


def scale(s):
    return s / visible_side(s)


def shift(s):
    return -(s - visible_side(s)) / 2.0


def mapx(s, p):
    return scale(s) * (p + shift(s))


for s in (64, 96, 128, 144, 192, 256):
    check(abs(scale(s) - 1.5) < 1e-4, "적응형 배율 1.5 (size=%d)" % s)
    check(abs(shift(s) - (-s / 6.0)) < 1e-4, "적응형 이동 -size/6 (size=%d)" % s)
    side = visible_side(s)
    left = (s - side) / 2.0
    check(abs(mapx(s, left)) < 1e-3, "왼쪽 끝 → 0 (size=%d)" % s)
    check(abs(mapx(s, left + side) - s) < 0.02, "오른쪽 끝 → 폭 (size=%d)" % s)
    check(abs(mapx(s, s / 2.0) - s / 2.0) < 1e-3, "가운데 → 가운데 (size=%d)" % s)

# 시험 파일이 같은 값을 검사하는지
check("AdaptiveFit.scale(" in test and "AdaptiveFit.shift(" in test and "AdaptiveFit.mapX(" in test,
      "AdaptiveFitTest 가 배율·이동·좌표를 검산")
check("assertEquals" in test and "@Test" in test, "AdaptiveFitTest 형식")
check("class AdaptiveFitTest" in test, "AdaptiveFitTest 클래스")

# ── 8. 버전 ────────────────────────────────────────────────────────────
vc = re.search(r"versionCode\s*=\s*(\d+)", gradle)
vn = re.search(r'versionName\s*=\s*"([\d.]+)"', gradle)
check(vc is not None and int(vc.group(1)) == 14, "versionCode 14 (찾은 값 %s)" % (vc.group(1) if vc else "없음"))
check(vn is not None and vn.group(1) == "2.1.10", "versionName 2.1.10 (찾은 값 %s)" % (vn.group(1) if vn else "없음"))
# 갈래가 버전을 따로 정하지 않는다(두 APK 는 늘 같은 버전)
def flavor_block(text, fl):
    """`create("<갈래>") { ... }` 블록만 떼어 낸다(중괄호 짝 세기)."""
    i = text.find('create("%s")' % fl)
    if i < 0:
        return ""
    j = text.find("{", i)
    depth, k = 0, j
    while k < len(text):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j:k + 1]
        k += 1
    return ""


for fl in ("standard", "admin"):
    seg = flavor_block(gradle, fl)
    check(bool(seg), "%s 갈래 블록 찾음" % fl)
    check("versionCode" not in seg and "versionName" not in seg, "%s 갈래는 버전을 따로 정하지 않음" % fl)
check("checkApkPair" in gradle and "publishApks" in gradle, "두 APK 짝 검사·함께 내보내기 유지")

# 웹이 앱 버전을 읽는 방식(semver 3자리) → 2.1.10 이 알림음 30번(3초) 조건을 만족해야 한다
html = read(os.path.join(ROOT, "index.html"))
m = re.search(r"function sndNativeAlarm30\(n\) \{.*?\n\}", html, re.S)
check(m is not None, "index.html 에 앱 버전 판정 함수가 있음")
if m:
    mm = re.match(r"^(\d+)\.(\d+)\.(\d+)", vn.group(1) if vn else "")
    check(mm is not None, "2.1.10 이 3자리 버전으로 읽힘")
    if mm:
        a, b, c = int(mm.group(1)), int(mm.group(2)), int(mm.group(3))
        good = (a > 2) or (a == 2 and (b > 1 or (b == 1 and c >= 5)))
        check(good, "2.1.10 이 21~30번 내장 mp3 조건(>=2.1.5)을 만족")
        check("c >= 5" in m.group(0) or ">= 5" in m.group(0), "웹 판정식이 2.1.x 3번째 자리를 본다")

print()
print("=" * 70)
print("검사 %d항목 · 실패 %d" % (ok + len(bad), len(bad)))
if bad:
    for b in bad:
        print("  ✗", b)
    sys.exit(1)
print("모두 통과")
