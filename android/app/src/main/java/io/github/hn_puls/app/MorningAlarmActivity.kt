package io.github.hn_puls.app

import android.app.Activity
import android.app.KeyguardManager
import android.content.Intent
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.TextView
import java.time.ZonedDateTime
import java.util.Random

/**
 * ⏰ 3329 박대리 기상 알람 전체화면 (v2.1.15 → v2.1.16 화면 꺼짐·잠금 대응 보강 → v2.1.17 반복·전체해제 랜덤 배치)
 *  - 화면이 꺼져 있어도 켜지고(FLAG_TURN_SCREEN_ON · setTurnScreenOn),
 *    잠금 화면 위에 뜨며(FLAG_SHOW_WHEN_LOCKED · setShowWhenLocked),
 *    잠금 상태면 잠금을 풀어 전체화면 알람을 보여 준다(KeyguardManager.requestDismissKeyguard).
 *  - 알람이 울리는 동안 화면을 계속 켜 둔다(FLAG_KEEP_SCREEN_ON).
 *  - 가운데 큰 시각 + 「알람 해제」(지금 울리는 알람만, 기존 크기 그대로).
 *  - 「전체해제」(오늘 남은 5분 간격 슬롯까지 모두 해제)는 실수로 누르고 다시 잠들지 않도록
 *    화면 네 모서리(좌상·우상·좌하·우하) 중 랜덤 위치에 둔다(설정 randomCorner, 기본 켜짐).
 *    모서리 랜덤을 끄면 아래 가운데에 둔다.
 */
class MorningAlarmActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try { setVolumeControlStream(AudioManager.STREAM_ALARM) } catch (e0: Exception) {}
        applyShowOnLock()
        setContentView(R.layout.activity_morning)
        val p = Prefs.get(this)
        val cfg = Prefs.morningConfig(p)
        val isTest = p.getBoolean(Prefs.KEY_MORNING_TEST, false)
        /* v2.1.18 — 요일별 알람이면 그 알람의 시각·요일을 보여 준다 */
        val isCust = !isTest && p.getBoolean(Prefs.KEY_MORNING_CUST, false)
        val min = if (isCust) p.getInt(Prefs.KEY_MORNING_CMIN, -1) else p.getInt(Prefs.KEY_MORNING_PMIN, -1)
        val now = ZonedDateTime.now(Prefs.KST)
        val nowHm = (if (now.hour < 10) "0" else "") + now.hour + ":" + (if (now.minute < 10) "0" else "") + now.minute
        val time = if (isTest) nowHm else if (min >= 0) MorningAlarmRule.hhmm(min) else nowHm
        findViewById<TextView>(R.id.morningTime).text = time
        val reason = if (isCust) p.getString(Prefs.KEY_MORNING_CREASON, "").orEmpty()
            else p.getString(Prefs.KEY_MORNING_PREASON, "").orEmpty()
        val follow = if (isTest) 0 else p.getInt(Prefs.KEY_MORNING_FOLLOW, 0)
        findViewById<TextView>(R.id.morningReason).text =
            if (isTest) "3329 박대리 기상 알람 · 테스트 알람"
            else if (follow > 0) "3329 박대리 기상 알람 · 기준 +${follow}분 알람"
            else "3329 박대리 기상 알람" + (if (reason.isNotEmpty()) " · " + reason else "")
        val note = findViewById<TextView>(R.id.morningFollowNote)
        if (note != null) note.text =
            "${cfg.intervalMin}분 간격으로 ${cfg.durationMin}분 반복 · 알람 해제: 지금 알람만 · 전체해제: 오늘 남은 알람까지"
        /* 「알람 해제」는 지금 울리는 알람만 멈춘다 — 남은 5분 간격 슬롯은 그대로 남는다 */
        findViewById<View>(R.id.morningDismiss).setOnClickListener {
            MorningAlarmService.dismiss(this)
            finish()
        }
        /* v2.1.17 「전체해제」 — 지금 알람 정지 + 오늘 남은 반복 슬롯까지 전부 취소(다음 날 정규 알람은 유지) */
        findViewById<View>(R.id.morningDismissAll).setOnClickListener {
            MorningAlarmService.dismissAll(this)
            finish()
        }
        placeDismissAll(cfg.randomCorner)
    }

    /**
     * 「전체해제」 버튼을 화면 네 모서리 중 랜덤 한 곳에 놓는다.
     *  · 매 알람 화면마다 새로 뽑는다 — 같은 자리에 계속 보이지 않아 무심코 누르기 어렵다.
     *  · randomCorner=false 면 아래 가운데(기존 자리)에 둔다.
     */
    private fun placeDismissAll(randomCorner: Boolean) {
        try {
            val btn = findViewById<View>(R.id.morningDismissAll) ?: return
            val lp = (btn.layoutParams as? FrameLayout.LayoutParams)
                ?: FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.WRAP_CONTENT,
                    Math.round(52f * resources.displayMetrics.density)
                ).also { btn.layoutParams = it }
            val gravities = intArrayOf(
                Gravity.TOP or Gravity.START,
                Gravity.TOP or Gravity.END,
                Gravity.BOTTOM or Gravity.START,
                Gravity.BOTTOM or Gravity.END
            )
            lp.gravity = if (randomCorner) gravities[Random().nextInt(gravities.size)]
                else Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            val m = Math.round((if (randomCorner) 18f else 22f) * resources.displayMetrics.density)
            lp.setMargins(m, m, m, m)
            btn.layoutParams = lp
            btn.contentDescription = if (randomCorner) "전체해제 · 오늘 남은 알람까지 모두 끄기" else "전체해제"
        } catch (e: Exception) {}
    }

    /** singleTop 으로 다시 불릴 때도 화면 켜짐·잠금 화면 위 표시를 다시 적용한다 */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        applyShowOnLock()
    }

    /**
     * 화면 꺼짐·잠금 상태에서 확실히 깨어나 전체화면으로 뜨게 한다.
     *  · Android 8.1(API 27)+ : setShowWhenLocked(true) · setTurnScreenOn(true)
     *  · 모든 버전(구형·OEM 호환) : FLAG_SHOW_WHEN_LOCKED | FLAG_TURN_SCREEN_ON | FLAG_DISMISS_KEYGUARD | FLAG_KEEP_SCREEN_ON
     *  · 잠금 중이면 KeyguardManager.requestDismissKeyguard 로 잠금을 풀어 바로 조작하게 한다(API 26+)
     */
    private fun applyShowOnLock() {
        try {
            if (Build.VERSION.SDK_INT >= 27) {
                setShowWhenLocked(true)
                setTurnScreenOn(true)
            }
            @Suppress("DEPRECATION")
            window.addFlags(
                WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                    WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON or
                    WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD or
                    WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
            )
            if (Build.VERSION.SDK_INT >= 26) {
                val km = getSystemService(KeyguardManager::class.java)
                if (km != null && km.isKeyguardLocked) {
                    @Suppress("DEPRECATION")
                    km.requestDismissKeyguard(this, null)
                }
            }
        } catch (e: Exception) {}
    }
}
