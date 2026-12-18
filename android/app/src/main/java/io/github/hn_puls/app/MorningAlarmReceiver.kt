package io.github.hn_puls.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * ⏰ 기상 알람 시각이 되면 AlarmManager 가 부른다 (v2.1.15)
 *  - 대리 직책이고 알람이 켜져 있을 때만 MorningAlarmService(포그라운드)를 시작한다.
 *  - 다음 알람은 바로 예약해 둔다(오늘 알람은 이미 지났으므로 다음 켜지는 날).
 */
class MorningAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        try {
            val p = Prefs.get(context)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role)) return
            if (!p.getBoolean(Prefs.KEY_MORNING_ON, true)) return
            MorningAlarmService.start(context)
            MorningAlarmManager.reschedule(context)
        } catch (e: Exception) {}
    }
}
