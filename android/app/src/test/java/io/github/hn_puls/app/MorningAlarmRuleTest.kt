package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 기상 알람 규칙 시험 (v2.1.15)
 *  - v103 최종 규칙(모두 3329 배차 연동): 08:00대(08:59 이하) 첫 배차 → 06:20 · 09:00 이후 첫 배차 → 07:20
 *  - 배차가 없는 평일(화요일 포함) → 09:00 · "배차 없음"
 *  - 배차가 있는 화요일(1·8월 제외) → 06:20 · 1월/8월(방학) 화요일 09:00 이후 배차 → 07:20 · 08:59 이하 배차 → 06:20
 *  - 기상 알람 뒤 +10분·+20분 추가 알람 시각(followTimes) · 테스트 지연(2분=120·5분=300)
 *  - 토요일 · 일요일 · 공휴일 · 박대리 연차 → 알람 금지
 *  - 08:00~08:10 KST 미국장 아침 알림 창(대리만)
 *  - 증시 공지 제목(`📉 증시 하락`) · 달력 탭 연차 파싱
 */
class MorningAlarmRuleTest {

    private val kst = MorningAlarmRule.KST
    private fun dt(y: Int, m: Int, d: Int, h: Int, mi: Int): ZonedDateTime =
        ZonedDateTime.of(y, m, d, h, mi, 0, 0, kst)

    private fun date(y: Int, m: Int, d: Int): LocalDate = LocalDate.of(y, m, d)

    // 2026-12-21 월요일 · 2026-12-22 화요일 · 2026-12-19 토요일 · 2026-12-20 일요일
    // 2026-12-25 금요일(크리스마스) · 2027-01-05 화요일(1월) · 2027-08-03 화요일(8월)

    @Test
    fun dispatchInEightAmStartsAt0620() {
        // 일정에 8시(08:00~08:59)면 06:20 — 8시 이전 배차도 포함
        val p1 = MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 8 * 60 + 10)
        assertTrue(p1.on)
        assertEquals("06:20", p1.time)
        assertEquals(MorningAlarmRule.TIME_EARLY, p1.minutes)
        assertEquals("08:10 배차", p1.reason)
        assertEquals("dispatch8", p1.code)

        assertEquals("08:00 → 06:20", "06:20",
            MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 8 * 60).time)
        assertEquals("08:59 → 06:20(경계)", "06:20",
            MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 8 * 60 + 59).time)
        assertEquals("07:30 → 06:20(8시 이전 포함)", "06:20",
            MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 7 * 60 + 30).time)
    }

    @Test
    fun dispatchAtNineOrLaterStartsAt0720() {
        val p9 = MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 9 * 60)
        assertTrue(p9.on)
        assertEquals("09:00 → 07:20(경계)", "07:20", p9.time)
        assertEquals(MorningAlarmRule.TIME_LATE, p9.minutes)
        assertEquals("09:00 배차", p9.reason)
        assertEquals("dispatch9", p9.code)

        val p10 = MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, 10 * 60)
        assertEquals("10:00 → 07:20", "07:20", p10.time)
        assertEquals("10:00 배차", p10.reason)
    }

    @Test
    fun noDispatchStartsAt0900() {
        // v103 — 3329 배차가 전혀 없는 평일은 09:00 · "배차 없음"
        for (e in listOf<Int?>(null, -1)) {
            val p = MorningAlarmRule.evaluate(date(2026, 12, 21), "", false, e)
            assertTrue(p.on)
            assertEquals("09:00", p.time)
            assertEquals(MorningAlarmRule.TIME_NONE, p.minutes)
            assertEquals("배차 없음", p.reason)
            assertEquals("none", p.code)
        }
        // 금요일(12/18)도 배차 없으면 09:00
        val fri = MorningAlarmRule.evaluate(date(2026, 12, 18), "", false, null)
        assertTrue(fri.on)
        assertEquals("09:00", fri.time)
        assertEquals("배차 없음", fri.reason)
    }

    @Test
    fun tuesdayDispatchStartsAt0620NoDispatchAt0900() {
        // v103 — 화요일 규칙은 3329 배차가 있을 때만. 배차가 없으면 평일 공통 09:00
        val none = MorningAlarmRule.evaluate(date(2026, 12, 22), "", false, null)
        assertTrue(none.on)
        assertEquals("배차 없는 화요일 → 09:00", "09:00", none.time)
        assertEquals("배차 없음", none.reason)
        assertEquals("none", none.code)

        val late = MorningAlarmRule.evaluate(date(2026, 12, 22), "", false, 11 * 60)
        assertEquals("배차 있는 화요일 11:00 이어도 06:20", "06:20", late.time)
        assertEquals("tuesday", late.code)
        assertEquals("화요일", late.reason)

        val early = MorningAlarmRule.evaluate(date(2026, 12, 22), "", false, 8 * 60 + 40)
        assertEquals("화요일 08:40 → 06:20", "06:20", early.time)
        assertEquals("tuesday", early.code)
    }

    @Test
    fun januaryAndAugustTuesdayStartsAt0720() {
        // v103 — 배차가 없으면 방학 화요일도 09:00
        val janNone = MorningAlarmRule.evaluate(date(2027, 1, 5), "", false, null)
        assertTrue(janNone.on)
        assertEquals("1월 화요일 배차 없음 → 09:00", "09:00", janNone.time)
        assertEquals("배차 없음", janNone.reason)
        assertEquals("none", janNone.code)

        // 1월·8월은 방학 — 배차가 있으면 화요일 규칙을 쓰지 않아 07:20 (단 08:59 이하 배차는 06:20)
        val aug = MorningAlarmRule.evaluate(date(2027, 8, 3), "", false, 10 * 60)
        assertEquals("8월 화요일 10:00 → 07:20", "07:20", aug.time)
        assertEquals("vacation_tuesday", aug.code)
        assertTrue(aug.reason.contains("방학 화요일"))

        // 방학 화요일이라도 08:00대 배차는 배차 규칙으로 06:20
        val early = MorningAlarmRule.evaluate(date(2027, 1, 5), "", false, 8 * 60 + 20)
        assertEquals("1월 화요일 08:20 배차 → 06:20", "06:20", early.time)
        assertEquals("dispatch8", early.code)

        // 1월 월요일은 평소대로 07:20
        val mon = MorningAlarmRule.evaluate(date(2027, 1, 4), "", false, 10 * 60)
        assertEquals("07:20", mon.time)
        assertEquals("dispatch9", mon.code)
    }

    @Test
    fun weekendHolidayAndLeaveAreOff() {
        val sat = MorningAlarmRule.evaluate(date(2026, 12, 19), "", false, 8 * 60)
        assertFalse("토요일 알람 금지", sat.on)
        assertEquals("주말", sat.reason)
        assertEquals("weekend", sat.code)

        val sun = MorningAlarmRule.evaluate(date(2026, 12, 20), "", false, 8 * 60)
        assertFalse("일요일 알람 금지", sun.on)

        val hol = MorningAlarmRule.evaluate(date(2026, 12, 25), "크리스마스", false, 8 * 60)
        assertFalse("공휴일 알람 금지", hol.on)
        assertEquals("크리스마스", hol.reason)
        assertEquals("holiday", hol.code)

        val leave = MorningAlarmRule.evaluate(date(2026, 12, 22), "", true, 8 * 60)
        assertFalse("박대리 연차 알람 금지(화요일이어도)", leave.on)
        assertEquals("박대리 연차", leave.reason)
        assertEquals("leave", leave.code)
    }

    @Test
    fun nextAlarmSkipsWeekendHolidayAndLeave() {
        val hols = mapOf("2026-12-25" to "크리스마스")
        // 금요일 18:00 → 다음 출근일 월요일(12/21) 10:00 배차 → 07:20
        val p1 = MorningAlarmRule.nextAlarm(
            dt(2026, 12, 18, 18, 0), hols, emptySet(),
            mapOf("2026-12-21" to 10 * 60)
        )
        assertEquals(date(2026, 12, 21), p1!!.date)
        assertEquals("07:20", p1.time)

        // 12/21 월요일이 박대리 연차 → 화요일(12/22) 06:20
        val p2 = MorningAlarmRule.nextAlarm(
            dt(2026, 12, 18, 18, 0), hols, setOf("2026-12-21"),
            mapOf("2026-12-21" to 10 * 60, "2026-12-22" to 10 * 60)
        )
        assertEquals(date(2026, 12, 22), p2!!.date)
        assertEquals("06:20", p2.time)
        assertEquals("tuesday", p2.code)

        // 오늘 06:19 이고 오늘 알람이 06:20 이면 오늘
        val todayPlan = MorningAlarmRule.nextAlarm(
            dt(2026, 12, 21, 6, 19), emptyMap(), emptySet(), mapOf("2026-12-21" to 8 * 60)
        )
        assertEquals(date(2026, 12, 21), todayPlan!!.date)
        assertEquals("06:20", todayPlan.time)

        // 오늘 06:21 이면 오늘 06:20 은 이미 지났다 → 다음 켜지는 날
        val after = MorningAlarmRule.nextAlarm(
            dt(2026, 12, 21, 6, 21), emptyMap(), emptySet(),
            mapOf("2026-12-21" to 8 * 60, "2026-12-22" to 10 * 60)
        )
        assertEquals(date(2026, 12, 22), after!!.date)
        assertEquals("06:20", after.time)

        // v103 — 배차 없는 평일만 있으면 09:00 이 선택된다
        val none = MorningAlarmRule.nextAlarm(
            dt(2026, 12, 18, 18, 0), emptyMap(), emptySet(), emptyMap()
        )
        assertEquals(date(2026, 12, 21), none!!.date)
        assertEquals("09:00", none.time)
        assertEquals("배차 없음", none.reason)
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

        // 테스트 알람 지연(초) — 0 이하면 10초, 1~3600 범위 (v103: 2분=120 · 5분=300 포함)
        assertEquals(10, MorningAlarmRule.testDelaySec(0))
        assertEquals(10, MorningAlarmRule.testDelaySec(-3))
        assertEquals(1, MorningAlarmRule.testDelaySec(1))
        assertEquals(10, MorningAlarmRule.testDelaySec(10))
        assertEquals(120, MorningAlarmRule.testDelaySec(120))
        assertEquals(300, MorningAlarmRule.testDelaySec(300))
        assertEquals(3600, MorningAlarmRule.testDelaySec(999999))
    }

    @Test
    fun followUpTimesAddTenAndTwentyMinutes() {
        // v103 — 같은 날짜 기준 +10분 · +20분 추가 알람 시각
        assertEquals(listOf("06:30", "06:40"), MorningAlarmRule.followTimes(6 * 60 + 20))
        assertEquals(listOf("07:30", "07:40"), MorningAlarmRule.followTimes(7 * 60 + 20))
        assertEquals(listOf("09:10", "09:20"), MorningAlarmRule.followTimes(9 * 60))
        assertEquals(6 * 60 + 30, MorningAlarmRule.followMinute(6 * 60 + 20, 10))
        assertEquals(6 * 60 + 40, MorningAlarmRule.followMinute(6 * 60 + 20, 20))
        // 자정 넘김 보정
        assertEquals(10, MorningAlarmRule.followMinute(23 * 60 + 50, 20))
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
}
