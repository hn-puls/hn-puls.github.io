package io.github.hn_puls.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.PowerManager

/**
 * ⏰ 기상 알람 시각이 되면 AlarmManager 가 부른다 (v2.1.15 · v2.1.16 테스트 알람 · v103 +10/+20 추가 알람)
 *  - 대리 직책이고 알람이 켜져 있을 때만 MorningAlarmService(포그라운드)를 시작한다.
 *  - 정규 알람(ACTION_FIRE · EXTRA_FOLLOW 없음) · +10분/+20분 후속 알람(EXTRA_FOLLOW = 10/20) 모두
 *    같은 서비스로 울리며, 후속 알람이면 서비스에 그 분(10/20)을 넘겨 알림·전체화면 문구에 표시한다.
 *  - 「10초·2분·5분 뒤 테스트」(ACTION_TEST)는 설정과 상관없이 울리도록 테스트 표시를 넘겨 시작하고,
 *    정규 예약은 건드리지 않는다(요청코드 REQ_TEST · 다음 정규 알람 재예약 없음).
 *  - 화면이 꺼진 채로 깨어난 직후 서비스가 자기 WakeLock 을 잡기 전에 다시 잠들지 않도록
 *    BroadcastReceiver 가 잠깐(15초) PARTIAL_WAKE_LOCK 을 잡아 두고 서비스를 시작한다.
 *  - 정규·후속 알람이 울리면 다음 알람을 reschedule 한다 — v103 부터는 오늘 아직 남은 +10/+20 슬롯을
 *    덮어쓰지 않고(진행 창이면 다음 날 정규 알람만) 진행 창이 끝난 뒤에야 다음 날 +10/+20 을 잡는다.
 */
class MorningAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        var wl: PowerManager.WakeLock? = null
        try {
            val p = Prefs.get(context)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role)) return
            val isTest = intent?.action == MorningAlarmManager.ACTION_TEST
            val followMin = if (isTest) 0 else (intent?.getIntExtra(MorningAlarmManager.EXTRA_FOLLOW, 0) ?: 0)
            if (!isTest && !p.getBoolean(Prefs.KEY_MORNING_ON, true)) return
            /* 서비스가 자기 WakeLock(무제한)을 잡을 때까지 잠깐 CPU 를 깨워 둔다 — 시간이 지나면 자동 해제 */
            try {
                val pm = context.getSystemService(PowerManager::class.java)
                wl = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hnpuls:morning-rx")
                wl?.acquire(15000L)
            } catch (e0: Exception) {}
            /* 서비스가 시작되면 서비스 쪽 WakeLock(무제한)이 이어받는다. 이 WakeLock 은 15초 뒤 스스로 풀린다 */
            MorningAlarmService.start(context, isTest, followMin)
            if (!isTest) MorningAlarmManager.reschedule(context)
        } catch (e: Exception) {
        }
    }
}
