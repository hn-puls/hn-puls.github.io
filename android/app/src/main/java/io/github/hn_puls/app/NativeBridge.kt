package io.github.hn_puls.app

import android.content.pm.PackageManager
import android.os.Build
import android.webkit.JavascriptInterface
import android.webkit.WebView
import org.json.JSONArray
import org.json.JSONObject

/** 웹앱(app.js)이 부르는 네이티브 다리 — window.HnNative */
class NativeBridge(private val act: MainActivity, @Suppress("unused") private val webView: WebView) {

    /** 웹 화면에 바텀시트·팝업·잠금 화면이 열려 있는지 — v2.1.8 당겨서 새로고침 차단 판단에 쓴다.
     *  (JavascriptInterface 는 별도 스레드에서 불리므로 volatile) */
    @Volatile
    var overlayOpen: Boolean = false

    /** 웹 감시 스크립트(SwipeRefreshRule.GUARD_JS)가 열림 상태가 바뀔 때만 부른다 */
    @JavascriptInterface
    fun setRefreshBlocked(blocked: Boolean) {
        overlayOpen = blocked
    }

    @JavascriptInterface
    fun isNativeApp(): Boolean = true

    @JavascriptInterface
    fun appVersion(): String {
        /* 설정 메뉴 맨 아래 「버전 정보」에 「앱 v2.1.14」처럼 보인다(v2.1.14).
           devParams_(appv=)·알림음 기능 판정도 이 값을 쓰므로 'v' 없이 숫자만 돌려준다. */
        try {
            val b = BuildConfig.VERSION_NAME.trim()
            if (b.isNotEmpty()) return b
        } catch (e: Exception) {}
        /* 빌드 정보가 비어 있을 때를 대비해 설치된 APK 의 versionName 으로 한 번 더 본다 */
        return try {
            val pm = act.packageManager
            val v = if (Build.VERSION.SDK_INT >= 33) {
                pm.getPackageInfo(act.packageName, PackageManager.PackageInfoFlags.of(0)).versionName
            } else {
                @Suppress("DEPRECATION")
                pm.getPackageInfo(act.packageName, 0).versionName
            }
            (v ?: "").trim()
        } catch (e: Exception) { "" }
    }

    /** 이 폰의 기기 ID — 웹 화면의 기기 하트비트(dev=)와 백그라운드 서비스가 같은 값을 쓴다 (v2.1.13) */
    @JavascriptInterface
    fun deviceId(): String = Prefs.deviceId(act)

    @JavascriptInterface
    fun deviceLabel(): String = Prefs.deviceLabel()

    /** 웹앱이 로그인·알림음 변경·로그아웃 때마다 부른다. 토큰이 비면 상시 서비스를 멈춘다. */
    @JavascriptInterface
    fun syncAuth(auth: String?, role: String?, soundId: String?, ver: String?) {
        try {
            val a = (auth ?: "").trim().lowercase()
            val r = (role ?: "").trim()
            /* v2.1.15 — 0 은 '폰 기본 알림음' */
            val s = soundId?.trim()?.toIntOrNull()?.let { if (it == 0) 0 else it.coerceIn(1, 30) } ?: 1
            val v = ver?.toIntOrNull() ?: 0
            val p = Prefs.get(act)
            val oldAuth = p.getString(Prefs.KEY_AUTH, "").orEmpty()
            val oldRole = p.getString(Prefs.KEY_ROLE, "").orEmpty()
            val e = p.edit()
                .putString(Prefs.KEY_AUTH, a)
                .putString(Prefs.KEY_ROLE, r)
                .putInt(Prefs.KEY_SOUND, s)
                .putInt(Prefs.KEY_VER, v)
            if (a != oldAuth || r != oldRole) {
                // 계정·직책이 바뀌면 새 기준선을 잡는다(로그인 직후 이미 있던 배차·복귀로 울리지 않게)
                e.remove(Prefs.KEY_SNAP_KEYS).remove(Prefs.KEY_SNAP_DATE).remove(Prefs.KEY_NOTICE_SIG)
                e.remove(Prefs.KEY_RET_SNAP).remove(Prefs.KEY_RET_SNAP_DATE)
            }
            e.apply()
            /* 🚗 앱을 열 때(화면 복귀·로그인)마다 차량–직책 규칙을 새로 받게 한다 (v2.1.12).
               담아 둔 규칙은 그대로 두고 다음 감시에서 서버 것과 맞춘다 — 관리자가 차를
               새로 넣었거나 번호를 바꿨으면 앱을 다시 깔지 않아도 열자마자 반영된다. */
            if (a.isNotEmpty()) Prefs.markRulesDue(p)
            /* v2.1.14 — 로그인·로그아웃·직책 변경 직후 알림 허용 관문을 다시 본다.
               관리자에서 직원으로 바뀌었는데 알림이 꺼져 있으면 바로 「알림 허용하겠습니다」 화면으로 막는다. */
            act.runOnUiThread {
                act.refreshNotifGate()
                act.ensureServiceState(true)
            }
        } catch (e: Exception) {}
    }

    /** ↩ 복귀 알림 설정 동기화 (v2.1.5) — 웹 ds.ret.noti.on.v1 / ds.ret.noti.snd.v1
     *  on: '1'/'0' · snd: 1~30. 앱이 꺼진 백그라운드 서비스가 이 값을 읽어 복귀 출발을 알린다. */
    @JavascriptInterface
    fun syncReturn(on: String?, snd: String?) {
        try {
            val v = (on ?: "").trim().lowercase()
            val isOn = !(v == "0" || v == "false" || v == "off")
            val s = snd?.toIntOrNull()?.coerceIn(1, 30) ?: 1
            Prefs.get(act).edit()
                .putBoolean(Prefs.KEY_RET_ON, isOn)
                .putInt(Prefs.KEY_RET_SND, s)
                .apply()
        } catch (e: Exception) {}
    }

    /** ⏰ 3329 박대리 기상 알람 설정 동기화 (v2.1.15 → v2.1.19) — 웹 ds.morning.on.v1 과 같은 값.
     *  on: '1'/'0' — 기상 알람 켜짐/꺼짐. v2.1.19 (v112) 부터 nextDate·nextTime·reason 은 쓰지 않는다(배차 연동 알람 없음).
     *  대리 직책이 아니거나 꺼져 있으면 예약을 즉시 취소하고, 켜짐이면 옛 배차 연동 슬롯만 취소하고 요일별 알람만 다시 잡는다. */
    @JavascriptInterface
    fun syncMorningAlarm(on: String?, nextDate: String?, nextTime: String?, reason: String?) {
        try {
            val v = (on ?: "").trim().lowercase()
            val isOn = !(v == "0" || v == "false" || v == "off" || v.isEmpty())
            Prefs.get(act).edit().putBoolean(Prefs.KEY_MORNING_ON, isOn).apply()
            val ctx = act.applicationContext
            val date = (nextDate ?: "").trim()
            val time = (nextTime ?: "").trim()
            val rs = (reason ?: "").trim()
            act.runOnUiThread { MorningAlarmManager.applyWebPlan(ctx, isOn, date, time, rs) }
        } catch (e: Exception) {}
    }

    /** ⏰ v2.1.18 — 요일별 알람 목록 동기화: json = [{"id":"a12","min":390,"days":[1,3,5],"on":true}, …].
     *  대리 직책이고 기상 알람이 켜져 있으면 알람마다 AlarmManager 에 따로 예약한다. */
    @JavascriptInterface
    fun syncCustomAlarms(json: String?) {
        try {
            val arr = JSONArray((json ?: "").trim().ifEmpty { "[]" })
            val list = ArrayList<MorningAlarmRule.CustomAlarm>()
            for (i in 0 until arr.length()) {
                if (list.size >= MorningAlarmRule.MAX_CUSTOM_ALARMS) break
                val o = arr.optJSONObject(i) ?: continue
                val id = o.optString("id", "").trim().ifEmpty { "c" + (i + 1) }
                val min = o.optInt("min", -1)
                if (min !in 0..1439) continue
                val days = ArrayList<Int>()
                val da = o.optJSONArray("days")
                if (da != null) for (j in 0 until da.length()) {
                    val d = da.optInt(j, 0)
                    if (d in 1..7 && !days.contains(d)) days.add(d)
                }
                list.add(MorningAlarmRule.CustomAlarm(id, min, days.sorted(), o.optBoolean("on", true)).clean())
            }
            Prefs.saveMorningCustomList(Prefs.get(act), list)
            val ctx = act.applicationContext
            act.runOnUiThread { MorningAlarmManager.scheduleCustom(ctx) }
        } catch (e: Exception) {}
    }

    /** ⏰ v111 — 요일별 알람 달력 연동: 안 울리는 날(박대리 연차 · 공휴일) 목록 동기화.
     *  json = ["2026-12-25","2027-01-01", …] — 이 날들에는 요일별 알람을 예약하지 않는다. */
    @JavascriptInterface
    fun syncAlarmSkipDays(json: String?) {
        try {
            val arr = JSONArray((json ?: "").trim().ifEmpty { "[]" })
            val days = ArrayList<String>()
            for (i in 0 until arr.length()) {
                val d = arr.optString(i, "").trim()
                if (Regex("^\\d{4}-\\d{2}-\\d{2}$").matches(d)) days.add(d)
            }
            Prefs.saveMorningAlarmSkipDays(Prefs.get(act), days)
            val ctx = act.applicationContext
            act.runOnUiThread { MorningAlarmManager.scheduleCustom(ctx) }
        } catch (e: Exception) {}
    }

    /** ⏰ v2.1.17 — 알람 탭 설정 동기화: 달력 연동 · 08/09/없음 기상 시각 · 반복 간격·시간 · 전체해제 모서리 랜덤.
     *  json = {"cal":true,"earlyMin":380,"lateMin":440,"noneMin":440,"intervalMin":5,"durationMin":60,"randomCorner":true}
     *  값은 Prefs 에만 저장하고, 바로 뒤에 오는 syncMorningAlarm 이 이 설정으로 알람을 다시 잡는다. */
    @JavascriptInterface
    fun syncMorningConfig(json: String?) {
        try {
            val o = JSONObject((json ?: "").trim().ifEmpty { "{}" })
            val cur = Prefs.morningConfig(act)
            val cfg = MorningAlarmRule.Config(
                calOn = if (o.has("cal")) o.optBoolean("cal", true) else cur.calOn,
                earlyMin = if (o.has("earlyMin")) o.optInt("earlyMin", cur.earlyMin) else cur.earlyMin,
                lateMin = if (o.has("lateMin")) o.optInt("lateMin", cur.lateMin) else cur.lateMin,
                noneMin = if (o.has("noneMin")) o.optInt("noneMin", cur.noneMin) else cur.noneMin,
                intervalMin = if (o.has("intervalMin")) o.optInt("intervalMin", cur.intervalMin) else cur.intervalMin,
                durationMin = if (o.has("durationMin")) o.optInt("durationMin", cur.durationMin) else cur.durationMin,
                randomCorner = if (o.has("randomCorner")) o.optBoolean("randomCorner", true) else cur.randomCorner
            ).sanitized()
            Prefs.saveMorningConfig(Prefs.get(act), cfg)
        } catch (e: Exception) {}
    }

    /** ⏰ 기상 알람음 동기화 (v2.1.16) — 웹 ds.morning.snd.v1 → Prefs.KEY_MORNING_SND
     *  0 = 폰 기본 알람음 · 1~30 = 알림음 목록(10 진동만, 21~30 내장 mp3). */
    @JavascriptInterface
    fun syncMorningSound(sndId: String?) {
        try {
            val s = sndId?.trim()?.toIntOrNull()?.let { MorningAlarmRule.soundIdOf(it) } ?: 0
            Prefs.get(act).edit().putInt(Prefs.KEY_MORNING_SND, s).apply()
        } catch (e: Exception) {}
    }

    /** ⏰ 기상 알람 「10초 뒤 테스트」 (v2.1.16) — 지금부터 delaySec 초 뒤 실제 기상 알람과 똑같이 울린다.
     *  · soundId 도 함께 저장해 테스트가 지금 고른 알람음으로 울리게 한다.
     *  · 정규 예약과 다른 요청코드(REQ_TEST)로 예약해 정규 알람을 덮어쓰지 않는다.
     *  · 정확 알람 권한이 없으면 MorningAlarmManager 가 안전하게 폴백한다. */
    @JavascriptInterface
    fun testMorningAlarm(delaySec: Int, soundId: Int) {
        try {
            Prefs.get(act).edit().putInt(Prefs.KEY_MORNING_SND, MorningAlarmRule.soundIdOf(soundId)).apply()
            val sec = MorningAlarmRule.testDelaySec(delaySec)
            val ctx = act.applicationContext
            act.runOnUiThread { MorningAlarmManager.scheduleTest(ctx, sec) }
        } catch (e: Exception) {}
    }

    /** v2.1.17 — 앱 「오늘 알람 전체해제」: 오늘 남은 반복 슬롯(기준 알람 포함)을 모두 취소하고
     *  내일(다음 켜지는 날) 정규 알람·반복 알람은 그대로 새로 잡아 둔다.
     *  오늘 예약된 알람이 없으면 false. */
    @JavascriptInterface
    fun cancelTodayMorningAlarms(): Boolean {
        return try {
            val ctx = act.applicationContext
            MorningAlarmManager.cancelTodayMorningAlarms(ctx)
        } catch (e: Exception) { false }
    }

    /** 내가 방금 누른 복귀 차량 — 이 기기 백그라운드 감시가 그 차 알림을 2분 건너뛴다 */
    @JavascriptInterface
    fun noteReturnTap(veh: String?) {
        try {
            val v = (veh ?: "").replace(Regex("\\s+"), "")
            if (v.isEmpty()) return
            Prefs.get(act).edit()
                .putString(Prefs.KEY_RET_MINE_VEH, v)
                .putLong(Prefs.KEY_RET_MINE_AT, System.currentTimeMillis())
                .apply()
        } catch (e: Exception) {}
    }

    /** 설정 미리듣기 — 1~20번은 AudioTrack 합성음, 21~30번은 내장 음성 파일(res/raw/v21~v30.mp3)로 똑같이 재생 */
    @JavascriptInterface
    fun playPreview(soundId: String?) {
        try {
            /* v2.1.15 — 0 은 '폰 기본 알림음' */
            val s = soundId?.trim()?.toIntOrNull()?.let { if (it == 0) 0 else it.coerceIn(1, 30) } ?: 1
            SoundAlert.preview(act.applicationContext, s)
        } catch (e: Exception) {}
    }

    /** 📳 미리듣기 진동 (v2.1.15) — 구형 Android WebView(Android 10 등)는 navigator.vibrate 를 무시하므로
     *  네이티브 Vibrator 로 같은 패턴을 직접 울린다. pattern 은 '0,700,300,…' ms 목록(빈 값이면 0.7초×3). */
    @JavascriptInterface
    fun vibratePattern(pattern: String?) {
        try {
            val v = (pattern ?: "").trim()
            var arr: LongArray = SoundAlert.PREVIEW_VIBE
            if (v.isNotEmpty()) {
                val parts = v.split(',').mapNotNull { it.trim().toLongOrNull() }
                if (parts.isNotEmpty() && parts.size <= 64 && parts.all { it >= 0 && it <= 60_000L }) {
                    arr = parts.toLongArray()
                }
            }
            SoundAlert.vibrate(act.applicationContext, arr)
        } catch (e: Exception) {}
    }

    /** 음성 알림(21~30)이 왜 안 나오는지 확인할 때 — 기기 기본 엔진·설치된 엔진·쓰는 엔진·마지막 오류 */
    @JavascriptInterface
    fun voiceStatus(): String = VoiceAlert.diagnose(act)

    @JavascriptInterface
    fun notifStatus(): String = Prefs.notifStatus(act)

    @JavascriptInterface
    fun requestNotifPermission() {
        act.runOnUiThread { act.requestNotifPermission() }
    }

    @JavascriptInterface
    fun openNotificationSettings() {
        act.runOnUiThread { act.openNotificationSettings() }
    }
}
