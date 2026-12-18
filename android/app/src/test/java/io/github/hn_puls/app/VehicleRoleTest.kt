package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 직책 → 담당 차량 규칙 시험 (v2.1.11)
 *  서버 푸시 규칙(PUSH_VEH_RULES)과 앱의 `Prefs.allowedVehicles` 가 같은 답을 내는지 고정한다.
 *  2026-12-18 — 5330 위주임 추가.
 */
class VehicleRoleTest {

    @Test fun wiJumimIs5330() {
        // 위주임은 5330 한 대만 받는다
        assertEquals(listOf("5330"), Prefs.allowedVehicles("위주임"))
        assertEquals(listOf("5330"), Prefs.allowedVehicles("위 주임"))
        assertEquals(listOf("5330"), Prefs.allowedVehicles("  위주임  "))
    }

    @Test fun otherRolesUnchanged() {
        assertEquals(listOf("3329"), Prefs.allowedVehicles("관리자"))
        assertEquals(listOf("3329"), Prefs.allowedVehicles("대리"))
        assertEquals(listOf("5988"), Prefs.allowedVehicles("팀장"))
        assertEquals(listOf("3439"), Prefs.allowedVehicles("김주임"))
        // 3439 김주임과 5330 위주임은 서로 섞이지 않는다
        assertTrue(Prefs.allowedVehicles("김주임").none { it == "5330" })
        assertTrue(Prefs.allowedVehicles("위주임").none { it == "3439" })
    }

    @Test fun emptyIsEmpty() {
        assertTrue(Prefs.allowedVehicles("").isEmpty())
        assertTrue(Prefs.allowedVehicles("   ").isEmpty())
        assertTrue(Prefs.allowedVehicles("운전기사").isEmpty())
    }
}
