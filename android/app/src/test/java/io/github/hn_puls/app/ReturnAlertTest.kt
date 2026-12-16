package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** ↩ 차량 복귀 출발 알림 규칙 시험 (v2.1.5) */
class ReturnAlertTest {
    private val today = "2026-12-16"
    private fun r(veh: String, time: String, at: Long = 1L, date: String = today, by: String = "대리") =
        VehicleReturn(veh, date, time, at, by)

    @Test fun freshOnlyNewOrChangedToday() {
        val prev = listOf(r("3329", "18:02", 1L))
        val cur = listOf(
            r("3329", "18:02", 1L),          // 그대로 — 아님
            r("5988", "18:10", 2L),          // 새 차 — 맞음
            r("3439", "18:11", 3L, date = "2026-12-15"),  // 어제 것 — 아님
            r("3439", "18:12", 4L),          // 오늘 새 차 — 맞음
        )
        val f = ReturnAlertRule.fresh(cur, prev, today)
        assertEquals(listOf("5988", "3439"), f.map { it.veh })

        // 같은 차라도 time·at 이 바뀌면 새 복귀
        val changed = ReturnAlertRule.fresh(listOf(r("3329", "18:02", 1L), r("3329", "18:05", 9L)), prev, today)
        assertEquals(listOf("3329"), changed.map { it.veh })
        // time 이 비면 무시
        assertTrue(ReturnAlertRule.fresh(listOf(r("5988", "", 2L)), prev, today).isEmpty())
        // 첫 기준선(이전 없음)은 빈 이전 목록에서 전부 새 것 — 서비스가 saved == null 이면 기준선만 잡는다
        assertEquals(2, ReturnAlertRule.fresh(cur.take(3), emptyList(), today).size)
    }

    @Test fun mineByRoleOrRecentTap() {
        val e = r("3329", "18:40", 10L, by = "대리")
        val now = 1_000_000L
        assertTrue(ReturnAlertRule.isMine(e, "대리", "", 0L, now))       // 내 직책이 누름
        assertTrue(ReturnAlertRule.isMine(e, " 대리 ", "", 0L, now))     // 공백 정규화
        assertFalse(ReturnAlertRule.isMine(e, "팀장", "", 0L, now))      // 다른 직책
        assertFalse(ReturnAlertRule.isMine(r("3329", "18:40", 10L, by = "팀장"), "대리", "", 0L, now))
        // 이 기기에서 방금 누른 차량 — 2분 안이면 생략
        assertTrue(ReturnAlertRule.isMine(e, "팀장", "3329", now - 30_000L, now))
        assertTrue(ReturnAlertRule.isMine(e, "", "3329", now - 120_000L, now))
        assertFalse(ReturnAlertRule.isMine(e, "", "3329", now - 120_001L, now))
        assertFalse(ReturnAlertRule.isMine(e, "", "5988", now - 10_000L, now))
        // 시계가 거꾸로 간 경우(음수)도 생략하지 않는다
        assertFalse(ReturnAlertRule.isMine(e, "", "3329", now + 10_000L, now))
    }

    @Test fun titleAndBodyMatchWeb() {
        val e = r("3329", "18:40", 10L, by = "대리")
        assertEquals("[3329 복귀] 18:40 복귀 출발", ReturnAlertRule.title(e))
        assertEquals("대리 · 관제 TV에 「복귀중」으로 떴습니다", ReturnAlertRule.body(e))
        assertEquals("관제 TV에 「복귀중」으로 떴습니다", ReturnAlertRule.body(r("3329", "18:40", 10L, by = "")))
        assertEquals("[5988 복귀] 9:05 복귀 출발", ReturnAlertRule.title(r(" 5988 ", "9:05", 1L)))
    }

    @Test fun snapshotRoundTrip() {
        val list = listOf(r("3329", "18:40", 123L, by = "대리"), r("5988", "18:41", 456L, by = "김팀장"))
        val enc = ReturnAlertRule.encode(list)
        assertEquals(list, ReturnAlertRule.decode(enc))
        assertTrue(ReturnAlertRule.decode(null).isEmpty())
        assertTrue(ReturnAlertRule.decode("").isEmpty())
        assertTrue(ReturnAlertRule.decode("bad line").isEmpty())
    }

    @Test fun spokenReturnText() {
        assertEquals("3329호 18시 40분 복귀 출발", VoiceText.returned("3329", "18:40", 21))
        assertEquals("3329호 복귀", VoiceText.returned("3329", "18:40", 22))
        assertEquals("안녕하세요, 3329호 복귀 출발했습니다", VoiceText.returned("3329", "18:40", 24))
        assertEquals("3329호 9시 복귀 출발", VoiceText.returned("3329", "9:00", 23))
    }
}
