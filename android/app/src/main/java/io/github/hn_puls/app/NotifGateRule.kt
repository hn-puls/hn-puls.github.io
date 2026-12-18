package io.github.hn_puls.app

/**
 * 🔔 알림 허용 관문 규칙 (v2.1.14)
 *
 * 사용자 지시(2026-12-18):
 *   "앱설치후 알림허용 표시되는데 허용안함 누르면 앱꺼지게하고 다시 앱실행시 알림허용하겠습니다 표시 나오게해"
 *   "알림허용 안하면 앱사용 못하게해 / 관리자 빼고"
 *
 *  - 관리자(관리자용 APK 이거나 저장된 직책이 '관리자')는 알림이 꺼져 있어도 앱을 막지 않는다.
 *  - 그 밖의 직원(일반용 APK · 직책 없음/직원 직책)은 알림이 허용되기 전까지 앱을 쓸 수 없다.
 *      · 시스템 권한 창에서 "허용 안 함" → 앱 종료(finishAffinity)
 *      · 다시 실행하면 「알림 허용하겠습니다」 안내 화면 → 누르면 시스템 창(또는 설정 화면)
 *  - 기기·OS 상태와 무관한 판단만 이 파일에 둔다(단위 시험 NotifGateRuleTest).
 */
object NotifGateRule {

    /** 직책 이름 — 웹(index.html ADMIN_ROLE)과 같은 글자 */
    const val ADMIN_ROLE = "관리자"

    /** 안드로이드 13(API 33)부터 알림이 런타임 권한(POST_NOTIFICATIONS)이다 */
    const val API_POST_NOTIFICATIONS = 33

    /** 「알림 허용하겠습니다」를 눌렀을 때 이어서 할 일 */
    enum class Step {
        /** POST_NOTIFICATIONS 시스템 권한 창을 띄운다 */
        ASK_SYSTEM,
        /** 앱 알림 설정 화면(Settings.ACTION_APP_NOTIFICATION_SETTINGS)으로 보낸다 */
        OPEN_SETTINGS
    }

    /** 시스템 권한 창의 결과에 대한 처분 */
    enum class Result {
        /** 앱을 그대로 쓴다(허용했거나 관리자) */
        USE_APP,
        /** 앱을 완전히 닫는다(비관리자가 거부) */
        EXIT_APP
    }

    /** 관리자 예외 — 관리자용 APK 이거나 저장된 직책이 '관리자' 이면 참 */
    fun isAdminExempt(adminEdition: Boolean, role: String?): Boolean =
        adminEdition || role?.trim() == ADMIN_ROLE

    /** 알림 관문(안내 화면·앱 종료)을 적용해야 하는가 — 관리자가 아니고 알림이 허용되지 않았을 때 */
    fun mustGate(adminEdition: Boolean, role: String?, notifGranted: Boolean): Boolean =
        !isAdminExempt(adminEdition, role) && !notifGranted

    /**
     * 시스템 권한 창(POST_NOTIFICATIONS)을 다시 띄울 수 있는가.
     *  - Android 13 미만(sdkInt < 33)은 알림 런타임 권한 창이 없다 → false (설정 화면으로 간다)
     *  - 아직 한 번도 거부한 적이 없으면 창을 띄운다
     *  - 거부 이력이 있으면 OS 가 다시 물을 수 있게 허용했을 때(shouldShowRequestPermissionRationale=true)만 창을 띄운다.
     *    두 번 거부해 OS 가 창을 막으면(영구 거부) false → 설정 화면으로 보낸다.
     */
    fun canAskSystem(sdkInt: Int, deniedBefore: Boolean, canShowRationale: Boolean): Boolean {
        if (sdkInt < API_POST_NOTIFICATIONS) return false
        if (!deniedBefore) return true
        return canShowRationale
    }

    /**
     * 「알림 허용하겠습니다」 → 다음 동작.
     * OS 권한(POST_NOTIFICATIONS)이 이미 있으면(Android 12 이하 포함) 창을 띄울 필요 없이 설정 화면으로 간다
     * — 알림이 꺼진 이유는 OS 알림 토글이거나 알림 채널이기 때문이다.
     */
    fun nextStep(
        sdkInt: Int,
        deniedBefore: Boolean,
        canShowRationale: Boolean,
        permissionGranted: Boolean
    ): Step = when {
        permissionGranted -> Step.OPEN_SETTINGS
        canAskSystem(sdkInt, deniedBefore, canShowRationale) -> Step.ASK_SYSTEM
        else -> Step.OPEN_SETTINGS
    }

    /** 시스템 권한 창 결과 — 비관리자가 거부하면 앱을 닫는다. 관리자는 거부해도 그대로 쓴다 */
    fun resultAction(adminEdition: Boolean, role: String?, granted: Boolean): Result {
        if (isAdminExempt(adminEdition, role)) return Result.USE_APP
        return if (granted) Result.USE_APP else Result.EXIT_APP
    }
}
