package io.github.hn_puls.app

import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.UUID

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

    /** 💤 절전·공휴일 (v2.1.13) — 서버 push_rules/push_key 의 holidays({'YYYY-MM-DD':'이름'})를 담는다 */
    const val KEY_HOLIDAYS = "holidays"            // "2026-12-25=크리스마스;2027-01-01=신정"
    const val KEY_HOLIDAYS_AT = "holidays_at"      // 마지막으로 공휴일 목록을 **받은** 시각(ms)

    /** ⏰ 3329 박대리 기상 알람 (v2.1.15) — 웹 ds.morning.on.v1 과 동기화 */
    const val KEY_MORNING_ON = "morning_on"            // Boolean — 없으면 켜짐
    const val KEY_MORNING_EARLIEST = "morning_earliest" // "2026-12-21=440;2026-12-22=-1" (3329 첫 배차 분)
    const val KEY_MORNING_LEAVE = "morning_leave"      // "2026-12-22=박대리 연차;…"
    const val KEY_MORNING_SKIP = "morning_alarm_skip"  // v111 — 웹이 넘긴 안 울리는 날(공휴일 · 박대리 연차) "2026-12-25;2027-01-01;…"
    const val KEY_MORNING_AT = "morning_at"            // 마지막으로 배차·연차를 계산한 시각(ms)
    const val KEY_MORNING_PDATE = "morning_pdate"      // 예약된 다음 알람 날짜(YYYY-MM-DD)
    const val KEY_MORNING_PMIN = "morning_pmin"        // 예약된 다음 알람 시각(분) — 380=06:20 · 440=07:20
    const val KEY_MORNING_PREASON = "morning_preason"  // 예약 사유 문구
    /** v2.1.16 — 기상 알람음 번호: 0 = 폰 기본 알람음, 1~30 = 알림음 목록(웹 ds.morning.snd.v1) */
    const val KEY_MORNING_SND = "morning_snd"
    /** 지금 울리는 기상 알람이 10초 테스트인가 — 알림·전체화면 문구에 쓴다 */
    const val KEY_MORNING_TEST = "morning_test"
    /** v103 — 예약된 +10분·+20분 추가 알람의 기준 날짜(YYYY-MM-DD)와 기준 시각(분) */
    const val KEY_MORNING_FDATE = "morning_fdate"
    const val KEY_MORNING_FMIN = "morning_fmin"
    /** v103 — 지금 울리는 기상 알람이 +10/+20 추가 알람이면 그 분(10·20), 정규·테스트면 0 */
    const val KEY_MORNING_FOLLOW = "morning_follow"
    /** v2.1.17 — 알람 탭 설정(웹 ds.morning.cfg.v1 과 같은 값) · 반복 예약 슬롯 상태 */
    const val KEY_MORNING_CAL = "morning_cal"          // Boolean — 달력 연차·주말·공휴일 자동 제외(기본 true)
    const val KEY_MORNING_T8 = "morning_t8"            // Int — 08시대 배차 기상 시각(분, 기본 380=06:20)
    const val KEY_MORNING_T9 = "morning_t9"            // Int — 09시대 이후 배차 기상 시각(분, 기본 440=07:20)
    const val KEY_MORNING_TNONE = "morning_tnone"      // Int — 배차 없는 평일 기상 시각(분, 기본 440=07:20)
    const val KEY_MORNING_ITV = "morning_itv"          // Int — 반복 간격(분, 기본 5)
    const val KEY_MORNING_DUR = "morning_dur"          // Int — 총 반복 시간(분, 기본 60)
    const val KEY_MORNING_RND = "morning_rnd"          // Boolean — 전체해제 버튼 네 모서리 랜덤(기본 true)
    const val KEY_MORNING_ADATE = "morning_adate"      // String — 지금 예약된 반복 슬롯들의 기준 날짜(YYYY-MM-DD)
    const val KEY_MORNING_AMIN = "morning_amin"        // Int — 지금 예약된 반복 슬롯들의 기준 시각(분)
    const val KEY_MORNING_SLOTN = "morning_slotn"      // Int — 예약한 반복 슬롯 개수(취소할 요청코드 수)
    /** v2.1.18 — 요일별 알람 목록("id|분|1,3,5|1;…") · 오늘 건너뛸 날짜 · 알람별 예약 슬롯 수 */
    /** v2.1.18 — 지금 울리는 알람이 요일별 알람인가(알림·전체화면 문구용 — 정규 알람의 PMIN/PREASON 은 건드리지 않는다) */
    const val KEY_MORNING_CUST = "morning_cust"
    const val KEY_MORNING_CMIN = "morning_cmin"
    const val KEY_MORNING_CREASON = "morning_creason"
    const val KEY_MORNING_LIST = "morning_list"
    const val KEY_MORNING_CSKIP = "morning_cskip"      // String — 「오늘 알람 전체해제」로 건너뛸 날짜(YYYY-MM-DD)
    const val KEY_MORNING_CARMED_PREFIX = "morning_carmed_"
    /** 기상 알람 자료를 새로 계산하는 간격 — 15분 */
    const val MORNING_EVERY_MS = 15 * 60 * 1000L

    /** 📡 연결 끊김 감시 (v2.1.13) — 연속 실패 횟수·끊김 여부·알림 띄움 여부·마지막 성공 시각 */
    const val KEY_NET_FAILS = "net_fails"
    const val KEY_NET_DOWN = "net_down"
    const val KEY_NET_NOTI = "net_noti"
    const val KEY_LAST_OK_AT = "last_ok_at"

    /** 📱 기기 하트비트 (v2.1.13) — 관리자 「폰별 알림 현황」에 이 폰을 한 줄로 남긴다 */
    const val KEY_DEV_ID = "dev_id"

    /** 규칙을 새로 받는 간격 — 5분. 그 사이에도 앱을 열거나(syncAuth) 새 차량이 탭에 보이면 바로 받는다 */
    const val RULES_EVERY_MS = 5 * 60 * 1000L
    /** 서버에 닿지 못했을 때 다시 시도하는 간격 — 1분(30초 폴링마다 매번 두드리지 않게) */
    const val RULES_RETRY_MS = 60 * 1000L

    val KST: ZoneId = ZoneId.of("Asia/Seoul")

    fun get(ctx: Context): SharedPreferences =
        ctx.applicationContext.getSharedPreferences(NAME, Context.MODE_PRIVATE)

    /** 알림음 번호 — v2.1.15 부터 0 은 '폰 기본 알림음'(시스템 기본 알림음) */
    fun soundId(ctx: Context): Int {
        val v = get(ctx).getInt(KEY_SOUND, 1)
        return if (v == 0) 0 else v.coerceIn(1, 30)
    }

    /** 복귀 알림 켜짐 여부 — 저장 전(기본)에는 웹처럼 켜짐 */
    fun retNotiOn(ctx: Context): Boolean = get(ctx).getBoolean(KEY_RET_ON, true)

    /** 복귀 알림음 0~30 — 0 은 폰 기본 알림음(v2.1.15), 기본 1번(맑은 차임) */
    fun retSoundId(ctx: Context): Int {
        val v = get(ctx).getInt(KEY_RET_SND, 1)
        return if (v == 0) 0 else v.coerceIn(1, 30)
    }

    /** 한국 시간 09:00~18:00 (같은 초 단위까지, 웹앱 sndAlertOk 와 같은 기준) */
    fun inAlertWindow(now: ZonedDateTime = ZonedDateTime.now(KST)): Boolean {
        val m = now.hour * 60 + now.minute
        return m in 540..1080
    }

    /** 알림을 울려도 되는 때인가 — 평일(토·일 아님) · 공휴일 아님 · 09:00~18:00 */
    fun alertsAllowed(
        now: ZonedDateTime = ZonedDateTime.now(KST),
        holidays: Map<String, String> = emptyMap()
    ): Boolean = inAlertWindow(now) && !SleepPolicy.isRestDay(now.toLocalDate(), holidays)

    /** 이 기기에 담아 둔 공휴일(서버 공휴일 탭 캐시) — 내장 표(SleepPolicy.DEFAULT_HOLIDAYS)와 합친다 */
    fun holidays(p: SharedPreferences): Map<String, String> =
        SleepPolicy.holidaysWith(p.getString(KEY_HOLIDAYS, null))

    fun holidays(ctx: Context): Map<String, String> = holidays(get(ctx))

    /** 서버가 준 공휴일 목록(holidays)을 담아 둔다 — 빈 응답이면 지우지 않는다 */
    fun saveHolidays(p: SharedPreferences, map: Map<String, String>, at: Long = System.currentTimeMillis()) {
        if (map.isEmpty()) return
        p.edit().putString(KEY_HOLIDAYS, SleepPolicy.encodeHolidays(map)).putLong(KEY_HOLIDAYS_AT, at).apply()
    }

    // ── ⏰ 3329 기상 알람 자료 (v2.1.15) ────────────────────────────────────
    fun morningOn(ctx: Context): Boolean = get(ctx).getBoolean(KEY_MORNING_ON, true)

    /** 기상 알람음 0~30 — 0 은 폰 기본 알람음, 저장 전(기본)에도 0 (v2.1.16) */
    fun morningSoundId(ctx: Context): Int =
        MorningAlarmRule.soundIdOf(get(ctx).getInt(KEY_MORNING_SND, 0))

    /** v2.1.17 — 알람 탭 설정(저장 전에는 기본값: 달력 연동 ON · 06:20/07:20/07:20 · 5분 간격 60분 · 모서리 랜덤 ON) */
    fun morningConfig(p: SharedPreferences): MorningAlarmRule.Config = MorningAlarmRule.Config(
        calOn = p.getBoolean(KEY_MORNING_CAL, true),
        earlyMin = p.getInt(KEY_MORNING_T8, MorningAlarmRule.TIME_EARLY),
        lateMin = p.getInt(KEY_MORNING_T9, MorningAlarmRule.TIME_LATE),
        noneMin = p.getInt(KEY_MORNING_TNONE, MorningAlarmRule.TIME_NONE),
        intervalMin = p.getInt(KEY_MORNING_ITV, MorningAlarmRule.DEFAULT_INTERVAL_MIN),
        durationMin = p.getInt(KEY_MORNING_DUR, MorningAlarmRule.DEFAULT_DURATION_MIN),
        randomCorner = p.getBoolean(KEY_MORNING_RND, true)
    ).sanitized()

    fun morningConfig(ctx: Context): MorningAlarmRule.Config = morningConfig(get(ctx))

    /** v2.1.17 — 웹 알람 탭에서 바꾼 설정을 Prefs 에 담는다 */
    fun saveMorningConfig(p: SharedPreferences, cfg: MorningAlarmRule.Config) {
        val c = cfg.sanitized()
        p.edit()
            .putBoolean(KEY_MORNING_CAL, c.calOn)
            .putInt(KEY_MORNING_T8, c.earlyMin)
            .putInt(KEY_MORNING_T9, c.lateMin)
            .putInt(KEY_MORNING_TNONE, c.noneMin)
            .putInt(KEY_MORNING_ITV, c.intervalMin)
            .putInt(KEY_MORNING_DUR, c.durationMin)
            .putBoolean(KEY_MORNING_RND, c.randomCorner)
            .apply()
    }

    /** 배차·연차 자료를 다시 계산해야 하는가 — 15분이 지났거나, 아직 한 번도 못 했거나, 시계가 거꾸로 갔거나 */
    fun morningDue(p: SharedPreferences, nowMs: Long = System.currentTimeMillis()): Boolean {
        val at = p.getLong(KEY_MORNING_AT, 0L)
        if (at <= 0L || nowMs < at || (nowMs - at) >= MORNING_EVERY_MS) return true
        return false
    }

    /** v2.1.18 — 요일별 알람 목록(저장 전에는 빈 목록) */
    fun morningCustomList(p: SharedPreferences): List<MorningAlarmRule.CustomAlarm> =
        MorningAlarmRule.decodeCustomList(p.getString(KEY_MORNING_LIST, null))

    /** v2.1.18 — 웹 알람 탭의 요일별 알람 목록을 Prefs 에 담는다 */
    fun saveMorningCustomList(p: SharedPreferences, list: List<MorningAlarmRule.CustomAlarm>) {
        p.edit().putString(KEY_MORNING_LIST, MorningAlarmRule.encodeCustomList(list)).apply()
    }

    /** v111 — 웹이 넘긴 요일별 알람 '안 울리는 날'(공휴일 · 박대리 연차) 날짜 집합 */
    fun morningAlarmSkipDays(p: SharedPreferences): Set<String> {
        val out = LinkedHashSet<String>()
        val t = p.getString(KEY_MORNING_SKIP, null).orEmpty().trim()
        if (t.isEmpty()) return out
        for (part in t.split(';')) {
            val d = part.trim()
            if (Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(d)) out.add(d)
        }
        return out
    }

    /** v111 — 웹의 skipDays 목록을 Prefs 에 담는다 */
    fun saveMorningAlarmSkipDays(p: SharedPreferences, days: Collection<String>) {
        val arr = days.map { it.trim() }
            .filter { Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(it) }
            .distinct().sorted()
        p.edit().putString(KEY_MORNING_SKIP, arr.joinToString(";")).apply()
    }

    /** 날짜(YYYY-MM-DD) 목록 글자 "d=n;d=n" 읽기 */
    private fun parseDayInts(text: String?): Map<String, Int> {
        val out = HashMap<String, Int>()
        val t = (text ?: "").trim()
        if (t.isEmpty()) return out
        for (part in t.split(';')) {
            val line = part.trim()
            if (line.isEmpty()) continue
            val eq = line.indexOf('=')
            if (eq <= 0) continue
            val d = line.substring(0, eq).trim()
            if (!Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(d)) continue
            val n = line.substring(eq + 1).trim().toIntOrNull() ?: -1
            out[d] = n
        }
        return out
    }

    fun morningEarliest(p: SharedPreferences): Map<String, Int> =
        parseDayInts(p.getString(KEY_MORNING_EARLIEST, null))

    fun encodeMorningEarliest(map: Map<String, Int>): String {
        val keys = map.keys.filter { Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(it) }.sorted()
        val sb = StringBuilder()
        for (k in keys) {
            if (sb.isNotEmpty()) sb.append(';')
            sb.append(k).append('=').append(map[k] ?: -1)
        }
        return sb.toString()
    }

    /** 그 날 3329/박대리 연차인 날짜(YYYY-MM-DD) 집합 */
    fun morningLeave(p: SharedPreferences): Set<String> = morningLeaveLabels(p).keys

    fun morningLeaveLabels(p: SharedPreferences): Map<String, String> {
        val out = LinkedHashMap<String, String>()
        val t = p.getString(KEY_MORNING_LEAVE, null).orEmpty().trim()
        if (t.isEmpty()) return out
        for (part in t.split(';')) {
            val line = part.trim()
            if (line.isEmpty()) continue
            val eq = line.indexOf('=')
            val d = (if (eq >= 0) line.substring(0, eq) else line).trim()
            if (!Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(d)) continue
            val name = (if (eq >= 0) line.substring(eq + 1) else "").replace(";", " ").replace("=", " ").trim()
            out[d] = name.ifEmpty { "박대리 연차" }
        }
        return out
    }

    /** 새로 받은 날짜별 3329 첫 배차·연차를 지난번 것에 합쳐 담는다(같은 날짜는 새 값이 이긴다) */
    fun saveMorningData(p: SharedPreferences, earliest: Map<String, Int>, leave: Map<String, String>) {
        val en = HashMap(morningEarliest(p))
        for ((k, v) in earliest) if (Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(k)) en[k] = v
        val lv = HashMap(morningLeaveLabels(p))
        for ((k, v) in leave) if (Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(k)) lv[k] = v
        val sb = StringBuilder()
        for (k in lv.keys.sorted()) {
            if (sb.isNotEmpty()) sb.append(';')
            sb.append(k).append('=').append((lv[k] ?: "").replace(";", " ").replace("=", " ").trim())
        }
        p.edit()
            .putString(KEY_MORNING_EARLIEST, encodeMorningEarliest(en))
            .putString(KEY_MORNING_LEAVE, sb.toString())
            .apply()
    }

    /** 이번 계산 시도를 기록한다 — 실패해도 15분 안에 다시 두드리지 않는다 */
    fun markMorningTry(p: SharedPreferences, nowMs: Long = System.currentTimeMillis()) {
        p.edit().putLong(KEY_MORNING_AT, nowMs).apply()
    }

    /** 이 기기의 고유 ID — 처음 한 번 만들고 계속 쓴다(앱 서비스와 웹 화면이 같은 값을 본다) */
    fun deviceId(ctx: Context): String {
        val p = get(ctx)
        var v = p.getString(KEY_DEV_ID, null).orEmpty().trim()
        if (v.isEmpty()) {
            v = "a" + UUID.randomUUID().toString().replace("-", "").take(20)
            p.edit().putString(KEY_DEV_ID, v).apply()
        }
        return v
    }

    /** 기기 이름(모델명) — 못 읽으면 'Android' */
    fun deviceLabel(): String {
        return try { (Build.MODEL ?: "").trim().ifEmpty { "Android" } } catch (e: Exception) { "Android" }
    }

    /** 관리자 「폰별 알림 현황」 하트비트로 함께 보내는 값들 — noti(알림 허용 1/미허용 0)도 함께 보낸다(v42) */
    fun devParams(ctx: Context, appVersion: String): Map<String, String> = mapOf(
        "dev" to deviceId(ctx),
        "devk" to "apk",
        "appv" to appVersion,
        "devlbl" to deviceLabel(),
        "noti" to (if (notifGranted(ctx)) "1" else "0")
    )

    fun netState(p: SharedPreferences): NetWatchRule.State = NetWatchRule.State(
        fails = p.getInt(KEY_NET_FAILS, 0),
        down = p.getBoolean(KEY_NET_DOWN, false),
        notified = p.getBoolean(KEY_NET_NOTI, false),
        lastOkAt = p.getLong(KEY_LAST_OK_AT, 0L)
    )

    fun saveNetState(p: SharedPreferences, s: NetWatchRule.State) {
        p.edit()
            .putInt(KEY_NET_FAILS, s.fails)
            .putBoolean(KEY_NET_DOWN, s.down)
            .putBoolean(KEY_NET_NOTI, s.notified)
            .putLong(KEY_LAST_OK_AT, s.lastOkAt)
            .apply()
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

    /** 앱 알림 상태: granted / denied / default
     *  v2.1.14 — Android 12 이하(알림 런타임 권한이 없는 기기)도 NotificationManagerCompat 으로
     *  알림 꺼짐 여부를 같은 기준으로 본다(알림 허용 관문 NotifGateRule 이 이 값을 쓴다). */
    fun notifStatus(ctx: Context): String {
        val p = get(ctx)
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return if (p.getBoolean(KEY_PERM_DENIED, false)) "denied" else "default"
        }
        val enabled = try {
            NotificationManagerCompat.from(ctx).areNotificationsEnabled()
        } catch (e: Exception) {
            ctx.getSystemService(NotificationManager::class.java)?.areNotificationsEnabled() ?: true
        }
        if (!enabled) return "denied"
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return "granted"
        val ch = nm.getNotificationChannel(Notifier.CH_DISPATCH)
        if (ch != null && ch.importance == NotificationManager.IMPORTANCE_NONE) return "denied"
        return "granted"
    }

    fun notifGranted(ctx: Context): Boolean = notifStatus(ctx) == "granted"
}
