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
 *  · 자동 종료 시간이 없다 — 사용자가 「알람 해제」·「전체해제」를 누를 때까지 소리·진동이 끝없이 반복된다 (v2.1.16 무제한).
 *  · v2.1.17 — 알람은 기준 시각부터 5분 간격(설정값)으로 1시간(설정값) 동안 슬롯별로 울린다.
 *    「알람 해제」는 지금 울리는 슬롯만 멈춘다 — 남은 간격 알람 예약은 그대로라 다음 5분 알람이 이어서 울린다.
 *    「전체해제」(ACTION_DISMISS_ALL)는 지금 알람 + 오늘 남은 반복 슬롯까지 모두 취소한다.
 *  · 시작할 때 PARTIAL_WAKE_LOCK 을 획득해 화면이 꺼진 상태에서도 CPU 가 잠들지 않게 하고,
 *    「알람 해제」·서비스 종료(onDestroy) 때 안전하게 해제한다.
 *  · 알림 권한 없는 폰(알림 미허용)이라도 소리·진동은 그대로 울린다.
 */
class MorningAlarmService : Service() {

    companion object {
        const val ACTION_START = "io.github.hn_puls.app.action.MORNING_START"
        /** 「알람 해제」 — 지금 울리는 알람만 멈춘다 (다음 5분 간격 슬롯 예약은 그대로 남는다) */
        const val ACTION_DISMISS = "io.github.hn_puls.app.action.MORNING_DISMISS"
        /** v2.1.17 「전체해제」 — 지금 알람을 멈추고 오늘 남은 반복 슬롯까지 전부 취소한다 */
        const val ACTION_DISMISS_ALL = "io.github.hn_puls.app.action.MORNING_DISMISS_ALL"
        const val EXTRA_TEST = "morning_test"
        const val ALARM_ID = 7202
        @Volatile var ringing = false

        fun start(ctx: Context, test: Boolean = false, offsetMin: Int = 0) {
            val i = Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_START)
            if (test) i.putExtra(EXTRA_TEST, true)
            if (offsetMin > 0) i.putExtra(MorningAlarmManager.EXTRA_FOLLOW, offsetMin)
            try {
                if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i) else ctx.startService(i)
            } catch (e: Exception) {}
        }

        /** 「알람 해제」 — 지금 울리는 알람만 정지 (남은 5분 간격 슬롯 유지) */
        fun dismiss(ctx: Context) {
            try {
                ctx.startService(Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_DISMISS))
            } catch (e: Exception) {}
        }

        /** v2.1.17 「전체해제」 — 지금 알람 정지 + 오늘 남은 반복 슬롯 전부 취소 */
        fun dismissAll(ctx: Context) {
            try {
                ctx.startService(Intent(ctx, MorningAlarmService::class.java).setAction(ACTION_DISMISS_ALL))
            } catch (e: Exception) {}
        }
    }

    private var player: MediaPlayer? = null
    private var ringtone: Ringtone? = null
    private var pcmLoop: SoundSynth.PcmLoop? = null
    private var vibrator: Vibrator? = null
    private var wake: PowerManager.WakeLock? = null
    private val handler = Handler(Looper.getMainLooper())
    /* Ringtone 폴백 경로(API 28 미만 등 반복 재생을 못 하는 경우)도 「알람 해제」까지 끊기지 않게 다시 재생한다 */
    private val ringRepeat = object : Runnable {
        override fun run() {
            if (!ringing) return
            val r = ringtone ?: return
            try { if (!r.isPlaying()) r.play() } catch (e: Exception) {}
            handler.postDelayed(this, 4000L)
        }
    }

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
        if (intent?.action == ACTION_DISMISS_ALL) {
            /* v2.1.17 「전체해제」 — 오늘 남은 반복 슬롯까지 취소하고 다음 날 정규 알람은 그대로 잡아 둔다 */
            try { MorningAlarmManager.cancelTodayMorningAlarms(this) } catch (e: Exception) {}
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
        /* 알림·전체화면 문구가 테스트인지 · 반복 슬롯이면 기준 시각부터 몇 분 뒤인지 구분하도록 표시해 둔다 */
        val followMin = if (isTest) 0 else (intent?.getIntExtra(MorningAlarmManager.EXTRA_FOLLOW, 0) ?: 0)
        try {
            p.edit()
                .putBoolean(Prefs.KEY_MORNING_TEST, isTest)
                .putInt(Prefs.KEY_MORNING_FOLLOW, followMin)
                .apply()
            /* v2.1.18 — 테스트 알람은 요일별 알람 표시를 지운다(정규 요일별 알람은 Receiver 가 true 로 둔다) */
            if (isTest) p.edit().putBoolean(Prefs.KEY_MORNING_CUST, false).apply()
        } catch (e0: Exception) {}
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
            acquireWake()
            startSound()
            startVibe()
            if (ringtone != null) {
                handler.removeCallbacks(ringRepeat)
                handler.postDelayed(ringRepeat, 4000L)
            }
        }
        return START_STICKY
    }

    /** 화면이 꺼져 있어도 소리·진동이 끊기지 않도록 알람 시작부터 「알람 해제」까지 CPU 를 깨워 둔다(시간 제한 없음) */
    private fun acquireWake() {
        try {
            val pm = getSystemService(PowerManager::class.java) ?: return
            val w = wake ?: pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hnpuls:morning-alarm").also {
                try { it.setReferenceCounted(false) } catch (e0: Exception) {}
            }
            wake = w
            if (!w.isHeld) w.acquire()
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

    /** 소리·진동을 멈추고 서비스를 끝낸다 — 「알람 해제」·역할/설정 변경 시 (자동 종료 없음) */
    private fun stopRinging() {
        handler.removeCallbacks(ringRepeat)
        releasePlayer()
        try { ringtone?.stop() } catch (e: Exception) {}
        ringtone = null
        releaseVibe()
        try { if (wake?.isHeld == true) wake?.release() } catch (e: Exception) {}
        wake = null
        ringing = false
        try {
            Prefs.get(this).edit()
                .putBoolean(Prefs.KEY_MORNING_TEST, false)
                .putInt(Prefs.KEY_MORNING_FOLLOW, 0)
                .putBoolean(Prefs.KEY_MORNING_CUST, false)
                .apply()
        } catch (eT: Exception) {}
        try { stopForeground(true) } catch (e: Exception) {}
        try { stopSelf() } catch (e: Exception) {}
        /* 「알람 해제」는 지금 알람만 멈춘다 — 오늘 남은 5분 간격 슬롯(REQ_SLOT_BASE+번호)은 여기서 건드리지 않고 그대로 둔다. */
    }

    override fun onDestroy() {
        handler.removeCallbacks(ringRepeat)
        releasePlayer()
        try {
            Prefs.get(this).edit()
                .putBoolean(Prefs.KEY_MORNING_TEST, false)
                .putInt(Prefs.KEY_MORNING_FOLLOW, 0)
                .putBoolean(Prefs.KEY_MORNING_CUST, false)
                .apply()
        } catch (eT: Exception) {}
        try { ringtone?.stop() } catch (e: Exception) {}
        ringtone = null
        releaseVibe()
        try { if (wake?.isHeld == true) wake?.release() } catch (e: Exception) {}
        wake = null
        ringing = false
        super.onDestroy()
    }
}
