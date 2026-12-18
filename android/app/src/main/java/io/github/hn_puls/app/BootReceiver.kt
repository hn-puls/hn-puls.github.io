package io.github.hn_puls.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** 폰을 껐다 켜거나 앱이 업데이트되면 로그인된 기기는 감시 서비스를 다시 켠다 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        val a = intent?.action ?: return
        if (a != Intent.ACTION_BOOT_COMPLETED && a != Intent.ACTION_MY_PACKAGE_REPLACED) return
        try {
            val p = Prefs.get(context)
            val auth = p.getString(Prefs.KEY_AUTH, "").orEmpty()
            if (auth.isNotEmpty() && Prefs.notifGranted(context)) DispatchMonitorService.start(context)
            /* v2.1.15 — 재부팅·업데이트 뒤에도 3329 기상 알람 예약을 되살린다 */
            try { MorningAlarmManager.reschedule(context) } catch (e2: Exception) {}
        } catch (e: Exception) {}
    }
}
