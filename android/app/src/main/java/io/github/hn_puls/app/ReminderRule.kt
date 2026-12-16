package io.github.hn_puls.app

/**
 * 구간별 출발 미리 알림 규칙 (v2.1.0 · 2026-12-16)
 *
 * chris님 지시:
 *   "읍내 10분전 알림 면단위 20분전알림 / 장거리 해남에서 출발시 15분전 알림 /
 *    장거리 해남에서출발 해서 목적지가 목포 영암이면 50분전 알림 / 광주에서 타서 해남올경우 1시간30분전 알림"
 *
 * 배차 한 줄의 구간(route)을 출발지/경유지/도착지로 나눠 **배차 시각 몇 분 전**에 알릴지 정한다.
 *  1) 광주에서 탑승(출발지가 광주) → 해남 방면 ................ 90분 전
 *  2) 해남 출발 → 목적지 목포·영암(남악·삼호 포함) ............ 50분 전
 *  3) 그 밖의 관외·장거리(강진·완도·광주·서울 …) ............. 15분 전
 *  4) 해남 13개 면 단위에서 출발(삼산·화산·현산·송지 …) ....... 20분 전
 *  5) 나머지 해남 읍내 이동 ................................. 10분 전
 * 위 순서대로 먼저 맞는 규칙 하나를 쓴다(예: '현산 - 목포치과'는 2)에 먼저 걸려 50분 전).
 */
object ReminderRule {
    const val MIN_TOWN = 10       // 해남 읍내
    const val MIN_MYEON = 20      // 해남 면 단위
    const val MIN_LONG = 15       // 관외·장거리
    const val MIN_MOKPO = 50      // 목적지 목포·영암
    const val MIN_GWANGJU = 90    // 광주에서 타서 해남으로

    /** 폰을 늦게 켰을 때 옛 알림이 몰아서 울리지 않게 — 알림 시각에서 이만큼 지나면 건너뛴다 */
    const val GRACE_MIN = 15

    /** 해남군 13개 면 — 여기서 출발하면 픽업까지 시간이 더 걸린다 */
    private val MYEON = listOf(
        "삼산", "화산", "현산", "송지", "북평", "북일", "옥천",
        "계곡", "마산", "황산", "산이", "문내", "화원"
    )

    /** 웹앱 `LONG_PLACES`·Apps Script `LONG_PLACES` 와 같은 관외 지명 목록(해남·해남군은 관내라 뺀다) */
    private val LONG_PLACES = listOf(
        "목포", "광주", "영암", "강진", "완도", "진도", "화순", "나주", "순천", "여수", "담양",
        "장흥", "보성", "무안", "함평", "신안", "장성", "곡성", "구례", "고흥", "광양", "전주", "남원",
        "순창", "부산", "서울", "대구", "대전", "울산", "제주", "창원", "진주", "김해", "익산", "군산",
        "정읍", "보령"
    )

    /** 목적지가 목포·영암 생활권이면 50분 전 (남악은 무안이지만 목포 생활권, 삼호는 영암) */
    private val MOKPO_SIDE = listOf("목포", "영암", "남악", "삼호")

    private val ARROW = Regex("\\s*(?:→|⇒|➡|->|=>)\\s*")
    private val DASH_SPACED = Regex("\\s+[-–—~∼]\\s+")
    private val DASH_TIGHT = Regex("(?<!\\d)[-–—~∼](?!\\d)")
    private val TIME_RE = Regex("^(\\d{1,2})[:：](\\d{2})$")

    private fun squash(s: String): String = s.replace(Regex("\\s+"), "")

    /** '주공 2차 - 우체국' · '북일 → 해남 터미널' → [출발지, (경유지…), 도착지] */
    fun splitRoute(route: String?): List<String> {
        val t = (route ?: "").trim()
        if (t.isEmpty()) return emptyList()
        var parts = t.split(ARROW).map { it.trim() }.filter { it.isNotEmpty() }
        if (parts.size < 2) parts = t.split(DASH_SPACED).map { it.trim() }.filter { it.isNotEmpty() }
        if (parts.size < 2) parts = t.split(DASH_TIGHT).map { it.trim() }.filter { it.isNotEmpty() }
        return if (parts.isEmpty()) listOf(t) else parts
    }

    /** 출발지 → 도착지 (한 곳만 적힌 줄은 출발지로 본다) */
    fun fromTo(route: String?): Pair<String, String> {
        val parts = splitRoute(route)
        return when {
            parts.size >= 2 -> parts.first() to parts.last()
            parts.size == 1 -> parts[0] to ""
            else -> "" to ""
        }
    }

    /** 배차 시각 'H:MM' · 'HH:MM' · 'HH：MM' → 자정부터의 분. 못 읽으면 null */
    fun timeMinutes(time: String?): Int? {
        val t = (time ?: "").replace(Regex("\\s+"), "")
        val m = TIME_RE.matchEntire(t) ?: return null
        val h = m.groupValues[1].toIntOrNull() ?: return null
        val mi = m.groupValues[2].toIntOrNull() ?: return null
        if (h !in 0..23 || mi !in 0..59) return null
        return h * 60 + mi
    }

    /** 배차 시각 몇 분 전에 알릴지 — 10 / 15 / 20 / 50 / 90 */
    fun minutesBefore(route: String?, memo: String? = null): Int {
        val text = route?.takeIf { it.isNotBlank() } ?: (memo ?: "")
        val parts = splitRoute(text)
        val all = squash(parts.joinToString(""))
        if (all.isEmpty()) return MIN_TOWN

        val from = squash(parts.first())
        val to = if (parts.size >= 2) squash(parts.last()) else ""
        val mid = if (parts.size >= 3) parts.subList(1, parts.size - 1).map { squash(it) } else emptyList()

        // 1) 광주에서 타고 해남으로 오는 구간 — 1시간 30분 전
        //    (한 곳만 적힌 '광주조대병원' 같은 도착지는 출발지가 아니므로 90분 전이 아니다)
        val gwangjuBoarding = parts.size >= 2 && (from.contains("광주") || mid.any { it.contains("광주") })
        val gwangjuSingle = parts.size == 1 && all.contains("광주") && all.contains("해남")
        if (gwangjuBoarding || gwangjuSingle) return MIN_GWANGJU

        // 2) 해남 출발 → 목적지가 목포·영암 — 50분 전
        val dest = if (to.isNotEmpty()) to else if (parts.size == 1) from else ""
        if (dest.isNotEmpty() && MOKPO_SIDE.any { dest.contains(it) }) return MIN_MOKPO

        // 3) 그 밖의 관외·장거리 — 15분 전
        if (LONG_PLACES.any { all.contains(it) }) return MIN_LONG
        if (all.contains("관외") || all.contains("장거리")) return MIN_LONG

        // 4) 해남 면 단위에서 출발 — 20분 전
        if (from.isNotEmpty() && (MYEON.any { from.contains(it) } || from.contains("면"))) return MIN_MYEON

        // 5) 해남 읍내 — 10분 전
        return MIN_TOWN
    }

    /** 알림 제목에 쓸 '10분 전' · '1시간 30분 전' */
    fun label(min: Int): String = if (min >= 60) {
        val h = min / 60
        val m = min % 60
        if (m == 0) "${h}시간 전" else "${h}시간 ${m}분 전"
    } else "${min}분 전"

    /** '9:10' → '09:10' (알림에는 시계처럼 두 자리로) */
    fun hhmm(time: String?): String {
        val m = timeMinutes(time) ?: return (time ?: "").trim()
        return "%02d:%02d".format(m / 60, m % 60)
    }

    /** `[3329호 10분 전] 09:10 김금숙` */
    fun title(veh: String, time: String, name: String, lead: Int): String {
        val sb = StringBuilder("[")
        if (veh.isNotEmpty()) sb.append(veh).append("호 ")
        sb.append(label(lead)).append("] ")
        if (time.isNotBlank()) sb.append(hhmm(time)).append(' ')
        sb.append(name.replace(Regex("\\s+"), " ").trim())
        return sb.toString().replace(Regex("\\s+"), " ").trim()
    }

    /** `주공 2차 → 우체국` */
    fun body(route: String?): String {
        val (from, to) = fromTo(route)
        return when {
            from.isNotEmpty() && to.isNotEmpty() -> "$from → $to"
            from.isNotEmpty() -> from
            else -> "곧 출발 시간입니다"
        }
    }
}
