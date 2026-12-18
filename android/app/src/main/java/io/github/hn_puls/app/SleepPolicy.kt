package io.github.hn_puls.app

import java.time.Duration
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * 💤 절전 판정 (v2.1.13)
 *
 * 왜 있나 — 평일 09:00~18:00 밖, 주말, 공휴일에는 앱이 백그라운드(화면에 없음)일 때
 * 서버를 조회하거나 알림을 울리지 않고 완전히 쉬게 한다(배터리·서버 부담 줄임).
 *
 * 지키는 것
 *  · **포그라운드(앱을 보고 있음, foreground = true)에서는 절전하지 않는다** — 절전 시간이라도
 *    사용자가 앱을 열면 즉시 깨어 최신 배차를 조회·사용할 수 있다.
 *  · 백그라운드일 때만: 토·일 → 절전, 공휴일 → 절전, 평일 09:00~18:00 밖 → 절전.
 *    (같은 분 단위 기준: 09:00 포함, 18:00 포함 — 웹앱 sndAlertOk 와 같다. 18:01 부터 절전.)
 *  · 공휴일 = 앱 내장 기본표(DEFAULT_HOLIDAYS, 2025~2027) + 서버가 내려준 '공휴일' 탭 목록
 *    (?action=push_rules·push_key 의 holidays 필드 — Prefs.KEY_HOLIDAYS 에 캐시). 탭에 같은 날짜가 있으면
 *    서버 이름이 이긴다(임시공휴일 등 탭에만 있는 날 포함).
 *  · 서버(Apps Script)의 API·트리거는 시간·요일·공휴일과 무관하게 24시간 그대로 돈다 — 이 판정은 앱 쪽에만 쓴다.
 *
 * android.jar 에 기대지 않는 순수 Kotlin 이라 단위 시험(SleepPolicyTest)에서 경계를 그대로 돌려 볼 수 있다.
 */
object SleepPolicy {

    /** 앱 내장 공휴일(2025~2027) — Apps Script CAL_HOLIDAYS·웹앱 HOLIDAYS 와 같은 표 */
    val DEFAULT_HOLIDAYS: Map<String, String> = mapOf(
        "2025-01-01" to "신정", "2025-01-27" to "임시공휴일", "2025-01-28" to "설날연휴",
        "2025-01-29" to "설날", "2025-01-30" to "설날연휴", "2025-03-01" to "삼일절",
        "2025-03-03" to "대체공휴일(삼일절)", "2025-05-05" to "어린이날·부처님오신날",
        "2025-05-06" to "대체공휴일", "2025-06-06" to "현충일", "2025-08-15" to "광복절",
        "2025-10-03" to "개천절", "2025-10-05" to "추석연휴", "2025-10-06" to "추석",
        "2025-10-07" to "추석연휴", "2025-10-08" to "대체공휴일(추석)", "2025-10-09" to "한글날",
        "2025-12-25" to "크리스마스",
        "2026-01-01" to "신정", "2026-02-16" to "설날연휴", "2026-02-17" to "설날",
        "2026-02-18" to "설날연휴", "2026-03-01" to "삼일절", "2026-03-02" to "대체공휴일(삼일절)",
        "2026-05-01" to "노동절", "2026-05-05" to "어린이날", "2026-05-24" to "부처님오신날",
        "2026-05-25" to "대체공휴일(부처님오신날)", "2026-06-06" to "현충일", "2026-07-17" to "제헌절",
        "2026-08-15" to "광복절", "2026-08-17" to "대체공휴일(광복절)", "2026-09-24" to "추석연휴",
        "2026-09-25" to "추석", "2026-09-26" to "추석연휴", "2026-10-03" to "개천절",
        "2026-10-05" to "대체공휴일(개천절)", "2026-10-09" to "한글날", "2026-12-25" to "크리스마스",
        "2027-01-01" to "신정", "2027-02-06" to "설날연휴", "2027-02-07" to "설날",
        "2027-02-08" to "설날연휴", "2027-02-09" to "대체공휴일(설날)", "2027-03-01" to "삼일절",
        "2027-05-01" to "노동절", "2027-05-03" to "대체공휴일(노동절)", "2027-05-05" to "어린이날",
        "2027-05-13" to "부처님오신날", "2027-06-06" to "현충일", "2027-07-17" to "제헌절",
        "2027-07-19" to "대체공휴일(제헌절)", "2027-08-15" to "광복절", "2027-08-16" to "대체공휴일(광복절)",
        "2027-09-14" to "추석연휴", "2027-09-15" to "추석", "2027-09-16" to "추석연휴",
        "2027-10-03" to "개천절", "2027-10-04" to "대체공휴일(개천절)", "2027-10-09" to "한글날",
        "2027-10-11" to "대체공휴일(한글날)", "2027-12-25" to "크리스마스", "2027-12-27" to "대체공휴일(크리스마스)"
    )

    private val DATE_RE = Regex("^\\d{4}-\\d{2}-\\d{2}$")

    /** 근무 시간 안(한국 시간 09:00~18:00, 분 단위 양 끝 포함) */
    fun inWorkWindow(dt: LocalDateTime): Boolean {
        val m = dt.hour * 60 + dt.minute
        return m in 540..1080
    }

    fun inWorkWindow(dt: ZonedDateTime): Boolean = inWorkWindow(dt.toLocalDateTime())

    /** 토·일 또는 공휴일 — 일하지 않는 날 */
    fun isRestDay(date: LocalDate, holidays: Map<String, String>): Boolean {
        val dow = date.dayOfWeek.value                 // 1=월 … 6=토, 7=일
        if (dow == 6 || dow == 7) return true
        return holidays.containsKey(date.toString())
    }

    fun isHoliday(date: LocalDate, holidays: Map<String, String>): Boolean =
        holidays.containsKey(date.toString())

    /**
     * 이 시각이 절전 시간인가.
     *  · foreground = true 이면 언제나 false(포그라운드는 항상 깨어 있다).
     *  · 백그라운드면 주말·공휴일 또는 평일 09:00~18:00 밖일 때 true.
     */
    fun isSleeping(dt: ZonedDateTime, holidays: Map<String, String>, foreground: Boolean = false): Boolean {
        if (foreground) return false
        return isSleepingAt(dt.toLocalDate(), dt.toLocalTime(), holidays)
    }

    fun isSleepingAt(date: LocalDate, time: LocalTime, holidays: Map<String, String>): Boolean {
        if (isRestDay(date, holidays)) return true
        val m = time.hour * 60 + time.minute
        return !(m in 540..1080)
    }

    /** 다음에 깨어날 시각 — 지금이 깨어 있는 시간이면 지금 그대로 */
    fun nextAwake(dt: ZonedDateTime, holidays: Map<String, String>): ZonedDateTime {
        if (!isSleeping(dt, holidays, false)) return dt
        val zone = dt.zone
        val nowMin = dt.hour * 60 + dt.minute
        var date = dt.toLocalDate()
        for (i in 0..370) {
            val d = if (i == 0) date else date.plusDays(i.toLong())
            if (isRestDay(d, holidays)) continue
            if (i == 0) {
                if (nowMin < 540) return d.atTime(9, 0).atZone(zone)      // 오전 9시 전 — 오늘 09:00
                continue                                                   // 18:00 넘었으면 다음 평일
            }
            return d.atTime(9, 0).atZone(zone)
        }
        return dt.plusHours(24)
    }

    /** 절전 중 다음에 로컬 시계만 다시 볼 간격(ms) — 최대 maxMs(기본 15분)로 자른다 */
    fun sleepCheckDelayMs(dt: ZonedDateTime, holidays: Map<String, String>, maxMs: Long = 15 * 60 * 1000L): Long {
        val wake = nextAwake(dt, holidays)
        val ms = Duration.between(dt, wake).toMillis()
        if (ms <= 0) return 0L
        return minOf(ms, maxMs)
    }

    /** 공휴일 캐시 글자("2026-12-25=크리스마스;2027-01-01=신정") → 표 */
    fun decodeHolidays(text: String?): Map<String, String> {
        val t = (text ?: "").trim()
        if (t.isEmpty()) return emptyMap()
        val out = LinkedHashMap<String, String>()
        for (part in t.split(';')) {
            val line = part.trim()
            if (line.isEmpty()) continue
            val eq = line.indexOf('=')
            val date = (if (eq >= 0) line.substring(0, eq) else line).trim()
            if (!DATE_RE.matches(date)) continue
            val name = if (eq >= 0) line.substring(eq + 1).trim() else ""
            out[date] = name
        }
        return out
    }

    fun encodeHolidays(map: Map<String, String>): String {
        val out = ArrayList<String>()
        for ((k, v) in map) {
            val d = k.trim()
            if (!DATE_RE.matches(d)) continue
            out.add(d + "=" + (v ?: "").replace(";", " ").replace("=", " ").trim())
        }
        out.sort()
        return out.joinToString(";")
    }

    /**
     * 서버가 준 push_rules/push_key JSON({holidays:{'YYYY-MM-DD':'이름',…}}) → 표.
     * JSON 이 아니거나 holidays 가 없으면 빈 표(담아 둔 값을 지우지 않게 서비스가 판단한다).
     */
    fun parseHolidaysJson(json: String?): Map<String, String> {
        val t = (json ?: "").trimStart()
        if (!t.startsWith("{")) return emptyMap()
        val out = LinkedHashMap<String, String>()
        val at = t.indexOf("\"holidays\"")
        if (at < 0) return out
        var i = t.indexOf('{', at)
        if (i < 0) return out
        val re = Regex("\"(\\d{4}-\\d{2}-\\d{2})\"\\s*:\\s*\"([^\"]*)\"")
        var depth = 0
        var end = -1
        for (j in i until t.length) {
            val c = t[j]
            if (c == '{') depth++
            else if (c == '}') { depth--; if (depth == 0) { end = j; break } }
        }
        val sub = if (end > i) t.substring(i, end + 1) else t.substring(i)
        for (m in re.findAll(sub)) {
            val d = m.groupValues[1]
            val n = m.groupValues[2].replace("\\\"", "\"").replace("\\\\", "\\")
            out[d] = n
        }
        return out
    }

    /** 내장 공휴일 + 캐시(서버 공휴일 탭) 합친 표 — 같은 날짜는 캐시(서버)가 이긴다 */
    fun holidaysWith(cachedText: String?): Map<String, String> {
        val out = LinkedHashMap<String, String>(DEFAULT_HOLIDAYS)
        out.putAll(decodeHolidays(cachedText))
        return out
    }

    /** 절전 해제 안내에 쓰는 기본 시간대 */
    val KST: ZoneId = ZoneId.of("Asia/Seoul")
}
