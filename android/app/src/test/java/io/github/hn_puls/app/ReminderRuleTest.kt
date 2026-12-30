package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * ⏰ 구간별 출발 미리 알림 규칙 시험 (v2.1.0 → v2.1.20)
 *  chris님 지시 5가지를 그대로 케이스로 고정한다.
 *  v2.1.20 (2026-12-30) — 출발지가 해남 밖이면 기준지 해남에서의 거리만큼 먼저:
 *    "(기준지:해남) 영암에서 출발이면 50분전에 알림가게해야지 / 15분전에 이야기하면 어떻게하냐"
 */
class ReminderRuleTest {

    @Test fun townIs10() {
        // 해남 읍내 이동 — 10분 전
        assertEquals(10, ReminderRule.minutesBefore("주공 2차 - 우체국"))
        assertEquals(10, ReminderRule.minutesBefore("평동 - 복지관"))
        assertEquals(10, ReminderRule.minutesBefore("해남 옥동 - 이비인후과"))
        assertEquals(10, ReminderRule.minutesBefore("용머리길21 - 해남장애인복지관"))
        assertEquals(10, ReminderRule.minutesBefore("신성약국 - 집"))
        assertEquals(10, ReminderRule.minutesBefore("해남 - 해남장애인복지관"))
        // 구간이 비어 있는 줄(노래교실)은 기본값
        assertEquals(10, ReminderRule.minutesBefore(""))
        assertEquals(10, ReminderRule.minutesBefore(null))
    }

    @Test fun myeonIs20() {
        // 해남 13개 면 단위에서 출발 — 20분 전
        assertEquals(20, ReminderRule.minutesBefore("북일 - 해남 터미널"))
        assertEquals(20, ReminderRule.minutesBefore("산이면초두길83-28 - 가나안요양원"))
        assertEquals(20, ReminderRule.minutesBefore("삼산 - 해남읍"))
        assertEquals(20, ReminderRule.minutesBefore("화산 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("현산 - 해남성당"))
        assertEquals(20, ReminderRule.minutesBefore("송지 - 땅끝"))
        assertEquals(20, ReminderRule.minutesBefore("북평 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("옥천 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("계곡 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("마산 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("황산 - 해남"))
        assertEquals(20, ReminderRule.minutesBefore("문내 - 해남여고"))
        assertEquals(20, ReminderRule.minutesBefore("화원 - 해남"))
        // → 화살표 표기도 같은 규칙
        assertEquals(20, ReminderRule.minutesBefore("산이면초두길83-28 → 가나안요양원"))
        // 면 이름이 어깨에 붙은 주소
        assertEquals(10, ReminderRule.minutesBefore("해남읍 술정길 → 송지면 미황사"))   // 읍내에서 출발
        assertEquals(20, ReminderRule.minutesBefore("북일면 신월리 → 해남읍"))
    }

    @Test fun longDistanceIs15() {
        // 해남 출발 관외·장거리 — 15분 전
        assertEquals(15, ReminderRule.minutesBefore("해남 - 광주조대병원"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 순천병원"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 강진"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 완도"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 서울"))
        assertEquals(15, ReminderRule.minutesBefore("해남 → 여수"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 장성"))
        assertEquals(15, ReminderRule.minutesBefore("관외 - 해남"))
    }

    @Test fun mokpoYeongamIs50() {
        // 해남 출발 → 목적지 목포·영암(남악·삼호 포함) — 50분 전
        assertEquals(50, ReminderRule.minutesBefore("해남 - 목포"))
        assertEquals(50, ReminderRule.minutesBefore("해남 - 영암"))
        assertEquals(50, ReminderRule.minutesBefore("구교 공간 - 영암 은광"))
        assertEquals(50, ReminderRule.minutesBefore("해리 주공 - 영암 은광"))
        assertEquals(50, ReminderRule.minutesBefore("현산 - 목포치과"))
        assertEquals(50, ReminderRule.minutesBefore("해남 - 목포 한국병원"))
        assertEquals(50, ReminderRule.minutesBefore("옥천 - 남악 신도시"))
        assertEquals(50, ReminderRule.minutesBefore("해남 - 삼호"))
        assertEquals(50, ReminderRule.minutesBefore("주공 2차 → 영암대학교"))
        // 면 단위 출발이라도 목적지가 목포·영암이면 50분이 먼저다
        assertEquals(50, ReminderRule.minutesBefore("문내 - 목포"))
    }

    @Test fun gwangjuBoardingIs90() {
        // 광주에서 타서 해남으로 — 1시간 30분 전
        assertEquals(90, ReminderRule.minutesBefore("광주 - 해남"))
        assertEquals(90, ReminderRule.minutesBefore("광주조대병원 - 해남"))
        assertEquals(90, ReminderRule.minutesBefore("광주 → 해남"))
        assertEquals(90, ReminderRule.minutesBefore("해남 → 광주 → 해남"))
        // 광주가 도착지인 줄은 90분 전이 아니다(해남 출발 장거리 15분)
        assertEquals(15, ReminderRule.minutesBefore("해남 - 광주조대병원"))
        assertEquals(15, ReminderRule.minutesBefore("해남 - 광주"))
    }

    @Test fun labelsAndTimes() {
        assertEquals("10분 전", ReminderRule.label(10))
        assertEquals("20분 전", ReminderRule.label(20))
        assertEquals("15분 전", ReminderRule.label(15))
        assertEquals("50분 전", ReminderRule.label(50))
        assertEquals("1시간 30분 전", ReminderRule.label(90))
        assertEquals("09:10", ReminderRule.hhmm("9:10"))
        assertEquals("09:05", ReminderRule.hhmm("09:05"))
        assertEquals(550, ReminderRule.timeMinutes("9:10"))
        assertEquals(null, ReminderRule.timeMinutes(""))
        assertEquals(null, ReminderRule.timeMinutes("오후"))
        assertEquals("3329|9:10|김금숙", RunItem("3329", "9:10", "김금숙", "주공 2차 - 우체국").key)
    }

    @Test fun notificationText() {
        val title = ReminderRule.title("3329", "9:10", "김금숙", 10)
        assertEquals("[3329호 10분 전] 09:10 김금숙", title)
        assertEquals("[3439호 1시간 30분 전] 11:20 광주", ReminderRule.title("3439", "11:20", "광주", 90))
        assertEquals("주공 2차 → 우체국", ReminderRule.body("주공 2차 - 우체국"))
        assertEquals("해남 → 목포", ReminderRule.body("해남 → 목포"))
        assertEquals("유미대자", ReminderRule.body("유미대자"))
        assertEquals("곧 출발 시간입니다", ReminderRule.body(""))
    }

    @Test fun realSheetRows() {
        // 실제 12-16 시트 구간으로 확인
        val rows = listOf(
            "주공 2차 - 우체국" to 10,
            "평동 - 복지관" to 10,
            "구교 공간 - 영암 은광" to 50,
            "해남 옥동 - 이비인후과" to 10,
            "해리 주공 - 영암 은광" to 50,
            "용머리길21 - 해남장애인복지관" to 10,
            "신성약국 - 집" to 10,
            "북일 - 해남 터미널" to 20,
            "산이면초두길83-28 - 가나안요양원" to 20,
            "금성스넥 - 옥천 용동" to 10,
            "해남 - 광주조대병원" to 15,
            "복지관 - 평동" to 10,
            "지회 - 해리 백두" to 10,
            "현산 - 목포치과" to 50
        )
        for ((route, want) in rows) {
            assertEquals(route, want, ReminderRule.minutesBefore(route))
        }
    }

    @Test fun originYeongamIs50() {
        // 출발지가 영암권(영암·은광·강진·완도·진도·장흥)이면 50분 전 — 도착지가 해남이어도
        assertEquals(50, ReminderRule.minutesBefore("영암 은광 → 구교 공간"))
        assertEquals(50, ReminderRule.minutesBefore("영암 은광 → 해리 주공"))
        assertEquals(50, ReminderRule.minutesBefore("영암 은광 - 구교 공간"))
        assertEquals(50, ReminderRule.minutesBefore("은광학교 → 해남우리병원"))
        assertEquals(50, ReminderRule.minutesBefore("영암 → 해남"))
        assertEquals(50, ReminderRule.minutesBefore("강진 - 해남"))
        assertEquals(50, ReminderRule.minutesBefore("완도 - 해남"))
        assertEquals(50, ReminderRule.minutesBefore("진도 - 해남"))
        assertEquals(50, ReminderRule.minutesBefore("장흥 - 해남"))
        // 제목은 실제 선행분으로 — 「[3329호 15분 전]」이 아니라 「[3329호 50분 전]」
        val lead = ReminderRule.minutesBefore("영암 은광 → 구교 공간")
        assertEquals("[3329호 50분 전] 15:10 김금숙", ReminderRule.title("3329", "15:10", "김금숙", lead))
        assertEquals("영암 은광 → 구교 공간", ReminderRule.body("영암 은광 → 구교 공간"))
    }

    @Test fun originMokpoIs60() {
        assertEquals(60, ReminderRule.minutesBefore("목포 - 해남"))
        assertEquals(60, ReminderRule.minutesBefore("목포평화광장 → 해남"))
        assertEquals(60, ReminderRule.minutesBefore("무안 - 해남"))
        assertEquals(60, ReminderRule.minutesBefore("신안 - 해남"))
        assertEquals(60, ReminderRule.minutesBefore("나주 - 해남"))
        assertEquals(60, ReminderRule.minutesBefore("함평 - 해남"))
        assertEquals("1시간 전", ReminderRule.label(ReminderRule.minutesBefore("목포 - 해남")))
        assertEquals("[3329호 1시간 전] 10:00 김금숙", ReminderRule.title("3329", "10:00", "김금숙", 60))
    }

    @Test fun originGwangjuAndFarIs90() {
        assertEquals(90, ReminderRule.minutesBefore("순천 → 해남"))
        assertEquals(90, ReminderRule.minutesBefore("여수 → 해남"))
        assertEquals(90, ReminderRule.minutesBefore("화순 - 해남"))
        assertEquals(90, ReminderRule.minutesBefore("서울 → 해남"))
        assertEquals(90, ReminderRule.minutesBefore("담양 - 해남"))
        assertEquals(90, ReminderRule.minutesBefore("부산 → 해남"))
    }

    @Test fun originHaenamStaysShort() {
        // 출발지가 해남(읍내·면)이면 12-16 지시 그대로 짧게
        assertEquals(10, ReminderRule.minutesBefore("해리 주공 → 구교 공간"))
        assertEquals(10, ReminderRule.minutesBefore("주공 2차 → 구교 공간"))
        assertEquals(20, ReminderRule.minutesBefore("산이 → 해남"))
        assertEquals(20, ReminderRule.minutesBefore("산이면초두길83-28 → 구교 공간"))
        // 해남 출발 → 영암·목포 도착은 12-16 지시("목적지가 목포 영암이면 50분전") 그대로 50
        assertEquals(50, ReminderRule.minutesBefore("구교 공간 → 영암 은광"))
        assertEquals(50, ReminderRule.minutesBefore("해리 주공 → 영암 은광"))
    }

    @Test fun memoUsedWhenRouteBlank() {
        // 구간 칸이 비고 비고 칸에 구간이 적힌 줄
        assertEquals(50, ReminderRule.minutesBefore("", "해남 - 목포"))
        assertEquals(10, ReminderRule.minutesBefore("", ""))
    }
}
