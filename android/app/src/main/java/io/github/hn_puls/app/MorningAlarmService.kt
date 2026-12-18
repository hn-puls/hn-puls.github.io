package io.github.hn_puls.app

import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.Ringtone
import android.media.RingtoneManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager

/**
 * ⏰ 3329 박대리 기상 알람 소리·진동 (v2.1.15)
 *
 *  · 알람 시각이 되면 Foreground Service 로 떠서 고우선순위 전체화면 알림(「알람 해제」 버튼)을 띄운다.
 *  · RingtoneManager.TYPE_ALARM 소리를 MediaPlayer 로 **반복 재생** + 진동 반복 —
 *    사용자가 「알람 해제」를 누르거나 최대 60분이 지나면 멈춘다.
 *  · 알림 권한이 없는 폰(알림 미허용)이라도 소리·진동은 그대로 울린다.
 */
class MorningAlarmService : Service() {

    companion object {
        const val ACTION_START = "io.github.hn_puls.app.action.MORNING_START"
        const val ACTION_DISMISS = "io.github.hn_puls.app.action.MORNING_DISMISS"
        const val ALARM_ID = 7202
        const val MAX_RING_MS = 60 * 60 * 1000L      // 최대 1시간(60분) 울린다
        @Volatile var ringing = false

        fun start(ctx: Context) {
            val i = Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_START)
            try {
                if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i) else ctx.startService(i)
            } catch (e: Exception) {}
        }

        fun dismiss(ctx: Context) {
            try {
                ctx.startService(Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_DISMISS))
            } catch (e: Exception) {}
        }
    }

    private var player: MediaPlayer? = null
    private var ringtone: Ringtone? = null
    private var vibrator: Vibrator? = null
    private var wake: PowerManager.WakeLock? = null
    private val handler = Handler(Looper.getMainLooper())
    private val stopRun = Runnable { stopRinging() }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Notifier.ensureChannels(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_DISMISS) {
            stopRinging()
            return START_NOT_STICKY
        }
        val p = Prefs.get(this)
        val role = p.getString(Prefs.KEY_ROLE, "").orEmpty()
        if (!MorningAlarmRule.isDaeri(role) || !p.getBoolean(Prefs.KEY_MORNING_ON, true)) {
            stopRinging()
            return START_NOT_STICKY
        }
        val notif = Notifier.alarmNotification(this)
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(ALARM_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
            } else {
                startForeground(ALARM_ID, notif)
            }
        } catch (e: Exception) {
            try { startForeground(ALARM_ID, notif) } catch (e2: Exception) {}
        }
        if (!ringing) {
            ringing = true
            startSound()
            startVibe()
            acquireWake()
            handler.removeCallbacks(stopRun)
            handler.postDelayed(stopRun, MAX_RING_MS)
        }
        return START_STICKY
    }

    private fun acquireWake() {
        try {
            val pm = getSystemService(PowerManager::class.java)
            wake = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hnpuls:morning-alarm")
            wake?.acquire(MAX_RING_MS)
        } catch (e: Exception) {}
    }

    /** RingtoneManager.TYPE_ALARM 을 MediaPlayer 로 반복 재생 — 실패하면 Ringtone 으로 폴백 */
    private fun startSound() {
        try {
            val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            if (uri != null) {
                val mp = MediaPlayer()
                mp.setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                mp.setDataSource(this, uri)
                mp.isLooping = true
                mp.setVolume(1f, 1f)
                mp.prepare()
                mp.start()
                player = mp
                return
            }
        } catch (e: Exception) {
            releasePlayer()
        }
        try {
            val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            if (uri != null) {
                val r = RingtoneManager.getRingtone(applicationContext, uri)
                if (r != null) {
                    if (Build.VERSION.SDK_INT >= 28) {
                        r.audioAttributes = AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ALARM)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                            .build()
                        try { r.isLooping = true } catch (e: Exception) {}
                    }
                    r.play()
                    ringtone = r
                }
            }
        } catch (e: Exception) {}
    }

    private fun startVibe() {
        try {
            val v: Vibrator = if (Build.VERSION.SDK_INT >= 31) {
                val vm = getSystemService(VibratorManager::class.java)
                vm?.defaultVibrator ?: return
            } else {
                @Suppress("DEPRECATION")
                (getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator) ?: return
            }
            if (!v.hasVibrator()) return
            val pattern = longArrayOf(0, 800, 500, 800, 500)
            val eff = VibrationEffect.createWaveform(pattern, 0)
            if (Build.VERSION.SDK_INT >= 33) {
                v.vibrate(eff, VibrationAttributes.Builder().setUsage(VibrationAttributes.USAGE_ALARM).build())
            } else {
                @Suppress("DEPRECATION")
                v.vibrate(
                    eff,
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
            }
            vibrator = v
        } catch (e: Exception) {}
    }

    private fun releasePlayer() {
        try { player?.stop() } catch (e: Exception) {}
        try { player?.release() } catch (e: Exception) {}
        player = null
    }

    private fun releaseVibe() {
        try { vibrator?.cancel() } catch (e: Exception) {}
        vibrator = null
    }

    /** 소리·진동을 멈추고 서비스를 끝낸다 — 알람 해제·60분 경과·역할/설정 변경 시 */
    private fun stopRinging() {
        handler.removeCallbacks(stopRun)
        releasePlayer()
        try { ringtone?.stop() } catch (e: Exception) {}
        ringtone = null
        releaseVibe()
        try { if (wake?.isHeld == true) wake?.release() } catch (e: Exception) {}
        wake = null
        ringing = false
        try { stopForeground(true) } catch (e: Exception) {}
        try { stopSelf() } catch (e: Exception) {}
        /* 알람을 해제했으면 오늘 알람은 지난 것이니 다음 켜지는 날을 다시 잡아 둔다 */
        try { MorningAlarmManager.reschedule(applicationContext) } catch (e: Exception) {}
    }

    override fun onDestroy() {
        handler.removeCallbacks(stopRun)
        releasePlayer()
        try { ringtone?.stop() } catch (e: Exception) {}
        ringtone = null
        releaseVibe()
        try { if (wake?.isHeld == true) wake?.release() } catch (e: Exception) {}
        wake = null
        ringing = false
        super.onDestroy()
    }
}
