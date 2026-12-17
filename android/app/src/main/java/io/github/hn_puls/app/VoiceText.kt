package io.github.hn_puls.app

/**
 * 음성 알림(21~30번)으로 읽을 문장 (v2.1.0) — 알림 제목과 따로, 귀로 듣기 좋은 말로 만든다.
 *   21·25·26·27·28·29 : 기본 문장  "3329호 9시 30분 김금숙님 배차가 추가되었습니다"
 *   22 간단 호출        "3329호 새 배차" · "10분 뒤 3329호" · "공지사항 도착"
 *   23 상세 읽기        "3329호 9시 30분 김금숙님, 주공 2차 → 우체국 배차가 추가되었습니다"
 *   24 다정한 안내      "안녕하세요, 3329호 새로운 배차 확인해 주세요"
 *   30 긴급 벨 + 음성   VoiceAlert 가 "확인 필요. " 를 앞에 붙인다
 */
object VoiceText {
    /** '9:10' → '9시 10분' (0분이면 '9시') */
    fun spokenTime(time: String?): String {
        val m = ReminderRule.timeMinutes(time) ?: return ""
        val h = m / 60
        val mi = m % 60
        return if (mi == 0) "${h}시" else "${h}시 ${mi}분"
    }

    /** 90 → '1시간 30분' */
    fun spokenLead(lead: Int): String = if (lead >= 60) {
        val h = lead / 60
        val m = lead % 60
        if (m == 0) "${h}시간" else "${h}시간 ${m}분"
    } else "${lead}분"

    private fun nameOf(item: RunItem): String {
        val n = item.name.replace(Regex("\\s+"), " ").trim()
        if (n.isEmpty()) return ""
        return if (n.endsWith("님")) n else n + "님"
    }

    private fun vehOf(item: RunItem): String = if (item.veh.isEmpty()) "" else item.veh + "호"

    /** 구간을 읽기 좋게 — '주공 2차 - 우체국' → '주공 2차에서 우체국' */
    fun spokenRoute(route: String?): String {
        val (from, to) = ReminderRule.fromTo(route)
        return when {
            from.isNotEmpty() && to.isNotEmpty() -> "$from 에서 $to"
            from.isNotEmpty() -> from
            else -> ""
        }
    }

    /** 배차 추가 — 스타일별 문장 */
    fun newRuns(items: List<RunItem>, soundId: Int = 21): String {
        if (items.isEmpty()) return "배차가 추가되었습니다"
        val one = items.first()
        val base = listOf(vehOf(one), spokenTime(one.time), nameOf(one))
            .filter { it.isNotEmpty() }.joinToString(" ")
        return when (soundId) {
            22 -> if (items.size == 1) "${vehOf(one)} 새 배차" else "새 배차 ${items.size}건"
            23 -> {
                val tail = spokenRoute(one.route)
                val head = if (items.size == 1) base else base + " 외 ${items.size - 1}건"
                if (tail.isEmpty()) "$head 배차가 추가되었습니다"
                else "$head, $tail 배차가 추가되었습니다"
            }
            24 -> if (items.size == 1) "안녕하세요, ${vehOf(one)} 새로운 배차 확인해 주세요"
            else "안녕하세요, 새로운 배차 ${items.size}건 확인해 주세요"
            else -> if (items.size == 1) "$base 배차가 추가되었습니다"
            else "배차 ${items.size}건이 추가되었습니다. $base 부터입니다"
        }
    }

    /** 출발 미리 알림 — 스타일별 문장 */
    fun reminder(item: RunItem, lead: Int, soundId: Int = 21): String {
        val when_ = spokenLead(lead)
        val veh = vehOf(item)
        val name = nameOf(item)
        return when (soundId) {
            22 -> "$when_ 뒤 $veh"
            23 -> {
                val tail = spokenRoute(item.route)
                val head = listOf(when_ + " 뒤", veh, name).filter { it.isNotEmpty() }.joinToString(" ")
                if (tail.isEmpty()) "$head 출발입니다" else "$head, $tail 출발입니다"
            }
            24 -> listOf("안녕하세요,", when_ + " 뒤", veh, name + "출발입니다")
                .filter { it.isNotEmpty() }.joinToString(" ")
            else -> {
                val head = listOf(when_ + " 뒤", veh, name).filter { it.isNotEmpty() }.joinToString(" ")
                "$head 출발입니다"
            }
        }
    }

    /** ↩ 차량 복귀 출발 — 스타일별 문장 (v2.1.5) */
    fun returned(veh: String, time: String, soundId: Int = 21): String {
        val v = if (veh.isBlank()) "" else veh.trim() + "호"
        val h = spokenTime(time)
        val tail = if (h.isEmpty()) "복귀 출발" else "$h 복귀 출발"
        return when (soundId) {
            22 -> "$v 복귀"
            24 -> "안녕하세요, $v 복귀 출발했습니다"
            else -> listOf(v, tail).filter { it.isNotEmpty() }.joinToString(" ")
        }
    }

    /** 🔔 배차 취소 변동 — 스타일별 문장 (v2.1.9) */
    fun cancelled(item: RunItem, soundId: Int = 21): String {
        val v = vehOf(item)
        val t = spokenTime(item.time)
        val n = nameOf(item)
        return when (soundId) {
            22 -> "$v 배차 취소"
            23 -> {
                val tail = spokenRoute(CancelAlertRule.route(item))
                val head = listOf(v, t, n).filter { it.isNotEmpty() }.joinToString(" ")
                if (tail.isEmpty()) "$head 배차가 취소되었습니다" else "$head, $tail 배차가 취소되었습니다"
            }
            24 -> listOf("안녕하세요,", v, n, "배차가 취소되었습니다")
                .filter { it.isNotEmpty() }.joinToString(" ")
            else -> listOf(v, t, n).filter { it.isNotEmpty() }.joinToString(" ") + " 배차가 취소되었습니다"
        }
    }

    /** 공지사항 — 스타일별 문장. 너무 길면 200자까지만 읽는다 */
    fun notice(text: String, soundId: Int = 21): String {
        val t = text.replace(Regex("\\s+"), " ").trim()
        if (t.isEmpty()) return ""
        val cut = if (t.length > 200) t.substring(0, 200) + "…" else t
        return when (soundId) {
            22 -> "공지사항 도착"
            24 -> "안녕하세요, 새 공지사항이 도착했습니다. $cut"
            else -> "공지사항. $cut"
        }
    }

    /** 설정 미리듣기 — 고른 스타일이 어떤 말투인지 그대로 들려준다. 소리마다 앞멜로디가 달라 문장까지 같을 필요는 없지만,
     *  말투가 드러나도록 26·27번은 문장도 조금 다르게 둔다(웹앱 `sndVoicePreviewText` 와 같다) */
    fun preview(soundId: Int): String = when (soundId) {
        22 -> "3329호 새 배차"
        23 -> "3329호 9시 30분 김금숙님, 주공 2차에서 우체국 배차가 추가되었습니다"
        24 -> "안녕하세요, 3329호 새로운 배차 확인해 주세요"
        26 -> "3329호 9시 30분 김금숙님, 새 배차입니다"
        27 -> "배차 알림. 3329호 9시 30분 김금숙님 배차가 추가되었습니다"
        else -> "3329호 9시 30분 김금숙님 배차가 추가되었습니다"
    }
}
