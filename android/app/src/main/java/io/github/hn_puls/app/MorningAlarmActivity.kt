package io.github.hn_puls.app

import android.app.Activity
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.WindowManager
import android.widget.TextView
import java.time.ZonedDateTime

/**
 * ⏰ 3329 박대리 기상 알람 전체화면 (v2.1.15)
 *  - 잠금 화면 위에 뜨고 화면을 켠다. 큰 시각 + 큰 「알람 해제」 버튼.
 *  - 해제를 누르면 MorningAlarmService 를 멈추고 화면을 닫는다.
 */
class MorningAlarmActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try {
            if (Build.VERSION.SDK_INT >= 27) {
                setShowWhenLocked(true)
                setTurnScreenOn(true)
            } else {
                @Suppress("DEPRECATION")
                window.addFlags(
                    WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                        WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
                )
            }
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        } catch (e: Exception) {}
        setContentView(R.layout.activity_morning)
        val p = Prefs.get(this)
        val min = p.getInt(Prefs.KEY_MORNING_PMIN, -1)
        val isTest = p.getBoolean(Prefs.KEY_MORNING_TEST, false)
        val now = ZonedDateTime.now(Prefs.KST)
        val nowHm = (if (now.hour < 10) "0" else "") + now.hour + ":" + (if (now.minute < 10) "0" else "") + now.minute
        val time = if (isTest) nowHm else if (min >= 0) MorningAlarmRule.hhmm(min) else nowHm
        findViewById<TextView>(R.id.morningTime).text = time
        val reason = p.getString(Prefs.KEY_MORNING_PREASON, "").orEmpty()
        findViewById<TextView>(R.id.morningReason).text =
            if (isTest) "3329 박대리 기상 알람 · 10초 테스트"
            else "3329 박대리 기상 알람" + (if (reason.isNotEmpty()) " · " + reason else "")
        findViewById<View>(R.id.morningDismiss).setOnClickListener {
            MorningAlarmService.dismiss(this)
            finish()
        }
    }
}
