package io.github.hn_puls.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 🚗 차량–직책 알림 규칙 시험 (v2.1.12)
 *
 * 앱에 박아 둔 표 대신 **서버가 내려준 규칙**을 쓰게 바뀌었다(APK 재설치 없이 새 차량·번호 변경·삭제 반영).
 * 여기서 보는 것:
 *   · 서버 규칙이 없을 때(첫 설치·오프라인·빈 응답) 예전 표로 그대로 도는가
 *   · 새 차량 추가 · 번호 변경 · 삭제가 그대로 반영되는가
 *   · 서버(pushAllows_)와 같은 직책 맞히기인가
 */
class VehRulesTest {

    private fun v(text: String?, role: String) = VehRules.resolve(text, role)

    // ── 1) 기본 표 — 서버 PUSH_VEH_RULES 와 같아야 한다 ─────────────────────────
    @Test
    fun defaultTableMatchesServer() {
        assertEquals(listOf("3329"), v(null, "대리"))
        assertEquals(listOf("3329"), v(null, "관리자"))
        assertEquals(listOf("5988"), v(null, "팀장"))
        assertEquals(listOf("3439"), v(null, "김주임"))
        assertEquals(listOf("5330"), v(null, "위주임"))
        assertEquals(emptyList<String>(), v(null, "센터장"))
        assertEquals(emptyList<String>(), v(null, ""))
        assertEquals(emptyList<String>(), v(null, "   "))
    }

    // ── 2) 서버에 못 닿았거나 응답이 비었을 때 — 기본 표 폴백 ────────────────────
    @Test
    fun fallbackWhenCacheEmptyOrBroken() {
        for (bad in listOf(null, "", "   ", "garbage", ";;;;", "12=대리")) {
            assertEquals("깨진 규칙($bad)은 기본 표로", listOf("5330"), v(bad, "위주임"))
            assertEquals("깨진 규칙($bad)은 기본 표로", listOf("3439"), v(bad, "김주임"))
        }
        /* 번호만 있고 직책이 비어 있는 규칙(서버가 담당 없는 차를 내려준 모양)은 '깨진 규칙'이 아니다 —
           그 차는 아무에게도 울리지 않는다(기본 표로 되돌아가면 오히려 엉뚱한 폰이 운다). */
        assertEquals(emptyList<String>(), v("3329", "대리"))
    }

    // ── 3) 서버 규칙이 있으면 그것만 본다 — 추가·삭제·번호 변경이 그대로 ─────────
    @Test
    fun serverRulesAreAuthoritative() {
        // 새 차량 1111(위주임) 이 서버에 추가됨 → 위주임은 5330 과 1111 을 함께 받는다
        val added = "3329=관리자|대리;5988=팀장;3439=김주임;5330=위주임;1111=위주임"
        assertEquals(listOf("5330", "1111"), v(added, "위주임"))

        // 3439 가 차량 목록에서 지워짐 → 김주임 폰은 더 이상 울리지 않는다
        val deleted = "3329=관리자|대리;5988=팀장;5330=위주임"
        assertEquals(emptyList<String>(), v(deleted, "김주임"))

        // 번호 변경 3329 → 3333 → 새 번호로 알림, 옛 번호는 사라진다
        val renamed = "3333=관리자|대리;5988=팀장;3439=김주임"
        assertEquals(listOf("3333"), v(renamed, "대리"))
        assertFalse(v(renamed, "대리").contains("3329"))

        // 담당이 바뀐 차량 — 5988 팀장 → 위주임
        val moved = "3329=관리자|대리;5988=위주임;3439=김주임"
        assertEquals(listOf("5988"), v(moved, "위주임"))
        assertEquals(emptyList<String>(), v(moved, "팀장"))
    }

    // ── 4) 직책 맞히기 — 서버 pushAllows_ 와 같은 규칙 ──────────────────────────
    @Test
    fun roleMatchingLikeServer() {
        val rules = "3329=관리자|대리;5988=팀장;3439=김주임;5330=위주임"
        assertEquals(listOf("3329"), v(rules, "박대리"))       // 직책에 '대리' 가 들어 있다
        assertEquals(listOf("3329"), v(rules, " 대리 "))       // 공백 정리
        assertEquals(listOf("5988"), v(rules, "김팀장아님"))    // 부분 포함(서버와 같다)
        assertEquals(emptyList<String>(), v(rules, "국장"))
        // 담당이 없는 차량(역할 빈 칸)은 아무에게도 울리지 않는다
        assertEquals(emptyList<String>(), v("1111=;5988=팀장", "대리"))
        // 여러 직책을 한 차량에 적으면 그중 하나만 맞아도 받는다
        assertEquals(listOf("9999"), v("9999=센터장|국장", "국장"))
    }

    // ── 5) 담는 모양(encode/decode) — 깨진 줄·중복은 버린다 ────────────────────
    @Test
    fun encodeDecodeRoundTrip() {
        val list = listOf(
            VehRules.Rule("3329", listOf("관리자", "대리")),
            VehRules.Rule("5988", listOf("팀장"))
        )
        val text = VehRules.encode(list)
        assertEquals("3329=관리자|대리;5988=팀장", text)
        assertEquals(list, VehRules.decode(text))

        // 4자리 아닌 번호는 담지 않는다
        assertEquals("", VehRules.encode(listOf(VehRules.Rule("12", listOf("대리")), VehRules.Rule("", listOf("팀장")))))

        // 같은 번호가 두 번 오면 하나로 합치고, 직책은 중복 없이
        val merged = VehRules.decode("3329=대리;3329=대리|관리자;아무말;1111")
        assertEquals(2, merged.size)
        assertEquals("3329", merged[0].no)
        assertEquals(listOf("대리", "관리자"), merged[0].roles)
        assertEquals(VehRules.Rule("1111", emptyList()), merged[1])

        // 공백이 섞여도 읽는다
        assertEquals(listOf("3329"), v(" 3329 = 관리자 | 대리 ; 5988=팀장 ", "관리자"))
    }

    // ── 6) 탭에 규칙에 없는 차량이 보이는가(규칙이 낡았는지) ────────────────────
    @Test
    fun coversDetectsNewVehicleInTab() {
        val rules = VehRules.decode("3329=관리자|대리;5988=팀장")
        assertTrue(VehRules.covers(rules, listOf("3329", "5988")))
        assertTrue(VehRules.covers(rules, emptyList()))
        assertFalse(VehRules.covers(rules, listOf("3329", "7777")))
        // 담아 둔 규칙이 없으면(첫 설치) 탭의 모든 차량이 '모르는 차' — 바로 새로 받는다
        assertFalse(VehRules.covers(VehRules.decode(null), listOf("3329")))
    }

    // ── 7) 탭 머리글에서 차량 번호 읽기 (DispatchParser.headerVehicles) ────────
    @Test
    fun headerVehiclesFromTabGrid() {
        val grid = listOf(
            listOf("12월 18일 (금)", "", "", "", "", "", ""),
            listOf("3329", "시간", "출발", "도착", "5988", "시간", "출발"),
            listOf("김금숙", "09:10", "북일", "터미널", "박일수", "10:00", "화산")
        )
        assertEquals(listOf("3329", "5988"), DispatchParser.headerVehicles(grid))
        assertEquals(emptyList<String>(), DispatchParser.headerVehicles(emptyList()))
    }
}
