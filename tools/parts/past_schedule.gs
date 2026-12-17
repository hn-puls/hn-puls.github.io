/* ═══════════ 지난 날짜 스케줄표 (admin_past) — 관리자만 (2026-12-17 추가, 저장소 apps-script.gs 와 같은 코드) ═══════════
   · date 없음 : 오늘 이전 날짜 목록 — 배차 시트의 날짜 탭(**숨김 탭 포함**) + 저장된 스냅샷(stats.snap.v1.*)
   · date 있음 : 그 날짜 배차표를 화면 그대로 CSV 로. 숨긴 탭도 읽고, 탭이 지워졌으면 스냅샷으로 되살린다.
   관리자 토큰이 아니면 doGet 이 forbidden, 토큰이 없거나 틀리면 unauthorized. */

function searchHit_(key, low, name, route, veh) {
  if (key && normKey(name).indexOf(key) >= 0) return true;
  if (key && veh && String(veh).indexOf(key) >= 0) return true;
  if (low && String(route).toLowerCase().indexOf(low) >= 0) return true;
  return false;
}

function adminPast(p) {
  var iso = normText(p && p.date);
  if (!iso) return adminPastList_();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return { ok: false, error: 'date_invalid' };
  return adminPastDay_(iso);
}

function adminPastList_() {
  var today = kstToday();
  var ss = SpreadsheetApp.openById(SHEET_ID), shs = ss.getSheets();
  var idx = statIndexLoad(), out = {}, list = [], i, d, k;
  for (i = 0; i < shs.length; i++) {
    var sh = shs[i], nm = sh.getName();
    if (sheetProtected_(nm)) continue;                      /* 달력·명부·사본·예약현황은 배차 날짜 탭이 아니다 */
    d = dateFromTabName(nm);
    if (!d || d >= today) continue;                         /* 오늘·앞으로는 지난 날짜가 아니다 */
    var hid = false;
    try { hid = (typeof sh.isSheetHidden === 'function') ? !!sh.isSheetHidden() : false; } catch (errH) { hid = false; }
    var snap = statSnapLoad(d), runs = 0;
    if (snap && snap.v) runs = parseInt(snap.n, 10) || 0;
    else {
      /* 스냅샷이 아직 없는 탭만 표를 읽어 건수를 센다(목록을 열 때마다 모든 탭을 읽지 않는다) */
      try { runs = gridRunCount_(sh.getDataRange().getDisplayValues()); } catch (errG) { runs = 0; }
    }
    out[d] = { d: d, tab: nm, hidden: hid, runs: runs, source: 'tab' };
  }
  for (i = 0; i < idx.dates.length; i++) {
    d = idx.dates[i];
    if (!d || d >= today || out[d]) continue;
    var s2 = statSnapLoad(d);
    out[d] = { d: d, tab: (s2 && s2.tab) ? String(s2.tab) : '', hidden: false,
      runs: s2 ? (parseInt(s2.n, 10) || 0) : 0, source: 'snap' };   /* 탭이 지워지고 스냅샷만 남은 날 */
  }
  for (k in out) if (out.hasOwnProperty(k)) list.push(out[k]);
  list.sort(function (a, b) { return a.d < b.d ? 1 : (a.d > b.d ? -1 : 0); });   /* 최신 날짜부터 */
  return { ok: true, today: today, count: list.length, dates: list };
}

function adminPastDay_(iso) {
  var today = kstToday();
  var ss = SpreadsheetApp.openById(SHEET_ID), tab = dateTabOf_(ss, iso), grid = null, hidden = false, src = '';
  if (tab) {
    var sh = findSheet(ss, tab);
    try { hidden = !!(sh && typeof sh.isSheetHidden === 'function' && sh.isSheetHidden()); } catch (errH) { hidden = false; }
    try { grid = tabGrid(tab); } catch (errR) { grid = null; }
    src = 'tab';
  }
  var snap = null;
  if (!grid || !grid.length) {
    snap = statSnapLoad(iso);
    grid = snapGrid_(iso, snap);
    if (grid && grid.length) src = 'snap';
    else src = '';
    if (!tab && snap && snap.tab) tab = String(snap.tab);
  }
  if (!grid || !grid.length) return { ok: true, date: iso, found: false, today: today };
  var out = { ok: true, date: iso, found: true, tab: tab || '', hidden: hidden, past: iso < today,
    source: src, csv: csvFromGrid(grid), runs: gridRunCount_(grid) };
  if (src === 'snap') out.rows = snapRows_(snap);           /* 클라이언트 CSV 해석이 비면 이 줄들로 그린다 */
  return out;
}

function snapGrid_(iso, snap) {
  if (!snap || !snap.v) return null;
  var nos = [], k, i, j, runs, maxN = 0;
  for (k in snap.v) if (snap.v.hasOwnProperty(k)) nos.push(String(k));
  if (!nos.length) return null;
  nos.sort();
  var y = parseInt(iso.slice(0, 4), 10), mo = parseInt(iso.slice(5, 7), 10), dd = parseInt(iso.slice(8, 10), 10);
  var wd = '일월화수목금토'.charAt(new Date(Date.UTC(y, mo - 1, dd)).getUTCDay());
  var width = 1 + nos.length * 4 + 4, grid = [], row, c;
  row = [];
  for (c = 0; c < width; c++) row.push('');
  row[0] = mo + '월 ' + dd + '일 (' + wd + ')';         /* 제목 — 화면 머리와 같은 모양 */
  grid.push(row);
  row = [];
  for (c = 0; c < width; c++) row.push('');
  for (i = 0; i < nos.length; i++) row[1 + i * 4] = nos[i];   /* 차량 머리줄(이름·시각·구간 세 칸 간격) */
  grid.push(row);
  for (i = 0; i < nos.length; i++) {
    runs = snap.v[nos[i]] || [];
    if (runs.length > maxN) maxN = runs.length;
  }
  for (j = 0; j < maxN; j++) {
    row = [];
    for (c = 0; c < width; c++) row.push('');
    for (i = 0; i < nos.length; i++) {
      runs = snap.v[nos[i]] || [];
      if (j >= runs.length) continue;
      row[1 + i * 4] = String(runs[j][1] == null ? '' : runs[j][1]);        /* 이름 */
      row[2 + i * 4] = String(runs[j][0] == null ? '' : runs[j][0]);        /* 시각 */
      row[3 + i * 4] = String(runs[j][2] == null ? '' : runs[j][2]);        /* 구간 */
    }
    grid.push(row);
  }
  return grid;
}

function snapRows_(snap) {
  var out = [], nos = [], k, i, runs;
  if (!snap || !snap.v) return out;
  for (k in snap.v) if (snap.v.hasOwnProperty(k)) nos.push(String(k));
  nos.sort();
  for (i = 0; i < nos.length; i++) {
    runs = snap.v[nos[i]] || [];
    out.push({ v: nos[i], r: runs });
  }
  return out;
}
