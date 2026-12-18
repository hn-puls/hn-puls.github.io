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

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Notifier.ensureChannels(this)
        VoiceAlert.warmUp(this)          // 음성 알림(21~30)을 바로 쓸 수 있게 미리 준비
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.web)
        swipe = findViewById(R.id.swipe)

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

        // 안드로이드 13+ 첫 실행이면 알림 권한 시스템 창을 한 번 띄운다
        if (Build.VERSION.SDK_INT >= 33 && !Prefs.notifGranted(this)) {
            val p = Prefs.get(this)
            if (!p.getBoolean(Prefs.KEY_PERM_ASKED, false)) {
                p.edit().putBoolean(Prefs.KEY_PERM_ASKED, true).apply()
                window.decorView.postDelayed({ requestNotifPermission() }, 700)
            }
        }
        ensureServiceState()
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

    /** 안드로이드 13+ 알림 권한 요청 — 이미 거절해 창이 안 뜨면 앱 알림 설정 화면으로 보낸다 */
    fun requestNotifPermission() {
        try {
            if (Build.VERSION.SDK_INT < 33) {
                val nm = getSystemService(NotificationManager::class.java)
                if (nm != null && nm.areNotificationsEnabled()) {
                    deliverPermission("granted")
                    ensureServiceState()
                } else {
                    openNotificationSettings()
                    deliverPermission("denied")
                }
                return
            }
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED) {
                Prefs.get(this).edit().putBoolean(Prefs.KEY_PERM_DENIED, false).apply()
                if (Prefs.notifStatus(this) == "granted") {
                    deliverPermission("granted")
                    ensureServiceState()
                } else {
                    // 시스템 권한은 있으나 앱 알림 자체가 꺼진 경우 — 앱 알림 설정 화면으로
                    openNotificationSettings()
                    deliverPermission("denied")
                }
                return
            }
            val p = Prefs.get(this)
            if (p.getBoolean(Prefs.KEY_PERM_DENIED, false) &&
                !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) {
                openNotificationSettings()
                deliverPermission("denied")
                return
            }
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF)
        } catch (e: Exception) {}
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQ_NOTIF) return
        val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
        Prefs.get(this).edit().putBoolean(Prefs.KEY_PERM_DENIED, !granted).apply()
        deliverPermission(if (granted) "granted" else "denied")
        ensureServiceState()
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
        ensureServiceState(true)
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
