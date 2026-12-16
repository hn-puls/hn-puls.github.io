package io.github.hn_puls.app

/**
 * 음성 알림 21~30번의 말투 표 (v2.1.2) — 안드로이드에 기대지 않는 순수 표라 단위 시험으로 고정한다.
 *
 *   21 기본 안내 · 22 간단 호출 · 23 상세 읽기 · 24 다정한 안내 · 25 천천히 또박또박
 *   26 빠르고 경쾌하게 · 27 차분한 낮은 톤 · 28 띵동 + 음성 · 29 2회 반복 · 30 긴급 벨 + 음성
 *
 * v2.1.2 에서 고친 것 — 21~30번이 "다 똑같이 들린다"는 문제.
 *   1) 여섯 가지(21·25·26·27·28·29·30)가 **같은 문장**을 읽었고 속도 차이가 5~18% 뿐이라 폰 스피커에서는 구분되지 않았다.
 *      → 소리마다 **고유 앞멜로디**(`cue = "v21"…"v30"`)를 먼저 울린다. 목소리·속도와 상관없이 귀로 구분된다.
 *   2) 속도·높낮이 폭을 넓혔다(0.72~1.45배 · 0.60~1.30). 표 안에서 속도·높낮이가 같은 짝은 하나도 없다.
 *   3) 음성 엔진을 못 쓰는 기기에서 21~30번이 전부 11번 차임벨로 몰리던 것을, 그 소리의 멜로디를 두 번 울리는 것으로 바꿨다.
 */
data class VoiceStyle(
    val id: Int,
    val rate: Float = 1.0f,
    val pitch: Float = 1.0f,
    val cue: String = "",          // 앞멜로디 이름 — "v21"…"v30"
    val repeat: Boolean = false,   // 한 번 더 읽기
    val prefix: String = ""        // 읽기 전에 붙이는 말
)

object VoiceStyles {
    const val FIRST = 21
    const val LAST = 30

    fun isVoice(id: Int): Boolean = id in FIRST..LAST

    /** 그 소리의 앞멜로디 이름 — 모든 음성 알림이 저마다 다른 멜로디를 갖는다 */
    fun cueOf(id: Int): String = "v" + (if (isVoice(id)) id else FIRST)

    fun of(id: Int): VoiceStyle {
        val v = if (isVoice(id)) id else FIRST
        val s = when (v) {
            22 -> VoiceStyle(22, rate = 1.15f, pitch = 1.15f)               // 간단 호출 — 빠르고 밝게
            23 -> VoiceStyle(23, rate = 0.98f)                              // 상세 읽기 — 또박또박
            24 -> VoiceStyle(24, rate = 0.95f, pitch = 1.25f)               // 다정한 안내 — 조금 높고 부드럽게
            25 -> VoiceStyle(25, rate = 0.72f, pitch = 0.95f)               // 천천히 또박또박
            26 -> VoiceStyle(26, rate = 1.45f, pitch = 1.20f)               // 빠르고 경쾌하게
            27 -> VoiceStyle(27, rate = 0.88f, pitch = 0.60f)               // 차분한 낮은 톤
            28 -> VoiceStyle(28, pitch = 1.05f)                             // 띵동 + 음성
            29 -> VoiceStyle(29, rate = 0.92f, repeat = true)               // 2회 반복
            30 -> VoiceStyle(30, rate = 1.10f, pitch = 1.30f, prefix = "확인 필요. ")  // 긴급 벨 + 음성
            else -> VoiceStyle(FIRST)                                       // 21 기본 안내
        }
        return s.copy(cue = cueOf(v))
    }
}
