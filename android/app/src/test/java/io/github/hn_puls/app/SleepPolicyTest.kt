package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZonedDateTime

/**
 * 💤 절전 판정 시험 (v2.1.13)
 *  - 평일 09:00~18:00 안/밖 경계(09:00 포함, 18:00 포함, 18:01 절전)
 *  - 주말(토·일) · 공휴일 · 서버 공휴일 탭(캐시) 반영
 *  - 포그라운드면 절전 시간이라도 항상 깨어 있음
 *  - 다음 깨어날 시각(주말·연휴 건너뛰기)
 */
class SleepPolicyTest {

    private val kst = SleepPolicy.KST
    private fun dt(y: Int, m: Int, d: Int, h: Int, mi: Int): ZonedDateTime =
        ZonedDateTime.of(y, m, d, h, mi, 0, 0, kst)

    private val hols: Map<String, String> = SleepPolicy.DEFAULT_HOLIDAYS

    @Test
    fun weekdayWindowBoundaries() {
        // 2026-12-17 목요일 · 2026-12-18 금요일 (평일·공휴일 아님)
        assertTrue("08:59 절전", SleepPolicy.isSleeping(dt(2026, 12, 18, 8, 59), hols))
        assertFalse("09:00 깨어 있음", SleepPolicy.isSleeping(dt(2026, 12, 18, 9, 0), hols))
        assertFalse("17:59 깨어 있음", SleepPolicy.isSleeping(dt(2026, 12, 18, 17, 59), hols))
        assertFalse("18:00 깨어 있음(양 끝 포함)", SleepPolicy.isSleeping(dt(2026, 12, 18, 18, 0), hols))
        assertTrue("18:01 절전", SleepPolicy.isSleeping(dt(2026, 12, 18, 18, 1), hols))
        assertTrue("00:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 17, 0, 0), hols))
        assertTrue("23:59 절전", SleepPolicy.isSleeping(dt(2026, 12, 17, 23, 59), hols))
    }

    @Test
    fun weekendSleepsAllDay() {
        assertTrue("토요일 10:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 19, 10, 0), hols))
        assertTrue("토요일 13:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 19, 13, 0), hols))
        assertTrue("일요일 10:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 20, 10, 0), hols))
        assertTrue("주말은 isRestDay", SleepPolicy.isRestDay(LocalDate.of(2026, 12, 19), hols))
        assertFalse("평일은 isRestDay 아님", SleepPolicy.isRestDay(LocalDate.of(2026, 12, 18), hols))
    }

    @Test
    fun holidaysSleepEvenInWorkHours() {
        // 2026-12-25 금요일 크리스마스, 2027-01-01 금요일 신정
        assertTrue("크리스마스 10:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 25, 10, 0), hols))
        assertTrue("크리스마스 09:00 절전", SleepPolicy.isSleeping(dt(2026, 12, 25, 9, 0), hols))
        assertTrue("신정 10:00 절전", SleepPolicy.isSleeping(dt(2027, 1, 1, 10, 0), hols))
        assertFalse("연휴 다음 평일(2026-12-28 월) 10:00 깨어 있음",
            SleepPolicy.isSleeping(dt(2026, 12, 28, 10, 0), hols))
    }

    @Test
    fun serverHolidayTabOverridesDefault() {
        // '공휴일' 탭에만 있는 임시공휴일이면 절전, 서버 이름이 기본표를 덮어쓴다
        val merged = SleepPolicy.holidaysWith("2026-12-24=임시공휴일;2027-01-02=임시공휴일")
        assertTrue("서버 임시공휴일 12/24 10:00 절전",
            SleepPolicy.isSleeping(dt(2026, 12, 24, 10, 0), merged))
        assertFalse("12/23 평일 10:00 은 깸", SleepPolicy.isSleeping(dt(2026, 12, 23, 10, 0), merged))
        assertTrue("내장 공휴일(12/25)은 그대로", merged.containsKey("2026-12-25"))
    }

    @Test
    fun foregroundAlwaysAwake() {
        assertFalse("포그라운드 08:59", SleepPolicy.isSleeping(dt(2026, 12, 18, 8, 59), hols, foreground = true))
        assertFalse("포그라운드 22:00", SleepPolicy.isSleeping(dt(2026, 12, 18, 22, 0), hols, foreground = true))
        assertFalse("포그라운드 토요일 10:00", SleepPolicy.isSleeping(dt(2026, 12, 19, 10, 0), hols, foreground = true))
        assertFalse("포그라운드 크리스마스 10:00", SleepPolicy.isSleeping(dt(2026, 12, 25, 10, 0), hols, foreground = true))
    }

    @Test
    fun nextAwakeSkipsNightWeekendAndHoliday() {
        assertEquals(dt(2026, 12, 18, 9, 0), SleepPolicy.nextAwake(dt(2026, 12, 18, 8, 0), hols))
        assertEquals(dt(2026, 12, 21, 9, 0), SleepPolicy.nextAwake(dt(2026, 12, 18, 18, 1), hols))
        assertEquals(dt(2026, 12, 21, 9, 0), SleepPolicy.nextAwake(dt(2026, 12, 19, 10, 0), hols))
        // 12/24 목 18:30 → 12/25 금 공휴일 + 주말 → 12/28 월 09:00
        assertEquals(dt(2026, 12, 28, 9, 0), SleepPolicy.nextAwake(dt(2026, 12, 24, 18, 30), hols))
        // 깨어 있는 시각이면 그대로
        assertEquals(dt(2026, 12, 18, 10, 30), SleepPolicy.nextAwake(dt(2026, 12, 18, 10, 30), hols))
        // 절전 중 대기 간격은 최대 maxMs(15분) 로 자른다
        val ms = SleepPolicy.sleepCheckDelayMs(dt(2026, 12, 18, 8, 50), hols, 15 * 60 * 1000L)
        assertEquals(10 * 60 * 1000L, ms)
        assertEquals(15 * 60 * 1000L, SleepPolicy.sleepCheckDelayMs(dt(2026, 12, 19, 10, 0), hols, 15 * 60 * 1000L))
    }

    @Test
    fun holidayJsonAndCacheRoundTrip() {
        val json = """{"ok":true,"rules":[],"veh":["3329"],"at":1,"holidays":{"2026-12-25":"크리스마스","2027-01-01":"신정","2027-02-09":"대체공휴일(설날)"}}"""
        val parsed = SleepPolicy.parseHolidaysJson(json)
        assertEquals(3, parsed.size)
        assertEquals("크리스마스", parsed["2026-12-25"])
        assertEquals("대체공휴일(설날)", parsed["2027-02-09"])
        assertTrue("holidays 없는 응답은 빈 표", SleepPolicy.parseHolidaysJson("""{"ok":true,"rules":[]}""").isEmpty())
        assertTrue("JSON 아님은 빈 표", SleepPolicy.parseHolidaysJson("<html>").isEmpty())
        assertTrue("null 은 빈 표", SleepPolicy.parseHolidaysJson(null).isEmpty())

        val enc = SleepPolicy.encodeHolidays(parsed)
        val dec = SleepPolicy.decodeHolidays(enc)
        assertEquals(parsed, dec)
        assertTrue("날짜 아닌 줄은 버림", SleepPolicy.decodeHolidays("나쁜줄;2026-12-25=크리스마스").size == 1)
        assertEquals(parsed, SleepPolicy.holidaysWith(enc).filterKeys { parsed.containsKey(it) })
    }

    @Test
    fun minutesBoundaryForTimeOnly() {
        // 시각만으로 보는 판정 — 09:00:59 는 09:00 분(깸), 18:00:59 는 18:00 분(깸), 18:01:00 은 절전
        val date = LocalDate.of(2026, 12, 18)
        assertFalse(SleepPolicy.isSleepingAt(date, LocalTime.of(9, 0, 59), hols))
        assertFalse(SleepPolicy.isSleepingAt(date, LocalTime.of(18, 0, 59), hols))
        assertTrue(SleepPolicy.isSleepingAt(date, LocalTime.of(18, 1, 0), hols))
    }
}
