package io.github.hn_puls.app

/**
 * 📅 달력 탭 CSV 그리드 → 날짜별 일정 글 (v2.1.15)
 *
 * 웹 `index.html` 의 parseCalendar(일정 글 부분)를 그대로 옮긴 순수 Kotlin 이다.
 * 네이티브 기상 알람이 그 날 3329/박대리 연차를 스스로 판단할 때 쓴다.
 */
object SheetCalendar {
    private val WD = listOf("일", "월", "화", "수", "목", "금", "토")
    private val NUM_RE = Regex("^(\\d{1,2})(?:\\s+(.*))?$")
    private val TITLE_RE = Regex("(\\d{4})\\s*년\\s*(\\d{1,2})\\s*월")
    private val BLANK_LABEL = Regex("^[./\\-·\\s]*$")
    private val LEAVE_RE = Regex("연차|휴가|반차|병가|월차|대체휴무")

    private fun cell(row: List<String>?, i: Int): String {
        if (row == null || i < 0 || i >= row.size) return ""
        return row[i].trim()
    }

    /** 맨 위 두 줄의 'YYYY년 M월' → (년, 월), 못 찾으면 (null, null) */
    fun titleYM(grid: List<List<String>>): Pair<Int?, Int?> {
        val head = StringBuilder()
        for (r in 0 until minOf(2, grid.size)) {
            for (c in grid[r]) head.append(c).append(' ')
        }
        val m = TITLE_RE.find(head.toString()) ?: return Pair(null, null)
        return Pair(m.groupValues[1].toIntOrNull(), m.groupValues[2].toIntOrNull())
    }

    /** 달력 그리드 → 날짜(1~31)별 글 목록 — 요일 줄(일~토)을 찾아 열을 스스로 잡는다 */
    fun parseDays(grid: List<List<String>>): Map<Int, List<String>> {
        var col0 = -1
        var hdr = -1
        for (r in grid.indices) {
            val row = grid[r]
            val lim = maxOf(row.size, 8)
            for (c in 0 until lim - 6) {
                var ok = true
                for (i in 0 until 7) {
                    if (cell(row, c + i) != WD[i]) { ok = false; break }
                }
                if (ok) { hdr = r; col0 = c; break }
            }
            if (hdr >= 0) break
        }
        if (col0 < 0) col0 = 1
        val start = if (hdr >= 0) hdr + 1 else 0
        var nxt = 1

        class Week(val r: Int, val nums: List<Pair<Int, Int>>)   // (열, 날짜)

        val weeks = ArrayList<Week>()
        for (r in start until grid.size) {
            val row = grid[r]
            val nums = ArrayList<Pair<Int, Int>>()
            for (c in col0 until col0 + 7) {
                val v = cell(row, c)
                val m = NUM_RE.matchEntire(v) ?: continue
                val d = m.groupValues[1].toIntOrNull() ?: continue
                if (d in 1..31) nums.add(c to d)
            }
            if (nums.isEmpty()) continue
            var has = false
            var mx = 0
            for ((_, d) in nums) { if (d == nxt) has = true; if (d > mx) mx = d }
            if (has) { weeks.add(Week(r, nums)); nxt = mx + 1 }
        }

        val days = LinkedHashMap<Int, ArrayList<String>>()
        for (wi in weeks.indices) {
            val wr = weeks[wi]
            val end = if (wi + 1 < weeks.size) weeks[wi + 1].r else grid.size
            val colmap = HashMap<Int, Int>()
            for ((c, d) in wr.nums) {
                colmap[c] = d
                val v = cell(grid[wr.r], c)
                val m = NUM_RE.matchEntire(v)
                val lbl = (m?.groupValues?.get(2) ?: "").trim()
                if (lbl.isNotEmpty()) {
                    val list = days.getOrPut(d) { ArrayList() }
                    if (!list.contains(lbl)) list.add(lbl)
                }
            }
            for (rr in wr.r + 1 until end) {
                for ((c, d) in colmap) {
                    val vv = cell(grid[rr], c)
                    if (vv.isEmpty()) continue
                    val list = days.getOrPut(d) { ArrayList() }
                    if (!list.contains(vv)) list.add(vv)
                }
            }
        }

        val out = LinkedHashMap<Int, List<String>>()
        for ((d, list) in days) {
            val arr = list.filter { !BLANK_LABEL.matches(it) }
            if (arr.isNotEmpty()) out[d] = arr
        }
        return out
    }

    /** 연차·휴가 글인가 — 웹 calKindOf 의 'lv' 와 같은 낱말 */
    fun isLeaveLabel(text: String?): Boolean = LEAVE_RE.containsMatchIn(text ?: "")

    /** 그 날 박대리(또는 3329) 연차 라벨 — 없으면 '' */
    fun leaveOn(days: Map<Int, List<String>>, day: Int, names: List<String> = listOf("박대리", "3329")): String {
        val labels = days[day] ?: return ""
        for (lab in labels) {
            if (!isLeaveLabel(lab)) continue
            val flat = lab.replace(Regex("\\s+"), "")
            for (nm in names) {
                val n = nm.replace(Regex("\\s+"), "")
                if (n.isNotEmpty() && flat.contains(n)) return lab
            }
        }
        return ""
    }

    /**
     * 탭 이름들에서 그 달(년·월)의 달력 탭 이름 찾기 —
     * '12월달력' · '27년 01월' · '11월달력' · '2027년 1월' 같은 이름을 읽는다.
     * 연도가 적힌 이름은 연도까지 맞아야 하고, 월만 있는 이름은 후보(없을 때만)로 둔다.
     */
    fun findTab(tabs: List<String>, year: Int, month: Int): String? {
        var fallback: String? = null
        for (raw in tabs) {
            val nm = raw.trim()
            if (nm.isEmpty()) continue
            val isCal = nm.contains("달력") || Regex("\\d{1,2}\\s*월").containsMatchIn(nm)
            if (!isCal) continue
            val m = Regex("(\\d{2,4})\\s*년\\s*(\\d{1,2})\\s*월").find(nm)
            if (m != null) {
                val yy = m.groupValues[1].toIntOrNull() ?: continue
                val y = if (yy < 100) 2000 + yy else yy
                val mo = m.groupValues[2].toIntOrNull() ?: continue
                if (y == year && mo == month) return nm
                continue
            }
            val m2 = Regex("(\\d{1,2})\\s*월").find(nm)
            if (m2 != null) {
                val mo = m2.groupValues[1].toIntOrNull() ?: continue
                if (mo == month && fallback == null) fallback = nm
            }
        }
        return fallback
    }
}
