package io.github.hn_puls.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.PowerManager

/**
 * ⏰ 기상 알람 시각이 되면 AlarmManager 가 부른다 (v2.1.15 · v2.1.16 테스트 알람 · v2.1.17 5분 간격 반복)
 *  - 대리 직책이고 알람이 켜져 있을 때만 MorningAlarmService(포그라운드)를 시작한다.
 *  - 정규·반복 슬롯(ACTION_FIRE)은 EXTRA_FOLLOW 에 기준 시각으로부터의 간격(분: 0·5·10·…)이 실려 오고,
 *    같은 서비스로 울리며 알림·전체화면 문구에 그 간격을 표시한다.
 *  - 「10초·2분·5분 뒤 테스트」(ACTION_TEST)는 설정과 상관없이 울리도록 테스트 표시를 넘겨 시작하고,
 *    정규 예약은 건드리지 않는다(요청코드 REQ_TEST · 다음 정규 알람 재예약 없음).
 *  - 화면이 꺼진 채로 깨어난 직후 서비스가 자기 WakeLock 을 잡기 전에 다시 잠들지 않도록
 *    BroadcastReceiver 가 잠깐(15초) PARTIAL_WAKE_LOCK 을 잡아 두고 서비스를 시작한다.
 *  - 정규·반복 슬롯이 울리면 afterFire(offset) 를 부른다 — 오늘 남은 반복 슬롯이 있으면 아무것도
 *    건드리지 않고, 마지막 슬롯이 울린 뒤에야 다음 날 알람을 새로 잡는다(진행 중 슬롯을 덮어쓰지 않는다).
 */
class MorningAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        var wl: PowerManager.WakeLock? = null
        try {
            val p = Prefs.get(context)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role)) return
            val isTest = intent?.action == MorningAlarmManager.ACTION_TEST
            val customIdx = if (isTest) -1 else (intent?.getIntExtra(MorningAlarmManager.EXTRA_CUSTOM, -1) ?: -1)
            val offsetMin = if (isTest) 0 else (intent?.getIntExtra(MorningAlarmManager.EXTRA_FOLLOW, 0) ?: 0)
            if (!isTest && !p.getBoolean(Prefs.KEY_MORNING_ON, true)) return
            /* v2.1.19 (v112) — 배차 연동 알람 없음. 옛 정규 슬롯(EXTRA_CUSTOM 없음)이 남아 울려도 무시하고
               옛 슬롯만 취소한 뒤 요일별 알람을 다시 잡는다(울리지 않는다). */
            if (!isTest && customIdx < 0) {
                MorningAlarmManager.cancelAuto(context)
                MorningAlarmManager.scheduleCustom(context)
                return
            }
            /* v2.1.18 — 요일별 알람: 알림·전체화면 문구가 이 알람의 시각·요일을 쓰게 하고, 꺼졌거나 지워졌으면 울리지 않는다 */
            if (customIdx >= 0) {
                val a = Prefs.morningCustomList(p).getOrNull(customIdx)
                if (a == null || !a.on || a.days.isEmpty()) return
                val lab = a.dayLabel()
                p.edit()
                    .putBoolean(Prefs.KEY_MORNING_CUST, true)
                    .putInt(Prefs.KEY_MORNING_CMIN, a.minutes)
                    .putString(Prefs.KEY_MORNING_CREASON, "요일별 알람" + (if (lab.isEmpty()) "" else " · " + lab))
                    .apply()
            } else {
                p.edit().putBoolean(Prefs.KEY_MORNING_CUST, false).apply()
            }
            /* 서비스가 자기 WakeLock(무제한)을 잡을 때까지 잠깐 CPU 를 깨워 둔다 — 시간이 지나면 자동 해제 */
            try {
                val pm = context.getSystemService(PowerManager::class.java)
                wl = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hnpuls:morning-rx")
                wl?.acquire(15000L)
            } catch (e0: Exception) {}
            /* 서비스가 시작되면 서비스 쪽 WakeLock(무제한)이 이어받는다. 이 WakeLock 은 15초 뒤 스스로 풀린다 */
            MorningAlarmService.start(context, isTest, offsetMin)
            if (!isTest) {
                if (customIdx >= 0) MorningAlarmManager.afterFireCustom(context)
                else MorningAlarmManager.afterFire(context, offsetMin)
            }
        } catch (e: Exception) {
        }
    }
}
