#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔔 알림 허용 관문 정적 검증 (앱 v2.1.14)

사용자 지시(2026-12-18):
  "앱설치후 알림허용 표시되는데 허용안함 누르면 앱꺼지게하고 다시 앱실행시 알림허용하겠습니다 표시 나오게해"
  "알림허용 안하면 앱사용 못하게해 / 관리자 빼고"

이 환경에는 안드로이드 SDK 가 없어 APK 를 빌드하지 못하므로, 소스·리소스 수준에서 확인한다.
  · 순수 판단 규칙(NotifGateRule.kt)과 단위 시험(NotifGateRuleTest.kt)이 있는지
  · MainActivity 가 안내 화면(refreshNotifGate)·앱 종료(finishAffinity)·설정 이동을 연결했는지
  · 관리자 예외가 build.gradle.kts 두 갈래(standard=false · admin=true)와 직책 '관리자' 양쪽에 있는지
  · activity_main.xml / colors.xml 두 테마에 안내 화면과 「알림 허용하겠습니다」 버튼이 있는지
  · NativeBridge.syncAuth(로그인·직책 변경)와 onResume 이 관문을 다시 보는지
  · Prefs.notifStatus 가 NotificationManagerCompat 으로 Android 12 이하 알림 꺼짐도 보는지

사용: python3 tools/test_notif_gate.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AND = os.path.join(ROOT, "android", "app")
MAIN = os.path.join(AND, "src", "main", "java", "io", "github", "hn_puls", "app")
TEST = os.path.join(AND, "src", "test", "java", "io", "github", "hn_puls", "app")
RES = os.path.join(AND, "src", "main", "res")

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


rule_path = os.path.join(MAIN, "NotifGateRule.kt")
test_path = os.path.join(TEST, "NotifGateRuleTest.kt")
main_path = os.path.join(MAIN, "MainActivity.kt")
bridge_path = os.path.join(MAIN, "NativeBridge.kt")
prefs_path = os.path.join(MAIN, "Prefs.kt")
gradle_path = os.path.join(AND, "build.gradle.kts")
layout_path = os.path.join(RES, "layout", "activity_main.xml")
colors_path = os.path.join(RES, "values", "colors.xml")
night_path = os.path.join(RES, "values-night", "colors.xml")

for p, label in [
    (rule_path, "NotifGateRule.kt 있음"),
    (test_path, "NotifGateRuleTest.kt 있음"),
    (main_path, "MainActivity.kt 있음"),
    (bridge_path, "NativeBridge.kt 있음"),
    (prefs_path, "Prefs.kt 있음"),
    (layout_path, "activity_main.xml 있음"),
]:
    check(os.path.isfile(p), label)
if bad:
    print("필요한 파일이 없어 중단:", bad)
    sys.exit(1)

rule = read(rule_path)
test = read(test_path)
main = read(main_path)
bridge = read(bridge_path)
prefs = read(prefs_path)
gradle = read(gradle_path)
layout = read(layout_path)
colors = read(colors_path)
night = read(night_path)

# ── 1. 순수 판단 규칙 ──────────────────────────────────────────────────
check("object NotifGateRule" in rule, "NotifGateRule object")
check('const val ADMIN_ROLE = "관리자"' in rule, "관리자 직책 상수")
check("fun isAdminExempt(adminEdition: Boolean, role: String?)" in rule, "관리자 예외(관리자용 APK 또는 직책 관리자)")
check("adminEdition || role?.trim() == ADMIN_ROLE" in rule, "관리자 예외식")
check("fun mustGate(adminEdition: Boolean, role: String?, notifGranted: Boolean)" in rule, "mustGate 판단")
check("!isAdminExempt(adminEdition, role) && !notifGranted" in rule, "비관리자 + 알림 미허용일 때만 관문")
check("if (sdkInt < API_POST_NOTIFICATIONS) return false" in rule, "Android 12 이하는 시스템 창 없음")
check("if (!deniedBefore) return true" in rule, "첫 요청은 시스템 창")
check("return canShowRationale" in rule, "거부 뒤에는 OS 가 다시 물을 수 있을 때만 시스템 창")
check("permissionGranted -> Step.OPEN_SETTINGS" in rule, "OS 권한 있는데 알림 꺼짐 → 설정 화면")
check("enum class Step" in rule and "enum class Result" in rule, "Step·Result 열거형")
check("if (isAdminExempt(adminEdition, role)) return Result.USE_APP" in rule, "관리자는 거부해도 앱 유지")
check("return if (granted) Result.USE_APP else Result.EXIT_APP" in rule, "비관리자 거부 → 앱 종료")

# ── 2. 단위 시험 ──────────────────────────────────────────────────────
check("class NotifGateRuleTest" in test, "NotifGateRuleTest 클래스")
check(test.count("@Test") >= 6, "단위 시험 6개 이상 (%d)" % test.count("@Test"))
for token, label in [
    ("adminApkIsAlwaysExempt", "관리자용 APK 예외 시험"),
    ("adminRoleIsExemptOnStandardApk", "직책 '관리자' 예외 시험"),
    ("employeesAreGatedUntilNotificationsGranted", "직원 관문 시험"),
    ("canAskSystemOnlyOnAndroid13PlusWhenNotBlocked", "시스템 창 가능 조건 시험"),
    ("nextStepChoosesSystemDialogOrSettings", "다음 동작(시스템 창/설정) 시험"),
    ("denialClosesAppExceptAdmin", "거부 → 앱 종료(관리자 예외) 시험"),
]:
    check(token in test, label)
check('"관리자"' in test and '"대리"' in test and '"위주임"' in test, "직책 예시 포함")

# ── 3. MainActivity 연결 ──────────────────────────────────────────────
check("NotifGateRule.mustGate(BuildConfig.ADMIN_EDITION, role, Prefs.notifGranted(this))" in main,
      "MainActivity — 관리자 예외·알림 상태로 관문 판단")
check("fun refreshNotifGate()" in main and "gate.visibility = if (need) View.VISIBLE else View.GONE" in main,
      "refreshNotifGate — 안내 화면 표시/숨김")
check("NotifGateRule.resultAction(BuildConfig.ADMIN_EDITION, role, granted)" in main,
      "onRequestPermissionsResult — 거부 결과 판정")
check("finishAffinity()" in main, "앱 종료 finishAffinity()")
check(main.count("finishAffinity()") >= 2, "거부·뒤로 가기에서 finishAffinity (%d회)" % main.count("finishAffinity()"))
check(re.search(r"R\.id\.gate_deny\)\.setOnClickListener \{[^}]*exitByNotifDenied\(\)", main) is not None,
      "「허용 안 함」 → 앱 종료")
check(re.search(r"R\.id\.gate_allow\)\.setOnClickListener \{[^}]*requestNotifPermission\(\)", main) is not None,
      "「알림 허용하겠습니다」 → 권한 요청")
check("gate.visibility == View.VISIBLE" in main and "webView.canGoBack()" in main,
      "안내 화면에서 뒤로 가기 → 앱 종료")
check("NotifGateRule.nextStep(" in main, "requestNotifPermission — 다음 동작 결정")
check("requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF)" in main,
      "POST_NOTIFICATIONS 시스템 권한 창")
check("Settings.ACTION_APP_NOTIFICATION_SETTINGS" in main and "Settings.EXTRA_APP_PACKAGE" in main,
      "앱 알림 설정 화면 이동")
check("Build.VERSION.SDK_INT >= 33" in main, "Android 13+ 분기")
check("NotificationManagerCompat" in prefs and "NotificationManagerCompat.from(ctx).areNotificationsEnabled()" in prefs,
      "Android 12 이하 알림 꺼짐 — NotificationManagerCompat")
check("onRequestPermissionsResult" in main and ".putBoolean(Prefs.KEY_PERM_DENIED, !granted)" in main,
      "거부 이력 저장(KEY_PERM_DENIED)")
check("putBoolean(Prefs.KEY_PERM_ASKED, true)" in main, "첫 요청 기록(KEY_PERM_ASKED)")

# onCreate: 첫 실행 시스템 창 + 관문 먼저
i_on = main.find("override fun onCreate")
i_setup = main.find("private fun setupWebView()")
oncreate = main[i_on:i_setup]
check("refreshNotifGate()" in oncreate, "onCreate — 관문 먼저 적용")
check("postDelayed({ requestNotifPermission() }, 700)" in oncreate, "onCreate — 첫 실행 권한 창")
check(oncreate.find("refreshNotifGate()") < oncreate.find("postDelayed({ requestNotifPermission() }"),
      "관문을 띄운 뒤 첫 실행 권한 창")

# onResume: 설정에서 돌아왔을 때 다시 봄
j = main.find("override fun onResume()")
k = main.find("override fun onPause()", j)
onresume = main[j:k]
check("refreshNotifGate()" in onresume, "onResume — 설정에서 돌아오면 관문 다시 판단")

# NativeBridge: 로그인·직책 변경 때 관문 다시 판단
syncauth = bridge[bridge.find("fun syncAuth("):bridge.find("fun syncReturn(")]
check("act.refreshNotifGate()" in syncauth, "syncAuth — 직책 변경 직후 관문 다시 판단")
check(syncauth.find("putString(Prefs.KEY_ROLE, r)") < syncauth.find("act.refreshNotifGate()"),
      "직책을 저장한 뒤 관문 판단")

# ── 4. 빌드 갈래 — 관리자용 APK 예외 ───────────────────────────────────
def flavor_block(text, fl):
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

seg_std = flavor_block(gradle, "standard")
seg_adm = flavor_block(gradle, "admin")
check('buildConfigField("boolean", "ADMIN_EDITION", "false")' in seg_std, "일반용 갈래 ADMIN_EDITION=false")
check('buildConfigField("boolean", "ADMIN_EDITION", "true")' in seg_adm, "관리자용 갈래 ADMIN_EDITION=true")
check("versionCode" not in seg_std and "versionName" not in seg_std, "일반용 갈래가 버전을 따로 정하지 않음")
check("versionCode" not in seg_adm and "versionName" not in seg_adm, "관리자용 갈래가 버전을 따로 정하지 않음")
vc = re.search(r"versionCode\s*=\s*(\d+)", gradle)
vn = re.search(r'versionName\s*=\s*"([\d.]+)"', gradle)
check(vc is not None and vc.group(1) == "23", "versionCode 23 (v2.1.19)")
check(vn is not None and vn.group(1) == "2.1.19", "versionName 2.1.19 (v2.1.19)")
check("buildConfig = true" in gradle, "BuildConfig 생성 켜짐")

# ── 5. 레이아웃 — 안내 화면 ───────────────────────────────────────────
check('android:id="@+id/notifGate"' in layout, "notifGate 레이아웃")
check('android:id="@+id/gate_allow"' in layout, "gate_allow 버튼")
check('android:id="@+id/gate_deny"' in layout, "gate_deny 버튼")
check("배차 알림을 받으려면 알림 허용이 필요합니다" in layout, "안내 문구")
check(">알림 허용하겠습니다</button>".replace("button", "Button") in layout or 'android:text="알림 허용하겠습니다"' in layout,
      "「알림 허용하겠습니다」 버튼 글자")
check('android:visibility="gone"' in layout, "기본 숨김(허용·관리자면 안 보임)")
check(layout.count("match_parent") >= 4, "전체 화면을 가리는 안내 화면")
check('android:id="@+id/web"' in layout and 'android:id="@+id/swipe"' in layout, "WebView·당겨서 새로고침 유지")
for name in ("bg", "brand", "gate_title", "gate_msg", "gate_hint", "gate_deny_bg", "gate_deny_t"):
    check(('name="%s"' % name) in colors, "밝은 테마 색 %s" % name)
    if name != "brand":
        check(('name="%s"' % name) in night, "어두운 테마 색 %s" % name)
for tok in ("@color/gate_title", "@color/gate_msg", "@color/gate_deny_bg", "@color/gate_deny_t", "@color/brand"):
    check(tok in layout, "레이아웃 색 참조 %s" % tok)

# ── 6. 웹 쪽 별도 권한 팝업과 겹치지 않음 ─────────────────────────────
html = read(os.path.join(ROOT, "index.html"))
m = re.search(r"function permAskable\(\) \{(.*?)\n\}", html, re.S)
check(m is not None and "if (isNativeApp()) return false;" in m.group(1),
      "네이티브 앱에서는 웹 #permask 팝업을 띄우지 않음")

print()
print("결과: %d 통과 / %d 실패" % (ok, len(bad)))
if bad:
    for b in bad:
        print("  ✗", b)
    sys.exit(1)
