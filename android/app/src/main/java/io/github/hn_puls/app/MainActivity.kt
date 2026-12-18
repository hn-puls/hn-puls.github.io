package io.github.hn_puls.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.MotionEvent
import android.view.View
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout

class MainActivity : Activity() {

    companion object {
        const val HOME_URL = "https://hn-puls.github.io/"
        const val REQ_NOTIF = 9001
    }

    private lateinit var webView: WebView
    private lateinit var swipe: SwipeRefreshLayout
    private lateinit var bridge: NativeBridge
    private lateinit var gate: View          // v2.1.14 — 알림 허용 전 앱 화면을 가리는 안내 화면
    private var permInFlight = false         // 시스템 알림 권한 창이 떠 있는 동안 중복 요청 방지

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Notifier.ensureChannels(this)
        VoiceAlert.warmUp(this)          // 음성 알림(21~30)을 바로 쓸 수 있게 미리 준비
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.web)
        swipe = findViewById(R.id.swipe)
        gate = findViewById(R.id.notifGate)
        findViewById<View>(R.id.gate_allow).setOnClickListener { requestNotifPermission() }
        findViewById<View>(R.id.gate_deny).setOnClickListener { exitByNotifDenied() }

        setupWebView()

        // v2.1.8 — 당겨서 새로고침은 메인 화면 맨 위(scrollY == 0)이고 설정 창·팝업·잠금 화면이
        // 하나도 열려 있지 않을 때만 허용한다(SwipeRefreshRule).
        swipe.isEnabled = true
        swipe.setOnRefreshListener { webView.reload() }
        swipe.setOnChildScrollUpCallback { _, _ ->
            SwipeRefreshRule.shouldBlockPull(webView.scrollY, bridge.overlayOpen)
        }

        val restored = if (savedInstanceState != null) webView.restoreState(savedInstanceState) else null
        if (restored == null) webView.loadUrl(HOME_URL)

        // v2.1.14 — 알림이 허용되지 않았으면(관리자 제외) 앱 화면을 안내 화면으로 가린다.
        // 다시 실행했을 때 「알림 허용하겠습니다」가 보이는 자리다.
        refreshNotifGate()

        // 안드로이드 13+ 첫 실행이면 알림 권한 시스템 창을 한 번 띄운다
        if (Build.VERSION.SDK_INT >= 33 && !Prefs.notifGranted(this)) {
            val p = Prefs.get(this)
            if (!p.getBoolean(Prefs.KEY_PERM_ASKED, false)) {
                p.edit().putBoolean(Prefs.KEY_PERM_ASKED, true).apply()
                window.decorView.postDelayed({ requestNotifPermission() }, 700)
            }
        }
        ensureServiceState()
        /* v2.1.15 — 앱을 열면 캐시된 배차·연차로 3329 기상 알람 예약을 한 번 맞춘다 */
        try { MorningAlarmManager.reschedule(this) } catch (e: Exception) {}
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun setupWebView() {
        val s = webView.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        @Suppress("DEPRECATION")
        s.databaseEnabled = true
        s.cacheMode = WebSettings.LOAD_DEFAULT
        s.loadsImagesAutomatically = true
        s.mediaPlaybackRequiresUserGesture = false
        s.javaScriptCanOpenWindowsAutomatically = true
        s.setSupportZoom(false)
        s.builtInZoomControls = false
        s.displayZoomControls = false
        @Suppress("DEPRECATION")
        s.allowFileAccess = false
        @Suppress("DEPRECATION")
        s.allowContentAccess = false
        s.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        s.userAgentString = s.userAgentString + " HnPulsNative/2.1"
        s.textZoom = 100

        webView.setBackgroundColor(ContextCompat.getColor(this, R.color.bg))
        webView.overScrollMode = View.OVER_SCROLL_IF_CONTENT_SCROLLS
        webView.isVerticalScrollBarEnabled = false

        bridge = NativeBridge(this, webView)
        webView.addJavascriptInterface(bridge, "HnNative")

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                return handleUrl(url)
            }

            override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
                super.onPageStarted(view, url, favicon)
                bridge.overlayOpen = false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                swipe.isRefreshing = false
                // 웹 파일을 바꾸지 않고, 시트·팝업·잠금 화면의 열림 상태를 감시해 당겨서 새로고침을 막는다
                view?.evaluateJavascript(SwipeRefreshRule.GUARD_JS, null)
                view?.evaluateJavascript("window.HnNativeSync && window.HnNativeSync();", null)
            }

            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                if (request?.isForMainFrame == true) {
                    swipe.isRefreshing = false
                }
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                if (newProgress >= 100) swipe.isRefreshing = false
            }
        }

        webView.setDownloadListener { url, _, _, _, _ ->
            if (url.startsWith("http://") || url.startsWith("https://")) {
                openExternal(url)
            } else {
                Toast.makeText(this, "파일 내려받기는 Chrome에서 해 주세요", Toast.LENGTH_SHORT).show()
            }
        }
    }

    /** 우리 앱 주소만 WebView 안에서 열고, 전화·지도·다른 사이트는 바깥 앱으로 넘긴다 */
    private fun handleUrl(url: String): Boolean {
        val uri = try { Uri.parse(url) } catch (e: Exception) { return false }
        return when (uri.scheme?.lowercase()) {
            "http", "https" -> {
                val host = uri.host?.lowercase() ?: ""
                if (host == "hn-puls.github.io" || host.endsWith(".hn-puls.github.io")) {
                    false
                } else {
                    openExternal(url); true
                }
            }
            "tel", "mailto", "sms", "smsto", "kakaotalk", "kakaolink", "intent" -> {
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                } catch (e: Exception) {
                    Toast.makeText(this, "이 기능을 열 수 있는 앱이 없습니다", Toast.LENGTH_SHORT).show()
                }
                true
            }
            else -> false
        }
    }

    private fun openExternal(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (e: Exception) {
            try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } catch (e2: Exception) {}
        }
    }

    /** 지금 저장된 로그인·권한 상태에 맞춰 상시 감시 서비스를 켜거나 끈다.
     *  force=true 면(로그인·알림음 변경 직후) 돌고 있는 서비스에도 바로 다음 확인을 하게 알린다. */
    fun ensureServiceState(force: Boolean = false) {
        val p = Prefs.get(this)
        val auth = p.getString(Prefs.KEY_AUTH, "").orEmpty()
        if (auth.isNotEmpty() && Prefs.notifGranted(this)) {
            if (!DispatchMonitorService.isRunning) DispatchMonitorService.start(this)
            else if (force) DispatchMonitorService.sync(this)
        } else if (auth.isEmpty()) {
            DispatchMonitorService.stop(this)
        }
    }

    /**
     * 🔔 알림 권한 관문을 지금 상태에 맞춘다 (v2.1.14)
     *  - 관리자(관리자용 APK `BuildConfig.ADMIN_EDITION` 또는 저장된 직책 '관리자')가 아니고
     *    알림이 허용되지 않았으면 앱 화면(WebView) 위에 「알림 허용하겠습니다」 안내 화면을 띄운다.
     *  - 허용됐거나 관리자면 안내 화면을 걷는다.
     *  - 앱을 열 때(onCreate)·되돌아올 때(onResume)·직책이 바뀔 때(NativeBridge.syncAuth) 불린다.
     */
    fun refreshNotifGate() {
        if (!::gate.isInitialized) return
        val p = Prefs.get(this)
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        val need = NotifGateRule.mustGate(BuildConfig.ADMIN_EDITION, role, Prefs.notifGranted(this))
        gate.visibility = if (need) View.VISIBLE else View.GONE
    }

    /** 알림을 허용하지 않아 앱을 닫는다 — 「허용 안 함」·뒤로 가기·시스템 창 거부 */
    private fun exitByNotifDenied() {
        try {
            Toast.makeText(this, "알림을 허용해야 앱을 사용할 수 있습니다", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {}
        finishAffinity()
    }

    /**
     * 🔔 알림 허용 요청 (v2.1.14)
     *  - 이미 허용됨 → 알림을 켠 상태로 맞추고 끝.
     *  - Android 13+ 이고 시스템 창을 띄울 수 있으면 POST_NOTIFICATIONS 권한 창을 띄운다.
     *  - Android 12 이하이거나, 이전 거부로 OS 가 창을 막았거나(영구 거부),
     *    OS 권한은 있는데 알림·채널이 꺼져 있으면 앱 알림 설정 화면으로 보낸다.
     */
    fun requestNotifPermission() {
        try {
            val p = Prefs.get(this)
            val permissionGranted = Build.VERSION.SDK_INT < 33 ||
                ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED
            if (permissionGranted && Prefs.notifGranted(this)) {
                // 이미 알림이 켜져 있다
                if (Build.VERSION.SDK_INT >= 33) p.edit().putBoolean(Prefs.KEY_PERM_DENIED, false).apply()
                refreshNotifGate()
                deliverPermission("granted")
                ensureServiceState(true)
                return
            }
            val canShowRationale = Build.VERSION.SDK_INT >= 33 &&
                shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)
            val step = NotifGateRule.nextStep(
                Build.VERSION.SDK_INT,
                p.getBoolean(Prefs.KEY_PERM_DENIED, false),
                canShowRationale,
                permissionGranted
            )
            if (step == NotifGateRule.Step.ASK_SYSTEM) {
                if (permInFlight) return
                permInFlight = true
                p.edit().putBoolean(Prefs.KEY_PERM_ASKED, true).apply()
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF)
            } else {
                // OS 권한은 있으나 알림이 꺼졌거나(안드로이드 12 이하 포함), 거부 이력으로 시스템 창이 막혀 있다
                if (Build.VERSION.SDK_INT >= 33 && permissionGranted) {
                    p.edit().putBoolean(Prefs.KEY_PERM_DENIED, false).apply()
                }
                openNotificationSettings()
                deliverPermission("denied")
            }
        } catch (e: Exception) {
            permInFlight = false
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQ_NOTIF) return
        permInFlight = false
        val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
        val p = Prefs.get(this)
        p.edit()
            .putBoolean(Prefs.KEY_PERM_ASKED, true)
            .putBoolean(Prefs.KEY_PERM_DENIED, !granted)
            .apply()
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        deliverPermission(if (granted) "granted" else "denied")
        /* v2.1.14 — 비관리자가 「허용 안 함」을 누르면 앱을 완전히 닫는다. 관리자는 그대로 쓴다 */
        if (NotifGateRule.resultAction(BuildConfig.ADMIN_EDITION, role, granted) == NotifGateRule.Result.EXIT_APP) {
            exitByNotifDenied()
            return
        }
        refreshNotifGate()
        ensureServiceState(true)
    }

    private fun deliverPermission(status: String) {
        webView.post {
            try {
                webView.evaluateJavascript(
                    "window.__hnNativePerm && window.__hnNativePerm('" + status + "');", null
                )
            } catch (e: Exception) {}
        }
    }

    fun openNotificationSettings() {
        try {
            val i = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
            startActivity(i)
        } catch (e: Exception) {
            try { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName"))) } catch (e2: Exception) {}
        }
    }

    /** 손가락이 닿는 순간 열림 상태를 한 번 더 확인 — 감시가 놓친 경우에도 당겨서 새로고침이 끼어들지 않게 */
    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        if (ev.actionMasked == MotionEvent.ACTION_DOWN && ::webView.isInitialized) {
            try {
                webView.evaluateJavascript("window.__hnSwipeGuard && window.__hnSwipeGuard();", null)
            } catch (e: Exception) {}
        }
        return super.dispatchTouchEvent(ev)
    }

    override fun onResume() {
        super.onResume()
        /* v2.1.13 — 앱이 화면에 보이면(포그라운드) 절전 시간이라도 감시 서비스를 즉시 깨운다 */
        DispatchMonitorService.appForeground = true
        /* v2.1.14 — 폰 설정에서 알림을 켜고 돌아왔는지 다시 본다 */
        refreshNotifGate()
        ensureServiceState(true)
        try { MorningAlarmManager.reschedule(this) } catch (e: Exception) {}
        try { webView.evaluateJavascript("window.HnNativeSync && window.HnNativeSync();", null) } catch (e: Exception) {}
    }

    override fun onPause() {
        /* 화면이 가려지면 다시 백그라운드 — 다음 확인부터 절전 시간(주말·공휴일·평일 09:00~18:00 밖)이면 쉰다 */
        DispatchMonitorService.appForeground = false
        super.onPause()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        try { webView.evaluateJavascript("window.HnNativeSync && window.HnNativeSync();", null) } catch (e: Exception) {}
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        try { webView.saveState(outState) } catch (e: Exception) {}
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        /* v2.1.14 — 안내 화면에서는 뒤로 가기도 앱 종료(알림을 허용해야 앱을 쓸 수 있다) */
        if (::gate.isInitialized && gate.visibility == View.VISIBLE) {
            finishAffinity()
            return
        }
        if (::webView.isInitialized && webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        try {
            if (::webView.isInitialized) {
                webView.removeJavascriptInterface("HnNative")
                webView.destroy()
            }
        } catch (e: Exception) {}
        super.onDestroy()
    }
}
