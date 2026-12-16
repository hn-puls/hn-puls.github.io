package io.github.hn_puls.app

import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Apps Script 웹앱 읽기 전용(GET) 클라이언트 — 웹앱과 같은 공개 주소·같은 토큰 규칙 */
object ApiClient {
    const val BASE =
        "https://script.google.com/macros/s/AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r/exec"

    fun get(action: String, query: Map<String, String>): String? {
        val qs = StringBuilder("?action=").append(enc(action))
        for ((k, v) in query) {
            qs.append('&').append(enc(k)).append('=').append(enc(v))
        }
        qs.append("&_=").append(System.currentTimeMillis())
        var conn: HttpURLConnection? = null
        return try {
            conn = URL(BASE + qs).openConnection() as HttpURLConnection
            conn.requestMethod = "GET"
            conn.instanceFollowRedirects = true
            conn.connectTimeout = 15000
            conn.readTimeout = 20000
            conn.setRequestProperty("User-Agent", "HnPulsNative/2.0")
            conn.setRequestProperty("Accept", "*/*")
            conn.setRequestProperty("Cache-Control", "no-cache")
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
        } catch (e: Exception) {
            null
        } finally {
            try { conn?.disconnect() } catch (e: Exception) {}
        }
    }

    private fun enc(s: String): String = URLEncoder.encode(s, "UTF-8")

    fun isUnauthorized(text: String?): Boolean {
        if (text == null) return false
        val t = text.trimStart()
        if (!t.startsWith("{")) return false
        return Regex("\"error\"\\s*:\\s*\"unauthorized\"").containsMatchIn(t)
    }
}
