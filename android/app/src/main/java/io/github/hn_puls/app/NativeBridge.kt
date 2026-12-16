package io.github.hn_puls.app

import android.webkit.JavascriptInterface
import android.webkit.WebView

/** 웹앱(app.js)이 부르는 네이티브 다리 — window.HnNative */
class NativeBridge(private val act: MainActivity, @Suppress("unused") private val webView: WebView) {

    @JavascriptInterface
    fun isNativeApp(): Boolean = true

    @JavascriptInterface
    fun appVersion(): String = BuildConfig.VERSION_NAME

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
                // 계정·직책이 바뀌면 새 기준선을 잡는다(로그인 직후 이미 있던 배차로 울리지 않게)
                e.remove(Prefs.KEY_SNAP_KEYS).remove(Prefs.KEY_SNAP_DATE).remove(Prefs.KEY_NOTICE_SIG)
            }
            e.apply()
            act.runOnUiThread { act.ensureServiceState(true) }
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
