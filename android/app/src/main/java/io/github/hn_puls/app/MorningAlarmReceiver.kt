package io.github.hn_puls.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * ⏰ 기상 알람 시각이 되면 AlarmManager 가 부른다 (v2.1.15 · v2.1.16 테스트 알람)
 *  - 대리 직책이고 알람이 켜져 있을 때만 MorningAlarmService(포그라운드)를 시작한다.
 *  - 「10초 뒤 테스트」(ACTION_TEST)는 설정과 상관없이 울리도록 테스트 표시를 넘겨 시작하고,
 *    정규 예약은 건드리지 않는다(요청코드 REQ_TEST · 다음 정규 알람 재예약 없음).
 *  - 다음 알람은 바로 예약해 둔다(오늘 알람은 이미 지났으므로 다음 켜지는 날).
 */
class MorningAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        try {
            val p = Prefs.get(context)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role)) return
            val isTest = intent?.action == MorningAlarmManager.ACTION_TEST
            if (!isTest && !p.getBoolean(Prefs.KEY_MORNING_ON, true)) return
            MorningAlarmService.start(context, isTest)
            if (!isTest) MorningAlarmManager.reschedule(context)
        } catch (e: Exception) {}
    }
}
