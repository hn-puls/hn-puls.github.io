package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** 음성 알림 21~30번 — 말투 표와 읽을 문장을 고정한다 (v2.1.0) */
class VoiceTest {
    private val kim = RunItem("3329", "9:30", "김금숙", "주공 2차 - 우체국")

    @Test fun tenVoiceSounds() {
        assertTrue(VoiceStyles.isVoice(21))
        assertTrue(VoiceStyles.isVoice(30))
        assertFalse(VoiceStyles.isVoice(20))
        assertFalse(VoiceStyles.isVoice(31))
        val ids = (21..30).map { VoiceStyles.of(it).id }
        assertEquals((21..30).toList(), ids)
    }

    @Test fun styleParameters() {
        assertEquals(1.0f, VoiceStyles.of(21).rate, 0.001f)
        assertEquals(1.0f, VoiceStyles.of(21).pitch, 0.001f)
        assertEquals(1.05f, VoiceStyles.of(22).rate, 0.001f)
        assertEquals(1.08f, VoiceStyles.of(24).pitch, 0.001f)
        assertEquals(0.82f, VoiceStyles.of(25).rate, 0.001f)
        assertEquals(1.18f, VoiceStyles.of(26).rate, 0.001f)
        assertEquals(1.08f, VoiceStyles.of(26).pitch, 0.001f)
        assertEquals(0.95f, VoiceStyles.of(27).rate, 0.001f)
        assertEquals(0.82f, VoiceStyles.of(27).pitch, 0.001f)
        assertEquals("ding", VoiceStyles.of(28).cue)
        assertTrue(VoiceStyles.of(29).repeat)
        assertEquals("warn", VoiceStyles.of(30).cue)
        assertEquals("확인 필요. ", VoiceStyles.of(30).prefix)
        // 21·23·25·26·27 은 머리말·차임이 없다
        for (id in listOf(21, 23, 25, 26, 27)) {
            assertEquals("", VoiceStyles.of(id).cue)
            assertEquals("", VoiceStyles.of(id).prefix)
        }
    }

    @Test fun spokenTexts() {
        assertEquals("9시 30분", VoiceText.spokenTime("9:30"))
        assertEquals("9시", VoiceText.spokenTime("9:00"))
        assertEquals("", VoiceText.spokenTime(""))
        assertEquals("1시간 30분", VoiceText.spokenLead(90))
        assertEquals("10분", VoiceText.spokenLead(10))
        assertEquals("주공 2차 에서 우체국", VoiceText.spokenRoute("주공 2차 - 우체국"))
    }

    @Test fun newRunSentences() {
        assertEquals("3329호 9시 30분 김금숙님 배차가 추가되었습니다", VoiceText.newRuns(listOf(kim), 21))
        assertEquals("3329호 9시 30분 김금숙님 배차가 추가되었습니다", VoiceText.newRuns(listOf(kim), 25))
        assertEquals("3329호 9시 30분 김금숙님 배차가 추가되었습니다", VoiceText.newRuns(listOf(kim), 28))
        assertEquals("3329호 새 배차", VoiceText.newRuns(listOf(kim), 22))
        assertEquals("3329호 9시 30분 김금숙님, 주공 2차 에서 우체국 배차가 추가되었습니다",
            VoiceText.newRuns(listOf(kim), 23))
        assertEquals("안녕하세요, 3329호 새로운 배차 확인해 주세요", VoiceText.newRuns(listOf(kim), 24))
        // 30번은 VoiceAlert 가 "확인 필요. " 를 앞에 붙인다 — 문장 자체는 기본
        assertEquals("3329호 9시 30분 김금숙님 배차가 추가되었습니다", VoiceText.newRuns(listOf(kim), 30))
    }

    @Test fun reminderSentences() {
        assertEquals("10분 뒤 3329호 김금숙님 출발입니다", VoiceText.reminder(kim, 10, 21))
        assertEquals("10분 뒤 3329호", VoiceText.reminder(kim, 10, 22))
        assertEquals("1시간 30분 뒤 3329호 김금숙님 출발입니다", VoiceText.reminder(kim, 90, 27))
        assertEquals("10분 뒤 3329호 김금숙님, 주공 2차 에서 우체국 출발입니다", VoiceText.reminder(kim, 10, 23))
        assertEquals("안녕하세요, 10분 뒤 3329호 김금숙님출발입니다", VoiceText.reminder(kim, 10, 24))
    }

    @Test fun noticeSentences() {
        assertEquals("공지사항. 내일 오전 운행 없음", VoiceText.notice("내일 오전 운행 없음", 21))
        assertEquals("공지사항 도착", VoiceText.notice("내일 오전 운행 없음", 22))
        assertEquals("안녕하세요, 새 공지사항이 도착했습니다. 내일 오전 운행 없음", VoiceText.notice("내일 오전 운행 없음", 24))
        assertEquals("", VoiceText.notice("  ", 21))
        assertTrue(VoiceText.notice("가".repeat(500), 21).length < 230)
    }

    @Test fun previewSentences() {
        assertEquals("3329호 9시 30분 김금숙님 배차가 추가되었습니다", VoiceText.preview(21))
        assertEquals("3329호 새 배차", VoiceText.preview(22))
        assertTrue(VoiceText.preview(23).contains("주공 2차"))
        assertEquals("안녕하세요, 3329호 새로운 배차 확인해 주세요", VoiceText.preview(24))
        // 25~30 은 기본 문장을 말투만 바꿔 읽는다
        for (id in 25..30) assertEquals(VoiceText.preview(21), VoiceText.preview(id))
    }
}
