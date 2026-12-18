#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⏰ 3329 박대리 기상 알람 · 08:00 증시 알림 · v2.1.16 시험

    python3 tools/test_morning_alarm.py

  · 웹(index.html) 규칙 — morningRuleFor / morningPlanFor / morningPreview / morningNextAlarm
  · 설정 시트 「3329 기상 알람」 줄은 role === '대리' 에게만 보이고 다른 직책에서는 숨는다
  · NativeBridge.syncMorningAlarm 동기화(켜짐/꺼짐 · 다음 알람 날짜·시각·사유)
  · v2.1.16 — 기상 알람음 선택(ds.morning.snd.v1 · #set_morning_snd_sel) · syncMorningSound ·
    「10초 뒤 테스트」 버튼(#set_morning_test) · HnNative.testMorningAlarm(10, sndId)
  · Android(v2.1.16) 정적 검증 — MorningAlarmRule.kt · MorningAlarmService.kt · AlarmManager 예약 ·
    scheduleTest · soundId 0~30 재생 · Notifier 증시 전용 제목(📉 증시 하락) · 08:00~08:10 절전 예외 · 매니페스트 · 버전
  · 미리듣기 진동(HnNative.vibratePattern) · 직원 개인 복귀 버튼 크기 · 상단 접속자 칩 컴팩트
"""
import json
import os
import re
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


# ── 1. 웹 — 규칙 (순수 함수) ─────────────────────────────────────────────
w = W.Web()
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')


def rule(iso, hol="", leave=False, e=-1):
    return w.val("morningRuleFor(%s, %s, %s, %d)" % (json.dumps(iso), json.dumps(hol), "true" if leave else "false", e))


# 12/21 월 · 12/22 화 · 12/19 토 · 12/20 일 · 12/25 금(크리스마스)
p = rule("2026-12-21", "", False, 8 * 60 + 10)
check("08:10 배차 → 06:20 · 08:10 배차", p["on"] and p["time"] == "06:20" and p["reason"] == "08:10 배차" and p["code"] == "dispatch8", p)
check("08:00 경계 → 06:20", rule("2026-12-21", "", False, 480)["time"] == "06:20")
check("08:59 경계 → 06:20", rule("2026-12-21", "", False, 539)["time"] == "06:20")
check("07:30(8시 이전) → 06:20", rule("2026-12-21", "", False, 450)["time"] == "06:20")
p = rule("2026-12-21", "", False, 9 * 60)
check("09:00 경계 → 07:20", p["on"] and p["time"] == "07:20" and p["reason"] == "09:00 배차" and p["code"] == "dispatch9", p)
check("10:00 → 07:20", rule("2026-12-21", "", False, 600)["time"] == "07:20")
p = rule("2026-12-21", "", False, -1)
check("배차 없음 → 07:20 · 일정 없음", p["on"] and p["time"] == "07:20" and p["reason"] == "일정 없음" and p["code"] == "none", p)
p = rule("2026-12-22", "", False, -1)
check("화요일(배차 없음) → 06:20 · 화요일", p["on"] and p["time"] == "06:20" and p["reason"] == "화요일" and p["code"] == "tuesday", p)
check("화요일(10시 배차) → 06:20", rule("2026-12-22", "", False, 600)["time"] == "06:20")
p = rule("2027-01-05", "", False, -1)
check("1월 화요일(방학) → 07:20", p["on"] and p["time"] == "07:20" and p["code"] == "vacation_tuesday" and "방학 화요일" in p["reason"], p)
p = rule("2027-08-03", "", False, 600)
check("8월 화요일(방학) → 07:20", p["time"] == "07:20" and p["code"] == "vacation_tuesday", p)
check("1월 화요일이라도 08:00대 배차 → 06:20", rule("2027-01-05", "", False, 480)["time"] == "06:20")
p = rule("2026-12-19", "", False, 480)
check("토요일 → 알람 꺼짐 · 주말", (not p["on"]) and p["reason"] == "주말" and p["code"] == "weekend", p)
check("일요일 → 알람 꺼짐 · 주말", not rule("2026-12-20", "", False, 480)["on"])
p = rule("2026-12-25", "크리스마스", False, 480)
check("공휴일 → 알람 꺼짐 · 크리스마스", (not p["on"]) and p["reason"] == "크리스마스" and p["code"] == "holiday", p)
p = rule("2026-12-22", "", True, 480)
check("박대리 연차 → 알람 꺼짐(화요일이어도)", (not p["on"]) and p["reason"] == "박대리 연차" and p["code"] == "leave", p)
check("32.. 연차가 아닌 날은 on", rule("2026-12-21", "", False, 540)["on"] is True)

# 모델 기반 — M.byId 배차·달력 연차
w.set("""
M.byId = {
  '2026-12-21': { vehicles: [ { no: '3329', runs: [ { time: '10:00', cancel: false }, { time: '08:30', cancel: true } ] } ] },
  '2026-12-22': { vehicles: [ { no: '3329', runs: [ { time: '10:00', cancel: false } ] } ] },
  '2026-12-23': { vehicles: [ { no: '5988', runs: [ { time: '08:00', cancel: false } ] }, { no: '3329', runs: [ { time: '08:40', cancel: false } ] } ] }
};
""")
check("3329 취소 건은 무시 — 12/21 10:00 → 07:20", w.val("morningPlanFor('2026-12-21')")["time"] == "07:20")
check("12/23 08:40(3329) → 06:20", w.val("morningPlanFor('2026-12-23')")["time"] == "06:20")
w.set("""
calLeaveLabels = function (iso) { return iso === '2026-12-22' ? ['박대리 연차'] : []; };
""")
check("달력 연차(박대리 연차) → 12/22 꺼짐", w.val("morningPlanFor('2026-12-22')")["on"] is False)
check("연차 없는 12/21 은 그대로 07:20", w.val("morningPlanFor('2026-12-21')")["time"] == "07:20")

# 미리보기 문구 — 날짜별 (배차·연차 없는 기본 상태로 되돌린다)
w.set("M.byId = {}; calLeaveLabels = function (iso) { return []; };")
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')
pv = w.val("morningPreview()")
check("금 12/18 저녁 → 내일 12/19(토) 알람 꺼짐 · 주말", pv["main"] == "12/19(토) 알람 꺼짐 · 주말", pv["main"])
check("그다음 알람 12/21(월) 07:20 · 일정 없음", pv["next"] == "12/21(월) 07:20 · 일정 없음", pv["next"])
w.set('window.__TODAY = "2026-12-20"; window.__NOWMIN = 1100;')
pv = w.val("morningPreview()")
check("일 12/20 → 내일 12/21(월) 07:20 · 일정 없음", pv["main"] == "12/21(월) 07:20 · 일정 없음" and pv["next"] == "", pv)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 1100;')
pv = w.val("morningPreview()")
check("월 12/21 → 내일 12/22(화) 06:20 · 화요일(단 연차면 꺼짐)", pv["main"].startswith("12/22(화) "), pv["main"])
w.set("calLeaveLabels = function (iso) { return iso === '2026-12-22' ? ['박대리 연차'] : []; };")
pv = w.val("morningPreview()")
check("내일이 박대리 연차 → 12/22(화) 알람 꺼짐 · 박대리 연차", pv["main"] == "12/22(화) 알람 꺼짐 · 박대리 연차", pv["main"])
w.set("calLeaveLabels = function (iso) { return []; };")

# 다음 알람(지금 이후)
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')
na = w.val("morningNextAlarm()")
check("금 저녁 다음 알람 = 12/21(월) 07:20", na["date"] == "2026-12-21" and na["time"] == "07:20", na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 380;')   # 06:20 정각 — 아직 안 울림
na = w.val("morningNextAlarm()")
check("월 06:20 정각이면 오늘 06:20 은 지난 것 → 다음 날", na is None or na["date"] != "2026-12-21" or na["min"] > 380, na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 379;')
na = w.val("morningNextAlarm()")
check("월 06:19 이면 오늘 07:20 예정", na["date"] == "2026-12-21" and na["time"] == "07:20", na)

# ── 2. 설정 줄 — role === '대리' 에게만 ─────────────────────────────────────
check("HTML 에 3329 기상 알람 줄이 있고 기본 hidden", 'id="set_morning"' in SRC_HTML and re.search(r'<div id="set_morning" hidden>', SRC_HTML) is not None)
check("v2.1.16 — 설정 줄에 알람음 선택(#set_morning_snd_sel) + 10초 뒤 테스트 버튼(#set_morning_test)",
      'id="set_morning_snd_sel"' in SRC_HTML and 'id="set_morning_test"' in SRC_HTML and
      'data-act="morningtest">10초 뒤 테스트</button>' in SRC_HTML)
i_snd = SRC_HTML.find('id="set_vret_snd"')
i_mor = SRC_HTML.find('id="set_morning"')
i_vdiag = SRC_HTML.find('id="set_vdiag"')
check("알림 칸(복귀 알림음) 바로 아래 · 진단 줄 위에 있다", i_snd > 0 and i_mor > i_snd and i_mor < i_vdiag, [i_snd, i_mor, i_vdiag])

for role in ["관리자", "김주임", "위주임", "팀장", "관제용", "센터장", ""]:
    w.login(role)
    w.set("window.HnNative = undefined; morningSync();")
    hidden = w.val("byId('set_morning').hidden")
    check("직책 '%s' — 3329 기상 알람 줄 숨김(hidden)" % (role or "(없음)"), hidden is True, hidden)

w.login("대리")
w.set("window.HnNative = undefined; morningSync();")
check("대리 — 3329 기상 알람 줄 보임", w.val("byId('set_morning').hidden") is False)
check("대리 — 미리보기 문구가 채워진다", w.val("byId('set_morning_st').textContent") not in ("", "—"), w.val("byId('set_morning_st').textContent"))

# 켜짐/꺼짐 토글
w.set("morningNotiSet(false);")
check("토글 끄기 — 저장 '0' · 버튼 '꺼짐' · 미리보기에 다음 알람 안내",
      w.val("localStorage.getItem('ds.morning.on.v1')") == "0" and w.val("byId('set_morning_btn').textContent") == "꺼짐"
      and "켜면" in w.val("byId('set_morning_st').textContent"), w.val("byId('set_morning_st').textContent"))
w.set("morningNotiSet(true);")
check("토글 켜기 — 저장 '1' · 버튼 '켜짐'", w.val("localStorage.getItem('ds.morning.on.v1')") == "1" and w.val("byId('set_morning_btn').textContent") == "켜짐")

# ── 2b. v2.1.16 — 기상 알람음 선택 · 10초 뒤 테스트 ───────────────────────
w.login("대리")
w.set("window.HnNative = undefined; localStorage.removeItem('ds.morning.snd.v1'); morningSync();")
check("기상 알람음 기본값 0(폰 기본 알람음)", w.val("morningSndId()") == 0)
opts = w.html("morningSndOptsHtml_()")
check("알람음 목록 — 0. 폰 기본 알람음 + SND_LIST 1~30 모두(31개)",
      opts.count('<option') == 31 and '<option value="0">0. 폰 기본 알람음</option>' in opts
      and '<option value="30">30. 깊은 벨 하모니 (3초)</option>' in opts, opts[:160])
check("설정 select 가 채워지고 값이 0", 'option value="0"' in w.html("byId('set_morning_snd_sel').innerHTML")
      and w.val("byId('set_morning_snd_sel').value") == '0')
w.set("morningSndSet(22);")
check("morningSndSet(22) — 저장 '22' · morningSndId 22 · 안내 문구",
      w.val("localStorage.getItem('ds.morning.snd.v1')") == '22' and w.val("morningSndId()") == 22
      and '3초' in w.val("byId('set_morning_snd_st').textContent"), w.val("byId('set_morning_snd_st').textContent"))
w.set("morningSndSet('99');")
check("범위 밖 알람음(99) → 0(폰 기본) 으로 되돌린다", w.val("morningSndId()") == 0 and w.val("localStorage.getItem('ds.morning.snd.v1')") == '0')
w.set("morningSndSet(7);")
check("'7. 짧은 비프' 선택", w.val("morningSndId()") == 7 and w.val("byId('set_morning_snd_sel').value") == '7')
# 앱 native testMorningAlarm(10, sndId) + 안내 문구
w.set("""
window.__tma = [];
window.HnNative = {
  isNativeApp: function () { return true; },
  appVersion: function () { return '2.1.16'; },
  playPreview: function (id) { window.__pre = String(id); },
  vibratePattern: function (p) {},
  syncMorningAlarm: function (on, date, time, reason) { window.__mor.push([on, date, time, reason]); },
  syncMorningSound: function (s) { window.__msnd = String(s); },
  testMorningAlarm: function (d, s) { window.__tma.push([d, s]); }
};
window.__mor = [];
morningSync();
""")
check("hnNativeMorningSync 가 syncMorningSound('7') 도 넘긴다", w.val("window.__msnd") == '7', w.val("window.__msnd"))
w.set("morningTestTap();")
check("10초 뒤 테스트 — HnNative.testMorningAlarm(10, 7) 호출", w.val("window.__tma") == [[10, 7]], w.val("window.__tma"))
check("안내 문구 — '10초 뒤에 기상 알람이 울립니다'",
      '10초 뒤에 기상 알람이 울립니다' in w.val("byId('set_morning_test_st').textContent")
      and '10초 뒤에 기상 알람이 울립니다' in w.val("byId('ms_test_st').textContent")
      and '10초 뒤에 기상 알람이 울립니다' in w.val("byId('toast').textContent"))
# 웹 브라우저 — 미리듣기 + 안내(오류 없이)
w.set("window.HnNative = undefined; window.__pre = ''; morningSndSet(0); morningTestTap();")
check("웹 브라우저 — 선택한 소리 미리듣기 경로 + 같은 안내 문구",
      '10초 뒤에 기상 알람이 울립니다' in w.val("byId('set_morning_test_st').textContent") and
      '웹' in w.val("byId('set_morning_test_st').textContent"))
w.set("morningSndSet(0);")
# ⏰ 알람 시트 — 설정 줄과 같은 값으로 채워진다
w.set("morningSndSet(12); morningSync();")
check("⏰ 알람 시트(#morningSheet) — 알람음 select · 10초 테스트 · 켜짐 버튼",
      'id="morningSheet"' in SRC_HTML and 'id="ms_snd_sel"' in SRC_HTML and 'id="ms_test"' in SRC_HTML
      and w.val("byId('ms_snd_sel').value") == '12' and w.val("byId('ms_on').textContent") == '켜짐')
w.set("morningSndSet(0);")

# ── 3. NativeBridge.syncMorningAlarm 동기화 ────────────────────────────────
w.set("""
window.__mor = [];
window.HnNative = {
  isNativeApp: function () { return true; },
  appVersion: function () { return '2.1.15'; },
  playPreview: function (id) { window.__pre = String(id); },
  vibratePattern: function (p) { window.__vib = String(p); },
  syncMorningAlarm: function (on, date, time, reason) { window.__mor.push([on, date, time, reason]); }
};
window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;
""")
w.login("대리")
w.set("M.byId = {}; M.loaded = true; morningSync();")
m0 = w.val("window.__mor[window.__mor.length - 1]")
check("대리 켜짐 — syncMorningAlarm('1', 2026-12-21, 07:20, '일정 없음')", m0 == ["1", "2026-12-21", "07:20", "일정 없음"], m0)
w.set("morningNotiSet(false);")
m1 = w.val("window.__mor[window.__mor.length - 1]")
check("대리 꺼짐 — syncMorningAlarm('0', '', '', '')", m1 == ["0", "", "", ""], m1)
w.login("관리자")
w.set("morningSync();")
check("관리자 — syncMorningAlarm('0') (알람 예약 취소)", w.val("window.__mor[window.__mor.length - 1]")[0] == "0")
w.login("대리")
w.set("morningNotiSet(true); hnNativeSync();")
check("hnNativeSync 가 기상 알람도 함께 넘긴다", w.val("window.__mor[window.__mor.length - 1]")[0] == "1")

# ── 4. 미리듣기 진동 — HnNative.vibratePattern 먼저, navigator.vibrate 폴백 ──
w.set("window.__vib = ''; window.__nav = []; navigator.vibrate = function (a) { window.__nav.push(a); return true; };")
w.set("sndPreview();")
check("앱 미리듣기 — HnNative.vibratePattern('0,700,300,700,300,700') 직접 호출",
      w.val("window.__vib") == "0,700,300,700,300,700" and w.val("window.__nav.length") == 0, w.val("window.__vib"))
w.set("window.HnNative = undefined; window.__nav = []; sndPreview();")
check("브라우저 미리듣기 — navigator.vibrate 폴백", len(w.val("window.__nav") or []) >= 1 and w.val("window.__nav[0]") == [0, 700, 300, 700, 300, 700], w.val("window.__nav"))
w.set("window.HnNative = { isNativeApp: function () { return true; } }; window.__nav = []; sndPreview();")
check("vibratePattern 없는 옛 앱 — navigator.vibrate 로 내려간다(오류 없음)", len(w.val("window.__nav") or []) >= 1)

nb = read(os.path.join(PKG, "NativeBridge.kt"))
check("NativeBridge.kt — @JavascriptInterface fun vibratePattern", "fun vibratePattern(" in nb and "@JavascriptInterface" in nb)
sa = read(os.path.join(PKG, "SoundAlert.kt"))
check("SoundAlert.kt — PREVIEW_VIBE 공개 · preview() 는 소리만(진동은 웹 vibratePattern)", "val PREVIEW_VIBE" in sa and "vibrate(ctx, LONG_VIBE)" not in sa[sa.find("fun preview"):sa.find("fun preview") + 500])

# ── 4b. 알림음 '0. 폰 기본 알림음' (v2.1.15) ──────────────────────────────
w.set('window.HnNative = undefined;')
check("SND_LIST 첫 항목 — id 0 '폰 기본 알림음'", w.val("SND_LIST[0].id") == 0 and w.val("SND_LIST[0].name") == '폰 기본 알림음', w.val("SND_LIST[0]"))
check("정적 HTML 선택 목록에 <option value=\"0\">폰 기본 알림음</option>", '<option value="0">폰 기본 알림음</option>' in SRC_HTML)
w.set("localStorage.removeItem('ds.snd.v1');")
check("저장값 없으면 기본 1번 종전대로", w.val("sndId()") == 1)
check("sndSet(0) → 저장 '0' · sndId 0 · sndName '폰 기본 알림음'", w.val("sndSet(0)") == 0 and w.val("localStorage.getItem('ds.snd.v1')") == '0' and w.val("sndId()") == 0 and w.val("sndName(0)") == '폰 기본 알림음')
w.set("sndSync();")
check("sndSync — 선택값 0 · 안내 '폰 기본 알림음'", w.val("byId('set_snd_sel').value") == '0' and '폰 기본' in w.val("byId('set_snd_st').textContent"), w.val("byId('set_snd_st').textContent"))
# sndSync 안내 문구에서 'sndVoice(v)' 참조가 오류 없이 동작해야 한다(함수 hoisting 은 런타임에 해석)
check("sndPlay(0) — 자체 합성음을 끄고 true (시스템 기본음에 맡김)", w.val("sndPlay(0, '')") is True and w.val("SND.out") is None)
w.set("localStorage.setItem('ds.snd.v1', '5');")
check("기존 1~30번 그대로 — sndId/SndName", w.val("sndId()") == 5 and w.val("sndName(5)") == '물방울')
w.set("sndSet(0); window.__pre = ''; window.__vb = ''; window.HnNative = { isNativeApp: function () { return true; }, appVersion: function () { return '2.1.15'; }, playPreview: function (id) { window.__pre = String(id); }, vibratePattern: function (p) { window.__vb = String(p); } }; sndPreviewPlay(0);")
check("앱 미리듣기 0번 — HnNative.playPreview('0') 로 폰 기본 알림음", w.val("window.__pre") == '0' and w.val("window.__vb") == '0,700,300,700,300,700', [w.val('window.__pre'), w.val('window.__vb')])
w.set("localStorage.setItem('ds.ret.noti.snd.v1', '0');")
check("복귀 알림음도 0(폰 기본) 저장·읽기", w.val("vretSndId()") == 0 and w.val("vretSndSet(0)") == 0)
w.set("vretSndSet(1); sndSet(1);")
check("복귀 알림음 기본 복원", w.val("vretSndId()") == 1 and w.val("sndId()") == 1)

sa_kt = read(os.path.join(PKG, "SoundAlert.kt"))
check("SoundAlert.kt — id 0 이면 TYPE_NOTIFICATION(없으면 TYPE_RINGTONE) 기본음 재생", 'RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)' in sa_kt
      and 'RingtoneManager.TYPE_RINGTONE' in sa_kt and 'fun playDefaultTone' in sa_kt and 'if (id == 0)' in sa_kt and 'if (isDefault)' in sa_kt)
nb2 = read(os.path.join(PKG, "NativeBridge.kt"))
check("NativeBridge.kt — syncAuth·playPreview 가 '0'(폰 기본 알림음)을 받아들임", nb2.count('if (it == 0) 0 else it.coerceIn(1, 30)') >= 2)
prefs_kt = read(os.path.join(PKG, "Prefs.kt"))
check("Prefs.kt — soundId·retSoundId 가 0(폰 기본 알림음) 허용", 'if (v == 0) 0 else v.coerceIn(1, 30)' in prefs_kt and 'fun soundId' in prefs_kt and 'fun retSoundId' in prefs_kt)
notif_kt2 = read(os.path.join(PKG, "Notifier.kt"))
check("Notifier.kt — 알림음 0 은 SoundAlert 기본음 재생 안내 주석", 'TYPE_NOTIFICATION' in notif_kt2 and 'SoundAlert.alert' in notif_kt2)
check("sw.js — 웹푸시 알림 silent:false (시스템 기본음)", 'silent: false' in SW_JS)

# ── 5. Android 정적 검증 ────────────────────────────────────────────────────
rule_kt = read(os.path.join(PKG, "MorningAlarmRule.kt"))
check("MorningAlarmRule.kt — 06:20/07:20 · 1·8월 화요일 제외 · 08:59 이하", "TIME_EARLY = 6 * 60 + 20" in rule_kt and "TIME_LATE = 7 * 60 + 20" in rule_kt
      and "month != 1 && month != 8" in rule_kt and "8 * 60 + 59" in rule_kt)
check("MorningAlarmRule.kt — 토·일·공휴일·연차 금지", 'dow == 6 || dow == 7' in rule_kt and 'if (hol.isNotEmpty())' in rule_kt and 'if (leave)' in rule_kt)
check("MorningAlarmRule.kt — 08:00~08:10 미국장 창 · 대리만 · 절전 지연", "US_FROM_MIN = 8 * 60" in rule_kt and "US_TO_MIN = 8 * 60 + 10" in rule_kt
      and "fun usNoticeAllowed" in rule_kt and "fun usSleepDelayMs" in rule_kt)

mgr = read(os.path.join(PKG, "MorningAlarmManager.kt"))
check("MorningAlarmManager.kt — AlarmManager.setAlarmClock 예약", "am.setAlarmClock(" in mgr and "AlarmClockInfo(" in mgr)
check("MorningAlarmManager.kt — Android 12+ canScheduleExactAlarms · setExactAndAllowWhileIdle · setAndAllowWhileIdle 폴백",
      "canScheduleExactAlarms()" in mgr and "setExactAndAllowWhileIdle(" in mgr and "setAndAllowWhileIdle(" in mgr)
check("MorningAlarmManager.kt — 대리 아니거나 꺼짐이면 취소", "if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true))" in mgr and "cancel(ctx)" in mgr)

svc = read(os.path.join(PKG, "MorningAlarmService.kt"))
check("MorningAlarmService.kt — Foreground Service · mediaPlayback", "startForeground(ALARM_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)" in svc)
check("MorningAlarmService.kt — TYPE_ALARM MediaPlayer 반복 + 진동 반복", "RingtoneManager.TYPE_ALARM" in svc and "mp.isLooping = true" in svc
      and "VibrationEffect.createWaveform(pattern, 0)" in svc)
check("MorningAlarmService.kt — 최대 60분(1시간) 뒤 자동 정지", "MAX_RING_MS = 60 * 60 * 1000L" in svc and "handler.postDelayed(stopRun, MAX_RING_MS)" in svc)
check("MorningAlarmService.kt — ACTION_DISMISS(알람 해제) → 정지", "ACTION_DISMISS" in svc and "stopRinging()" in svc)

notif = read(os.path.join(PKG, "Notifier.kt"))
check("Notifier.kt — postNotice 가 NoticeRule.titleBody 로 제목 결정", "NoticeRule.titleBody(text)" in notif and "setContentTitle(tb.first)" in notif)
check("Notifier.kt — 기상 알람 전용 채널·전체화면·「알람 해제」 액션", "CH_ALARM" in notif and "IMPORTANCE_HIGH" in notif
      and "setFullScreenIntent(" in notif and 'addAction(0, "알람 해제", dismiss)' in notif)
notice_kt = read(os.path.join(PKG, "NoticeRule.kt"))
check("NoticeRule.kt — 증시 문구 → '📉 증시 하락' · 일반 공지 → '📢 공지사항'", 'TITLE_MARKET = "📉 증시 하락"' in notice_kt and 'TITLE_NOTICE = "📢 공지사항"' in notice_kt
      and "startsWith(\"📉 코스피\")" in notice_kt and "startsWith(\"📉 간밤 미국장\")" in notice_kt)

dm = read(os.path.join(PKG, "DispatchMonitorService.kt"))
check("DispatchMonitorService.kt — 절전 중 08:00~08:10 대리 notice 확인", "MorningAlarmRule.usNoticeAllowed(now, sleepRole)" in dm and 'ApiClient.get("notice"' in dm)
check("DispatchMonitorService.kt — 절전 지연을 08:00 로 당김", "MorningAlarmRule.usSleepDelayMs(now, sleepRole, base)" in dm)
check("DispatchMonitorService.kt — 08:00 창에서도 증시 알림 울림(processNotice)", "NoticeRule.isMarket(norm) && MorningAlarmRule.usNoticeAllowed(now, role)" in dm)
check("DispatchMonitorService.kt — tabs/read 조회 때 기상 알람 재예약", "maybeRefreshMorningAlarm(p, auth, ver, dev, tabs, now)" in dm and "Prefs.saveMorningData" in dm
      and "MorningAlarmManager.schedule(this, target)" in dm)
check("DispatchMonitorService.kt — 달력 탭으로 박대리 연차 확인", "SheetCalendar.leaveOn(days, d.dayOfMonth" in dm and "SheetCalendar.findTab(tabs, year, month)" in dm)

cal_kt = read(os.path.join(PKG, "SheetCalendar.kt"))
check("SheetCalendar.kt — 달력 파싱 · 연차 판정 · 탭 찾기", "fun parseDays" in cal_kt and "fun leaveOn" in cal_kt and "fun findTab" in cal_kt and "연차|휴가|반차|병가|월차|대체휴무" in cal_kt)

mani = read(os.path.join(AND, "src", "main", "AndroidManifest.xml"))
check("매니페스트 — SCHEDULE_EXACT_ALARM · USE_EXACT_ALARM · 전체화면 · MEDIA_PLAYBACK 권한",
      "SCHEDULE_EXACT_ALARM" in mani and "USE_EXACT_ALARM" in mani and "USE_FULL_SCREEN_INTENT" in mani and "FOREGROUND_SERVICE_MEDIA_PLAYBACK" in mani)
check("매니페스트 — MorningAlarmService(mediaPlayback) · Receiver · Activity",
      'android:name=".MorningAlarmService"' in mani and 'android:foregroundServiceType="mediaPlayback"' in mani
      and 'android:name=".MorningAlarmReceiver"' in mani and 'android:name=".MorningAlarmActivity"' in mani)
lay = read(os.path.join(AND, "src", "main", "res", "layout", "activity_morning.xml"))
check("activity_morning.xml — 시각·사유·알람 해제 버튼", "morningTime" in lay and "morningReason" in lay and "morningDismiss" in lay and "알람 해제" in lay)

gradle = read(os.path.join(AND, "build.gradle.kts"))
check("build.gradle.kts — versionName 2.1.16 · versionCode 20", 'versionName = "2.1.16"' in gradle and "versionCode = 20" in gradle)
# v2.1.16 — 기상 알람음 선택 · 10초 뒤 테스트 (Android 정적 검증)
prefs16 = read(os.path.join(PKG, "Prefs.kt"))
check("Prefs.kt — KEY_MORNING_SND · morningSoundId(0~30)", 'KEY_MORNING_SND' in prefs16 and 'fun morningSoundId' in prefs16 and 'MorningAlarmRule.soundIdOf' in prefs16)
nb16 = read(os.path.join(PKG, "NativeBridge.kt"))
check("NativeBridge.kt — @JavascriptInterface syncMorningSound · testMorningAlarm(delaySec: Int, soundId: Int)",
      'fun syncMorningSound(' in nb16 and 'fun testMorningAlarm(delaySec: Int, soundId: Int)' in nb16 and 'scheduleTest(ctx, sec)' in nb16)
mgr16 = read(os.path.join(PKG, "MorningAlarmManager.kt"))
check("MorningAlarmManager.kt — scheduleTest · ACTION_TEST · 요청코드 분리(REQ_TEST)",
      'fun scheduleTest(' in mgr16 and 'ACTION_TEST' in mgr16 and 'const val REQ_TEST' in mgr16 and 'testPending(ctx)' in mgr16)
check("MorningAlarmManager.kt — scheduleTest 도 setExactAndAllowWhileIdle / setAndAllowWhileIdle 폴백을 쓴다",
      'arm(ctx, atMs, pi, show)' in mgr16 and 'setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMs, pi)' in mgr16)
svc16 = read(os.path.join(PKG, "MorningAlarmService.kt"))
check("MorningAlarmService.kt — 선택한 기상 알람음(Prefs.morningSoundId) · SoundSynth.playLoop · R.raw.v21~v30 · TYPE_NOTIFICATION 폴백",
      'Prefs.morningSoundId(this)' in svc16 and 'SoundSynth.playLoop(this, samples, AudioAttributes.USAGE_ALARM)' in svc16
      and 'R.raw.v21' in svc16 and 'R.raw.v30' in svc16 and 'RingtoneManager.TYPE_NOTIFICATION' in svc16)
check("MorningAlarmService.kt — 선택 알람음 1~30 반복 재생 · 10 진동만 · 테스트(EXTRA_TEST) 표시",
      'startChosenSound(snd)' in svc16 and 'if (snd == 10)' in svc16 and 'EXTRA_TEST' in svc16 and 'Prefs.KEY_MORNING_TEST' in svc16)
ss16 = read(os.path.join(PKG, "SoundSynth.kt"))
check("SoundSynth.kt — 알람 스트림 반복 재생 playLoop · PcmLoop.stop()",
      'fun playLoop(' in ss16 and 'class PcmLoop' in ss16 and 'USAGE_ALARM' in ss16 and 'fun stop()' in ss16)
rec16 = read(os.path.join(PKG, "MorningAlarmReceiver.kt"))
check("MorningAlarmReceiver.kt — ACTION_TEST 는 설정과 무관하게 테스트 알람 시작(정규 재예약 없음)",
      'ACTION_TEST' in rec16 and 'MorningAlarmService.start(context, isTest)' in rec16 and 'if (!isTest)' in rec16)
notif16 = read(os.path.join(PKG, "Notifier.kt"))
check("Notifier.kt — 테스트 기상 알람 문구(Prefs.KEY_MORNING_TEST)", 'KEY_MORNING_TEST' in notif16 and '기상 알람 테스트' in notif16)
rule16 = read(os.path.join(PKG, "MorningAlarmRule.kt"))
check("MorningAlarmRule.kt — soundIdOf(0~30) · testDelaySec(기본 10초)", 'fun soundIdOf' in rule16 and 'fun testDelaySec' in rule16)
test_kt = read(os.path.join(AND, "src", "test", "java", "io", "github", "hn_puls", "app", "MorningAlarmRuleTest.kt"))
check("MorningAlarmRuleTest.kt — 필수 7종 케이스 포함", all(k in test_kt for k in [
    "dispatchInEightAmStartsAt0620", "dispatchAtNineOrLaterStartsAt0720", "noDispatchStartsAt0720",
    "tuesdayAlwaysStartsAt0620", "januaryAndAugustTuesdayStartsAt0720", "weekendHolidayAndLeaveAreOff",
    "nextAlarmSkipsWeekendHolidayAndLeave", "usMarketWindowWakesDaeriAtEight", "marketNoticeGetsDedicatedTitle"]))

# ── 6. CSS — 개인 복귀 버튼 = 차량 메모 크기 · 상단 접속자 칩 컴팩트 ───────
check("CSS — 개인 복귀 버튼(.vretbar:not(.multi) .vretb)이 차량 메모(.vchip)와 같은 크기·글씨·패딩",
      ".vretbar:not(.multi) .vretb{height:1.9rem;padding:0 .62rem;gap:.3rem;border-radius:.62rem;font-size:.78rem;font-weight:650}" in SRC_HTML
      and ".vretbar:not(.multi) .vretb{height:28px;padding:0 3px;gap:2px;border-radius:9px;font-size:min(.64rem,10.2px);font-weight:650}" in SRC_HTML)
check("CSS — 상단 접속자 목록 wrap(여러 줄) + 작은 칩(.56rem)", ".pres .plist{\n  flex:1 1 auto;display:flex;flex-wrap:wrap;" in SRC_HTML
      and ".pchip{flex:0 0 auto;font-size:.56rem;" in SRC_HTML)

# ── 7. 버전 ──────────────────────────────────────────────────────────────
check("웹 버전 — sw v102 · build.json 일치", w.val("HN_SW") == "hn-puls-shell-v102" and "var CACHE = 'hn-puls-shell-v102';" in SW_JS
      and BUILD_JSON.get("sw") == "hn-puls-shell-v102" and BUILD_JSON.get("build") == w.val("HN_BUILD"), BUILD_JSON)
check("build.json apk 는 v2.1.15 유지(지니 v2.1.16 APK 빌드 전까지)", BUILD_JSON.get("apk") == "v2.1.15", BUILD_JSON)

sys.exit(W.report())
