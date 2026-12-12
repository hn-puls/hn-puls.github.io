/**
 * 배차 일정표 — 구글 시트 읽기·쓰기용 Apps Script (웹 앱) — v3 통합본
 * ────────────────────────────────────────────────────────────
 * 이 파일 하나로 앱과 시트가 양쪽으로 연동된다.
 *   · 읽기(doGet)  ?action=tabs            → {"ok":true,"tabs":["12-14","12-15",…]}
 *                  ?action=read&tab=12-15  → 그 탭 내용을 CSV 로 (gviz 의 1분 캐시를 건너뛴다)
 *   · 쓰기(doPost)  {secret, action:'dispatch', op:'add'|'edit'|'del', tab, veh, name, time,
 *                   route, matchTime, matchName}  → {"ok":true,"op":…,"row":…}
 *
 * 붙이는 방법 (한 번만)
 *  1) 구글 시트(1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k) → 확장 프로그램 → Apps Script
 *  2) 편집기의 기존 코드를 모두 지우고 이 파일 내용을 통째로 붙여넣고 저장
 *  3) 배포 → 배포 관리 → (연필) 편집 → 버전 '새 버전' → 배포
 *     · 다음 사용자로 실행: 나 · 액세스 권한: 모든 사용자
 *     → 주소(.../exec)는 그대로 유지된다. 주소가 바뀌었다면 앱 → ⚙ 설정 → 시트 자동 연동에 붙여넣기
 *  4) 확인: 브라우저에서 <주소>?action=tabs 를 열면 탭 목록 JSON 이 보인다.
 *
 * v4 에서 달라진 점 (지금 배포본과 같은 동작)
 *  · 배차가 **2행으로 세로 병합**된 탭(12-15 등)에서 병합에 가려진 아래 행에 쓰지 않는다.
 *    → 새 배차는 '병합의 윗행 + 네 칸 모두 빈' 첫 줄에 들어간다(예전엔 row 5 같은 가려진 행에 써서 화면에 안 보였다).
 *  · 읽기·매칭은 getDisplayValues() — getValues() 의 시간은 1899년 Date 라 서울 LMT(+8:27) 때문에
 *    '23:55' 가 어긋나 행을 못 찾았다.
 *  · (이름+시간)으로 행을 못 찾으면 그 차량 칸에서 그 시간의 행이 **딱 하나일 때만** 그 행으로 쓴다.
 *  · 이름 비교는 공백·보이지 않는 문자를 무시한다.
 *  · 병합된 칸을 건드리지 않는다(병합 영역의 왼쪽 위 칸에만 쓴다).
 *  · 시간은 'HH:MM' 으로 맞춰 쓴다(9:05 · 0905 · 오후 11:55 · Date 모두).
 *
 * v3 에서 더해진 것: 읽기(action=tabs / action=read)를 같은 웹 앱에 넣어 앱이 시트를 5초 안에 따라간다.
 */

var SHEET_ID = '1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k';
var SECRET = 'pickle-bus-2026';
var VERSION = 'v4';

/* ═══════════ 읽기 (앱이 시트를 바로 읽어 간다) ═══════════ */

function doGet(e) {
  var p = (e && e.parameter) || {};
  try {
    if (p.action === 'tabs') return out({ ok: true, tabs: tabNames() });
    if (p.action === 'read') {
      var csv = tabCsv(p.tab);
      if (csv === null) return out({ ok: false, error: 'tab not found: ' + p.tab });
      return ContentService.createTextOutput(csv).setMimeType(ContentService.MimeType.CSV);
    }
    return out({ ok: true, service: 'haenam-bus dispatch writer', version: VERSION, actions: ['tabs', 'read'] });
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
}

function tabNames() {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = ss.getSheets(), out = [], i;
  for (i = 0; i < sh.length; i++) out.push(sh[i].getName());
  return out;
}

/* 탭 하나를 화면에 보이는 그대로 CSV 로 (없는 탭이면 null) */
function tabCsv(tabName) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, tabName);
  if (!sh) return null;
  var rng = sh.getDataRange();
  if (rng.getNumRows() < 1) return '';
  var vals = rng.getDisplayValues(), out = [], r, c, row, cells;
  for (r = 0; r < vals.length; r++) {
    row = vals[r];
    cells = [];
    for (c = 0; c < row.length; c++) cells.push(csvCell(row[c]));
    out.push(cells.join(','));
  }
  return out.join('\n');
}

function csvCell(v) {
  var s = (v == null ? '' : String(v));
  if (s.indexOf('"') >= 0 || s.indexOf(',') >= 0 || s.indexOf('\n') >= 0 || s.indexOf('\r') >= 0) {
    return '"' + s.replace(/"/g, '""') + '"';
  }
  return s;
}

/* ═══════════ 쓰기 (앱에서 적은 배차를 시트에) ═══════════ */

function doPost(e) {
  try {
    var body = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (body.secret !== SECRET) return out({ ok: false, error: 'secret' });
    if (body.action !== 'dispatch') return out({ ok: false, error: 'action' });
    return out(applyDispatch(body));
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
}

function out(o) {
  return ContentService.createTextOutput(JSON.stringify(o))
    .setMimeType(ContentService.MimeType.JSON);
}

function normText(v) {
  if (v == null) return '';
  return String(v).replace(/\u00a0/g, ' ').replace(/^\s+|\s+$/g, '');
}

/* 이름 비교용: 공백·보이지 않는 문자를 모두 없앤다 */
function normKey(v) {
  return normText(v).replace(/[\s\u00a0\u200b\u200c\u200d\ufeff]+/g, '');
}

/* '8:00', '08:00', '0905', '오후 11:55', Date → 'HH:MM' */
function normTime(v) {
  if (v == null || v === '') return '';
  if (Object.prototype.toString.call(v) === '[object Date]') {
    var hh = v.getHours(), mm = v.getMinutes();
    return (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
  }
  var s = String(v);
  var pm = /(오후|PM)/i.test(s), am = /(오전|AM)/i.test(s);
  var m = /(\d{1,2})\s*[:：.]\s*(\d{1,2})/.exec(s);
  if (!m) {
    m = /^\s*(\d{1,2})\s*(\d{2})\s*$/.exec(s);       /* 0905 · 905 */
    if (!m) return '';
  }
  var h = parseInt(m[1], 10), mi = parseInt(m[2], 10);
  if (isNaN(h) || isNaN(mi) || h > 23 || mi > 59) return '';
  if (pm && h < 12) h += 12;
  else if (am && h === 12) h = 0;
  return (h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi;
}

function findSheet(ss, tabName) {
  var name = normText(tabName);
  if (name) {
    var sh = ss.getSheetByName(name);
    if (sh) return sh;
  }
  return null;
}

function isVehCell(v) {
  return /^\d{4}$/.test(normText(v).replace(/\s+/g, ''));
}

/* 헤더 행(차량 번호가 2개 이상 있는 행)과 그 차량의 열 위치(0부터)를 찾는다 */
function findVehColumn(grid, veh) {
  var r, c, nums, i;
  for (r = 0; r < Math.min(8, grid.length); r++) {
    nums = [];
    for (c = 0; c < grid[r].length; c++) {
      if (isVehCell(grid[r][c])) nums.push(c);
    }
    if (nums.length >= 2) {
      for (i = 0; i < nums.length; i++) {
        if (normText(grid[r][nums[i]]).replace(/\s+/g, '') === veh) return { row: r, col: nums[i] };
      }
      return { row: r, col: -1 };
    }
  }
  return { row: -1, col: -1 };
}

/* 쓸 행 찾기
   1) (이름 + 시간)이 같은 행
   2) 이름이 바뀌었을 수 있으니, 그 시간의 행이 그 차량 칸에 **하나뿐**이면 그 행
      (같은 시간에 두 사람이 있으면 잘못 덮어쓸 수 있어 건너뛴다) */
function findRow(grid, loc, matchName, matchTime) {
  var r, nm, tm, key = normKey(matchName), same = [], i;
  for (r = loc.row + 1; r < grid.length; r++) {
    nm = normText(grid[r][loc.col]);
    tm = normTime(grid[r][loc.col + 1]);
    if (key && normKey(nm) === key && (!matchTime || tm === matchTime)) return { row: r, how: 'name+time' };
    if (matchTime && tm === matchTime && (nm || normText(grid[r][loc.col + 2]))) same.push(r);
  }
  if (matchTime && same.length === 1) return { row: same[0], how: 'time-only' };
  return { row: -1, how: '' };
}

/* 병합된 칸을 건드리지 않고 한 줄(name·time·route·memo)을 쓴다.
   병합 영역은 왼쪽 위 칸에만 쓰고, 병합에 가려진 칸은 건너뛴다(건너뛴 칸은 응답에 남긴다). */
function writeLine(sh, row1, col1, vals) {
  var blocked = {}, i, r, c, m, mr = [];
  try { mr = sh.getRange(row1, col1, 1, 4).getMergedRanges() || []; } catch (err) { mr = []; }
  for (i = 0; i < mr.length; i++) {
    m = mr[i];
    if (m.getNumRows() <= 1 && m.getNumColumns() <= 1) continue;
    for (r = m.getRow(); r < m.getRow() + m.getNumRows(); r++) {
      for (c = m.getColumn(); c < m.getColumn() + m.getNumColumns(); c++) {
        if (r !== m.getRow() || c !== m.getColumn()) blocked[r + ',' + c] = true;
      }
    }
  }
  var skipped = [], wrote = [];
  for (i = 0; i < 4; i++) {
    r = row1; c = col1 + i;
    if (blocked[r + ',' + c]) { skipped.push(colName(c) + r); continue; }
    try {
      sh.getRange(r, c).setValue(vals[i] == null ? '' : vals[i]);
      wrote.push(colName(c) + r);
    } catch (err) {
      skipped.push(colName(c) + r);
    }
  }
  return { wrote: wrote, skipped: skipped };
}

function colName(n) {
  var s = '';
  while (n > 0) {
    var m = (n - 1) % 26;
    s = String.fromCharCode(65 + m) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

/* 병합 정보: 이 열에서 '위 칸과 병합돼 가려진 행'(lower)을 표시한다.
   12-15 같은 탭은 배차 하나가 2행으로 병합돼 있어서, 아래쪽 행에 쓰면 화면에 안 보인다. */
function mergeRows(sh, col) {
  var lower = {};
  var maxRow = 1;
  try { maxRow = sh.getMaxRows(); } catch (e) { maxRow = sh.getDataRange().getNumRows(); }
  var mr = [];
  try { mr = sh.getRange(1, col, maxRow, 1).getMergedRanges() || []; } catch (e) { mr = []; }
  for (var i = 0; i < mr.length; i++) {
    var m = mr[i];
    if (m.getNumRows() <= 1) continue;
    for (var r = m.getRow() + 1; r < m.getRow() + m.getNumRows(); r++) lower[r] = true;
  }
  return lower;
}

function applyDispatch(b) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, b.tab);
  if (!sh) return { ok: false, error: 'tab not found: ' + b.tab };

  /* 화면에 보이는 글자로 읽는다 — getValues() 는 시간을 1899년 Date 로 주는데
     서울 LMT(+8:27) 때문에 '23:55' 가 몇 분 어긋나 매칭이 실패한다. */
  var grid = sh.getDataRange().getDisplayValues();
  var veh = normText(b.veh).replace(/\s+/g, '');
  if (!veh) return { ok: false, error: 'vehicle empty' };
  var loc = findVehColumn(grid, veh);
  if (loc.row < 0) return { ok: false, error: 'vehicle header not found (no 4-digit numbers in first rows)' };
  if (loc.col < 0) return { ok: false, error: 'vehicle column not found: ' + veh };

  var col = loc.col + 1;                              /* 1-based */
  var mergeLower = mergeRows(sh, col);
  var matchTime = normTime(b.matchTime || b.time);
  var matchName = normText(b.matchName || b.name);
  var valName = normText(b.name);
  var valTime = normTime(b.time) || normText(b.time);
  var valRoute = normText(b.route);
  var found = findRow(grid, loc, matchName, matchTime);
  var row1 = found.row + 1;                            /* 1-based */

  if (b.op === 'del') {
    if (found.row < 0) return { ok: true, op: 'del', note: 'row not found (already gone)' };
    var dw = writeLine(sh, row1, col, ['', '', '', '']);
    SpreadsheetApp.flush();
    return { ok: true, op: 'del', row: row1, how: found.how, cleared: dw.wrote, skipped: dw.skipped };
  }

  if (b.op === 'edit') {
    if (found.row < 0) return { ok: false, error: 'row not found (edit)' };
    /* 시간을 안 바꿨으면 시트에 있던 표기 그대로 둔다(9:05 → 09:05 로 글씨가 바뀌지 않게) */
    var keepTime = normTime(grid[found.row][loc.col + 1]) === valTime ? normText(grid[found.row][loc.col + 1]) : '';
    var ew = writeLine(sh, row1, col, [valName, keepTime || valTime, valRoute, '']);
    SpreadsheetApp.flush();
    return { ok: true, op: 'edit', row: row1, how: found.how, wrote: ew.wrote, skipped: ew.skipped };
  }

  /* add: 같은 (시간, 이름) 행이 이미 있으면 중복으로 넣지 않는다 */
  if (found.row >= 0) return { ok: true, op: 'add', row: row1, note: 'already exists', how: found.how };

  var target = -1, r, nm, tm, rt, mm;
  for (r = loc.row + 1; r < grid.length; r++) {
    if (mergeLower[r + 1]) continue;                 /* 병합에 가려진 아래 행은 건너뛴다 */
    nm = normText(grid[r][loc.col]);
    tm = normText(grid[r][loc.col + 1]);
    rt = normText(grid[r][loc.col + 2]);
    mm = normText(grid[r][loc.col + 3]);
    if (!nm && !tm && !rt && !mm) { target = r; break; }
  }
  if (target < 0) target = Math.max(grid.length, loc.row + 1);   /* 표 아래 빈 줄이 없으면 맨 끝 */
  var aw = writeLine(sh, target + 1, col, [valName, valTime, valRoute, '']);
  SpreadsheetApp.flush();
  return { ok: true, op: 'add', row: target + 1, wrote: aw.wrote, skipped: aw.skipped };
}
