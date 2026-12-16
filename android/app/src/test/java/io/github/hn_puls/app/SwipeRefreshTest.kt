package io.github.hn_puls.app

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** 당겨서 새로고침 조건 시험 (v2.1.8) */
class SwipeRefreshTest {

    @Test fun onlyTopOfMainScreenWithoutOverlay() {
        // 맨 위 + 열린 창 없음 → 당겨서 새로고침 허용
        assertFalse(SwipeRefreshRule.shouldBlockPull(0, false))
        // 맨 위가 아니면 차단(스크롤만 한다)
        assertTrue(SwipeRefreshRule.shouldBlockPull(1, false))
        assertTrue(SwipeRefreshRule.shouldBlockPull(250, false))
        // 시트·팝업·잠금 화면이 열려 있으면 맨 위여도 차단
        assertTrue(SwipeRefreshRule.shouldBlockPull(0, true))
        assertTrue(SwipeRefreshRule.shouldBlockPull(120, true))
    }

    @Test fun guardScriptCoversAllOverlayKinds() {
        val js = SwipeRefreshRule.GUARD_JS
        // 바텀시트(설정·수정·입력 등), 배경막, 공지 팝업, 권한 팝업, 잠금 화면
        assertTrue(js.contains(".sheet:not([hidden])"))
        assertTrue(js.contains(".veil.on"))
        assertTrue(js.contains(".ntcpop:not([hidden])"))
        assertTrue(js.contains(".permask:not([hidden])"))
        assertTrue(js.contains("#lock:not([hidden])"))
        // 열림 상태가 바뀔 때만 네이티브 다리로 알린다
        assertTrue(js.contains("MutationObserver"))
        assertTrue(js.contains("HnNative.setRefreshBlocked"))
    }
}
