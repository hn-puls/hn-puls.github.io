package io.github.hn_puls.app

import android.content.Context
import android.content.Intent
import android.content.res.AssetFileDescriptor
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference

/**
 * 알림음 **21~30번 — 한국어 음성 안내 10가지** (v2.1.2)
 *
 * **v2.1.2 부터는 내장 음성 파일(`res/raw/v21`~`v30.mp3`)을 `MediaPlayer` 로 바로 재생한다.**
 * 알림 오디오 스트림(USAGE_NOTIFICATION · CONTENT_TYPE_SPEECH)으로 틀어 폰의 알림 볼륨을 따르고,
 * 벨소리/진동/무음 모드 정책은 `SoundAlert` 가 그대로 맡는다(진동 모드면 소리 없이 진동만).
 * 내장 파일을 열지 못하거나 `MediaPlayer` 가 예외·오류를 낼 때만 아래 `TextToSpeech`·고유 멜로디 길로 대신한다.
 *
 * 안드로이드 내장 `TextToSpeech`로 알림 내용을 읽는다(내장 파일 실패 시 대체 경로).
 *   21 기본 안내 · 22 간단 호출 · 23 상세 읽기 · 24 다정한 안내 · 25 천천히 또박또박
 *   26 빠르고 경쾌하게 · 27 차분한 낮은 톤 · 28 띵동 + 음성 · 29 2회 반복 · 30 긴급 벨 + 음성
 *
 * v2.1.2 에서 고친 것 — 실제 폰에서 "21~30번이 다 똑같이 들린다"는 문제
 *   1) 21·25·26·27·28·29·30번이 **같은 문장**을 읽고 속도 차이도 5~18% 뿐이라 폰 스피커로는 구분되지 않았다.
 *      → 소리마다 **고유 앞멜로디**(`SoundSynth.cueNotes("v21"…"v30")`)를 먼저 울린 뒤 읽는다.
 *   2) 말투 속도·높낮이 폭을 넓혔다(0.72~1.45배 · 0.60~1.30) — 10가지 중 같은 짝이 없다.
 *   3) 음성을 못 쓰는 기기에서 21~30번이 **전부 11번 큰 차임벨**로 몰리던 것을, 그 소리의 멜로디를 두 번 울리는 것으로 바꿨다.
 *
 * v2.1.1 에서 고친 것 — 실제 폰(삼성 One UI)에서 21~30번이 모두 11번 차임벨로만 나오던 문제
 *   1) `TextToSpeech` 는 **메인 스레드**에서 만든다(서비스 바인딩이 메인 Looper 를 쓰기 때문).
 *      워커 스레드는 `Handler(Looper.getMainLooper()).post { }` 로 맡기고 `CountDownLatch` 로만 기다린다.
 *   2) 한 번 실패했다고 `failed = true` 로 **영구히 잠그지 않는다**. 기기 기본 → 삼성 TTS → 구글 TTS →
 *      깔린 다른 엔진 순서로 다시 열어 보고, 그래도 안 되면 20초 뒤에 다시 시도한다.
 *   3) 언어는 `Locale.KOREA`(ko-KR) → `Locale.KOREAN`(ko) 순서로 걸고, 걸린 뒤에는 한국어 음성을 골라 둔다.
 *   4) `AudioAttributes` 를 USAGE_NOTIFICATION / CONTENT_TYPE_SPEECH 로 지정하고, 발화마다 스트림·볼륨도 넘긴다.
 *   5) 발화가 `onStart` 없이 6초를 넘기면 엔진이 죽은 것으로 보고 엔진을 새로 열어 다음부터 다시 읽는다.
 * 읽지 못할 때는 **그 소리의 멜로디를 두 번** 울려 대신한다(11번 차임벨은 이제 쓰지 않는다).
 * 알림은 한 번에 하나씩(단일 스레드) 읽어 여러 건이 겹쳐도 말이 엉키지 않는다.
 */
object VoiceAlert {
    fun isVoice(id: Int): Boolean = VoiceStyles.isVoice(id)

    // ── 음성을 읽는 일은 언제나 이 한 줄(단일 스레드)에서 한다.
    private val exec = Executors.newSingleThreadExecutor { r ->
        Thread(r, "hn-puls-voice").apply { isDaemon = true }
    }
    private val seq = AtomicInteger(0)
    private val waiting = ConcurrentHashMap<String, Utter>()

    /** 한 번의 발화 — 시작과 끝을 따로 기다린다(시작 조차 없으면 엔진이 죽은 것으로 본다) */
    private class Utter {
        val started = CountDownLatch(1)
        val done = CountDownLatch(1)

        @Volatile var error = false

        fun release() {
            started.countDown()
            done.countDown()
        }
    }

    private const val SAMSUNG_TTS = "com.samsung.SMT"
    private const val GOOGLE_TTS = "com.google.android.tts"
    private const val ENGINE_TRIES_MAX = 4          // 한 번에 열어 볼 엔진 최대 개수
    private const val FIRST_INIT_WAIT_MS = 10_000L   // 기기 기본 엔진 — 콜드 스타트를 넉넉히 기다린다
    private const val NEXT_INIT_WAIT_MS = 4_000L     // 다른 엔진은 조금 짧게
    private const val OPEN_BUDGET_MS = 18_000L       // 엔진을 찾아보는 전체 시간
    private const val START_WAIT_S = 6L              // 말소리 시작을 기다리는 시간
    private const val DONE_WAIT_S = 30L              // 한 문장을 읽는 시간
    private const val RETRY_COOLDOWN_MS = 20_000L    // 읽던 엔진이 죽었을 때 다시 시도하기까지(영구 잠금 아님)
    private const val DISCOVERY_COOLDOWN_MS = 5_000L // 엔진을 아직 못 찾았을 때 — 다음 요청에서 다시 찾는다

    @Volatile private var engine: TextToSpeech? = null
    @Volatile private var engineTag: String = ""
    @Volatile private var initOk = false
    @Volatile private var lastFailAt = 0L
    @Volatile private var cooldownMs = RETRY_COOLDOWN_MS
    @Volatile private var lastError: String = ""
    @Volatile private var appCtx: Context? = null
    private val initLock = Any()

    /** 알림 소리로 읽는다 — 알림 스트림(USAGE_NOTIFICATION) · 말소리(CONTENT_TYPE_SPEECH) */
    private val attrs: AudioAttributes = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_NOTIFICATION)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        .build()

    private val listener = object : UtteranceProgressListener() {
        override fun onStart(utteranceId: String?) {
            waiting[utteranceId]?.started?.countDown()
        }

        override fun onDone(utteranceId: String?) {
            waiting[utteranceId]?.done?.countDown()
        }

        @Deprecated("Deprecated in Java")
        override fun onError(utteranceId: String?) {
            waiting[utteranceId]?.apply { error = true; release() }
        }

        override fun onError(utteranceId: String?, errorCode: Int) {
            waiting[utteranceId]?.apply { error = true; release() }
        }

        override fun onStop(utteranceId: String?, interrupted: Boolean) {
            waiting[utteranceId]?.done?.countDown()
        }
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
            fallback(app, style.id)
        }
    }

    private fun runRequest(app: Context, line: String, style: VoiceStyle) {
        try {
            // v2.1.2 — 21~30번은 내장 음성 파일(res/raw/v21~v30.mp3)을 MediaPlayer 로 직접 재생한다.
            // 이 길이 성공하면 TTS·앞멜로디는 쓰지 않는다.
            if (playClip(app, style.id)) return
            // 내장 파일 재생이 예외·오류로 실패했을 때만 예전 TTS·고유 멜로디 길로 대신한다.
            if (style.cue.isNotEmpty()) {
                val (samples, durMs) = SoundSynth.renderCue(style.cue)
                SoundSynth.playPcm(app, samples, durMs)
                Thread.sleep(durMs.toLong() + 60)     // 멜로디가 끝난 뒤 읽기 시작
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

    /** 소리 번호 → 내장 음성 파일 res/raw/v21~v30.mp3 (1~20번·범위 밖은 0) */
    private fun clipRes(id: Int): Int = when (id) {
        21 -> R.raw.v21
        22 -> R.raw.v22
        23 -> R.raw.v23
        24 -> R.raw.v24
        25 -> R.raw.v25
        26 -> R.raw.v26
        27 -> R.raw.v27
        28 -> R.raw.v28
        29 -> R.raw.v29
        30 -> R.raw.v30
        else -> 0
    }

    /**
     * 내장 mp3 를 알림 오디오 스트림으로 재생한다.
     *  - `AudioAttributes` USAGE_NOTIFICATION / CONTENT_TYPE_SPEECH → 폰의 알림 볼륨을 그대로 따른다(볼륨을 우회하지 않는다).
     *  - 다 읽을 때까지 이 작업 스레드에서 기다려 다음 알림이 겹치지 않게 한다.
     *  - 정상 재생되면 true, 파일을 못 열거나 MediaPlayer 가 오류를 내면 false(그때만 TTS·멜로디 폴백).
     */
    private fun playClip(app: Context, id: Int): Boolean {
        val resId = clipRes(id)
        if (resId == 0) return false
        var mp: MediaPlayer? = null
        var afd: AssetFileDescriptor? = null
        try {
            afd = app.resources.openRawResourceFd(resId)
            if (afd == null) {
                lastError = "내장 음성 파일 없음(v$id)"
                return false
            }
            val player = MediaPlayer()
            mp = player
            player.setAudioAttributes(attrs)
            player.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
            afd.close()
            afd = null
            val done = CountDownLatch(1)
            val failed = AtomicBoolean(false)
            player.setOnCompletionListener { done.countDown() }
            player.setOnErrorListener { _, _, _ ->
                failed.set(true)
                done.countDown()
                true
            }
            player.prepare()
            val dur = try { player.duration.toLong() } catch (e: Exception) { 0L }
            player.start()
            val waitMs = (if (dur > 0L) dur else 15_000L) + 3_000L
            done.await(waitMs, TimeUnit.MILLISECONDS)
            if (failed.get()) {
                lastError = "내장 음성 재생 오류(v$id)"
                return false
            }
            return true
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
            return false
        } catch (e: Exception) {
            lastError = "내장 음성 재생 실패(v$id): " + e.javaClass.simpleName
            return false
        } finally {
            try { afd?.close() } catch (e: Exception) {}
            try { mp?.release() } catch (e: Exception) {}
        }
    }

    private fun speakOnce(app: Context, line: String, style: VoiceStyle): Boolean {
        val tts = ensureEngine(app)
        if (tts == null) {
            fallback(app, style.id)
            return false
        }
        try {
            tts.setSpeechRate(style.rate.coerceIn(0.5f, 2.0f))
            tts.setPitch(style.pitch.coerceIn(0.5f, 2.0f))
        } catch (e: Exception) {
        }
        val uid = "hn_puls_" + seq.incrementAndGet()
        val u = Utter()
        waiting[uid] = u
        val sent = try {
            tts.speak(line, TextToSpeech.QUEUE_FLUSH, speakParams(), uid)
        } catch (e: Exception) {
            TextToSpeech.ERROR
        }
        if (sent != TextToSpeech.SUCCESS) {
            waiting.remove(uid)
            resetEngine("speak 실패")
            fallback(app, style.id)
            return false
        }
        // 말소리가 실제로 시작했는지 본다 — 시작이 없으면 엔진이 조용히 죽은 것이다
        val began = try {
            u.started.await(START_WAIT_S, TimeUnit.SECONDS)
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
            false
        }
        if (!began) {
            waiting.remove(uid)
            resetEngine("말소리 시작 없음")
            fallback(app, style.id)
            return false
        }
        try {
            u.done.await(DONE_WAIT_S, TimeUnit.SECONDS)
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
        }
        waiting.remove(uid)
        if (u.error) {
            resetEngine("읽기 오류")
            fallback(app, style.id)
            return false
        }
        return true
    }

    /** 발화 한 건에 넘기는 스트림·볼륨 — 알림 스트림에서 최대 음량으로 읽는다 */
    private fun speakParams(): Bundle = Bundle().apply {
        putInt(TextToSpeech.Engine.KEY_PARAM_STREAM, AudioManager.STREAM_NOTIFICATION)
        putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, 1.0f)
        putFloat(TextToSpeech.Engine.KEY_PARAM_PAN, 0.0f)
    }

    /**
     * 쓸 수 있는 한국어 TTS 엔진을 돌려준다. 없으면 null(이때는 그 소리의 멜로디를 두 번 울린다).
     * 실패는 영구 잠금이 아니라 `RETRY_COOLDOWN_MS` 동안만 쉬었다가 다시 시도한다.
     */
    private fun ensureEngine(app: Context): TextToSpeech? {
        // 메인 스레드에서는 절대 기다리지 않는다(초기화 콜백도 메인에서 오므로 스스로를 막게 된다).
        if (Looper.myLooper() == Looper.getMainLooper()) return null
        engine?.let { if (initOk) return it }
        synchronized(initLock) {
            engine?.let { if (initOk) return it }
            val now = SystemClock.elapsedRealtime()
            if (lastFailAt != 0L && now - lastFailAt < cooldownMs) return null
            appCtx = app
            closeEngine()
            val found = openEngine(app)
            if (found == null) {
                initOk = false
                lastFailAt = SystemClock.elapsedRealtime()
                cooldownMs = DISCOVERY_COOLDOWN_MS
                if (lastError.isBlank()) lastError = "한국어 음성 엔진 없음"
                return null
            }
            engine = found
            initOk = true
            lastFailAt = 0L
            cooldownMs = RETRY_COOLDOWN_MS
            return found
        }
    }

    /** 기기 기본 → 삼성 → 구글 → 깔린 다른 엔진 순서로 열어 보고, 한국어를 걸 수 있는 첫 엔진을 쓴다 */
    private fun openEngine(app: Context): TextToSpeech? {
        val deadline = SystemClock.elapsedRealtime() + OPEN_BUDGET_MS
        var tries = 0
        for (name in candidateEngines(app)) {
            if (tries >= ENGINE_TRIES_MAX) break
            val left = deadline - SystemClock.elapsedRealtime()
            if (left <= 500) break
            val wait = if (tries == 0) minOf(left, FIRST_INIT_WAIT_MS) else minOf(left, NEXT_INIT_WAIT_MS)
            tries++
            val t = initOne(app, name, wait) ?: continue
            engineTag = name ?: "기본"
            lastError = ""
            return t
        }
        return null
    }

    /** TTS 엔진 하나를 메인 스레드에서 만들고, 준비(한국어 설정까지)되면 돌려준다 */
    private fun initOne(app: Context, name: String?, waitMs: Long): TextToSpeech? {
        val ok = AtomicBoolean(false)
        val latch = CountDownLatch(1)
        val ref = AtomicReference<TextToSpeech?>(null)
        val create = Runnable {
            try {
                val onInit = TextToSpeech.OnInitListener { status ->
                    ok.set(status == TextToSpeech.SUCCESS)
                    latch.countDown()
                }
                val t = if (name == null) TextToSpeech(app, onInit) else TextToSpeech(app, onInit, name)
                ref.set(t)
                t.setOnUtteranceProgressListener(listener)
            } catch (e: Throwable) {
                ok.set(false)
                latch.countDown()
            }
        }
        try {
            if (Looper.myLooper() == Looper.getMainLooper()) create.run()
            else Handler(Looper.getMainLooper()).post(create)
        } catch (e: Throwable) {
            return null
        }
        val finished = try {
            latch.await(waitMs, TimeUnit.MILLISECONDS)
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
            false
        }
        val t = ref.get()
        if (!finished || !ok.get() || t == null) {
            runCatching { t?.shutdown() }
            if (lastError.isBlank()) lastError = "초기화 실패(" + (name ?: "기본") + ")"
            return null
        }
        runCatching { t.setAudioAttributes(attrs) }
        if (!applyKorean(t, name)) {
            runCatching { t.shutdown() }
            return null
        }
        return t
    }

    /** ko-KR → ko → ko-KR(tag) 순서로 걸고, 걸리면 한국어 음성을 골라 둔다 */
    private fun applyKorean(t: TextToSpeech, name: String?): Boolean {
        val tag = name ?: "기본"
        var last = TextToSpeech.LANG_NOT_SUPPORTED
        for (loc in arrayOf(Locale.KOREA, Locale.KOREAN, Locale.forLanguageTag("ko-KR"))) {
            last = try {
                t.setLanguage(loc)
            } catch (e: Throwable) {
                TextToSpeech.LANG_NOT_SUPPORTED
            }
            if (last >= TextToSpeech.LANG_AVAILABLE) {
                runCatching {
                    val ko = t.voices?.firstOrNull {
                        it.locale != null && it.locale.language == Locale.KOREAN.language && !it.isNetworkConnectionRequired
                    }
                    if (ko != null) t.voice = ko
                }
                return true
            }
        }
        lastError = "한국어 음성 없음($tag result=$last)"
        return false
    }

    private fun candidateEngines(app: Context): List<String?> {
        val out = ArrayList<String?>()
        out.add(null)                 // 기기 기본 엔진(Settings 의 tts_default_synth)
        out.add(SAMSUNG_TTS)          // 삼성 TTS
        out.add(GOOGLE_TTS)           // 구글 TTS
        for (p in installedTtsPackages(app)) if (!out.contains(p)) out.add(p)
        return out
    }

    /** Android 11+ 패키지 가시성 — Manifest 의 <queries> 덕분에 목록이 보인다 */
    private fun installedTtsPackages(app: Context): List<String> = try {
        val i = Intent(TextToSpeech.Engine.INTENT_ACTION_TTS_SERVICE)
        app.packageManager.queryIntentServices(i, 0)
            .mapNotNull { it.serviceInfo?.packageName }
            .distinct()
    } catch (e: Throwable) {
        emptyList()
    }

    /** 죽은 엔진을 버리고 다음 요청에서 새로 열게 한다(잠그지 않는다) */
    private fun resetEngine(reason: String) {
        synchronized(initLock) {
            initOk = false
            lastError = reason
            lastFailAt = SystemClock.elapsedRealtime()
            cooldownMs = RETRY_COOLDOWN_MS
            closeEngine()
        }
    }

    private fun closeEngine() {
        val old = engine
        engine = null
        initOk = false
        if (old != null) {
            try {
                old.stop()
            } catch (e: Exception) {
            }
            try {
                old.shutdown()
            } catch (e: Exception) {
            }
        }
    }

    /** TTS 를 못 쓰면 **그 소리의 고유 멜로디를 두 번** 울려 대신한다 — 21~30번이 전부 같은 소리로 몰리지 않게
     *  (v2.1.1 까지는 모두 11번 큰 차임벨 하나로 대체해 "다 똑같다"는 소리가 났다) */
    private fun fallback(app: Context?, id: Int = 21) {
        val c = app ?: appCtx ?: return
        try {
            val (samples, durMs) = SoundSynth.renderVoiceFallback(id)
            SoundSynth.playPcm(c, samples, durMs)
        } catch (e: Exception) {
        }
    }

    /** 앱을 열 때 불러 둔다 — v2.1.2 부터 21~30번은 내장 mp3 라 미리 열 TTS 엔진이 없다.
     *  (TTS 초기화는 최대 18초 걸릴 수 있어, 대체 경로가 필요할 때만 그때 연다) */
    fun warmUp(ctx: Context) {
        appCtx = ctx.applicationContext
    }

    /** TTS 엔진이 준비됐는지(진단용) */
    fun isReady(): Boolean = initOk && engine != null

    /** 음성이 왜 안 나오는지 확인하는 진단 문자열 — 기기 기본 엔진·설치된 엔진·쓰는 엔진·마지막 오류 */
    fun diagnose(ctx: Context): String {
        val app = ctx.applicationContext
        val def = try {
            Settings.Secure.getString(app.contentResolver, "tts_default_synth")
        } catch (e: Throwable) {
            null
        } ?: "(알 수 없음)"
        val installed = installedTtsPackages(app)
        val sb = StringBuilder()
        sb.append("내장 음성: v21~v30 (").append(if (clipRes(21) != 0) "사용" else "없음").append(")\n")
        sb.append("기본 엔진: ").append(def).append('\n')
        sb.append("설치된 엔진: ").append(if (installed.isEmpty()) "없음" else installed.joinToString(", ")).append('\n')
        sb.append("쓰는 엔진: ").append(if (isReady()) engineTag else "아직 없음").append('\n')
        sb.append("한국어 음성: ").append(if (isReady()) "사용 가능" else "확인 못 함").append('\n')
        if (lastError.isNotBlank()) sb.append("마지막 오류: ").append(lastError).append('\n')
        sb.append("앱 버전: ").append(BuildConfig.VERSION_NAME)
        return sb.toString()
    }
}
