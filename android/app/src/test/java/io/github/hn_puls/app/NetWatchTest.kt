package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

/**
 * 📡 연결 끊김 감시 규칙 시험 (v2.1.13)
 *  - 연속 2번 실패하면 한 번만 경고(ALERT_DOWN), 더 실패해도 반복하지 않는다
 *  - 성공하면 경고 해제(ALERT_UP) + 마지막 수신 시각 갱신
 *  - 다시 끊기면 또 한 번 경고
 */
class NetWatchTest {

    @Test
    fun twoFailuresThenOneAlert() {
        val s0 = NetWatchRule.State(lastOkAt = 1000L)
        val (s1, a1) = NetWatchRule.step(s0, false, 2000L)
        assertEquals(1, s1.fails)
        assertFalse(s1.down)
        assertFalse(s1.notified)
        assertEquals(NetWatchRule.Action.NONE, a1)

        val (s2, a2) = NetWatchRule.step(s1, false, 3000L)
        assertEquals(2, s2.fails)
        assertTrue(s2.down)
        assertTrue(s2.notified)
        assertEquals(NetWatchRule.Action.ALERT_DOWN, a2)
        assertEquals("실패 중에도 마지막 수신 시각은 그대로", 1000L, s2.lastOkAt)
    }

    @Test
    fun repeatedFailuresDoNotSpam() {
        var s = NetWatchRule.State(lastOkAt = 1000L)
        var alerts = 0
        for (i in 1..10) {
            val (ns, act) = NetWatchRule.step(s, false, 1000L + i * 1000L)
            s = ns
            if (act == NetWatchRule.Action.ALERT_DOWN) alerts++
        }
        assertEquals("경고는 한 번만", 1, alerts)
        assertTrue(s.down)
    }

    @Test
    fun successClearsAlertAndUpdatesLastOk() {
        var s = NetWatchRule.State(lastOkAt = 1000L)
        s = NetWatchRule.step(s, false, 2000L).first
        s = NetWatchRule.step(s, false, 3000L).first
        assertTrue(s.notified)
        val (s3, a3) = NetWatchRule.step(s, true, 4000L)
        assertEquals(NetWatchRule.Action.ALERT_UP, a3)
        assertFalse(s3.down)
        assertFalse(s3.notified)
        assertEquals(0, s3.fails)
        assertEquals(4000L, s3.lastOkAt)

        // 이미 정상인데 또 성공 — 할 일 없음, 시각만 갱신
        val (s4, a4) = NetWatchRule.step(s3, true, 5000L)
        assertEquals(NetWatchRule.Action.NONE, a4)
        assertEquals(5000L, s4.lastOkAt)
    }

    @Test
    fun outageAgainAfterRecoveryAlertsAgain() {
        var s = NetWatchRule.State(lastOkAt = 1000L)
        s = NetWatchRule.step(s, false, 2000L).first
        s = NetWatchRule.step(s, false, 3000L).first
        s = NetWatchRule.step(s, true, 4000L).first
        assertEquals(NetWatchRule.Action.NONE, NetWatchRule.step(s, false, 5000L).second)
        val (sDown, act) = NetWatchRule.step(NetWatchRule.step(s, false, 5000L).first, false, 6000L)
        assertEquals(NetWatchRule.Action.ALERT_DOWN, act)
        assertTrue(sDown.notified)
    }

    @Test
    fun lastOkTextHasTimeAndAgo() {
        val zone = java.time.ZoneId.of("Asia/Seoul")
        val okAt = Instant.parse("2026-12-18T00:17:00Z").toEpochMilli()   // 12-18 09:17 KST
        val now = Instant.parse("2026-12-18T00:20:00Z").toEpochMilli()    // 3분 뒤
        val txt = NetWatchRule.lastOkText(okAt, now, zone)
        assertTrue(txt, txt.contains("12-18 09:17"))
        assertTrue(txt, txt.contains("3분 전"))
        assertEquals("마지막 수신 기록 없음", NetWatchRule.lastOkText(0L, now, zone))
        assertTrue(NetWatchRule.lastOkText(okAt, okAt + 30_000L, zone).contains("방금"))
        assertTrue(NetWatchRule.lastOkText(okAt, okAt + 2 * 3600_000L, zone).contains("2시간 0분 전"))
    }
}
