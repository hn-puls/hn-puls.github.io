package io.github.hn_puls.app

/**
 * 🔔 당일 배차 취소 변동 알림 문구 (v2.1.9)
 *
 * 웹앱 `sndAlertCancel`·`sw.js pushText`·Apps Script `pushMessage_` 의 취소 알림 규칙과 같은 모양.
 *   - 제목: `[3329] 박찬영 취소`
 *   - 본문: `09:00 평동 → 복지관 배차가 취소되었습니다`
 *           (시간 칸이 '취소'면 시간이 없어 `평동 → 복지관 배차가 취소되었습니다`,
 *            목적지 칸에 '취소'가 붙어 있으면 시간을 살려 `09:05 평동 → 복지관 배차가 취소되었습니다`)
 * 목적지 칸의 '취소'·'취소됨' 표시는 빼고 구간만 깔끔히 남긴다 — '취소' 한 단어뿐이면 빈칸.
 */
object CancelAlertRule {
    private val WS = Regex("\\s+")
    private val CANCEL_MARK = Regex("취소(?:됨)?")
    private val TRIM_SEP = Regex("^[-–—~,·/]+|[-–—~,·/]+$")
    private val DASH = Regex("\\s*[-–—~]\\s*")

    /** `[3329] 박찬영 취소` */
    fun title(item: RunItem): String {
        val veh = item.veh.replace(WS, "")
        val name = item.name.replace(WS, " ").trim()
        return "[$veh] $name 취소".replace(WS, " ").trim()
    }

    /** 목적지 칸에서 '취소' 표시를 지우고 구간을 `출발 → 도착` 으로 — 빈칸이면 "" */
    fun route(item: RunItem): String {
        var r = item.route.replace(CANCEL_MARK, " ").replace(WS, " ").trim()
        r = r.replace(TRIM_SEP, "").trim()
        if (r.isEmpty()) return ""
        return r.replace(DASH, " → ").replace(WS, " ").trim()
    }

    /** `09:00 평동 → 복지관 배차가 취소되었습니다` */
    fun body(item: RunItem): String {
        val r = route(item)
        val time = if (item.time.isBlank()) "" else ReminderRule.hhmm(item.time) + " "
        val rt = if (r.isEmpty()) "" else "$r "
        return (time + rt + "배차가 취소되었습니다").replace(WS, " ").trim()
    }
}

/**
 * 배차 스냅샷 비교 규칙 (v2.1.9)
 *
 * 웹앱 `sndCheck` 와 Apps Script `pushScan_` 의 취소 판정을 그대로 옮긴 것.
 *   - 기준선 스냅샷에는 지금처럼 배차 키를 문자열로 담고, 취소 건은 키 뒤에 `|취소` 가 붙는다.
 *     (웹 `sndTodayItems` 키와 같은 모양: `차량|시간|이름|취소`, 시간 칸 취소면 시간이 빈칸)
 *   - 새로 생긴 줄(비취소)은 늘 '추가' 알림.
 *   - 취소 건은 **기준선에 같은 차량·같은 이름의 취소 아닌 줄이 이미 있던 건**만 알린다
 *     (기존 배차가 새로 취소된 경우). 처음부터 취소였거나 이미 취소 상태이던 줄은 조용히 넘어간다.
 */
object DispatchDeltaRule {
    data class Snap(val veh: String, val time: String, val name: String, val cancel: Boolean)

    fun parseKey(key: String): Snap? {
        val p = key.split('|')
        if (p.size < 3) return null
        return Snap(p[0], p[1], p[2], p.size >= 4 && p[3] == "취소")
    }

    fun decode(keys: Collection<String>): List<Snap> = keys.mapNotNull { parseKey(it) }

    /** 기준선(이전 스냅샷 키)과 비교해 새로 알릴 배차(추가 + 새로 취소)만 — 서버 순서를 지킨다 */
    fun fresh(current: List<RunItem>, oldKeys: Collection<String>): List<RunItem> {
        val oldSet = oldKeys.toHashSet()
        val old = decode(oldKeys)
        return current.distinctBy { it.key }.filter { it ->
            if (it.key in oldSet) return@filter false
            if (!it.cancel) return@filter true
            val nm = it.name.replace(Regex("\\s+"), "")
            old.any { o -> !o.cancel && o.veh == it.veh && o.name == nm }
        }
    }
}
