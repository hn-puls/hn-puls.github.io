/**
 * 배차 일정표 — 구글 시트 쓰기용 Apps Script (웹 앱)
 * ────────────────────────────────────────────────────────────
 * 앱의 [설정 → 시트 자동 연동]에 이 웹 앱 주소를 넣으면,
 * 앱에서 추가·수정·삭제한 배차가 이 시트에 그대로 기록됩니다.
 *
 * 붙이는 방법
 *  1) 구글 시트(1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k)를 연다
 *  2) 확장 프로그램 → Apps Script → 이 파일 내용을 통째로 붙여넣고 저장
 *  3) 배포 → 새 배포 → 유형 '웹 앱'
 *     · 다음 사용자로 실행: 나
 *     · 액세스 권한: 모든 사용자
 *     → 배포 → 나오는 '웹 앱' 주소(.../exec) 복사
 *  4) 앱 → 설정 → 시트 자동 연동 칸에 그 주소를 붙여넣고 [저장]
 *
 * 주의: 이 파일은 앱 저장소에 함께 올려 둔 안내용 코드입니다.
 *       실제 시트에 붙여서 배포하기 전에는 검증되지 않았습니다(테스트 불가).
 *       처음 한 번은 앱에서 시험용 배차 하나를 추가해 시트에 제대로 들어가는지 확인하세요.
 */

var SHEET_ID = '1266ULhomx3moh3rtH8zAMsT_NxbiVw6tKK8FsCrYe8k';
var SECRET = 'pickle-bus-2026';

function doGet() {
  return out({ ok: true, service: 'haenam-bus dispatch writer' });
}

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

/* '8:00', '08:00', Date → 'HH:MM' */
function normTime(v) {
  if (v == null || v === '') return '';
  if (Object.prototype.toString.call(v) === '[object Date]') {
    var hh = v.getHours(), mm = v.getMinutes();
    return (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
  }
  var m = /(\d{1,2})\s*[:：.]\s*(\d{1,2})/.exec(String(v));
  if (!m) return '';
  var h = parseInt(m[1], 10), mi = parseInt(m[2], 10);
  if (isNaN(h) || isNaN(mi)) return '';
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

/* 헤더 행(차량 번호가 2개 이상 있는 행)과 그 차량의 열 위치를 찾는다 */
function findVehColumn(grid, veh) {
  var r, c, nums;
  for (r = 0; r < Math.min(8, grid.length); r++) {
    nums = [];
    for (c = 0; c < grid[r].length; c++) {
      if (/^\d{4}$/.test(normText(grid[r][c]).replace(/\s+/g, ''))) nums.push(c);
    }
    if (nums.length >= 2) {
      for (var i = 0; i < nums.length; i++) {
        if (normText(grid[r][nums[i]]).replace(/\s+/g, '') === veh) {
          return { row: r, col: nums[i] };
        }
      }
      return { row: r, col: -1 };
    }
  }
  return { row: -1, col: -1 };
}

function applyDispatch(b) {
  var ss = SpreadsheetApp.openById(SHEET_ID);
  var sh = findSheet(ss, b.tab);
  if (!sh) return { ok: false, error: 'tab not found: ' + b.tab };

  var grid = sh.getDataRange().getValues();
  var veh = normText(b.veh).replace(/\s+/g, '');
  var loc = findVehColumn(grid, veh);
  if (loc.row < 0 || loc.col < 0) return { ok: false, error: 'vehicle column not found: ' + veh };

  var col = loc.col + 1;               /* 1-based */
  var matchTime = normTime(b.matchTime || b.time);
  var matchName = normText(b.matchName || b.name);
  var valName = normText(b.name);
  var valTime = normTime(b.time) || normText(b.time);
  var valRoute = normText(b.route);
  var valMemo = '';

  /* 원본 행 찾기: (시간, 이름)이 같은 행 */
  var found = -1, r, nm, tm;
  for (r = loc.row + 1; r < grid.length; r++) {
    nm = normText(grid[r][loc.col]);
    tm = normTime(grid[r][loc.col + 1]);
    if (matchName && nm === matchName && (!matchTime || tm === matchTime)) { found = r; break; }
    if (!matchName && matchTime && tm === matchTime) { found = r; break; }
  }

  if (b.op === 'del') {
    if (found < 0) return { ok: true, op: 'del', note: 'row not found (already gone)' };
    sh.getRange(found + 1, col, 1, 4).setValues([['', '', '', '']]);
    SpreadsheetApp.flush();
    return { ok: true, op: 'del', row: found + 1 };
  }

  if (b.op === 'edit') {
    if (found < 0) return { ok: false, error: 'row not found (edit)' };
    sh.getRange(found + 1, col, 1, 4).setValues([[valName, valTime, valRoute, valMemo]]);
    SpreadsheetApp.flush();
    return { ok: true, op: 'edit', row: found + 1 };
  }

  /* add: 같은 (시간, 이름)이 이미 있으면 중복으로 넣지 않는다 */
  if (found >= 0) return { ok: true, op: 'add', row: found + 1, note: 'already exists' };

  var target = -1;
  for (r = loc.row + 1; r < grid.length; r++) {
    nm = normText(grid[r][loc.col]);
    tm = normText(grid[r][loc.col + 1]);
    var rt = normText(grid[r][loc.col + 2]);
    var mm = normText(grid[r][loc.col + 3]);
    if (!nm && !tm && !rt && !mm) { target = r; break; }
  }
  if (target < 0) target = grid.length;      /* 표 아래 빈 줄이 없으면 맨 끝에 붙인다 */
  sh.getRange(target + 1, col, 1, 4).setValues([[valName, valTime, valRoute, valMemo]]);
  SpreadsheetApp.flush();
  return { ok: true, op: 'add', row: target + 1 };
}
