package io.github.hn_puls.app

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.os.Build
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 기상 알람 예약 (v2.1.15)
 *
 *  · AlarmManager.setAlarmClock 으로 06:20 / 07:20 KST 에 정확히 깨운다(알람 시계와 같은 등급).
 *  · Android 12+ 에서 정확 알람 권한(SCHEDULE_EXACT_ALARM / USE_EXACT_ALARM)이 없으면
 *    setExactAndAllowWhileIdle → setAndAllowWhileIdle 순서로 안전하게 내려가며 다시 시도한다.
 *  · 예약 자료(다음 알람 날짜·시각·사유)는 Prefs 에 남아 알람 화면·알림 문구에 쓰인다.
 *  · `대리` 직책이 아니거나 알람이 꺼져 있으면 언제나 취소한다.
 */
object MorningAlarmManager {
    const val ACTION_FIRE = "io.github.hn_puls.app.action.MORNING_ALARM"
    const val REQ_ALARM = 7201
    /** v2.1.16 — 「10초 뒤 테스트」 알람: 정규 알람과 요청코드·액션을 따로 두어 덮어쓰지 않는다 */
    const val ACTION_TEST = "io.github.hn_puls.app.action.MORNING_ALARM_TEST"
    const val REQ_TEST = 7205
    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    private fun pending(ctx: Context): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java).setAction(ACTION_FIRE)
        return PendingIntent.getBroadcast(
            ctx, REQ_ALARM, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun testPending(ctx: Context): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java).setAction(ACTION_TEST)
        return PendingIntent.getBroadcast(
            ctx, REQ_TEST, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    fun cancel(ctx: Context) {
        try {
            val am = ctx.getSystemService(AlarmManager::class.java) ?: return
            am.cancel(pending(ctx))
        } catch (e: Exception) {}
    }

    private fun savePlan(p: SharedPreferences, date: LocalDate, minutes: Int, reason: String) {
        p.edit()
            .putString(Prefs.KEY_MORNING_PDATE, date.toString())
            .putInt(Prefs.KEY_MORNING_PMIN, minutes)
            .putString(Prefs.KEY_MORNING_PREASON, reason)
            .apply()
    }

    /**
     * 웹(설정 화면)이 넘겨 준 다음 알람을 그대로 예약한다.
     * date 가 비었거나 이미 지났으면 캐시된 자료로 다시 계산한다(reschedule).
     */
    fun applyWebPlan(ctx: Context, on: Boolean, date: String, time: String, reason: String) {
        try {
            val p = Prefs.get(ctx)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!on || !MorningAlarmRule.isDaeri(role)) { cancel(ctx); return }
            val now = ZonedDateTime.now(KST)
            val d: LocalDate? = try {
                val s = date.trim()
                if (s.isEmpty()) null else LocalDate.parse(s)
            } catch (e: Exception) { null }
            val m = MorningAlarmRule.parseHm(time)
            if (d != null && m != null && m > 0) {
                val at = d.atTime(m / 60, m % 60).atZone(KST)
                if (at.isAfter(now)) {
                    savePlan(p, d, m, reason.trim())
                    schedule(ctx, at)
                    return
                }
            }
            reschedule(ctx)
        } catch (e: Exception) {}
    }

    /**
     * 캐시된 공휴일 · 연차 · 3329 첫 배차로 지금 이후 처음 올 알람을 계산해 예약한다.
     * 대리 직책이 아니거나 꺼져 있으면 예약을 취소하고 null.
     */
    fun reschedule(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): MorningAlarmRule.Plan? {
        try {
            val p = Prefs.get(ctx)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) {
                cancel(ctx); return null
            }
            val plan = MorningAlarmRule.nextAlarm(
                now,
                Prefs.holidays(p),
                Prefs.morningLeave(p),
                Prefs.morningEarliest(p)
            )
            if (plan == null) { cancel(ctx); return null }
            savePlan(p, plan.date, plan.minutes, plan.reason)
            schedule(ctx, plan.atTime(KST))
            return plan
        } catch (e: Exception) { return null }
    }

    /** 계산된 계획 하나를 바로 예약한다(서비스가 새로 계산했을 때) */
    fun schedule(ctx: Context, plan: MorningAlarmRule.Plan) {
        if (!plan.on) return
        savePlan(Prefs.get(ctx), plan.date, plan.minutes, plan.reason)
        schedule(ctx, plan.atTime(KST))
    }

    fun schedule(ctx: Context, at: ZonedDateTime) {
        try {
            val atMs = at.toInstant().toEpochMilli()
            val pi = pending(ctx)
            val show = PendingIntent.getActivity(
                ctx, REQ_ALARM + 1,
                Intent(ctx, MorningAlarmActivity::class.java).addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
                ),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            arm(ctx, atMs, pi, show)
        } catch (e: Exception) {}
    }

    /**
     * 「10초 뒤 테스트」 — 지금부터 delaySec 초 뒤에 같은 기상 알람(전체화면·알람 해제·선택한 알람음)을
     * 울린다. 정규 알람(PendingIntent REQ_ALARM)과 다른 요청코드(REQ_TEST)를 써서 정규 예약을 건드리지 않는다.
     * 정확 알람 권한이 없으면 같은 폴백(setExactAndAllowWhileIdle → setAndAllowWhileIdle)으로 예약한다.
     */
    fun scheduleTest(ctx: Context, delaySec: Int = 10) {
        try {
            val sec = MorningAlarmRule.testDelaySec(delaySec)
            val atMs = System.currentTimeMillis() + sec * 1000L
            val pi = testPending(ctx)
            val show = PendingIntent.getActivity(
                ctx, REQ_TEST + 1,
                Intent(ctx, MorningAlarmActivity::class.java).addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
                ),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            arm(ctx, atMs, pi, show)
        } catch (e: Exception) {}
    }

    /** AlarmManager 예약 공통부 — 알람 시계 등급 → 정확 → 유휴 허용 순서로 안전하게 내려간다 */
    private fun arm(ctx: Context, atMs: Long, pi: PendingIntent, show: PendingIntent) {
        try {
            val am = ctx.getSystemService(AlarmManager::class.java) ?: return
            if (Build.VERSION.SDK_INT >= 31) {
                var done = false
                if (am.canScheduleExactAlarms()) {
                    try {
                        am.setAlarmClock(AlarmManager.AlarmClockInfo(atMs, show), pi)
                        done = true
                    } catch (e: Exception) { done = false }
                    if (!done) {
                        try {
                            am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMs, pi)
                            done = true
                        } catch (e: Exception) { done = false }
                    }
                }
                if (!done) {
                    // 정확 알람 권한이 없는 기기 — 그래도 기기를 깨워 울리도록 폴백(수 분 늦을 수 있음)
                    try {
                        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMs, pi)
                        done = true
                    } catch (e: Exception) {}
                }
            } else if (Build.VERSION.SDK_INT >= 23) {
                try {
                    am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMs, pi)
                } catch (e: Exception) {
                    am.set(AlarmManager.RTC_WAKEUP, atMs, pi)
                }
            } else {
                am.setExact(AlarmManager.RTC_WAKEUP, atMs, pi)
            }
        } catch (e: Exception) {}
    }
}
