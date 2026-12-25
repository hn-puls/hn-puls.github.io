package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class ParserSoundTest {
    private val csv = """,,,,,,,,,,,,,,,,,
,,,,,,,,,,,,,,,,,,,,
,3 3 2 9,,,,5 9 8 8,,,,3 4 3 9,,,,,12월  16일  (수),,,,,,
,김금숙,9:10,주공 2차 - 우체국,,박찬영,9:05,평동 - 복지관,,전예은,8:10,구교 공간 - 영암 은광,,,,,
,,,,,,,,,,,,,,,(매일) 박찬영 오후 13:05 복지관 - 집,,,,,,
,김금숙,9:30,우체국 - 우리 병원,,신영숙,9:20,해남 옥동 - 이비인후과,,김성님,8:20,해리 주공 - 영암 은광,,,1/4(월)까지  은광학교 이용(1/6방학),,,,,
,,,,,,,,,,,,,,손춘남 (입원),,,,,
,정창호,11:25,용머리길21 - 해남장애인복지관,,신영숙,11:10,신성약국 - 집,,,,,,,12/16(수) 김광준 13:30 15:30 북일 - 해남 터미널,,,,        ,,
,김금숙,11:00,우리 병원 - 주공 2차,,,,,,강성오,9:30,산이면초두길83-28 - 가나안요양원,,,,,,,,, 
,,,,,,,,,윤양현,11:20,"금성스넥 - 옥천 용동
동지팥죽 2인분",,,,,,,,
,김광준,13:35,북일 - 해남 터미널,,김정남,12:00,해남 - 광주조대병원,,박찬영,13:05,복지관 - 평동,,,12/16(수)김정남12:30 해남 - 광주조대병원,,,,,,
,,,,,,,,,이종표,13:30,지회 - 해리 백두,,,12/21(월) 박현자 09:30 현산 - 목포치과 (재가),,,,,,
,"""

    @Test fun parsesVehicleRuns() {
        val grid = DispatchParser.parseCsv(csv)
        assertTrue(DispatchParser.isDispatch(grid))
        val r3329 = DispatchParser.runsForVehicles(grid, listOf("3329"))
        assertEquals(listOf("김금숙|9:10", "김금숙|9:30", "정창호|11:25", "김금숙|11:00", "김광준|13:35"),
            r3329.map { it.name + "|" + it.time })
        val r5988 = DispatchParser.runsForVehicles(grid, listOf("5988"))
        assertEquals(listOf("박찬영|9:05", "신영숙|9:20", "신영숙|11:10", "김정남|12:00"),
            r5988.map { it.name + "|" + it.time })
        val r3439 = DispatchParser.runsForVehicles(grid, listOf("3439"))
        assertEquals(listOf("전예은|8:10", "김성님|8:20", "강성오|9:30", "윤양현|11:20", "박찬영|13:05", "이종표|13:30"),
            r3439.map { it.name + "|" + it.time })
        // 합쳐진 각주 영역(12/16 ...)은 배차 줄이 아니다
        assertTrue(r3439.none { it.name.contains("김광준") || it.name.contains("터미널") })
        // 줄 문구는 웹앱 sndLine 과 같은 모양
        assertEquals("[3329호 추가] 9:10 김금숙 · 주공 2차 - 우체국", r3329[0].line())
        assertEquals("3439|11:20|윤양현", r3439[3].key)
    }

    @Test fun nameOnlyRideCounts() {
        val grid = DispatchParser.parseCsv(""",,,,
,3 3 2 9,,,,5 9 8 8,,,,3 4 3 9,,,
,김금숙,,유미대자,,,,,홍길동,,,,,,,
""")
        val r = DispatchParser.runsForVehicles(grid, listOf("3329"))
        assertEquals(1, r.size)
        assertEquals("김금숙", r[0].name)
        assertEquals("", r[0].time)
    }

    private fun gridText(nRows: Int, vararg cells: Triple<Int, Int, String>): String {
        val g = HashMap<Int, HashMap<Int, String>>()
        for ((r, c, v) in cells) { g.getOrPut(r) { HashMap() }[c] = v }
        return (0 until nRows).joinToString("\n") { r ->
            val m = g[r] ?: emptyMap()
            val mx = (m.keys.maxOrNull() ?: -1) + 1
            (0 until maxOf(mx, 1)).joinToString(",") { c -> m[c] ?: "" }
        }
    }

    /** 2026-12-25 — 시간 칸 단독 4자리 차량번호(5330) 대체 표기: 그 줄부터 그 블록은 대체 차량 것 */
    @Test fun replacementVehicle5330() {
        /* 12/28 모양 — 3329 칸 시간 칸(열 3) D8 에 5330, 그 아래 10:30 한 줄 */
        val g28 = DispatchParser.parseCsv(gridText(30,
            Triple(2, 2, "3 3 2 9"), Triple(2, 6, "5 9 8 8"), Triple(2, 10, "3 4 3 9"),
            Triple(2, 14, "12월  28일  (월)"),
            Triple(7, 3, "5330"),
            Triple(9, 2, "김가나"), Triple(9, 3, "10:30"), Triple(9, 4, "종합 병원 - 해리 주공"),
            Triple(3, 6, "다라마"), Triple(3, 7, "9:10"), Triple(3, 8, "해남 - 완도농공단지")))
        val r5330 = DispatchParser.runsForVehicles(g28, listOf("5330"))
        assertEquals(1, r5330.size)
        assertEquals("5330", r5330[0].veh)
        assertEquals("김가나|10:30", r5330[0].name + "|" + r5330[0].time)
        assertTrue(DispatchParser.runsForVehicles(g28, listOf("3329")).isEmpty())
        assertTrue(DispatchParser.runsForVehicles(g28, listOf("5988")).any { it.name == "다라마" })
        assertEquals(listOf("3329", "5988", "3439", "5330"), DispatchParser.headerVehicles(g28))

        /* 12/24 모양 — 3439 칸 시간 칸(열 11): 위 08:25·13:00 은 3439, L21 5330 아래 14:20 두 줄은 5330 */
        val g24 = DispatchParser.parseCsv(gridText(30,
            Triple(2, 2, "3 3 2 9"), Triple(2, 6, "5 9 8 8"), Triple(2, 10, "3 4 3 9"),
            Triple(2, 15, "12월  24일  (목)"),
            Triple(3, 10, "라마바"), Triple(3, 11, "08:25"), Triple(3, 12, "현산 덕흥 - 지회"),
            Triple(16, 10, "사아자"), Triple(16, 11, "13:00"), Triple(16, 12, "해남 - 광주조대병원"),
            Triple(20, 11, "5330"),
            Triple(22, 10, "차카타"), Triple(22, 11, "14:20"), Triple(22, 12, "지회 - 화산"),
            Triple(24, 10, "파하가"), Triple(24, 11, "14:20"), Triple(24, 12, "지회 - 현산 덕흥")))
        val r3439 = DispatchParser.runsForVehicles(g24, listOf("3439"))
        assertEquals(listOf("라마바|08:25", "사아자|13:00"), r3439.map { it.name + "|" + it.time })
        val r5330b = DispatchParser.runsForVehicles(g24, listOf("5330"))
        assertEquals(listOf("차카타|14:20", "파하가|14:20"), r5330b.map { it.name + "|" + it.time })
        assertTrue(r5330b.none { it.time == "5330" })

        /* 머리글 자체가 5330 인 날(12/18 모양)은 예전 그대로 */
        val g18 = DispatchParser.parseCsv(gridText(12,
            Triple(2, 1, "5 3 3 0"), Triple(2, 5, "5 9 8 8"), Triple(2, 9, "3 4 3 9"),
            Triple(3, 1, "가나다"), Triple(3, 2, "8:10"), Triple(3, 3, "구교 공간 - 영암 은광")))
        val r18 = DispatchParser.runsForVehicles(g18, listOf("5330"))
        assertEquals(listOf("가나다|8:10"), r18.map { it.name + "|" + it.time })
        assertEquals(listOf("5330", "5988", "3439"), DispatchParser.headerVehicles(g18))
    }

    @Test fun findsTodayTab() {
        val tabs = listOf("12-16", "12월달력", "27년 01월", "11월달력")
        assertEquals("12-16", DispatchParser.findTodayTab(tabs, LocalDate.of(2026, 12, 16)))
        assertEquals(null, DispatchParser.findTodayTab(tabs, LocalDate.of(2026, 12, 17)))
        assertEquals("12/5", DispatchParser.findTodayTab(listOf("12/5"), LocalDate.of(2026, 12, 5)))
    }

    @Test fun soundSynthRenders() {
        val (s1, d1) = SoundSynth.render(1)
        assertTrue(s1.isNotEmpty() && d1 in 500..700)
        val (s11, d11) = SoundSynth.render(11)
        assertTrue(s11.isNotEmpty() && d11 >= 4800)
        val (s20, d20) = SoundSynth.render(20)
        assertTrue(s20.isNotEmpty() && d20 >= 4800)
        for (id in 1..20) {
            if (id == 10) continue
            val (s, d) = SoundSynth.render(id)
            assertTrue("id $id", s.isNotEmpty() && d > 100)
            assertTrue("peak $id", s.maxOf { kotlin.math.abs(it.toInt()) } <= 32767)
            assertTrue("audible $id", s.any { kotlin.math.abs(it.toInt()) > 200 })
        }
    }
}
