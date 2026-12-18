package io.github.hn_puls.app

import android.app.NotificationManager
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.RingtoneManager
import android.net.Uri
import android.os.Build
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager

/** 폰의 벨소리/진동/무음 모드에 맞춰 소리·진동을 낸다 (웹앱 규칙 그대로) */
object SoundAlert {
    private val SHORT_VIBE = longArrayOf(0, 200, 100, 200)
    /** v2.1.6 — 알림음이 울릴 때 진동도 0.7초 × 3회(쉼 0.3초) 패턴으로 함께 */
    private val LONG_VIBE = longArrayOf(0, 700, 300, 700, 300, 700)
    /** v2.1.15 — 미리듣기 진동 패턴(0.7초 × 3회) — 웹이 HnNative.vibratePattern 으로 부른다 */
    val PREVIEW_VIBE = longArrayOf(0, 700, 300, 700, 300, 700)

    /**
     * v2.1.15 — '0. 폰 기본 알림음' 의 시스템 소리 URI.
     * 핸드폰 기본 알림음(TYPE_NOTIFICATION), 없으면 기본 벨소리(TYPE_RINGTONE).
     */
    fun defaultToneUri(): Uri? {
        return try {
            RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
        } catch (e: Exception) { null }
    }

    /** 폰 기본 알림음을 알림 스트림(USAGE_NOTIFICATION)으로 재생 — 미리듣기·알림 공용 */
    fun playDefaultTone(ctx: Context) {
        try {
            val uri = defaultToneUri() ?: return
            val r = RingtoneManager.getRingtone(ctx.applicationContext, uri) ?: return
            try {
                r.audioAttributes = AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build()
            } catch (e1: Exception) {}
            r.play()
            /* 재생이 끝나기 전에 참조가 사라지지 않게 잠깐 붙잡아 둔다(OS 기본 알림음은 보통 1~2초) */
            DEFAULT_TONE = r
            try {
                android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                    try { if (DEFAULT_TONE === r) DEFAULT_TONE = null } catch (e2: Exception) {}
                }, 6000L)
            } catch (e3: Exception) {}
        } catch (e: Exception) {}
    }

    @Volatile private var DEFAULT_TONE: android.media.Ringtone? = null

    fun vibrate(ctx: Context, pattern: LongArray) {
        try {
            val vib: Vibrator = if (Build.VERSION.SDK_INT >= 31) {
                val vm = ctx.getSystemService(VibratorManager::class.java)
                vm?.defaultVibrator ?: return
            } else {
                @Suppress("DEPRECATION")
                (ctx.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator) ?: return
            }
            if (!vib.hasVibrator()) return
            val effect = VibrationEffect.createWaveform(pattern, -1)
            when {
                Build.VERSION.SDK_INT >= 33 -> {
                    // v2.1.7 — 삼성 One UI(Android 13+)에서 알림 진동으로 확실히 울리도록
                    // 알림 용도(USAGE_NOTIFICATION) 진동 속성을 함께 넘긴다.
                    val vAttrs = VibrationAttributes.Builder()
                        .setUsage(VibrationAttributes.USAGE_NOTIFICATION)
                        .build()
                    vib.vibrate(effect, vAttrs)
                }
                Build.VERSION.SDK_INT >= 26 -> {
                    // API 26~32 — 알림 용도 AudioAttributes 와 함께
                    val aAttrs = AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                    @Suppress("DEPRECATION")
                    vib.vibrate(effect, aAttrs)
                }
                else -> vib.vibrate(effect)
            }
        } catch (e: Exception) {
            // 진동을 못 내도 알림은 그대로
        }
    }

    /** 설정 화면 미리듣기 — 웹앱처럼 벨소리 모드와 상관없이 그 소리를 바로 들려준다
     *  21~30번은 내장 음성 파일(res/raw/v21~v30.mp3)을 알림 스트림으로 바로 재생한다(VoiceAlert).
     *  v2.1.15 — 0 이면 폰 기본 알림음(TYPE_NOTIFICATION)을 재생. 미리듣기 진동은 웹이
     *  HnNative.vibratePattern → vibrate() 로 직접 운다(구형 WebView 의 navigator.vibrate 무시를 피하고,
     *  여기서 또 울려 두 번 울리지 않게 한다). */
    fun preview(ctx: Context, id: Int) {
        if (id == 0) { playDefaultTone(ctx); return }
        val v = id.coerceIn(1, 30)
        when {
            VoiceAlert.isVoice(v) -> VoiceAlert.speak(ctx, VoiceText.preview(v), v)
            v == 10 -> { /* 진동만 — 웹 vibratePattern 이 울린다 */ }
            else -> SoundSynth.play(ctx, v)
        }
    }

    private fun channelVibrates(ctx: Context): Boolean {
        return try {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            val ch = nm?.getNotificationChannel(Notifier.CH_DISPATCH)
            ch != null && ch.shouldVibrate()
        } catch (e: Exception) { true }
    }

    /** 새 배차·공지가 왔을 때 — 벨소리 모드면 고른 알림음, 진동 모드면 진동, 무음이면 조용히
     *  `speech` 는 21~30번(한국어 음성 안내)에서 내장 mp3 재생이 실패했을 때만 TTS 로 읽을 문장이다.
     *  v2.1.15 — id 0 이면 폰 기본 알림음(TYPE_NOTIFICATION, 없으면 TYPE_RINGTONE)을 울린다. */
    fun alert(ctx: Context, id: Int, speech: String = "") {
        val am = ctx.getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        val mode = am?.ringerMode ?: AudioManager.RINGER_MODE_NORMAL
        val isDefault = (id == 0)
        val v = if (isDefault) 0 else id.coerceIn(1, 30)
        when (mode) {
            AudioManager.RINGER_MODE_NORMAL -> {
                // v2.1.6 — 알림음이 울릴 때(벨소리 모드) 진동도 0.7초 × 3회(쉼 0.3초) 함께
                vibrate(ctx, LONG_VIBE)
                if (isDefault) { playDefaultTone(ctx); return }
                when {
                    // '진동만' — 위의 진동 패턴(0.7초 × 3회) 하나로 끝(소리 없음)
                    v == 10 -> {}
                    // 21~30번 — 내장 3초 알람 mp3(res/raw/v21~v30.mp3)를 알림 스트림으로 바로 재생
                    VoiceAlert.isVoice(v) -> VoiceAlert.speak(ctx, if (speech.isBlank()) "배차 알림입니다" else speech, v)
                    else -> SoundSynth.play(ctx, v)
                }
            }
            AudioManager.RINGER_MODE_VIBRATE -> {
                // 진동 모드 — 소리 없이 0.7초 × 3회(쉼 0.3초). 채널 진동과 겹쳐도 이 패턴이 느껴지게 한다.
                vibrate(ctx, LONG_VIBE)
            }
            else -> {
                // RINGER_MODE_SILENT — 소리·진동 없이 알림만 남긴다
            }
        }
    }
}
