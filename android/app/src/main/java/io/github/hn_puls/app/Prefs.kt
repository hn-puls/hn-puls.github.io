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

    /** 서버 push 모듈(PUSH_VEH_RULES)과 같은 규칙 — 내 직책이 담당하는 차량 */
    fun allowedVehicles(role: String): List<String> {
        val r = role.replace(Regex("\\s+"), "")
        if (r.isEmpty()) return emptyList()
        val out = LinkedHashSet<String>()
        if (r == "관리자") out.add("3329")
        if (r.contains("대리")) out.add("3329")
        if (r.contains("팀장")) out.add("5988")
        if (r.contains("김주임")) out.add("3439")
        if (r.contains("위주임")) out.add("5330")     /* 2026-12-18 — 서버 PUSH_VEH_RULES 의 5330 위주임 과 같은 규칙 */
        return out.toList()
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
