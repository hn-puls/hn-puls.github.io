package io.github.hn_puls.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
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

        // v2.1.7 — 설정 창 등에서 위아래로 스크롤할 때 "당겨서 새로고침" 동그라미가 스크롤을 가로채지 않게 끈다.
        // (5초 자동 동기화와 앱 상단 새로고침 버튼은 그대로 동작한다)
        swipe.isEnabled = false
        swipe.setOnRefreshListener { webView.reload() }
        swipe.setOnChildScrollUpCallback { _, _ -> webView.scrollY > 0 }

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

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                swipe.isRefreshing = false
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

    override fun onResume() {
        super.onResume()
        ensureServiceState()
        try { webView.evaluateJavascript("window.HnNativeSync && window.HnNativeSync();", null) } catch (e: Exception) {}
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
