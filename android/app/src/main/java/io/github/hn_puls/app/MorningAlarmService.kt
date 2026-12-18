package io.github.hn_puls.app

import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.content.res.AssetFileDescriptor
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
 * ⏰ 3329 박대리 기상 알람 소리·진동 (v2.1.15 · v2.1.16 알람음 선택·10초 테스트)
 *
 *  · 알람 시각이 되면 Foreground Service 로 떠서 고우선순위 전체화면 알림(「알람 해제」 버튼)을 띄운다.
 *  · 선택한 기상 알람음(ds.morning.snd.v1 · Prefs.KEY_MORNING_SND)으로 **반복 재생** + 진동 반복 —
 *        0      → RingtoneManager.TYPE_ALARM(없으면 TYPE_NOTIFICATION → TYPE_RINGTONE) 기본 알람음
 *        1~9·11~20 → SoundAlert 와 같은 합성음(SoundSynth)을 USAGE_ALARM 스트림으로 반복
 *        10     → 진동만(소리 없음)
 *        21~30  → 내장 3초 알람 mp3(res/raw/v21~v30)를 USAGE_ALARM 스트림으로 반복
 *  · 사용자가 「알람 해제」를 누르거나 최대 60분이 지나면 멈춘다.
 *  · 알림 권한 없는 폰(알림 미허용)이라도 소리·진동은 그대로 울린다.
 */
class MorningAlarmService : Service() {

    companion object {
        const val ACTION_START = "io.github.hn_puls.app.action.MORNING_START"
        const val ACTION_DISMISS = "io.github.hn_puls.app.action.MORNING_DISMISS"
        const val EXTRA_TEST = "morning_test"
        const val ALARM_ID = 7202
        const val MAX_RING_MS = 60 * 60 * 1000L      // 최대 1시간(60분) 울린다
        @Volatile var ringing = false

        fun start(ctx: Context, test: Boolean = false) {
            val i = Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_START)
            if (test) i.putExtra(EXTRA_TEST, true)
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
    private var pcmLoop: SoundSynth.PcmLoop? = null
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
        val isTest = intent?.getBooleanExtra(EXTRA_TEST, false) == true
        if (!MorningAlarmRule.isDaeri(role) || (!isTest && !p.getBoolean(Prefs.KEY_MORNING_ON, true))) {
            stopRinging()
            return START_NOT_STICKY
        }
        /* 알림·전체화면 문구가 테스트인지 구분하도록 표시해 둔다 */
        try { p.edit().putBoolean(Prefs.KEY_MORNING_TEST, isTest).apply() } catch (e0: Exception) {}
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

    /** 선택한 기상 알람음으로 반복 재생을 시작한다 — 실패하면 기본 알람음으로 내려간다 (v2.1.16) */
    private fun startSound() {
        val snd = Prefs.morningSoundId(this)
        if (snd == 10) { releasePlayer(); return }          /* 10 = 진동만(소리 없음) */
        if (snd in 1..30) {
            if (startChosenSound(snd)) return
            releasePlayer()
        }
        startDefaultAlarmSound()
    }

    /** 1~9·11~20 = 합성음(SoundSynth) · 21~30 = 내장 3초 알람 mp3 — 모두 USAGE_ALARM 으로 반복 */
    private fun startChosenSound(id: Int): Boolean {
        if (id in 21..30) return startRawAlarmClip(id)
        return try {
            val (samples, _) = SoundSynth.render(id)
            val loop = SoundSynth.playLoop(this, samples, AudioAttributes.USAGE_ALARM) ?: return false
            pcmLoop = loop
            true
        } catch (e: Exception) { false }
    }

    /** res/raw/v21~v30.mp3 매핑 — 21~30번 알림음(부드러운 3초 알람) */
    private fun rawClipOf(id: Int): Int = when (id) {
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

    /** 21~30번 내장 mp3 를 MediaPlayer 로 알람 스트림(USAGE_ALARM) 반복 재생 */
    private fun startRawAlarmClip(id: Int): Boolean {
        val resId = rawClipOf(id)
        if (resId == 0) return false
        var mp: MediaPlayer? = null
        var afd: AssetFileDescriptor? = null
        return try {
            afd = resources.openRawResourceFd(resId) ?: return false
            val p = MediaPlayer()
            mp = p
            p.setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build()
            )
            p.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
            try { afd.close() } catch (e1: Exception) {}
            afd = null
            p.isLooping = true
            p.setVolume(1f, 1f)
            p.prepare()
            p.start()
            player = p
            true
        } catch (e: Exception) {
            try { afd?.close() } catch (e2: Exception) {}
            try { mp?.release() } catch (e3: Exception) {}
            false
        }
    }

    /** 0번(폰 기본 알람음) — RingtoneManager.TYPE_ALARM(없으면 TYPE_NOTIFICATION → TYPE_RINGTONE) MediaPlayer 반복 */
    private fun startDefaultAlarmSound() {
        try {
            val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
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
                ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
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
        try { pcmLoop?.stop() } catch (e0: Exception) {}
        pcmLoop = null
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
        try { Prefs.get(this).edit().putBoolean(Prefs.KEY_MORNING_TEST, false).apply() } catch (eT: Exception) {}
        try { stopForeground(true) } catch (e: Exception) {}
        try { stopSelf() } catch (e: Exception) {}
        /* 알람을 해제했으면 오늘 알람은 지난 것이니 다음 켜지는 날을 다시 잡아 둔다 */
        try { MorningAlarmManager.reschedule(applicationContext) } catch (e: Exception) {}
    }

    override fun onDestroy() {
        handler.removeCallbacks(stopRun)
        releasePlayer()
        try { Prefs.get(this).edit().putBoolean(Prefs.KEY_MORNING_TEST, false).apply() } catch (eT: Exception) {}
        try { ringtone?.stop() } catch (e: Exception) {}
        ringtone = null
        releaseVibe()
        try { if (wake?.isHeld == true) wake?.release() } catch (e: Exception) {}
        wake = null
        ringing = false
        super.onDestroy()
    }
}
