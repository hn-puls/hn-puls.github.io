package io.github.hn_puls.app

import java.time.Duration
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 전용 기상 알람 규칙 (v2.1.17 · 알람 탭 설정 + 예약현황 연동)
 *
 * 왜 있나 — 박대리(`대리`) 폰에서 3329 첫 배차 시각·요일·방학·연차·예약현황에 맞춰 아침에 깨워 주는 알람.
 * 규칙은 웹 `index.html` 의 morningRuleFor 와 **같은 표**다(한쪽만 바뀌면 시험에서 잡는다).
 *
 * 기본값(사용자가 알람 탭에서 바꿀 수 있다 — Config):
 *  · 알람 금지: 토요일, 일요일, 한국 공휴일(SleepPolicy 표), 그 날 3329 / 박대리 연차 (달력 연동 ON 일 때)
 *  · 06:20 (earlyMin) — 08시대 배차: 화요일(1·8월 방학 제외) · 목요일(은광 대체) · 금요일(은광) 등
 *      그 날 3329 첫 배차(일일 배차 탭) 또는 예약현황의 3329/미정 예약 시각이 08:59 이하
 *  · 07:20 (lateMin) — 09시대 이후 첫 배차 (월요일·수요일 09시대 등)
 *  · 07:20 (noneMin) — 배차·예약이 없는 평일 (기존 09:00 에서 07:20 으로 변경)
 *  · 울림 반복 — 기준 시각부터 intervalMin(기본 5분) 간격으로 durationMin(기본 60분) 동안.
 *      예: 07:20 → 07:20, 07:25, …, 08:20 (13번). 「알람 해제」는 지금 알람만, 「전체해제」는 오늘 남은 알람까지.
 *
 * android.jar 에 기대지 않는 순수 Kotlin 이라 단위 시험(MorningAlarmRuleTest)에서 그대로 돌려 볼 수 있다.
 */
object MorningAlarmRule {
    const val VEH = "3329"
    const val DRIVER = "박대리"
    const val TIME_EARLY = 6 * 60 + 20    // 06:20
    const val TIME_LATE = 7 * 60 + 20     // 07:20
    /** v2.1.17 — 3329 배차·예약이 없는 평일의 기본 기상 알람 시각 07:20 (v103 의 09:00 에서 변경) */
    const val TIME_NONE = 7 * 60 + 20
    const val DEFAULT_INTERVAL_MIN = 5
    const val DEFAULT_DURATION_MIN = 60
    const val MAX_INTERVAL_MIN = 60
    const val MAX_DURATION_MIN = 180
    const val US_FROM_MIN = 8 * 60        // 08:00 KST — 미국장 아침 알림 창 시작
    const val US_TO_MIN = 8 * 60 + 10     // 08:10 KST — 미국장 아침 알림 창 끝(분 포함)
    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    /**
     * v2.1.17 — 알람 탭에서 사용자가 바꾸는 설정(웹 `ds.morning.cfg.v1` 과 같은 값).
     *  · calOn: 달력 연차·주말·공휴일 자동 제외(기본 true)
     *  · earlyMin / lateMin / noneMin: 08시대 / 09시대 이후 / 배차 없는 평일 기상 시각(분)
     *  · intervalMin / durationMin: 반복 간격(분)·총 반복 시간(분) — 기본 5분·60분
     *  · randomCorner: 전체해제 버튼을 화면 네 모서리 중 랜덤 위치에 둘지(기본 true)
     */
    data class Config(
        val calOn: Boolean = true,
        val earlyMin: Int = TIME_EARLY,
        val lateMin: Int = TIME_LATE,
        val noneMin: Int = TIME_NONE,
        val intervalMin: Int = DEFAULT_INTERVAL_MIN,
        val durationMin: Int = DEFAULT_DURATION_MIN,
        val randomCorner: Boolean = true
    ) {
        fun sanitized(): Config = Config(
            calOn = calOn,
            earlyMin = cleanMin(earlyMin, TIME_EARLY),
            lateMin = cleanMin(lateMin, TIME_LATE),
            noneMin = cleanMin(noneMin, TIME_NONE),
            intervalMin = if (intervalMin in 1..MAX_INTERVAL_MIN) intervalMin else DEFAULT_INTERVAL_MIN,
            durationMin = if (durationMin in 1..MAX_DURATION_MIN) durationMin else DEFAULT_DURATION_MIN,
            randomCorner = randomCorner
        )
    }

    data class Plan(
        val date: LocalDate,
        val on: Boolean,
        val minutes: Int,      // 꺼짐이면 0 · 380(06:20) · 440(07:20) 등 설정값
        val time: String,      // "06:20" · "07:20" (꺼짐이면 "")
        val reason: String,    // 미리보기 사유 — "08:10 배차" · "08:00 예약" · "배차 없음" · "주말" …
        val code: String,      // dispatch8 · dispatch9 · none · weekend · holiday · leave
        val src: String = "",       // dispatch · reserve · none · calendar
        val srcLabel: String = ""   // 배차 · 예약사항 · 배차 없음 · 주말 · 공휴일 · 달력 연차
    ) {
        fun atTime(zone: ZoneId = KST): ZonedDateTime =
            date.atTime(LocalTime.of(minutes / 60, minutes % 60)).atZone(zone)
    }

    fun cleanMin(v: Int, def: Int): Int = if (v in 0..1439) v else def

    fun hhmm(min: Int): String {
        val m = ((min % 1440) + 1440) % 1440
        val h = m / 60
        val mi = m % 60
        return (if (h < 10) "0" else "") + h + ":" + (if (mi < 10) "0" else "") + mi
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

    /**
     * v2.1.17 — 기준 시각에서 울리는 반복 알람 간격 목록(분).
     *   기본 5분·60분 → [0, 5, 10, …, 60] (13개). 「알람 해제」는 지금 것만 끄고 다음 간격이 이어진다.
     */
    fun offsetList(intervalMin: Int = DEFAULT_INTERVAL_MIN, durationMin: Int = DEFAULT_DURATION_MIN): List<Int> {
        val itv = if (intervalMin in 1..MAX_INTERVAL_MIN) intervalMin else DEFAULT_INTERVAL_MIN
        val dur = if (durationMin in 1..MAX_DURATION_MIN) durationMin else DEFAULT_DURATION_MIN
        val out = ArrayList<Int>()
        var o = 0
        while (o <= dur) { out.add(o); o += itv }
        return out
    }

    /** 기준 알람 시각(분)에 간격(분)을 더한 시각(분) — 06:20 + 10 = 06:30, 07:20 + 20 = 07:40 */
    fun followMinute(base: Int, offset: Int): Int = ((base + offset) % 1440 + 1440) % 1440

    /** 반복 알람 시각 문자열 목록(기준 +0 제외) — 380 → ["06:25", "06:30", …, "07:20"] */
    fun followTimes(base: Int, intervalMin: Int = DEFAULT_INTERVAL_MIN, durationMin: Int = DEFAULT_DURATION_MIN): List<String> =
        offsetList(intervalMin, durationMin).drop(1).map { hhmm(followMinute(base, it)) }

    // ── v2.1.18 요일별·시간별 알람 (복수 등록 · 개별 ON/OFF) ──────────────────
    /** 요일별 알람은 최대 12개 */
    const val MAX_CUSTOM_ALARMS = 12
    /** 요일 이름 — 1=월 … 7=일 (java.time.DayOfWeek.value 와 같다) */
    val DAY_KO = arrayOf("", "월", "화", "수", "목", "금", "토", "일")

    /**
     * v2.1.18 — 사용자가 요일별로 정하는 알람 한 개.
     *  · minutes: 자정부터의 분(0..1439)
     *  · days: 1=월 … 7=일 목록(비어 있으면 울리지 않는다)
     *  · on: 개별 ON/OFF
     */
    data class CustomAlarm(
        val id: String = "",
        val minutes: Int = 7 * 60,
        val days: List<Int> = emptyList(),
        val on: Boolean = true
    ) {
        fun clean(): CustomAlarm = CustomAlarm(
            id = id.replace("|", "").replace(";", "").trim().take(20).ifEmpty { "c" },
            minutes = cleanMin(minutes, 7 * 60),
            days = days.filter { it in 1..7 }.distinct().sorted(),
            on = on
        )
        /** "월수금" 처럼 이어 붙인 요일 이름 */
        fun dayLabel(): String = days.joinToString("") { DAY_KO[it] }
    }

    /** 알람 목록 저장 문자열 — "id|분|1,3,5|1;id|분|…|0" (기기 Prefs 에 담는다) */
    fun encodeCustomList(list: List<CustomAlarm>): String {
        val out = ArrayList<String>()
        for (a in list) {
            if (out.size >= MAX_CUSTOM_ALARMS) break
            val c = a.clean()
            out.add(c.id + "|" + c.minutes + "|" + c.days.joinToString(",") + "|" + (if (c.on) "1" else "0"))
        }
        return out.joinToString(";")
    }

    /** 저장 문자열 → 알람 목록 */
    fun decodeCustomList(text: String?): List<CustomAlarm> {
        val out = ArrayList<CustomAlarm>()
        val t = (text ?: "").trim()
        if (t.isEmpty()) return out
        for (part in t.split(';')) {
            if (out.size >= MAX_CUSTOM_ALARMS) break
            val f = part.split('|')
            if (f.size < 4) continue
            val id = f[0].trim()
            val min = f[1].trim().toIntOrNull() ?: continue
            if (min !in 0..1439) continue
            val days = ArrayList<Int>()
            for (s in f[2].split(',')) {
                val d = s.trim().toIntOrNull() ?: continue
                if (d in 1..7 && !days.contains(d)) days.add(d)
            }
            out.add(CustomAlarm(id, min, days.sorted(), f[3].trim() == "1").clean())
        }
        return out
    }

    /**
     * v111 — 요일별 알람 달력 연동으로 '안 울리는 날' 집합.
     *  · calOn 이 false 면 빈 집합(달력 연동 끔 — 공휴일·연차에도 울린다).
     *  · 켜져 있으면 ① 공휴일(앱 내장 + 서버 '공휴일' 탭 holidays) ② 박대리 연차(달력에서 읽은 leaveDates)
     *    ③ 웹이 넘겨 준 skipDays(같은 두 가지의 앞으로 60일 목록)만 넣는다.
     *  · 다른 직원 연차(김재성·위주임 등)는 들어오지 않는다 — 박대리 알람은 그대로 울린다.
     *  · 요일별 알람은 배차 유무를 보지 않는다(배차 0건인 평일도 설정한 요일·시각이면 울림 — ignoreDispatch).
     */
    fun customSkipDays(
        calOn: Boolean,
        holidays: Map<String, String>,
        leaveDates: Set<String>,
        webSkip: Set<String> = emptySet()
    ): Set<String> {
        if (!calOn) return emptySet()
        val out = LinkedHashSet<String>()
        out.addAll(holidays.keys)
        out.addAll(leaveDates)
        out.addAll(webSkip)
        return out
    }

    /**
     * 이 알람이 지금 이후 처음 울리는 회차의 날짜 — 오늘 반복 창이 아직 남아 있으면 오늘.
     *  · lastOffsetMin: 기준 시각부터 마지막 반복 슬롯까지의 간격(분) — 이 시각이 지났으면 다음 회차로 넘어간다.
     *  · skipIso: 오늘 알람 전체해제로 건너뛸 날짜(YYYY-MM-DD, 없으면 "")
     *  · skipDays: v111 달력 연동으로 건너뛸 날짜(공휴일 · 박대리 연차) — 없으면 건너뛰지 않는다
     *  · 배차 유무는 보지 않는다(ignoreDispatch) — 요일·시각만 맞으면 배차 0건인 날도 울린다.
     */
    fun customOccurrence(
        alarm: CustomAlarm, now: ZonedDateTime, lastOffsetMin: Int, skipIso: String = "",
        skipDays: Set<String> = emptySet()
    ): LocalDate? {
        if (!alarm.on || alarm.days.isEmpty()) return null
        val c = alarm.clean()
        val off = if (lastOffsetMin in 0..MAX_DURATION_MIN) lastOffsetMin else DEFAULT_DURATION_MIN
        val nowMs = now.toInstant().toEpochMilli()
        val today = now.toLocalDate()
        for (i in 0..45) {
            val d = today.plusDays(i.toLong())
            if (c.days.indexOf(d.dayOfWeek.value) < 0) continue
            if (skipIso.isNotEmpty() && d.toString() == skipIso) continue
            if (skipDays.contains(d.toString())) continue
            val base = d.atTime(c.minutes / 60, c.minutes % 60).atZone(now.zone)
            val last = base.plusMinutes(off.toLong()).toInstant().toEpochMilli()
            if (last > nowMs + 500L) return d
        }
        return null
    }

    /**
     * 그 날 하루의 알람 계획.
     * @param holidayName 그 날 공휴일 이름(없으면 ""/null)
     * @param leave 그 날 3329/박대리 연차인가
     * @param earliest3329 그 날 일일 배차 탭의 3329 가장 이른 출발 시각(분) — 배차가 없으면 null 이나 -1
     * @param cfg 알람 탭 설정(기본값은 위 상수)
     * @param earliestReserve 그 날 예약현황의 3329/미정 가장 이른 예약 시각(분) — 없으면 null 이나 -1
     */
    fun evaluate(
        date: LocalDate, holidayName: String?, leave: Boolean, earliest3329: Int?,
        cfg: Config = Config(), earliestReserve: Int? = null
    ): Plan {
        val c = cfg.sanitized()
        val dow = date.dayOfWeek.value                 // 1=월 … 6=토, 7=일
        if (c.calOn) {
            if (dow == 6 || dow == 7) return Plan(date, false, 0, "", "주말", "weekend", "calendar", "주말")
            val hol = (holidayName ?: "").trim()
            if (hol.isNotEmpty()) return Plan(date, false, 0, "", hol, "holiday", "calendar", "공휴일")
            if (leave) return Plan(date, false, 0, "", "박대리 연차", "leave", "calendar", "달력 연차")
        }
        val d = earliest3329?.takeIf { it >= 0 } ?: -1
        val r = earliestReserve?.takeIf { it >= 0 } ?: -1
        val e = when {
            d >= 0 && r >= 0 -> minOf(d, r)
            d >= 0 -> d
            else -> r
        }
        val fromReserve = r >= 0 && (d < 0 || r < d)
        val src = if (fromReserve) "reserve" else "dispatch"
        val srcLabel = if (fromReserve) "예약사항" else "배차"
        if (e < 0) return Plan(date, true, c.noneMin, hhmm(c.noneMin), "배차 없음", "none", "none", "배차 없음")
        val word = if (fromReserve) " 예약" else " 배차"
        /* v2.1.17 기본 규칙 — 08시대(08:59 이하) 배차·예약 → 06:20 · 09시대 이후 → 07:20 (화·목·금 화요일 특례는 08시대 규칙에 포함) */
        if (e <= 8 * 60 + 59) {
            return Plan(date, true, c.earlyMin, hhmm(c.earlyMin), hhmm(e) + word, "dispatch8", src, srcLabel)
        }
        return Plan(date, true, c.lateMin, hhmm(c.lateMin), hhmm(e) + word, "dispatch9", src, srcLabel)
    }

    /** 지금 이후 처음 켜지는 알람 — days 일 안에 없으면 null */
    fun nextAlarm(
        now: ZonedDateTime,
        holidays: Map<String, String>,
        leaveDates: Set<String>,
        earliestByDate: Map<String, Int>,
        days: Int = 45,
        cfg: Config = Config(),
        reserveByDate: Map<String, Int> = emptyMap()
    ): Plan? {
        for (i in 0 until days) {
            val d = now.toLocalDate().plusDays(i.toLong())
            val iso = d.toString()
            val p = evaluate(d, holidays[iso], leaveDates.contains(iso), earliestByDate[iso], cfg, reserveByDate[iso])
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
