package io.github.hn_puls.app

import android.app.NotificationManager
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
import java.time.LocalDate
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
        const val SLEEP_CHECK_MAX_MS = 15 * 60 * 1000L   // 절전 중에는 로컬 시계만 최대 15분마다 다시 본다(서버 조회 없음)
        @Volatile var isRunning = false
        /** 앱 화면이 보고 있는 중인가 — true 면 절전 시간이라도 서버 조회를 멈추지 않는다(v2.1.13) */
        @Volatile var appForeground = false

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
    @Volatile private var sleepShown: Boolean? = null      /* 지금 알림 문구가 '절전 중'인지 */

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
        val n = Notifier.serviceNotification(this, sleepShown == true)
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

    /** 상시 알림 문구를 '절전 중'/'대기 중'으로 바꾼다(바뀔 때만) */
    private fun updateSleepUi(sleeping: Boolean) {
        if (sleepShown == sleeping) return
        sleepShown = sleeping
        try {
            val nm = getSystemService(NotificationManager::class.java)
            nm?.notify(Notifier.SERVICE_NOTIF_ID, Notifier.serviceNotification(this, sleeping))
        } catch (e: Exception) {}
    }

    /**
     * 한 번 읽고 다음에 기다릴 간격(ms)을 돌려준다.
     *  v2.1.13 —
     *   · 💤 절전: 백그라운드(appForeground=false)이고 주말·공휴일·평일 09:00~18:00 밖이면
     *     서버를 조회하지 않고 알림도 울리지 않는다. 다음 깨어날 시각(최대 15분 뒤)에 로컬 시계만 다시 본다.
     *   · 포그라운드(앱 화면을 보고 있음)면 절전 시간과 무관하게 즉시 깨어 정상 조회한다.
     *   · 🚗 차량–직책 규칙과 공휴일 목록(holidays)은 5분에 한 번(?action=push_rules) 서버에서 받아 담아 둔다.
     *   · 📡 연속 2번 실패하면 「서버 연결 끊김」 알림(마지막 수신 시각), 다시 되면 알림을 지운다.
     *   · 📱 모든 요청에 기기 ID·앱 버전(dev·devk·appv·devlbl)을 실어 관리자 「폰별 알림 현황」에 남는다.
     */
    private fun pollOnce(): Long {
        val p = Prefs.get(this)
        val auth = p.getString(Prefs.KEY_AUTH, "").orEmpty().trim()
        if (auth.isEmpty()) {
            handler.post { stopSelf() }
            return POLL_MS
        }
        val now = ZonedDateTime.now(Prefs.KST)
        val hols = Prefs.holidays(p)
        val fg = appForeground
        if (SleepPolicy.isSleeping(now, hols, fg)) {
            /* 💤 완전 절전 — 서버 조회·알림 없음(다음 깨어날 시각에 다시 본다).
               v2.1.15 예외: 대리 기기는 매일 08:00~08:10 KST 에 미국장 아침 알림(증시 하락)을
               받도록 그 창에서만 ?action=notice 를 1회 확인한다. */
            val sleepRole = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            if (MorningAlarmRule.usNoticeAllowed(now, sleepRole)) {
                try {
                    val verS = p.getInt(Prefs.KEY_VER, 0).toString()
                    val devS = Prefs.devParams(this, BuildConfig.VERSION_NAME)
                    val nt = ApiClient.get("notice", mapOf("auth" to auth, "ver" to verS) + devS)
                    if (nt != null && !ApiClient.isUnauthorized(nt)) processNoticeJson(p, nt)
                } catch (e: Exception) {}
            }
            updateSleepUi(true)
            val base = SleepPolicy.sleepCheckDelayMs(now, hols, SLEEP_CHECK_MAX_MS)
            val ms = MorningAlarmRule.usSleepDelayMs(now, sleepRole, base)
            return if (ms < 30_000L) 30_000L else ms
        }
        updateSleepUi(false)
        /* 일하는 시간(평일·공휴일 아님·09:00~18:00)에만 배차·공지·미리 알림을 본다.
           포그라운드라 깨어 있지만 시간 밖이면 복귀(vret)만 가볍게 본다. */
        val workWindow = SleepPolicy.inWorkWindow(now) && !SleepPolicy.isRestDay(now.toLocalDate(), hols)
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        val ver = p.getInt(Prefs.KEY_VER, 0).toString()
        val today = now.toLocalDate()
        val dev = Prefs.devParams(this, BuildConfig.VERSION_NAME)
        var vehs = Prefs.allowedVehicles(p, role)
        var unauthorized = false
        var anyOk = false
        var anyFail = false

        /* 🚗 차량–직책 규칙·공휴일 — 5분에 한 번(또는 앱을 열었을 때) 서버에서 새로 받는다.
           실패해도 지난번 규칙(없으면 앱 기본 표)과 내장 공휴일 그대로 알린다. */
        if (Prefs.rulesDue(p)) {
            Prefs.markRulesTry(p)
            when (refreshRules(p, auth, ver, dev)) {
                0 -> { anyOk = true; vehs = Prefs.allowedVehicles(p, role) }
                1 -> anyFail = true
                else -> {}
            }
        }

        if (workWindow) {
            // 1) 탭 목록(+vret) → 오늘 날짜 탭 → 그 탭 CSV 읽기
            val tabsText = ApiClient.get("tabs", mapOf("auth" to auth, "ver" to ver) + dev)
            if (tabsText == null) anyFail = true else anyOk = true
            if (ApiClient.isUnauthorized(tabsText)) unauthorized = true
            else if (tabsText != null) {
                processVretJson(p, tabsText, "vret", today.toString())
                val tabs = parseTabs(tabsText)
                /* v2.1.15 — tabs/read 조회 때마다(15분 한도) 내일/오늘 새벽 배차·연차로 3329 기상 알람을 재예약 */
                try { maybeRefreshMorningAlarm(p, auth, ver, dev, tabs, now) } catch (eMA: Exception) {}
                if (vehs.isNotEmpty()) {
                    val tab = DispatchParser.findTodayTab(tabs, today)
                    if (tab != null) {
                        val csv = ApiClient.get("read", mapOf("auth" to auth, "ver" to ver, "tab" to tab) + dev)
                        if (csv == null) anyFail = true else anyOk = true
                        if (ApiClient.isUnauthorized(csv)) unauthorized = true
                        else if (csv != null) {
                            val head = csv.trimStart()
                            if (head.isNotEmpty() && !head.startsWith("{") && !head.startsWith("<")) {
                                val grid = DispatchParser.parseCsv(csv)
                                if (DispatchParser.isDispatch(grid)) {
                                    /* 탭 머리글에 규칙에 없는 차량이 보이면 규칙이 낡았다 — 바로 새로 받는다
                                       (관리자가 차를 새로 넣은 날, 30초 안에 그 차 알림이 살아난다) */
                                    val headV = DispatchParser.headerVehicles(grid)
                                    if (!VehRules.covers(Prefs.vehRules(p), headV) && Prefs.rulesDue(p)) {
                                        Prefs.markRulesTry(p)
                                        if (refreshRules(p, auth, ver, dev) == 0) vehs = Prefs.allowedVehicles(p, role)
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
                val noticeText = ApiClient.get("notice", mapOf("auth" to auth, "ver" to ver) + dev)
                if (noticeText == null) anyFail = true else anyOk = true
                if (ApiClient.isUnauthorized(noticeText)) unauthorized = true
                else if (noticeText != null) processNoticeJson(p, noticeText)
            }
        } else {
            // 포그라운드이지만 업무시간 밖 — 복귀 출발(vret)만 가볍게 읽는다(배차·공지는 다음 업무시간/포그라운드에서)
            val vretText = ApiClient.get("vret", mapOf("auth" to auth, "ver" to ver) + dev)
            if (vretText == null) anyFail = true else anyOk = true
            if (ApiClient.isUnauthorized(vretText)) unauthorized = true
            else if (vretText != null) processVretJson(p, vretText, "returns", today.toString())
        }

        /* 📡 연결 상태 — 연속 실패면 한 번만 경고 알림(마지막 수신 시각), 다시 되면 자동 해제 */
        val prevNet = Prefs.netState(p)
        val nowMs = System.currentTimeMillis()
        if (anyOk) {
            val (ns, act) = NetWatchRule.step(prevNet, true, nowMs)
            Prefs.saveNetState(p, ns)
            if (act == NetWatchRule.Action.ALERT_UP) Notifier.cancelNet(this)
        } else if (anyFail) {
            val (ns, act) = NetWatchRule.step(prevNet, false, nowMs)
            Prefs.saveNetState(p, ns)
            if (act == NetWatchRule.Action.ALERT_DOWN) {
                Notifier.postNetDown(this, NetWatchRule.lastOkText(prevNet.lastOkAt, nowMs))
            }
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
     * 🚗 차량–직책 알림 규칙과 공휴일 목록을 서버에서 받아 SharedPreferences 에 넣는다 (v2.1.12 → v2.1.13)
     *  · `?action=push_rules` → {ok, rules:[{no, roles:[…]}, …], veh:[…], at, holidays:{'YYYY-MM-DD':'이름'}}
     *  · 그 문이 아직 없는 서버(예전 배포)면 push_key 의 rules 를 본다 — 둘 다 같은 모양이다.
     *  · holidays(공휴일 탭 기준)는 SleepPolicy 가 주말·공휴일 절전을 판단하는 데 쓴다(빈 응답이면 안 지운다).
     *  · 돌려주는 값: 0 성공 · 1 네트워크 실패(응답 없음) · 2 응답은 왔지만 규칙 없음(무인증·빈 응답)
     */
    private fun refreshRules(p: SharedPreferences, auth: String, ver: String, dev: Map<String, String>): Int {
        try {
            var netOk = false
            var netFail = false
            val q = mapOf("auth" to auth, "ver" to ver) + dev
            val t1 = ApiClient.get("push_rules", q)
            if (t1 == null) netFail = true else netOk = true
            if (t1 != null && !ApiClient.isUnauthorized(t1)) {
                Prefs.saveHolidays(p, SleepPolicy.parseHolidaysJson(t1))
            }
            var rules = parseRules(t1)
            if (rules.isEmpty()) {
                val t2 = ApiClient.get("push_key", q)
                if (t2 == null) netFail = true else netOk = true
                if (t2 != null) Prefs.saveHolidays(p, SleepPolicy.parseHolidaysJson(t2))
                rules = parseRules(t2)
            }
            if (rules.isEmpty()) return if (netOk) 2 else 1
            Prefs.saveVehRules(p, VehRules.encode(rules))
            return 0
        } catch (e: Exception) { return 1 }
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
        if (!Prefs.alertsAllowed(ZonedDateTime.now(Prefs.KST), Prefs.holidays(p))) return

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
        if (!Prefs.alertsAllowed(ZonedDateTime.now(Prefs.KST), Prefs.holidays(p))) return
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

    /**
     * ⏰ 3329 박대리 기상 알람 재예약 (v2.1.15 → v2.1.17 알람 탭 설정·예약현황 연동)
     *  · 대상은 `대리` 직책이고 알람이 켜진 기기뿐이다.
     *  · 오늘부터 14일 안에서 처음 켜지는 날을 찾는다 — 주말·공휴일은 건너뛰고,
     *    그 달 달력 탭으로 박대리 연차를, 그 날짜 탭으로 3329 첫 배차 시각을,
     *    예약현황(?action=reserve)으로 3329/미정 예약 시각을 읽어
     *    웹·MorningAlarmRule 과 같은 규칙(08시대 → 06:20 · 09시대 이후 → 07:20 · 배차 없음 → 07:20)으로 정한다.
     *  · 사용자가 알람 탭에서 바꾼 설정(Prefs.morningConfig)을 그대로 쓴다.
     *  · 15분에 한 번만 계산한다(Prefs.morningDue). 실패해도 15분 뒤 다시 시도한다.
     */
    private fun maybeRefreshMorningAlarm(
        p: SharedPreferences, auth: String, ver: String, dev: Map<String, String>,
        tabs: List<String>, now: ZonedDateTime
    ) {
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) {
            MorningAlarmManager.cancel(this); return
        }
        val nowMs = now.toInstant().toEpochMilli()
        if (!Prefs.morningDue(p, nowMs)) return
        Prefs.markMorningTry(p, nowMs)
        val cfg = Prefs.morningConfig(p)
        val hols = Prefs.holidays(p)
        val earliest = LinkedHashMap<String, Int>()
        val leave = LinkedHashMap<String, String>()
        val calCache = HashMap<String, Map<Int, List<String>>>()
        /* 예약현황(예약사항) — 아직 일일 배차 탭이 없거나 예약만 잡힌 날짜도 08/09시대를 판정한다 */
        val reserves = reserveEarliestMap(auth, ver, dev, now.toLocalDate(), 14)
        var target: MorningAlarmRule.Plan? = null
        var d = now.toLocalDate()
        for (i in 0 until 14) {
            val iso = d.toString()
            val dow = d.dayOfWeek.value
            val hol = hols[iso]
            /* 달력 연동이 켜져 있을 때만 주말·공휴일 날을 건너뛴다 */
            if (cfg.calOn && (dow == 6 || dow == 7 || !hol.isNullOrEmpty())) { d = d.plusDays(1); continue }
            val lv = leaveForDay(p, auth, ver, dev, tabs, d, calCache)
            val tab = findDateTab(tabs, d)
            val e = if (tab != null) earliest3329(auth, ver, dev, tab) else -1
            val r = reserves[iso] ?: -1
            val combined = when {
                e >= 0 && r >= 0 -> minOf(e, r)
                e >= 0 -> e
                else -> r
            }
            earliest[iso] = combined
            if (lv.isNotEmpty()) leave[iso] = lv
            val pl = MorningAlarmRule.evaluate(d, hol, lv.isNotEmpty(), e, cfg, r)
            if (pl.on && pl.atTime(now.zone).isAfter(now)) { target = pl; break }
            d = d.plusDays(1)
        }
        Prefs.saveMorningData(p, earliest, leave)
        if (target != null) MorningAlarmManager.schedule(this, target)
        else if (!MorningAlarmManager.hasActiveSlotsToday(this, now)) MorningAlarmManager.cancelAuto(this)
        /* v2.1.18 — 요일별 알람(복수 · 개별 ON/OFF)도 함께 다시 잡는다 */
        MorningAlarmManager.scheduleCustom(this, now)
    }

    /**
     * 예약현황(?action=reserve)을 읽어 날짜별 3329/미정 첫 예약 시각(분)을 만든다 — v2.1.17
     *  · 상태가 '전체해제'/'취소'인 줄과 다른 차량(5988·3439 등)에 배정된 줄은 뺀다.
     *  · 실패하면 빈 표 — 일일 배차 탭만으로 평소대로 계산한다.
     */
    private fun reserveEarliestMap(
        auth: String, ver: String, dev: Map<String, String>, from: LocalDate, days: Int
    ): Map<String, Int> {
        val out = HashMap<String, Int>()
        try {
            val json = ApiClient.get("reserve", mapOf("auth" to auth, "ver" to ver) + dev) ?: return out
            if (ApiClient.isUnauthorized(json)) return out
            val t = json.trimStart()
            if (!t.startsWith("{")) return out
            val o = JSONObject(t)
            if (!o.optBoolean("ok", false)) return out
            val rows = o.optJSONArray("rows") ?: return out
            val start = from.toString()
            val end = from.plusDays(days.toLong()).toString()
            for (i in 0 until rows.length()) {
                val r = rows.optJSONObject(i) ?: continue
                val date = r.optString("date", "").trim()
                if (date.isEmpty() || date < start || date > end) continue
                val status = r.optString("status", "")
                if (status.contains("취소")) continue
                val veh = r.optString("veh", "").trim()
                if (veh.isNotEmpty() && veh != "미정" && veh != MorningAlarmRule.VEH) continue
                val tm = ReminderRule.timeMinutes(r.optString("time", "")) ?: continue
                val cur = out[date]
                if (cur == null || tm < cur) out[date] = tm
            }
        } catch (e: Exception) {}
        return out
    }

    /** 탭 이름에서 그 날짜(월·일)의 배차 탭 찾기 — '12/21' · '12-21' · '12.21' · '12월 21일' */
    private fun findDateTab(tabs: List<String>, date: LocalDate): String? {
        val re = Regex("(\\d{1,2})\\s*[-/.월]\\s*(\\d{1,2})\\s*일?")
        for (raw in tabs) {
            val nm = raw.trim()
            if (nm.isEmpty() || nm.contains("사본") || nm.contains("달력")) continue
            for (m in re.findAll(nm)) {
                val mo = m.groupValues[1].toIntOrNull() ?: continue
                val dd = m.groupValues[2].toIntOrNull() ?: continue
                if (mo == date.monthValue && dd == date.dayOfMonth) return nm
            }
        }
        return null
    }

    /** 그 날짜 탭 CSV → 3329 의 가장 이른 취소 아닌 출발 시각(분), 없으면 -1 */
    private fun earliest3329(auth: String, ver: String, dev: Map<String, String>, tab: String): Int {
        try {
            val csv = ApiClient.get("read", mapOf("auth" to auth, "ver" to ver, "tab" to tab) + dev)
            if (csv == null || ApiClient.isUnauthorized(csv)) return -1
            val head = csv.trimStart()
            if (head.isEmpty() || head.startsWith("{") || head.startsWith("<")) return -1
            val grid = DispatchParser.parseCsv(csv)
            if (!DispatchParser.isDispatch(grid)) return -1
            val items = DispatchParser.runsForVehicles(grid, listOf(MorningAlarmRule.VEH))
            var best = -1
            for (it in items) {
                if (it.cancel) continue
                val m = ReminderRule.timeMinutes(it.time) ?: continue
                if (m >= 0 && (best < 0 || m < best)) best = m
            }
            return best
        } catch (e: Exception) { return -1 }
    }

    /** 그 날 박대리/3329 연차 라벨 — 그 달 달력 탭을 읽어 판단(월별 한 번만 읽는다) */
    private fun leaveForDay(
        p: SharedPreferences, auth: String, ver: String, dev: Map<String, String>,
        tabs: List<String>, d: LocalDate, cache: HashMap<String, Map<Int, List<String>>>
    ): String {
        val mkey = d.year.toString() + "-" + d.monthValue
        var days = cache[mkey]
        if (days == null) {
            days = loadCalendarMonth(auth, ver, dev, tabs, d.year, d.monthValue)
            cache[mkey] = days
        }
        if (days.isEmpty()) {
            return if (Prefs.morningLeave(p).contains(d.toString())) "박대리 연차" else ""
        }
        return SheetCalendar.leaveOn(days, d.dayOfMonth, listOf(MorningAlarmRule.DRIVER, MorningAlarmRule.VEH))
    }

    private fun loadCalendarMonth(
        auth: String, ver: String, dev: Map<String, String>, tabs: List<String>, year: Int, month: Int
    ): Map<Int, List<String>> {
        try {
            val nm = SheetCalendar.findTab(tabs, year, month) ?: return emptyMap()
            val csv = ApiClient.get("read", mapOf("auth" to auth, "ver" to ver, "tab" to nm) + dev) ?: return emptyMap()
            if (ApiClient.isUnauthorized(csv)) return emptyMap()
            val head = csv.trimStart()
            if (head.isEmpty() || head.startsWith("{") || head.startsWith("<")) return emptyMap()
            val grid = DispatchParser.parseCsv(csv)
            val ym = SheetCalendar.titleYM(grid)
            if (ym.first != null && ym.second != null && (ym.first != year || ym.second != month)) return emptyMap()
            return SheetCalendar.parseDays(grid)
        } catch (e: Exception) { return emptyMap() }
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
        val now = ZonedDateTime.now(Prefs.KST)
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        /* v2.1.15 — 절전 시간(08:00~08:10)이라도 대리 기기의 증시 하락 알림은 그대로 울린다 */
        val usMarket = NoticeRule.isMarket(norm) && MorningAlarmRule.usNoticeAllowed(now, role)
        if (!Prefs.alertsAllowed(now, Prefs.holidays(p)) && !usMarket) return
        Notifier.postNotice(applicationContext, norm)
        val sid = Prefs.soundId(this)
        SoundAlert.alert(
            applicationContext, sid,
            if (VoiceAlert.isVoice(sid)) VoiceText.notice(norm, sid) else ""
        )
    }
}
