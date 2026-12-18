package io.github.hn_puls.app

import java.time.Duration
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 전용 기상 알람 규칙 (v2.1.15)
 *
 * 왜 있나 — 박대리(`대리`) 폰에서 3329 첫 배차 시각·요일·방학·연차에 맞춰 아침에 깨워 주는 알람.
 * 규칙은 웹 `index.html` 의 morningRuleFor 와 **같은 표**다(한쪽만 바뀌면 시험에서 잡는다).
 *
 *  · 알람 금지: 토요일, 일요일, 한국 공휴일(SleepPolicy 표), 그 날 3329 / 박대리 연차
 *  · 06:20 알람:
 *      - 화요일 (단, 1월·8월 방학 기간은 화요일 규칙을 쓰지 않는다)
 *      - 또는 그 날 3329 배차 중 가장 이른 출발 시각이 08:59 이하(08:00대 포함)
 *  · 07:20 알람:
 *      - 그 밖 — 09:00 이후 첫 배차, 3329 배차가 없는 날, 1월·8월 방학 기간 화요일
 *
 * android.jar 에 기대지 않는 순수 Kotlin 이라 단위 시험(MorningAlarmRuleTest)에서 그대로 돌려 볼 수 있다.
 */
object MorningAlarmRule {
    const val VEH = "3329"
    const val DRIVER = "박대리"
    const val TIME_EARLY = 6 * 60 + 20    // 06:20
    const val TIME_LATE = 7 * 60 + 20     // 07:20
    /** v103 — 3329 배차가 없는 평일의 기상 알람 시각 09:00 */
    const val TIME_NONE = 9 * 60
    const val US_FROM_MIN = 8 * 60        // 08:00 KST — 미국장 아침 알림 창 시작
    const val US_TO_MIN = 8 * 60 + 10     // 08:10 KST — 미국장 아침 알림 창 끝(분 포함)
    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    data class Plan(
        val date: LocalDate,
        val on: Boolean,
        val minutes: Int,      // 꺼짐이면 0 · 380(06:20) · 440(07:20)
        val time: String,      // "06:20" · "07:20" (꺼짐이면 "")
        val reason: String,    // 미리보기 사유 — "화요일" · "08:10 배차" · "일정 없음" · "주말" …
        val code: String       // tuesday · dispatch8 · dispatch9 · none · vacation_tuesday · weekend · holiday · leave
    ) {
        fun atTime(zone: ZoneId = KST): ZonedDateTime =
            date.atTime(LocalTime.of(minutes / 60, minutes % 60)).atZone(zone)
    }

    fun hhmm(min: Int): String {
        val h = min / 60
        val m = min % 60
        return (if (h < 10) "0" else "") + h + ":" + (if (m < 10) "0" else "") + m
    }

    /** "07:20" → 440 (못 읽으면 null) */
    fun parseHm(text: String?): Int? {
        val m = Regex("^(\\d{1,2}):(\\d{2})$").matchEntire((text ?: "").trim()) ?: return null
        val h = m.groupValues[1].toIntOrNull() ?: return null
        val mi = m.groupValues[2].toIntOrNull() ?: return null
        if (h !in 0..23 || mi !in 0..59) return null
        return h * 60 + mi
    }

    /** 기상 알람은 정확히 `대리` 직책에게만 */
    fun isDaeri(role: String?): Boolean = (role ?: "").trim() == "대리"

    /** 기상 알람음 번호 — 0(폰 기본 알람음) 또는 1~30(알림음 목록), 범위 밖은 가까운 값으로 (v2.1.16) */
    fun soundIdOf(v: Int): Int = if (v <= 0) 0 else v.coerceIn(1, 30)

    /** 「10초 뒤 테스트」 지연(초) — 0 이하면 10초, 너무 길면 1시간으로 자른다 (v2.1.16) */
    fun testDelaySec(v: Int): Int = if (v <= 0) 10 else v.coerceIn(1, 3600)

    /** v103 — 기상 알람 뒤 추가 알람 간격(분): +10분 · +20분 */
    val FOLLOW_OFFSETS = intArrayOf(10, 20)

    /** v103 — 기준 알람 시각(분)에 간격(분)을 더한 시각(분) — 06:20 + 10 = 06:30, 07:20 + 20 = 07:40 */
    fun followMinute(base: Int, offset: Int): Int = ((base + offset) % 1440 + 1440) % 1440

    /** v103 — 추가 알람 시각 문자열 목록 (예: 380 → ["06:30", "06:40"]) */
    fun followTimes(base: Int): List<String> = FOLLOW_OFFSETS.map { hhmm(followMinute(base, it)) }

    /**
     * 그 날 하루의 알람 계획.
     * @param holidayName 그 날 공휴일 이름(없으면 ""/null)
     * @param leave 그 날 3329/박대리 연차인가
     * @param earliest3329 그 날 3329 의 가장 이른 출발 시각(분) — 배차가 없으면 null 이나 -1
     */
    fun evaluate(date: LocalDate, holidayName: String?, leave: Boolean, earliest3329: Int?): Plan {
        val dow = date.dayOfWeek.value                 // 1=월 … 6=토, 7=일
        if (dow == 6 || dow == 7) return Plan(date, false, 0, "", "주말", "weekend")
        val hol = (holidayName ?: "").trim()
        if (hol.isNotEmpty()) return Plan(date, false, 0, "", hol, "holiday")
        if (leave) return Plan(date, false, 0, "", "박대리 연차", "leave")
        val month = date.monthValue
        val tue = dow == 2 && month != 1 && month != 8
        val vacTue = dow == 2 && (month == 1 || month == 8)   // 1월·8월 화요일(방학)
        val e = earliest3329 ?: -1
        /* v103 최종 규칙 — 모두 3329 배차 연동. 배차가 없는 평일(화요일 포함)은 09:00 · 배차 없음 */
        if (e < 0) return Plan(date, true, TIME_NONE, "09:00", "배차 없음", "none")
        val early = e <= 8 * 60 + 59                    // 08:59 이하(08:00~08:59 · 8시 이전 포함)
        if (tue) return Plan(date, true, TIME_EARLY, "06:20", "화요일", "tuesday")
        if (early) return Plan(date, true, TIME_EARLY, "06:20", hhmm(e) + " 배차", "dispatch8")
        val pre = if (vacTue) "방학 화요일 · " else ""
        return Plan(date, true, TIME_LATE, "07:20", pre + hhmm(e) + " 배차", if (vacTue) "vacation_tuesday" else "dispatch9")
    }

    /** 지금 이후 처음 켜지는 알람 — days 일 안에 없으면 null */
    fun nextAlarm(
        now: ZonedDateTime,
        holidays: Map<String, String>,
        leaveDates: Set<String>,
        earliestByDate: Map<String, Int>,
        days: Int = 45
    ): Plan? {
        for (i in 0 until days) {
            val d = now.toLocalDate().plusDays(i.toLong())
            val iso = d.toString()
            val p = evaluate(d, holidays[iso], leaveDates.contains(iso), earliestByDate[iso])
            if (!p.on) continue
            if (!p.atTime(now.zone).isAfter(now)) continue
            return p
        }
        return null
    }

    // ── 08:00 미국장 아침 알림 깨우기 (v2.1.15) ─────────────────────────────
    /** 08:00~08:10 KST — 서버가 미국장 마감 등락을 판정해 공지 통로로 내려 주는 창(매일) */
    fun inUsMarketWindow(now: ZonedDateTime): Boolean {
        val m = now.hour * 60 + now.minute
        return m in US_FROM_MIN..US_TO_MIN
    }

    /** 절전 중이라도 대리 기기는 이 창에서 서버 ?action=notice 를 1번 확인한다 */
    fun usNoticeAllowed(now: ZonedDateTime, role: String?): Boolean =
        isDaeri(role) && inUsMarketWindow(now)

    /**
     * 절전 중 다음 확인까지의 지연(ms) — 대리 기기는 08:00 정시에 깨어나도록
     * 08:00 이전이면 그 시각까지로 줄인다(이미 08:00 을 지났으면 그대로 maxMs).
     */
    fun usSleepDelayMs(now: ZonedDateTime, role: String?, maxMs: Long): Long {
        if (!isDaeri(role)) return maxMs
        val m = now.hour * 60 + now.minute
        if (m >= US_FROM_MIN) return maxMs
        val wake = now.toLocalDate().atTime(8, 0).atZone(now.zone)
        val ms = Duration.between(now, wake).toMillis()
        if (ms <= 0L) return maxMs
        return minOf(ms, maxMs)
    }
}
