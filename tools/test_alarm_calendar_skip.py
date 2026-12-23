#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⏰ 대리 알람 — 요일별 알람 달력 연동 (v111)

    python3 tools/test_alarm_calendar_skip.py

chris 님 지시: "8시배차9시배차 배차 없는날 상관없이 시간설정하고 요일설정하고
달력연동해서 박대리연차, 공휴일에만 적용해서 안울리게하기"

  · 요일별 알람은 배차 유무와 상관없이 설정한 요일·시각이면 울린다(배차 0건 평일도 울림).
  · 달력 연동(기본 켜짐)은 딱 두 가지만 건너뛴다 — ① 박대리 연차 ② 공휴일.
  · 다른 직원 연차(김재성·위주임·김팀장)는 건너뛰지 않는다 — 그대로 울림.
  · 요일 미선택은 울리지 않는다.
  · 달력 연동 OFF 는 공휴일·박대리 연차에도 울린다.
  · APK 동기화: syncAlarmSkipDays 로 박대리 연차·공휴일 목록만 넘긴다.
  · UI: 「달력 연동: 박대리 연차 · 공휴일 자동 제외」 한 줄.
  · Android v2.1.18(versionCode 22) 소스 정적 확인 — customSkipDays · customOccurrence(skipDays) ·
    syncAlarmSkipDays · Prefs KEY_MORNING_SKIP.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                   # noqa: E402

check = W.check
ROOT = os.path.dirname(HERE)
AND = os.path.join(ROOT, "android", "app")
PKG = os.path.join(AND, "src", "main", "java", "io", "github", "hn_puls", "app")
SRC_HTML = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
SW_JS = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
BUILD_JSON = json.load(open(os.path.join(ROOT, "build.json"), encoding="utf-8"))


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


w = W.Web("index.html")
w.login("대리")

BASE = """
localStorage.removeItem('ds.morning.cfg.v1');
localStorage.setItem('ds.morning.list.v1', JSON.stringify([{id:'a1', min:390, days:[1,2,3,4,5], on:true}]));
window.HnNative = undefined;
M.byId = {}; M.reserves = [];
M.holidays = {};
M.cals = [
  { tab:'12월달력', year:2026, month:12, days:{ '22':['박대리 연차'], '23':['김재성 연차','위주임 연차'] } },
  { tab:'27년 01월', year:2027, month:1, days:{ '1':['신정'] } }
];
"""
w.set(BASE)


def setday(today, nowmin, extra=""):
    w.set("window.__TODAY = %s; window.__NOWMIN = %d; %s" % (json.dumps(today), nowmin, extra))


# ── ① 배차 0건 평일 = 울림 ───────────────────────────────────────────────────
setday("2026-12-21", 300)                      # 월요일 05:00 · 배차·예약 0건
n = w.val("morningCustomNext_(morningList()[0])")
check("① 배차 0건 평일 — 설정한 시각 그대로 울림(12/21 06:30)",
      n is not None and n["date"] == "2026-12-21" and n["time"] == "06:30", n)
check("① 배차·예약 0건 상태 확인", w.val("M.byId") == {} and w.val("M.reserves") == [])
check("① 건너뛰는 날 아님", w.val("morningCustomSkipOf('2026-12-21')") == "")
check("① 배차 연동 알람은 없앴다 — 배차가 있어도 없어도 꺼짐(off · 배차 연동 알람 없음)",
      w.val("morningPlanFor('2026-12-21')")["on"] is False
      and w.val("morningPlanFor('2026-12-21')")["code"] == "off")

# ── ② 박대리 연차 = 안 울림 ──────────────────────────────────────────────────
setday("2026-12-22", 300)                      # 화요일 05:00 · 12/22 = 박대리 연차
check("② 박대리 연차 판정", w.val("morningLeaveOf('2026-12-22')") == "박대리 연차"
      and w.val("morningCalSkipOf('2026-12-22')") == "박대리 연차")
n = w.val("morningCustomNext_(morningList()[0])")
check("② 박대리 연차인 화요일 → 건너뛰고 수요일 12/23 06:30",
      n is not None and n["date"] == "2026-12-23" and n["time"] == "06:30", n)
w.set("M.cals[0].days['22'] = ['3329 연차'];")
check("② 3329 연차 표기도 박대리 연차로 판정", w.val("morningCalSkipOf('2026-12-22')") == "3329 연차")
w.set("M.cals[0].days['22'] = ['박대리연차'];")
check("② 붙여 쓴 '박대리연차' 도 판정", bool(w.val("morningCalSkipOf('2026-12-22')")))
w.set("M.cals[0].days['22'] = ['박대리 휴가'];")
check("② '박대리 휴가' 도 판정", bool(w.val("morningCalSkipOf('2026-12-22')")))
w.set("M.cals[0].days['22'] = ['박대리 연차'];")

# ── ③ 공휴일 = 안 울림 ───────────────────────────────────────────────────────
setday("2026-12-25", 300)                      # 금요일 05:00 · 크리스마스(내장 법정공휴일)
check("③ 법정공휴일 판정 — 크리스마스", w.val("morningCalSkipOf('2026-12-25')") == "크리스마스"
      and w.val("morningCustomSkipOf('2026-12-25')") == "크리스마스")
n = w.val("morningCustomNext_(morningList()[0])")
check("③ 공휴일 금요일 → 주말 건너뛰고 월요일 12/28 06:30",
      n is not None and n["date"] == "2026-12-28" and n["time"] == "06:30", n)

setday("2026-12-23", 300, "M.holidays = {'2026-12-23':'임시공휴일'};")   # 공휴일 탭(임시공휴일)
check("③ 공휴일 탭 임시공휴일 판정", w.val("morningCalSkipOf('2026-12-23')") == "임시공휴일")
n = w.val("morningCustomNext_(morningList()[0])")
check("③ 임시공휴일 수요일 → 목요일 12/24 06:30",
      n is not None and n["date"] == "2026-12-24" and n["time"] == "06:30", n)
w.set("M.holidays = {};")

# ── ④ 다른 직원 연차 = 울림 ─────────────────────────────────────────────────
setday("2026-12-23", 300)                      # 수요일 05:00 · 12/23 = 김재성 연차 · 위주임 연차
check("④ 다른 직원 연차는 판정에 걸리지 않음",
      w.val("morningLeaveOf('2026-12-23')") == "" and w.val("morningCalSkipOf('2026-12-23')") == "")
n = w.val("morningCustomNext_(morningList()[0])")
check("④ 김재성·위주임 연차인 수요일에도 그대로 울림(12/23 06:30)",
      n is not None and n["date"] == "2026-12-23" and n["time"] == "06:30", n)
w.set("M.cals[0].days['23'] = ['김재성 연차','위주임 연차','김팀장 연차'];")
check("④ 김팀장 연차도 건너뛰지 않음", w.val("morningCalSkipOf('2026-12-23')") == "")
w.set("M.cals[0].days['23'] = ['김재성 연차','위주임 연차'];")

# ── ⑤ 요일 미선택 = 안 울림 ─────────────────────────────────────────────────
setday("2026-12-21", 300)                      # 월요일 05:00
w.set("localStorage.setItem('ds.morning.list.v1', JSON.stringify([{id:'a2', min:390, days:[3], on:true}]));")
n = w.val("morningCustomNext_(morningList()[0])")
check("⑤ 수요일만 선택 — 월요일 12/21 은 울리지 않고 수요일 12/23",
      n is not None and n["date"] == "2026-12-23" and n["time"] == "06:30", n)
setday("2026-12-22", 300)                      # 화요일 — 화요일 미선택
n = w.val("morningCustomNext_(morningList()[0])")
check("⑤ 요일 미선택(화요일)은 건너뛰고 수요일 12/23",
      n is not None and n["date"] == "2026-12-23", n)
w.set("localStorage.setItem('ds.morning.list.v1', JSON.stringify([{id:'a1', min:390, days:[1,2,3,4,5], on:true}]));")

# ── ⑥ 달력 연동 OFF = 공휴일·연차에도 울림 ──────────────────────────────────
setday("2026-12-25", 300)
w.set("localStorage.setItem('ds.morning.cfg.v1', JSON.stringify({cal:false}));")
n = w.val("morningCustomNext_(morningList()[0])")
check("⑥ 달력 연동 OFF — 공휴일(12/25)에도 울림",
      n is not None and n["date"] == "2026-12-25" and n["time"] == "06:30", n)
setday("2026-12-22", 300)
n = w.val("morningCustomNext_(morningList()[0])")
check("⑥ 달력 연동 OFF — 박대리 연차(12/22)에도 울림",
      n is not None and n["date"] == "2026-12-22" and n["time"] == "06:30", n)
check("⑥ 달력 연동 OFF — morningCustomSkipOf 는 빈 값", w.val("morningCustomSkipOf('2026-12-25')") == "")
w.set("localStorage.removeItem('ds.morning.cfg.v1');")

# ── ⑦ 다음 알람 한 줄 — 건너뛴 결과 반영 ────────────────────────────────────
setday("2026-12-24", 450)                      # 목요일 07:30 (오늘 06:30·07:20 모두 지남)
w.set("M.holidays = {}; M.cals[0].days['25'] = [];")
line = w.val("morningNextAnyLine_(true)")
check("⑦ 다음 알람 한 줄 — 크리스마스·주말 건너뛰고 12/28(월) 06:30 요일별 알람",
      line == "12/28(월) 06:30 · 요일별 알람", line)

# ── ⑧ APK 동기화 — 박대리 연차·공휴일 목록만 ────────────────────────────────
w.set(BASE)
setday("2026-12-21", 300)
w.set("""
window.__skip = null; window.__clist = ''; window.__mor = []; window.__mcfg = '';
window.HnNative = {
  isNativeApp: function () { return true; }, appVersion: function () { return '2.1.18'; },
  playPreview: function () {}, vibratePattern: function () {},
  syncMorningConfig: function (j) { window.__mcfg = String(j); },
  syncMorningAlarm: function (a, b, c, d) { window.__mor.push([a, b, c, d]); },
  syncCustomAlarms: function (j) { window.__clist = String(j); },
  syncAlarmSkipDays: function (j) { window.__skip = String(j); },
  syncMorningSound: function (s) {}
};
M.loaded = true; morningSync();
""")
sd = w.val("JSON.parse(window.__skip)")
check("⑧ syncAlarmSkipDays — 공휴일(12/25 · 2027-01-01) · 박대리 연차(12/22) 포함",
      "2026-12-25" in sd and "2027-01-01" in sd and "2026-12-22" in sd, sd[:12])
check("⑧ 다른 직원 연차(12/23) · 보통 평일(12/21)은 미포함",
      "2026-12-23" not in sd and "2026-12-21" not in sd, sd[:12])
check("⑧ 앞으로 60일 범위 · 날짜 오름차순", len(sd) >= 3 and sd == sorted(sd))
check("⑧ syncCustomAlarms JSON 모양 유지(id·min·days·on)",
      w.val("JSON.parse(window.__clist)[0]") == {"id": "a1", "min": 390, "days": [1, 2, 3, 4, 5], "on": True})
w.set("window.HnNative = undefined;")

# ── ⑨ UI — 한 줄 안내 ───────────────────────────────────────────────────────
w.set(BASE)
setday("2026-12-21", 300)
w.set("M.loaded = true; renderAlarm();")
al = w.html("byId('pAlarm').innerHTML")
check("⑨ 알람 탭 — 「달력 연동」 토글(al_cal) · 「박대리 연차 · 공휴일 자동 제외」(#al_calnote)",
      'id="al_cal"' in al and 'data-act="morningcal"' in al and 'id="al_calnote"' in al
      and '박대리 연차 · 공휴일 자동 제외' in al and '달력 연동' in al)
check("⑨ CSS — .alrow (달력 연동 토글 줄) · .alcard 스타일", ".alrow{" in SRC_HTML and ".alcard{" in SRC_HTML)
check("⑨ 알람 탭 — 배차 연동 알람 카드·10일 미리보기 없음",
      '배차 연동 알람' not in al and 'id="al_t8"' not in al and 'id="al_t9"' not in al and 'id="al_tnone"' not in al)
check("⑨ 요일별 알람 카드 안내 문구 — 소스에도 있음",
      '박대리 연차 · 공휴일 자동 제외' in SRC_HTML and '요일·시간별 알람과 달력 연동은 알람 탭에서 바꿉니다' in SRC_HTML)

# ── ⑩ 버전 ──────────────────────────────────────────────────────────────────
check("⑩ 웹 버전 — sw v112 · HN_SW · build.json 일치",
      w.val("HN_SW") == "hn-puls-shell-v112" and "var CACHE = 'hn-puls-shell-v112';" in SW_JS
      and BUILD_JSON.get("sw") == "hn-puls-shell-v112" and BUILD_JSON.get("build") == w.val("HN_BUILD"),
      BUILD_JSON)

# ── ⑪ Android 정적 확인 (v2.1.18 · versionCode 22) ─────────────────────────
rule_kt = read(os.path.join(PKG, "MorningAlarmRule.kt"))
mgr = read(os.path.join(PKG, "MorningAlarmManager.kt"))
nb = read(os.path.join(PKG, "NativeBridge.kt"))
prefs = read(os.path.join(PKG, "Prefs.kt"))
dm = read(os.path.join(PKG, "DispatchMonitorService.kt"))
gradle = read(os.path.join(AND, "build.gradle.kts"))
kt_test = read(os.path.join(AND, "src", "test", "java", "io", "github", "hn_puls", "app", "MorningAlarmRuleTest.kt"))

check("⑪ MorningAlarmRule.kt — customSkipDays(calOn · holidays · leaveDates · webSkip)",
      "fun customSkipDays(" in rule_kt and "if (!calOn) return emptySet()" in rule_kt
      and "out.addAll(holidays.keys)" in rule_kt and "out.addAll(leaveDates)" in rule_kt
      and "out.addAll(webSkip)" in rule_kt)
check("⑪ MorningAlarmRule.kt — customOccurrence(skipDays) · 45일 탐색 · ignoreDispatch 주석",
      "skipDays: Set<String> = emptySet()" in rule_kt and "if (skipDays.contains(d.toString())) continue" in rule_kt
      and "for (i in 0..45)" in rule_kt and "ignoreDispatch" in rule_kt)
co_body = rule_kt.split("fun customOccurrence(")[1].split("/**")[0]
check("⑪ MorningAlarmRule.kt — 배차 시각을 보지 않는다(customOccurrence 에 dispatch 없음)",
      "customOccurrence(" in rule_kt and "earliest" not in co_body and "dispatch" not in co_body.replace("ignoreDispatch", "").lower())
check("⑪ MorningAlarmManager.kt — scheduleCustom 이 customSkipDays 를 넘긴다",
      "MorningAlarmRule.customSkipDays(" in mgr and "cfg.calOn, Prefs.holidays(p), Prefs.morningLeave(p), Prefs.morningAlarmSkipDays(p)" in mgr
      and "MorningAlarmRule.customOccurrence(a, now, lastOff, skip, skipDays)" in mgr)
check("⑪ NativeBridge.kt — syncAlarmSkipDays(json) · JSONArray · saveMorningAlarmSkipDays · scheduleCustom",
      "fun syncAlarmSkipDays(json: String?)" in nb and "Prefs.saveMorningAlarmSkipDays" in nb
      and "MorningAlarmManager.scheduleCustom(ctx)" in nb)
check("⑪ Prefs.kt — KEY_MORNING_SKIP · morningAlarmSkipDays · saveMorningAlarmSkipDays",
      "KEY_MORNING_SKIP" in prefs and "fun morningAlarmSkipDays(" in prefs and "fun saveMorningAlarmSkipDays(" in prefs)
check("⑪ DispatchMonitorService.kt — 14일치 연차를 모두 읽고(cancelAuto 후 scheduleCustom · evaluate 없음)",
      "leaveForDay(p, auth, ver, dev, tabs, d, calCache)" in dm
      and "MorningAlarmRule.evaluate(" not in dm and "MorningAlarmManager.cancelAuto(this)" in dm
      and "MorningAlarmManager.scheduleCustom(this, now)" in dm)
check("⑪ MorningAlarmRuleTest.kt — v111 케이스(customAlarmsIgnoreDispatchAndSkipOnlyHolidayAndParkLeave)",
      "customAlarmsIgnoreDispatchAndSkipOnlyHolidayAndParkLeave" in kt_test
      and "customSkipDays(" in kt_test and "setOf(\"2026-12-22\")" in kt_test)
check("⑪ build.gradle.kts — versionName 2.1.19 · versionCode 23", 'versionName = "2.1.19"' in gradle and "versionCode = 23" in gradle)

sys.exit(W.report())
