package io.github.hn_puls.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.media.AudioAttributes
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat

/** 정식 안드로이드 알림 — 삼성 One UI 헤드업 팝업까지 뜨는 채널 설정 */
object Notifier {
    // v2.1.7 — 기존 기기에 이미 만들어진 채널(v2)은 진동 패턴을 바꿔도 반영되지 않으므로 새 채널 ID(v3)로 만든다.
    const val CH_DISPATCH = "hn_puls_dispatch_v3"
    private const val LEGACY_CH_DISPATCH = "hn_puls_dispatch_v2"
    const val CH_SERVICE = "hn_puls_service"
    const val CH_ALARM = "hn_puls_alarm_v1"       // v2.1.15 — 3329 박대리 기상 알람(전체화면·소리 반복)
    const val SERVICE_NOTIF_ID = 7101
    const val NET_NOTIF_ID = 7102          // v2.1.13 연결 끊김 경고 알림(같은 ID 로 하나만 유지)

    /** v2.1.6 — 짧은 울림 패턴 → 0.7초 × 3회(쉼 0.3초) */
    private val VIBE_PATTERN = longArrayOf(0, 700, 300, 700, 300, 700)

    fun ensureChannels(ctx: Context) {
        /* v2.1.15 — 알림음 '0. 폰 기본 알림음' 은 SoundAlert.alert 가 RingtoneManager.getDefaultUri(TYPE_NOTIFICATION)
           (없으면 TYPE_RINGTONE)로 재생한다. 이 채널은 무음 리소스라 기본음과 겹치지 않는다. */
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        if (Build.VERSION.SDK_INT >= 26) {
            // ── 배차·공지 알림: IMPORTANCE_HIGH + 소리(무음 리소스, 실제 소리는 AudioTrack 합성) + 진동 패턴
            //    One UI 에서 채널 소리/진동이 꺼진 것으로 보이면 헤드업 팝업을 막으므로, 소리 URI 와 진동 패턴을
            //    반드시 채널에 넣어 둔다. 실제 사용자 선택 알림음은 SoundSynth(AudioTrack) 가 따로 재생한다.
            val dispatch = NotificationChannel(CH_DISPATCH, "배차 알림", NotificationManager.IMPORTANCE_HIGH)
            dispatch.description = "오늘 배차 추가와 공지사항 알림"
            dispatch.lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            dispatch.enableVibration(true)
            dispatch.vibrationPattern = VIBE_PATTERN
            dispatch.enableLights(true)
            dispatch.lightColor = Color.rgb(30, 99, 214)
            dispatch.setShowBadge(true)
            val silentUri = Uri.parse("android.resource://" + ctx.packageName + "/" + R.raw.hn_silent)
            val attrs = AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build()
            dispatch.setSound(silentUri, attrs)
            nm.createNotificationChannel(dispatch)
            // 새 채널이 만들어지면 예전 채널(v2)은 지워 설정 화면에 중복으로 남지 않게 한다
            try { nm.deleteNotificationChannel(LEGACY_CH_DISPATCH) } catch (e: Exception) {}

            // ── 상시 대기 서비스 알림: 조용히 접힌 최소 중요도
            val svc = NotificationChannel(CH_SERVICE, "배차 알림 대기", NotificationManager.IMPORTANCE_MIN)
            svc.description = "앱을 닫아도 배차를 감시하는 동안 조용히 표시됩니다"
            svc.setShowBadge(false)
            svc.enableVibration(false)
            svc.enableLights(false)
            svc.setSound(null, null)
            svc.lockscreenVisibility = Notification.VISIBILITY_SECRET
            nm.createNotificationChannel(svc)

            // ── 3329 기상 알람(대리 전용): IMPORTANCE_HIGH + 무음 리소스(실제 소리·진동은 MorningAlarmService 가 반복 재생)
            val alarm = NotificationChannel(CH_ALARM, "기상 알람", NotificationManager.IMPORTANCE_HIGH)
            alarm.description = "3329 박대리 전용 기상 알람"
            alarm.lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            alarm.enableVibration(true)
            alarm.vibrationPattern = VIBE_PATTERN
            alarm.enableLights(true)
            alarm.lightColor = Color.rgb(30, 99, 214)
            alarm.setShowBadge(true)
            alarm.setSound(silentUri, attrs)
            nm.createNotificationChannel(alarm)
        }
    }

    /**
     * 알림 왼쪽 큰 원(large icon)에 이 앱의 런처 아이콘을 넣는다 (v2.1.10)
     *
     * 넣지 않으면 안드로이드가 **작은 아이콘(종)** 을 회색 원 위에 얹어 보여 준다. `AppIcon.large` 가
     * 아이콘을 비트맵으로 만들어 주고, 그것이 실패하면(메모리 부족 등) 큰 아이콘 없이 알림을 그대로 띄운다.
     * 큰 원은 비트맵만 받으므로(`setSmallIcon` 은 단색 실루엣 규격) 앱 아이콘은 여기에만 넣는다.
     */
    private fun NotificationCompat.Builder.largeAppIcon(ctx: Context): NotificationCompat.Builder {
        AppIcon.large(ctx)?.let { setLargeIcon(it) }
        return this
    }

    private fun contentIntent(ctx: Context, id: Int): PendingIntent {
        val i = Intent(ctx, MainActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            putExtra("fromNotification", true)
        }
        return PendingIntent.getActivity(
            ctx, id, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun nextId(ctx: Context): Int {
        val p = Prefs.get(ctx)
        var n = p.getInt(Prefs.KEY_NID, 1000) + 1
        if (n > 2_000_000_000) n = 1001
        p.edit().putInt(Prefs.KEY_NID, n).apply()
        return n
    }

    fun postDispatch(ctx: Context, title: String, body: String) {
        ensureChannels(ctx)
        val id = nextId(ctx)
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setOnlyAlertOnce(false)
            .setContentIntent(contentIntent(ctx, id))
            .build()
        n.flags = n.flags or Notification.FLAG_SHOW_LIGHTS
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(id, n)
    }

    /** ⏰ 구간별 출발 미리 알림 — `[3329호 10분 전] 09:10 김금숙` / `주공 2차 → 우체국`
     *  배차 추가 알림과 같은 채널·같은 진동을 쓰되, 건별 고유 ID 로 알림창에 각각 남긴다. */
    fun postReminder(ctx: Context, title: String, body: String, notifId: Int = -1) {
        ensureChannels(ctx)
        val id = if (notifId > 0) notifId else nextId(ctx)
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setOnlyAlertOnce(false)
            .setContentIntent(contentIntent(ctx, id))
            .build()
        n.flags = n.flags or Notification.FLAG_SHOW_LIGHTS
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(id, n)
    }

    /** ↩ 차량 복귀 출발 — 「[3329 복귀] 18:40 복귀 출발」 (v2.1.5)
     *  배차 미리 알림과 같은 채널·진동을 쓰고 건별 고유 ID 라서 알림창에 차마다 따로 남는다. */
    fun postReturn(ctx: Context, title: String, body: String) {
        ensureChannels(ctx)
        val id = nextId(ctx)
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setOnlyAlertOnce(false)
            .setContentIntent(contentIntent(ctx, id))
            .build()
        n.flags = n.flags or Notification.FLAG_SHOW_LIGHTS
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(id, n)
    }

    /** 🔔 배차 취소 변동 — 「[3329] 박찬영 취소」 / 「09:00 평동 → 복지관 배차가 취소되었습니다」 (v2.1.9)
     *  새 배차와 같은 채널·진동(0.7초 × 3회)·헤드업을 쓰고 건별 고유 ID 로 알림창에 따로 남는다. */
    fun postCancel(ctx: Context, title: String, body: String) {
        ensureChannels(ctx)
        val id = nextId(ctx)
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setOnlyAlertOnce(false)
            .setContentIntent(contentIntent(ctx, id))
            .build()
        n.flags = n.flags or Notification.FLAG_SHOW_LIGHTS
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(id, n)
    }

    fun postNotice(ctx: Context, text: String) {
        ensureChannels(ctx)
        val id = nextId(ctx)
        /* v2.1.15 — 서버 증시 하락 알림(📉 코스피 … / 📉 간밤 미국장 …)은 '📢 공지사항' 이 아니라 전용 제목으로 */
        val tb = NoticeRule.titleBody(text)
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(tb.first)
            .setContentText(tb.second)
            .setStyle(NotificationCompat.BigTextStyle().bigText(tb.second))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setOnlyAlertOnce(false)
            .setContentIntent(contentIntent(ctx, id))
            .build()
        n.flags = n.flags or Notification.FLAG_SHOW_LIGHTS
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(id, n)
    }

    /** ⚠ 연결 끊김 경고 (v2.1.13) — 「서버 연결 끊김 · 마지막 수신 12-18 09:17 (3분 전)」
     *  같은 NET_NOTIF_ID 로 하나만 유지하고, 연결이 돌아오면 cancelNet 으로 지운다(복구 시 자동 해제). */
    fun postNetDown(ctx: Context, lastText: String, detail: String = "") {
        ensureChannels(ctx)
        val body = (if (detail.isNotEmpty()) detail + " · " else "") + lastText +
            " — 최신 배차표를 받지 못하고 있습니다"
        val n = NotificationCompat.Builder(ctx, CH_DISPATCH)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle("⚠ 서버 연결 끊김")
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_ERROR)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setVibrate(VIBE_PATTERN)
            .setDefaults(NotificationCompat.DEFAULT_VIBRATE)
            .setAutoCancel(true)
            .setOnlyAlertOnce(false)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setContentIntent(contentIntent(ctx, NET_NOTIF_ID))
            .build()
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm?.notify(NET_NOTIF_ID, n)
    }

    /** 연결이 다시 되면 경고 알림을 지운다(복구 시 자동 해제) */
    fun cancelNet(ctx: Context) {
        try {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm?.cancel(NET_NOTIF_ID)
        } catch (e: Exception) {}
    }

    /** ⏰ 3329 박대리 기상 알람 알림 (v2.1.15 · v2.1.16 테스트 문구 · v2.1.17 5분 간격 반복/전체해제 문구) — 고우선순위 · 전체화면 유도 · 「알람 해제」 액션 버튼.
     *  소리·진동은 MorningAlarmService 가 직접 반복 재생한다(이 채널은 무음). */
    fun alarmNotification(ctx: Context): Notification {
        ensureChannels(ctx)
        val p = Prefs.get(ctx)
        val cfg = Prefs.morningConfig(p)
        val isTest = p.getBoolean(Prefs.KEY_MORNING_TEST, false)
        /* v2.1.18 — 요일별 알람이면 그 알람의 시각·요일 문구를 쓴다(정규 알람 PMIN/PREASON 은 그대로) */
        val isCust = !isTest && p.getBoolean(Prefs.KEY_MORNING_CUST, false)
        val min = if (isCust) p.getInt(Prefs.KEY_MORNING_CMIN, -1) else p.getInt(Prefs.KEY_MORNING_PMIN, -1)
        val time = if (min >= 0) MorningAlarmRule.hhmm(min) else "--:--"
        val reason = if (isCust) p.getString(Prefs.KEY_MORNING_CREASON, "").orEmpty()
            else p.getString(Prefs.KEY_MORNING_PREASON, "").orEmpty()
        val follow = if (isTest) 0 else p.getInt(Prefs.KEY_MORNING_FOLLOW, 0)
        val title = if (isTest) "⏰ 3329 기상 알람 테스트"
        else if (follow > 0) "⏰ 3329 기상 알람 (+${follow}분)"
        else "⏰ $time 3329 기상 알람"
        val body = if (isTest) "3329 박대리 기상 알람 테스트 — 알람 해제를 누르면 멈춥니다 · 전체해제는 오늘 남은 알람까지 끕니다"
        else if (follow > 0) "3329 박대리 기상 알람 +${follow}분 슬롯 — 알람 해제는 지금 알람만, 전체해제는 오늘 남은 알람까지 끕니다"
        else "3329 박대리 기상 알람" + (if (reason.isNotEmpty()) " · " + reason else "") +
            " — ${cfg.intervalMin}분 간격 ${cfg.durationMin}분 반복 · 알람 해제는 지금 알람만, 전체해제는 오늘 남은 알람까지"
        val dismiss = PendingIntent.getService(
            ctx, 7203,
            Intent(ctx, MorningAlarmService::class.java).setAction(MorningAlarmService.ACTION_DISMISS),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        /* v103 「모두 끄기」 → v2.1.17 「전체해제」 — 지금 알람 정지 + 오늘 남은 반복 슬롯까지 취소 */
        val dismissAll = PendingIntent.getService(
            ctx, 7206,
            Intent(ctx, MorningAlarmService::class.java).setAction(MorningAlarmService.ACTION_DISMISS_ALL),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val full = PendingIntent.getActivity(
            ctx, 7204,
            Intent(ctx, MorningAlarmActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val n = NotificationCompat.Builder(ctx, CH_ALARM)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setColor(ContextCompat.getColor(ctx, R.color.brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setAutoCancel(false)
            .setOnlyAlertOnce(true)
            .setWhen(System.currentTimeMillis())
            .setShowWhen(true)
            .setContentIntent(full)
            .setFullScreenIntent(full, true)
            .addAction(0, "알람 해제", dismiss)
            .addAction(0, "전체해제", dismissAll)
            .build()
        return n
    }

    fun serviceNotification(ctx: Context, sleeping: Boolean = false): Notification {
        ensureChannels(ctx)
        val txt = if (sleeping) "절전 중 · 평일 09:00~18:00 밖·주말·공휴일" else "배차 알림 대기 중"
        return NotificationCompat.Builder(ctx, CH_SERVICE)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .largeAppIcon(ctx)
            .setContentTitle(ctx.getString(R.string.app_name))
            .setContentText(txt)
            .setPriority(NotificationCompat.PRIORITY_MIN)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setVisibility(NotificationCompat.VISIBILITY_SECRET)
            .setOngoing(true)
            .setSilent(true)
            .setShowWhen(false)
            .setOnlyAlertOnce(true)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .setContentIntent(contentIntent(ctx, SERVICE_NOTIF_ID))
            .build()
    }
}
