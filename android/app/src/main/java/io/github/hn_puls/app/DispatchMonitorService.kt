package io.github.hn_puls.app

import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import org.json.JSONArray
import org.json.JSONObject
import java.time.ZonedDateTime
import java.util.concurrent.Executors

/**
 * 앱을 완전히 스와이프로 닫아도 살아 있는 상시 감시 서비스.
 *  - 30초마다 Apps Script GET API를 읽는다 — 한국 시간 09:00~18:00 에는 tabs · read · notice,
 *    그 밖에는 복귀 출발(vret)만 읽는다(복귀 알림은 18시 이후에도 오므로 시간 제한 없음, v2.1.5).
 *  - 🚗 차량–직책 알림 규칙은 **서버에서 받는다**(v2.1.12 · ?action=push_rules) — 5분에 한 번,
 *    앱을 열 때(syncAuth)와 오늘 탭에 규칙에 없는 새 차량이 보일 때 바로. 받은 규칙은
 *    SharedPreferences 에 남고, 서버에 닿지 못하거나 빈 응답이면 지난번 규칙(없으면 앱 기본 표)으로
 *    계속 알린다. 그래서 차량을 새로 넣거나 번호를 바꿔도 앱을 다시 깔 필요가 없다.
 *  - 오늘 배차에 내 직책 차량의 새 줄이 생기면 정식 안드로이드 알림(헤드업·잠금화면·고유 ID)으로 알린다.
 *  - 🔔 당일 배차가 취소로 바뀌면(시간 칸 또는 목적지 칸에 '취소') 「[3329] 박찬영 취소」 / 「09:00 평동 → 복지관 배차가 취소되었습니다」
 *    알림을 울린다(v2.1.9 — 웹 sndCheck·Apps Script pushScan_ 과 같은 규칙, 09:00~18:00, 같은 취소 건 반복 알림 없음).
 *  - ⏰ 구간별 출발 미리 알림(v2.1.0): 배차 시각 몇 분 전(읍내 10 · 면 20 · 장거리 15 · 목포·영암 50 · 광주 90)
 *    에 한 번 더 헤드업 알림을 띄운다. 알림 시각에서 GRACE_MIN(15분)이 지난 건은 늦게 켜도 울리지 않는다.
 *  - 공지사항이 새로 등록·변경되면 직책과 무관하게 모든 계정에 알린다.
 *  - 최초 기동(또는 날짜가 바뀐 뒤 첫 읽기)은 기준선만 잡고 울리지 않는다.
 */
class DispatchMonitorService : Service() {

    companion object {
        const val ACTION_START = "io.github.hn_puls.app.action.START"
        const val ACTION_SYNC = "io.github.hn_puls.app.action.SYNC"
        const val ACTION_STOP = "io.github.hn_puls.app.action.STOP"
        const val POLL_MS = 30_000L
        const val UNAUTH_BACKOFF_MS = 300_000L
        @Volatile var isRunning = false

        fun start(ctx: Context) {
            val i = Intent(ctx, DispatchMonitorService::class.java).setAction(ACTION_START)
            try {
                if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i) else ctx.startService(i)
            } catch (e: Exception) { /* 백그라운드 시작 제한 — 다음에 앱을 열 때 다시 시작한다 */ }
        }

        fun sync(ctx: Context) {
            val p = Prefs.get(ctx)
            if (p.getString(Prefs.KEY_AUTH, "").isNullOrEmpty() || !Prefs.notifGranted(ctx)) {
                stop(ctx); return
            }
            val i = Intent(ctx, DispatchMonitorService::class.java).setAction(ACTION_SYNC)
            try {
                if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i) else ctx.startService(i)
            } catch (e: Exception) {}
        }

        fun stop(ctx: Context) {
            try {
                ctx.stopService(Intent(ctx, DispatchMonitorService::class.java))
            } catch (e: Exception) {}
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private val exec = Executors.newSingleThreadExecutor()
    @Volatile private var active = false

    private val tick: Runnable = object : Runnable {
        override fun run() {
            if (!active) return
            exec.execute {
                var delay = POLL_MS
                try {
                    delay = pollOnce()
                } catch (e: Exception) {
                    delay = POLL_MS
                }
                handler.post {
                    if (active) handler.postDelayed(this, delay)
                }
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Notifier.ensureChannels(this)
        VoiceAlert.warmUp(this)          // 30초 감시가 음성 알림(21~30)을 바로 읽을 수 있게
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action
        val p = Prefs.get(this)
        val auth = p.getString(Prefs.KEY_AUTH, "").orEmpty().trim()
        if (action == ACTION_STOP || auth.isEmpty() || !Prefs.notifGranted(this)) {
            active = false
            isRunning = false
            handler.removeCallbacks(tick)
            // startForegroundService 로 들어온 경우에도 5초 안에 startForeground 를 거쳐야 ANR 이 나지 않는다
            ensureForeground()
            stopForeground(true)
            stopSelf()
            return START_NOT_STICKY
        }
        ensureForeground()
        active = true
        isRunning = true
        handler.removeCallbacks(tick)
        handler.postDelayed(tick, if (action == ACTION_SYNC) 150L else 800L)
        return START_STICKY
    }

    private fun ensureForeground() {
        val n = Notifier.serviceNotification(this)
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(Notifier.SERVICE_NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
            } else {
                startForeground(Notifier.SERVICE_NOTIF_ID, n)
            }
        } catch (e: Exception) {
            // 알림 권한이 막혔을 때 등 — 서비스는 계속 돌 수 있으면 돌린다
        }
    }

    override fun onDestroy() {
        active = false
        isRunning = false
        handler.removeCallbacks(tick)
        try { exec.shutdownNow() } catch (e: Exception) {}
        super.onDestroy()
    }

    /** 한 번 읽고 다음에 기다릴 간격(ms)을 돌려준다 */
    private fun pollOnce(): Long {
        val p = Prefs.get(this)
        val auth = p.getString(Prefs.KEY_AUTH, "").orEmpty().trim()
        if (auth.isEmpty()) {
            handler.post { stopSelf() }
            return POLL_MS
        }
        val now = ZonedDateTime.now(Prefs.KST)
        val inWindow = Prefs.inAlertWindow(now)   // 09:00~18:00 — 배차·공지·미리 알림 창
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        val ver = p.getInt(Prefs.KEY_VER, 0).toString()
        val today = now.toLocalDate()
        var vehs = Prefs.allowedVehicles(p, role)
        var unauthorized = false

        /* 🚗 차량–직책 규칙 — 5분에 한 번(또는 앱을 열었을 때) 서버에서 새로 받는다.
           실패해도 지난번 규칙(없으면 앱 기본 표) 그대로 알린다. */
        if (Prefs.rulesDue(p)) {
            Prefs.markRulesTry(p)
            refreshRules(p, auth, ver)
        }

        if (inWindow) {
            // 1) 탭 목록(+vret) → 오늘 날짜 탭 → 그 탭 CSV 읽기
            val tabsText = ApiClient.get("tabs", mapOf("auth" to auth, "ver" to ver))
            if (ApiClient.isUnauthorized(tabsText)) unauthorized = true
            else if (tabsText != null) {
                processVretJson(p, tabsText, "vret", today.toString())
                val tabs = parseTabs(tabsText)
                if (vehs.isNotEmpty()) {
                    val tab = DispatchParser.findTodayTab(tabs, today)
                    if (tab != null) {
                        val csv = ApiClient.get("read", mapOf("auth" to auth, "ver" to ver, "tab" to tab))
                        if (ApiClient.isUnauthorized(csv)) unauthorized = true
                        else if (csv != null) {
                            val head = csv.trimStart()
                            if (head.isNotEmpty() && !head.startsWith("{") && !head.startsWith("<")) {
                                val grid = DispatchParser.parseCsv(csv)
                                if (DispatchParser.isDispatch(grid)) {
                                    /* 탭 머리글에 규칙에 없는 차량이 보이면 규칙이 낡았다 — 바로 새로 받는다
                                       (관리자가 차를 새로 넣은 날, 30초 안에 그 차 알림이 살아난다) */
                                    val head = DispatchParser.headerVehicles(grid)
                                    if (!VehRules.covers(Prefs.vehRules(p), head) && Prefs.rulesDue(p)) {
                                        Prefs.markRulesTry(p)
                                        if (refreshRules(p, auth, ver)) vehs = Prefs.allowedVehicles(p, role)
                                    }
                                    val items = DispatchParser.runsForVehicles(grid, vehs)
                                    processDispatch(p, today.toString(), items)
                                    processReminders(p, today.toString(), now.hour * 60 + now.minute, items)
                                }
                            }
                        }
                    }
                }
            }

            // 2) 긴급 공지 — 직책과 무관하게 모든 계정
            if (!unauthorized) {
                val noticeText = ApiClient.get("notice", mapOf("auth" to auth, "ver" to ver))
                if (ApiClient.isUnauthorized(noticeText)) unauthorized = true
                else if (noticeText != null) processNoticeJson(p, noticeText)
            }
        } else {
            // 09:00~18:00 밖 — 배차·공지는 쉬지만, 복귀 알림은 퇴근길 등 18시 이후에도 온다.
            // vret 만 가볍게 읽어 새 복귀 출발을 알린다(웹 정책과 같다 — 시간 제한 없음).
            val vretText = ApiClient.get("vret", mapOf("auth" to auth, "ver" to ver))
            if (ApiClient.isUnauthorized(vretText)) unauthorized = true
            else if (vretText != null) processVretJson(p, vretText, "returns", today.toString())
        }
        return if (unauthorized) UNAUTH_BACKOFF_MS else POLL_MS
    }

    /**
     * ↩ 차량 복귀 출발 (v2.1.5) — tabs 응답의 `vret` 또는 vret 응답의 `returns`.
     *  - 서비스 최초 기동·날짜가 바뀐 첫 읽기는 기준선만 잡고 울리지 않는다(배차 스냅샷과 같은 규칙).
     *  - 이전에 없던 차량이거나 time·at 이 바뀐 차량만 새 복귀로 본다.
     *  - 설정(복귀 알림)이 꺼져 있으면 알림을 내보내지 않지만 스냅샷은 갱신한다(켠 뒤 옛 복귀로 울리지 않게).
     *  - 내가 누른 복귀(by == 내 직책, 또는 방금 이 기기에서 누른 차량)는 이 기기에서 생략한다.
     */
    private fun processVretJson(p: SharedPreferences, text: String, key: String, today: String) {
        try {
            val j = JSONObject(text)
            if (!j.optBoolean("ok", false)) return
            val o = j.optJSONObject(key) ?: return
            val cur = ArrayList<VehicleReturn>()
            val ks = o.keys()
            while (ks.hasNext()) {
                val veh = ks.next()
                val e = o.optJSONObject(veh) ?: continue
                val date = e.optString("date", "")
                val time = e.optString("time", "")
                if (date != today || time.isEmpty()) continue
                cur.add(VehicleReturn(veh, date, time, e.optLong("at", 0L), e.optString("by", "")))
            }
            val savedDate = p.getString(Prefs.KEY_RET_SNAP_DATE, null)
            val saved = p.getString(Prefs.KEY_RET_SNAP, null)
            p.edit()
                .putString(Prefs.KEY_RET_SNAP_DATE, today)
                .putString(Prefs.KEY_RET_SNAP, ReturnAlertRule.encode(cur))
                .apply()
            if (savedDate == null || saved == null || savedDate != today) return   // 기준선만

            val fresh = ReturnAlertRule.fresh(cur, ReturnAlertRule.decode(saved), today)
            if (fresh.isEmpty()) return
            if (!p.getBoolean(Prefs.KEY_RET_ON, true)) return

            val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            val mineVeh = p.getString(Prefs.KEY_RET_MINE_VEH, "").orEmpty()
            val mineAt = p.getLong(Prefs.KEY_RET_MINE_AT, 0L)
            val nowMs = System.currentTimeMillis()
            val toAlert = fresh.filter { !ReturnAlertRule.isMine(it, role, mineVeh, mineAt, nowMs) }
            if (toAlert.isEmpty()) return

            for (e in toAlert) {
                Notifier.postReturn(applicationContext, ReturnAlertRule.title(e), ReturnAlertRule.body(e))
            }
            val sid = Prefs.retSoundId(this)
            val first = toAlert[0]
            SoundAlert.alert(
                applicationContext, sid,
                if (VoiceAlert.isVoice(sid)) VoiceText.returned(first.veh, first.time, sid) else ""
            )
        } catch (e: Exception) {}
    }

    /**
     * 🚗 차량–직책 알림 규칙을 서버에서 받아 SharedPreferences 에 넣는다 (v2.1.12)
     *  · `?action=push_rules` → {ok, rules:[{no, roles:[…]}, …], veh:[…], at}
     *  · 그 문이 아직 없는 서버(예전 배포)면 push_key 의 rules 를 본다 — 둘 다 같은 모양이다.
     *  · 성공: 받은 규칙을 담고 true. 실패·빈 응답: **담아 둔 규칙을 지우지 않는다** (기본 표로 계속 알림).
     *  · 무인증 응답이면 담지 않는다 — 로그아웃된 토큰의 응답으로 덮어쓰지 않게.
     */
    private fun refreshRules(p: SharedPreferences, auth: String, ver: String): Boolean {
        try {
            var rules = parseRules(ApiClient.get("push_rules", mapOf("auth" to auth, "ver" to ver)))
            if (rules.isEmpty()) {
                rules = parseRules(ApiClient.get("push_key", mapOf("auth" to auth, "ver" to ver)))
            }
            if (rules.isEmpty()) return false
            Prefs.saveVehRules(p, VehRules.encode(rules))
            return true
        } catch (e: Exception) { return false }
    }

    /** 서버 응답(JSON) → 규칙 목록. 4자리 번호가 아닌 줄·중복 번호는 버린다. */
    private fun parseRules(text: String?): List<VehRules.Rule> {
        val out = ArrayList<VehRules.Rule>()
        if (text == null) return out
        val t = text.trimStart()
        if (!t.startsWith("{")) return out                 /* HTML 오류 페이지 등은 규칙이 아니다 */
        try {
            val j = JSONObject(t)
            if (!j.optBoolean("ok", false)) return out
            val arr = j.optJSONArray("rules") ?: return out
            val seen = HashSet<String>()
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                val no = o.optString("no", "").replace(Regex("\\s+"), "")
                if (!Regex("^\\d{4}$").matches(no) || !seen.add(no)) continue
                val roles = ArrayList<String>()
                val ra = o.optJSONArray("roles")
                if (ra != null) {
                    for (k in 0 until ra.length()) {
                        val s = ra.optString(k, "").trim()
                        if (s.isNotEmpty() && !roles.contains(s)) roles.add(s)
                    }
                }
                val one = o.optString("role", "").trim()     /* 예전 모양 {no, role} 도 받는다 */
                if (one.isNotEmpty() && !roles.contains(one)) roles.add(one)
                out.add(VehRules.Rule(no, roles))
            }
        } catch (e: Exception) { return ArrayList() }
        return out
    }

    private fun parseTabs(text: String): List<String> {
        val out = ArrayList<String>()
        try {
            val j = JSONObject(text)
            if (!j.optBoolean("ok", false)) return out
            val a = j.optJSONArray("tabs") ?: return out
            for (i in 0 until a.length()) {
                val s = a.optString(i, "")
                if (s.isNotEmpty()) out.add(s)
            }
        } catch (e: Exception) {}
        return out
    }

    private fun processNoticeJson(p: SharedPreferences, text: String) {
        try {
            val j = JSONObject(text)
            if (!j.optBoolean("ok", false)) return
            val o = j.optJSONObject("notice") ?: return
            processNotice(p, o.optString("updatedAt", ""), o.optString("text", ""))
        } catch (e: Exception) {}
    }

    private fun processDispatch(p: SharedPreferences, date: String, items: List<RunItem>) {
        val distinct = items.distinctBy { it.key }
        val keys = distinct.map { it.key }.sorted()
        val arr = JSONArray()
        for (k in keys) arr.put(k)

        val savedDate = p.getString(Prefs.KEY_SNAP_DATE, null)
        val savedKeys = p.getString(Prefs.KEY_SNAP_KEYS, null)
        if (savedDate != date || savedKeys == null) {
            // 최초 기동 · 날짜가 바뀐 첫 읽기 — 기준선만 잡고 울리지 않는다 (+ 어제까지의 미리 알림 기록 정리)
            Prefs.clearOldReminders(p, date)
            p.edit().putString(Prefs.KEY_SNAP_DATE, date).putString(Prefs.KEY_SNAP_KEYS, arr.toString()).apply()
            return
        }
        val old = ArrayList<String>()
        try {
            val ja = JSONArray(savedKeys)
            for (i in 0 until ja.length()) old.add(ja.optString(i, ""))
        } catch (e: Exception) {}
        // 새 줄(추가)과 기존 배차의 새 취소만 고른다 — 이미 취소였거나 처음부터 취소인 줄은 울리지 않는다
        val fresh = DispatchDeltaRule.fresh(distinct, old)
        p.edit().putString(Prefs.KEY_SNAP_DATE, date).putString(Prefs.KEY_SNAP_KEYS, arr.toString()).apply()
        if (fresh.isEmpty()) return
        if (!Prefs.inAlertWindow()) return

        val added = fresh.filter { !it.cancel }
        val canceled = fresh.filter { it.cancel }
        for (item in added) {
            Notifier.postDispatch(applicationContext, item.line(), "오늘 배차에 추가되었습니다")
        }
        for (item in canceled) {
            Notifier.postCancel(applicationContext, CancelAlertRule.title(item), CancelAlertRule.body(item))
        }
        val sid = Prefs.soundId(this)
        SoundAlert.alert(
            applicationContext, sid,
            if (VoiceAlert.isVoice(sid)) {
                if (added.isNotEmpty()) VoiceText.newRuns(added, sid)
                else VoiceText.cancelled(canceled.first(), sid)
            } else ""
        )
    }

    /**
     * ⏰ 구간별 출발 미리 알림 (v2.1.0)
     *  - 배차 시각(depart) − 구간별 분(lead) = 알림 시각. 지금이 [알림 시각, 알림 시각+15분] 이고 배차 전이면 울린다.
     *  - 같은 건은 하루에 한 번만(reminded_<날짜>_<배차키>), 이미 배차 시각이 지난 건은 울리지 않는다.
     *  - 폰을 늦게 켜 알림 시각에서 15분 넘게 지난 건은 건너뛴다(옛 알림이 몰아서 울리지 않게).
     *  - 건별 고유 notificationId 라서 알림창에 배차마다 따로 남는다.
     */
    private fun processReminders(p: SharedPreferences, date: String, nowMin: Int, items: List<RunItem>) {
        var fired = false
        var first: RunItem? = null
        var firstLead = 0
        for (item in items.distinctBy { it.key }) {
            if (item.cancel) continue                 // 취소 건은 출발 미리 알림에서 뺀다
            val depart = ReminderRule.timeMinutes(item.time) ?: continue
            val lead = ReminderRule.minutesBefore(item.route, item.memo)
            val alertAt = depart - lead
            if (alertAt < 0) continue
            val until = minOf(alertAt + ReminderRule.GRACE_MIN, depart)
            if (nowMin < alertAt || nowMin > until) continue
            val key = Prefs.reminderKey(date, item.key)
            if (p.getBoolean(key, false)) continue
            p.edit().putBoolean(key, true).apply()
            Notifier.postReminder(
                applicationContext,
                ReminderRule.title(item.veh, item.time, item.name, lead),
                ReminderRule.body(item.route)
            )
            if (!fired) { first = item; firstLead = lead }
            fired = true
        }
        if (fired) {
            val sid = Prefs.soundId(this)
            val item = first ?: return
            SoundAlert.alert(
                applicationContext, sid,
                if (VoiceAlert.isVoice(sid)) VoiceText.reminder(item, firstLead, sid) else ""
            )
        }
    }

    private fun processNotice(p: SharedPreferences, updatedAt: String, text: String) {
        val norm = text.replace(Regex("\\s+"), " ").trim()
        val sig = updatedAt + "|" + norm.take(300)
        val old = p.getString(Prefs.KEY_NOTICE_SIG, null)
        if (old == null) {                      // 최초 기동 — 지금 공지를 기준선으로
            p.edit().putString(Prefs.KEY_NOTICE_SIG, sig).apply()
            return
        }
        if (sig == old) return
        p.edit().putString(Prefs.KEY_NOTICE_SIG, sig).apply()
        if (norm.isEmpty()) return
        if (!Prefs.inAlertWindow()) return
        Notifier.postNotice(applicationContext, norm)
        val sid = Prefs.soundId(this)
        SoundAlert.alert(
            applicationContext, sid,
            if (VoiceAlert.isVoice(sid)) VoiceText.notice(norm, sid) else ""
        )
    }
}
