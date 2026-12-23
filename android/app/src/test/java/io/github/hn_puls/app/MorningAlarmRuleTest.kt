package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 기상 알람 규칙 시험 (v2.1.19 · v112 — 요일별 알람 + 달력 연동만)
 *  · v112: 08시대·09시대·배차 없음 배차 연동 알람을 없앴다 — evaluate 는 늘 꺼짐(code "off") · nextAlarm 은 null.
 *  · 알람은 요일별·시간별 알람(CustomAlarm · customOccurrence)만 울리고,
 *    달력 연동(켜짐)이면 공휴일·박대리 연차만 건너뛴다(다른 직원 연차는 그대로).
 *  · 반복 슬롯: 기본 5분 간격 · 60분 → 0,5,10,…,60 (13개)
 *  · 08:00~08:10 KST 미국장 아침 알림 창(대리만) · 증시 공지 제목 · 달력 탭 연차 파싱
 */
class MorningAlarmRuleTest {

    private val kst = MorningAlarmRule.KST
    private fun dt(y: Int, m: Int, d: Int, h: Int, mi: Int): ZonedDateTime =
        ZonedDateTime.of(y, m, d, h, mi, 0, 0, kst)

    private fun date(y: Int, m: Int, d: Int): LocalDate = LocalDate.of(y, m, d)

    // 2026-12-21 월요일 · 2026-12-22 화요일 · 2026-12-24 목요일 · 2026-12-25 금요일(크리스마스)
    // 2026-12-19 토요일 · 2026-12-20 일요일 · 2027-01-05 화요일(1월) · 2027-08-03 화요일(8월)

    @Test
    fun dispatchBasedAlarmsAreDisabled() {
        // v2.1.19 (v112) — 08시대·09시대·배차 없음 배차 연동 알람을 없앴다. evaluate 는 언제나 꺼짐(code "off").
        val cases = listOf(
            date(2026, 12, 21) to (8 * 60 + 10),
            date(2026, 12, 21) to (9 * 60),
            date(2026, 12, 21) to (10 * 60),
            date(2026, 12, 21) to -1,
            date(2026, 12, 22) to (8 * 60 + 40),
            date(2026, 12, 23) to (10 * 60),
            date(2026, 12, 18) to (8 * 60),
            date(2027, 1, 5) to (8 * 60 + 20),
            date(2027, 8, 3) to (10 * 60)
        )
        for ((d, e) in cases) {
            val p = MorningAlarmRule.evaluate(d, "", false, e)
            assertFalse("배차 연동 알람은 꺼짐", p.on)
            assertEquals("", p.time)
            assertEquals(0, p.minutes)
            assertEquals("배차 연동 알람 없음", p.reason)
            assertEquals("off", p.code)
        }
        // 예약현황 출처로도 울리지 않는다
        val r = MorningAlarmRule.evaluate(date(2027, 1, 6), "", false, null, MorningAlarmRule.Config(), 8 * 60)
        assertFalse(r.on)
        assertEquals("off", r.code)
        // 달력 연동 OFF 여도(설정과 무관) 배차 연동 알람은 없다
        val off = MorningAlarmRule.Config(calOn = false)
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 19), "", false, 8 * 60, off).on)
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 25), "크리스마스", false, 10 * 60, off).on)
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 22), "", true, null, off).on)
        // 옛 코드 조각이 남아 있지 않다
        assertFalse("dispatch8" in MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 8 * 60).code)
    }

    @Test
    fun nextAlarmIsAlwaysNullBecauseDispatchIsOff() {
        val hols = mapOf("2026-12-25" to "크리스마스")
        assertNull(
            MorningAlarmRule.nextAlarm(
                dt(2026, 12, 18, 18, 0), hols, emptySet(), mapOf("2026-12-21" to 10 * 60)
            )
        )
        assertNull(
            MorningAlarmRule.nextAlarm(
                dt(2026, 12, 18, 18, 0), hols, setOf("2026-12-21"),
                mapOf("2026-12-21" to 10 * 60, "2026-12-22" to 8 * 60 + 30)
            )
        )
        assertNull(
            MorningAlarmRule.nextAlarm(
                dt(2026, 12, 18, 18, 0), hols, emptySet(), emptyMap(), 45,
                MorningAlarmRule.Config(), mapOf("2026-12-22" to 8 * 60)
            )
        )
        assertNull(
            MorningAlarmRule.nextAlarm(dt(2026, 12, 21, 6, 19), emptyMap(), emptySet(), emptyMap())
        )
    }

    @Test
    fun configKeepsTimesOnlyForCompatAndRepeatIsUnchanged() {
        // v112 — 알람 탭의 08/09/없음 시각 설정은 없앴지만 저장값·Config 필드는 옛 기기 호환으로 남긴다(배차 연동 알람에는 안 씀).
        val cfg = MorningAlarmRule.Config(
            calOn = true, earlyMin = 5 * 60 + 50, lateMin = 7 * 60, noneMin = 6 * 60 + 30,
            intervalMin = 10, durationMin = 30, randomCorner = false
        )
        val clean = cfg.sanitized()
        assertEquals(5 * 60 + 50, clean.earlyMin)
        assertEquals(7 * 60, clean.lateMin)
        assertEquals(6 * 60 + 30, clean.noneMin)
        assertFalse(clean.randomCorner)
        // 반복 간격·총 시간 — 10분·30분 → 0,10,20,30 (4개)
        assertEquals(listOf(0, 10, 20, 30), MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin))
        assertEquals(listOf("06:00", "06:10", "06:20"), MorningAlarmRule.followTimes(5 * 60 + 50, 10, 30))
        // 설정 시각과 무관하게 배차 연동 알람은 꺼짐
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 8 * 60, cfg).on)
    }

    @Test
    fun calendarLinkSkipsOnlyHolidayAndParkLeaveForCustom() {
        // v111 — 달력 연동(켜짐)은 공휴일·박대리 연차만 건너뛴다
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 19), "", false, 8 * 60).on)
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 25), "크리스마스", false, 8 * 60).on)
        assertFalse(MorningAlarmRule.evaluate(date(2026, 12, 22), "", true, 8 * 60).on)

        val skip = MorningAlarmRule.customSkipDays(
            true, mapOf("2026-12-25" to "크리스마스"), setOf("2026-12-22"), setOf("2027-01-01")
        )
        assertTrue(skip.contains("2026-12-25"))
        assertTrue(skip.contains("2026-12-22"))
        assertTrue(skip.contains("2027-01-01"))
        assertFalse(skip.contains("2026-12-23"))
        assertTrue(MorningAlarmRule.customSkipDays(false, mapOf("2026-12-25" to "크리스마스"), setOf("2026-12-22")).isEmpty())
    }

    @Test
    fun morningSoundIdAndTestDelayRules() {
        // v2.1.16 — 기상 알람음 번호 0(폰 기본 알람음) · 1~30(알림음 목록), 범위 밖 보정
        assertEquals(0, MorningAlarmRule.soundIdOf(0))
        assertEquals("음수 → 0(폰 기본)", 0, MorningAlarmRule.soundIdOf(-5))
        assertEquals(1, MorningAlarmRule.soundIdOf(1))
        assertEquals(10, MorningAlarmRule.soundIdOf(10))
        assertEquals(30, MorningAlarmRule.soundIdOf(30))
        assertEquals("31 → 30", 30, MorningAlarmRule.soundIdOf(31))
        assertEquals("999 → 30", 30, MorningAlarmRule.soundIdOf(999))

        // 테스트 알람 지연(초) — 0 이하면 10초, 1~3600 범위 (2분=120 · 5분=300 · 10분=600 · 20분=1200 포함)
        assertEquals(10, MorningAlarmRule.testDelaySec(0))
        assertEquals(10, MorningAlarmRule.testDelaySec(-3))
        assertEquals(1, MorningAlarmRule.testDelaySec(1))
        assertEquals(10, MorningAlarmRule.testDelaySec(10))
        assertEquals(120, MorningAlarmRule.testDelaySec(120))
        assertEquals(300, MorningAlarmRule.testDelaySec(300))
        assertEquals(600, MorningAlarmRule.testDelaySec(600))
        assertEquals(1200, MorningAlarmRule.testDelaySec(1200))
        assertEquals(3600, MorningAlarmRule.testDelaySec(999999))
    }

    @Test
    fun repeatOffsetsEveryFiveMinutesForOneHour() {
        // v2.1.17 — 기본 5분 간격 · 60분 → 0,5,10,…,60 (13개). +10분·+20분 슬롯도 이 안에 들어 있다
        val offs = MorningAlarmRule.offsetList(5, 60)
        assertEquals(13, offs.size)
        assertEquals(0, offs.first())
        assertEquals(60, offs.last())
        assertEquals(listOf(0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60), offs)
        assertEquals(7, MorningAlarmRule.offsetList(10, 60).size)
        assertEquals(61, MorningAlarmRule.offsetList(1, 60).size)
        assertEquals("잘못된 간격·시간은 기본값으로", listOf(0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60),
            MorningAlarmRule.offsetList(0, -5))

        // followTimes — 기준 +0 제외한 반복 시각 (06:20 → 06:25 … 07:20)
        val times = MorningAlarmRule.followTimes(6 * 60 + 20)
        assertEquals(12, times.size)
        assertEquals("06:25", times.first())
        assertEquals("07:20", times.last())
        assertEquals(listOf("07:25", "07:30"), MorningAlarmRule.followTimes(7 * 60 + 20, 5, 10))

        assertEquals(6 * 60 + 30, MorningAlarmRule.followMinute(6 * 60 + 20, 10))
        assertEquals(6 * 60 + 40, MorningAlarmRule.followMinute(6 * 60 + 20, 20))
        // 자정 넘김 보정
        assertEquals(10, MorningAlarmRule.followMinute(23 * 60 + 50, 20))
        assertEquals("00:10", MorningAlarmRule.hhmm(MorningAlarmRule.followMinute(23 * 60 + 50, 20)))

        // 기본 설정값 확인 — 09:00 이 아닌 07:20
        val def = MorningAlarmRule.Config()
        assertEquals(380, def.earlyMin)
        assertEquals(440, def.lateMin)
        assertEquals(440, def.noneMin)
        assertEquals(5, def.intervalMin)
        assertEquals(60, def.durationMin)
        assertTrue(def.calOn)
        assertTrue(def.randomCorner)
    }

    @Test
    fun usMarketWindowWakesDaeriAtEight() {
        assertFalse("07:59 창 아님", MorningAlarmRule.inUsMarketWindow(dt(2026, 12, 18, 7, 59)))
        assertTrue("08:00 창", MorningAlarmRule.inUsMarketWindow(dt(2026, 12, 18, 8, 0)))
        assertTrue("08:10 창 끝", MorningAlarmRule.inUsMarketWindow(dt(2026, 12, 18, 8, 10)))
        assertFalse("08:11 창 밖", MorningAlarmRule.inUsMarketWindow(dt(2026, 12, 18, 8, 11)))

        assertTrue("대리만 08:00 notice", MorningAlarmRule.usNoticeAllowed(dt(2026, 12, 18, 8, 0), "대리"))
        assertFalse("관리자 제외", MorningAlarmRule.usNoticeAllowed(dt(2026, 12, 18, 8, 0), "관리자"))
        assertFalse("팀장 제외", MorningAlarmRule.usNoticeAllowed(dt(2026, 12, 18, 8, 0), "팀장"))
        assertFalse("대리도 08:10 밖은 평소 절전", MorningAlarmRule.usNoticeAllowed(dt(2026, 12, 18, 7, 50), "대리"))

        // 토요일 08:00(금요일 미국장)도 대리 알림 창
        assertTrue("토요일 08:00 창", MorningAlarmRule.usNoticeAllowed(dt(2026, 12, 19, 8, 0), "대리"))

        // 절전 지연 — 07:00 이면 08:00 까지(15분 한도면 15분), 07:55 면 5분, 08:00 이면 그대로
        val max = 15 * 60 * 1000L
        assertEquals("07:00 대리 → 15분 한도", max,
            MorningAlarmRule.usSleepDelayMs(dt(2026, 12, 18, 7, 0), "대리", max))
        assertEquals("07:55 대리 → 5분", 5 * 60 * 1000L,
            MorningAlarmRule.usSleepDelayMs(dt(2026, 12, 18, 7, 55), "대리", max))
        assertEquals("08:00 대리 → 그대로", max,
            MorningAlarmRule.usSleepDelayMs(dt(2026, 12, 18, 8, 0), "대리", max))
        assertEquals("관리자 → 그대로", max,
            MorningAlarmRule.usSleepDelayMs(dt(2026, 12, 18, 7, 55), "관리자", max))
    }

    @Test
    fun marketNoticeGetsDedicatedTitle() {
        val kr = "📉 코스피 -1.32% 하락 · 전일 종가 대비 · 1% 하락 기준 도달"
        val us = "📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18% · 12/17(목) 미국장 마감 · 전일 종가 대비"
        assertTrue(NoticeRule.isMarket(kr))
        assertTrue(NoticeRule.isMarket(us))
        assertEquals("📉 증시 하락", NoticeRule.title(kr))
        assertEquals("📉 증시 하락", NoticeRule.title(us))
        assertEquals("📉 증시 하락", NoticeRule.titleBody(kr).first)
        assertEquals(kr, NoticeRule.titleBody(kr).second)

        val normal = "내일 오전 9시에 배차 안내가 있습니다"
        assertFalse(NoticeRule.isMarket(normal))
        assertEquals("📢 공지사항", NoticeRule.title(normal))
        assertEquals("📢 공지사항", NoticeRule.title(""))
    }

    @Test
    fun calendarTabLeaveParsed() {
        // 2026년 12월 달력(일요일 시작) — 요일 줄 아래 주마다 날짜 숫자, 그 아래 줄에 일정 글
        val grid: List<List<String>> = listOf(
            listOf("2026년 12월"),
            listOf("일", "월", "화", "수", "목", "금", "토"),
            listOf("", "", "1", "2", "3", "4", "5"),
            listOf(""),
            listOf("6", "7", "8", "9", "10", "11", "12"),
            listOf(""),
            listOf("13", "14", "15", "16", "17", "18", "19"),
            listOf(""),
            listOf("20", "21", "22", "23", "24", "25", "26"),
            listOf("", "박대리 연차", "김주임 연차", "출장", "", "크리스마스", ""),
            listOf("27", "28", "29", "30", "31", "", ""),
            listOf("")
        )
        assertEquals(Pair(2026, 12), SheetCalendar.titleYM(grid))
        val days = SheetCalendar.parseDays(grid)
        assertEquals("21일 = 박대리 연차", "박대리 연차", SheetCalendar.leaveOn(days, 21))
        assertEquals("22일 = 김주임 연차(박대리 아님)", "", SheetCalendar.leaveOn(days, 22))
        assertEquals("23일 = 출장(연차 아님)", "", SheetCalendar.leaveOn(days, 23))
        assertEquals("25일 = 크리스마스(연차 아님)", "", SheetCalendar.leaveOn(days, 25))

        // '3329 연차' 도 박대리 연차로 본다
        assertEquals("3329 연차", SheetCalendar.leaveOn(mapOf(21 to listOf("3329 연차")), 21))
        // 탭 이름 찾기 — '12월달력' · '27년 01월'
        val tabs = listOf("12/18", "12월달력", "27년 01월", "11월달력", "예약현황")
        assertEquals("12월달력", SheetCalendar.findTab(tabs, 2026, 12))
        assertEquals("27년 01월", SheetCalendar.findTab(tabs, 2027, 1))
        assertEquals("11월달력", SheetCalendar.findTab(tabs, 2026, 11))
        assertNull(SheetCalendar.findTab(tabs, 2027, 2))
    }

    @Test
    fun customAlarmsWeekdayTimeMultipleOnOff() {
        // v2.1.18 — 요일별 알람: 여러 개 등록 · 알람마다 요일·시각·ON/OFF
        val list = listOf(
            MorningAlarmRule.CustomAlarm("a1", 6 * 60 + 30, listOf(1, 3, 5), true),
            MorningAlarmRule.CustomAlarm("a2", 8 * 60, listOf(6, 7), false),
            MorningAlarmRule.CustomAlarm("a3", 22 * 60 + 10, listOf(7), true)
        )
        val enc = MorningAlarmRule.encodeCustomList(list)
        assertEquals("a1|390|1,3,5|1;a2|480|6,7|0;a3|1330|7|1", enc)
        val dec = MorningAlarmRule.decodeCustomList(enc)
        assertEquals(3, dec.size)
        assertEquals("a1", dec[0].id)
        assertEquals(390, dec[0].minutes)
        assertEquals(listOf(1, 3, 5), dec[0].days)
        assertEquals("월수금", dec[0].dayLabel())
        assertTrue(dec[0].on)
        assertFalse(dec[1].on)
        assertEquals("토일", dec[1].dayLabel())

        // 잘못된 요일·시각은 버리고 요일은 정렬·중복 제거
        val dirty = MorningAlarmRule.CustomAlarm("x|y", 25 * 60, listOf(5, 1, 5, 9), true).clean()
        assertEquals("xy", dirty.id)
        assertEquals(7 * 60, dirty.minutes)
        assertEquals(listOf(1, 5), dirty.days)

        // 다음 회차 — 2026-12-22 화요일 10:00 기준
        val tue = dt(2026, 12, 22, 10, 0)
        // 월수금 06:30 → 다음은 12/23 수요일
        assertEquals(date(2026, 12, 23), MorningAlarmRule.customOccurrence(dec[0], tue, 60))
        // 꺼진 알람은 null
        assertNull(MorningAlarmRule.customOccurrence(dec[1], tue, 60))
        // 일요일 22:10 → 다음 일요일 12/27
        assertEquals(date(2026, 12, 27), MorningAlarmRule.customOccurrence(dec[2], tue, 60))
        // 요일 없음 → null
        assertNull(
            MorningAlarmRule.customOccurrence(
                MorningAlarmRule.CustomAlarm("a4", 420, emptyList(), true), tue, 60
            )
        )

        // 오늘 반복 창이 아직 남아 있으면 오늘 회차 (월요일 07:10, 06:30 + 60분 → 07:30 까지)
        val mon = dt(2026, 12, 21, 7, 10)
        assertEquals(date(2026, 12, 21), MorningAlarmRule.customOccurrence(dec[0], mon, 60))
        // 창이 끝났으면(07:31) 다음 회차(수요일 12/23)
        val mon2 = dt(2026, 12, 21, 7, 31)
        assertEquals(date(2026, 12, 23), MorningAlarmRule.customOccurrence(dec[0], mon2, 60))

        // 오늘 알람 전체해제로 건너뛰는 날(오늘) → 다음 회차
        val monEarly = dt(2026, 12, 21, 5, 0)
        assertEquals(date(2026, 12, 21), MorningAlarmRule.customOccurrence(dec[0], monEarly, 60))
        assertEquals(date(2026, 12, 23), MorningAlarmRule.customOccurrence(dec[0], monEarly, 60, "2026-12-21"))

        // 저장 문자열 왕복 · 빈 문자열 → 빈 목록 · 최대 12개
        assertEquals(dec, MorningAlarmRule.decodeCustomList(MorningAlarmRule.encodeCustomList(dec)))
        assertTrue(MorningAlarmRule.decodeCustomList("").isEmpty())
        val many = (1..15).map { MorningAlarmRule.CustomAlarm("c$it", 420, listOf(1), true) }
        assertEquals(MorningAlarmRule.MAX_CUSTOM_ALARMS, MorningAlarmRule.decodeCustomList(MorningAlarmRule.encodeCustomList(many)).size)
    }

    @Test
    fun customAlarmsIgnoreDispatchAndSkipOnlyHolidayAndParkLeave() {
        // v111 — 요일별 알람은 배차 유무와 상관없이 설정한 요일·시각이면 울린다(ignoreDispatch).
        val a = MorningAlarmRule.CustomAlarm("a1", 6 * 60 + 30, listOf(1, 2, 3, 4, 5), true)

        // ① 배차 0건 평일 — 그대로 울림
        assertEquals(date(2026, 12, 22), MorningAlarmRule.customOccurrence(a, dt(2026, 12, 22, 5, 0), 60))

        // ② 박대리 연차(12/22) → 다음 날 12/23 수요일
        assertEquals(
            date(2026, 12, 23),
            MorningAlarmRule.customOccurrence(a, dt(2026, 12, 22, 5, 0), 60, "", setOf("2026-12-22"))
        )

        // ③ 공휴일(12/25 크리스마스) → 주말 건너뛰고 12/28 월요일
        assertEquals(
            date(2026, 12, 28),
            MorningAlarmRule.customOccurrence(a, dt(2026, 12, 25, 5, 0), 60, "", setOf("2026-12-25"))
        )

        // ④ 다른 직원 연차는 skipDays 에 들어가지 않는다 — 그대로 울림
        val skipOnlyPark = MorningAlarmRule.customSkipDays(true, mapOf("2026-12-25" to "크리스마스"), setOf("2026-12-22"))
        assertTrue(skipOnlyPark.contains("2026-12-22"))
        assertTrue(skipOnlyPark.contains("2026-12-25"))
        assertFalse(skipOnlyPark.contains("2026-12-23"))
        assertEquals(date(2026, 12, 23), MorningAlarmRule.customOccurrence(a, dt(2026, 12, 23, 5, 0), 60, "", skipOnlyPark))

        // ⑤ 요일 미선택 — 화요일만 선택 [2], 수요일 05:00 기준 다음은 다음 주 화요일 12/29
        val tueOnly = MorningAlarmRule.CustomAlarm("a2", 7 * 60, listOf(2), true)
        assertEquals(date(2026, 12, 29), MorningAlarmRule.customOccurrence(tueOnly, dt(2026, 12, 23, 5, 0), 60))
        // 수요일 당일은 울리지 않는다
        assertFalse(MorningAlarmRule.customOccurrence(tueOnly, dt(2026, 12, 23, 6, 0), 60) == date(2026, 12, 23))

        // 달력 연동 OFF — 공휴일에도 울림 · skipDays 비어 있음
        assertEquals(date(2026, 12, 25), MorningAlarmRule.customOccurrence(a, dt(2026, 12, 25, 5, 0), 60, "", emptySet()))
        assertTrue(MorningAlarmRule.customSkipDays(false, mapOf("2026-12-25" to "크리스마스"), setOf("2026-12-22")).isEmpty())
    }
}
