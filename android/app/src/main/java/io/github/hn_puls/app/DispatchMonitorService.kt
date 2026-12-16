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
 *  - 한국 시간 09:00~18:00 에만 30초마다 Apps Script GET API(tabs · read · notice)를 읽는다.
 *  - 오늘 배차에 내 직책 차량의 새 줄이 생기면 정식 안드로이드 알림(헤드업·잠금화면·고유 ID)으로 알린다.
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
        if (!Prefs.inAlertWindow(now)) return POLL_MS   // 09:00~18:00 밖 — 네트워크 요청도 하지 않는다

        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        val ver = p.getInt(Prefs.KEY_VER, 0).toString()
        val today = now.toLocalDate()
        val vehs = Prefs.allowedVehicles(role)
        var unauthorized = false

        // 1) 탭 목록 → 오늘 날짜 탭 → 그 탭 CSV 읽기
        val tabsText = ApiClient.get("tabs", mapOf("auth" to auth, "ver" to ver))
        if (ApiClient.isUnauthorized(tabsText)) unauthorized = true
        else if (tabsText != null) {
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
        return if (unauthorized) UNAUTH_BACKOFF_MS else POLL_MS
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
        val old = HashSet<String>()
        try {
            val ja = JSONArray(savedKeys)
            for (i in 0 until ja.length()) old.add(ja.optString(i, ""))
        } catch (e: Exception) {}
        val fresh = distinct.filter { it.key !in old }
        p.edit().putString(Prefs.KEY_SNAP_DATE, date).putString(Prefs.KEY_SNAP_KEYS, arr.toString()).apply()
        if (fresh.isEmpty()) return
        if (!Prefs.inAlertWindow()) return

        for (item in fresh) {
            Notifier.postDispatch(applicationContext, item.line(), "오늘 배차에 추가되었습니다")
        }
        val sid = Prefs.soundId(this)
        SoundAlert.alert(
            applicationContext, sid,
            if (VoiceAlert.isVoice(sid)) VoiceText.newRuns(fresh, sid) else ""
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
