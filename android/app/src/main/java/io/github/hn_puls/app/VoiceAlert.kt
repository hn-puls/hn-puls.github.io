package io.github.hn_puls.app

import android.content.Context
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * 알림음 **21~30번 — 한국어 음성 안내 10가지** (v2.1.0)
 *
 * 안드로이드 내장 `TextToSpeech`(Locale.KOREAN)로 알림 내용을 읽는다.
 *   21 기본 안내 · 22 간단 호출 · 23 상세 읽기 · 24 다정한 안내 · 25 천천히 또박또박
 *   26 빠르고 경쾌하게 · 27 차분한 낮은 톤 · 28 띵동 + 음성 · 29 2회 반복 · 30 긴급 벨 + 음성
 * TTS 초기화가 안 됐거나 기기에 한국어 음성 엔진이 없으면 **11번 큰 차임벨**로 안전하게 대체한다.
 * 알림은 한 번에 하나씩(단일 스레드) 읽어 여러 건이 겹쳐도 말이 엉키지 않는다.
 */
object VoiceAlert {
    fun isVoice(id: Int): Boolean = VoiceStyles.isVoice(id)

    private val exec = Executors.newSingleThreadExecutor()
    private val seq = AtomicInteger(0)
    private val waiting = ConcurrentHashMap<String, CountDownLatch>()

    @Volatile private var engine: TextToSpeech? = null
    @Volatile private var initOk = false
    @Volatile private var failed = false
    private val initLatch = CountDownLatch(1)
    private var initStarted = false
    @Volatile private var appCtx: Context? = null

    private val listener = object : UtteranceProgressListener() {
        override fun onStart(utteranceId: String?) {}
        override fun onDone(utteranceId: String?) { finish(utteranceId) }
        @Deprecated("Deprecated in Java")
        override fun onError(utteranceId: String?) { finish(utteranceId) }
        override fun onError(utteranceId: String?, errorCode: Int) { finish(utteranceId) }
    }

    private fun finish(utteranceId: String?) {
        val id = utteranceId ?: return
        waiting.remove(id)?.countDown()
    }

    /** 알림 한 건을 그 스타일로 읽는다 (id 21~30) */
    fun speak(ctx: Context, text: String, id: Int = 21) {
        val line = text.replace(Regex("\\s+"), " ").trim()
        if (line.isEmpty()) return
        val app = ctx.applicationContext
        appCtx = app
        val style = VoiceStyles.of(id)
        try {
            exec.execute { runRequest(app, line, style) }
        } catch (e: Exception) {
            fallback(app)
        }
    }

    private fun runRequest(app: Context, line: String, style: VoiceStyle) {
        try {
            if (style.cue.isNotEmpty()) {
                val (samples, durMs) = SoundSynth.renderCue(style.cue)
                SoundSynth.playPcm(app, samples, durMs)
                Thread.sleep(durMs.toLong() + 60)     // 차임이 끝난 뒤 읽기 시작
            }
            val spoken = (style.prefix + line).trim()
            if (!speakOnce(app, spoken, style)) return
            if (style.repeat) {
                Thread.sleep(700)
                speakOnce(app, spoken, style)
            }
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
        } catch (e: Exception) {
            // 읽지 못해도 알림창은 그대로 남는다
        }
    }

    private fun speakOnce(app: Context, line: String, style: VoiceStyle): Boolean {
        val tts = ensureEngine(app)
        if (tts == null) { fallback(app); return false }
        val lang = try { tts.setLanguage(Locale.KOREAN) } catch (e: Exception) { TextToSpeech.LANG_NOT_SUPPORTED }
        if (lang == TextToSpeech.LANG_MISSING_DATA || lang == TextToSpeech.LANG_NOT_SUPPORTED) {
            failed = true
            fallback(app)
            return false
        }
        try {
            tts.setSpeechRate(style.rate.coerceIn(0.5f, 2.0f))
            tts.setPitch(style.pitch.coerceIn(0.5f, 2.0f))
        } catch (e: Exception) {}
        val uid = "hn_puls_" + seq.incrementAndGet()
        val latch = CountDownLatch(1)
        waiting[uid] = latch
        val r = try {
            tts.speak(line, TextToSpeech.QUEUE_ADD, null, uid)
        } catch (e: Exception) {
            TextToSpeech.ERROR
        }
        if (r != TextToSpeech.SUCCESS) {
            waiting.remove(uid)
            failed = true
            fallback(app)
            return false
        }
        try { latch.await(15, TimeUnit.SECONDS) } catch (e: InterruptedException) { Thread.currentThread().interrupt() }
        waiting.remove(uid)
        return true
    }

    /** TTS 엔진을 한 번만 띄우고, 준비될 때까지 기다린다(최대 6초). 못 쓰면 null */
    private fun ensureEngine(app: Context): TextToSpeech? {
        if (failed) return null
        if (engine == null) {
            synchronized(this) {
                if (engine == null && !initStarted) {
                    initStarted = true
                    appCtx = app
                    try {
                        engine = TextToSpeech(app) { status ->
                            initOk = status == TextToSpeech.SUCCESS
                            initLatch.countDown()
                        }
                        engine?.setOnUtteranceProgressListener(listener)
                    } catch (e: Exception) {
                        initOk = false
                        initLatch.countDown()
                    }
                }
            }
        }
        try { initLatch.await(6, TimeUnit.SECONDS) } catch (e: InterruptedException) { Thread.currentThread().interrupt() }
        if (!initOk) { failed = true; return null }
        return engine
    }

    /** TTS 를 못 쓰면 11번 큰 차임벨로 대신 알린다 */
    private fun fallback(app: Context?) {
        val c = app ?: appCtx ?: return
        try { SoundSynth.play(c, 11) } catch (e: Exception) {}
    }

    /** TTS 엔진이 준비됐는지(진단용) */
    fun isReady(): Boolean = initOk && !failed
}
