#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⏰ 3329 박대리 기상 알람 · 알람 탭 · 예약현황 연동 · 08:00 증시 알림 · v2.1.17 시험

    python3 tools/test_morning_alarm.py

  · 웹(index.html) 규칙 — morningRuleFor / morningPlanFor / morningPreview / morningNextAlarm
      기본값: 08시대 배차·예약 → 06:20 · 09시대 이후 → 07:20 · 배차·예약 없는 평일 → 07:20
      토·일·공휴일·박대리 연차 → 꺼짐 (달력 연동 ON 일 때) · 예약현황(예약사항) 연동 · 출처 표시
  · v2.1.17 알람 탭(#pAlarm · #tabAlarm, 대리 직책 전용) — 설정 저장(ds.morning.cfg.v1) ·
      달력 연동 ON/OFF · 08/09/없음 기상 시각 · 반복 간격·총 시간 · 전체해제 모서리 랜덤 ·
      알람음 · 테스트(10초·2분·5분·10분·20분) · 오늘 알람 전체해제 · 10일 미리보기(출처 포함)
  · NativeBridge.syncMorningConfig + syncMorningAlarm + syncCustomAlarms 동기화
  · v2.1.18 요일별 알람 — 월~일 요일·시각·알람별 ON/OFF · 복수 등록 · 삭제 · 다음 회차 계산 ·
    Android(v2.1.18 · versionCode 22) 정적 검증 — CustomAlarm · customOccurrence · scheduleCustom · afterFireCustom
  · Android(v2.1.17 · versionCode 21) 정적 검증 — MorningAlarmRule · MorningAlarmManager 슬롯 반복 ·
    afterFire · 전체해제 랜덤 모서리(Activity·layout) · Notifier · Prefs · DispatchMonitorService 예약현황 ·
    NativeBridge · 매니페스트 · 버전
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


# ── 1. 웹 — 규칙 (순수 함수, 기본 설정) ─────────────────────────────────────
w = W.Web("index.html")
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')


def rule(iso, hol="", leave=False, e=-1, cfg=None, rsv=-1):
    return w.val("morningRuleFor(%s, %s, %s, %d, %s, %d)" % (
        json.dumps(iso), json.dumps(hol), "true" if leave else "false", e,
        json.dumps(cfg) if cfg is not None else "undefined", rsv))


# 12/21 월 · 12/22 화 · 12/23 수 · 12/24 목 · 12/18 금 · 12/19 토 · 12/20 일 · 12/25 금(크리스마스)
p = rule("2026-12-21", "", False, 8 * 60 + 10)
check("08:10 배차 → 06:20 · '08:10 배차' · 배차 출처",
      p["on"] and p["time"] == "06:20" and p["min"] == 380 and p["reason"] == "08:10 배차"
      and p["code"] == "dispatch8" and p["src"] == "dispatch" and p["srcLabel"] == "배차", p)
check("08:00 경계 → 06:20", rule("2026-12-21", "", False, 480)["time"] == "06:20")
check("08:59 경계 → 06:20", rule("2026-12-21", "", False, 539)["time"] == "06:20")
check("07:30(8시 이전) → 06:20", rule("2026-12-21", "", False, 450)["time"] == "06:20")
check("수요일 08시대 → 06:20", rule("2026-12-23", "", False, 480)["time"] == "06:20")
check("목요일 08시대(은광 대체) → 06:20", rule("2026-12-24", "", False, 480)["time"] == "06:20")
check("금요일 08시대(은광) → 06:20", rule("2026-12-18", "", False, 480)["time"] == "06:20")

p = rule("2026-12-21", "", False, 9 * 60)
check("월요일 09:00 경계 → 07:20 · dispatch9", p["on"] and p["time"] == "07:20" and p["reason"] == "09:00 배차" and p["code"] == "dispatch9", p)
check("수요일 10:00 → 07:20", rule("2026-12-23", "", False, 600)["time"] == "07:20")

p = rule("2026-12-21", "", False, -1)
check("v2.1.17 — 배차 없는 평일 → 07:20 · 배차 없음 · none",
      p["on"] and p["time"] == "07:20" and p["min"] == 440 and p["reason"] == "배차 없음"
      and p["code"] == "none" and p["srcLabel"] == "배차 없음", p)
check("금요일(12/18)도 배차 없으면 07:20", rule("2026-12-18", "", False, -1)["time"] == "07:20")

# 화요일 — 08시대 배차만 06:20, 배차 없음·09시대 이후는 07:20 (v2.1.17)
p = rule("2026-12-22", "", False, 8 * 60 + 40)
check("화요일 08:40 배차 → 06:20", p["time"] == "06:20" and p["code"] == "dispatch8" and p["reason"] == "08:40 배차", p)
p = rule("2026-12-22", "", False, 10 * 60)
check("화요일 10:00 배차 → 07:20 (화요일 특례 제거)", p["time"] == "07:20" and p["code"] == "dispatch9", p)
p = rule("2026-12-22", "", False, -1)
check("배차 없는 화요일 → 07:20 · 배차 없음", p["time"] == "07:20" and p["reason"] == "배차 없음" and p["code"] == "none", p)
check("1월 화요일 08:20 배차 → 06:20", rule("2027-01-05", "", False, 500)["time"] == "06:20")
check("8월 화요일 10:00 배차 → 07:20", rule("2027-08-03", "", False, 600)["time"] == "07:20")
check("1월 화요일 배차 없음 → 07:20", rule("2027-01-05", "", False, -1)["time"] == "07:20")

# 예약현황(예약사항) 연동 — 일일 배차 탭이 없어도 예약 시각으로 판정
p = rule("2027-01-06", "", False, -1, None, 8 * 60)
check("예약 08:00(배차 없음) → 06:20 · '08:00 예약' · 예약사항 출처",
      p["on"] and p["time"] == "06:20" and p["reason"] == "08:00 예약" and p["code"] == "dispatch8"
      and p["src"] == "reserve" and p["srcLabel"] == "예약사항", p)
p = rule("2027-01-07", "", False, -1, None, 9 * 60 + 30)
check("예약 09:30 → 07:20 · '09:30 예약' · 예약사항 출처",
      p["time"] == "07:20" and p["reason"] == "09:30 예약" and p["code"] == "dispatch9"
      and p["src"] == "reserve" and p["srcLabel"] == "예약사항", p)
p = rule("2027-01-06", "", False, 9 * 60, None, 8 * 60 + 30)
check("배차 09:00 vs 예약 08:30 → 더 이른 예약 06:20", p["time"] == "06:20" and p["reason"] == "08:30 예약" and p["src"] == "reserve", p)
p = rule("2027-01-06", "", False, 8 * 60, None, 8 * 60)
check("같은 시각이면 배차 우선", p["reason"] == "08:00 배차" and p["src"] == "dispatch", p)

# 주말·공휴일·연차 — 달력 연동 ON(기본) 이면 꺼짐
p = rule("2026-12-19", "", False, 480)
check("토요일 → 꺼짐 · 주말 · 달력 출처", (not p["on"]) and p["reason"] == "주말" and p["code"] == "weekend"
      and p["srcLabel"] == "주말", p)
check("일요일 → 꺼짐 · 주말", not rule("2026-12-20", "", False, 480)["on"])
p = rule("2026-12-25", "크리스마스", False, 480)
check("공휴일 → 꺼짐 · 크리스마스 · 공휴일 출처", (not p["on"]) and p["reason"] == "크리스마스"
      and p["code"] == "holiday" and p["srcLabel"] == "공휴일", p)
p = rule("2026-12-22", "", True, 480)
check("박대리 연차 → 꺼짐(화요일이어도) · 달력 연차 출처", (not p["on"]) and p["reason"] == "박대리 연차"
      and p["code"] == "leave" and p["srcLabel"] == "달력 연차", p)

# 알람 탭 설정 — 시각·달력 연동
cfg = {"cal": True, "earlyMin": 350, "lateMin": 420, "noneMin": 390, "intervalMin": 10, "durationMin": 30, "randomCorner": False}
check("설정 시각 — 08시대 05:50", rule("2026-12-21", "", False, 480, cfg)["time"] == "05:50")
check("설정 시각 — 09시대 07:00", rule("2026-12-21", "", False, 540, cfg)["time"] == "07:00")
p = rule("2026-12-21", "", False, -1, cfg)
check("설정 시각 — 배차 없음 06:30", p["time"] == "06:30" and p["reason"] == "배차 없음", p)
off = {"cal": False, "earlyMin": 380, "lateMin": 440, "noneMin": 440, "intervalMin": 5, "durationMin": 60, "randomCorner": True}
check("달력 연동 OFF — 토요일도 켜짐(08시대 06:20)", rule("2026-12-19", "", False, 480, off)["on"] is True)
check("달력 연동 OFF — 공휴일도 켜짐", rule("2026-12-25", "크리스마스", False, 600, off)["on"] is True)
p = rule("2026-12-22", "", True, -1, off)
check("달력 연동 OFF — 연차도 켜짐(배차 없음 07:20)", p["on"] is True and p["time"] == "07:20", p)

# 모델 기반 — M.byId 배차 + M.reserves 예약현황 + 달력 연차
w.set("""
M.byId = {
  '2026-12-21': { vehicles: [ { no: '3329', runs: [ { time: '10:00', cancel: false }, { time: '08:30', cancel: true } ] } ] },
  '2026-12-22': { vehicles: [ { no: '3329', runs: [ { time: '08:20', cancel: false } ] } ] }
};
M.reserves = [
  { n: 2, date: '2026-12-23', kind: '관내', time: '08:10', name: '은광학교', veh: '미정', status: '예약' },
  { n: 3, date: '2026-12-23', kind: '관내', time: '07:40', name: '취소건', veh: '3329', status: '취소' },
  { n: 4, date: '2026-12-24', kind: '장거리', time: '09:30', name: '다른차', veh: '5988', status: '예약' },
  { n: 5, date: '2026-12-24', kind: '장거리', time: '10:00', name: '박현자', veh: '3329', status: '예약' }
];
""")
p = w.val("morningPlanFor('2026-12-21')")
check("3329 취소 건 무시 — 12/21 10:00 → 07:20", p["time"] == "07:20" and p["reason"] == "10:00 배차", p)
p = w.val("morningPlanFor('2026-12-22')")
check("12/22 3329 08:20 → 06:20", p["time"] == "06:20" and p["reason"] == "08:20 배차", p)
p = w.val("morningPlanFor('2026-12-23')")
check("12/23 배차 탭 없음 · 예약현황 미정 예약 08:10 → 06:20 · 예약사항 · 취소 건 제외",
      p["time"] == "06:20" and p["reason"] == "08:10 예약" and p["srcLabel"] == "예약사항", p)
p = w.val("morningPlanFor('2026-12-24')")
check("12/24 다른 차량(5988) 예약 무시 · 3329 예약 10:00 → 07:20 예약사항",
      p["time"] == "07:20" and p["reason"] == "10:00 예약" and p["srcLabel"] == "예약사항", p)
w.set("M.byId = {}; M.reserves = []; calLeaveLabels = function (iso) { return iso === '2026-12-22' ? ['박대리 연차'] : []; };")
check("달력 연차(박대리 연차) → 12/22 꺼짐", w.val("morningPlanFor('2026-12-22')")["on"] is False)
w.set("calLeaveLabels = function (iso) { return []; };")

# 미리보기 문구 — 날짜별 (배차·연차 없는 기본 상태)
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')
pv = w.val("morningPreview()")
check("금 12/18 저녁 → 내일 12/19(토) 알람 꺼짐 · 주말 · 출처: 주말",
      pv["main"] == "12/19(토) 알람 꺼짐 · 주말 · 출처: 주말", pv["main"])
check("그다음 알람 12/21(월) 07:20 (+5분 간격·1시간) · 배차 없음 · 출처: 배차 없음",
      pv["next"] == "12/21(월) 07:20 (+5분 간격·1시간) · 배차 없음 · 출처: 배차 없음", pv["next"])
w.set('window.__TODAY = "2026-12-20"; window.__NOWMIN = 1100;')
pv = w.val("morningPreview()")
check("일 12/20 → 내일 12/21(월) 07:20 (+5분 간격·1시간) · 배차 없음 · 출처: 배차 없음",
      pv["main"] == "12/21(월) 07:20 (+5분 간격·1시간) · 배차 없음 · 출처: 배차 없음" and pv["next"] == "", pv)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 1100;')
pv = w.val("morningPreview()")
check("월 12/21 → 내일 12/22(화) 07:20 · 배차 없음",
      pv["main"] == "12/22(화) 07:20 (+5분 간격·1시간) · 배차 없음 · 출처: 배차 없음", pv["main"])
w.set("M.reserves = [ { date: '2026-12-22', time: '08:00', veh: '3329', status: '예약' } ];")
pv = w.val("morningPreview()")
check("미리보기 예약현황 연동 — 12/22(화) 06:20 · 08:00 예약 · 출처: 예약사항",
      pv["main"] == "12/22(화) 06:20 (+5분 간격·1시간) · 08:00 예약 · 출처: 예약사항", pv["main"])
w.set("M.reserves = []; calLeaveLabels = function (iso) { return iso === '2026-12-22' ? ['박대리 연차'] : []; };")
pv = w.val("morningPreview()")
check("내일이 박대리 연차 → 12/22(화) 알람 꺼짐 · 박대리 연차 · 출처: 달력 연차",
      pv["main"] == "12/22(화) 알람 꺼짐 · 박대리 연차 · 출처: 달력 연차", pv["main"])
w.set("calLeaveLabels = function (iso) { return []; };")

# 다음 알람(지금 이후) · 미리보기 10일
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')
na = w.val("morningNextAlarm()")
check("금 저녁 다음 알람 = 12/21(월) 07:20", na["date"] == "2026-12-21" and na["time"] == "07:20", na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 380;')
na = w.val("morningNextAlarm()")
check("월 06:20 이면 오늘 07:20 (아직 안 울림)", na["date"] == "2026-12-21" and na["time"] == "07:20", na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 439;')
na = w.val("morningNextAlarm()")
check("월 07:19 이면 오늘 07:20 예정", na["date"] == "2026-12-21", na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 440;')
na = w.val("morningNextAlarm()")
check("월 07:20 정각이면 오늘 알람은 지난 것 → 다음 날", na is not None and na["date"] != "2026-12-21", na)
w.set('window.__TODAY = "2026-12-21"; window.__NOWMIN = 1100; M.reserves = [ { date: "2026-12-23", time: "08:30", veh: "미정", status: "예약" } ];')
days = w.val("morningPreviewDays(4)")
check("10일 미리보기(4일) — 오늘·내일·모레(예약 출처)·목요일",
      len(days) == 4 and days[0]["isToday"] is True and days[2]["plan"]["time"] == "06:20"
      and days[2]["plan"]["srcLabel"] == "예약사항" and "출처: 예약사항" in days[2]["line"], days)
w.set("M.reserves = [];")

# ── 2. 알람 탭 설정 저장 (ds.morning.cfg.v1) ─────────────────────────────────
w.login("대리")
w.set("localStorage.removeItem('ds.morning.cfg.v1');")
c0 = w.val("morningCfg()")
check("설정 기본값 — 달력 연동 ON · 06:20/07:20/07:20 · 5분·60분 · 모서리 랜덤 ON",
      c0 == {"cal": True, "earlyMin": 380, "lateMin": 440, "noneMin": 440,
             "intervalMin": 5, "durationMin": 60, "randomCorner": True}, c0)
w.set("morningCfgSave_({ earlyMin: 350, lateMin: 400, noneMin: 390, intervalMin: 10, durationMin: 30, cal: false, randomCorner: false });")
c1 = w.val("morningCfg()")
check("morningCfgSave_ — 시각·간격·달력 연동·모서리 랜덤 저장",
      c1 == {"cal": False, "earlyMin": 350, "lateMin": 400, "noneMin": 390,
             "intervalMin": 10, "durationMin": 30, "randomCorner": False}, c1)
check("ds.morning.cfg.v1 에 JSON 으로 남는다", "earlyMin" in (w.val("localStorage.getItem('ds.morning.cfg.v1')") or ""))
w.set("morningCfgSave_({ intervalMin: 999, durationMin: 0, earlyMin: 2000 });")
c2 = w.val("morningCfg()")
check("잘못된 값(간격 999 · 시간 0 · 시각 2000)은 무시/보정", c2["intervalMin"] == 10 and c2["durationMin"] == 30 and c2["earlyMin"] == 350, c2)
w.set("localStorage.removeItem('ds.morning.cfg.v1');")
check("morningOffsets_(5,60) — 0,5,…,60 13개", w.val("morningOffsets_(5, 60)") == list(range(0, 61, 5)) and len(w.val("morningOffsets_(5, 60)")) == 13)
check("morningOffsets_(10,30) — [0,10,20,30]", w.val("morningOffsets_(10, 30)") == [0, 10, 20, 30])
check("morningOffsets_(0,-5) — 기본값 [0..60 step 5]", w.val("morningOffsets_(0, -5)") == list(range(0, 61, 5)))
check("morningRepeatTimes(380) — 06:25 … 07:20 (12개)",
      w.val("morningRepeatTimes(380)")[0] == "06:25" and w.val("morningRepeatTimes(380)")[-1] == "07:20"
      and len(w.val("morningRepeatTimes(380)")) == 12)
check("morningRepeatTimes(380, cfg 10분·30분) — 06:30·06:40·06:50",
      w.val("morningRepeatTimes(380, {intervalMin:10, durationMin:30})") == ["06:30", "06:40", "06:50"])
check("morningHmToMin_('06:20') = 380 · 잘못된 값 null",
      w.val("morningHmToMin_('06:20')") == 380 and w.val("morningHmToMin_('99:99')") is None)
check("morningRepeatTag_() 기본 (+5분 간격·1시간)", w.val("morningRepeatTag_()") == "(+5분 간격·1시간)")

# ── 2b. v2.1.18 요일별 알람 (복수 · 요일·시각 · 개별 ON/OFF) ────────────────────
w.login("대리")
w.set("localStorage.removeItem('ds.morning.list.v1'); window.__TODAY = '2026-12-22'; window.__NOWMIN = 600;")
check("요일별 알람 기본 — 빈 목록", w.val("morningList()") == [])
a1 = w.val("morningAlarmAdd_()")
check("알람 추가 — 07:00 · 월~금 · 켜짐",
      a1 is not None and a1["min"] == 420 and a1["days"] == [1, 2, 3, 4, 5] and a1["on"] is True, a1)
check("추가된 알람이 ds.morning.list.v1 에 저장",
      len(json.loads(w.val("localStorage.getItem('ds.morning.list.v1')"))) == 1)
w.set("morningAlarmDay_(morningList()[0].id, 3);")
check("요일 토글(수 추가) → [1,2,3,4,5] → 수 제거", w.val("morningList()[0].days") == [1, 2, 4, 5])
w.set("morningAlarmDay_(morningList()[0].id, 3);")
check("요일 토글(수 다시 추가) → [1,2,3,4,5]", w.val("morningList()[0].days") == [1, 2, 3, 4, 5])
w.set("morningAlarmTime_(morningList()[0].id, '06:30');")
check("시각 변경 06:30 (390분) · morningHHMM", w.val("morningList()[0].min") == 390 and w.val("morningHHMM(morningList()[0].min)") == "06:30")
check("시각 잘못된 값('99:99')은 무시", (w.set("morningAlarmTime_(morningList()[0].id, '99:99');"), w.val("morningList()[0].min") == 390)[1])
w.set("morningAlarmToggle_(morningList()[0].id);")
check("개별 ON/OFF — 끄면 on=false", w.val("morningList()[0].on") is False)
check("꺼진 알람은 다음 회차 없음(null)", w.val("morningCustomNext_(morningList()[0])") is None)
w.set("morningAlarmToggle_(morningList()[0].id);")
a2 = w.val("morningAlarmAdd_()")
w.set("morningAlarmTime_(morningList()[1].id, '22:10'); for (var __d = 1; __d <= 5; __d++) morningAlarmDay_(morningList()[1].id, __d); morningAlarmDay_(morningList()[1].id, 6); morningAlarmDay_(morningList()[1].id, 7);")
check("복수 알람 — 2개째 22:10 · 토일만", w.val("morningList().length") == 2
      and w.val("morningList()[1].min") == 1330 and w.val("morningList()[1].days") == [6, 7], w.val("morningList()[1]"))
check("morningListJson_ — 네이티브로 넘길 JSON(id·min·days·on)",
      w.val("JSON.parse(morningListJson_())[1]") == {"id": w.val("morningList()[1].id"), "min": 1330, "days": [6, 7], "on": True})
check("morningCustomNext_ — 화 10:00 기준 1번째(월~금 06:30)는 수 12/23 06:30",
      w.val("morningCustomNext_(morningList()[0])")["date"] == "2026-12-23"
      and w.val("morningCustomNext_(morningList()[0])")["time"] == "06:30")
check("morningNextCustom_ — 가장 이른 것 = 12/23 06:30",
      w.val("morningNextCustom_()")["date"] == "2026-12-23" and w.val("morningNextCustom_()")["min"] == 390)
w.set("morningAlarmToggle_(morningList()[0].id);")
check("1번째를 끄면 다음은 2번째(토 12/26 22:10)",
      w.val("morningNextCustom_()")["date"] == "2026-12-26" and w.val("morningNextCustom_()")["time"] == "22:10")
w.set("morningAlarmToggle_(morningList()[0].id);")
check("morningNextAnyLine_ — 요일별 알람(12/23 06:30)이 배차 연동(12/23 07:20)보다 이르면 요일별 알람 줄",
      w.val("morningNextAnyLine_(true)") == "12/23(수) 06:30 · 요일별 알람", w.val("morningNextAnyLine_(true)"))
check("morningAlarmDel_ — 1개 삭제", (w.set("morningAlarmDel_(morningList()[1].id);"), w.val("morningList().length") == 1)[1])
w.set("localStorage.removeItem('ds.morning.list.v1'); morningSync();")

# ── 3. 알람 탭 HTML · 대리 전용 표시 ──────────────────────────────────────────
check("HTML — 하단 탭에 대리 전용 알람 탭 버튼(#tabAlarm · data-t=alarm · hidden)",
      'id="tabAlarm" hidden' in SRC_HTML and 'data-act="tab" data-t="alarm"' in SRC_HTML and '>알람</button>' in SRC_HTML)
check("HTML — 알람 페이지 섹션(#pAlarm.page hidden)", '<section id="pAlarm" class="page" hidden></section>' in SRC_HTML)
check("HTML — ⏰ 알람 시트에 '알람 탭에서 설정하기' 버튼 · '오늘 알람 전체해제'",
      'data-act="tab" data-t="alarm">알람 탭에서 설정하기</button>' in SRC_HTML
      and 'id="ms_cancel_all" data-act="morningcancelall">오늘 알람 전체해제</button>' in SRC_HTML)
check("HTML — 5분 간격 1시간 반복 안내 문구", '기준 시각부터 5분 간격으로 1시간 동안 반복해 울립니다' in SRC_HTML)
check("HTML — 설정 줄에 '알람 탭 열기' 버튼", 'id="set_morning_tabrow"' in SRC_HTML and 'data-act="tab" data-t="alarm">알람 탭 열기</button>' in SRC_HTML)
check("CSS — 알람 탭 스타일(.alhero · .alcard · .alrow · .alp · .alsrc dispatch/reserve/calendar)",
      all(k in SRC_HTML for k in [".alhero{", ".alcard{", ".alrow{", ".alp{", ".alsrc.dispatch{", ".alsrc.reserve{", ".alsrc.calendar{"]))

# renderAlarm — 대리
w.login("대리")
w.set("window.__TODAY = '2026-12-21'; window.__NOWMIN = 500; M.byId = {}; M.reserves = [ { date: '2026-12-22', time: '08:00', veh: '3329', status: '예약' } ];")
w.set("M.loaded = true; renderAlarm();")
al = w.html("byId('pAlarm').innerHTML")
check("알람 탭 렌더 — 다음 알람(내일 12/22 06:20 · 예약사항) · 출처 표시",
      'id="al_next"' in al and '12/22(화) 06:20' in al and '출처: 예약사항' in al, al[:300])
check("알람 탭 렌더 — 오늘 상태 · 반복 안내(5분 간격 60분 총 13번)",
      'id="al_today"' in al and '5분 간격으로 60분 동안(총 13번)' in al, al[:400])
check("알람 탭 렌더 — 설정 입력(달력 연동 · 08/09/없음 시각 · 간격 · 시간 · 모서리 랜덤 · 알람음)",
      all(k in al for k in ['id="al_cal"', 'id="al_t8"', 'id="al_t9"', 'id="al_tnone"', 'id="al_itv"', 'id="al_dur"',
                            'id="al_rnd"', 'id="al_snd_sel"', 'id="al_cancel_all"', 'id="al_test_st"']), al[:600])
check("알람 탭 렌더 — 기본 시각 입력값 06:20 · 07:20 · 07:20",
      'id="al_t8" value="06:20"' in al and 'id="al_t9" value="07:20"' in al and 'id="al_tnone" value="07:20"' in al)
check("알람 탭 렌더 — 10일 미리보기에 배차/예약사항/달력 출처 칩",
      al.count('class="alp') >= 10 and '>예약사항</span>' in al and '>배차 없음</span>' in al, al.count('class="alp'))
check("알람 탭 렌더 — 테스트 10초·2분·5분 + 10분·20분 버튼",
      'data-sec="120">2분 뒤' in al and 'data-sec="300">5분 뒤' in al and 'data-sec="600">＋10분' in al and 'data-sec="1200">＋20분' in al)
w.set("morningFillSndSel_(byId('al_snd_sel'), 0);")
check("알람 탭 알람음 select 31개 옵션", w.html("byId('al_snd_sel').innerHTML").count('<option') == 31)

# v2.1.18 — 요일별 알람 UI (추가 · 요일 토글 · 시각 · ON/OFF · 삭제)
w.set("window.__TODAY = '2026-12-22'; window.__NOWMIN = 600; localStorage.removeItem('ds.morning.list.v1'); renderAlarm();")
al0 = w.html("byId('pAlarm').innerHTML")
check("요일별 알람 카드 — ＋ 알람 추가 · 빈 안내",
      '요일별 알람' in al0 and 'id="al_add"' in al0 and 'alc-empty' in al0, al0[:400])
w.set("window.__EL0 = { getAttribute: function () { return null; } }; onAction('alarmadd', window.__EL0); renderAlarm();")
al1 = w.html("byId('pAlarm').innerHTML")
check("＋ 알람 추가 → 시각 입력 · 월~금 켜짐 · 개별 ON/OFF · 삭제 버튼",
      'class="alc-time"' in al1 and 'value="07:00"' in al1 and al1.count('alc-day on') == 5
      and al1.count('data-act="alarmday"') == 7 and 'data-act="alarmtoggle"' in al1 and 'data-act="alarmdel"' in al1, al1[:400])
w.set("window.__EL1 = { getAttribute: function (k) { return k === 'data-id' ? morningList()[0].id : (k === 'data-d' ? '1' : null); } }; onAction('alarmtoggle', window.__EL1); renderAlarm();")
al2 = w.html("byId('pAlarm').innerHTML")
check("개별 ON/OFF 토글 → 꺼짐 버튼 · alc-item off", 'alc-item off' in al2 and '>꺼짐</button>' in al2, al2[:400])
w.set("onAction('alarmtoggle', window.__EL1); renderAlarm();")
w.set("onAction('alarmday', window.__EL1); renderAlarm();")
al3 = w.html("byId('pAlarm').innerHTML")
check("요일 토글(첫 요일) → 선택된 요일 4개", al3.count('alc-day on') == 4, al3.count('alc-day on'))
w.set("window.__EL2 = { getAttribute: function (k) { return k === 'data-id' ? morningList()[0].id : null; } }; onAction('alarmdel', window.__EL2); renderAlarm();")
check("삭제 버튼 → 목록 비움", w.val("morningList().length") == 0)
w.set("localStorage.removeItem('ds.morning.list.v1'); renderAlarm();")

# 설정을 바꾸면 토스트 + 저장
w.set("localStorage.removeItem('ds.morning.cfg.v1'); window.HnNative = undefined;")
w.set("onAction('morningcal');")
check("달력 연동 토글 → cal=false 저장 · 토스트", w.val("morningCfg().cal") is False and '달력 연동을 껐습니다' in w.val("byId('toast').textContent"))
w.set("onAction('morningcal');")
check("달력 연동 다시 켜짐", w.val("morningCfg().cal") is True)
w.set("onAction('morningrnd');")
check("전체해제 모서리 랜덤 토글 → false · 토스트", w.val("morningCfg().randomCorner") is False and '아래 가운데' in w.val("byId('toast').textContent"))
w.set("onAction('morningrnd'); localStorage.removeItem('ds.morning.cfg.v1');")

# 탭 표시 — 대리만 알람 탭이 보이고, 다른 직책은 숨김 + setTab 차단
w.login("대리")
w.set("renderTabs();")
check("대리 — 알람 탭 보임", w.val("byId('tabAlarm').hidden") is False)
w.set("setTab('alarm');")
check("대리 — setTab('alarm') → S.tab=alarm · pAlarm 보임", w.val("S.tab") == "alarm" and w.val("byId('pAlarm').hidden") is False)
for role in ["관리자", "김주임", "위주임", "팀장", "관제용", "센터장", ""]:
    w.login(role)
    w.set("renderTabs();")
    hid = w.val("byId('tabAlarm').hidden")
    w.set("setTab('alarm');")
    check("직책 '%s' — 알람 탭 숨김 · setTab('alarm') 막혀 bus" % (role or "(없음)"),
          hid is True and w.val("S.tab") == "bus", [hid, w.val("S.tab")])

# ── 4. 설정 줄 · ⏰ 알람 시트 — 대리 전용 · 알람음 · 테스트 ────────────────────
check("HTML — 설정 줄에 알람음 선택(#set_morning_snd_sel) + 10초/2분/5분 테스트",
      'id="set_morning_snd_sel"' in SRC_HTML and 'data-act="morningtest">10초 뒤 테스트</button>' in SRC_HTML
      and 'id="set_morning_test120" data-act="morningtest" data-sec="120">2분 뒤 테스트</button>' in SRC_HTML
      and 'id="set_morning_test300" data-act="morningtest" data-sec="300">5분 뒤 테스트</button>' in SRC_HTML)
for role in ["관리자", "김주임", "팀장", "관제용", ""]:
    w.login(role)
    w.set("window.HnNative = undefined; morningSync();")
    check("직책 '%s' — 3329 기상 알람 설정 줄 숨김" % (role or "(없음)"), w.val("byId('set_morning').hidden") is True)

w.login("대리")
w.set("window.HnNative = undefined; localStorage.removeItem('ds.morning.snd.v1'); morningSync();")
check("대리 — 설정 줄 보임 · 알람음 기본 0(폰 기본)", w.val("byId('set_morning').hidden") is False and w.val("morningSndId()") == 0)
check("알람음 목록 — 0. 폰 기본 알람음 + 1~30 (31개)",
      w.html("morningSndOptsHtml_()").count('<option') == 31
      and '<option value="0">0. 폰 기본 알람음</option>' in w.html("morningSndOptsHtml_()"))
w.set("morningSndSet(22);")
check("morningSndSet(22) — 저장·안내 문구", w.val("localStorage.getItem('ds.morning.snd.v1')") == '22'
      and '3초' in w.val("byId('al_snd_st').textContent"))
w.set("morningSndSet(7);")

# 앱 테스트 — 10초·2분·5분·10분·20분 · syncMorningConfig 동기화
w.set("""
window.__tma = []; window.__mor = []; window.__mcfg = '';
window.HnNative = {
  isNativeApp: function () { return true; }, appVersion: function () { return '2.1.17'; },
  playPreview: function (id) {}, vibratePattern: function (p) {},
  syncMorningConfig: function (j) { window.__mcfg = String(j); },
  syncMorningAlarm: function (on, date, time, reason) { window.__mor.push([on, date, time, reason]); },
  syncCustomAlarms: function (j) { window.__clist = String(j); },
  syncMorningSound: function (s) { window.__msnd = String(s); },
  testMorningAlarm: function (d, s) { window.__tma.push([d, s]); },
  cancelTodayMorningAlarms: function () { window.__cancelAll++; return true; }
};
window.__TODAY = '2026-12-18'; window.__NOWMIN = 1110; M.byId = {}; morningSync();
""")
check("hnNativeMorningSync — syncMorningConfig 로 설정 JSON 전달",
      'earlyMin' in w.val("window.__mcfg") and 'intervalMin' in w.val("window.__mcfg") and 'randomCorner' in w.val("window.__mcfg"), w.val("window.__mcfg"))
m0 = w.val("window.__mor[window.__mor.length - 1]")
check("대리 켜짐 syncMorningAlarm('1', 2026-12-21, 07:20, '배차 없음')",
      m0 == ["1", "2026-12-21", "07:20", "배차 없음"], m0)
check("syncMorningSound('7') 전달", w.val("window.__msnd") == '7')
check("syncCustomAlarms — 요일별 알람 목록 JSON 전달(기본 [])", w.val("window.__clist") == '[]', w.val("window.__clist"))
w.set("localStorage.setItem('ds.morning.list.v1', JSON.stringify([{id:'a1', min:390, days:[1,3,5], on:true}])); morningSync();")
check("syncCustomAlarms — 등록한 알람 JSON([{id:a1, min:390, days:[1,3,5], on:true}])",
      w.val("JSON.parse(window.__clist)") == [{"id": "a1", "min": 390, "days": [1, 3, 5], "on": True}], w.val("window.__clist"))
w.set("localStorage.removeItem('ds.morning.list.v1'); morningSync();")
w.set("morningTestTap('120'); morningTestTap('300'); morningTestTap(); morningTestTap('600'); morningTestTap('1200');")
check("테스트 호출 — 2분(120)·5분(300)·10초·10분(600)·20분(1200) 모두 HnNative.testMorningAlarm(sec, 7)",
      w.val("window.__tma") == [[120, 7], [300, 7], [10, 7], [600, 7], [1200, 7]], w.val("window.__tma"))
check("안내 문구 — 20분 뒤 테스트", '20분 뒤에 기상 알람이 울립니다' in w.val("byId('al_test_st').textContent"))
w.set("morningNotiSet(false);")
check("대리 꺼짐 — syncMorningAlarm('0', '', '', '')", w.val("window.__mor[window.__mor.length - 1]") == ["0", "", "", ""])
w.login("관리자"); w.set("morningSync();")
check("관리자 — syncMorningAlarm('0')", w.val("window.__mor[window.__mor.length - 1]")[0] == "0")
w.login("대리"); w.set("morningNotiSet(true);")
w.set("morningSndSet(0); localStorage.removeItem('ds.morning.cfg.v1');")

# 오늘 알람 전체해제
w.login("대리")
w.set("window.__cancelAll = 0; window.__cancelRet = true; window.HnNative = { isNativeApp: function () { return true; }, cancelTodayMorningAlarms: function () { window.__cancelAll++; return window.__cancelRet; } };")
w.set("morningCancelAllTap();")
check("오늘 알람 전체해제 — HnNative.cancelTodayMorningAlarms() 호출 · '모두 껐습니다' 안내",
      w.val("window.__cancelAll") == 1 and '모두 껐습니다' in w.val("byId('toast').textContent"))
w.set("window.__cancelRet = false; morningCancelAllTap();")
check("오늘 남은 알람 없음(false) — 안내", '오늘 남은 알람이 없습니다' in w.val("byId('toast').textContent"))
w.set("window.HnNative = undefined; morningCancelAllTap();")
check("웹 브라우저 — '앱에서만' 안내", '앱에서만' in w.val("byId('toast').textContent"))

# ── 5. Android 정적 검증 ─────────────────────────────────────────────────────
rule_kt = read(os.path.join(PKG, "MorningAlarmRule.kt"))
check("MorningAlarmRule.kt — TIME_EARLY 06:20 · TIME_LATE 07:20 · TIME_NONE 07:20",
      "TIME_EARLY = 6 * 60 + 20" in rule_kt and "TIME_LATE = 7 * 60 + 20" in rule_kt and "TIME_NONE = 7 * 60 + 20" in rule_kt)
check("MorningAlarmRule.kt — Config(calOn·earlyMin·lateMin·noneMin·intervalMin·durationMin·randomCorner) · sanitized",
      "data class Config(" in rule_kt and "val calOn: Boolean = true" in rule_kt and "val earlyMin: Int = TIME_EARLY" in rule_kt
      and "val intervalMin: Int = DEFAULT_INTERVAL_MIN" in rule_kt and "fun sanitized()" in rule_kt)
check("MorningAlarmRule.kt — offsetList(0..duration step interval) · 기본 5분·60분",
      "fun offsetList(" in rule_kt and "while (o <= dur)" in rule_kt and "DEFAULT_INTERVAL_MIN = 5" in rule_kt
      and "DEFAULT_DURATION_MIN = 60" in rule_kt)
check("MorningAlarmRule.kt — evaluate(date, holiday, leave, earliest3329, cfg, earliestReserve) · 예약 출처",
      "fun evaluate(" in rule_kt and "earliestReserve: Int? = null" in rule_kt and "fromReserve" in rule_kt
      and '"예약사항"' in rule_kt and '"배차"' in rule_kt)
check("MorningAlarmRule.kt — 08시대 → earlyMin · 09시대 이후 → lateMin · 없음 → noneMin(07:20)",
      "if (e <= 8 * 60 + 59)" in rule_kt and "return Plan(date, true, c.earlyMin" in rule_kt
      and "return Plan(date, true, c.lateMin" in rule_kt and 'return Plan(date, true, c.noneMin, hhmm(c.noneMin), "배차 없음", "none", "none", "배차 없음")' in rule_kt)
check("MorningAlarmRule.kt — 달력 연동 calOn 일 때만 주말·공휴일·연차 금지",
      "if (c.calOn)" in rule_kt and 'out.srcLabel' not in rule_kt and 'Plan(date, false, 0, "", "주말", "weekend", "calendar", "주말")' in rule_kt)
check("MorningAlarmRule.kt — v2.1.18 CustomAlarm · encode/decodeCustomList · customOccurrence",
      "data class CustomAlarm(" in rule_kt and "fun encodeCustomList(" in rule_kt and "fun decodeCustomList(" in rule_kt
      and "fun customOccurrence(" in rule_kt and "MAX_CUSTOM_ALARMS = 12" in rule_kt and "MAX_DURATION_MIN" in rule_kt)
check("MorningAlarmRule.kt — nextAlarm(cfg·reserveByDate) · soundIdOf · testDelaySec · 미국장 창",
      "reserveByDate: Map<String, Int> = emptyMap()" in rule_kt and "fun soundIdOf" in rule_kt and "fun testDelaySec" in rule_kt
      and "US_FROM_MIN = 8 * 60" in rule_kt and "fun usSleepDelayMs" in rule_kt)

mgr = read(os.path.join(PKG, "MorningAlarmManager.kt"))
check("MorningAlarmManager.kt — 반복 슬롯 요청코드 REQ_SLOT_BASE=7301 · EXTRA_SLOT · MAX_SLOTS=181",
      "const val REQ_SLOT_BASE = 7301" in mgr and "const val EXTRA_SLOT" in mgr and "const val MAX_SLOTS = MorningAlarmRule.MAX_DURATION_MIN + 1" in mgr)
check("MorningAlarmManager.kt — offsetList 로 슬롯마다 다른 요청코드 예약(slotPending · armed)",
      "fun slotPending(ctx: Context, slot: Int, offsetMin: Int)" in mgr and "REQ_SLOT_BASE + slot" in mgr
      and "for ((i, off) in offsets.withIndex())" in mgr and "slotPending(ctx, i, off)" in mgr)
check("MorningAlarmManager.kt — cancelAllSlots(추적 개수·기본 13개 취소) · 옛 REQ_ALARM_10/20 정리",
      "fun cancelAllSlots(" in mgr and "maxOf(tracked, 13)" in mgr and "fun cancelLegacy(" in mgr
      and "legacyFollowPending(ctx, 10)" in mgr and "legacyFollowPending(ctx, 20)" in mgr)
check("MorningAlarmManager.kt — afterFire(offset) 가 오늘 남은 슬롯이 있으면 유지 · 마지막 뒤에만 reschedule",
      "fun afterFire(" in mgr and "if (hasFutureSlotAfter(ctx, offsetMin, now)) return" in mgr
      and "fun hasActiveSlotsToday(" in mgr and "if (hasActiveSlotsToday(ctx, now) && date != now.toLocalDate())" in mgr)
check("MorningAlarmManager.kt — cancelTodayMorningAlarms(오늘 남은 슬롯 취소 → 내일부터 재예약)",
      "fun cancelTodayMorningAlarms(" in mgr and "cancelAllSlots(ctx)" in mgr and "plusDays(1).atStartOfDay(KST)" in mgr)
check("MorningAlarmManager.kt — scheduleTest · REQ_TEST 분리 · 정확 알람 폴백",
      "fun scheduleTest(" in mgr and "const val REQ_TEST = 7205" in mgr
      and "am.setAlarmClock(" in mgr and "canScheduleExactAlarms()" in mgr and "setAndAllowWhileIdle(" in mgr)
check("MorningAlarmManager.kt — v2.1.18 요일별 알람: REQ_CUSTOM_BASE=8000 · CUSTOM_STRIDE · scheduleCustom · afterFireCustom",
      "const val REQ_CUSTOM_BASE = 8000" in mgr and "const val CUSTOM_STRIDE = 200" in mgr
      and "fun scheduleCustom(ctx: Context" in mgr and "fun afterFireCustom(" in mgr
      and "fun cancelAllCustomSlots(" in mgr and "EXTRA_CUSTOM = \"morning_custom_idx\"" in mgr
      and "customPending(ctx, idx, i, off, a.minutes)" in mgr and "REQ_CUSTOM_BASE + idx * CUSTOM_STRIDE + i + 1" in mgr)
check("MorningAlarmManager.kt — 전체해제 시 요일별 알람도 오늘 건너뜀(KEY_MORNING_CSKIP) · 다음 날부터 재예약",
      "Prefs.KEY_MORNING_CSKIP" in mgr and "customToday" in mgr and "cancelAuto(ctx)" in mgr)

rec = read(os.path.join(PKG, "MorningAlarmReceiver.kt"))
check("MorningAlarmReceiver.kt — EXTRA_FOLLOW 간격 전달 · afterFire 호출 · 테스트 분리",
      "EXTRA_FOLLOW" in rec and "MorningAlarmManager.afterFire(context, offsetMin)" in rec
      and "ACTION_TEST" in rec and "MorningAlarmManager.afterFireCustom(context)" in rec
      and "EXTRA_CUSTOM" in rec and "acquire(15000L)" in rec)

svc = read(os.path.join(PKG, "MorningAlarmService.kt"))
check("MorningAlarmService.kt — 무제한 반복 · PARTIAL_WAKE_LOCK 무제한 · mediaPlayback",
      "MAX_RING_MS" not in svc and "setReferenceCounted(false)" in svc and "w.acquire()" in svc
      and "FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK" in svc and "mp.isLooping = true" in svc
      and "VibrationEffect.createWaveform(pattern, 0)" in svc)
check("MorningAlarmService.kt — 「알람 해제」는 지금 알람만(슬롯 유지) · 「전체해제」는 cancelTodayMorningAlarms",
      "ACTION_DISMISS" in svc and "ACTION_DISMISS_ALL" in svc and "MorningAlarmManager.cancelTodayMorningAlarms(this)" in svc
      and "MorningAlarmManager.reschedule(applicationContext)" not in svc)
check("MorningAlarmService.kt — 선택 알람음 반복(1~30 · 10 진동만 · 기본음 폴백)",
      "Prefs.morningSoundId(this)" in svc and "SoundSynth.playLoop(this, samples, AudioAttributes.USAGE_ALARM)" in svc
      and "R.raw.v21" in svc and "R.raw.v30" in svc and "if (snd == 10)" in svc)

act = read(os.path.join(PKG, "MorningAlarmActivity.kt"))
check("MorningAlarmActivity.kt — 전체해제 네 모서리 랜덤 배치(TOP/BOTTOM × START/END) · Random().nextInt(4)",
      "private fun placeDismissAll(randomCorner: Boolean)" in act and "Gravity.TOP or Gravity.START" in act
      and "Gravity.TOP or Gravity.END" in act and "Gravity.BOTTOM or Gravity.START" in act and "Gravity.BOTTOM or Gravity.END" in act
      and "Random().nextInt(gravities.size)" in act and "else Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL" in act)
check("MorningAlarmActivity.kt — 화면 꺼짐·잠금 대응 유지(setShowWhenLocked · setTurnScreenOn · requestDismissKeyguard)",
      "setShowWhenLocked(true)" in act and "setTurnScreenOn(true)" in act and "requestDismissKeyguard" in act
      and "FLAG_SHOW_WHEN_LOCKED" in act and "FLAG_KEEP_SCREEN_ON" in act)
check("MorningAlarmActivity.kt — 반복 안내 문구(간격·시간) · 기준 +N분 알람 · 전체해제 호출",
      "cfg.intervalMin}분 간격으로 ${cfg.durationMin}분 반복" in act and "기준 +${follow}분 알람" in act
      and "MorningAlarmService.dismissAll(this)" in act and "MorningAlarmService.dismiss(this)" in act)

lay = read(os.path.join(AND, "src", "main", "res", "layout", "activity_morning.xml"))
check("activity_morning.xml — FrameLayout 루트 · 가운데 알람 해제(match_parent·64dp) · 모서리 전체해제(wrap_content)",
      "<FrameLayout" in lay and 'android:id="@+id/morningRoot"' in lay
      and 'android:id="@+id/morningDismiss"' in lay and 'android:layout_width="match_parent"' in lay
      and 'android:id="@+id/morningDismissAll"' in lay and 'android:text="전체해제"' in lay
      and 'android:layout_gravity="top|end"' in lay and 'android:id="@+id/morningFollowNote"' in lay)

notif = read(os.path.join(PKG, "Notifier.kt"))
check("Notifier.kt — 알람 알림 「전체해제」 액션 · 반복 간격·시간 문구 · 전체화면",
      'addAction(0, "알람 해제", dismiss)' in notif and 'addAction(0, "전체해제", dismissAll)' in notif
      and "cfg.intervalMin}분 간격 ${cfg.durationMin}분 반복" in notif and "setFullScreenIntent(" in notif
      and "NoticeRule.titleBody(text)" in notif)

nb = read(os.path.join(PKG, "NativeBridge.kt"))
check("NativeBridge.kt — syncMorningConfig(json) · JSONObject 파싱 · Prefs.saveMorningConfig",
      "fun syncMorningConfig(json: String?)" in nb and "JSONObject" in nb and "Prefs.saveMorningConfig" in nb
      and 'o.optBoolean("cal"' in nb and 'o.optInt("intervalMin"' in nb and 'o.optBoolean("randomCorner"' in nb)
check("NativeBridge.kt — syncMorningAlarm · syncMorningSound · testMorningAlarm · cancelTodayMorningAlarms",
      "fun syncMorningAlarm(" in nb and "fun syncMorningSound(" in nb and "fun testMorningAlarm(delaySec: Int, soundId: Int)" in nb
      and "fun cancelTodayMorningAlarms(): Boolean" in nb)
check("NativeBridge.kt — v2.1.18 syncCustomAlarms(json) · JSONArray 파싱 · Prefs.saveMorningCustomList · scheduleCustom",
      "fun syncCustomAlarms(json: String?)" in nb and "JSONArray" in nb and "Prefs.saveMorningCustomList" in nb
      and "MorningAlarmManager.scheduleCustom(ctx)" in nb and 'o.optInt("min"' in nb and 'o.optJSONArray("days")' in nb)

prefs = read(os.path.join(PKG, "Prefs.kt"))
check("Prefs.kt — v2.1.17 설정 키·슬롯 상태 키 · morningConfig/saveMorningConfig",
      all(k in prefs for k in ["KEY_MORNING_CAL", "KEY_MORNING_T8", "KEY_MORNING_T9", "KEY_MORNING_TNONE",
                                "KEY_MORNING_ITV", "KEY_MORNING_DUR", "KEY_MORNING_RND",
                                "KEY_MORNING_ADATE", "KEY_MORNING_AMIN", "KEY_MORNING_SLOTN"])
      and "fun morningConfig(p: SharedPreferences)" in prefs and "fun saveMorningConfig(" in prefs)
check("Prefs.kt — v2.1.18 요일별 알람 키(KEY_MORNING_LIST · CSKIP · CARMED) · morningCustomList/saveMorningCustomList",
      "KEY_MORNING_LIST" in prefs and "KEY_MORNING_CSKIP" in prefs and "KEY_MORNING_CARMED_PREFIX" in prefs
      and "fun morningCustomList(p: SharedPreferences)" in prefs and "fun saveMorningCustomList(" in prefs)

dm = read(os.path.join(PKG, "DispatchMonitorService.kt"))
check("DispatchMonitorService.kt — 예약현황(?action=reserve) 읽기 · 3329/미정 · 취소 제외",
      "reserveEarliestMap(" in dm and 'ApiClient.get("reserve"' in dm and 'veh != "미정"' in dm
      and "status.contains(\"취소\")" in dm and "ReminderRule.timeMinutes(r.optString(\"time\"" in dm)
check("DispatchMonitorService.kt — 설정(morningConfig)으로 평가 · 배차+예약 합쳐 earliest · 활성 슬롯 보호",
      "val cfg = Prefs.morningConfig(p)" in dm and "MorningAlarmRule.evaluate(d, hol, lv.isNotEmpty(), e, cfg, r)" in dm
      and "val r = reserves[iso] ?: -1" in dm and "hasActiveSlotsToday(this, now)" in dm
      and "maybeRefreshMorningAlarm(p, auth, ver, dev, tabs, now)" in dm)
check("DispatchMonitorService.kt — v2.1.18 요일별 알람도 다시 잡는다(scheduleCustom)",
      "MorningAlarmManager.cancelAuto(this)" in dm and "MorningAlarmManager.scheduleCustom(this, now)" in dm)

mani = read(os.path.join(AND, "src", "main", "AndroidManifest.xml"))
check("매니페스트 — 기상 알람 권한·서비스·리시버·액티비티 유지",
      "SCHEDULE_EXACT_ALARM" in mani and "USE_FULL_SCREEN_INTENT" in mani and "FOREGROUND_SERVICE_MEDIA_PLAYBACK" in mani
      and 'android:name=".MorningAlarmService"' in mani and 'android:name=".MorningAlarmReceiver"' in mani
      and 'android:name=".MorningAlarmActivity"' in mani)

gradle = read(os.path.join(AND, "build.gradle.kts"))
check("build.gradle.kts — versionName 2.1.18 · versionCode 22",
      'versionName = "2.1.18"' in gradle and "versionCode = 22" in gradle)

kt_test = read(os.path.join(AND, "src", "test", "java", "io", "github", "hn_puls", "app", "MorningAlarmRuleTest.kt"))
check("MorningAlarmRuleTest.kt — v2.1.17 케이스 포함(08시대·예약·설정·반복·달력 연동)",
      all(k in kt_test for k in ["dispatchInEightAmStartsAt0620", "dispatchAtNineOrLaterStartsAt0720",
                                  "noDispatchStartsAt0720", "tuesdayEightAmStartsAt0620AndNineOrLaterAt0720",
                                  "reservationAloneSetsAlarmAndMarksSource", "configChangesTimesRepeatAndCalendarLink",
                                  "repeatOffsetsEveryFiveMinutesForOneHour", "weekendHolidayAndLeaveAreOff",
                                  "nextAlarmSkipsWeekendHolidayAndLeave"]))
check("MorningAlarmRuleTest.kt — v2.1.18 요일별 알람 케이스(customAlarmsWeekdayTimeMultipleOnOff)",
      "customAlarmsWeekdayTimeMultipleOnOff" in kt_test)
# ── 6. 버전 ────────────────────────────────────────────────────────────────
check("웹 버전 — sw v111 · build.json 일치", w.val("HN_SW") == "hn-puls-shell-v111"
      and "var CACHE = 'hn-puls-shell-v111';" in SW_JS and BUILD_JSON.get("sw") == "hn-puls-shell-v111"
      and BUILD_JSON.get("build") == w.val("HN_BUILD"), BUILD_JSON)
check("build.json apk 는 v2.1.17(현재) 또는 v2.1.18(빌드 완료)", BUILD_JSON.get("apk") in ("v2.1.17", "v2.1.18"), BUILD_JSON)

sys.exit(W.report())
