package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 🔔 알림 왼쪽 큰 원 아이콘 변환 시험 (v2.1.10)
 *
 * `AppIcon` 은 안드로이드 `Bitmap`·`Canvas` 를 쓰므로 이 JVM 시험에서는 그릴 수 없다.
 * 대신 그리기에 쓰는 **적응형 아이콘 자르기 계산**(`AdaptiveFit`)을 검산한다 —
 * 계산이 틀리면 홈 화면 아이콘과 다른 그림(잘리거나 빈 테두리)이 알림에 뜬다.
 */
class AdaptiveFitTest {

    private val sizes = intArrayOf(64, 96, 128, 144, 192, 256)

    @Test fun scaleIsAlwaysOneAndHalf() {
        // 적응형 아이콘은 108dp 중 가운데 72dp 만 보인다 → 108/72 = 1.5 배로 키운다
        for (s in sizes) {
            assertEquals("size=$s", 1.5f, AdaptiveFit.scale(s), 0.0001f)
        }
    }

    @Test fun shiftIsOneSixthOfBitmap() {
        // 보이는 영역(2/3)을 가운데 맞추려면 양옆 1/6 씩 잘라 낸다
        for (s in sizes) {
            assertEquals("size=$s", -s / 6f, AdaptiveFit.shift(s), 0.0001f)
        }
    }

    @Test fun visibleAreaFillsWholeBitmap() {
        // 보이는 영역의 왼쪽 끝 → 0, 오른쪽 끝 → 비트맵 폭, 가운데 → 가운데
        for (s in sizes) {
            val side = AdaptiveFit.visibleSide(s)
            val left = (s - side) / 2f
            assertEquals("size=$s left", 0f, AdaptiveFit.mapX(s, left), 0.0005f)
            assertEquals("size=$s right", s.toFloat(), AdaptiveFit.mapX(s, left + side), 0.02f)
            assertEquals("size=$s center", s / 2f, AdaptiveFit.mapX(s, s / 2f), 0.0005f)
        }
    }

    @Test fun visibleIsTwoThirdsOfLayer() {
        for (s in sizes) {
            assertEquals("size=$s", s * 2f / 3f, AdaptiveFit.visibleSide(s), 0.0005f)
            assertTrue("size=$s", AdaptiveFit.visibleSide(s) < s)
        }
    }
}
