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
 * ⏰ 3329 박대리 기상 알람 예약 (v2.1.17 — 5분 간격 1시간 반복 + 전체해제 + 설정)
 *
 *  · AlarmManager.setAlarmClock 으로 기준 시각부터 같은 날짜 intervalMin(기본 5분) 간격으로
 *    durationMin(기본 60분) 동안의 모든 알람을 **각각 다른 요청코드**(REQ_SLOT_BASE + 슬롯번호)로 예약한다.
 *      예: 07:20 → 07:20 · 07:25 · … · 08:20 (13개).
 *  · 「알람 해제」는 지금 울리는 슬롯만 멈춘다 — 남은 슬롯 예약은 그대로라 다음 5분 알람이 이어서 울린다.
 *  · 「전체해제」는 지금 알람을 멈추고 오늘 남은 슬롯을 모두 취소한다(다음 날 정규 알람은 새로 잡는다).
 *  · 알람이 울릴 때마다 Receiver 가 afterFire() 를 부른다 — 오늘 남은 슬롯이 있으면 아무것도 건드리지 않고,
 *    마지막 슬롯이 울린 뒤에야 다음 날 알람을 잡는다(진행 중인 오늘 슬롯을 덮어쓰지 않는다).
 *  · v2.1.16 의 +10/+20 후속 슬롯(REQ_ALARM_10=7202 · REQ_ALARM_20=7203)은 기본 5분 반복에 포함되므로
 *    새 반복 슬롯으로 대체하고, 업그레이드 때 남아 있을 옛 예약은 cancel()/cancelAllSlots() 에서 함께 취소한다.
 *  · Android 12+ 에서 정확 알람 권한(SCHEDULE_EXACT_ALARM / USE_EXACT_ALARM)이 없으면
 *    setExactAndAllowWhileIdle → setAndAllowWhileIdle 순서로 안전하게 내려가며 다시 시도한다.
 *  · 예약 자료(다음 알람 날짜·시각·사유)는 Prefs 에 남아 알람 화면·알림 문구에 쓰인다.
 *  · `대리` 직책이 아니거나 알람이 꺼져 있으면 언제나 취소한다.
 */
object MorningAlarmManager {
    const val ACTION_FIRE = "io.github.hn_puls.app.action.MORNING_ALARM"
    /** v2.1.15/16 정규 요청코드 — v2.1.17 부터는 업그레이드 때 남은 옛 예약을 취소하는 데만 쓴다 */
    const val REQ_ALARM = 7201
    /** v103 +10분·+20분 후속 알람 요청코드 — 기본 5분 반복에 포함 · 옛 예약 정리용 */
    const val REQ_ALARM_10 = 7202
    const val REQ_ALARM_20 = 7203
    /** v2.1.17 — 알람이 울린 기준 시각으로부터의 간격(분). 0=기준 알람 · 5·10·…=반복 알람 */
    const val EXTRA_FOLLOW = "morning_follow_min"
    /** v2.1.17 — 반복 슬롯 번호(0부터). PendingIntent 요청코드 = REQ_SLOT_BASE + 슬롯번호 */
    const val EXTRA_SLOT = "morning_slot"
    const val REQ_SLOT_BASE = 7301
    /** 반복 슬롯 최대 개수 — 1분 간격 · 180분이면 181개 */
    const val MAX_SLOTS = MorningAlarmRule.MAX_DURATION_MIN + 1
    /** v2.1.16 — 「10초 뒤 테스트」 알람: 정규 알람과 요청코드·액션을 따로 두어 덮어쓰지 않는다 */
    const val ACTION_TEST = "io.github.hn_puls.app.action.MORNING_ALARM_TEST"
    const val REQ_TEST = 7205
    /** v2.1.18 — 요일별 알람: 요청코드 = REQ_CUSTOM_BASE + 알람번호*CUSTOM_STRIDE + 슬롯번호 */
    const val REQ_CUSTOM_BASE = 8000
    const val CUSTOM_STRIDE = 200
    /** v2.1.18 — 이 방송이 몇 번째 요일별 알람인가(정규 알람이면 없음) */
    const val EXTRA_CUSTOM = "morning_custom_idx"
    const val EXTRA_CUSTOM_MIN = "morning_custom_min"
    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    /* ── 옛 v2.1.15/16 예약 (정리용) ────────────────────────────────────── */
    private fun legacyPending(ctx: Context): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java).setAction(ACTION_FIRE)
        return PendingIntent.getBroadcast(
            ctx, REQ_ALARM, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun legacyFollowPending(ctx: Context, followMin: Int): PendingIntent {
        val req = if (followMin >= 20) REQ_ALARM_20 else REQ_ALARM_10
        val i = Intent(ctx, MorningAlarmReceiver::class.java)
            .setAction(ACTION_FIRE)
            .putExtra(EXTRA_FOLLOW, followMin)
        return PendingIntent.getBroadcast(
            ctx, req, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    /* ── v2.1.17 반복 슬롯 예약 ─────────────────────────────────────────── */
    private fun slotPending(ctx: Context, slot: Int, offsetMin: Int): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java)
            .setAction(ACTION_FIRE)
            .putExtra(EXTRA_SLOT, slot)
            .putExtra(EXTRA_FOLLOW, offsetMin)
        return PendingIntent.getBroadcast(
            ctx, REQ_SLOT_BASE + slot, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun testPending(ctx: Context): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java).setAction(ACTION_TEST)
        return PendingIntent.getBroadcast(
            ctx, REQ_TEST, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    /* ── v2.1.18 요일별 알람 예약 ───────────────────────────────────────── */
    private fun customPending(ctx: Context, idx: Int, slot: Int, offsetMin: Int, baseMin: Int): PendingIntent {
        val i = Intent(ctx, MorningAlarmReceiver::class.java)
            .setAction(ACTION_FIRE)
            .putExtra(EXTRA_CUSTOM, idx)
            .putExtra(EXTRA_CUSTOM_MIN, baseMin)
            .putExtra(EXTRA_SLOT, slot)
            .putExtra(EXTRA_FOLLOW, offsetMin)
        return PendingIntent.getBroadcast(
            ctx, REQ_CUSTOM_BASE + idx * CUSTOM_STRIDE + slot, i,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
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

    /** 옛 v2.1.15/16 정규·+10/+20 예약을 취소한다(업그레이드 정리) */
    private fun cancelLegacy(ctx: Context) {
        try {
            cancelPi(ctx, legacyPending(ctx))
            cancelPi(ctx, legacyFollowPending(ctx, 10))
            cancelPi(ctx, legacyFollowPending(ctx, 20))
            Prefs.get(ctx).edit()
                .remove(Prefs.KEY_MORNING_FDATE).remove(Prefs.KEY_MORNING_FMIN)
                .apply()
        } catch (e: Exception) {}
    }

    /** 지금 예약된 반복 슬롯(요청코드 REQ_SLOT_BASE + 0…n-1)을 모두 취소하고 활성 슬롯 표시를 지운다 */
    private fun cancelAllSlots(ctx: Context) {
        try {
            val p = Prefs.get(ctx)
            val tracked = p.getInt(Prefs.KEY_MORNING_SLOTN, 0).coerceIn(0, MAX_SLOTS)
            /* 추적 값이 없거나 작아도 기본 13개(5분·60분) 슬롯은 늘 취소해 둔다 */
            val n = minOf(MAX_SLOTS, maxOf(tracked, 13))
            for (i in 0 until n) cancelPi(ctx, slotPending(ctx, i, 0))
            p.edit()
                .remove(Prefs.KEY_MORNING_ADATE).remove(Prefs.KEY_MORNING_AMIN)
                .remove(Prefs.KEY_MORNING_SLOTN)
                .apply()
        } catch (e: Exception) {}
    }

    /** 정규 예약 슬롯과 옛 +10/+20 예약만 취소한다(요일별 알람은 그대로) */
    fun cancelAuto(ctx: Context) {
        try {
            cancelAllSlots(ctx)
            cancelLegacy(ctx)
        } catch (e: Exception) {}
    }

    /** v2.1.18 — 지금 예약된 요일별 알람 슬롯을 모두 취소한다 */
    private fun cancelAllCustomSlots(ctx: Context) {
        try {
            val p = Prefs.get(ctx)
            val e = p.edit()
            var dirty = false
            for (idx in 0 until MorningAlarmRule.MAX_CUSTOM_ALARMS) {
                val k = Prefs.KEY_MORNING_CARMED_PREFIX + idx
                val n = p.getInt(k, 0).coerceIn(0, MAX_SLOTS)
                if (n <= 0) continue
                for (s in 0 until n) cancelPi(ctx, customPending(ctx, idx, s, 0, 0))
                e.remove(k)
                dirty = true
            }
            if (dirty) e.apply()
        } catch (e: Exception) {}
    }

    /** 정규·반복 슬롯·옛 후속 알람·요일별 알람까지 전부 취소한다 — OFF · 대리 아님 · 알람 없는 날 */
    fun cancel(ctx: Context) {
        try {
            cancelAuto(ctx)
            cancelAllCustomSlots(ctx)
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
     * 지금(T 이상 ~ T+duration)이 오늘 예약된 반복 알람의 진행 창 안인가.
     * 이 창에서는 오늘 남은 슬롯을 지키고, 다음 날 알람을 잡을 때도 오늘 슬롯을 덮어쓰지 않는다.
     */
    fun hasActiveSlotsToday(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        return try {
            val p = Prefs.get(ctx)
            val ad = p.getString(Prefs.KEY_MORNING_ADATE, "").orEmpty()
            if (ad != now.toLocalDate().toString()) return false
            val am = p.getInt(Prefs.KEY_MORNING_AMIN, -1)
            if (am < 0 || am >= 1440) return false
            val cfg = Prefs.morningConfig(p)
            val last = MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin).last()
            val base = now.toLocalDate().atTime(am / 60, am % 60).atZone(KST)
            base.plusMinutes(last.toLong()).toInstant().toEpochMilli() > now.toInstant().toEpochMilli()
        } catch (e: Exception) { false }
    }

    /** 방금 울린 슬롯(offsetMin) 뒤에 오늘 아직 울릴 슬롯이 남아 있는가 */
    private fun hasFutureSlotAfter(ctx: Context, offsetMin: Int, now: ZonedDateTime): Boolean {
        return try {
            val p = Prefs.get(ctx)
            val ad = p.getString(Prefs.KEY_MORNING_ADATE, "").orEmpty()
            if (ad != now.toLocalDate().toString()) return false
            val am = p.getInt(Prefs.KEY_MORNING_AMIN, -1)
            if (am < 0 || am >= 1440) return false
            val cfg = Prefs.morningConfig(p)
            val offsets = MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin)
            val base = now.toLocalDate().atTime(am / 60, am % 60).atZone(KST)
            val nowMs = now.toInstant().toEpochMilli()
            offsets.any { it > offsetMin && base.plusMinutes(it.toLong()).toInstant().toEpochMilli() > nowMs + 300L }
        } catch (e: Exception) { false }
    }

    /**
     * 웹(알람 탭·설정 화면)이 넘겨 준 다음 알람을 그대로 예약한다.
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
                if (at.isAfter(now) || hasActiveSlotsToday(ctx, now)) {
                    armPlan(ctx, d, m, reason.trim(), now)
                    return
                }
            }
            reschedule(ctx, now)
        } catch (e: Exception) {}
    }

    /**
     * 캐시된 공휴일 · 연차 · 3329 첫 배차(일일 배차 탭 + 예약현황)로 지금 이후 처음 올 알람을 계산해 예약한다.
     * 대리 직책이 아니거나 꺼져 있으면 예약을 취소하고 null.
     */
    fun reschedule(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): MorningAlarmRule.Plan? {
        try {
            val p = Prefs.get(ctx)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) {
                cancel(ctx); return null
            }
            val cfg = Prefs.morningConfig(p)
            val plan = MorningAlarmRule.nextAlarm(
                now,
                Prefs.holidays(p),
                Prefs.morningLeave(p),
                Prefs.morningEarliest(p),
                45,
                cfg
            )
            if (plan == null) {
                /* 오늘 반복 알람이 한창 울리는 중이면 남은 슬롯을 지우지 않는다 */
                if (!hasActiveSlotsToday(ctx, now)) cancelAuto(ctx)
                scheduleCustom(ctx, now)
                return null
            }
            armPlan(ctx, plan.date, plan.minutes, plan.reason, now)
            scheduleCustom(ctx, now)
            return plan
        } catch (e: Exception) { return null }
    }

    /** 계산된 계획 하나를 바로 예약한다(서비스가 새로 계산했을 때) */
    fun schedule(ctx: Context, plan: MorningAlarmRule.Plan) {
        if (!plan.on) return
        val now = ZonedDateTime.now(KST)
        armPlan(ctx, plan.date, plan.minutes, plan.reason, now)
    }

    fun schedule(ctx: Context, at: ZonedDateTime) {
        try {
            val now = ZonedDateTime.now(KST)
            armPlan(ctx, at.toLocalDate(), at.hour * 60 + at.minute, "", now)
        } catch (e: Exception) {}
    }

    /**
     * 계획 하나를 예약한다.
     *  · 오늘 반복 슬롯이 아직 남아 있는데 다음 날(또는 그 이후) 계획이 들어오면 오늘 슬롯은 건드리지 않고
     *    다음 날 계획만 저장해 둔다(마지막 슬롯이 울린 뒤 afterFire → reschedule 이 실제로 잡는다).
     *  · 오늘 계획이거나 진행 창이 아니면 옛 슬롯을 모두 취소하고 이 계획의 반복 슬롯을 새로 잡는다.
     */
    private fun armPlan(ctx: Context, date: LocalDate, minutes: Int, reason: String, now: ZonedDateTime) {
        try {
            val p = Prefs.get(ctx)
            if (hasActiveSlotsToday(ctx, now) && date != now.toLocalDate()) {
                savePlan(p, date, minutes, reason)
                return
            }
            val cfg = Prefs.morningConfig(p)
            val offsets = MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin)
            cancelAllSlots(ctx)
            val base = date.atTime(minutes / 60, minutes % 60).atZone(KST)
            val nowMs = now.toInstant().toEpochMilli()
            var armed = 0
            for ((i, off) in offsets.withIndex()) {
                val t = base.plusMinutes(off.toLong())
                if (t.toInstant().toEpochMilli() > nowMs + 500L) {
                    arm(ctx, t.toInstant().toEpochMilli(), slotPending(ctx, i, off), showActivity(ctx, REQ_SLOT_BASE + i + 1))
                    armed++
                }
            }
            if (armed > 0) {
                p.edit()
                    .putString(Prefs.KEY_MORNING_ADATE, date.toString())
                    .putInt(Prefs.KEY_MORNING_AMIN, minutes)
                    .putInt(Prefs.KEY_MORNING_SLOTN, offsets.size)
                    .apply()
            }
            savePlan(p, date, minutes, reason)
        } catch (e: Exception) {}
    }

    /**
     * v2.1.17 — 알람 슬롯 하나가 울린 직후 Receiver 가 부른다.
     *  같은 날 남은 슬롯이 있으면 그대로 두고, 마지막 슬롯까지 울렸으면 다음 날 알람을 새로 잡는다.
     */
    fun afterFire(ctx: Context, offsetMin: Int, now: ZonedDateTime = ZonedDateTime.now(KST)) {
        try {
            val p = Prefs.get(ctx)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) return
            if (hasFutureSlotAfter(ctx, offsetMin, now)) return
            /* 오늘 반복 알람은 끝났다 — 활성 슬롯 표시를 지우고 다음 알람을 다시 잡는다 */
            p.edit()
                .remove(Prefs.KEY_MORNING_ADATE).remove(Prefs.KEY_MORNING_AMIN)
                .remove(Prefs.KEY_MORNING_SLOTN)
                .apply()
            reschedule(ctx, now)
        } catch (e: Exception) {}
    }

    /**
     * v2.1.18 — 요일별 알람 슬롯이 울린 직후 Receiver 가 부른다.
     *  남은 슬롯(오늘 반복 창)과 다음에 그 알람이 울릴 회차를 다시 잡는다.
     */
    fun afterFireCustom(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)) {
        try { scheduleCustom(ctx, now) } catch (e: Exception) {}
    }

    /**
     * v2.1.18 — 요일별 알람(복수 · 개별 ON/OFF)을 지금 이후 가장 가까운 회차로 다시 잡는다.
     *  · 알람마다 다른 요청코드(REQ_CUSTOM_BASE + 번호*200 + 슬롯)로 intervalMin 간격·durationMin 기간 슬롯을 예약한다.
     *  · 오늘 반복 창이 아직 남아 있으면 그 회차로 잡고, 창이 끝났으면 요일에 맞는 다음 날로 넘어간다.
     *  · 대리 직책이 아니거나 기상 알람이 꺼져 있으면 모든 요일별 알람 예약을 취소한다.
     */
    fun scheduleCustom(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)) {
        try {
            val p = Prefs.get(ctx)
            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) {
                cancelAllCustomSlots(ctx); return
            }
            cancelAllCustomSlots(ctx)
            val cfg = Prefs.morningConfig(p)
            val offsets = MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin)
            val lastOff = offsets.last()
            val nowMs = now.toInstant().toEpochMilli()
            val todayIso = now.toLocalDate().toString()
            val skipRaw = p.getString(Prefs.KEY_MORNING_CSKIP, "").orEmpty()
            val skip = if (skipRaw == todayIso) skipRaw else ""
            /* v111 — 달력 연동(켜짐)이면 공휴일 · 박대리 연차만 건너뛴다(배차 유무는 보지 않는다) */
            val skipDays = MorningAlarmRule.customSkipDays(
                cfg.calOn, Prefs.holidays(p), Prefs.morningLeave(p), Prefs.morningAlarmSkipDays(p)
            )
            val list = Prefs.morningCustomList(p)
            for ((idx, a) in list.withIndex()) {
                if (idx >= MorningAlarmRule.MAX_CUSTOM_ALARMS) break
                if (!a.on || a.days.isEmpty()) continue
                val day = MorningAlarmRule.customOccurrence(a, now, lastOff, skip, skipDays) ?: continue
                val base = day.atTime(a.minutes / 60, a.minutes % 60).atZone(KST)
                var armed = 0
                for ((i, off) in offsets.withIndex()) {
                    val t = base.plusMinutes(off.toLong()).toInstant().toEpochMilli()
                    if (t > nowMs + 500L) {
                        arm(ctx, t, customPending(ctx, idx, i, off, a.minutes),
                            showActivity(ctx, REQ_CUSTOM_BASE + idx * CUSTOM_STRIDE + i + 1))
                        armed++
                    }
                }
                if (armed > 0) p.edit().putInt(Prefs.KEY_MORNING_CARMED_PREFIX + idx, offsets.size).apply()
            }
        } catch (e: Exception) {}
    }

    /**
     * v2.1.17 — 「전체해제」·앱의 「오늘 알람 전체해제」:
     *  오늘 남은 반복 슬롯(아직 울리지 않은 기준 알람 포함)을 모두 취소하고,
     *  내일부터 다음 켜지는 날의 반복 알람은 그대로 새로 잡아 둔다.
     *  v2.1.18 — 요일별 알람도 오늘 것은 모두 끄고(오늘 건너뜀 표시) 내일부터 다시 잡는다.
     *  오늘 예약된 알람이 없으면 false(아무것도 하지 않음).
     */
    fun cancelTodayMorningAlarms(ctx: Context, now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        return try {
            val p = Prefs.get(ctx)
            val today = now.toLocalDate().toString()
            val ad = p.getString(Prefs.KEY_MORNING_ADATE, "").orEmpty()
            val pd = p.getString(Prefs.KEY_MORNING_PDATE, "").orEmpty()
            var customToday = false
            try {
                val cfg = Prefs.morningConfig(p)
                val last = MorningAlarmRule.offsetList(cfg.intervalMin, cfg.durationMin).last()
                val skipDays = MorningAlarmRule.customSkipDays(
                    cfg.calOn, Prefs.holidays(p), Prefs.morningLeave(p), Prefs.morningAlarmSkipDays(p)
                )
                for (a in Prefs.morningCustomList(p)) {
                    val d = MorningAlarmRule.customOccurrence(a, now, last, "", skipDays)
                    if (d != null && d.toString() == today) { customToday = true; break }
                }
            } catch (e0: Exception) {}
            if (ad != today && pd != today && !customToday) return false
            cancelAuto(ctx)
            p.edit().putString(Prefs.KEY_MORNING_CSKIP, today).apply()
            cancelAllCustomSlots(ctx)
            reschedule(ctx, now.toLocalDate().plusDays(1).atStartOfDay(KST))
            true
        } catch (e: Exception) { false }
    }

    /**
     * 「10초·2분·5분 뒤 테스트」 — 지금부터 delaySec 초 뒤에 같은 기상 알람(전체화면·알람 해제·전체해제·선택한 알람음)을
     * 울린다. 정규 알람 슬롯과 다른 요청코드(REQ_TEST)를 써서 정규 예약을 건드리지 않는다.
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
