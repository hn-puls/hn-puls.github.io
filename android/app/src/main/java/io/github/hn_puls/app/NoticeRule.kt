package io.github.hn_puls.app

/**
 * 🔔 공지 통로(notice) 알림 제목 규칙 (v2.1.15)
 *
 * 서버(Apps Script v44/v45)는 `대리` + `devk=apk` 의 `?action=notice` 에만 증시 하락 알림을
 * 공지 글 모양으로 내려 준다 —
 *   「📉 코스피 -1.32% 하락 · 전일 종가 대비 · 1% 하락 기준 도달」
 *   「📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18% · 12/17(목) 미국장 마감 · 전일 종가 대비」
 * 그 글은 제목이 `📢 공지사항` 이 아니라 **`📉 증시 하락`** 으로 떠야 깔끔하다.
 */
object NoticeRule {
    const val TITLE_NOTICE = "📢 공지사항"
    const val TITLE_MARKET = "📉 증시 하락"

    /** 서버 증시 알림 글인가 — '📉 코스피 …' · '📉 코스닥 …' · '📉 간밤 미국장 …' */
    fun isMarket(text: String?): Boolean {
        val t = (text ?: "").trimStart()
        if (!t.startsWith("📉")) return false
        return t.startsWith("📉 코스피") || t.startsWith("📉 코스닥") || t.startsWith("📉 간밤 미국장") ||
            t.startsWith("📉 미국장") || t.startsWith("📉 S&P") || t.startsWith("📉 나스닥")
    }

    fun title(text: String?): String = if (isMarket(text)) TITLE_MARKET else TITLE_NOTICE

    /** (제목, 본문) — 증시 알림은 제목 '📉 증시 하락' · 본문은 서버 문구 그대로 */
    fun titleBody(text: String): Pair<String, String> {
        val t = text.trim()
        if (!isMarket(t)) return TITLE_NOTICE to t
        return TITLE_MARKET to t
    }
}
