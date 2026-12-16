package io.github.hn_puls.app

/**
 * 음성 알림 21~30번의 말투 표 (v2.1.0) — 안드로이드에 기대지 않는 순수 표라 단위 시험으로 고정한다.
 *
 *   21 기본 안내 · 22 간단 호출 · 23 상세 읽기 · 24 다정한 안내 · 25 천천히 또박또박
 *   26 빠르고 경쾌하게 · 27 차분한 낮은 톤 · 28 띵동 + 음성 · 29 2회 반복 · 30 긴급 벨 + 음성
 */
data class VoiceStyle(
    val id: Int,
    val rate: Float = 1.0f,
    val pitch: Float = 1.0f,
    val cue: String = "",          // "" | "ding" | "warn"
    val repeat: Boolean = false,   // 한 번 더 읽기
    val prefix: String = ""        // 읽기 전에 붙이는 말
)

object VoiceStyles {
    const val FIRST = 21
    const val LAST = 30

    fun isVoice(id: Int): Boolean = id in FIRST..LAST

    fun of(id: Int): VoiceStyle = when (id) {
        22 -> VoiceStyle(22, rate = 1.05f)                                   // 간단 호출
        23 -> VoiceStyle(23)                                                 // 상세 읽기
        24 -> VoiceStyle(24, pitch = 1.08f)                                  // 다정한 안내
        25 -> VoiceStyle(25, rate = 0.82f)                                   // 천천히 또박또박
        26 -> VoiceStyle(26, rate = 1.18f, pitch = 1.08f)                    // 빠르고 경쾌하게
        27 -> VoiceStyle(27, rate = 0.95f, pitch = 0.82f)                    // 차분한 낮은 톤
        28 -> VoiceStyle(28, cue = "ding")                                   // 띵동 + 음성
        29 -> VoiceStyle(29, repeat = true)                                  // 2회 반복
        30 -> VoiceStyle(30, cue = "warn", prefix = "확인 필요. ")           // 긴급 벨 + 음성
        else -> VoiceStyle(FIRST)                                            // 21 기본 안내
    }
}
