package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** 🔔 당일 배차 취소 변동 알림 규칙 시험 (v2.1.9) */
class CancelAlertTest {
    private val csv = """,,,12월 17일 (목),
,3 3 2 9,,,,5 9 8 8,,,,
,김금숙,9:10,주공 2차 - 우체국,,박찬영,9:05,평동 - 복지관,,
,정창호,취소,용머리길21 - 해남장애인복지관,,신영숙,11:10,신성약국 - 집 취소,,
,이순신,13:00,복지관 - 집,,강감찬,14:00,취소,,
"""

    @Test fun isCancelTextMatchesWeb() {
        assertTrue(DispatchParser.isCancelText("취소"))
        assertTrue(DispatchParser.isCancelText(" 취소 "))
        assertTrue(DispatchParser.isCancelText("취소됨"))
        assertTrue(DispatchParser.isCancelText("취소 ㅠ"))
        assertFalse(DispatchParser.isCancelText("9:10"))
        assertFalse(DispatchParser.isCancelText(""))
        assertFalse(DispatchParser.isCancelText(null))
    }

    @Test fun parsesCancelInTimeOrRouteCell() {
        val grid = DispatchParser.parseCsv(csv)
        assertTrue(DispatchParser.isDispatch(grid))
        val r3329 = DispatchParser.runsForVehicles(grid, listOf("3329"))
        assertEquals(listOf("김금숙|9:10|false", "정창호||true", "이순신|13:00|false"),
            r3329.map { it.name + "|" + it.time + "|" + it.cancel })
        assertEquals("3329||정창호|취소", r3329[1].key)
        assertEquals("3329|9:10|김금숙", r3329[0].key)

        val r5988 = DispatchParser.runsForVehicles(grid, listOf("5988"))
        assertEquals(listOf("박찬영|9:05|false", "신영숙|11:10|true", "강감찬|14:00|true"),
            r5988.map { it.name + "|" + it.time + "|" + it.cancel })
        // 목적지 칸 취소 — 시간은 그대로 두고 키 뒤에 |취소
        assertEquals("5988|11:10|신영숙|취소", r5988[1].key)
        // 목적지 칸이 '취소' 한 단어여도 시간은 살아 있다
        assertEquals("5988|14:00|강감찬|취소", r5988[2].key)
        // 시간 칸의 '취소'를 동승자 이름으로 읽지 않는다
        assertTrue(r3329.none { it.time == "취소" })
    }

    @Test fun titleAndBodyMatchWebExample() {
        val brief = RunItem("3329", "9:00", "박찬영", "평동 - 복지관", cancel = true)
        assertEquals("[3329] 박찬영 취소", CancelAlertRule.title(brief))
        assertEquals("09:00 평동 → 복지관 배차가 취소되었습니다", CancelAlertRule.body(brief))

        val timeOnly = RunItem("3329", "", "정창호", "용머리길21 - 해남장애인복지관", cancel = true)
        assertEquals("[3329] 정창호 취소", CancelAlertRule.title(timeOnly))
        assertEquals("용머리길21 → 해남장애인복지관 배차가 취소되었습니다", CancelAlertRule.body(timeOnly))

        val routeOnly = RunItem("5988", "11:10", "신영숙", "신성약국 - 집 취소", cancel = true)
        assertEquals("[5988] 신영숙 취소", CancelAlertRule.title(routeOnly))
        assertEquals("11:10 신성약국 → 집 배차가 취소되었습니다", CancelAlertRule.body(routeOnly))

        // 목적지 칸이 '취소' 한 단어뿐 — 구간은 빈칸
        val bare = RunItem("5988", "", "강감찬", "취소", cancel = true)
        assertEquals("배차가 취소되었습니다", CancelAlertRule.body(bare))
        // 공백·취소됨·구분자 정리
        val messy = RunItem(" 3329 ", "9:00", " 박  찬영 ", " - 평동 ~ 복지관 취소됨 - ", cancel = true)
        assertEquals("[3329] 박 찬영 취소", CancelAlertRule.title(messy))
        assertEquals("09:00 평동 → 복지관 배차가 취소되었습니다", CancelAlertRule.body(messy))
    }

    @Test fun freshOnlyNewCancelOfExistingRun() {
        val old = listOf(
            "3329|9:10|김금숙",        // 그대로
            "3329|9:30|박찬영",        // -> 시간 칸 취소로 바뀜
            "5988|11:10|신영숙",       // -> 목적지 칸 취소로 바뀜
            "5988|14:00|강감찬|취소"   // 이미 취소 상태 — 다시 울리지 않는다
        )
        val cur = listOf(
            RunItem("3329", "9:10", "김금숙", "주공 2차 - 우체국"),
            RunItem("3329", "", "박찬영", "평동 - 복지관", cancel = true),
            RunItem("5988", "11:10", "신영숙", "신성약국 - 집 취소", cancel = true),
            RunItem("5988", "14:00", "강감찬", "취소", cancel = true),
            RunItem("3329", "13:00", "이순신", "복지관 - 집"),                       // 새 배차 — 추가
            RunItem("3439", "", "홍길동", "취소", cancel = true)                     // 처음부터 취소 — 알리지 않음
        )
        val fresh = DispatchDeltaRule.fresh(cur, old)
        assertEquals(listOf("박찬영|true", "신영숙|true", "이순신|false"),
            fresh.map { it.name + "|" + it.cancel })

        // 다음 번 스냅샷에는 취소 키가 들어가 같은 취소 건을 다시 울리지 않는다
        val saved = cur.map { it.key }
        assertTrue(DispatchDeltaRule.fresh(cur, saved).isEmpty())

        // 기준선에 취소 아닌 줄이 없던 이름의 취소(새로 적은 취소 줄)는 울리지 않는다
        val freshNewName = DispatchDeltaRule.fresh(
            listOf(RunItem("3329", "", "새이름", "평동 - 복지관", cancel = true)),
            old
        )
        assertTrue(freshNewName.isEmpty())
    }

    @Test fun cancelVoiceText() {
        val c = RunItem("3329", "9:00", "박찬영", "평동 - 복지관", cancel = true)
        assertEquals("3329호 9시 박찬영님 배차가 취소되었습니다", VoiceText.cancelled(c, 21))
        assertEquals("3329호 배차 취소", VoiceText.cancelled(c, 22))
        assertEquals("3329호 9시 박찬영님, 평동 에서 복지관 배차가 취소되었습니다", VoiceText.cancelled(c, 23))
        assertEquals("안녕하세요, 3329호 박찬영님 배차가 취소되었습니다", VoiceText.cancelled(c, 24))
    }
}
