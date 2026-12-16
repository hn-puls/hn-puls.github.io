package io.github.hn_puls.app

import android.app.NotificationManager
import android.content.Context
import android.media.AudioManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager

/** 폰의 벨소리/진동/무음 모드에 맞춰 소리·진동을 낸다 (웹앱 규칙 그대로) */
object SoundAlert {
    private val SHORT_VIBE = longArrayOf(0, 200, 100, 200)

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
            vib.vibrate(VibrationEffect.createWaveform(pattern, -1))
        } catch (e: Exception) {
            // 진동을 못 내도 알림은 그대로
        }
    }

    /** 설정 화면 미리듣기 — 웹앱처럼 벨소리 모드와 상관없이 그 소리를 바로 들려준다
     *  21~30번은 내장 음성 파일(res/raw/v21~v30.mp3)을 알림 스트림으로 바로 재생한다(VoiceAlert). */
    fun preview(ctx: Context, id: Int) {
        val v = id.coerceIn(1, 30)
        when {
            VoiceAlert.isVoice(v) -> VoiceAlert.speak(ctx, VoiceText.preview(v), v)
            v == 10 -> vibrate(ctx, SHORT_VIBE)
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
                when {
                    // '진동만' — 채널 진동이 꺼져 있을 때만 직접 진동
                    v == 10 -> if (!channelVibrates(ctx)) vibrate(ctx, SHORT_VIBE)
                    // 21~30번 — 내장 음성 파일을 알림 스트림으로 바로 재생한다(실패 시에만 TTS·고유 멜로디)
                    VoiceAlert.isVoice(v) -> VoiceAlert.speak(ctx, if (speech.isBlank()) "배차 알림입니다" else speech, v)
                    else -> SoundSynth.play(ctx, v)
                }
            }
            AudioManager.RINGER_MODE_VIBRATE -> {
                // 채널에 진동 패턴이 있어 시스템이 진동시킨다. 혹시 채널 진동이 꺼졌으면 직접 울린다.
                if (!channelVibrates(ctx)) vibrate(ctx, longArrayOf(0, 300, 150, 300))
            }
            else -> {
                // RINGER_MODE_SILENT — 소리·진동 없이 알림만 남긴다
            }
        }
    }
}
