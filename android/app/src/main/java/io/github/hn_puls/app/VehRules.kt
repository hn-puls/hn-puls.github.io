package io.github.hn_puls.app

/**
 * 🚗 차량–직책 알림 규칙 (v2.1.12)
 *
 * 왜 있나 — 예전에는 이 표가 앱 코드(Prefs.allowedVehicles)에 박혀 있어서,
 * 차량을 새로 사거나 번호를 바꾸면 APK 를 다시 깔아야 알림이 갔다.
 * 지금은 서버(`?action=push_rules` · `?action=push_key`)가 내려주는 규칙을 그대로 쓴다.
 *
 * 지키는 것
 *  · 서버 규칙이 있으면 **그것만** 본다(추가·번호 변경·삭제가 그대로 반영된다)
 *  · 기기에 남은 규칙이 없거나(첫 설치·로그아웃 직후), 서버 응답이 비었거나 네트워크가 끊겼으면
 *    아래 [DEFAULT_RULES] 로 넘어간다 — 2026-12-18 까지 앱에 박혀 있던 표 그대로다.
 *  · 직책 맞히는 규칙은 서버 pushAllows_ 와 같다: 계정 직책에 그 글자가 **들어 있으면** 받는다
 *    ('대리' 는 '박대리' 에도 걸린다).
 *
 * android.jar(org.json·SharedPreferences)에 기대지 않는 순수 Kotlin 이라 단위 시험(VehRulesTest)에서
 * 저장·읽기·매칭을 그대로 돌려 볼 수 있다. 담는 모양은 글자 하나다 —
 *   "3329=관리자|대리;5988=팀장;3439=김주임;5330=위주임"
 */
object VehRules {

    /** 한 차량의 알림 대상 — roles 의 글자가 내 직책에 들어 있으면 이 차의 알림을 받는다 */
    data class Rule(val no: String, val roles: List<String>) {
        val text: String get() = no + "=" + roles.joinToString("|")
    }

    /** 서버에 닿지 못했을 때 쓰는 기본 규칙 — 서버 PUSH_VEH_RULES 와 같은 표(2026-12-18) */
    val DEFAULT_RULES: List<Rule> = listOf(
        Rule("3329", listOf("관리자", "대리")),
        Rule("5988", listOf("팀장")),
        Rule("3439", listOf("김주임")),
        Rule("5330", listOf("위주임"))
    )

    private val NO_RE = Regex("^\\d{4}$")
    private val SPACE_RE = Regex("\\s+")

    /** 규칙 목록 → SharedPreferences 에 담을 글자. 4자리 번호가 아닌 줄은 담지 않는다. */
    fun encode(rules: List<Rule>): String {
        val out = ArrayList<String>()
        for (r in rules) {
            val no = r.no.replace(SPACE_RE, "")
            if (!NO_RE.matches(no)) continue
            val roles = ArrayList<String>()
            for (p in r.roles) {
                val s = p.replace(SPACE_RE, "")
                if (s.isNotEmpty() && !roles.contains(s)) roles.add(s)
            }
            out.add(no + "=" + roles.joinToString("|"))
        }
        return out.joinToString(";")
    }

    /** 담아 둔 글자 → 규칙. 깨진 줄·4자리 아닌 번호는 버리고, 같은 번호는 하나로 합친다. */
    fun decode(text: String?): List<Rule> {
        val t = (text ?: "").trim()
        if (t.isEmpty()) return emptyList()
        val out = LinkedHashMap<String, MutableList<String>>()
        for (part in t.split(';')) {
            val line = part.trim()
            if (line.isEmpty()) continue
            val eq = line.indexOf('=')
            val no = (if (eq >= 0) line.substring(0, eq) else line).replace(SPACE_RE, "")
            if (!NO_RE.matches(no)) continue
            val roles = out.getOrPut(no) { ArrayList() }
            if (eq >= 0) {
                for (p in line.substring(eq + 1).split('|')) {
                    val s = p.replace(SPACE_RE, "")
                    if (s.isNotEmpty() && !roles.contains(s)) roles.add(s)
                }
            }
        }
        val list = ArrayList<Rule>()
        for ((no, roles) in out) list.add(Rule(no, roles.toList()))
        return list
    }

    /** 내 직책이 받는 차량 — 서버 pushVehiclesFor_ 와 같은 순서·같은 규칙 */
    fun vehiclesFor(rules: List<Rule>, role: String?): List<String> {
        val r = (role ?: "").replace(SPACE_RE, "")
        if (r.isEmpty()) return emptyList()
        val out = LinkedHashSet<String>()
        for (rule in rules) {
            if (rule.no.isEmpty()) continue
            for (p in rule.roles) {
                val pat = p.replace(SPACE_RE, "")
                if (pat.isNotEmpty() && r.contains(pat)) { out.add(rule.no); break }
            }
        }
        return out.toList()
    }

    /** 기기에 담긴 규칙 글자 + 내 직책 → 알림 차량. 담긴 규칙이 없으면 기본 규칙으로 넘어간다. */
    fun resolve(cached: String?, role: String?): List<String> {
        val rules = decode(cached)
        return vehiclesFor(if (rules.isEmpty()) DEFAULT_RULES else rules, role)
    }

    /** 이 차량 번호들이 규칙에 다 들어 있는가 — 탭에 규칙에 없는 새 차량이 보이면 즉시 새로 받는다 */
    fun covers(rules: List<Rule>, numbers: List<String>): Boolean {
        if (numbers.isEmpty()) return true
        var known = HashSet<String>()
        for (r in rules) known.add(r.no)
        for (n in numbers) if (!known.contains(n)) return false
        return true
    }
}
