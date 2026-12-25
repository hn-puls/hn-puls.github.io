package io.github.hn_puls.app

import java.time.LocalDate

/** 배차 한 줄 — 웹앱 sndTodayItems·sndLine 과 같은 키·문구 모양
 *  cancel=true 는 취소 건 — 시간 칸이 '취소'면 time 이 비고, 목적지 칸에 '취소'가 들어가면 시간은 그대로 둔다.
 *  키 뒤에 |취소 가 붙어 같은 이름의 취소 전 줄과 구별된다(웹 sndTodayItems 키와 같은 모양). */
data class RunItem(val veh: String, val time: String, val name: String, val route: String, val memo: String = "", val cancel: Boolean = false) {
    val key: String get() = "$veh|$time|${name.replace(Regex("\\s+"), "")}" + (if (cancel) "|취소" else "")

    fun line(): String {
        val t = StringBuilder("[$veh" + "호 추가] ")
        if (time.isNotEmpty()) t.append(time).append(' ')
        t.append(name.replace(Regex("\\s+"), " "))
        if (route.isNotEmpty()) t.append(" · ").append(route.replace(Regex("\\s+"), " "))
        return t.toString().replace(Regex("\\s+"), " ").trim()
    }
}

/** 구글 시트 배차 탭 CSV 파서 (core.js parseDispatch 의 차량·배차 부분만 이식) */
object DispatchParser {
    private val TITLE_RE = Regex("(\\d{1,2})\\s*월\\s*(\\d{1,2})\\s*일\\s*\\(\\s*([일월화수목금토])\\s*\\)")
    private val TIME_RE = Regex("^\\d{1,2}[:：]\\d{2}$")
    private val PHONE_RE = Regex("0\\d{1,2}-\\d{3,4}-\\d{4}")
    private val VEH_RE = Regex("^(\\d{4})(?!\\d)([가-힣]*)$")
    private val PERSON_RE = Regex("^[가-힣]{2,5}$")
    private val BAD_NAME_RE = Regex("[※\\n\\r\\d()\\[\\]/·,]")

    /** 공백을 뺀 글자에 '취소'가 들어가면 취소 건 — 웹·Apps Script isCancelText 와 같은 규칙(취소 · 취소됨 · 취소 …) */
    fun isCancelText(s: String?): Boolean = (s ?: "").replace(Regex("\\s+"), "").contains("취소")

    fun parseCsv(text: String): List<List<String>> {
        var t = text
        if (t.isNotEmpty() && t[0] == '\uFEFF') t = t.substring(1)
        val rows = ArrayList<List<String>>()
        var row = ArrayList<String>()
        val cell = StringBuilder()
        var inQ = false
        var i = 0
        val n = t.length
        while (i < n) {
            val ch = t[i]
            if (inQ) {
                if (ch == '"') {
                    if (i + 1 < n && t[i + 1] == '"') { cell.append('"'); i++ } else inQ = false
                } else cell.append(ch)
            } else if (ch == '"') {
                inQ = true
            } else if (ch == ',') {
                row.add(cell.toString()); cell.setLength(0)
            } else if (ch == '\n') {
                row.add(cell.toString()); cell.setLength(0)
                rows.add(row); row = ArrayList()
            } else if (ch == '\r') {
                // skip
            } else cell.append(ch)
            i++
        }
        if (cell.isNotEmpty() || row.isNotEmpty()) {
            row.add(cell.toString()); rows.add(row)
        }
        return rows
    }

    fun isDispatch(grid: List<List<String>>): Boolean {
        for (r in 0 until minOf(6, grid.size)) {
            for (c in grid[r]) if (TITLE_RE.containsMatchIn(c)) return true
        }
        return false
    }

    private fun cell(row: List<String>?, i: Int): String {
        if (row == null || i < 0 || i >= row.size) return ""
        return row[i].trim()
    }

    private fun vehNo(cell: String): String {
        val s = cell.replace(Regex("\\s+"), "")
        val m = VEH_RE.matchEntire(s) ?: return ""
        return m.groupValues[1]
    }

    private fun personName(s: String): String {
        val v = s.replace(Regex("\\s+"), "")
        if (v.isEmpty() || !PERSON_RE.matches(v) || BAD_NAME_RE.containsMatchIn(v)) return ""
        return v
    }

    /** 시간 칸에 단독으로 적힌 4자리 차량번호 — 대체 차량 표기(예: 5330). 아니면 "".
     *  2026-12-25 지시: 차량 블록의 시간 칸에 단독 차량번호가 적혀 있으면 그 줄부터 그 블록의
     *  배차는 그 차량(대체 차량) 것으로 보고, 원래 차량은 그날 쉬는 날(휴무·대체)로 처리한다.
     *  웹 parseDispatch 의 vehReplaceNo 와 같은 규칙. */
    private fun vehReplaceNo(cell: String): String {
        val s = cell.replace(Regex("\\s+"), "").replace(Regex("\\.0+$"), "")
        return if (Regex("^\\d{4}$").matches(s)) s else ""
    }

    /** 이 탭에서 내 차량들(vehs)에 해당하는 배차만 뽑는다 — 취소 건도 cancel=true 로 포함한다 */
    fun runsForVehicles(grid: List<List<String>>, vehs: List<String>): List<RunItem> {
        if (vehs.isEmpty() || grid.isEmpty()) return emptyList()
        var headerRow = -1
        var vehCols: List<Pair<Int, String>> = emptyList()
        for (r in 0 until minOf(8, grid.size)) {
            val row = grid[r]
            val cols = ArrayList<Pair<Int, String>>()
            for (c in row.indices) {
                val vn = vehNo(row[c])
                if (vn.isNotEmpty()) cols.add(c to vn)
            }
            if (cols.size >= 2) { headerRow = r; vehCols = cols; break }
        }
        if (headerRow < 0 || vehCols.isEmpty()) return emptyList()

        val out = ArrayList<RunItem>()
        val want = vehs.toSet()
        for ((c, no) in vehCols) {
            var cur = no
            for (r in headerRow + 1 until grid.size) {
                val row = grid[r]
                val name = cell(row, c)
                val timeRaw = cell(row, c + 1)
                val route = cell(row, c + 2)
                val memo = cell(row, c + 3)
                if (name.isEmpty() && timeRaw.isEmpty() && route.isEmpty() && memo.isEmpty()) continue
                /* 대체 차량 표기(5330 등) — 이 줄부터 이 블록의 배차는 대체 차량 것. 표기 줄은 건너뛴다. */
                val sub = vehReplaceNo(timeRaw)
                if (sub.isNotEmpty()) { cur = sub; continue }
                if (cur !in want) continue
                val timeNorm = timeRaw.replace(Regex("\\s+"), "")
                val isTime = TIME_RE.matches(timeNorm)
                /* 취소 건 — 시간 칸에 '취소'(시간 없음) 이거나, 목적지(출발·도착) 칸에 '취소'가 들어간 경우
                   (시간은 그대로 두고 취소). 시간 칸의 '취소' 글자는 동승자 이름으로도 읽지 않는다. */
                val cancelTime = !isTime && isCancelText(timeRaw)
                val cancelRoute = isCancelText(route)
                val cancel = cancelTime || cancelRoute
                val ride = if (!isTime && !cancel && name.isNotEmpty() && route.isEmpty()) personName(timeRaw) else ""
                val isRun = isTime || (cancel && (name.isNotEmpty() || route.isNotEmpty())) ||
                    (name.isNotEmpty() && (route.isNotEmpty() || ride.isNotEmpty() ||
                        (timeRaw.isEmpty() && !PHONE_RE.containsMatchIn(name))))
                if (!isRun) continue
                if (name.isEmpty()) continue
                val itemTime = if (isTime) timeNorm else ""
                out.add(RunItem(cur, itemTime, name, route, memo, cancel))
            }
        }
        return out.distinctBy { it.key }
    }

    /** 이 탭 머리글의 차량 번호들(보이는 순서·중복 없음) — 규칙에 없는 새 차량이 생겼는지 볼 때 쓴다
     *  (runsForVehicles 와 같은 머리글 찾기 규칙: 위 8줄 안에서 4자리 번호가 둘 이상 있는 줄).
     *  시간 칸에 단독 차량번호로 적힌 대체 차량(5330 등)도 함께 넣는다 — 새 대체 차량이면 규칙을 새로 받는다. */
    fun headerVehicles(grid: List<List<String>>): List<String> {
        if (grid.isEmpty()) return emptyList()
        var hr = -1
        var blockCols: List<Pair<Int, String>> = emptyList()
        for (r in 0 until minOf(8, grid.size)) {
            val row = grid[r]
            val cols = ArrayList<Pair<Int, String>>()
            for (c in row.indices) {
                val vn = vehNo(row[c])
                if (vn.isNotEmpty()) cols.add(c to vn)
            }
            if (cols.size >= 2) { hr = r; blockCols = cols; break }
        }
        if (hr < 0) return emptyList()
        val out = ArrayList<String>()
        for ((_, vn) in blockCols) if (!out.contains(vn)) out.add(vn)
        for ((c, _) in blockCols) {
            for (r in hr + 1 until grid.size) {
                val sub = vehReplaceNo(cell(grid[r], c + 1))
                if (sub.isNotEmpty() && !out.contains(sub)) out.add(sub)
            }
        }
        return out
    }

    /** 오늘(KST) 날짜 탭 이름 찾기 — '12-16' · '12/16' · '12.16' */
    private val TAB_RE = Regex("^(\\d{1,2})\\s*[-/.]\\s*(\\d{1,2})$")

    fun findTodayTab(tabs: List<String>, today: LocalDate): String? {
        for (name in tabs) {
            val m = TAB_RE.matchEntire(name.trim()) ?: continue
            val mo = m.groupValues[1].toIntOrNull() ?: continue
            val da = m.groupValues[2].toIntOrNull() ?: continue
            if (mo == today.monthValue && da == today.dayOfMonth) return name
        }
        return null
    }
}
