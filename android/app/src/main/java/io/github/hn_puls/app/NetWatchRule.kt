package io.github.hn_puls.app

import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/**
 * 📡 연결 끊김 감시 규칙 (v2.1.13)
 *
 * 백그라운드 감시 서비스가 서버(Apps Script)에 닿지 못할 때
 *  · 연속 FAIL_THRESHOLD(2)번 실패하면 한 번만 "연결 끊김" 알림을 띄운다(마지막 수신 시각과 함께).
 *  · 그 뒤 연결이 다시 되면(성공) 알림을 해제하고 성공 상태로 되돌린다(복구 시 자동 해제).
 *  · 성공할 때마다 마지막 수신 시각(lastOkAt)을 새로 적는다.
 *
 * 순수 Kotlin 이라 단위 시험(NetWatchTest)에서 그대로 돌려 볼 수 있다.
 */
object NetWatchRule {

    const val FAIL_THRESHOLD = 2

    enum class Action { NONE, ALERT_DOWN, ALERT_UP }

    data class State(
        val fails: Int = 0,
        val down: Boolean = false,
        val notified: Boolean = false,
        val lastOkAt: Long = 0L
    )

    /** 한 번의 폴링 결과(ok=true 성공 / false 실패)를 반영해 새 상태와 할 일을 돌려준다 */
    fun step(s: State, ok: Boolean, nowMs: Long): Pair<State, Action> {
        if (ok) {
            val was = s.notified || s.down
            return State(fails = 0, down = false, notified = false, lastOkAt = nowMs) to
                (if (was) Action.ALERT_UP else Action.NONE)
        }
        val fails = if (s.fails < 0) 1 else s.fails + 1
        val shouldDown = fails >= FAIL_THRESHOLD
        var act = Action.NONE
        if (shouldDown && !s.notified) act = Action.ALERT_DOWN
        val ns = State(
            fails = fails,
            down = shouldDown || s.down,
            notified = s.notified || act == Action.ALERT_DOWN,
            lastOkAt = s.lastOkAt
        )
        return ns to act
    }

    /** '마지막 수신 12-18 09:17 (3분 전)' — 기록이 없으면 '마지막 수신 기록 없음' */
    fun lastOkText(lastOkAt: Long, nowMs: Long, zone: ZoneId = ZoneId.of("Asia/Seoul")): String {
        if (lastOkAt <= 0L) return "마지막 수신 기록 없음"
        val fmt = DateTimeFormatter.ofPattern("MM-dd HH:mm").withZone(zone)
        val whenTxt = fmt.format(Instant.ofEpochMilli(lastOkAt))
        val diff = nowMs - lastOkAt
        val ago = when (val m = diff / 60000L) {
            in 0..0 -> "방금"
            in 1..59 -> "${m}분 전"
            else -> {
                val h = m / 60
                if (h < 24) "${h}시간 ${m % 60}분 전" else "${h / 24}일 전"
            }
        }
        return "마지막 수신 $whenTxt ($ago)"
    }
}
