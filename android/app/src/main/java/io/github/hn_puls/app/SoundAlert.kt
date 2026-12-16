package io.github.hn_puls.app

import android.app.NotificationManager
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioManager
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
     *  21~30번은 내장 음성 파일(res/raw/v21~v30.mp3)을 알림 스트림으로 바로 재생한다(VoiceAlert). */
    fun preview(ctx: Context, id: Int) {
        val v = id.coerceIn(1, 30)
        // v2.1.7 — 모든 번호(1~30) 미리듣기에서 실제 배차 알림과 똑같이 0.7초 × 3회 진동을 함께 울린다
        vibrate(ctx, LONG_VIBE)
        when {
            VoiceAlert.isVoice(v) -> VoiceAlert.speak(ctx, VoiceText.preview(v), v)
            v == 10 -> {}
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
     *  `speech` 는 21~30번(한국어 음성 안내)에서 내장 mp3 재생이 실패했을 때만 TTS 로 읽을 문장이다. */
    fun alert(ctx: Context, id: Int, speech: String = "") {
        val am = ctx.getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        val mode = am?.ringerMode ?: AudioManager.RINGER_MODE_NORMAL
        val v = id.coerceIn(1, 30)
        when (mode) {
            AudioManager.RINGER_MODE_NORMAL -> {
                // v2.1.6 — 알림음이 울릴 때(벨소리 모드) 진동도 0.7초 × 3회(쉼 0.3초) 함께
                vibrate(ctx, LONG_VIBE)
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
