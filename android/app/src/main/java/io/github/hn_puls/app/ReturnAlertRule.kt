package io.github.hn_puls.app

/**
 * ↩ 차량 복귀 출발 알림 규칙 (v2.1.5)
 *
 * 서버 `vret` 응답(오늘 KST 것만): `{ "3329": { date, time, at, by } }`.
 *  - 앱을 닫아 둔 백그라운드 서비스가 30초마다 `vret`(또는 `tabs` 응답의 `vret`)를 읽어
 *    **이전 스냅샷에 없던 새 복귀**(또는 `time`·`at` 이 바뀐 복귀)가 생겼을 때만 알린다.
 *  - `date` 가 오늘(KST)이 아니거나 `time` 이 비면 무시한다.
 *  - 내가 누른 복귀(`by` 가 내 직책과 같거나, 내가 방금 누른 차량)는 내 기기에서 생략한다.
 *  - 복귀 알림은 퇴근길 등 18시 이후에도 오므로 09~18시 창에 묶지 않는다(웹 정책과 동일).
 */
data class VehicleReturn(val veh: String, val date: String, val time: String, val at: Long, val by: String)

object ReturnAlertRule {
    const val MINE_KEEP_MS = 120_000L     // 내가 누른 차량 — 웹앱 VRET_MINE 과 같은 2분

    /** 이전 스냅샷과 비교해 새로 생기거나 바뀐 오늘의 복귀만 — 서버 순서를 지킨다 */
    fun fresh(current: List<VehicleReturn>, previous: List<VehicleReturn>, today: String): List<VehicleReturn> {
        val prev = HashMap<String, VehicleReturn>()
        for (e in previous) prev[e.veh] = e
        return current.filter { e ->
            if (e.date != today || e.time.isBlank()) return@filter false
            val old = prev[e.veh]
            old == null || old.date != e.date || old.time != e.time || old.at != e.at
        }
    }

    /** 내가 누른 복귀인가 — 내 직책(`by`)이거나, 이 기기에서 방금 누른 차량(2분) */
    fun isMine(e: VehicleReturn, role: String, mineVeh: String, mineAt: Long, nowMs: Long): Boolean {
        val r = role.replace(Regex("\\s+"), "")
        val b = e.by.replace(Regex("\\s+"), "")
        if (r.isNotEmpty() && b == r) return true
        if (mineVeh.isNotEmpty() && mineVeh == e.veh && mineAt > 0L) {
            val gap = nowMs - mineAt
            if (gap in 0..MINE_KEEP_MS) return true
        }
        return false
    }

    /** 알림 제목 — 「[3329 복귀] 18:40 복귀 출발」 */
    fun title(e: VehicleReturn): String =
        "[" + e.veh.replace(Regex("\\s+"), "") + " 복귀] " + e.time.trim() + " 복귀 출발"

    /** 알림 본문 — 웹앱 vretAlert 과 같은 문구 */
    fun body(e: VehicleReturn): String {
        val by = e.by.trim()
        return (if (by.isEmpty()) "" else by + " · ") + "관제 TV에 「복귀중」으로 떴습니다"
    }

    /** 스냅샷 저장 문자열 — 한 줄에 차 한 대: veh \t date \t time \t at \t by */
    fun encode(list: List<VehicleReturn>): String =
        list.joinToString("\n") { listOf(it.veh, it.date, it.time, it.at.toString(), it.by).joinToString("\t") }

    fun decode(text: String?): List<VehicleReturn> {
        if (text.isNullOrEmpty()) return emptyList()
        val out = ArrayList<VehicleReturn>()
        for (line in text.split('\n')) {
            if (line.isEmpty()) continue
            val c = line.split('\t')
            if (c.size < 5) continue
            val veh = c[0].trim()
            val date = c[1].trim()
            val time = c[2].trim()
            if (veh.isEmpty() || date.isEmpty() || time.isEmpty()) continue
            out.add(VehicleReturn(veh, date, time, c[3].toLongOrNull() ?: 0L, c[4]))
        }
        return out
    }
}
