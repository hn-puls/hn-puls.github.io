package io.github.hn_puls.app

import android.content.pm.PackageManager
import android.os.Build
import android.webkit.JavascriptInterface
import android.webkit.WebView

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
            val s = soundId?.toIntOrNull()?.coerceIn(1, 30) ?: 1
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
            val s = soundId?.toIntOrNull()?.coerceIn(1, 30) ?: 1
            SoundAlert.preview(act.applicationContext, s)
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
