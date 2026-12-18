package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 🔔 알림 허용 관문 시험 (v2.1.14)
 *  - 관리자(관리자용 APK·직책 '관리자')는 알림이 꺼져 있어도 앱을 막지 않는다(같은 폰에서 직책이 바뀌어도).
 *  - 일반 직원(일반용 APK·직책 없음/직원)은 알림이 허용되지 않으면 앱을 쓸 수 없다.
 *  - 「알림 허용하겠습니다」는 시스템 창을 띄울 수 있으면 시스템 창, 아니면 설정 화면으로 간다.
 *  - 시스템 창에서 「허용 안 함」 → 비관리자는 앱 종료, 관리자는 그대로 사용.
 */
class NotifGateRuleTest {

    @Test
    fun adminApkIsAlwaysExempt() {
        // 관리자용 APK(admin 갈래) — 직책이 없든 직원이든 알림이 꺼져 있어도 관문 없음
        assertTrue(NotifGateRule.isAdminExempt(true, ""))
        assertTrue(NotifGateRule.isAdminExempt(true, "대리"))
        assertTrue(NotifGateRule.isAdminExempt(true, null))
        assertFalse(NotifGateRule.mustGate(true, "대리", false))
        assertFalse(NotifGateRule.mustGate(true, "", false))
    }

    @Test
    fun adminRoleIsExemptOnStandardApk() {
        assertTrue(NotifGateRule.isAdminExempt(false, "관리자"))
        assertTrue(NotifGateRule.isAdminExempt(false, " 관리자 "))
        assertFalse(NotifGateRule.mustGate(false, "관리자", false))
        assertFalse(NotifGateRule.mustGate(false, "관리자", true))
    }

    @Test
    fun employeesAreGatedUntilNotificationsGranted() {
        for (role in listOf("", "대리", "팀장", "김주임", "위주임", "관제용", "관리", "관리자님")) {
            assertFalse("직책 '$role' 은 관리자가 아니다", NotifGateRule.isAdminExempt(false, role))
            assertTrue("직책 '$role' 알림 미허용 → 관문", NotifGateRule.mustGate(false, role, false))
            assertFalse("직책 '$role' 알림 허용 → 통과", NotifGateRule.mustGate(false, role, true))
        }
        assertTrue(NotifGateRule.mustGate(false, null, false))
    }

    @Test
    fun canAskSystemOnlyOnAndroid13PlusWhenNotBlocked() {
        // Android 13+ 첫 요청 — 시스템 창을 띄운다
        assertTrue(NotifGateRule.canAskSystem(33, deniedBefore = false, canShowRationale = false))
        assertTrue(NotifGateRule.canAskSystem(34, deniedBefore = false, canShowRationale = false))
        // 한 번 거부했지만 OS 가 아직 다시 물을 수 있으면 시스템 창
        assertTrue(NotifGateRule.canAskSystem(33, deniedBefore = true, canShowRationale = true))
        // 거부 이력이 있고 OS 가 창을 막았으면(영구 거부) 설정 화면으로
        assertFalse(NotifGateRule.canAskSystem(33, deniedBefore = true, canShowRationale = false))
        // Android 12 이하는 알림 런타임 권한 창이 없다 → 언제나 설정 화면
        assertFalse(NotifGateRule.canAskSystem(32, deniedBefore = false, canShowRationale = true))
        assertFalse(NotifGateRule.canAskSystem(31, deniedBefore = false, canShowRationale = false))
        assertFalse(NotifGateRule.canAskSystem(26, deniedBefore = true, canShowRationale = true))
    }

    @Test
    fun nextStepChoosesSystemDialogOrSettings() {
        assertEquals(
            NotifGateRule.Step.ASK_SYSTEM,
            NotifGateRule.nextStep(33, deniedBefore = false, canShowRationale = false, permissionGranted = false)
        )
        assertEquals(
            NotifGateRule.Step.ASK_SYSTEM,
            NotifGateRule.nextStep(33, deniedBefore = true, canShowRationale = true, permissionGranted = false)
        )
        // 영구 거부 — OS 가 창을 더 띄우지 않는다 → 앱 알림 설정 화면
        assertEquals(
            NotifGateRule.Step.OPEN_SETTINGS,
            NotifGateRule.nextStep(33, deniedBefore = true, canShowRationale = false, permissionGranted = false)
        )
        // OS 권한은 있는데 알림이 꺼짐(채널·알림 토글) → 설정 화면
        assertEquals(
            NotifGateRule.Step.OPEN_SETTINGS,
            NotifGateRule.nextStep(33, deniedBefore = false, canShowRationale = false, permissionGranted = true)
        )
        // Android 12 이하 — 권한 창이 없다 → 설정 화면
        assertEquals(
            NotifGateRule.Step.OPEN_SETTINGS,
            NotifGateRule.nextStep(32, deniedBefore = false, canShowRationale = true, permissionGranted = true)
        )
    }

    @Test
    fun denialClosesAppExceptAdmin() {
        // 일반 직원이 「허용 안 함」 → 앱을 완전히 닫는다
        assertEquals(NotifGateRule.Result.EXIT_APP, NotifGateRule.resultAction(false, "", granted = false))
        assertEquals(NotifGateRule.Result.EXIT_APP, NotifGateRule.resultAction(false, "대리", granted = false))
        assertEquals(NotifGateRule.Result.EXIT_APP, NotifGateRule.resultAction(false, "김주임", granted = false))
        // 허용하면 앱을 쓴다
        assertEquals(NotifGateRule.Result.USE_APP, NotifGateRule.resultAction(false, "대리", granted = true))
        assertEquals(NotifGateRule.Result.USE_APP, NotifGateRule.resultAction(false, "", granted = true))
        // 관리자(관리자용 APK·직책 '관리자')는 거부해도 앱을 닫지 않는다
        assertEquals(NotifGateRule.Result.USE_APP, NotifGateRule.resultAction(true, "대리", granted = false))
        assertEquals(NotifGateRule.Result.USE_APP, NotifGateRule.resultAction(false, "관리자", granted = false))
    }
}
