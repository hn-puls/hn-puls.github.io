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
 * ⏰ 3329 박대리 기상 알람 예약 (v2.1.15 → v103 추가 알람·오늘 모두 끄기)
 *
 *  · AlarmManager.setAlarmClock 으로 06:20 / 07:20 KST 에 정확히 깨운다(알람 시계와 같은 등급).
 *  · v103 — 같은 날짜 기준 +10분(REQ_ALARM_10 = 7202) · +20분(REQ_ALARM_20 = 7203) 후속 알람도 함께 예약한다.
 *    후속 알람은 별도 요청코드·EXTRA_FOLLOW 로 구분하고, 그날 알람이 꺼지는 날·OFF 면 세 요청을 모두 취소한다.
 *  · 메인 알람이 울려 다음 날 정규 알람을 다시 잡을 때, 오늘 아직 남은 +10/+20 후속 알람(요청코드 슬롯)은
 *    덮어쓰지 않는다(followUpsInFlight). 오늘 후속 알람이 모두 울렸거나 「모두 끄기」로 지웠을 때만
 *    다음 날의 +10/+20 슬롯을 새로 잡는다.
 *  · Android 12+ 에서 정확 알람 권한(SCHEDULE_EXACT_ALARM / USE_EXACT_ALARM)이 없으면
 *    setExactAndAllowWhileIdle → setAndAllowWhileIdle 순서로 안전하게 내려가며 다시 시도한다.
 *  · 예약 자료(다음 알람 날짜·시각·사유)는 Prefs 에 남아 알람 화면·알림 문구에 쓰인다.
 *  · `대리` 직책이 아니거나 알람이 꺼져 있으면 언제나 취소한다.
 */
object MorningAlarmManager {
    const val ACTION_FIRE = "io.github.hn_puls.app.action.MORNING_ALARM"
    const val REQ_ALARM = 7201
    /** v103 — +10분·+20분 후속 알람 요청코드 (정규 REQ_ALARM 과 분리) */
    const val REQ_ALARM_10 = 7202
    const val REQ_ALARM_20 = 7203
    const val EXTRA_FOLLOW = "morning_follow_min"
    const val FOLLOW_10 = 10
    const val FOLLOW_20 = 20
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

    /** v103 — +10분·+20분 후속 알람 PendingIntent (요청코드 REQ_ALARM_10/REQ_ALARM_20 · EXTRA_FOLLOW) */
    private fun followPending(ctx: Context, followMin: Int): PendingIntent {
        val req = if (followMin >= FOLLOW_20) REQ_ALARM_20 else REQ_ALARM_10
        val i = Intent(ctx, MorningAlarmReceiver::class.java)
            .setAction(ACTION_FIRE)
            .putExtra(EXTRA_FOLLOW, followMin)
        return PendingIntent.getBroadcast(
            ctx, req, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun testPending(ctx: Context): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java).setAction(ACTION_TEST)
        return PendingIntent.getBroadcast(
            ctx, REQ_TEST, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun showActivity(ctx: Context, req: Int): PendingIntent = PendingIntent.getActivity(
        ctx, req,
        Intent(ctx, MorningAlarmActivity::class.java).addFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        ),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    private fun cancelPi(ctx: Context, pi: PendingIntent) {
        try { ctx.getSystemService(AlarmManager::class.java)?.cancel(pi) } catch (e: Exception) {}
    }

    /** 정규 알람 + 오늘 추가 알람(REQ_ALARM_10·20)까지 전부 취소한다 — OFF · 대리 아님 · 알람 없는 날 */
    fun cancel(ctx: Context) {
        try {
            cancelPi(ctx, pending(ctx))
            cancelPi(ctx, followPending(ctx, FOLLOW_10))
            cancelPi(ctx, followPending(ctx, FOLLOW_20))
            clearFollow(ctx)
        } catch (e: Exception) {}
    }

    /** +10분·+20분 추가 알람만 취소한다(다음 정규 알람은 그대로) */
    private fun cancelFollowUps(ctx: Context) {
        try {
            cancelPi(ctx, followPending(ctx, FOLLOW_10))
            cancelPi(ctx, followPending(ctx, FOLLOW_20))
            clearFollow(ctx)
        } catch (e: Exception) {}
    }

    private fun clearFollow(ctx: Context) {
        try {
            Prefs.get(ctx).edit()
                .remove(Prefs.KEY_MORNING_FDATE).remove(Prefs.KEY_MORNING_FMIN)
                .apply()
        } catch (e: Exception) {}
    }

    private fun saveFollow(ctx: Context, date: LocalDate, minutes: Int) {
        try {
            Prefs.get(ctx).edit()
                .putString(Prefs.KEY_MORNING_FDATE, date.toString())
                .putInt(Prefs.KEY_MORNING_FMIN, minutes)
                .apply()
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
     * 지금(T 이상 ~ T+20분 전)이 오늘 예약된 추가 알람의 진행 창 안인가.
     * 이 창에서는 REQ_ALARM_10·REQ_ALARM_20 슬롯이 오늘의 +10분·+20분 알람을 쥐고 있으므로,
     * 다음 날 정규 알람을 다시 잡더라도 이 두 슬롯을 덮어쓰지 않는다.
     */
    internal fun followUpsInFlight(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        return try {
            val p = Prefs.get(ctx)
            val fd = p.getString(Prefs.KEY_MORNING_FDATE, "").orEmpty()
            val fm = p.getInt(Prefs.KEY_MORNING_FMIN, -1)
            if (fm < 0 || fd != now.toLocalDate().toString()) return false
            val base = now.toLocalDate().atTime(fm / 60, fm % 60).atZone(KST)
            !now.isBefore(base) && now.isBefore(base.plusMinutes(FOLLOW_20.toLong()))
        } catch (e: Exception) { false }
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
                    armPlan(ctx, d, m, at, now)
                    return
                }
            }
            reschedule(ctx, now)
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
            armPlan(ctx, plan.date, plan.minutes, plan.atTime(KST), now)
            return plan
        } catch (e: Exception) { return null }
    }

    /** 계산된 계획 하나를 바로 예약한다(서비스가 새로 계산했을 때) */
    fun schedule(ctx: Context, plan: MorningAlarmRule.Plan) {
        if (!plan.on) return
        val now = ZonedDateTime.now(KST)
        savePlan(Prefs.get(ctx), plan.date, plan.minutes, plan.reason)
        armPlan(ctx, plan.date, plan.minutes, plan.atTime(KST), now)
    }

    fun schedule(ctx: Context, at: ZonedDateTime) {
        try {
            val now = ZonedDateTime.now(KST)
            armPlan(ctx, at.toLocalDate(), at.hour * 60 + at.minute, at, now)
        } catch (e: Exception) {}
    }

    /** 정규 알람 1건 + (진행 중인 오늘 후속 알람이 없으면) 같은 날짜의 +10분·+20분 추가 알람 2건을 예약 */
    private fun armPlan(ctx: Context, date: LocalDate, minutes: Int, at: ZonedDateTime, now: ZonedDateTime) {
        try {
            arm(ctx, at.toInstant().toEpochMilli(), pending(ctx), showActivity(ctx, REQ_ALARM + 1))
        } catch (e: Exception) {}
        /* 오늘의 +10/+20 이 아직 살아 있으면 그 슬롯(요청코드 REQ_ALARM_10/20)을 건드리지 않는다 */
        if (followUpsInFlight(ctx, now)) return
        scheduleFollowUps(ctx, date, minutes, now)
    }

    /** 같은 날짜 기준 +10분·+20분 후속 알람 예약 — 이미 지난 시각은 건너뛴다 */
    private fun scheduleFollowUps(ctx: Context, date: LocalDate, minutes: Int, now: ZonedDateTime) {
        try {
            val base = date.atTime(minutes / 60, minutes % 60).atZone(KST)
            val nowMs = now.toInstant().toEpochMilli()
            val t10 = base.plusMinutes(FOLLOW_10.toLong())
            val t20 = base.plusMinutes(FOLLOW_20.toLong())
            if (t10.toInstant().toEpochMilli() > nowMs) {
                arm(ctx, t10.toInstant().toEpochMilli(), followPending(ctx, FOLLOW_10), showActivity(ctx, REQ_ALARM_10 + 1))
            }
            if (t20.toInstant().toEpochMilli() > nowMs) {
                arm(ctx, t20.toInstant().toEpochMilli(), followPending(ctx, FOLLOW_20), showActivity(ctx, REQ_ALARM_20 + 1))
            }
            if (t20.toInstant().toEpochMilli() > nowMs) saveFollow(ctx, date, minutes) else clearFollow(ctx)
        } catch (e: Exception) {}
    }

    /**
     * v103 — 「모두 끄기」·앱의 「오늘 알람 모두 끄기」:
     *  오늘 예약된 정규 알람(아직 안 울렸으면)과 +10분·+20분 후속 알람을 모두 취소하고,
     *  내일(다음 켜지는 날) 정규 알람과 그 날의 +10분·+20분 추가 알람은 그대로 새로 잡아 둔다.
     *  오늘 예약된 알람이 없으면 false(아무것도 하지 않음).
     */
    fun cancelTodayMorningAlarms(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        return try {
            val p = Prefs.get(ctx)
            val today = now.toLocalDate().toString()
            val fdate = p.getString(Prefs.KEY_MORNING_FDATE, "").orEmpty()
            val pdate = p.getString(Prefs.KEY_MORNING_PDATE, "").orEmpty()
            var did = false
            if (fdate == today) { cancelFollowUps(ctx); did = true }
            if (pdate == today) { cancelPi(ctx, pending(ctx)); did = true }
            if (!did) return false
            if (pdate == today) {
                /* 오늘 알람은 껐다 — 오늘은 건너뛰고 내일부터 다음 켜지는 날을 다시 잡는다 */
                reschedule(ctx, now.toLocalDate().plusDays(1).atStartOfDay(KST))
            } else {
                reschedule(ctx, now)
            }
            true
        } catch (e: Exception) { false }
    }

    /**
     * 「10초·2분·5분 뒤 테스트」 — 지금부터 delaySec 초 뒤에 같은 기상 알람(전체화면·알람 해제·모두 끄기·선택한 알람음)을
     * 울린다. 정규 알람(PendingIntent REQ_ALARM)과 다른 요청코드(REQ_TEST)를 써서 정규 예약을 건드리지 않는다.
     * 정확 알람 권한이 없으면 같은 폴백(setExactAndAllowWhileIdle → setAndAllowWhileIdle)으로 예약한다.
     */
    fun scheduleTest(ctx: Context, delaySec: Int = 10) {
        try {
            val sec = MorningAlarmRule.testDelaySec(delaySec)
            val atMs = System.currentTimeMillis() + sec * 1000L
            val pi = testPending(ctx)
            val show = showActivity(ctx, REQ_TEST + 1)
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
