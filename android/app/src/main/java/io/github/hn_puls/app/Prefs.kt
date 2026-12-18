package io.github.hn_puls.app

import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import java.time.ZoneId
import java.time.ZonedDateTime

/** 네이티브 앱이 기억하는 값 — 로그인 토큰·직책·알림음·감시 스냅샷 */
object Prefs {
    const val NAME = "hn_native_v1"
    const val KEY_AUTH = "auth"
    const val KEY_ROLE = "role"
    const val KEY_SOUND = "sound"
    const val KEY_VER = "ver"
    const val KEY_PERM_ASKED = "perm_asked"
    const val KEY_PERM_DENIED = "perm_denied"
    const val KEY_SNAP_DATE = "snap_date"
    const val KEY_SNAP_KEYS = "snap_keys"
    const val KEY_NOTICE_SIG = "notice_sig"
    const val KEY_NID = "nid"

    /** ↩ 복귀 알림 설정 (v2.1.5) — 웹 ds.ret.noti.on.v1 · ds.ret.noti.snd.v1 과 동기화 */
    const val KEY_RET_ON = "ret_on"                 // Boolean — 없으면 켜짐(웹 기본값과 같다)
    const val KEY_RET_SND = "ret_snd"               // Int 1~30 — 없으면 1
    const val KEY_RET_SNAP = "ret_snap"             // 오늘 복귀 스냅샷 문자열
    const val KEY_RET_SNAP_DATE = "ret_snap_date"   // 스냅샷 날짜(KST YYYY-MM-DD)
    const val KEY_RET_MINE_VEH = "ret_mine_veh"     // 내가 방금 누른 복귀 차량
    const val KEY_RET_MINE_AT = "ret_mine_at"       // 그때 시각(ms)

    /** ⏰ 미리 알림 기록 — 'reminded_2026-12-16_3329|9:10|김금숙' = true (하루에 한 번만 울린다) */
    const val PREFIX_REMINDED = "reminded_"

    /** 🚗 차량–직책 알림 규칙 (v2.1.12) — 서버가 내려준 표를 담아 둔다.
     *  앱에 박아 둔 표를 쓰지 않으므로 차량 추가·번호 변경·삭제 때 앱을 다시 깔 필요가 없다. */
    const val KEY_VEH_RULES = "veh_rules"          // "3329=관리자|대리;5988=팀장;3439=김주임;5330=위주임"
    const val KEY_VEH_RULES_AT = "veh_rules_at"    // 마지막으로 서버에서 **받은** 시각(ms)
    const val KEY_VEH_RULES_TRY = "veh_rules_try"  // 마지막으로 **시도한** 시각(ms) — 실패해도 이 값은 남긴다

    /** 규칙을 새로 받는 간격 — 5분. 그 사이에도 앱을 열거나(syncAuth) 새 차량이 탭에 보이면 바로 받는다 */
    const val RULES_EVERY_MS = 5 * 60 * 1000L
    /** 서버에 닿지 못했을 때 다시 시도하는 간격 — 1분(30초 폴링마다 매번 두드리지 않게) */
    const val RULES_RETRY_MS = 60 * 1000L

    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    fun get(ctx: Context): SharedPreferences =
        ctx.applicationContext.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    fun soundId(ctx: Context): Int =
        get(ctx).getInt(KEY_SOUND, 1).coerceIn(1, 30)

    /** 복귀 알림 켜짐 여부 — 저장 전(기본)에는 웹처럼 켜짐 */
    fun retNotiOn(ctx: Context): Boolean = get(ctx).getBoolean(KEY_RET_ON, true)

    /** 복귀 알림음 1~30 — 기본 1번(맑은 차임) */
    fun retSoundId(ctx: Context): Int = get(ctx).getInt(KEY_RET_SND, 1).coerceIn(1, 30)

    /** 한국 시간 09:00~18:00 (같은 초 단위까지, 웹앱 sndAlertOk 와 같은 기준) */
    fun inAlertWindow(now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        val m = now.hour * 60 + now.minute
        return m in 540..1080
    }

    /** 내 직책이 받는 차량 — **서버가 내려준 규칙**으로 본다. 규칙이 없으면 앱 기본 표(VehRules.DEFAULT_RULES) */
    fun allowedVehicles(p: SharedPreferences, role: String): List<String> =
        VehRules.resolve(p.getString(KEY_VEH_RULES, null), role)

    /** 기기에 담긴 규칙이 없을 때의 답 — 앱에 박아 둔 기본 표(예전 `allowedVehicles(role)` 과 같은 값).
     *  단위 시험·진단용으로 남긴다. 실제 알림 판단은 위 `allowedVehicles(p, role)` 을 쓴다. */
    fun allowedVehicles(role: String): List<String> = VehRules.vehiclesFor(VehRules.DEFAULT_RULES, role)

    /** 기기에 담긴 규칙(없으면 빈 목록) — 탭에 규칙에 없는 새 차량이 보였는지 볼 때 쓴다 */
    fun vehRules(p: SharedPreferences): List<VehRules.Rule> =
        VehRules.decode(p.getString(KEY_VEH_RULES, null))

    /** 서버 규칙을 받아 둔다(성공했을 때만 부른다 — 빈 응답으로 덮어쓰지 않게 서비스가 판단한다) */
    fun saveVehRules(p: SharedPreferences, text: String, at: Long = System.currentTimeMillis()) {
        p.edit().putString(KEY_VEH_RULES, text).putLong(KEY_VEH_RULES_AT, at).putLong(KEY_VEH_RULES_TRY, at).apply()
    }

    /** 지금 새로 받아야 하는가 — 5분이 지났거나, 아직 한 번도 못 받았거나, 시계가 거꾸로 갔거나 */
    fun rulesDue(p: SharedPreferences, nowMs: Long = System.currentTimeMillis()): Boolean {
        val at = p.getLong(KEY_VEH_RULES_AT, 0L)
        val tried = p.getLong(KEY_VEH_RULES_TRY, 0L)
        val fresh = at > 0L && nowMs >= at && (nowMs - at) < RULES_EVERY_MS
        if (fresh) return false
        if (tried > 0L && nowMs >= tried && (nowMs - tried) < RULES_RETRY_MS) return false
        return true
    }

    /** 서버에 다녀온 시각을 남긴다 — 실패해도 남겨 1분 안에 다시 두드리지 않는다 */
    fun markRulesTry(p: SharedPreferences, nowMs: Long = System.currentTimeMillis()) {
        p.edit().putLong(KEY_VEH_RULES_TRY, nowMs).apply()
    }

    /** 앱이 열렸거나 로그인·직책이 바뀌었을 때 — 다음 감시에서 바로 새로 받는다(담아 둔 규칙은 그대로 쓴다) */
    fun markRulesDue(p: SharedPreferences) {
        p.edit().putLong(KEY_VEH_RULES_AT, 0L).putLong(KEY_VEH_RULES_TRY, 0L).apply()
    }

    /** 배차 한 건의 오늘 미리 알림 기록 키 */
    fun reminderKey(date: String, runKey: String): String = PREFIX_REMINDED + date + "_" + runKey

    /** 날짜가 바뀌면 어제까지의 미리 알림 기록을 지운다(오늘 것만 남긴다) */
    fun clearOldReminders(p: SharedPreferences, date: String) {
        val keep = PREFIX_REMINDED + date + "_"
        val stale = p.all.keys.filter { it.startsWith(PREFIX_REMINDED) && !it.startsWith(keep) }
        if (stale.isEmpty()) return
        val e = p.edit()
        for (k in stale) e.remove(k)
        e.apply()
    }

    /** 앱 알림 상태: granted / denied / default */
    fun notifStatus(ctx: Context): String {
        val p = get(ctx)
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return if (p.getBoolean(KEY_PERM_DENIED, false)) "denied" else "default"
        }
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return "granted"
        if (!nm.areNotificationsEnabled()) return "denied"
        val ch = nm.getNotificationChannel(Notifier.CH_DISPATCH)
        if (ch != null && ch.importance == NotificationManager.IMPORTANCE_NONE) return "denied"
        return "granted"
    }

    fun notifGranted(ctx: Context): Boolean = notifStatus(ctx) == "granted"
}
