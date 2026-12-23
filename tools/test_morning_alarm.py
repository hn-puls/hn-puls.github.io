#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⏰ 3329 박대리 기상 알람 · 알람 탭 · 요일별 알람 · 08:00 증시 알림 · v112 시험

    python3 tools/test_morning_alarm.py

  · v112 — chris: "8시배차9시배차 이런거 없애라고 / 달력연동만 있으면되"
      웹 morningRuleFor / morningPlanFor / morningNextAlarm / morningPreview 는 늘 꺼짐(배차 연동 알람 없음).
      08시대·09시대·배차 없음 배차 연동 알람(배차 탭·예약현황·출처)을 완전히 없앴다.
  · v2.1.17 알람 탭(#pAlarm · #tabAlarm, 대리 직책 전용) — 설정 저장(ds.morning.cfg.v1) ·
      v112: 배차 연동 알람 카드(08/09/없음 시각·반복 간격·총 시간·모서리 랜덤·알람음)·배차 연동 10일 미리보기 카드 삭제,
      요일별·시간별 알람(최대 12개) + 달력 연동(박대리 연차 · 공휴일 자동 제외) 토글 + 다음 알람 한 줄 + 시험 알람만.
  · NativeBridge.syncMorningConfig + syncMorningAlarm + syncCustomAlarms + syncAlarmSkipDays 동기화
  · v2.1.18 요일별 알람 — 월~일 요일·시각·알람별 ON/OFF · 복수 등록 · 삭제 · 다음 회차 계산
  · Android v2.1.19 (versionCode 23) 정적 검증 — evaluate 꺼짐 · applyWebPlan/reschedule/afterFire/MonitorService
    는 cancelAuto 후 scheduleCustom 만 · Receiver 는 옛 정규 슬롯 무시 · 배차 연동 슬롯 미발동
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


# ── 1. 웹 — 배차 연동 알람 완전 비활성 (v112) ────────────────────────────────
w = W.Web("index.html")
w.set('window.__TODAY = "2026-12-18"; window.__NOWMIN = 1110;')


def rule(iso, hol="", leave=False, e=-1, cfg=None, rsv=-1):
    return w.val("morningRuleFor(%s, %s, %s, %d, %s, %d)" % (
        json.dumps(iso), json.dumps(hol), "true" if leave else "false", e,
        json.dumps(cfg) if cfg is not None else "undefined", rsv))


for iso, hol, leave, e, rsv in [
    ("2026-12-21", "", False, 8 * 60 + 10, -1),     # 08시대 배차
    ("2026-12-21", "", False, 9 * 60, -1),          # 09시대 배차
    ("2026-12-21", "", False, 10 * 60, -1),         # 10시대 배차
    ("2026-12-21", "", False, -1, -1),              # 배차 없음 평일
    ("2026-12-22", "", False, 8 * 60 + 40, -1),     # 화요일 08시대
    ("2027-01-06", "", False, -1, 8 * 60),          # 예약현황 예약만
    ("2026-12-25", "크리스마스", False, 8 * 60, -1),
    ("2026-12-22", "", True, 8 * 60, -1),
    ("2026-12-19", "", False, 8 * 60, -1),          # 토요일
]:
    p = rule(iso, hol, leave, e, None, rsv)
    check("배차 연동 알람 꺼짐 — %s e=%s rsv=%s" % (iso, e, rsv),
          p["on"] is False and p["time"] == "" and p["min"] == 0
          and p["reason"] == "배차 연동 알람 없음" and p["code"] == "off", p)

cfg_on = {"cal": True, "earlyMin": 350, "lateMin": 420, "noneMin": 390, "intervalMin": 10, "durationMin": 30, "randomCorner": False}
cfg_off = {"cal": False, "earlyMin": 380, "lateMin": 440, "noneMin": 440, "intervalMin": 5, "durationMin": 60, "randomCorner": True}
for c in [cfg_on, cfg_off]:
    p = rule("2026-12-21", "", False, 8 * 60, c)
    check("설정 시각·달력 연동과 무관하게 배차 연동 알람은 꺼짐(cal=%s)" % c["cal"],
          p["on"] is False and p["code"] == "off", p)

w.set("M.byId = { '2026-12-22': { vehicles: [ { no: '3329', runs: [ { time: '08:20', cancel: false } ] } ] } };"
      "M.reserves = [ { date: '2026-12-23', time: '08:10', veh: '미정', status: '예약' } ];")
check("morningPlanFor — 배차·예약이 있어도 꺼짐", w.val("morningPlanFor('2026-12-22')")["on"] is False
      and w.val("morningPlanFor('2026-12-23')")["on"] is False)
check("morningNextAlarm — 배차 연동 다음 알람 없음(null)", w.val("morningNextAlarm()") is None)
pv = w.val("morningPreview()")
check("morningPreview — 배차 연동 알람 없음 문구", pv["main"] == "12/19(토) 알람 꺼짐 · 배차 연동 알람 없음", pv["main"])
days = w.val("morningPreviewDays(4)")
check("morningPreviewDays — 모두 꺼짐(code off)", len(days) == 4 and all(d["plan"]["on"] is False and d["plan"]["code"] == "off" for d in days))
w.set("M.byId = {}; M.reserves = [];")

# ── 2. 알람 설정 저장 (ds.morning.cfg.v1) ────────────────────────────────────
w.login("대리")
w.set("localStorage.removeItem('ds.morning.cfg.v1');")
c0 = w.val("morningCfg()")
check("설정 기본값 — 달력 연동 ON · 5분·60분 · 모서리 랜덤 ON",
      c0 == {"cal": True, "earlyMin": 380, "lateMin": 440, "noneMin": 440,
             "intervalMin": 5, "durationMin": 60, "randomCorner": True}, c0)
w.set("morningCfgSave_({ earlyMin: 350, lateMin: 400, noneMin: 390, intervalMin: 10, durationMin: 30, cal: false, randomCorner: false });")
c1 = w.val("morningCfg()")
check("morningCfgSave_ — 시각·간격·달력 연동·모서리 랜덤 저장(옛 값 호환)",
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
check("요일별 알람 없을 때 다음 알람 한 줄 — 요일별 알람 없음", w.val("morningNextLine_(true)") == "요일별 알람 없음")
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
check("morningNextAnyLine_ — 요일별 알람만(12/23 06:30 · 요일별 알람)",
      w.val("morningNextAnyLine_(true)") == "12/23(수) 06:30 · 요일별 알람", w.val("morningNextAnyLine_(true)"))
check("morningNextLine_(false) — 꺼짐 · 켜면 12/23(수) 06:30",
      w.val("morningNextLine_(false)") == "알람 꺼짐 · 켜면 12/23(수) 06:30", w.val("morningNextLine_(false)"))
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
check("HTML — 설정 줄에 '알람 탭 열기' 버튼 · 요일·시간별 알람 안내",
      'id="set_morning_tabrow"' in SRC_HTML and 'data-act="tab" data-t="alarm">알람 탭 열기</button>' in SRC_HTML
      and '요일·시간별 알람과 달력 연동은 알람 탭에서 바꿉니다' in SRC_HTML)
check("HTML — 알람 시트 기상 알람 설명(요일·시간별 알람 · 달력 연동)", '요일·시간별 알람으로 깨웁니다 · 달력 연동: 박대리 연차 · 공휴일 제외' in SRC_HTML)
check("HTML — 08시대/09시대/배차 없음 배차 연동 알람 문구·입력이 없다",
      all(k not in SRC_HTML for k in ['id="al_t8"', 'id="al_t9"', 'id="al_tnone"', 'id="al_rnd"',
                                      'id="al_itv"', 'id="al_dur"', 'id="al_snd_sel"',
                                      '>배차 연동 알람<', '>배차 연동 앞으로 10일<']))
check("CSS — 알람 탭 스타일(.alhero · .alcard · .alrow · .alc-list · .alc-day)",
      all(k in SRC_HTML for k in [".alhero{", ".alcard{", ".alrow{", ".alc-list{", ".alc-day{", ".alc-day.on{"]))

# renderAlarm — 대리
w.login("대리")
w.set("window.__TODAY = '2026-12-21'; window.__NOWMIN = 500; M.byId = {}; M.reserves = []; localStorage.removeItem('ds.morning.list.v1'); M.loaded = true; renderAlarm();")
al = w.html("byId('pAlarm').innerHTML")
check("알람 탭 렌더 — 다음 알람 한 줄(id=al_next) · 켜짐 버튼 · 반복 안내(5분 간격 60분 총 13번)",
      'id="al_next"' in al and '요일별 알람 없음' in al and 'id="al_on"' in al
      and '5분 간격으로 60분 동안(총 13번)' in al, al[:400])
check("알람 탭 렌더 — 요일별 알람 + 달력 연동 토글(al_cal · al_calnote) + 추가 버튼",
      '요일별 알람' in al and 'id="al_cal"' in al and 'id="al_calnote"' in al
      and '박대리 연차 · 공휴일 자동 제외' in al and 'id="al_add"' in al and 'alc-empty' in al, al[:600])
check("알람 탭 렌더 — 배차 연동 알람 카드·10일 미리보기·08/09/없음 시각·반복/모서리/알람음 설정 없음",
      all(k not in al for k in ['배차 연동 알람', '배차 연동 앞으로 10일', 'id="al_t8"', 'id="al_t9"',
                                'id="al_tnone"', 'id="al_itv"', 'id="al_dur"', 'id="al_rnd"',
                                'id="al_snd_sel"', 'id="al_today"', 'class="alp']), al[:600])
check("알람 탭 렌더 — 시험 10초·2분·5분 + 10분·20분 버튼",
      'data-sec="120">2분 뒤' in al and 'data-sec="300">5분 뒤' in al and 'data-sec="600">＋10분' in al and 'data-sec="1200">＋20분' in al)
w.set("onAction('morningcal'); renderAlarm();")
check("알람 탭 — 달력 연동 토글 끄면 꺼짐 표시(al_cal) · 알림 문구 없음",
      'id="al_cal" data-act="morningcal">꺼짐</button>' in w.html("byId('pAlarm').innerHTML"))
w.set("onAction('morningcal'); renderAlarm();")
check("알람 탭 — 달력 연동 다시 켜짐", 'id="al_cal" data-act="morningcal">켜짐</button>' in w.html("byId('pAlarm').innerHTML"))

# v2.1.18 — 요일별 알람 UI (추가 · 요일 토글 · 시각 · ON/OFF · 삭제)
w.set("window.__TODAY = '2026-12-22'; window.__NOWMIN = 500; localStorage.removeItem('ds.morning.list.v1'); renderAlarm();")
w.set("window.__EL0 = { getAttribute: function () { return null; } }; onAction('alarmadd', window.__EL0); renderAlarm();")
al1 = w.html("byId('pAlarm').innerHTML")
check("＋ 알람 추가 → 시각 입력 · 월~금 켜짐 · 개별 ON/OFF · 삭제 버튼",
      'class="alc-time"' in al1 and 'value="07:00"' in al1 and al1.count('alc-day on') == 5
      and al1.count('data-act="alarmday"') == 7 and 'data-act="alarmtoggle"' in al1 and 'data-act="alarmdel"' in al1, al1[:400])
check("＋ 알람 추가 후 다음 알람 한 줄 — 12/23(수) 07:00(오늘 화 08:20 지났음)", '12/23(수) 07:00 · 요일별 알람' in al1, al1[:300])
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
check("전체해제 모서리 랜덤 토글(옛 동작 호환) → false · 토스트", w.val("morningCfg().randomCorner") is False and '아래 가운데' in w.val("byId('toast').textContent"))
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
w.set("window.HnNative = undefined; localStorage.removeItem('ds.morning.snd.v1'); localStorage.removeItem('ds.morning.list.v1'); morningSync();")
check("대리 — 설정 줄 보임 · 알람음 기본 0(폰 기본) · 요일별 알람 없으면 안내",
      w.val("byId('set_morning').hidden") is False and w.val("morningSndId()") == 0
      and w.val("byId('set_morning_st').textContent") == "요일별 알람 없음", w.val("byId('set_morning_st').textContent"))
check("알람음 목록 — 0. 폰 기본 알람음 + 1~30 (31개)",
      w.html("morningSndOptsHtml_()").count('<option') == 31
      and '<option value="0">0. 폰 기본 알람음</option>' in w.html("morningSndOptsHtml_()"))
w.set("morningSndSet(22);")
check("morningSndSet(22) — 저장·안내 문구(설정 줄)", w.val("localStorage.getItem('ds.morning.snd.v1')") == '22'
      and '3초' in w.val("byId('set_morning_snd_st').textContent"))
w.set("morningSndSet(7);")

# 앱 테스트 — 10초·2분·5분·10분·20분 · syncMorningConfig 동기화
w.set("""
localStorage.removeItem('ds.morning.list.v1');
window.__tma = []; window.__mor = []; window.__mcfg = ''; window.__clist = ''; window.__skip = '';
window.HnNative = {
  isNativeApp: function () { return true; }, appVersion: function () { return '2.1.19'; },
  playPreview: function (id) {}, vibratePattern: function (p) {},
  syncMorningConfig: function (j) { window.__mcfg = String(j); },
  syncMorningAlarm: function (on, date, time, reason) { window.__mor.push([on, date, time, reason]); },
  syncCustomAlarms: function (j) { window.__clist = String(j); },
  syncAlarmSkipDays: function (j) { window.__skip = String(j); },
  syncMorningSound: function (s) { window.__msnd = String(s); },
  testMorningAlarm: function (d, s) { window.__tma.push([d, s]); },
  cancelTodayMorningAlarms: function () { window.__cancelAll++; return true; }
};
window.__TODAY = '2026-12-18'; window.__NOWMIN = 1110; M.byId = {}; M.reserves = []; morningSync();
""")
check("hnNativeMorningSync — syncMorningConfig 로 설정 JSON 전달",
      'earlyMin' in w.val("window.__mcfg") and 'intervalMin' in w.val("window.__mcfg") and 'randomCorner' in w.val("window.__mcfg"), w.val("window.__mcfg"))
m0 = w.val("window.__mor[window.__mor.length - 1]")
check("요일별 알람 없을 때 — syncMorningAlarm('1', '', '', '') (배차 연동 다음 알람 없음)",
      m0 == ["1", "", "", ""], m0)
check("syncMorningSound('7') 전달", w.val("window.__msnd") == '7')
check("syncCustomAlarms — 요일별 알람 목록 JSON 전달(기본 [])", w.val("window.__clist") == '[]', w.val("window.__clist"))
w.set("localStorage.setItem('ds.morning.list.v1', JSON.stringify([{id:'a1', min:390, days:[1,3,5], on:true}])); morningSync();")
check("syncCustomAlarms — 등록한 알람 JSON([{id:a1, min:390, days:[1,3,5], on:true}])",
      w.val("JSON.parse(window.__clist)") == [{"id": "a1", "min": 390, "days": [1, 3, 5], "on": True}], w.val("window.__clist"))
m1 = w.val("window.__mor[window.__mor.length - 1]")
check("대리 켜짐 syncMorningAlarm — 다음 요일별 알람(12/21 월 06:30 · 요일별 알람)",
      m1 == ["1", "2026-12-21", "06:30", "요일별 알람"], m1)
check("설정 줄 다음 알람 문구 — 12/21(월) 06:30 · 요일별 알람",
      w.val("byId('set_morning_st').textContent") == "12/21(월) 06:30 · 요일별 알람", w.val("byId('set_morning_st').textContent"))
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
check("MorningAlarmRule.kt — TIME_EARLY 06:20 · TIME_LATE 07:20 · TIME_NONE 07:20 (옛 상수 호환)",
      "TIME_EARLY = 6 * 60 + 20" in rule_kt and "TIME_LATE = 7 * 60 + 20" in rule_kt and "TIME_NONE = 7 * 60 + 20" in rule_kt)
check("MorningAlarmRule.kt — Config(calOn·earlyMin·lateMin·noneMin·intervalMin·durationMin·randomCorner) · sanitized",
      "data class Config(" in rule_kt and "val calOn: Boolean = true" in rule_kt and "val earlyMin: Int = TIME_EARLY" in rule_kt
      and "val intervalMin: Int = DEFAULT_INTERVAL_MIN" in rule_kt and "fun sanitized()" in rule_kt)
check("MorningAlarmRule.kt — offsetList(0..duration step interval) · 기본 5분·60분",
      "fun offsetList(" in rule_kt and "while (o <= dur)" in rule_kt and "DEFAULT_INTERVAL_MIN = 5" in rule_kt
      and "DEFAULT_DURATION_MIN = 60" in rule_kt)
ev_body = rule_kt.split("fun evaluate(")[1].split("fun nextAlarm(")[0].split("): Plan {")[1]
check("MorningAlarmRule.kt — v112 evaluate 는 늘 꺼짐(배차 연동 알람 없음 · code off)",
      'Plan(date, false, 0, "", "배차 연동 알람 없음", "off", "none", "")' in ev_body
      and "dispatch8" not in rule_kt and "dispatch9" not in rule_kt and "c.earlyMin" not in ev_body
      and "earliestReserve" not in ev_body and "earliest3329" not in ev_body)
check("MorningAlarmRule.kt — v2.1.18 CustomAlarm · encode/decodeCustomList · customOccurrence",
      "data class CustomAlarm(" in rule_kt and "fun encodeCustomList(" in rule_kt and "fun decodeCustomList(" in rule_kt
      and "fun customOccurrence(" in rule_kt and "MAX_CUSTOM_ALARMS = 12" in rule_kt and "MAX_DURATION_MIN" in rule_kt)
check("MorningAlarmRule.kt — v111 customSkipDays(달력 연동 · 공휴일 · 박대리 연차 · webSkip)",
      "fun customSkipDays(" in rule_kt and "if (!calOn) return emptySet()" in rule_kt
      and "out.addAll(holidays.keys)" in rule_kt and "out.addAll(leaveDates)" in rule_kt and "out.addAll(webSkip)" in rule_kt)
check("MorningAlarmRule.kt — nextAlarm(cfg·reserveByDate) · soundIdOf · testDelaySec · 미국장 창",
      "reserveByDate: Map<String, Int> = emptyMap()" in rule_kt and "fun soundIdOf" in rule_kt and "fun testDelaySec" in rule_kt
      and "US_FROM_MIN = 8 * 60" in rule_kt and "fun usSleepDelayMs" in rule_kt)

mgr = read(os.path.join(PKG, "MorningAlarmManager.kt"))
check("MorningAlarmManager.kt — 요청코드 REQ_SLOT_BASE=7301 · EXTRA_SLOT · MAX_SLOTS=181 (옛 슬롯 정리용)",
      "const val REQ_SLOT_BASE = 7301" in mgr and "const val EXTRA_SLOT" in mgr and "const val MAX_SLOTS = MorningAlarmRule.MAX_DURATION_MIN + 1" in mgr)
check("MorningAlarmManager.kt — v112 applyWebPlan 은 on·직책만 보고 cancelAuto 후 scheduleCustom (날짜·시각 무시)",
      "fun applyWebPlan(ctx: Context, on: Boolean, date: String, time: String, reason: String)" in mgr
      and "if (!on || !MorningAlarmRule.isDaeri(role)) { cancel(ctx); return }" in mgr
      and "val now = ZonedDateTime.now(KST)\n            cancelAuto(ctx)\n            scheduleCustom(ctx, now)" in mgr
      and "armPlan(ctx, d, m" not in mgr and "MorningAlarmRule.parseHm(time)" not in mgr)
check("MorningAlarmManager.kt — v112 reschedule 은 cancelAuto + scheduleCustom 만 (배차 연동 nextAlarm 없음)",
      "fun reschedule(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): MorningAlarmRule.Plan?" in mgr
      and "MorningAlarmRule.nextAlarm(" not in mgr
      and "cancelAuto(ctx)\n            scheduleCustom(ctx, now)\n            return null" in mgr)
check("MorningAlarmManager.kt — v112 schedule(plan·at) 은 옛 배차 슬롯만 취소(예약 안 함)",
      "fun schedule(ctx: Context, plan: MorningAlarmRule.Plan) {\n        try { cancelAuto(ctx) } catch (e: Exception) {}\n    }" in mgr
      and "fun schedule(ctx: Context, at: ZonedDateTime) {\n        try { cancelAuto(ctx) } catch (e: Exception) {}\n    }" in mgr)
check("MorningAlarmManager.kt — v112 afterFire 도 cancelAuto + scheduleCustom (옛 정규 슬롯 미발동)",
      "fun afterFire(ctx: Context, offsetMin: Int, now: ZonedDateTime = ZonedDateTime.now(KST)) {\n        try {\n            cancelAuto(ctx)\n            scheduleCustom(ctx, now)" in mgr
      and "hasFutureSlotAfter(ctx, offsetMin, now)" not in mgr.split("fun afterFire(")[1].split("fun afterFireCustom")[0])
check("MorningAlarmManager.kt — cancelAllSlots(기본 13개 취소) · 옛 REQ_ALARM_10/20 정리", "fun cancelAllSlots(" in mgr
      and "maxOf(tracked, 13)" in mgr and "fun cancelLegacy(" in mgr
      and "legacyFollowPending(ctx, 10)" in mgr and "legacyFollowPending(ctx, 20)" in mgr)
check("MorningAlarmManager.kt — cancelTodayMorningAlarms(요일별 알람만 · 오늘 건너뜀 · 다음 날부터 재예약)",
      "fun cancelTodayMorningAlarms(" in mgr and "if (!customToday) return false" in mgr
      and "Prefs.KEY_MORNING_CSKIP" in mgr and "cancelAllCustomSlots(ctx)" in mgr
      and "plusDays(1).atStartOfDay(KST)" in mgr and "if (ad != today" not in mgr)
check("MorningAlarmManager.kt — scheduleTest · REQ_TEST 분리 · 정확 알람 폴백",
      "fun scheduleTest(" in mgr and "const val REQ_TEST = 7205" in mgr
      and "am.setAlarmClock(" in mgr and "canScheduleExactAlarms()" in mgr and "setAndAllowWhileIdle(" in mgr)
check("MorningAlarmManager.kt — v2.1.18 요일별 알람: REQ_CUSTOM_BASE=8000 · CUSTOM_STRIDE · scheduleCustom · afterFireCustom",
      "const val REQ_CUSTOM_BASE = 8000" in mgr and "const val CUSTOM_STRIDE = 200" in mgr
      and "fun scheduleCustom(ctx: Context" in mgr and "fun afterFireCustom(" in mgr
      and "fun cancelAllCustomSlots(" in mgr and "EXTRA_CUSTOM = \"morning_custom_idx\"" in mgr
      and "customPending(ctx, idx, i, off, a.minutes)" in mgr and "REQ_CUSTOM_BASE + idx * CUSTOM_STRIDE + i + 1" in mgr)
check("MorningAlarmManager.kt — v111 scheduleCustom 이 customSkipDays 를 넘긴다(skipDays · 박대리 연차·공휴일만)",
      "MorningAlarmRule.customSkipDays(" in mgr
      and "cfg.calOn, Prefs.holidays(p), Prefs.morningLeave(p), Prefs.morningAlarmSkipDays(p)" in mgr
      and "MorningAlarmRule.customOccurrence(a, now, lastOff, skip, skipDays)" in mgr)

rec = read(os.path.join(PKG, "MorningAlarmReceiver.kt"))
rec_legacy = rec.split("if (!isTest && customIdx < 0)")[1].split("val lab = a.dayLabel()")[0] if "if (!isTest && customIdx < 0)" in rec else ""
check("MorningAlarmReceiver.kt — v112 옛 정규 슬롯(EXTRA_CUSTOM 없음)은 울리지 않고 cancelAuto + scheduleCustom 후 return",
      "if (!isTest && customIdx < 0)" in rec and "MorningAlarmManager.cancelAuto(context)" in rec_legacy
      and "MorningAlarmManager.scheduleCustom(context)" in rec_legacy and "return" in rec_legacy
      and rec.index("if (!isTest && customIdx < 0)") < rec.index("MorningAlarmService.start("))
check("MorningAlarmReceiver.kt — EXTRA_FOLLOW 간격 전달 · afterFireCustom 호출 · 테스트 분리 · WakeLock",
      "EXTRA_FOLLOW" in rec and "MorningAlarmManager.afterFireCustom(context)" in rec
      and "ACTION_TEST" in rec and "EXTRA_CUSTOM" in rec and "acquire(15000L)" in rec)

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
check("NativeBridge.kt — v111 syncAlarmSkipDays(json) · Prefs.saveMorningAlarmSkipDays · scheduleCustom",
      "fun syncAlarmSkipDays(json: String?)" in nb and "Prefs.saveMorningAlarmSkipDays" in nb
      and "MorningAlarmManager.scheduleCustom(ctx)" in nb)

prefs = read(os.path.join(PKG, "Prefs.kt"))
check("Prefs.kt — v2.1.17 설정 키·슬롯 상태 키 · morningConfig/saveMorningConfig",
      all(k in prefs for k in ["KEY_MORNING_CAL", "KEY_MORNING_T8", "KEY_MORNING_T9", "KEY_MORNING_TNONE",
                                "KEY_MORNING_ITV", "KEY_MORNING_DUR", "KEY_MORNING_RND",
                                "KEY_MORNING_ADATE", "KEY_MORNING_AMIN", "KEY_MORNING_SLOTN"])
      and "fun morningConfig(p: SharedPreferences)" in prefs and "fun saveMorningConfig(" in prefs)
check("Prefs.kt — v2.1.18 요일별 알람 키(KEY_MORNING_LIST · CSKIP · CARMED) · morningCustomList/saveMorningCustomList",
      "KEY_MORNING_LIST" in prefs and "KEY_MORNING_CSKIP" in prefs and "KEY_MORNING_CARMED_PREFIX" in prefs
      and "fun morningCustomList(p: SharedPreferences)" in prefs and "fun saveMorningCustomList(" in prefs)
check("Prefs.kt — v111 KEY_MORNING_SKIP · morningAlarmSkipDays · saveMorningAlarmSkipDays",
      "KEY_MORNING_SKIP" in prefs and "fun morningAlarmSkipDays(" in prefs and "fun saveMorningAlarmSkipDays(" in prefs)

dm = read(os.path.join(PKG, "DispatchMonitorService.kt"))
dm_body = dm.split("private fun maybeRefreshMorningAlarm(")[1].split("private fun reserveEarliestMap(")[0]
check("DispatchMonitorService.kt — v112 14일치 박대리 연차만 읽어 저장(leaveForDay) · 배차 연동 evaluate 호출 없음",
      "leaveForDay(p, auth, ver, dev, tabs, d, calCache)" in dm_body
      and "MorningAlarmRule.evaluate(" not in dm_body and "reserveEarliestMap(" not in dm_body
      and "Prefs.saveMorningData(p, emptyMap(), leave)" in dm_body, dm_body[:500])
check("DispatchMonitorService.kt — v112 cancelAuto 후 scheduleCustom 만 다시 잡는다",
      "MorningAlarmManager.cancelAuto(this)" in dm_body and "MorningAlarmManager.scheduleCustom(this, now)" in dm_body
      and "MorningAlarmManager.schedule(this, target)" not in dm_body
      and "maybeRefreshMorningAlarm(p, auth, ver, dev, tabs, now)" in dm)

mani = read(os.path.join(AND, "src", "main", "AndroidManifest.xml"))
check("매니페스트 — 기상 알람 권한·서비스·리시버·액티비티 유지",
      "SCHEDULE_EXACT_ALARM" in mani and "USE_FULL_SCREEN_INTENT" in mani and "FOREGROUND_SERVICE_MEDIA_PLAYBACK" in mani
      and 'android:name=".MorningAlarmService"' in mani and 'android:name=".MorningAlarmReceiver"' in mani
      and 'android:name=".MorningAlarmActivity"' in mani)

gradle = read(os.path.join(AND, "build.gradle.kts"))
check("build.gradle.kts — v2.1.19 스테이징 빌드 · versionName 2.1.19 · versionCode 23",
      'versionName = "2.1.19"' in gradle and "versionCode = 23" in gradle)

kt_test = read(os.path.join(AND, "src", "test", "java", "io", "github", "hn_puls", "app", "MorningAlarmRuleTest.kt"))
check("MorningAlarmRuleTest.kt — v112 배차 연동 알람 없음 케이스",
      all(k in kt_test for k in ["dispatchBasedAlarmsAreDisabled", "nextAlarmIsAlwaysNullBecauseDispatchIsOff",
                                  "configKeepsTimesOnlyForCompatAndRepeatIsUnchanged",
                                  "calendarLinkSkipsOnlyHolidayAndParkLeaveForCustom"]))
check("MorningAlarmRuleTest.kt — v2.1.18 요일별 알람 케이스(customAlarmsWeekdayTimeMultipleOnOff · v111 달력 연동)",
      "customAlarmsWeekdayTimeMultipleOnOff" in kt_test and "customAlarmsIgnoreDispatchAndSkipOnlyHolidayAndParkLeave" in kt_test)

# ── 6. 버전 ────────────────────────────────────────────────────────────────
check("웹 버전 — sw v112 · build.json 일치", w.val("HN_SW") == "hn-puls-shell-v112"
      and "var CACHE = 'hn-puls-shell-v112';" in SW_JS and BUILD_JSON.get("sw") == "hn-puls-shell-v112"
      and BUILD_JSON.get("build") == w.val("HN_BUILD"), BUILD_JSON)
check("build.json apk = v2.1.18 (공개 배포본 · v2.1.19 는 스테이징 빌드 대기)", BUILD_JSON.get("apk") == "v2.1.18", BUILD_JSON)

sys.exit(W.report())
