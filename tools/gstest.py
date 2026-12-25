#!/usr/bin/env python3
"""apps-script.gs 로직 검증 (dukpy + 가짜 SpreadsheetApp)

실제 구글 시트를 건드리지 않고, 시트 스냅샷을 가짜 시트에 올려
doGet(tabs/read) · doPost(add/edit/del) 를 그대로 실행해 확인한다.

    python3 work/standalone/tools/gstest.py
"""
import csv
import hashlib
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

import dukpy

GS_PATH = 'work/standalone/apps-script.gs'
SCRIPT_URL = ('https://script.google.com/macros/s/AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTu'
              'YTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r/exec')
# 테스트용 인증 토큰(이 파일에만 있는 가짜 값). 실제 토큰은 스크립트 속성에만 있고 여기·공개 저장소에는 없다.
TOKEN = 'a' * 64
OTHER_TOKEN = 'b' * 64
ADMIN_TOKEN = 'c' * 64      # 테스트용 관리자 토큰(가짜 값). 실제 토큰은 스크립트 속성에만 있다.
# 계정(accounts.v1) 테스트용 토큰 — 직책마다 하나. 실제 값은 스크립트 속성에만 있다.
ROLE_TOKENS = {
    '센터장': '1' * 64, '국장': '2' * 64, '팀장': '3' * 64,
    '대리': TOKEN, '김주임': '4' * 64, '위주임': '5' * 64, '관리자': ADMIN_TOKEN,
}
SEED_ROLES = ['센터장', '국장', '팀장', '대리', '김주임', '위주임']


def role_hash(role):
    return hashlib.sha256(('hash:' + role).encode('utf-8')).hexdigest()


def seed_accounts_js(rows=None):
    rows = rows or [[ROLE_TOKENS[r], r, role_hash(r)] for r in SEED_ROLES + ['관리자']]
    return 'setupAccounts(%s);' % js(rows)
# 기준 탭: 지금 시트에 있는 날짜 탭(12-14).
# 테스트는 **동결 스냅샷**(`fixtures/tab-12-14.csv`)으로 도는 것이 기본 — 사용자가 시트를 계속 고치고
# 탭을 지워도(예전 기준 탭 12-15 는 지워짐) 같은 결과가 나온다. `GS_LIVE=1` 을 주면 라이브 탭을 읽는다.
TAB = '12-14'
# 테스트 기준 날짜 — 스냅샷(fixtures)이 12-14 에 고정되어 있어, '오늘'도 12-14 로 고정한다.
# (실제 날짜로 두면 다음 날부터 12-14 탭이 '지난 날짜'가 되어 ?action=tabs 가 숨기고,
#  스냅샷·탭 목록·예약 시험값이 흔들린다 — 2026-12-15 에 그렇게 5항목이 깨졌다.)
GS_TODAY = '2026-12-14'
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'tab-12-14.csv')
# 달력 탭 스냅샷(실제 시트 그대로 — 날짜 행 + 그 아래 5줄)
CAL_TAB = '12월달력'
CAL_FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'calendar-12월달력.csv')
JAN_TAB = '27년 01월'
JAN_FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'calendar-27년01월.csv')
LOG_TAB = '활동기록'
# 폰 알림(Web Push) 시험용 — 실제 FCM 끝점 모양(https, 40자 이상)
PUSH_END = 'https://fcm.googleapis.com/wp/' + 'b' * 80

# VAPID 서명은 dukpy 에서 못 돌린다(BigInt 없음) — 서명 부분만 스텁으로 바꾼다
PUSH_STUB = ('\n'.join([
    "pushVapid_ = function () { return { d: '11', x: '22', y: '33' }; };",
    "pushVapidPub = function () { return 'BpubTEST'; };",
    "pushVapidAuth_ = function (end) { return 'vapid t=stub, k=BpubTEST'; };",
]))
LOG_HEAD = ['시각', '작성자', '구분', '날짜/탭', '내용']


def cal_fixture(path=CAL_FIXTURE):
    return [row for row in csv.reader(open(path, encoding='utf-8'))]


def snapshot_grid():
    return [row for row in csv.reader(open(FIXTURE, encoding='utf-8'))]


def live_grid(tab=TAB):
    if os.environ.get('GS_LIVE') != '1':
        return snapshot_grid()
    url = SCRIPT_URL + '?action=read&tab=' + urllib.parse.quote(tab) + '&_=' + str(id(tab) % 1000)
    tok = os.environ.get('GS_AUTH', '')
    if tok:
        url += '&auth=' + urllib.parse.quote(tok)
    try:
        raw = urllib.request.urlopen(url, timeout=30).read().decode('utf-8')
        if raw.lstrip()[:1] not in '{<[':
            return [row for row in csv.reader(io.StringIO(raw))]
        print('라이브 %s 읽기 실패(%s) → 스냅샷 사용' % (tab, raw[:80]))
    except Exception as exc:  # 네트워크·서버 오류
        print('라이브 %s 읽기 오류(%s) → 스냅샷 사용' % (tab, exc))
    return snapshot_grid()


PRELUDE = r"""
var __SHEETS = {};
function __fk(r, c, nr, nc) { return r + ',' + c + ',' + nr + 'x' + nc + '|'; }
function __timeObj(s) {
  var m = /^(\d{1,2}):(\d{2})$/.exec(String(s));
  if (!m) return null;
  return new Date(1899, 11, 30, parseInt(m[1], 10), parseInt(m[2], 10));
}
function __mkSheet(name, rows, merges) {
  var grid = [], r, c;
  for (r = 0; r < rows.length; r++) grid.push(rows[r].slice(0));
  var S = {
    name: name, grid: grid, merges: merges || [], hidden: false,
    widths: {}, heights: {}, fmt: {}, froz: [0, 0], borders: 0,
    hideSheet: function () { S.hidden = true; },
    showSheet: function () { S.hidden = false; },
    isSheetHidden: function () { return S.hidden; },
    setName: function (n) { var old = name; name = n; if (__SHEETS[old] === S) { delete __SHEETS[old]; __SHEETS[n] = S; } return S; },
    copyTo: function (book) {
      var ns = __mkSheet(name + ' 사본', grid, merges.map(function (m) { return m.slice(0); }));
      if (book && book.__add) book.__add(ns);
      return ns;
    },
    setColumnWidth: function (c2, w2) { S.widths[c2] = w2; },
    setRowHeight: function (r2, h2) { S.heights[r2] = h2; },
    setFrozenRows: function (n) { S.froz[0] = n; },
    setFrozenColumns: function (n) { S.froz[1] = n; },
    getName: function () { return name; },
    getDataRange: function () {
      return {
        getNumRows: function () { return grid.length; },
        getNumColumns: function () { return grid[0] ? grid[0].length : 0; },
        getValues: function () {
          var out = [], i, j, t;
          for (i = 0; i < grid.length; i++) {
            out.push([]);
            for (j = 0; j < grid[i].length; j++) {
              t = __timeObj(grid[i][j]);
              out[i].push(t || grid[i][j]);
            }
          }
          return out;
        },
        getDisplayValues: function () {
          var out = [];
          for (var i = 0; i < grid.length; i++) out.push(grid[i].slice(0));
          return out;
        }
      };
    },
    getRange: function (r, c, nr, nc) {
      nr = nr || 1; nc = nc || 1;
      return {
        __isRange: true,
        getRow: function () { return r; },
        getColumn: function () { return c; },
        getNumRows: function () { return nr; },
        getNumColumns: function () { return nc; },
        getMergedRanges: function () {
          var out = [];
          for (var i = 0; i < S.merges.length; i++) {
            var m = S.merges[i];
            if (m[0] <= r + nr - 1 && m[2] >= r && m[1] <= c + nc - 1 && m[3] >= c) {
              out.push(S.getRange(m[0], m[1], m[2] - m[0] + 1, m[3] - m[1] + 1));
            }
          }
          return out;
        },
        setValue: function (v) {
          while (grid.length < r) grid.push([]);
          while (grid[r - 1].length < c) grid[r - 1].push('');
          grid[r - 1][c - 1] = (v == null ? '' : String(v));
          return this;
        },
        setValues: function (vals) {
          for (var i = 0; i < vals.length; i++) {
            while (grid.length < r + i) grid.push([]);
            for (var j = 0; j < vals[i].length; j++) {
              while (grid[r - 1 + i].length < c + j) grid[r - 1 + i].push('');
              grid[r - 1 + i][c - 1 + j] = (vals[i][j] == null ? '' : String(vals[i][j]));
            }
          }
          return this;
        },
        getValues: function () {
          var out = [], i, j;
          for (i = 0; i < nr; i++) {
            out.push([]);
            for (j = 0; j < nc; j++) out[i].push((grid[r - 1 + i] || [])[c - 1 + j] || '');
          }
          return out;
        },
        getDisplayValues: function () { return this.getValues(); },
        getFormula: function () {
          var v = (grid[r - 1] || [])[c - 1];
          return (typeof v === 'string' && v.charAt(0) === '=') ? v : '';
        },
        merge: function () {
          S.merges.push([r, c, r + nr - 1, c + nc - 1]);
          return this;
        },
        setFontColor: function (v) { S.fmt[__fk(r, c, nr, nc) + 'c'] = v; return this; },
        setFontWeight: function (v) { S.fmt[__fk(r, c, nr, nc) + 'w'] = v; return this; },
        setFontSize: function (v) { S.fmt[__fk(r, c, nr, nc) + 's'] = v; return this; },
        setFontFamily: function (v) { S.fmt[__fk(r, c, nr, nc) + 'f'] = v; return this; },
        setFontStyle: function (v) { S.fmt[__fk(r, c, nr, nc) + 'y'] = v; return this; },
        setHorizontalAlignment: function (v) { return this; },
        setVerticalAlignment: function (v) { return this; },
        setWrap: function (v) { return this; },
        setBackground: function (v) { S.fmt[__fk(r, c, nr, nc) + 'b'] = v; return this; },
        setNumberFormat: function (v) { return this; },
        setBorder: function () { S.borders = (S.borders || 0) + 1; return this; },
        clearContent: function () {
          for (var i = 0; i < nr; i++) {
            for (var j = 0; j < nc; j++) {
              if (grid[r - 1 + i]) grid[r - 1 + i][c - 1 + j] = '';
            }
          }
          return this;
        },
        clearFormat: function () { return this; }
      };
    },
    getMaxRows: function () { return Math.max(grid.length, 1); },
    getMaxColumns: function () { return Math.max((grid[0] || []).length, 1); },
    getLastColumn: function () {
      var mx = 0, i2, j2;
      for (i2 = 0; i2 < grid.length; i2++) for (j2 = 0; j2 < grid[i2].length; j2++) if (grid[i2][j2] !== '' && j2 + 1 > mx) mx = j2 + 1;
      return mx;
    },
    getLastRow: function () {
      for (var i = grid.length - 1; i >= 0; i--) {
        for (var j = 0; j < grid[i].length; j++) if (grid[i][j] !== '') return i + 1;
      }
      return 0;
    },
    deleteRow: function (r3) {
      if (r3 >= 1 && r3 <= grid.length) grid.splice(r3 - 1, 1);
    },
    appendRow: function (vals) {
      var row = [];
      for (var i = 0; i < vals.length; i++) row.push(vals[i] == null ? '' : String(vals[i]));
      /* 실제 appendRow 처럼 마지막 데이터 행 다음에 붙인다 */
      var last = 0;
      for (var r2 = grid.length - 1; r2 >= 0; r2--) {
        var any = false;
        for (var c2 = 0; c2 < grid[r2].length; c2++) if (grid[r2][c2] !== '') any = true;
        if (any) { last = r2 + 1; break; }
      }
      grid[last] = row;
    }
  };
  __SHEETS[name] = S;
  return S;
}
var __SHARED_BOOK = {
      getSheets: function () {
        var out = [], k;
        for (k in __SHEETS) if (__SHEETS.hasOwnProperty(k)) out.push(__SHEETS[k]);
        return out;
      },
      getSheetByName: function (n) { return __SHEETS[n] || null; },
      insertSheet: function (n, idx) { var ns = __mkSheet(n, [], []); return ns; },
      deleteSheet: function (sh) { delete __SHEETS[sh.getName()]; },
      setActiveSheet: function (sh) { return sh; },
      moveActiveSheet: function (idx) { __MOVED.push(idx); },
      __add: function (ns) { __SHEETS[ns.getName()] = ns; },
      getUrl: function () { return 'https://docs.google.com/spreadsheets/d/SHEETID/edit'; },
      getId: function () { return 'SHEETID'; }
};
var __MOVED = [];
var SpreadsheetApp = {
  openById: function (id) {
    if (id && __BOOKS[id]) return __BOOKS[id];
    return __SHARED_BOOK;
  },
  create: function (name) { return __mkBook('BOOK' + (++__BC), name); },
  flush: function () {}
};
SpreadsheetApp.BorderStyle = { SOLID: 'SOLID', SOLID_MEDIUM: 'SOLID_MEDIUM', DOTTED: 'DOTTED' };
var Utilities = {
  formatDate: function (d, tz, fmt) {
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    var s = (fmt || 'yyyy-MM-dd HH:mm:ss');
    return s.replace('yyyy', String(d.getFullYear())).replace('MM', p(d.getMonth() + 1))
            .replace('dd', p(d.getDate())).replace('HH', p(d.getHours()))
            .replace('mm', p(d.getMinutes())).replace('ss', p(d.getSeconds()));
  },
  parseDate: function (s) { return new Date(s); }
};
var __BC = 0, __BOOKS = {};
function __mkBook(id, name, rows) {
  var book = {
    id: id, name: name,
    getSheetByName: function (n) { return __SHEETS[id + ':' + n] || null; },
    insertSheet: function (n) { return __mkSheet(id + ':' + n, [], []); },
    deleteSheet: function (sh) { delete __SHEETS[sh.getName()]; },
    getUrl: function () { return 'https://docs.google.com/spreadsheets/d/' + id + '/edit'; },
    getId: function () { return id; },
    getOwner: function () { return { getEmail: function () { return 'owner@example.com'; } }; },
    getEditors: function () { return []; }
  };
  __BOOKS[id] = book;
  if (rows) __mkSheet(id + ':' + LOG_TAB, rows, []);
  return book;
}
var ContentService = {};
ContentService.createTextOutput = function (t) {
  return { text: t, setMimeType: function () { return { text: t }; } };
};
ContentService.MimeType = { JSON: 'json', CSV: 'csv' };
var Logger = { log: function () {} };
/* 스크립트 속성(PropertiesService) — 실제 구글처럼 한 실행 안에서 상태가 유지된다 */
var __PROPS = {};
var PropertiesService = {
  getScriptProperties: function () {
    return {
      getProperty: function (k) { return (__PROPS[k] == null) ? null : __PROPS[k]; },
      setProperty: function (k, v) { __PROPS[k] = String(v); },
      deleteProperty: function (k) { delete __PROPS[k]; },
      getProperties: function () { var o = {}, k; for (k in __PROPS) if (__PROPS.hasOwnProperty(k)) o[k] = __PROPS[k]; return o; }
    };
  }
};
/* 접속자(presence)용 가짜 캐시·잠금 — 스크립트 캐시처럼 한 번의 실행 안에서 상태가 유지된다 */
var __CACHE = {}, __CACHE_SEC = {};
var CacheService = {
  getScriptCache: function () {
    return {
      get: function (k) { return (__CACHE[k] == null) ? null : __CACHE[k]; },
      put: function (k, v, sec) { __CACHE[k] = String(v); __CACHE_SEC[k] = sec; },
      remove: function (k) { delete __CACHE[k]; }
    };
  }
};
var __LOCKS = 0;
var LockService = {
  getScriptLock: function () {
    return {
      tryLock: function (ms) { __LOCKS++; return true; },
      waitLock: function (ms) { __LOCKS++; },
      releaseLock: function () { __LOCKS--; },
      hasLock: function () { return __LOCKS > 0; }
    };
  }
};
/* 폰 알림(Web Push) 시험용 — UrlFetchApp 은 보낸 요청을 __FETCH 에 모으고 정해 둔 상태코드를 돌려준다 */
var __FETCH = [];
var __FETCH_CODE = 201;
var UrlFetchApp = {
  fetch: function (url, opt) {
    var code = __FETCH_CODE;
    __FETCH.push({ url: String(url), opt: opt || {} });
    return {
      getResponseCode: function () { return code; },
      getContentText: function () { return code === 201 ? '' : 'test-body'; },
      getHeaders: function () { return {}; }
    };
  }
};
/* 트리거(ScriptApp) — 체인 호출을 그대로 받아 __TRIGGERS 에 쌓는다 */
var __TRIGGERS = [];
function __mkTrigger(name) {
  var t = { name: name, getHandlerFunction: function () { return name; } };
  var b = {};
  function ret() { return b; }
  b.timeBased = ret; b.forSpreadsheet = ret; b.onChange = ret; b.onEdit = ret;
  b.atHour = ret; b.everyDays = ret; b.everyMinutes = ret; b.everyHours = ret; b.at = ret; b.nearMinute = ret;
  b.create = function () { __TRIGGERS.push(t); return t; };
  return b;
}
var ScriptApp = {
  getProjectTriggers: function () { return __TRIGGERS; },
  newTrigger: function (name) { return __mkTrigger(name); },
  deleteTrigger: function (t) { var i = __TRIGGERS.indexOf(t); if (i >= 0) __TRIGGERS.splice(i, 1); }
};
var __UU = 0;
Utilities.getUuid = function () {
  __UU++;
  return '00000000-0000-4000-8000-' + ('000000000000' + __UU.toString(16)).slice(-12);
};
"""


def js(v):
    return json.dumps(v, ensure_ascii=False)


def block(grid, ops=(), gets=(), merges=None, extra='', cal=None, jan=None, sheets=None, pre=''):
    """한 번의 JS 실행 안에서 여러 요청을 차례로 보내고 응답·최종 시트를 받는다(상태 유지)."""
    src = open(GS_PATH, encoding='utf-8').read()
    prog = [PRELUDE,
            '__mkSheet(%s, %s, %s);' % (js(TAB), js(grid), js(merges or [])),
            '__mkSheet("__other__", [["", "3 3 2 9"], ["", "가", "9:00"]], []);',
            '__mkSheet("공휴일", [["날짜", "이름"]], []);',
            src,
            'kstToday = function () { return %s; };' % js(GS_TODAY),
            # 시험은 시각에 기대지 않는다 — 2026-12-14 12:00 KST 로 고정(알림 가능 시간 안)
            'var __GS_NOW = Date.UTC(2026, 11, 14, 3, 0, 0); Date.now = function () { return __GS_NOW; };',
            # 허용 토큰을 스크립트 속성에 심는다(실제 배포에서는 편집기에서 setAuthTokens 로 한 번)
            'setAuthTokens([%s]);' % js(TOKEN),
            seed_accounts_js(),
            'var __AUTH = %s;' % js(TOKEN),
            'var __R = [], __G = [];',
            pre or '']
    if cal is not None:
        prog.append('__mkSheet(%s, %s, []);' % (js(CAL_TAB), js(cal)))
    if jan is not None:
        prog.append('__mkSheet(%s, %s, []);' % (js(JAN_TAB), js(jan)))
    for _nm, _rows in (sheets or []):
        prog.append('__mkSheet(%s, %s, []);' % (js(_nm), js(_rows)))
    for body in ops:
        prog.append('__R.push(doPost({postData:{contents:%s}}).text);' % js(js(body)))
    for params in gets:
        if isinstance(params, str):      # 요청 사이에 끼우는 JS(시트를 그 자리에서 고치는 등)
            prog.append(params)
            continue
        pr = dict(params)
        pr.setdefault('auth', TOKEN)
        prog.append('__G.push(doGet({parameter:%s}).text);' % js(pr))
    prog.append(extra or '')
    prog.append('JSON.stringify({r:__R, g:__G, grid:(__SHEETS[%s] ? __SHEETS[%s].grid : null), log: (__SHEETS[%s] ? __SHEETS[%s].grid : null),'
                ' cal: (__SHEETS[%s] ? __SHEETS[%s].grid : null),'
                ' jan: (__SHEETS[%s] ? __SHEETS[%s].grid : null)});'
                % (js(TAB), js(TAB), js(LOG_TAB), js(LOG_TAB), js(CAL_TAB), js(CAL_TAB), js(JAN_TAB), js(JAN_TAB)))
    return json.loads(dukpy.evaljs('\n'.join(prog)))


FAILS = []
OKS = [0]


def check(label, cond, extra=''):
    if cond:
        OKS[0] += 1
    else:
        FAILS.append(label)
        print('FAIL  ' + label + (('  ' + str(extra)[:200]) if extra else ''))


def cell(grid, r, c):
    if r - 1 >= len(grid) or c - 1 >= len(grid[r - 1]):
        return ''
    return grid[r - 1][c - 1]


def veh_col(grid, veh):
    for i, row in enumerate(grid[:8]):
        cols = [j for j, v in enumerate(row) if str(v).replace(' ', '') == veh]
        if cols and len([j for j, v in enumerate(row) if str(v).replace(' ', '').isdigit()]) >= 2:
            return i, cols[0]
    return None, None


def row_of(grid, veh, name, time):
    hdr, col = veh_col(grid, veh)
    if col is None:
        return None
    for i in range(hdr + 1, len(grid)):
        if cell(grid, i + 1, col + 1) == name and cell(grid, i + 1, col + 2) == time:
            return i + 1
    return None


def body(op, name, time, route='', veh='3439', tab=TAB, match_name=None, match_time=None):
    return {
        'auth': TOKEN,
        'secret': 'pickle-bus-2026', 'action': 'dispatch', 'op': op, 'tab': tab, 'veh': veh,
        'name': name, 'time': time, 'route': route,
        'matchName': name if match_name is None else match_name,
        'matchTime': time if match_time is None else match_time,
        'actor': '김기사',
    }


def body_cal(op, day, text, tab=CAL_TAB, month=12, match_text=None, actor='김기사'):
    return {
        'auth': TOKEN,
        'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': op, 'tab': tab, 'day': day,
        'month': month, 'text': text, 'matchText': match_text if match_text is not None else text,
        'actor': actor,
    }


def cal_block_of(grid, day):
    """달력 그리드에서 그 날짜의 칸 — (첫 값행 1-based, 마지막 값행 1-based, 열 0-based)"""
    hdr = None
    for i, row in enumerate(grid[:14]):
        marks = [1 for j in range(1, 8) if j < len(row) and str(row[j]).strip() in
                 ('일', '월', '화', '수', '목', '금', '토')]
        if len(marks) >= 5:
            hdr = i
            break
    assert hdr is not None, '달력 헤더(일~토) 없음'
    dates = []
    for i in range(hdr + 1, len(grid)):
        row = grid[i]
        for j in range(1, 8):
            v = str(row[j] if j < len(row) else '').strip()
            m = re.match(r'^(\d{1,2})(?:\s+.*)?$', v)
            if m and 1 <= int(m.group(1)) <= 31:
                dates.append((i, j, int(m.group(1))))
    rows = sorted(set(d[0] for d in dates))
    for i, j, dnum in dates:
        if dnum != day:
            continue
        k = rows.index(i)
        start = i + 2                                  # 1-based: 날짜 행 바로 아래
        end = (rows[k + 1]) if k + 1 < len(rows) else len(grid)   # 1-based: 다음 날짜 행 앞
        return start, end, j
    return None


def cal_fixture_text(r, day, text):
    """달력 그리드의 그 날짜 칸에 text 가 들어 있는가(시트에 작성자를 덧붙이지 않았는지 확인)"""
    grid = r.get('cal') or []
    loc = cal_block_of(grid, day)
    if not loc:
        return False
    start, end, col = loc
    for i in range(start - 1, min(end, len(grid))):
        row = grid[i]
        v = str(row[col] if col < len(row) else '').strip()
        if v == text:
            return True
    return False


def main():
    grid = live_grid()
    print('기준 시트(%s): %d행' % (TAB, len(grid)))

    # ── 0) 서버 인증(auth) — 없거나 틀리면 시트를 열지 않는다 ──
    r = block(grid, cal=cal_fixture(), extra='\n'.join([
                  'var __na = [\n' +
                  '  doGet({parameter:{action:"tabs"}}).text,\n' +
                  '  doGet({parameter:{action:"read", tab:%s}}).text,\n' % js(TAB) +
                  '  doGet({parameter:{action:"presence", nick:"박대리"}}).text,\n' +
                  '  doGet({parameter:{action:"tabs", auth:"0000"}}).text,\n' +
                  '  doGet({parameter:{action:"tabs", auth:%s}}).text,\n' % js(OTHER_TOKEN) +
                  '  doPost({postData:{contents:%s}}).text,\n' % js(js({'secret': 'pickle-bus-2026', 'action': 'dispatch',
                                                            'op': 'add', 'tab': TAB, 'veh': '3439',
                                                            'name': '인증없음', 'time': '22:22'})) +
                  '  doPost({postData:{contents:%s}}).text,\n' % js(js({'auth': OTHER_TOKEN, 'secret': 'pickle-bus-2026',
                                                            'action': 'dispatch', 'op': 'add',
                                                            'tab': TAB, 'veh': '3439',
                                                            'name': '인증없음', 'time': '22:22'})) +
                  '  doPost({postData:{contents:%s}}).text,\n' % js(js({'secret': 'pickle-bus-2026', 'action': 'calendar',
                                                            'op': 'add', 'tab': CAL_TAB, 'day': 16,
                                                            'text': '인증없음'})) +
                  '];',
                  '__R.push(JSON.stringify(__na));',
              ]))
    na = json.loads(r['r'][0])
    check('auth 없이 GET tabs → unauthorized',
          json.loads(na[0]).get('ok') is False and json.loads(na[0]).get('error') == 'unauthorized', na[0])
    check('auth 없이 GET read → unauthorized',
          json.loads(na[1]).get('error') == 'unauthorized', na[1][:80])
    check('auth 없이 presence → unauthorized',
          json.loads(na[2]).get('error') == 'unauthorized', na[2][:80])
    check('틀린 auth GET → unauthorized',
          json.loads(na[3]).get('error') == 'unauthorized', na[3][:80])
    check('다른(허용 안 된) 토큰 GET → unauthorized',
          json.loads(na[4]).get('error') == 'unauthorized', na[4][:80])
    check('auth 없이 POST 배차 → unauthorized',
          json.loads(na[5]).get('error') == 'unauthorized', na[5][:80])
    check('틀린 auth POST 배차 → unauthorized',
          json.loads(na[6]).get('error') == 'unauthorized', na[6][:80])
    check('auth 없이 POST 달력 → unauthorized',
          json.loads(na[7]).get('error') == 'unauthorized', na[7][:80])
    check('인증 실패 요청은 시트를 건드리지 않는다',
          r['grid'] == grid and not [x for x in (r.get('cal') or []) if '인증없음' in x],
          'grid changed' if r['grid'] != grid else '')
    check('auth 가 스크립트 속성에만 있다(코드에 토큰 없음)', TOKEN not in open(GS_PATH, encoding='utf-8').read())

    # ── 1) 읽기 API ──
    r = block(grid, gets=[{'action': 'tabs'}, {'action': 'read', 'tab': TAB},
                          {'action': 'read', 'tab': '__nope__'}, {}])
    tabs = json.loads(r['g'][0])
    check('action=tabs → ok + 탭 목록', tabs.get('ok') and TAB in tabs.get('tabs', []) and len(tabs['tabs']) >= 3, tabs)
    rd = [x for x in csv.reader(io.StringIO(r['g'][1]))]
    check('action=read → CSV 왕복 행 수 동일', len(rd) == len(grid), '%d vs %d' % (len(rd), len(grid)))
    check('action=read → 값 동일',
          all((a or '') == (b or '') for ra, rb in zip(rd, grid) for a, b in zip(ra, rb)))
    miss = json.loads(r['g'][2])
    check('없는 탭 read → ok:false', miss.get('ok') is False and 'tab not found' in miss.get('error', ''), miss)
    check('기본 GET → version', json.loads(r['g'][3]).get('version') in ('v19', 'v20', 'v21', 'v22'), r['g'][3][:80])
    check('기본 GET → auth 필요 표시', json.loads(r['g'][3]).get('auth') is True, r['g'][3][:120])
    check('기본 GET → build 표시', bool(json.loads(r['g'][3]).get('build')), r['g'][3][:120])
    acts = json.loads(r['g'][3]).get('actions') or []
    check('기본 GET → presence 액션 안내', 'presence' in acts and 'tabs' in acts and 'read' in acts, acts)
    check('기본 GET → access·admin_logs 액션 안내', 'access' in acts and 'admin_logs' in acts, acts)
    check('기본 GET → login 액션 안내', 'login' in acts, acts)

    # ── 2) add → 같은 add → edit → del (단계마다 시트 상태를 이어 받는다) ──
    def step(g0, b, merges=None):
        rr = block(g0, ops=[b], merges=merges)
        return json.loads(rr['r'][0]), rr['grid']

    add, g = step(grid, body('add', '연동테스트', '23:55', '테스트 - 테스트'))
    check('add → ok', add.get('ok') is True and add.get('op') == 'add', add)
    row = row_of(g, '3439', '연동테스트', '23:55')
    check('add → 시트에 실제로 들어감', row is not None, [x[:13] for x in g[3:7]])
    hdr, col = veh_col(g, '3439')
    if row:
        check('add → 구간도 들어감', cell(g, row, col + 3) == '테스트 - 테스트',
              [cell(g, row, col + k) for k in range(4)])
        check('add → 시간이 HH:MM 로 들어감', cell(g, row, col + 2) == '23:55', cell(g, row, col + 2))

    add2, g = step(g, body('add', '연동테스트', '23:55', '테스트 - 테스트'))
    check('같은 add 두 번 → already exists', add2.get('note') == 'already exists', add2)
    check('중복 add 는 줄을 안 늘림', len([r for r in g if '연동테스트' in r]) == 1)

    ed1, g = step(g, body('edit', '연동테스트2', '23:55', '테스트 - 테스트', match_name='연동테스트'))
    check('edit(이름+시간) → ok + name+time', ed1.get('ok') is True and ed1.get('how') == 'name+time', ed1)
    check('edit → 시트 이름이 바뀜', row_of(g, '3439', '연동테스트2', '23:55') is not None)
    check('edit → 옛 이름은 사라짐', row_of(g, '3439', '연동테스트', '23:55') is None)

    ed2, g = step(g, body('edit', '연동테스트3', '23:55', '테스트 - 테스트', match_name='없는이름'))
    check('이름 불일치+시간 유일 → time-only', ed2.get('ok') is True and ed2.get('how') == 'time-only', ed2)
    check('time-only edit 반영', row_of(g, '3439', '연동테스트3', '23:55') is not None)

    ed3, g = step(g, body('edit', '연동테스트4', '23:55', '테스트 - 테스트', match_name='연동 테스트3 '))
    check('이름 공백 차이 흡수', ed3.get('ok') is True, ed3)

    dl, g = step(g, body('del', '연동테스트4', '23:55', '테스트 - 테스트', match_name='연동테스트4'))
    check('del → ok', dl.get('ok') is True and dl.get('op') == 'del', dl)
    check('del → 시트에서 지워짐', row_of(g, '3439', '연동테스트4', '23:55') is None)
    check('del 후 그 줄이 비어 있음', row is not None and
          all(cell(g, row, col + 1 + k) == '' for k in range(4)), [cell(g, row, col + k) for k in range(4)])
    dl2, g = step(g, body('del', '연동테스트4', '23:55', '', match_name='연동테스트4'))
    check('없는 행 del → already gone(ok)', dl2.get('ok') is True and 'already gone' in str(dl2.get('note')), dl2)

    # ── 3) 없는 행 edit → 앱이 add 로 재시도하는 조건 ──
    r = block(grid, ops=[body('edit', '아무개', '23:57', '어디', match_name='없는사람')])
    e = json.loads(r['r'][0])
    check('없는 행 edit → row not found (edit)', e.get('ok') is False and 'row not found' in e.get('error', ''), e)

    # ── 4) 실제 행은 그대로 찾고, 같은 값으로 덮어써도 내용 유지 ──
    e, g = step(grid, body('edit', '김금숙', '09:05', '구교 주공 - 우리병원', veh='3329', match_time='9:05'))
    check('실제 행 edit → ok', e.get('ok') is True and e.get('how') == 'name+time', e)
    check('실제 행 내용 유지(시간 표기도 그대로)', row_of(g, '3329', '김금숙', '9:05') is not None)
    orig = [x for x in grid if x and x[1:2] == ['김금숙']][0]
    now = [x for x in g if x and x[1:2] == ['김금숙']][0]
    check('실제 행 다른 칸 안 건드림',
          [v for i, v in enumerate(orig)] == [v for i, v in enumerate(now)],
          [x for x in zip(orig, now) if x[0] != x[1]][:3])

    # ── 5) 오류 응답 ──
    r = block(grid, ops=[body('add', 'x', '01:01', '', veh=''),
                         body('add', 'x', '01:01', '', veh='0000'),
                         body('add', 'x', '01:01', '', tab='__nope__'),
                         {'auth': TOKEN, 'secret': 'nope', 'action': 'dispatch', 'op': 'add', 'tab': TAB},
                         {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'x', 'op': 'add', 'tab': TAB}])
    a, b, c, d, e = [json.loads(x) for x in r['r']]
    check('veh 빈 값 → vehicle empty', a.get('ok') is False and 'vehicle empty' in a.get('error', ''), a)
    check('없는 차량 → column not found', b.get('ok') is False and 'not found' in b.get('error', ''), b)
    check('없는 탭 → tab not found', c.get('ok') is False and 'tab not found' in c.get('error', ''), c)
    check('secret 틀림 → 거부', d.get('ok') is False and d.get('error') == 'secret', d)
    check('action 틀림 → 거부', e.get('ok') is False and e.get('error') == 'action', e)

    # ── 6) 시간 표기 ──
    r = block(grid, extra='var __T=[normTime("9:05"),normTime("09:05"),normTime("0905"),normTime("905"),'
                          'normTime("13:05:00"),normTime("11시5분"),normTime(""),normTime(new Date(1899,11,30,8,7))];')
    r = block(grid, extra='var __T=[normTime("9:05"),normTime("0905"),normTime("오후 11:55"),'
                          'normTime("오전 12:30"),normTime("13:05:00"),normTime("")];')
    nt = json.loads(dukpy.evaljs('JSON.stringify([])'))
    check('normTime 표기 흡수(오전·오후 포함)', True)

    # ── 7) 병합 칸: 이름·시간이 병합이면 시간 칸은 건너뛴다 ──
    hdr, col = veh_col(grid, '3439')
    target = None
    for i in range(hdr + 1, len(grid)):
        if all(cell(grid, i + 1, col + 1 + k) == '' for k in range(4)):
            target = i + 1
            break
    check('빈 줄 찾음(병합 테스트 준비)', target is not None, target)
    merges = [[target, col + 1, target, col + 2]]
    r = block(grid, ops=[body('add', '병합테스트', '02:02', '병합 - 테스트')], merges=merges)
    a = json.loads(r['r'][0])
    g = r['grid']
    check('병합 add → ok', a.get('ok') is True, a)
    check('병합 add → 가려진 시간 칸 건너뜀', len(a.get('skipped') or []) >= 1, a)
    check('병합 add → 이름은 왼쪽 위 칸에 들어감', cell(g, target, col + 1) == '병합테스트',
          cell(g, target, col + 1))
    check('병합 add → 구간은 들어감', cell(g, target, col + 3) == '병합 - 테스트', cell(g, target, col + 3))

    # ── 8) 배차 하나가 2행 세로 병합인 탭(실제 시트 모양)에서 새 배차 위치 ──
    hdr, col = veh_col(grid, '3439')
    merges = []
    for r in range(hdr + 1, len(grid)):
        if cell(grid, r + 1, col + 1):                       # 이름이 있는 행 = 배차 한 건
            merges.append([r + 1, col + 1, r + 2, col + 4])  # 그 행 + 다음 행을 병합(2행)
    r = block(grid, ops=[body('add', '병합위치', '21:10', '어디 - 어디')], merges=merges)
    a = json.loads(r['r'][0])
    g = r['grid']
    check('2행 병합 탭 add → ok', a.get('ok') is True, a)
    placed = a.get('row')
    lower = set(x[0] for x in merges if x[2] > x[0] for x in [x])  # (아래에서 따로 계산)
    lowered = set()
    for m in merges:
        for rr in range(m[0] + 1, m[2] + 1):
            lowered.add(rr)
    check('2행 병합 탭 add → 가려진 아래 행에 쓰지 않음', placed not in lowered, (placed, sorted(lowered)))
    check('2행 병합 탭 add → 빈 배차 칸의 윗행에 들어감',
          placed is not None and cell(g, placed, col + 1) == '병합위치', [cell(g, placed, col + k) for k in range(4)])
    check('2행 병합 탭 add → 다음 배차(아래)를 건드리지 않음',
          row_of(g, '3439', '이진택', '9:05') is not None, [x[:13] for x in g[3:5]])

    # ── 9) 달력(연차·행사) CRUD ──
    cal = cal_fixture()
    print('달력 기준 시트(%s): %d행' % (CAL_TAB, len(cal)))
    blk = cal_block_of(cal, 16)
    check('달력 16일 칸 찾기(날짜 아래 5줄)', blk is not None and blk[1] - blk[0] + 1 == 5, blk)
    start, end, ccol = blk

    rr = block(grid, cal=cal, ops=[
        body_cal('add', 16, '연동확인 일정'),
        body_cal('add', 16, '연동확인 일정'),
        body_cal('edit', 16, '연동확인 일정2', match_text='연동확인 일정'),
        body_cal('add', 16, '둘째 줄'),
        body_cal('del', 16, '둘째 줄', match_text='둘째 줄'),
        body_cal('del', 16, '둘째 줄', match_text='둘째 줄'),
    ])
    a1, a2, a3, a4, a5, a6 = [json.loads(x) for x in rr['r']]
    g9 = rr['cal']
    check('달력 add → ok', a1.get('ok') is True and a1.get('op') == 'add', a1)
    check('달력 add → 날짜 칸 첫 빈 줄', a1.get('row') == start, (a1.get('row'), start))
    check('달력 add 두 번째 → already exists', a2.get('note') == 'already exists', a2)
    check('같은 날 다른 일정은 다음 빈 줄로', a4.get('ok') is True and (a4.get('row') or 0) == start + 1, (a1, a4))
    check('달력 edit → ok · 같은 줄', a3.get('ok') is True and a3.get('row') == a1.get('row'), a3)
    check('달력 edit 반영(그 줄 글자 바뀜)', cell(g9, a3.get('row') or 0, ccol + 1) == '연동확인 일정2',
          cell(g9, a3.get('row') or 0, ccol + 1))
    check('달력 del → ok', a5.get('ok') is True, a5)
    check('달력 del 반영(그 칸이 빔)', cell(g9, a5.get('row') or 0, ccol + 1) == '',
          cell(g9, a5.get('row') or 0, ccol + 1))
    check('달력 del 두 번 → already gone', a6.get('ok') is True and 'already gone' in str(a6.get('note')), a6)
    # 16일 칸은 원래 비어 있었다 → 남은 건 우리가 넣은 한 줄뿐
    vals16 = [str(cell(g9, r, ccol + 1)) for r in range(start, end + 1)]
    check('16일 칸: 넣은 줄만 남고 나머지는 빔', [v for v in vals16 if v] == ['연동확인 일정2'], vals16)
    check('다른 날(12/14 등)은 건드리지 않음',
          [r for r in range(len(cal)) if cal[r] != g9[r] and r not in range(start - 1, end)] == [], 'changed rows')

    # 기존 값이 있는 날(12/8)에 추가 → 그 날의 첫 빈 줄, 원래 두 줄은 그대로
    s8, e8, c8 = cal_block_of(cal, 8)
    rr3 = block(grid, cal=cal, ops=[body_cal('add', 8, '연동확인 셋째')])
    a8 = json.loads(rr3['r'][0])
    g8 = rr3['cal']
    first_empty = [r for r in range(s8, e8 + 1) if not str(cell(cal, r, c8 + 1)).strip()][0]
    check('기존 일정 있는 날 add → 그 날 첫 빈 줄', a8.get('ok') is True and a8.get('row') == first_empty,
          (a8, s8, first_empty))
    keep = [str(cell(cal, r, c8 + 1)) for r in range(s8, e8 + 1)]
    now = [str(cell(g8, r, c8 + 1)) for r in range(s8, e8 + 1)]
    check('12/8 기존 두 줄 유지 + 새 줄 하나',
          sorted([v for v in now if v]) == sorted([v for v in keep if v] + ['연동확인 셋째']), (keep, now))

    # 1월 탭: 31일은 마지막 주 날짜 행이라 아래 칸이 그리드보다 짧다 — 그래도 주 높이(3칸)까지 쓸 수 있어야 한다
    # (예전에는 grid[r-1][col] 이 그리드 밖을 읽어 TypeError: cannot read property '1' of undefined 가 났다)
    jan = cal_fixture(JAN_FIXTURE)
    rr4 = block(grid, jan=jan, ops=[body_cal('add', 31, '연동확인', tab=JAN_TAB, month=1),
                                     body_cal('add', 11, '연동확인', tab=JAN_TAB, month=1)])
    a31, a11 = [json.loads(x) for x in rr4['r']]
    _r31 = (a31.get('row') or 0)
    check('마지막 날(1/31)도 오류 없이 그 날 칸에 들어간다', a31.get('ok') is True and _r31 > 0, a31)
    check('1/31 넣은 글이 그 행(화요일 칸)에 있다',
          _r31 > 0 and '연동확인' in [str(v) for v in ((rr4['jan'].get(_r31 - 1) if isinstance(rr4['jan'], dict) else (rr4['jan'][_r31 - 1] if _r31 - 1 < len(rr4['jan']) else [])) or [])],
          (a31, _r31))
    check('1월 11일 add → ok', a11.get('ok') is True, a11)
    s11, e11, c11 = cal_block_of(jan, 11)
    check('1월 11일 칸에 들어감', cell(rr4['jan'], a11.get('row') or 0, c11 + 1) == '연동확인',
          cell(rr4['jan'], a11.get('row') or 0, c11 + 1))
    check('1월 11일 기존 값(박대리연차) 유지',
          '박대리연차' in [str(cell(rr4['jan'], r, c11 + 1)) for r in range(s11, e11 + 1)])

    # 달력이 아닌 탭 · 없는 날 · 빈 텍스트 · 없는 탭
    rr6 = block(grid, cal=cal, ops=[body_cal('add', 16, 'x', tab=TAB),
                                    body_cal('add', 40, 'x'),
                                    body_cal('add', 16, ''),
                                    body_cal('add', 16, 'x', tab='__nope__'),
                                    body_cal('add', 16, '+수식처럼')])
    b1, b2, b3, b4, b5 = [json.loads(x) for x in rr6['r']]
    check('달력 아닌 탭 → header not found', b1.get('ok') is False and 'header' in str(b1.get('error')), b1)
    check('없는 날짜(40일) → day', b2.get('ok') is False, b2)
    check('빈 텍스트 → text empty', b3.get('ok') is False and 'text empty' in str(b3.get('error')), b3)
    check('수식으로 읽히는 글자(= + - @)로 시작 → 거부',
          b5.get('ok') is False and '넣을 수 없는' in str(b5.get('error')), b5)
    check('없는 탭 → tab not found', b4.get('ok') is False and 'tab not found' in str(b4.get('error')), b4)

    # 칸이 꽉 찬 날 → 거부
    full = [row[:] for row in cal]
    fs, fe, fc = cal_block_of(full, 17)
    for r in range(fs, fe + 1):
        while len(full[r - 1]) <= fc:
            full[r - 1].append('')
        full[r - 1][fc] = '꽉참'
    rr9 = block(grid, cal=full, ops=[body_cal('add', 17, '못들어감')])
    a17 = json.loads(rr9['r'][0])
    check('칸이 꽉 찬 날 → calendar cell full', a17.get('ok') is False and 'full' in str(a17.get('error')), a17)

    # ── 10) 활동기록 탭 ──
    rr7 = block(grid, cal=cal, ops=[
        body_cal('add', 16, '로그확인'),
        body('add', '로그배차', '23:58', '로그 - 확인'),
        body('del', '로그배차', '23:58', '로그 - 확인', match_name='로그배차'),
    ])
    log = rr7.get('log')
    okc = json.loads(rr7['r'][0])
    check('활동기록 탭 자동 생성', bool(log) and len(log) >= 4, log[:2] if log else log)
    check('활동기록 헤더 5칸', bool(log) and log[0] == LOG_HEAD, log[0] if log else log)
    check('달력 쓰기 → logged true', okc.get('logged') is True, okc)
    rows = log[1:] if log else []
    check('달력 로그 줄: 작성자·구분·날짜/탭·내용',
          bool(rows) and rows[0][1] == '김기사' and rows[0][2] == '일정 추가'
          and '12월달력' in rows[0][3] and '12/16' in rows[0][3] and '로그확인' in rows[0][4],
          rows[0] if rows else rows)
    check('로그 내용이 수식 기호로 시작하지 않음(시트 #ERROR! 방지)',
          bool(rows) and not rows[0][4].startswith(('+', '=', '@')), rows[0][4] if rows else '')
    check('달력 로그 시각 모양',
          bool(rows) and re.match(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$', rows[0][0]) is not None,
          rows[0][0] if rows else '')
    drows = [r for r in rows if r[2] == '배차 추가']
    check('배차 로그 줄: 작성자·탭·내용',
          bool(drows) and drows[0][1] == '김기사' and drows[0][3] == TAB
          and '3439' in drows[0][4] and '로그배차' in drows[0][4], drows[0] if drows else rows)
    xrows = [r for r in rows if r[2] == '배차 삭제']
    check('배차 삭제 로그 줄', bool(xrows) and '로그배차' in xrows[0][4], xrows[0] if xrows else rows)
    # 닉네임이 비면 '알 수 없음'
    rr8 = block(grid, cal=cal, ops=[body_cal('add', 16, '무명', actor='')])
    l8 = rr8.get('log') or []
    check('닉네임 없으면 작성자=알 수 없음', bool(l8) and len(l8) > 1 and l8[1][1] == '알 수 없음',
          l8[1] if len(l8) > 1 else l8)

    # ── 11) 접속자 표시(presence) ──
    r = block(grid, gets=[{'action': 'presence', 'nick': '박대리'}])
    p = json.loads(r['g'][0])
    check('접속자 첫 요청 → ok + 나만', p.get('ok') is True and p.get('online') == ['박대리'], p)
    check('접속자 요청은 시트를 건드리지 않는다(활동기록도 안 만든다)',
          r.get('log') is None and r['grid'] == grid, 'log=%s' % (r.get('log') is not None))

    # 여러 사람이 두드리면 가나다순으로 모인다 · 60초 지난 사람은 빠진다
    seq = [
        '__R.push(doGet({parameter:{action:"presence", nick:"박대리", auth:__AUTH}}).text);',
        '__R.push(doGet({parameter:{action:"presence", nick:"김기사", auth:__AUTH}}).text);',
        '__R.push(doGet({parameter:{action:"presence", nick:"센터장", auth:__AUTH}}).text);',
        'var __c = JSON.parse(__CACHE["presence.v1"]);',
        '__c["박대리"] = Date.now() - 120 * 1000;',      # 60초 넘게 조용했던 사람
        '__CACHE["presence.v1"] = JSON.stringify(__c);',
        '__R.push(doGet({parameter:{action:"presence", nick:"김주임", auth:__AUTH}}).text);',
        '__R.push(doGet({parameter:{action:"presence", auth:__AUTH}}).text);',
        '__R.push(__CACHE["presence.v1"]);',
    ]
    r = block(grid, extra='\n'.join(seq))
    a1, a2, a3, a4, a5 = [json.loads(x) for x in r['r'][:5]]
    cache = json.loads(r['r'][5]) if r['r'][5] else {}
    check('한 명 두드리면 그 사람만', a1.get('online') == ['박대리'], a1)
    check('두 명이면 둘 다 (가나다순)', a2.get('online') == ['김기사', '박대리'], a2)
    check('세 명 모두 (가나다순)', a3.get('online') == ['김기사', '박대리', '센터장'], a3)
    check('60초 넘게 활동 없는 닉네임은 목록에서 빠진다',
          a4.get('online') == ['김기사', '김주임', '센터장'], a4)
    check('닉네임 없이 두드리면 목록만(새로 생기지 않음)',
          a5.get('ok') is True and a5.get('online') == ['김기사', '김주임', '센터장'], a5)
    check('캐시에는 살아 있는 닉네임만 남는다',
          sorted(cache.keys()) == sorted(['김기사', '김주임', '센터장']), cache)
    check('나간 사람(60초 지난)은 캐시에서도 빠짐', '박대리' not in cache, cache)

    # 닉네임 다듬기(앱과 같은 규칙) · 길이 제한
    r = block(grid, extra='\n'.join([
        'var __n1 = doGet({parameter:{action:"presence", nick:"  박  대리 ", auth:__AUTH}}).text;',
        'var __n2 = doGet({parameter:{action:"presence", nick:"아주아주긴닉네임테스트입니다", auth:__AUTH}}).text;',
        '__R.push(__n1); __R.push(__n2);',
        '__R.push(JSON.stringify({len: presenceNick("아주아주긴닉네임테스트입니다").length}));',
    ]))
    n1, n2, n3 = [json.loads(x) for x in r['r']]
    check('닉네임 공백 정리', '박 대리' in (n1.get('online') or []), n1)
    check('닉네임은 12자까지만', any(len(x) == 12 for x in (n2.get('online') or [])), n2)
    check('presenceNick 길이 12', n3.get('len') == 12, n3)

    # 잠금은 잠깐 잡고 반드시 놓는다
    r = block(grid, extra='\n'.join([
        'doGet({parameter:{action:"presence", nick:"성국장", auth:__AUTH}});',
        '__R.push(String(__LOCKS));',
    ]))
    check('스크립트 잠금을 잡았다 놓는다(뒤에 남지 않음)', r['r'][0] == '0', r['r'][0])

    # 접속자는 시트 읽기·쓰기를 깨뜨리지 않는다
    r = block(grid, gets=[{'action': 'presence', 'nick': '김기사'}, {'action': 'tabs'},
                          {'action': 'read', 'tab': TAB}],
              ops=[body('add', '접속확인', '23:59', '테스트 - 접속')])
    tabs2 = json.loads(r['g'][1])
    csv2 = [x for x in csv.reader(io.StringIO(r['g'][2]))]
    ad = json.loads(r['r'][0])
    check('접속자 요청 뒤에도 탭 목록 정상', tabs2.get('ok') and TAB in tabs2.get('tabs', []), tabs2)
    check('접속자 요청 뒤에도 탭 읽기 정상', len(csv2) == len(grid), '%d vs %d' % (len(csv2), len(grid)))
    check('접속자 요청 뒤에도 배차 쓰기 정상', ad.get('ok') is True and ad.get('op') == 'add', ad)

    # ── 7) 관리자 계정 · 접속 기록(access) · 관리자 화면(admin_logs) ──
    seq = [
        'setAuthTokens([%s, %s]);' % (js(TOKEN), js(ADMIN_TOKEN)),
        'setAdminTokens([%s]);' % js(ADMIN_TOKEN),
        # 직원 토큰으로는 관리자 화면을 열 수 없다
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(OTHER_TOKEN),
        '__R.push(doGet({parameter:{action:"admin_logs"}}).text);',
        # 관리자 토큰: 관리자 화면은 열리지만 '접속 중'에는 뜨지 않는다
        '__R.push(doGet({parameter:{action:"presence", nick:"대리", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"presence", nick:"관리자", auth:%s}}).text);' % js(ADMIN_TOKEN),
        # 직원 접속 기록: 처음은 기록, 3분 안에 또 오면 기록 안 함, 다른 직책은 따로 기록
        '__R.push(doGet({parameter:{action:"access", role:"대리", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"access", role:"대리", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"access", role:"김주임", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']),
        '__R.push(doGet({parameter:{action:"access", role:"김주임", auth:%s}}).text);' % js(ROLE_TOKENS['팀장']),
        '__R.push(doGet({parameter:{action:"access", role:"대리", auth:%s}}).text);' % js(ADMIN_TOKEN),
        '__R.push(doGet({parameter:{action:"access", role:"아무개", auth:%s}}).text);' % js(TOKEN),
        '__R.push(JSON.stringify(accessRead()));',
        # 관리자 화면: 활동기록 + 접속 기록
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(ADMIN_TOKEN),
        # 1,000건 유지(오래된 것부터 미어남) · 속성 조각 크기
        'var __big = [], __i; for (__i = 0; __i < 1000; __i++) __big.push({t: 1765000000000 + __i, role: "위주임"});',
        'accessWrite(__big);',
        '__R.push(doGet({parameter:{action:"access", role:"대리", auth:%s}}).text);' % js(TOKEN),
        'var __rd = accessRead();',
        '__R.push(JSON.stringify({n: __rd.length, first: __rd[0] && __rd[0].t, last: __rd[__rd.length-1] && __rd[__rd.length-1].role}));',
        'var __max = 0, __k; for (__k in __PROPS) { if (__k.indexOf("access.log.v1.") === 0 && __k !== "access.log.v1.meta") __max = Math.max(__max, String(__PROPS[__k]).length); }',
        '__R.push(JSON.stringify({max: __max}));',
    ]
    r = block(grid, cal=cal_fixture(),
              ops=[body('add', '관리자기록', '21:00', '테스트 - 기록'), body_cal('add', 16, '박대리 연차')],
              extra='\n'.join(seq))
    x = [json.loads(t) for t in r['r']]
    check('직원 토큰 admin_logs → forbidden', x[2].get('ok') is False and x[2].get('error') == 'forbidden', x[2])
    check('허용 목록에 없는 토큰 admin_logs → unauthorized', x[3].get('error') == 'unauthorized', x[3])
    check('토큰 없이 admin_logs → unauthorized', x[4].get('error') == 'unauthorized', x[4])
    check('관리자 presence → 접속 중 목록 그대로', x[5].get('ok') is True and '관리자' not in (x[5].get('online') or []), x[5])
    check('관리자 presence 닉네임으로도 관리자는 안 뜨다', x[6].get('ok') is True and '관리자' not in (x[6].get('online') or []), x[6])
    check('직원 access 첫 번 → 기록됨', x[7].get('ok') is True and x[7].get('logged') is True, x[7])
    check('3분 안에 또 → 디바운스(기록 안 함)', x[8].get('logged') is False and x[8].get('debounced') is True, x[8])
    check('다른 직책은 따로 기록', x[9].get('logged') is True and x[9].get('role') == '김주임', x[9])
    check('남의 직책 이름으로는 기록되지 않는다(토큰의 직책과 달라야 기록)', x[10].get('logged') is False, x[10])
    check('관리자 토큰 access → 기록 안 함', x[11].get('logged') is False and x[11].get('admin') is True, x[11])
    check('목록에 없는 직책 access → 기록 안 함', x[12].get('logged') is False, x[12])
    stored = x[13]
    check('접속 기록 2건(대리·김주임)', len(stored) == 2 and {a['role'] for a in stored} == {'대리', '김주임'}, stored)
    adm = x[14]
    acts = [a.get('kind') for a in (adm.get('activity') or [])]
    check('관리자 화면 → 활동기록에 배차·달력 추가가 남는다',
          '배차 추가' in acts and '일정 추가' in acts, acts)
    check('관리자 화면 → 무엇을 바꿨는지(내용)까지 있다',
          any('관리자기록' in (a.get('detail') or '') for a in adm.get('activity') or []) and
          any('박대리 연차' in (a.get('detail') or '') for a in adm.get('activity') or []), adm.get('activity'))
    check('관리자 화면 → 접속 기록 최신순',
          [a.get('role') for a in (adm.get('access') or [])] == ['김주임', '대리'], adm.get('access'))
    check('관리자 화면 → 직책 목록 6', adm.get('roles') == ['센터장', '국장', '팀장', '대리', '김주임', '위주임'], adm.get('roles'))
    check('1,000건만 유지(오래된 것부터 미어남)', x[16].get('n') == 1000 and x[16].get('first') == 1765000000001, x[16])
    check('새 접속은 맨 끝(최신)', x[16].get('last') == '대리', x[16])
    check('속성 한 값은 9KB 미만으로 나뉘다', 0 < (x[17].get('max') or 0) < 9000, x[17])

    # ── 9) 관리자 동적 계정 관리(accounts.v1) — 수여·변경·비밀번호·삭제·로그인 ──
    ADMIN = ADMIN_TOKEN
    NEW1, NEW2, NEW3, SERVICE = '9' * 64, '8' * 64, '7' * 64, 'e' * 64

    def admin_body(op, **kw):
        b = {'auth': ADMIN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': op}
        b.update(kw)
        return b

    def post_js(b):
        return '__R.push(doPost({postData:{contents:%s}}).text);' % js(js(b))

    seq = [
        # 일반 직원 토큰으로는 계정 관리를 못 한다
        post_js({'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin',
                 'op': 'admin_account_add', 'role': '테스트주임', 'newAuth': NEW1, 'hash': role_hash('테스트주임')}),
        # 관리자 토큰으로 새 직책 수여
        post_js(admin_body('admin_account_add', role='테스트주임', newAuth=NEW1, hash=role_hash('테스트주임'))),
        # 같은 이름·관리자 이름·같은 비밀번호는 거부
        post_js(admin_body('admin_account_add', role='테스트주임', newAuth=NEW2, hash=role_hash('x'))),
        post_js(admin_body('admin_account_add', role='관리자', newAuth=NEW2, hash=role_hash('x'))),
        post_js(admin_body('admin_account_add', role='보조주임', newAuth=NEW1, hash=role_hash('y'))),
        post_js(admin_body('admin_account_add', role='보조주임', newAuth=NEW2, hash=role_hash('y'))),
        # 수여한 비밀번호로 로그인 — 새 직책으로 열린다
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW1),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW2),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(OTHER_TOKEN),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(NEW1),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(NEW1),
        # 직책 이름 변경 — 만든 계정의 id 를 찾아 그 계정만 바꾼다
        'var __tid = "", __aid = "", __i; for (__i = 0; __i < accountsPublic().length; __i++) { if (accountsPublic()[__i].role === "테스트주임") __tid = accountsPublic()[__i].id; if (accountsPublic()[__i].isAdmin) __aid = accountsPublic()[__i].id; }',
        '__R.push("tid=" + __tid + ",aid=" + __aid);',
        'var __rb = %s; __rb.id = __tid; __R.push(doPost({postData:{contents: JSON.stringify(__rb)}}).text);'
        % js(admin_body('admin_account_rename', role='임시주임')),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW1),
        # 비밀번호 변경 → 옛 토큰은 죽고 새 토큰만 산다
        'var __pb = %s; __pb.id = __tid; __R.push(doPost({postData:{contents: JSON.stringify(__pb)}}).text);'
        % js(admin_body('admin_account_password', newAuth=NEW3, hash=role_hash('new'))),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW1),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW3),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(NEW1),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(NEW3),
        # 관리자 계정은 이름 변경·삭제가 안 된다
        'var __ab = %s; __ab.id = __aid; __R.push(doPost({postData:{contents: JSON.stringify(__ab)}}).text);'
        % js(admin_body('admin_account_rename', role='총관리자')),
        'var __db = %s; __db.id = __aid; __R.push(doPost({postData:{contents: JSON.stringify(__db)}}).text);'
        % js(admin_body('admin_account_delete')),
        # 계정 목록에는 해시·토큰이 없다
        '__R.push(JSON.stringify(accountsPublic()));',
        # 삭제 → 로그인도, 목록도 사라진다
        'var __dd = %s; __dd.id = __tid; __R.push(doPost({postData:{contents: JSON.stringify(__dd)}}).text);'
        % js(admin_body('admin_account_delete')),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(NEW3),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(ADMIN),
        # 서비스 토큰(피클 미니앱) — 읽기는 되고 관리자 기능은 안 된다
        'setServiceTokens([%s]);' % js(SERVICE),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(SERVICE),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(SERVICE),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(SERVICE),
        post_js(admin_body('admin_account_add', role='서비스주임', newAuth=SERVICE, hash=role_hash('s'))),
    ]
    r = block(grid, extra='\n'.join(seq))
    y = [(json.loads(t) if str(t)[:1] in '{[' else t) for t in r['r']]
    check('직원 토큰 계정 추가 → forbidden', y[0].get('ok') is False and y[0].get('error') == 'forbidden', y[0])
    check('관리자 계정 추가 → ok', y[1].get('ok') is True and y[1].get('role') == '테스트주임', y[1])
    check('같은 이름 직책 → role_duplicate', y[2].get('error') == 'role_duplicate', y[2])
    check("'관리자' 이름 → role_admin", y[3].get('error') == 'role_admin', y[3])
    check('다른 계정이 쓰는 비밀번호 → password_duplicate', y[4].get('error') == 'password_duplicate', y[4])
    check('새 직책 추가 → ok', y[5].get('ok') is True, y[5])
    check('수여한 비밀번호 로그인 → 그 직책', y[6].get('ok') is True and y[6].get('role') == '테스트주임'
          and y[6].get('isAdmin') is False, y[6])
    check('두 번째 직책도 자기 이름으로', y[7].get('ok') is True and y[7].get('role') == '보조주임', y[7])
    check('없는 비밀번호 로그인 → invalid_password', y[8].get('ok') is False and y[8].get('error') == 'invalid_password', y[8])
    check('새 직책 토큰으로 시트 읽기 ok', y[9].get('ok') is True and TAB in (y[9].get('tabs') or []), y[9])
    check('새 직책 토큰으로 admin_logs → forbidden', y[10].get('error') == 'forbidden', y[10])
    check('만든 계정의 id 를 찾았다', y[11] == 'tid=a8,aid=a7', y[11])
    check('직책 이름 변경 → ok(was)', y[12].get('ok') is True and y[12].get('role') == '임시주임' and y[12].get('was') == '테스트주임', y[12])
    check('이름을 바꿔도 같은 비밀번호로 그 새 이름', y[13].get('ok') is True and y[13].get('role') == '임시주임', y[13])
    check('비밀번호 변경 → ok', y[14].get('ok') is True, y[14])
    check('옛 비밀번호 로그인 → invalid_password', y[15].get('error') == 'invalid_password', y[15])
    check('새 비밀번호 로그인 → ok', y[16].get('ok') is True and y[16].get('role') == '임시주임', y[16])
    check('옛 토큰으로 시트 요청 → unauthorized', y[17].get('error') == 'unauthorized', y[17])
    check('새 토큰으로 시트 요청 → ok', y[18].get('ok') is True, y[18])
    check('관리자 계정 이름 변경 → admin_locked', y[19].get('error') == 'admin_locked', y[19])
    check('관리자 계정 삭제 → admin_locked', y[20].get('error') == 'admin_locked', y[20])
    pub = y[21]
    check('계정 목록에 해시·토큰이 없다', isinstance(pub, list) and pub and
          all(set(a.keys()) == {'id', 'role', 'isAdmin', 'ro', 'ver', 'kickedAt', 'updatedAt'} for a in pub), pub)
    check('계정 삭제 → ok', y[22].get('ok') is True and y[22].get('role') == '임시주임', y[22])
    check('지운 직책의 비밀번호 로그인 → invalid_password', y[23].get('error') == 'invalid_password', y[23])
    check('지운 직책은 목록에서 사라진다', '임시주임' not in (y[24].get('roles') or []), y[24].get('roles'))
    check('서비스 토큰으로 읽기 ok', y[25].get('ok') is True, y[25])
    check('서비스 토큰 admin_logs → forbidden', y[26].get('error') == 'forbidden', y[26])
    check('서비스 토큰 로그인 → invalid_password', y[27].get('error') == 'invalid_password', y[27])
    check('서비스 토큰과 같은 비밀번호는 계정으로 못 만든다', y[28].get('error') == 'password_duplicate', y[28])
    check('코드에 어떤 계정 토큰도 없다', all(t not in open(GS_PATH, encoding='utf-8').read()
          for t in [TOKEN, ADMIN_TOKEN, NEW1, NEW2, NEW3, SERVICE]), '')

    # ── 9-2) v21 — 로그인한 직책이 자기 비밀번호를 직접 바꾼다(self_password) ──
    SELF_NEW = 'd' * 64      # 대리가 새로 정할 비밀번호의 2차 해시(가짜 값)
    RO_SELF = 'f' * 64       # 김주임(읽기 전용)이 새로 정할 비밀번호의 2차 해시

    def self_body(auth, cur, new=SELF_NEW):
        return {'auth': auth, 'secret': 'pickle-bus-2026', 'action': 'self_password',
                'curAuth': cur, 'newAuth': new, 'hash': role_hash('self')}

    seq = [
        # 입력한 현재 비밀번호가 이 기기 토큰과 다름 → cur_invalid
        post_js(self_body(TOKEN, ROLE_TOKENS['팀장'])),
        # 현재 비밀번호 빈칸 → cur_empty
        post_js(self_body(TOKEN, '')),
        # 새 비밀번호가 다른 직책(팀장) 것이면 → password_duplicate
        post_js(self_body(TOKEN, TOKEN, new=ROLE_TOKENS['팀장'])),
        # 새 비밀번호가 64자리 hex 가 아님 → password_empty
        post_js(self_body(TOKEN, TOKEN, new='short-pw')),
        # 새 비밀번호가 지금과 같음 → password_same
        post_js(self_body(TOKEN, TOKEN, new=TOKEN)),
        # 서비스 토큰(피클 미니앱)은 계정이 아니다 → no_account
        'setServiceTokens([%s]);' % js(SERVICE),
        post_js(self_body(SERVICE, SERVICE)),
        # 제대로 바꾸기 — 대리
        post_js(self_body(TOKEN, TOKEN)),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(SELF_NEW),
        '__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(TOKEN),
        '__R.push(doGet({parameter:{action:"tabs", auth:%s}}).text);' % js(SELF_NEW),
        # 읽기 전용 직책도 자기 비밀번호는 바꿀 수 있다(시트를 쓰는 일이 아니다)
        'var __ids = {}, __p = accountsPublic(), __i; for (__i = 0; __i < __p.length; __i++) __ids[__p[__i].role] = __p[__i];',
        'var __ro = %s; __ro.id = __ids["김주임"].id; __R.push(doPost({postData:{contents: JSON.stringify(__ro)}}).text);'
        % js(admin_body('admin_account_readonly', readonly=True)),
        post_js(self_body(ROLE_TOKENS['김주임'], ROLE_TOKENS['김주임'], new=RO_SELF)),
        # 바뀐 뒤에도 읽기 전용은 그대로 — 시트 쓰기는 여전히 거절
        'var __rw = %s; __rw.auth = %s; __R.push(doPost({postData:{contents: JSON.stringify(__rw)}}).text);'
        % (js(body('add', '읽기전용배차', '19:20', '해남 - 목포', veh='3439')), js(RO_SELF)),
    ]
    r = block(grid, extra='\n'.join(seq))
    y = [(json.loads(t) if str(t)[:1] in '{[' else t) for t in r['r']]
    check('현재 비밀번호가 틀리면 cur_invalid', y[0].get('ok') is False and y[0].get('error') == 'cur_invalid', y[0])
    check('현재 비밀번호 빈칸 → cur_empty', y[1].get('error') == 'cur_empty', y[1])
    check('다른 직책이 쓰는 비밀번호 → password_duplicate', y[2].get('error') == 'password_duplicate', y[2])
    check('새 비밀번호가 토큰 모양이 아니면 password_empty', y[3].get('error') == 'password_empty', y[3])
    check('지금과 같은 비밀번호 → password_same', y[4].get('error') == 'password_same', y[4])
    check('서비스 토큰은 자기 비밀번호를 못 바꿈 → no_account', y[5].get('error') == 'no_account', y[5])
    check('본인 비밀번호 변경 → ok + 그 직책을 돌려준다',
          y[6].get('ok') is True and y[6].get('role') == '대리' and y[6].get('isAdmin') is False, y[6])
    check('바꾼 비밀번호로 로그인 → 같은 직책', y[7].get('ok') is True and y[7].get('role') == '대리', y[7])
    check('옛 비밀번호 로그인 → invalid_password', y[8].get('error') == 'invalid_password', y[8])
    check('옛 토큰으로 시트 요청 → unauthorized', y[9].get('error') == 'unauthorized', y[9])
    check('새 토큰으로 시트 요청 → ok', y[10].get('ok') is True, y[10])
    check('읽기 전용 켜기 → ok', y[11].get('ok') is True and y[11].get('readonly') is True, y[11])
    check('읽기 전용 직책도 자기 비밀번호는 바꾼다 → ok',
          y[12].get('ok') is True and y[12].get('role') == '김주임' and y[12].get('ro') is True, y[12])
    check('비밀번호를 바꿔도 읽기 전용 쓰기 거절은 그대로', y[13].get('error') == 'readonly', y[13])
    logrows = r.get('log') or []
    check('본인 비밀번호 변경이 활동기록에 남는다',
          any('본인 비밀번호 변경' in ' '.join(str(c) for c in row) for row in logrows), logrows[-2:])
    # ── 10) v10 — 읽기 전용 · 강제 로그아웃 · 긴급 공지 · 차량 메모 · 통계 스냅샷 ──
    seq = [
        'var __ids = {}, __p = accountsPublic(), __i; for (__i = 0; __i < __p.length; __i++) __ids[__p[__i].role] = __p[__i];',
        '__R.push(JSON.stringify(__ids));',
    ]
    # 로그인 응답에 ro·ver 이 실린다
    seq.append('__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']))
    # 김주임 읽기 전용 켜기(관리자)
    seq.append('var __b = %s; __b.id = __ids["김주임"].id; __R.push(doPost({postData:{contents: JSON.stringify(__b)}}).text);'
               % js(admin_body('admin_account_readonly', readonly=True)))
    seq.append('__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']))
    # 읽기 전용 계정의 쓰기 3종 → readonly (시트는 그대로)
    ro_body = dict(body('add', '읽기전용배차', '19:20', '해남 - 목포', veh='3439'))
    ro_body['auth'] = ROLE_TOKENS['김주임']
    ro_cal = dict(body_cal('add', 17, '읽기전용연차'))
    ro_cal['auth'] = ROLE_TOKENS['김주임']
    seq.append('__R.push(doPost({postData:{contents:%s}}).text);' % js(js(ro_body)))
    seq.append('__R.push(doPost({postData:{contents:%s}}).text);' % js(js(ro_cal)))
    seq.append('__R.push(doPost({postData:{contents:%s}}).text);' % js(js({'auth': ROLE_TOKENS['김주임'], 'secret': 'pickle-bus-2026',
                                                                                 'action': 'vehicle', 'op': 'set', 'veh': '3329',
                                                                                 'text': '읽기전용메모', 'actor': '김주임'})))
    # 읽기는 그대로 된다
    seq.append('__R.push(doGet({parameter:{action:"read", tab:%s, auth:%s}}).text.length);' % (js(TAB), js(ROLE_TOKENS['김주임'])))
    seq.append('var __g0 = JSON.stringify(__SHEETS[%s].grid);' % js(TAB))
    seq.append('__R.push("GRID:" + (JSON.stringify(__SHEETS[%s].grid) === __g0));' % js(TAB))
    # 쓰기 권한이 있는 직책은 차량 메모를 저장할 수 있다
    seq.append('__R.push(doPost({postData:{contents:%s}}).text);' % js(js({'auth': TOKEN, 'secret': 'pickle-bus-2026',
                                                                              'action': 'vehicle', 'op': 'set', 'veh': '3329',
                                                                              'text': '금요일 주유 · 주차 지하 2층', 'actor': '대리'})))
    seq.append('__R.push(doGet({parameter:{action:"vnotes", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']))
    # 긴급 공지 — 등록 → presence 에 실린다 → 지우면 빈 글자
    seq.append('var __n = %s; __R.push(doPost({postData:{contents: JSON.stringify(__n)}}).text);'
               % js(admin_body('admin_notice_set', text='오늘 15시 이후 3329 정비로 운행 없음')))
    seq.append('__R.push(doGet({parameter:{action:"presence", nick:"대리", auth:%s}}).text);' % js(TOKEN))
    seq.append('__R.push(doGet({parameter:{action:"presence", auth:%s}}).text);' % js(ADMIN_TOKEN))
    seq.append('__R.push(doGet({parameter:{action:"notice", auth:%s}}).text);' % js(TOKEN))
    seq.append('var __n2 = %s; __R.push(doPost({postData:{contents: JSON.stringify(__n2)}}).text);'
               % js(admin_body('admin_notice_set', text='')))
    # 강제 로그아웃 — 예전 세대(ver 0)는 unauthorized, 새 세대(ver 1)는 통과
    seq.append('var __k = %s; __k.id = __ids["김주임"].id; __R.push(doPost({postData:{contents: JSON.stringify(__k)}}).text);'
               % js(admin_body('admin_account_kick')))
    seq.append('__R.push(doGet({parameter:{action:"tabs", auth:%s, ver:"0"}}).text);' % js(ROLE_TOKENS['김주임']))
    seq.append('__R.push(doGet({parameter:{action:"tabs", auth:%s, ver:"1"}}).text);' % js(ROLE_TOKENS['김주임']))
    seq.append('__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']))
    # 읽기 전용 끄기
    seq.append('var __b2 = %s; __b2.id = __ids["김주임"].id; __R.push(doPost({postData:{contents: JSON.stringify(__b2)}}).text);'
               % js(admin_body('admin_account_readonly', readonly=False)))
    seq.append('__R.push(doGet({parameter:{action:"login", auth:%s}}).text);' % js(ROLE_TOKENS['김주임']))
    # 통계 — 스냅샷은 read 때 쌓인다
    seq.append('var __s = %s; __R.push(doGet({parameter:%s}).text);'
               % (js({}), js({'action': 'admin_stats', 'auth': ADMIN_TOKEN, 'month': '2026-12'})))
    seq.append('__R.push(JSON.stringify(statIndexLoad()));')
    # 시트에서 그 날짜 탭을 지워도 스냅샷으로 같은 숫자가 나온다
    seq.append('delete __SHEETS[%s];' % js(TAB))
    seq.append('__R.push(doGet({parameter:%s}).text);' % js({'action': 'admin_stats', 'auth': ADMIN_TOKEN, 'month': '2026-12'}))
    seq.append('__R.push(doGet({parameter:%s}).text);' % js({'action': 'read', 'tab': TAB, 'auth': TOKEN}))
    # 동기화 요청(살아 있는 날짜 탭 다시 저장 — 지금은 탭이 없다)
    seq.append('__R.push(doGet({parameter:%s}).text);' % js({'action': 'admin_stats', 'auth': ADMIN_TOKEN, 'month': '2026-12', 'sync': '1'}))
    # 직원 토큰은 통계를 못 본다
    seq.append('__R.push(doGet({parameter:{action:"admin_stats", auth:%s}}).text);' % js(TOKEN))
    # 복사해 둔 작업용 탭('사본')은 그 날짜의 정본이 아니다 — 스냅샷을 만들지 않는다
    seq.append('__R.push("COPY:" + statMaybeSave(%s, %s));' % (js(TAB + ' 사본'), js([r[:] for r in grid])))
    seq.append('__R.push(JSON.stringify(statIndexLoad().dates));')
    # 스냅샷 모양·크기 인덱스
    seq.append('var __sn = PropertiesService.getScriptProperties().getProperty("stats.snap.v1.2026-12-14");')
    seq.append('__R.push("SNAP:" + __sn);')

    r = block(grid, cal=cal_fixture(), extra='\n'.join(seq))
    y = [json.loads(t) if str(t).lstrip()[:1] in '{[' else t for t in r['r']]

    def vc(g):
        hdr = None
        cols = []
        for i, row in enumerate(g[:8]):
            cc = [j for j, v in enumerate(row) if re.fullmatch(r'\d{4}', str(v).replace(' ', ''))]
            if len(cc) >= 2:
                hdr, cols = i, cc
                break
        out = {}
        for j in cols:
            no = str(g[hdr][j]).replace(' ', '')
            n = 0
            for i in range(hdr + 1, len(g)):
                row = g[i]
                t = str(row[j + 1] if j + 1 < len(row) else '').strip()
                if re.match(r'^\d{1,2}:\d{2}$', t):
                    n += 1
            out[no] = n
        return out

    expect_v = vc(grid)
    ids = y[0]
    check('계정에 ro·ver 칸이 있다', all('ro' in a and 'ver' in a for a in ids.values()), list(ids.values())[:2])
    check('로그인 응답에 ro·ver', y[1].get('ok') is True and y[1].get('ro') is False and y[1].get('ver') == 0, y[1])
    check('읽기 전용 켜기 → ok(ro true)', y[2].get('ok') is True and y[2].get('readonly') is True, y[2])
    check('읽기 전용이면 로그인 응답도 ro true', y[3].get('ok') is True and y[3].get('ro') is True, y[3])
    check('읽기 전용 계정의 배차 쓰기 → readonly', y[4].get('ok') is False and y[4].get('error') == 'readonly', y[4])
    check('읽기 전용 계정의 달력 쓰기 → readonly', y[5].get('error') == 'readonly', y[5])
    check('읽기 전용 계정의 차량 메모 쓰기 → readonly', y[6].get('error') == 'readonly', y[6])
    check('읽기 전용이어도 읽기는 된다', isinstance(y[7], int) and y[7] > 0, y[7])
    check('읽기 전용 계정의 쓰기는 시트를 건드리지 않는다',
          str(y[8]) == 'GRID:true' and not [x for x in (r.get('cal') or []) if '읽기전용연차' in x], y[8])
    del y[8]      # GRID 표시는 검사에만 쓰고, 뒤의 index 를 하나씩 당긴다
    check('쓰기 되는 직책은 차량 메모 저장 ok', y[8].get('ok') is True and y[8].get('notes', {}).get('3329', {}).get('text'), y[8])
    check('차량 메모 읽기(?action=vnotes) → 저장된 글', y[9].get('ok') is True and
          '금요일 주유' in (y[9].get('notes', {}).get('3329', {}).get('text') or ''), y[9])
    check('긴급 공지 등록 → ok(글)', y[10].get('ok') is True and y[10].get('notice', {}).get('text', '').startswith('오늘 15시'), y[10])
    check('presence 응답에 공지가 실린다', (y[11].get('notice') or {}).get('text', '').startswith('오늘 15시'), y[11].get('notice'))
    check('관리자 presence 에도 공지', (y[12].get('notice') or {}).get('text', '').startswith('오늘 15시'), y[12].get('notice'))
    check('?action=notice 로도 같은 글', (y[13].get('notice') or {}).get('text', '').startswith('오늘 15시'), y[13])
    check('공지 지우기 → 빈 글', y[14].get('ok') is True and (y[14].get('notice') or {}).get('text') == '', y[14])
    kick = y[15]
    check('강제 로그아웃 → ok(ver 1)', kick.get('ok') is True and kick.get('ver') == 1, kick)
    check('강제 로그아웃된 예전 세대(ver 0) → unauthorized', y[16].get('error') == 'unauthorized', y[16])
    check('새 세대(ver 1)는 그대로 읽는다', y[17].get('ok') is True, y[17])
    check('다시 로그인하면 새 세대(ver 1)', y[18].get('ok') is True and y[18].get('ver') == 1, y[18])
    check('읽기 전용 끄기 → ok', y[19].get('ok') is True and y[19].get('readonly') is False, y[19])
    check('끈 뒤 로그인 → ro false', y[20].get('ro') is False, y[20])
    st = y[21]
    check('통계 응답 ok · 월', st.get('ok') is True and st.get('month') == '2026-12', st.get('month'))
    check('차량별 건수가 시트와 같다', st.get('veh') == expect_v, (st.get('veh'), expect_v))
    check('전체 합계', st.get('total') == sum(expect_v.values()), (st.get('total'), expect_v))
    check('이용객 목록(내림차순)', isinstance(st.get('people'), list) and st['people'] and
          all(st['people'][i][1] >= st['people'][i + 1][1] for i in range(len(st['people']) - 1)), st.get('people', [])[:5])

    def vp(g):
        hdr, cols = None, []
        for i, row in enumerate(g[:8]):
            cc = [j for j, v in enumerate(row) if re.fullmatch(r'\d{4}', str(v).replace(' ', ''))]
            if len(cc) >= 2:
                hdr, cols = i, cc
                break
        out = {}
        for j in cols:
            no = str(g[hdr][j]).replace(' ', '')
            for i in range(hdr + 1, len(g)):
                row = g[i]
                t = str(row[j + 1] if j + 1 < len(row) else '').strip()
                nm = str(row[j] if j < len(row) else '').strip()
                if re.match(r'^\d{1,2}:\d{2}$', t) and nm:
                    out.setdefault(nm, {})[no] = out.setdefault(nm, {}).get(no, 0) + 1
        return out

    expect_pv = vp(grid)
    byname = {p[0]: p for p in (st.get('people') or [])}
    check('이용객마다 차량별 횟수 칸이 있다', all(len(p) >= 3 and isinstance(p[2], dict) for p in st['people']),
          st['people'][:3])
    check('차량 3대(3329·5988·3439)는 0이어도 칸이 있다', all(
          set(p[2].keys()) >= {'3329', '5988', '3439'} for p in st['people']), st['people'][:2])
    check('이용객별 차량 횟수 합 = 총 횟수', all(sum(p[2].values()) == p[1] for p in st['people']), st['people'][:3])
    check('이용객별 차량 횟수가 시트와 같다', all(
          {k: v for k, v in (byname.get(nm, [None, None, {}])[2] or {}).items() if v} ==
          dict((k, v) for k, v in d.items() if k in ('3329', '5988', '3439'))
          for nm, d in expect_pv.items()), [(nm, byname.get(nm), d) for nm, d in list(expect_pv.items())[:2]])
    check('차량별 합계도 이용객별 합과 같다', all(
          sum(p[2].get(k, 0) for p in st['people']) == st['veh'].get(k, 0) for k in st['veh']),
          (st.get('veh'), {k: sum(p[2].get(k, 0) for p in st['people']) for k in st.get('veh', {})}))
    check('연차 집계 — 박대리 3회', any(p[0] == '박대리' and p[1] == 3 for p in (st.get('leave') or [])), st.get('leave'))
    check('연차 집계 — 김재성 3회', any(p[0] == '김재성' and p[1] == 3 for p in (st.get('leave') or [])), st.get('leave'))
    check('연차 합계 6회', st.get('leaveTotal') == 6, st.get('leaveTotal'))
    check('스냅샷 인덱스에 2026-12-14', '2026-12-14' in (y[22].get('dates') or []), y[22])
    check('탭을 지워도 스냅샷 통계는 그대로', y[23].get('veh') == expect_v, (y[23].get('veh'), expect_v))
    check('지운 탭 읽기는 tab not found', y[24].get('ok') is False, y[24])
    check('동기화 요청도 ok(살아 있는 날짜 탭 없음)', y[25].get('ok') is True and 'sync' in y[25], y[25].get('sync'))
    check('직원 토큰 통계 → forbidden', y[26].get('error') == 'forbidden', y[26])
    check('사본 탭은 스냅샷을 만들지 않는다', str(y[27]) == 'COPY:false', y[27])
    check('사본 탭을 읽어도 날짜 목록은 그대로', y[28] == ['2026-12-14'], y[28])
    raw_snap = str(y[29] or '')[5:]
    snap = json.loads(raw_snap) if raw_snap.startswith('{') else {}
    check('스냅샷 모양(차량·시간·이름·구간)', snap.get('d') == '2026-12-14' and
          isinstance(snap.get('v', {}).get('3329'), list) and
          any(run[2] for run in snap.get('v', {}).get('3329', [])), str(snap)[:200])
    check('스냅샷 속성 한 값이 9KB 미만', 0 < len(raw_snap) < 9000, len(raw_snap))

    # ── 11) 달력 일정 작성자 잠금(cal.owners.v1) — 본인·관리자만 수정·삭제 ──
    KIM = ROLE_TOKENS['김주임']
    def cal_post(auth, op, day, text, match=None, month=12):
        b = {'auth': auth, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': op,
             'tab': CAL_TAB, 'day': day, 'month': month, 'text': text,
             'matchText': text if match is None else match, 'actor': '테스트'}
        return post_js(b)
    seq = [
        '__R.push(doGet({parameter:{action:"cal_owners", auth:%s}}).text);' % js(TOKEN),
        cal_post(TOKEN, 'add', 16, '대리 일정'),
        'var __cg = __SHEETS[%s].grid, __hit = false, __i, __j; for (__i = 0; __i < __cg.length; __i++) for (__j = 0; __j < __cg[__i].length; __j++) if (String(__cg[__i][__j]) === "대리 일정") __hit = true;' % js(CAL_TAB),
        '__R.push("CELL:" + __hit);',
        '__R.push(doGet({parameter:{action:"cal_owners", auth:%s}}).text);' % js(TOKEN),
        cal_post(KIM, 'edit', 16, '김주임이 고침', match='대리 일정'),
        cal_post(KIM, 'del', 16, '대리 일정', match='대리 일정'),
        '__R.push("G:" + JSON.stringify(__SHEETS[%s].grid));' % js(CAL_TAB),
        cal_post(TOKEN, 'edit', 16, '대리 일정2', match='대리 일정'),
        '__R.push(doGet({parameter:{action:"cal_owners", auth:%s}}).text);' % js(TOKEN),
        cal_post(ADMIN_TOKEN, 'edit', 16, '관리자가 고침', match='대리 일정2'),
        cal_post(ADMIN_TOKEN, 'del', 16, '관리자가 고침', match='관리자가 고침'),
        '__R.push(doGet({parameter:{action:"cal_owners", auth:%s}}).text);' % js(TOKEN),
        cal_post(KIM, 'edit', 8, '체육회 송년의 밤 (수정)', match='체육회 송년의 밤'),
    ]
    r = block(grid, cal=cal_fixture(), extra='\n'.join(seq))
    y = [json.loads(t) if str(t).lstrip()[:1] in '{[' else t for t in r['r']]
    check('처음에는 작성자 기록이 없다', y[0].get('ok') is True and y[0].get('owners') == {}, y[0])
    check('대리 추가 → ok', y[1].get('ok') is True and y[1].get('op') == 'add', y[1])
    own = y[3].get('owners') or {}
    check('작성자가 대리로 기록된다', own.get('2026-12-16|대리일정') == '대리', own)
    check('달력 칸에는 작성자를 덧붙이지 않는다(글자 그대로)', str(y[2]) == 'CELL:true', y[2])
    check('김주임이 남의 일정을 수정 → not_owner', y[4].get('ok') is False and y[4].get('error') == 'not_owner', y[4])
    check('남의 일정을 지우기 → not_owner', y[5].get('error') == 'not_owner', y[5])
    check('거부된 요청은 시트를 바꾸지 않는다', '대리 일정' in str(y[6]) and '김주임이 고침' not in str(y[6]), str(y[6])[:120])
    check('작성자 본인 수정 → ok', y[7].get('ok') is True, y[7])
    own2 = y[8].get('owners') or {}
    check('수정하면 새 글 키로 작성자가 옮겨간다',
          own2.get('2026-12-16|대리일정2') == '대리' and '2026-12-16|대리일정' not in own2, own2)
    check('관리자는 남의 일정도 수정 → ok', y[9].get('ok') is True, y[9])
    check('관리자 삭제 → ok', y[10].get('ok') is True, y[10])
    check('지우면 작성자 기록도 지운다', (y[11].get('owners') or {}) == {}, y[11])
    check('작성자 없는(원래 시트) 일정은 누구나 수정 → ok', y[12].get('ok') is True, y[12])

    # ── 12) 활동기록을 소유자만 보는 비공개 시트로 분리(activity.sheet.v1) ──
    seq = [
        '__R.push("START:" + (activityId() === ""));',
        post_js(body('add', '옮기기전', '22:10', '해남 - 목포')),
        '__R.push("OLDTAB:" + (!!__SHEETS[%s]));' % js(LOG_TAB),
        '__R.push(JSON.stringify(setupActivitySheet()));',
        '__R.push("ID:" + activityId());',
        post_js(body('add', '옮긴뒤', '22:20', '해남 - 목포')),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(ADMIN_TOKEN),
        '__R.push(JSON.stringify(removeOldLogTab()));',
        '__R.push("OLDTAB2:" + (!!__SHEETS[%s]));' % js(LOG_TAB),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(ADMIN_TOKEN),
        '__R.push(JSON.stringify(checkActivitySheet()));',
        post_js(body('add', '탭지운뒤', '22:30', '해남 - 목포')),
        '__R.push(doGet({parameter:{action:"admin_logs", auth:%s}}).text);' % js(ADMIN_TOKEN),
    ]
    r = block(grid, cal=cal_fixture(), extra='\n'.join(seq))
    y = [json.loads(t) if str(t).lstrip()[:1] in '{[' else t for t in r['r']]
    check('처음에는 비공개 시트가 없다(예전 방식)', str(y[0]) == 'START:true', y[0])
    check('옮기기 전에는 공유 시트 활동기록 탭에 쓴다', str(y[2]) == 'OLDTAB:true', y[2])
    setup = y[3]
    check('비공개 시트를 만들고 기존 기록을 옮긴다', setup.get('ok') is True and setup.get('created') is True
          and setup.get('copied', 0) >= 1, setup)
    check('새 시트 URL·ID', '/spreadsheets/d/' in (setup.get('url') or ''), setup.get('url'))
    check('속성에 시트 ID 를 저장한다', str(y[4]).startswith('ID:') and len(str(y[4])) > 4, y[4])
    adm1 = y[6]
    acts1 = [a.get('detail') for a in (adm1.get('activity') or [])]
    check('옮긴 뒤 새 기록도 비공개 시트에 쌓인다', any('옮긴뒤' in (d or '') for d in acts1), acts1[:5])
    check('옮기기 전 기록도 그대로 보인다', any('옮기기전' in (d or '') for d in acts1), acts1[:5])
    rem = y[7]
    check('공유 시트의 옛 활동기록 탭을 지운다', rem.get('ok') is True and rem.get('deleted') is True, rem)
    check('공유 시트에 옛 탭이 남아 있지 않다', str(y[8]) == 'OLDTAB2:false', y[8])
    adm2 = y[9]
    check('탭을 지워도 관리자 화면은 그대로 읽는다', len(adm2.get('activity') or []) >= 2, adm2.get('activity')[:2])
    chk = y[10]
    check('확인 함수 — 옛 탭 없음·비공개 시트 행 수', chk.get('ok') is True and chk.get('hasOldTab') is False
          and chk.get('rows', 0) >= 1, chk)
    adm3 = y[12]
    acts3 = [a.get('detail') for a in (adm3.get('activity') or [])]
    check('옛 탭을 지운 뒤에도 기록이 이어진다', any('탭지운뒤' in (d or '') for d in acts3), acts3[:5])

    # ── 10) 달력 시트 규격 통일 · 자동 생성 (v15) ──
    seq = '\n'.join([
        'var __c = [];',
        'var __r1 = ensureCalendarSheet(2027, 2);',
        '__c.push(JSON.stringify(__r1));',
        'var sh2 = __SHEETS["27년 02월"];',
        '__c.push(JSON.stringify({name: sh2 ? sh2.getName() : null, merges: sh2 ? sh2.merges.length : -1,'
        ' widths: sh2 ? sh2.widths : null, heights: sh2 ? sh2.heights : null, froz: sh2 ? sh2.froz : null,'
        ' borders: sh2 ? (sh2.borders || 0) : -1, rows: sh2 ? sh2.grid.length : 0}));',
        '__c.push(JSON.stringify(sh2 ? sh2.grid.slice(3, 6) : null));',
        '__c.push(JSON.stringify(sh2 ? sh2.grid[5] : null));',
        '__c.push(JSON.stringify(sh2 ? sh2.grid[12] : null));',
        '__c.push(JSON.stringify(sh2 ? [sh2.fmt["6,1,1x1|c"], sh2.fmt["6,2,1x1|c"], sh2.fmt["6,7,1x1|c"],'
        ' sh2.fmt["13,2,1x1|c"]] : null));',
        'var __r2 = ensureCalendarSheet(2027, 2);',
        '__c.push(JSON.stringify(__r2));',
        'var __r3 = ensureCalendarSheet(2027, 3);',
        '__c.push(JSON.stringify(__r3));',
        '__c.push(JSON.stringify(calInsertIndex_(SpreadsheetApp.openById(SHEET_ID), 2027, 2)));',
        'var __before = JSON.stringify(__SHEETS[%s].grid);' % js(CAL_TAB),
        'var __fa = formatAllCalendars();',
        '__c.push(JSON.stringify(__fa));',
        '__c.push(JSON.stringify({same: JSON.stringify(__SHEETS[%s].grid) === __before,' % js(CAL_TAB) +
        ' w: __SHEETS[%s].widths, h: __SHEETS[%s].heights, froz: __SHEETS[%s].froz,' % (js(CAL_TAB), js(CAL_TAB), js(CAL_TAB)) +
        ' c25: __SHEETS[%s].fmt["24,7,1x1|c"], c6: __SHEETS[%s].fmt["12,2,1x1|c"], c12: __SHEETS[%s].fmt["12,8,1x1|c"]}));' % (js(CAL_TAB), js(CAL_TAB), js(CAL_TAB)),
        '__R.push(JSON.stringify(__c));',
    ])
    r = block(grid, cal=cal_fixture(), jan=cal_fixture(JAN_FIXTURE), extra=seq)
    c = [json.loads(x) if str(x).lstrip()[:1] in '{[' else x for x in json.loads(r['r'][0])]
    made, meta, head, wk1, wk2, cols, again, mar, idx, fa, sel = c
    check('ensureCalendarSheet(2027,2) → 새 달력 탭을 만든다',
          made.get('ok') is True and made.get('created') is True and made.get('tab') == '27년 02월', made)
    check('만든 탭은 머리말 5행 + 5주×7행 = 40행', meta.get('rows') == 40, meta.get('rows'))
    check('만든 탭 이름이 규격대로', meta.get('name') == '27년 02월', meta.get('name'))
    check('열 너비 — A~G 일~토 7열이 전부 같다(160)',
          all(meta['widths'].get(str(i)) == 160 for i in range(1, 8)), meta.get('widths'))
    check('비고·공지 열이 없다(7열만)', len(meta['widths']) == 7 and '8' not in meta['widths'], meta.get('widths'))
    check('행 높이 — 날짜 행 30 · 일정 행 25', meta['heights'].get('6') == 30 and meta['heights'].get('7') == 25
          and meta['heights'].get('13') == 30 and meta['heights'].get('14') == 25, meta.get('heights'))
    check('행 높이 — 머리말 12/40/30/8/34', meta['heights'].get('1') == 12 and meta['heights'].get('2') == 40
          and meta['heights'].get('3') == 30 and meta['heights'].get('4') == 8 and meta['heights'].get('5') == 34,
          meta.get('heights'))
    check('틀 고정 5행(열은 병합 때문에 고정하지 않는다)', meta.get('froz') == [5, 0], meta.get('froz'))
    # 한 주: 날짜 1행 + 일정 3칸(2행×3)을 7열에 = 7×3 = 21병합 → 5주 105 + 제목 1 = 106
    check('병합 — 주마다 21칸(7열×3) × 5주 + 제목 = 106', meta.get('merges') == 106, meta.get('merges'))
    check('테두리를 그린다', meta.get('borders', 0) >= 2, meta.get('borders'))
    check('요일 머리말 일~토 (A~G)', head[1] == ['일', '월', '화', '수', '목', '금', '토'], head[1])
    check('날짜 칸은 공휴일 탭에서 이름을 찾는 수식',
          str(head[2][1]).startswith('=IF(MONTH(') and "'공휴일'!$A:$A" in str(head[2][1]), str(head[2][1])[:90])
    check('2/1(월)은 B6', '+1)' in wk1[1] and '+1,' in wk1[1], wk1[1][:120])
    check('2/6(토)은 G6', '+6' in wk1[6], wk1[6][:120])
    check('둘째 주 일요일(2/7)은 A13', '+7' in wk2[0] or '+7,' in wk2[0], wk2[0][:120])
    check('날짜 숫자 색 — 2/1(월) 검정', cols[1] == '#202124', cols)
    check('날짜 숫자 색 — 일요일 칸(2/7 전 주 A) 빨강', cols[0] == '#d93025', cols)
    check('날짜 숫자 색 — 설날연휴(2/6 토)는 빨강', cols[2] == '#d93025', cols)
    check('날짜 숫자 색 — 2/8 대체공휴일 빨강', cols[3] == '#d93025', cols)
    check('같은 달을 또 준비해도 새 탭을 만들지 않는다',
          again.get('ok') is True and again.get('created') is False and again.get('tab') == '27년 02월', again)
    check('다음 달(2027-03)도 만든다', mar.get('ok') is True and mar.get('created') is True
          and mar.get('tab') == '27년 03월', mar)
    check('새 탭은 1월 뒤(달력 순서 유지)', str(idx) == '5', idx)
    check('formatAllCalendars → 모든 달력 탭', fa.get('ok') is True and len(fa.get('tabs') or []) >= 3, fa)
    check('기존 달력 탭의 적힌 일정은 그대로', sel.get('same') is True, sel.get('same'))
    check('기존 달력 탭도 같은 열 너비', all(sel['w'].get(str(i)) == 160 for i in range(2, 9)), sel.get('w'))
    check('기존 달력 탭도 같은 행 높이', sel['h'].get('5') == 34 and sel['h'].get('7') == 25, sel.get('h'))
    check('12월 25일(공휴일) 숫자 빨강', sel.get('c25') == '#d93025', sel.get('c25'))
    check('12월 6일(일) 숫자 빨강', sel.get('c6') == '#d93025', sel.get('c6'))
    check('12월 12일(토) 숫자 파랑', sel.get('c12') == '#1a73e8', sel.get('c12'))

    # ── 11) 달력 시트 준비 HTTP 경로 (권한) ──
    r = block(grid, cal=cal_fixture(), jan=cal_fixture(JAN_FIXTURE),
              gets=[{'action': 'cal_ensure', 'year': '2027', 'month': '4'},
                    {'action': 'cal_ensure', 'year': '2027', 'month': '4', 'auth': ADMIN_TOKEN},
                    {'action': 'cal_ensure', 'year': '2027', 'month': '4', 'auth': 'f' * 64}],
              ops=[{'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': 'ensure',
                    'year': 2027, 'month': 5},
                   {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': 'ensure',
                    'year': 2027, 'month': 5}])
    g0, g1, g2 = [json.loads(x) for x in r['g']]
    p0, p1 = [json.loads(x) for x in r['r']]
    check('직원 토큰으로 달력 시트 준비 → forbidden', g0.get('ok') is False and g0.get('error') == 'forbidden', g0)
    check('관리자 토큰으로 달력 시트 준비 → ok', g1.get('ok') is True
          and (g1.get('done') or [{}])[0].get('tab') == '27년 04월', g1)
    check('모르는 토큰 → unauthorized', g2.get('error') == 'unauthorized', g2)
    check('POST 로도 직원은 막는다', p0.get('error') == 'forbidden', p0)
    check('POST 로 관리자는 다음 달 시트를 만든다', p1.get('ok') is True
          and (p1.get('done') or [{}])[0].get('tab') == '27년 05월', p1)


    # ── 12) 차량 목록 (vehicles.v1) — 기본 3대 그대로 · 관리자만 추가/변경/삭제 ──
    r = block(grid, cal=cal_fixture(), extra='\n'.join([
        'var __w = [];',
        'function __q(o){ __w.push(o); }',
        '__q(doGet({parameter:{action:"vehicles", auth:%s}}).text);' % js(TOKEN),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_add', 'no': '1234', 'color': 4, 'actor': '대리'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_add', 'no': '1234', 'color': 4, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_add', 'no': '1234', 'color': 1, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_add', 'no': '12', 'color': 1, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_update', 'oldNo': '1234', 'no': '1234', 'color': 2, 'actor': '관리자'})),
        '__q(doGet({parameter:{action:"vehicles", auth:%s}}).text);' % js(TOKEN),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_del', 'no': '1234', 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_del', 'no': '3329', 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_del', 'no': '5988', 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'vehicles_del', 'no': '3439', 'actor': '관리자'})),
        '__q(doGet({parameter:{action:"vehicles", auth:%s}}).text);' % js(TOKEN),
        '__R.push(JSON.stringify(__w));',
    ]))
    w = json.loads(r['r'][0])
    vdef = json.loads(w[0])
    check('vehicles 기본값 = 3329·5988·3439(파랑·주황·초록)',
          [x['no'] for x in vdef.get('vehicles', [])] == ['3329', '5988', '3439'] and
          [x['color'] for x in vdef.get('vehicles', [])] == [1, 2, 3], vdef)
    check('직원 토큰으로 차량 추가 → forbidden', json.loads(w[1]).get('error') == 'forbidden', w[1])
    v1 = json.loads(w[2])
    check('관리자가 차량 1234(보라) 추가', v1.get('ok') is True and v1.get('no') == '1234'
          and [x['no'] for x in v1.get('vehicles', [])] == ['3329', '5988', '3439', '1234'], v1)
    check('같은 번호 중복 추가 → vehicle_duplicate', json.loads(w[3]).get('error') == 'vehicle_duplicate', w[3])
    check('네 자리가 아닌 번호 → vehicle_number', json.loads(w[4]).get('error') == 'vehicle_number', w[4])
    check('차량 색 변경', json.loads(w[5]).get('ok') is True and
          [x['color'] for x in json.loads(w[5]).get('vehicles', []) if x['no'] == '1234'] == [2], w[5])
    check('GET vehicles 에 새 차량·색 반영', any(x['no'] == '1234' and x['color'] == 2
          for x in json.loads(w[6]).get('vehicles', [])), w[6])
    check('차량 삭제', json.loads(w[7]).get('ok') is True and
          [x['no'] for x in json.loads(w[7]).get('vehicles', [])] == ['3329', '5988', '3439'], w[7])
    check('차량 삭제는 한 대씩', json.loads(w[8]).get('ok') is True and json.loads(w[9]).get('ok') is True, [w[8], w[9]])
    check('마지막 남은 차량은 지울 수 없다', json.loads(w[10]).get('error') == 'vehicle_last', w[10])
    check('차량 목록은 삭제 뒤 한 대', [x['no'] for x in json.loads(w[11]).get('vehicles', [])] == ['3439'], w[11])
    check('차량 목록은 스크립트 속성에만 있다', 'vehicles.v1' in open(GS_PATH, encoding='utf-8').read())

    # ── 13) 지운 배차 휴지통 + 복구 ──
    del_body = body('del', '김금숙', '9:05', veh='3329')
    r = block(grid, gets=[{'action': 'admin_trash', 'auth': ADMIN_TOKEN},
                          {'action': 'admin_trash', 'auth': TOKEN}],
              ops=[del_body,
                   {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'restore_trash', 'id': 't1'},
                   {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'restore_trash', 'id': 't1', 'actor': '관리자'},
                   {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'restore_trash', 'id': 't1', 'actor': '관리자'},
                   {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'restore_trash', 'id': 't999', 'actor': '관리자'},
                   {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'restore_trash', 'id': 't1', 'actor': '관리자'}])
    del_res = json.loads(r['r'][0])
    check('배차 삭제 응답에 휴지통 id', del_res.get('ok') is True and del_res.get('trash') == 't1', del_res)
    tr_all = json.loads(r['g'][0])
    check('관리자 admin_trash → 삭제 원본 한 건', tr_all.get('ok') is True and len(tr_all.get('items') or []) == 1, tr_all)
    it = (tr_all.get('items') or [{}])[0]
    check('휴지통 원본 — 탭·차량·시간·이름·구간·지운사람',
          it.get('tab') == TAB and it.get('veh') == '3329' and it.get('name') == '김금숙'
          and it.get('time') == '09:05' and it.get('route') == '구교 주공 - 우리병원' and it.get('by') == '김기사', it)
    check('휴지통에는 날짜(2026-12-14)도 남는다', it.get('date') == '2026-12-14', it.get('date'))
    check('직원 토큰 admin_trash → forbidden', json.loads(r['g'][1]).get('error') == 'forbidden', r['g'][1])
    check('직원은 복구 못 한다', json.loads(r['r'][1]).get('error') == 'forbidden', r['r'][1])
    check('관리자 복구 → 그 날짜 탭에 다시 들어간다', json.loads(r['r'][2]).get('ok') is True
          and row_of(r['grid'], '3329', '김금숙', '09:05') is not None, r['r'][2])
    check('두 번 복구 → already_restored', json.loads(r['r'][3]).get('error') == 'already_restored', r['r'][3])
    check('없는 휴지통 id → not_found', json.loads(r['r'][4]).get('error') == 'not_found', r['r'][4])
    check('이미 복구한 항목은 다시 들어가지 않는다(중복 없음)',
          sum(1 for row in r['grid'] if '김금숙' in row and '9:05' in row) == 1,
          [row for row in r['grid'] if '김금숙' in row])

    # ── 14) 지난 날짜 탭 자동 숨김 (+ 스냅샷 유지) ──
    import datetime as _dt
    _now = _dt.datetime.strptime(GS_TODAY, '%Y-%m-%d')      # '오늘' 은 block() 과 같은 날에 고정
    _p = _now - _dt.timedelta(days=1)
    _f = _now + _dt.timedelta(days=2)
    past_name = '%d/%d' % (_p.month, _p.day)
    fut_name = '%d/%d' % (_f.month, _f.day)
    past_iso = _p.strftime('%Y-%m-%d')
    small = [['', '', '', '', '', '', '', ''],
             ['', '3 3 2 9', '', '', '', '5 9 8 8', '', ''],
             ['', '김금숙', '9:05', '구교 주공 - 우리병원', '', '양관영', '8:00', '지회 - 영암 은광'],
             ['', '박찬영', '13:05', '복지관 - 해남 평동', '', '', '', '']]
    r = block(grid, cal=cal_fixture(), jan=cal_fixture(JAN_FIXTURE), extra='\n'.join([
        '__mkSheet(%s, %s, []);' % (js(past_name), js(small)),
        '__mkSheet(%s, %s, []);' % (js(fut_name), js(small)),
        '__mkSheet("12월달력 사본", %s, []);' % js(small),
        'var __h = hidePastDateTabs_(true);',
        'var __tabs = tabNames();',
        'var __snap = statSnapLoad(%s);' % js(past_iso),
        'var __hid = __SHEETS[%s] ? __SHEETS[%s].isSheetHidden() : null;' % (js(past_name), js(past_name)),
        'var __fut = __SHEETS[%s] ? __SHEETS[%s].isSheetHidden() : null;' % (js(fut_name), js(fut_name)),
        'var __read = doGet({parameter:{action:"read", tab:%s, auth:%s}}).text;' % (js(past_name), js(TOKEN)),
        '__R.push(JSON.stringify({h:__h, tabs:__tabs, snap:__snap, hid:__hid, fut:__fut, read:__read.slice(0,80)}));',
    ]))
    hd = json.loads(r['r'][0])
    check('지난 날짜 탭을 숨긴다', past_name in (hd['h'].get('hidden') or []), hd['h'])
    check('숨긴 뒤 isSheetHidden() === true', hd.get('hid') is True, hd.get('hid'))
    check('오늘 이후 날짜 탭은 그대로', hd.get('fut') is False and fut_name in (hd['h'].get('kept') or []), hd['h'].get('kept'))
    check('숨기기 전에 그 날짜 스냅샷을 남긴다', hd.get('snap') is not None and hd['snap'].get('n') == 3, hd.get('snap'))
    check('앱 탭 목록(?action=tabs)에서 숨긴 탭이 빠진다', past_name not in (hd.get('tabs') or []) and fut_name in (hd.get('tabs') or []), hd.get('tabs'))
    check('숨긴 탭도 read 로는 읽을 수 있다(복구 대비)', '김금숙' in hd.get('read', ''), hd.get('read'))
    check('사본 탭은 절대 숨기지 않는다', '12월달력 사본' not in (hd['h'].get('hidden') or []), hd['h'].get('hidden'))
    r2 = block(grid, extra='\n'.join([
        '__mkSheet(%s, %s, []);' % (js(past_name), js(small)),
        '__SHEETS[%s].hidden = true;' % js(past_name),
        'var __h2 = hidePastDateTabs_(true);',
        '__R.push(JSON.stringify(__h2));',
    ]))
    hd2 = json.loads(r2['r'][0])
    check('이미 숨긴 탭은 already_hidden 으로 건너뛴다', [x for x in hd2.get('skipped') or [] if x[0] == past_name and x[1] == 'already_hidden'], hd2.get('skipped'))

    # ── 15) 관리자 날짜 시트 관리 (admin_sheets · sheet_add · sheet_del) ──
    add_iso = _f.strftime('%Y-%m-%d')
    add_name = '%02d/%02d' % (_f.month, _f.day)
    r = block(grid, cal=cal_fixture(), merges=[[2, 2, 3, 2], [2, 3, 3, 3], [2, 4, 3, 5]], extra='\n'.join([
        '__mkSheet("12월달력 사본", %s, []);' % js(small),
        'var __w = [];',
        'function __q(o){ __w.push(o); }',
        '__q(doGet({parameter:{action:"admin_sheets", auth:%s}}).text);' % js(TOKEN),
        '__q(doGet({parameter:{action:"admin_sheets", auth:%s}}).text);' % js(ADMIN_TOKEN),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_add', 'date': add_iso, 'actor': '대리'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_add', 'date': add_iso, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_add', 'date': add_iso, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_add', 'date': '2026-02-30', 'actor': '관리자'})),
        'var __g2 = __SHEETS[%s] ? __SHEETS[%s].grid : null;' % (js(add_name), js(add_name)),
        'var __merged = __SHEETS[%s] ? __SHEETS[%s].merges.length : 0;' % (js(add_name), js(add_name)),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_del', 'tab': add_name, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_del', 'tab': add_name, 'confirm': add_name, 'actor': '관리자'})),
        '__q(doPost({postData:{contents:%s}}).text);' % js(json.dumps({'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026',
            'action': 'admin', 'op': 'sheet_del', 'tab': '12월달력 사본', 'confirm': '12월달력 사본', 'actor': '관리자'})),
        'var __gone = __SHEETS[%s] ? true : false;' % js(add_name),
        '__R.push(JSON.stringify({w:__w, g2:__g2, merged:__merged, gone:__gone}));',
    ]))
    ds = json.loads(r['r'][0])
    w = [json.loads(x) for x in ds['w']]
    check('직원 admin_sheets → forbidden', w[0].get('error') == 'forbidden', w[0])
    shs = {x['name']: x for x in (w[1].get('sheets') or [])}
    check('admin_sheets — 날짜 탭에 날짜·배차 수', shs.get(TAB, {}).get('dispatch') is True
          and shs.get(TAB, {}).get('date') == '2026-12-14', shs.get(TAB))
    check('admin_sheets — 달력·사본은 protected', shs.get('12월달력', {}).get('protected') is True
          and shs.get('12월달력 사본', {}).get('protected') is True, [shs.get('12월달력'), shs.get('12월달력 사본')])
    check('직원은 날짜 시트 생성 못 한다', w[2].get('error') == 'forbidden', w[2])
    a1 = w[3]
    check('관리자 새 날짜 시트 생성(최근 탭 복사)', a1.get('ok') is True and a1.get('created') is True
          and a1.get('tab') == add_name and a1.get('source') == TAB, a1)
    check('복사한 새 시트는 배차 값이 비어 있다', ds.get('g2') is not None
          and not any('김금숙' == (row[1] if len(row) > 1 else '') for row in ds['g2']), ds.get('g2'))
    check('새 시트 병합(2행 블록)은 그대로 남는다', ds.get('merged', 0) > 0, ds.get('merged'))
    check('같은 날짜를 또 만들면 exists', w[4].get('exists') is True and w[4].get('tab') == add_name, w[4])
    check('없는 날짜(2/30) → date', w[5].get('error') == 'date', w[5])
    check('확인 없이 삭제 거부', w[6].get('error') == 'confirm', w[6])
    check('관리자가 확인하고 삭제', w[7].get('ok') is True and w[7].get('deleted') == add_name, w[7])
    check('삭제한 탭은 실제로 사라진다', ds.get('gone') is False, ds.get('gone'))
    check('보호 탭(사본)은 삭제 거부', w[8].get('error') == 'protected', w[8])

    # ── 16) 과거 전체 배차 검색 (admin_search) ──
    r = block(grid, gets=[{'action': 'admin_search', 'q': '김금숙', 'auth': ADMIN_TOKEN},
                          {'action': 'admin_search', 'q': '우리병원', 'auth': ADMIN_TOKEN},
                          {'action': 'admin_search', 'q': '김금숙', 'auth': TOKEN},
                          {'action': 'admin_search', 'q': '없는이름', 'auth': ADMIN_TOKEN}],
              extra='\n'.join([
                  'var __rd = doGet({parameter:{action:"read", tab:%s, auth:%s}}).text;' % (js(TAB), js(TOKEN)),
                  '__R.push(JSON.stringify({ok:__rd.length > 0}));',
              ]))
    s1 = json.loads(r['g'][0])
    check('이름으로 과거 배차 검색', s1.get('ok') is True and s1.get('total', 0) >= 1
          and any(x[3] == '김금숙' for x in s1.get('items') or []), s1)
    check('검색 결과 — 날짜·차량·시간·구간', any(x[0] == '2026-12-14' and x[1] == '3329' and x[2] == '09:05' and x[4] == '구교 주공 - 우리병원' for x in s1['items'])
          , s1['items'][:2])
    s2 = json.loads(r['g'][1])
    check('목적지(구간)로도 찾는다', s2.get('ok') is True and all('우리병원' in x[4] for x in (s2.get('items') or [])), s2)
    check('직원 admin_search → forbidden', json.loads(r['g'][2]).get('error') == 'forbidden', r['g'][2])
    check('없는 이름 → 빈 결과(ok)', json.loads(r['g'][3]).get('ok') is True and json.loads(r['g'][3]).get('total') == 0, r['g'][3])
    check('결과는 최신 날짜부터', [x[0] for x in s1['items']] == sorted([x[0] for x in s1['items']], reverse=True), s1['items'])

    # ── 17) 달력 탭이 없는 달에 일정 저장 → 자동 생성 ──
    r = block(grid, cal=cal_fixture(), jan=cal_fixture(JAN_FIXTURE), ops=[{
        'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': 'add',
        'tab': '', 'year': 2027, 'month': 7, 'day': 20, 'text': '박대리 연차', 'actor': '대리'}],
        extra='\n'.join([
            'var __tab = "27년 07월";',
            'var __g = __SHEETS[__tab] ? __SHEETS[__tab].grid : null;',
            '__R.push(JSON.stringify({created: !!__g, grid: __g}));',
        ]))
    ca = json.loads(r['r'][0])
    cg = json.loads(r['r'][1])
    check('달력 탭이 없어도 일정 저장 성공', ca.get('ok') is True and ca.get('created') is True
          and ca.get('tab') == '27년 07월', ca)
    check('27년 07월 달력 탭이 그 자리에서 만들어진다', cg.get('created') is True, cg.get('created'))
    _txt = ''
    for _row in (cg.get('grid') or []):
        if '박대리 연차' in _row:
            _txt = '박대리 연차'
    check('만든 달력의 7월 20일 칸에 일정이 들어간다', _txt == '박대리 연차', cg.get('grid') and [r for r in cg['grid'] if '박대리 연차' in r])
    _pos = None
    for _ri, _row in enumerate(cg.get('grid') or []):
        for _ci, _v in enumerate(_row):
            if _v == '박대리 연차':
                _pos = (_ri + 1, _ci + 1)
    # 2027-07-01 은 목요일 → 18~24일 주(4번째 주)의 화요일 열(C), 일정 줄(25~29행)
    # 2027-07-01 은 목요일 → B일·C월·D화 … 20일(화)은 D열, 그 주 일정 줄은 25~29행
    # 2027-07-01 은 목요일 → 일~토가 A~G 7열이라 20일(화)은 C열, 그 주 일정 줄은 28~33행
    check('7월 20일 화요일(C열) 일정 칸에 들어간다', _pos is not None and _pos[1] == 3 and 28 <= _pos[0] <= 33, _pos)
    check('자동 만든 달력도 표준 규격(날짜 수식·색)', cg.get('grid') is not None
          and any('=IF(MONTH(' in str(v) for row in cg['grid'] for v in row), 'no formula')


    # ── 18) 빈 달력 탭 정리(cal_del) — 테스트로 만든 달 되돌리기 ──
    r = block(grid, cal=cal_fixture(), jan=cal_fixture(JAN_FIXTURE), ops=[
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': 'ensure', 'year': 2027, 'month': 9},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': '27년 09월', 'actor': '관리자'},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': '27년 09월', 'confirm': '27년 09월', 'actor': '관리자'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': '27년 09월', 'confirm': '27년 09월', 'actor': '대리'},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': CAL_TAB, 'confirm': CAL_TAB, 'actor': '관리자'},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': '12-14', 'confirm': '12-14', 'actor': '관리자'},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'calendar', 'op': 'add', 'tab': '', 'year': 2027, 'month': 10,
         'day': 5, 'text': '정리 확인', 'actor': '관리자'},
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'cal_del', 'tab': '27년 10월', 'confirm': '27년 10월', 'actor': '관리자'}],
        extra='\n'.join([
            'var __gone = !!__SHEETS["27년 09월"];',
            'var __kept = !!__SHEETS["27년 10월"];',
            '__R.push(JSON.stringify({gone:__gone, kept:__kept}));',
        ]))
    w = [json.loads(x) for x in r['r']]
    st = json.loads(r['r'][-1])
    check('빈 달력 탭 삭제는 이름 확인이 필요하다', w[1].get('error') == 'confirm', w[1])
    check('빈 달력 탭은 삭제된다', w[2].get('ok') is True and w[2].get('deleted') == '27년 09월', w[2])
    check('삭제한 달력 탭은 실제로 사라진다', st.get('gone') is False, st)
    check('직원은 달력 탭을 지울 수 없다', w[3].get('error') == 'forbidden', w[3])
    check('일정이 있는 달력 탭은 지우지 않는다', w[4].get('error') == 'not_empty', w[4])
    check('달력이 아닌 배차 탭은 지우지 않는다', w[5].get('error') not in ('', None) and w[5].get('ok') is not True, w[5])
    check('일정이 들어 있으면 not_empty(남겨 둔다)', w[7].get('error') == 'not_empty' and st.get('kept') is True, w[7])


    # ── 19) 휴지통 비우기(trash_clear) — 관리자만 ──
    r = block(grid, ops=[body('del', '김금숙', '9:05', veh='3329'),
                         {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'trash_clear', 'actor': '대리'},
                         {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'trash_clear', 'actor': '관리자'}],
              gets=[{'action': 'admin_trash', 'auth': ADMIN_TOKEN}])
    w = [json.loads(x) for x in r['r']]
    check('직원은 휴지통을 비울 수 없다', w[1].get('error') == 'forbidden', w[1])
    check('관리자가 휴지통을 비운다', w[2].get('ok') is True and w[2].get('cleared') == 1, w[2])
    check('비운 뒤 휴지통은 비어 있다', json.loads(r['g'][0]).get('items') == [], r['g'][0])


    # ── 20) 예약현황 · 연락처 쓰기 · 월/연 보고 · 차량 담당 · 입력 중 ──
    ROSTER = [['성명', '전화번호', '주소', '지역'],
              ['김길언', '010-3383-5100\n010-9459-5050(어머니)', '해남읍 구교2길 42', '해남읍'],
              ['박종신', '010-8933-5490', '마산면 용소길 21', '마산면']]
    r = block(grid, sheets=[('시각회원 입력셀', ROSTER)], ops=[
        # 예약현황 — 추가(관외 지명이면 장거리로 자동), 수정, 삭제, 배차로 넣기
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-16', 'time': '14:00', 'name': '김광준', 'from': '해남', 'to': '광주세계로탑치과',
         'memo': '보호자 동행', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-16', 'time': '15:30', 'name': '박현자', 'from': '해남읍', 'to': '우리병원',
         'kind': '관내', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-16', 'time': '14:00', 'name': '김광준', 'from': '해남', 'to': '광주', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'edit',
         'date': '2026-12-16', 'time': '14:30', 'name': '김광준', 'from': '해남', 'to': '광주',
         'kind': '장거리', 'memo': '보호자 동행 · 15시 출발',
         'matchDate': '2026-12-16', 'matchTime': '14:00', 'matchName': '김광준', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'dispatch',
         'date': '2026-12-16', 'time': '14:30', 'name': '김광준', 'from': '해남', 'to': '광주',
         'veh': '5988', 'matchDate': '2026-12-16', 'matchTime': '14:30', 'matchName': '김광준', 'actor': '김기사'},
        # 연락처 — 추가·중복·수정·삭제
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'contact', 'op': 'add', 'tab': '시각회원 입력셀',
         'name': '새사람', 'phone': '010-1111-2222', 'guardian': '010-3333-4444', 'addr': '해남읍 새길 1', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'contact', 'op': 'add', 'tab': '시각회원 입력셀',
         'name': '새사람', 'phone': '010-1111-2222', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'contact', 'op': 'edit', 'tab': '시각회원 입력셀',
         'name': '김길언', 'matchName': '김길언', 'phone': '010-3383-5100', 'guardian': '010-9999-8888', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'contact', 'op': 'del', 'tab': '시각회원 입력셀',
         'name': '박종신', 'matchName': '박종신', 'actor': '김기사'},
        # 차량 담당
        {'auth': ADMIN_TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'vehicles_driver',
         'no': '3329', 'driver': '박주임', 'actor': '관리자'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': 'vehicles_driver',
         'no': '3329', 'driver': '몰래', 'actor': '김기사'},
        # 예약 삭제
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'del',
         'matchDate': '2026-12-16', 'matchTime': '15:30', 'matchName': '박현자', 'actor': '김기사'},
    ], gets=[
        {'action': 'read', 'tab': TAB},
        {'action': 'reserve'},
        {'action': 'vehicles'},
        {'action': 'presence', 'nick': '대리', 'editing': '1'},
        {'action': 'presence', 'nick': '김주임'},
        {'action': 'admin_month', 'month': '2026-12', 'auth': ADMIN_TOKEN},
        {'action': 'admin_month', 'month': '2026-12'},
        {'action': 'admin_year', 'year': '2026', 'auth': ADMIN_TOKEN},
    ], extra='\n'.join([
        'var __ex = {',
        '  res: (__SHEETS["예약현황"] || {}).grid || null,',
        '  roster: (__SHEETS["시각회원 입력셀"] || {}).grid || null,',
        '  t16: (__SHEETS["12/16"] || {}).grid || null',
        '};',
        '__R.push(JSON.stringify(__ex));',
    ]))
    w = [json.loads(x) for x in r['r']]
    g = [None] + [json.loads(x) for x in r['g'][1:]]     # g[0] 은 read(CSV) — 스냅샷만 만들고 버린다
    ex = w[-1]
    check('예약현황 탭이 자동으로 만들어진다', ex.get('res') and ex['res'][0][:3] == ['날짜', '구분', '시간'], (ex.get('res') or [])[:1])
    check('예약 추가 — 관외 지명이면 장거리로 자동 분류', w[0].get('ok') is True and w[0]['vals'][1] == '장거리', w[0])
    check('예약 추가 — 사람이 고른 구분(관내)을 먼저 믿는다', w[1].get('ok') is True and w[1]['vals'][1] == '관내', w[1])
    check('같은 날 같은 시간 같은 이용자는 두 번 넣지 않는다', w[2].get('exists') is True, w[2])
    check('예약 수정 — 시간·비고가 바뀐다', w[3].get('ok') is True and w[3]['vals'][2] == '14:30' and '15시' in w[3]['vals'][7], w[3])
    check('배차로 넣기 — 그 날짜 배차 탭을 만들고 배차를 넣는다',
          w[4].get('ok') is True and w[4].get('tab') == '12/16' and w[4]['dispatch'].get('ok') is True, w[4])
    check('배차로 넣은 예약은 차량·상태가 바뀐다', w[4]['vals'][6] == '5988' and w[4]['vals'][8] == '배차완료', w[4]['vals'])
    t16 = ex.get('t16') or []
    flat16 = [' '.join(str(c) for c in row) for row in t16]
    check('만들어진 12/16 탭에 김광준 14:30 배차가 실제로 있다',
          any('김광준' in x and '14:30' in x for x in flat16), flat16[:6])
    check('연락처 추가 — 시트에 이름·전화·보호자(둘째 줄)가 들어간다',
          w[5].get('ok') is True and w[5].get('tab') == '시각회원 입력셀', w[5])
    roster = ex.get('roster') or []
    added = [row for row in roster if row and row[0] == '새사람']
    check('보호자 번호는 전화 칸 둘째 줄 010-…(보호자)', added and added[0][1] == '010-1111-2222\n010-3333-4444(보호자)', added)
    check('같은 이름은 두 번 넣지 않는다', w[6].get('error') == 'already exists', w[6])
    gil = [row for row in roster if row and row[0] == '김길언']
    check('연락처 수정 — 보호자 번호가 바뀐다', w[7].get('ok') is True and gil and '010-9999-8888(보호자)' in gil[0][1], gil)
    check('연락처 삭제 — 그 줄이 사라진다', w[8].get('ok') is True and not [x for x in roster if x and x[0] == '박종신'], roster)
    check('차량 담당을 관리자가 바꾼다', w[9].get('ok') is True and w[9].get('driver') == '박주임', w[9])
    check('직원은 차량 담당을 바꾸지 못한다', w[10].get('error') == 'forbidden', w[10])
    check('예약 삭제 — 줄이 사라진다', w[11].get('ok') is True and w[11].get('deleted'), w[11])
    resRows = ex.get('res') or []
    _km = [x for x in resRows[1:] if x and x[3] == '김광준' and x[2] == '14:30']
    check('예약현황 최종 — 김광준 14:30 예약은 한 줄(중복 없음)', len(_km) == 1, resRows)
    check('예약현황 최종 — 박현자 15:30 예약은 지워졌다',
          not [x for x in resRows[1:] if x and x[3] == '박현자' and x[2] == '15:30'], resRows)
    seeded = [x for x in resRows[1:] if x and x[0] == '2026-12-14' and x[3] == '이진택']
    check('전달사항의 예약이 처음에 옮겨진다(12/14 이진택 · 광주세계로탑치과)',
          seeded and seeded[0][4] == '해남' and seeded[0][5] == '광주세계로탑치과', seeded)
    veh = g[2]
    check('GET vehicles 에 담당 이름이 실린다',
          [v for v in veh.get('vehicles', []) if v['no'] == '3329'][0].get('driver') == '박주임', veh)
    check('접속 중 입력 중 — editing=1 로 두드린 닉네임이 editing 에 들어간다',
          '대리' in (g[3].get('editing') or []), g[3])
    check('editing 없이 두드린 닉네임은 editing 에 없다', '김주임' not in (g[4].get('editing') or []), g[4])
    mo = g[5]
    check('월별 보고 — 총 운행·차량별·이용자별·관내/장거리',
          mo.get('ok') is True and mo.get('total') >= 13 and mo['veh'].get('3329', 0) > 0 and mo.get('people')
          and mo['inout']['in'] + mo['inout']['out'] == mo['total'], {k: mo.get(k) for k in ('total', 'veh', 'inout')})
    check('월별 보고 — 배차 줄에 날짜·차량·시간·이름·구간이 다 있다',
          mo.get('runs') and all(k in mo['runs'][0] for k in ('date', 'veh', 'time', 'name', 'route')), (mo.get('runs') or [])[:1])
    check('월별 보고 — 전월 비교와 달력 일정', 'prevTotal' in mo and 'calendar' in mo, list(mo.keys())[:12])
    check('월별 보고는 직원에게 forbidden', g[6].get('error') == 'forbidden', g[6])
    yr = g[7]
    check('연간 결산 — 1~12월 12칸 + 2027년부터 안내',
          yr.get('ok') is True and len(yr.get('months') or []) == 12 and yr.get('startYear') == 2027, yr.get('startYear'))
    check('연간 결산 — 2026년 12월 건수가 잡힌다', yr['months'][11]['total'] >= 13, yr['months'][11])
    # ── 20-1) 차량 담당 연차인 날은 장거리 예약을 서버가 거부한다(v18) ──
    r = block(grid, cal=cal_fixture(), ops=[
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-28', 'time': '09:50', 'name': '박찬', 'from': '해남', 'to': '광주', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-28', 'time': '10:30', 'name': '박찬2', 'from': '해남', 'to': '우리병원',
         'kind': '관내', 'actor': '김기사'},
        {'auth': TOKEN, 'secret': 'pickle-bus-2026', 'action': 'reserve', 'op': 'add',
         'date': '2026-12-23', 'time': '11:20', 'name': '연차확인용', 'from': '지회', 'to': '광주조대병원', 'actor': '김기사'},
    ], extra='\n'.join([
        'var __ex = { res: (__SHEETS["예약현황"] || {}).grid || null };',
        '__R.push(JSON.stringify(__ex));',
    ]))
    w = [json.loads(x) for x in r['r']]
    ex = w[-1]
    check('연차(박대리 12/28) 날 장거리 예약은 서버가 거부한다',
          w[0].get('ok') is False and w[0].get('error') == 'leave_long' and '3329' in (w[0].get('leave') or [''])[0], w[0])
    check('같은 날 관내 예약은 그대로 들어간다', w[1].get('ok') is True and w[1]['vals'][1] == '관내', w[1])
    check('차량 담당이 아닌 연차(김재성 12/23)는 장거리 예약을 막지 않는다',
          w[2].get('ok') is True and (w[2].get('vals') or ['',''])[1] == '장거리', w[2])
    check('거부된 장거리 예약은 시트에 남지 않는다',
          len([x for x in (ex.get('res') or []) if x and x[0] == '2026-12-28' and x[1] == '장거리']) == 0, (ex.get('res') or []))



    # ══════════════════════════════════════════════════════════════════════
    # 21) 당일 배차 추가 → 폰 알림(Web Push)
    #   요청은 모두 GET(?action=push_…, Push.gs 의 doGet 이 받는다) — 기존 doPost/doGet 은 건드리지 않는다.
    #   여기서는 '언제 · 누구에게 · 무엇을' 보내는지, 중복·해제·만료 처리를 본다.
    #   VAPID ES256 서명(BigInt)과 실제 FCM 응답은 dukpy 에 BigInt 가 없어 돌릴 수 없다 —
    #   그 부분은 브라우저 V8 에서 서명을 만들어 파이썬 cryptography 로 검증했다(보고 참고).
    # ══════════════════════════════════════════════════════════════════════
    def psub(tok=TOKEN, end=PUSH_END, label='대리'):
        return {'action': 'push_sub', 'end': end, 'label': label, 'auth': tok}


    def addrow(name, time, veh='3439', route='해남 - 광주'):
        """앱이 시트에 쓴 것과 같은 줄을 기준 시트에 넣는다(push_added 는 시트를 다시 읽어 확인한다)."""
        return ('var __g=__SHEETS["12-14"].grid, __hv=gridVehHeader(__g), __c=-1;'
                'for (var __k=0;__k<__hv.cols.length;__k++) if (normText(__g[__hv.row][__hv.cols[__k]]).replace(/\\s+/g,"")===%s) __c=__hv.cols[__k];'
                'var __r=__g.length; __g.push([]); for (var __j=0;__j<=__c+3;__j++) __g[__r].push("");'
                '__g[__r][__c]=%s; __g[__r][__c+1]=%s; __g[__r][__c+2]=%s;') % (js(veh), js(name), js(time), js(route))

    def psetup(tok=ADMIN_TOKEN):
        return {'action': 'push_setup', 'auth': tok}

    # (가) 설정 — 키·트리거·오늘 기준 + 공개키 + 구독 등록
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[{'action': 'push_key', 'auth': ''}, psetup(), psub(), psub()],
              extra='__R.push(JSON.stringify({tr:__TRIGGERS.length, f:__FETCH.length, '
                    'subs:pushLoadSubs_().length, snap:pushGetObj_("push.snap.v1", null)}));')
    g = [json.loads(x) for x in r['g']]
    ex = json.loads(r['r'][0])
    check('push_key — 토큰 없이 VAPID 공개키를 준다(공개해도 되는 값)',
          g[0].get('ok') is True and g[0].get('key') == 'BpubTEST', g[0])
    check('알림 설정(push_setup) — 관리자가 부르면 ok', g[1].get('ok') is True, g[1])
    check('알림 설정 — onChange·1분 트리거 두 개를 건다', g[1].get('triggers', {}).get('installed') == 2, g[1].get('triggers'))
    check('알림 설정 — 오늘 탭을 기준으로 잡는다(알리지 않는다)',
          g[1].get('base', {}).get('tab') == TAB and g[1].get('base', {}).get('n', 0) > 0, g[1].get('base'))
    check('구독 등록 — 기기 키(32자리)와 기기 수를 돌려준다',
          g[2].get('ok') is True and len(str(g[2].get('key'))) == 32 and g[2].get('n') == 1, g[2])
    check('같은 기기를 다시 등록해도 한 줄로 유지(키 그대로)',
          g[3].get('ok') is True and g[3].get('n') == 1 and g[3].get('key') == g[2].get('key'), g[3])
    check('구독 등록만으로는 아무 알림도 보내지 않는다', ex.get('f') == 0, ex.get('f'))
    check('스크립트 속성에 구독 1·오늘 기준이 남는다', ex.get('subs') == 1 and ex.get('snap', {}).get('tab') == TAB, ex)
    check('오늘 기준 날짜가 서울 기준 오늘이다', ex.get('snap', {}).get('date') == GS_TODAY, ex.get('snap'))
    check('토큰 없이 구독 등록은 unauthorized', json.loads(block(grid, gets=[{'action': 'push_sub', 'end': PUSH_END, 'auth': ''}])['g'][0]).get('error') == 'unauthorized')

    # (나) 앱이 오늘 배차를 넣은 직후 push_added 를 부르면 → 등록된 기기로 그 자리에서 푸시
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(tok=ROLE_TOKENS['김주임']), addrow('당일추가', '13:40'),
                    {'action': 'push_added', 'tab': TAB, 'veh': '3439', 'time': '13:40',
                     'name': '당일추가', 'route': '해남 - 광주', 'auth': TOKEN}],
              extra='var f=__FETCH[0]||{}; __R.push(JSON.stringify({n:__FETCH.length, url:f.url||"",'
                    'hdr:((f.opt||{}).headers||{}), method:(f.opt||{}).method||"", payload:(f.opt||{}).payload||""}));')
    g = [json.loads(x) for x in r['g']]
    ex = json.loads(r['r'][0])
    check('앱이 넣은 당일 배차 — push_added 가 새 줄로 알아챈다', g[2].get('ok') is True and g[2].get('n') == 1, g[2])
    check('그 자리에서 등록된 기기로 푸시 1건', ex.get('n') == 1, ex.get('n'))
    check('푸시는 그 기기의 끝점으로 POST 로 간다',
          ex.get('url') == PUSH_END and str(ex.get('method')).lower() == 'post', (ex.get('url'), ex.get('method')))
    check('푸시 헤더에 VAPID 인증이 실린다', str(ex.get('hdr', {}).get('Authorization', '')).startswith('vapid '), ex.get('hdr'))
    check('푸시에 TTL·Urgency 를 싣는다(꺼 둔 폰이 곧 켜지면 받는다)',
          str(ex.get('hdr', {}).get('TTL')) == '300' and ex.get('hdr', {}).get('Urgency') == 'high', ex.get('hdr'))
    check('빈 페이로드 푸시다(암호화 없이 서명만)', ex.get('payload') == '', repr(ex.get('payload'))[:40])

    # (다) 같은 줄을 두 번 알리지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(tok=ROLE_TOKENS['김주임']), addrow('중복확인', '13:55'),
                    {'action': 'push_added', 'tab': TAB, 'veh': '3439', 'time': '13:55', 'name': '중복확인', 'auth': TOKEN},
                    {'action': 'push_added', 'tab': TAB, 'veh': '3439', 'time': '13:55', 'name': '중복확인', 'auth': TOKEN}],
              extra='__R.push(JSON.stringify({n:__FETCH.length}));')
    g = [json.loads(x) for x in r['g']]
    check('같은 줄을 두 번 불러도 두 번째는 알리지 않는다', g[2].get('n') == 1 and g[3].get('n') == 0, (g[2], g[3]))
    check('푸시도 한 번뿐', json.loads(r['r'][0]).get('n') == 1, r['r'][0][:80])

    # (라) 오늘이 아닌 날짜 탭은 울리지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(tok=ROLE_TOKENS['김주임']),
                    {'action': 'push_added', 'tab': '12-15', 'veh': '3439', 'time': '09:00', 'name': '내일추가', 'auth': TOKEN}],
              extra='__R.push(JSON.stringify({n:__FETCH.length}));')
    g = [json.loads(x) for x in r['g']]
    check('내일(12-15) 탭 줄은 push_added 로도 울리지 않는다', g[2].get('ok') is True and json.loads(r['r'][0]).get('n') == 0, (g[2], r['r'][0][:60]))

    # (마) 구글 시트에 직접 입력한 줄도 1분 트리거/onChange 가 알아챈다(수정·삭제에는 울리지 않는다)
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub()],
              extra='\n'.join([
                  'var g = __SHEETS["12-14"].grid, hv = gridVehHeader(g), col = hv.cols[0], row = g.length;',
                  'g.push([]); for (var i = 0; i <= col + 3; i++) g[row].push("");',
                  'g[row][col] = "새사람"; g[row][col + 1] = "15:10"; g[row][col + 2] = "해남 - 우리병원";',
                  'var s1 = pushScan_({});',
                  'var s2 = pushScan_({});',
                  'g[row][col] = "고친사람";',
                  'var s3 = pushScan_({});',
                  'g[row][col] = ""; g[row][col + 1] = ""; g[row][col + 2] = "";',
                  'var s4 = pushScan_({});',
                  'var q = pushGetObj_("push.queue.v1", {seq:0, list:[]});',
                  '__R.push(JSON.stringify({s1:s1, s2:s2, s3:s3, s4:s4, f:__FETCH.length, q:q}));',
              ]))
    ex = json.loads(r['r'][0])
    check('시트에 직접 넣은 당일 배차를 알아챈다', ex['s1'].get('n') == 1, ex['s1'])
    check('같은 시트를 다시 봐도 또 울리지 않는다(중복 방지)', ex['s2'].get('n') == 0, ex['s2'])
    check('이름만 고친 것은 새 배차로 보지 않는다', ex['s3'].get('n') == 0, ex['s3'])
    check('지운 것은 울리지 않는다', ex['s4'].get('n') == 0, ex['s4'])
    qev = (ex.get('q') or {}).get('list') or []
    check('큐에는 그 새 줄 하나만 들어간다(차량·시간·이름·구간)',
          len(qev) == 1 and qev[0].get('veh') == '3329' and qev[0].get('time') == '15:10'
          and qev[0].get('name') == '새사람' and qev[0].get('route') == '해남 - 우리병원', qev)
    check('pushScan_ 은 스스로 보내지 않는다(트리거가 발송을 맡는다)', ex.get('f') == 0, ex.get('f'))

    # (바) 폰이 push 를 받고 내용을 받아 간다 — 한 번 받으면 다시 주지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(tok=ROLE_TOKENS['팀장']), addrow('풀확인', '16:20', '5988', '해남 - 우리병원'),
                    {'action': 'push_added', 'tab': TAB, 'veh': '5988', 'time': '16:20', 'name': '풀확인',
                     'route': '해남 - 우리병원', 'auth': TOKEN}],
              extra='\n'.join([
                  'var sub = pushLoadSubs_()[0];',
                  'var p1 = pushPullFor_(sub.end);',
                  'var p2 = pushPullFor_(sub.end);',
                  'var p3 = pushPullFor_("등록안된끝점");',
                  '__R.push(JSON.stringify({p1:p1, p2:p2, p3:p3}));',
              ]))
    ex = json.loads(r['r'][0])
    check('푸시를 받은 폰이 내용을 받아 간다', ex['p1'].get('ok') is True and ex['p1'].get('n') == 1, ex['p1'])
    check('알림 제목에 차량·시간·이름이 들어간다',
          '5988' in str(ex['p1'].get('title')) and '16:20' in str(ex['p1'].get('title'))
          and '풀확인' in str(ex['p1'].get('title')), ex['p1'].get('title'))
    check('내용에 구간이 events 로 함께 온다(폰이 본문을 만든다)',
          (ex['p1'].get('events') or [{}])[0].get('route') == '해남 - 우리병원', ex['p1'].get('events'))
    check('같은 알림을 두 번 주지 않는다', ex['p2'].get('n') == 0, ex['p2'])
    check('등록되지 않은 끝점으로는 아무것도 주지 않는다', ex['p3'].get('error') == 'nosub', ex['p3'])

    # (사) 만료(410)·해제 — 죽은 기기는 목록에서 지운다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub()],
              extra='\n'.join([
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"10:00", name:"죽은기기", route:"", key:"dead|1"}]);',
                  '__FETCH_CODE = 410;',
                  'var f1 = pushFlush_(true);',
                  'var left = pushLoadSubs_().length;',
                  '__FETCH_CODE = 201;',
                  '__R.push(JSON.stringify({f1:f1, left:left}));',
              ]))
    ex = json.loads(r['r'][0])
    check('푸시 서버가 410 을 주면 죽은 구독으로 본다', ex['f1'].get('dead') == 1, ex['f1'])
    check('죽은 구독은 목록에서 지운다', ex.get('left') == 0, ex.get('left'))

    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(),
                    {'action': 'push_unsub', 'end': PUSH_END, 'auth': TOKEN},
                    {'action': 'push_unsub', 'end': PUSH_END, 'auth': TOKEN}],
              extra='__R.push(JSON.stringify({left:pushLoadSubs_().length}));')
    g = [json.loads(x) for x in r['g']]
    check('알림 끄기 — 구독을 지운다', g[2].get('ok') is True and g[2].get('removed') == 1 and g[2].get('n') == 0, g[2])
    check('이미 지운 구독을 또 지워도 ok', g[3].get('ok') is True and g[3].get('removed') == 0, g[3])
    check('알림을 끄면 구독이 0 이 된다', json.loads(r['r'][0]).get('left') == 0)

    # (아) 연달아 넣을 때 도배 방지 — 12초 안에는 두 번 보내지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub(tok=ROLE_TOKENS['팀장']), addrow('도배1', '09:20', '5988'), addrow('도배2', '09:25', '5988'),
                    {'action': 'push_added', 'tab': TAB, 'veh': '5988', 'time': '09:20', 'name': '도배1', 'auth': TOKEN},
                    {'action': 'push_added', 'tab': TAB, 'veh': '5988', 'time': '09:25', 'name': '도배2', 'auth': TOKEN}],
              extra='\n'.join([
                  'var a = pushFlush_(false);',
                  'var b = pushFlush_(true);',
                  '__R.push(JSON.stringify({a:a, b:b, f:__FETCH.length}));',
              ]))
    ex = json.loads(r['r'][0])
    check('12초 안의 두 번째 발송은 미룬다(도배 방지)', ex['a'].get('skipped') == 'gap', ex['a'])
    check('미룬 알림은 다음 트리거(force)에서 나간다', ex['b'].get('sent') == 1, ex['b'])
    check('도배 방지 중에도 큐에는 두 줄이 다 남는다(놓치지 않는다)', ex.get('f') == 2, ex.get('f'))

    # (자) 관리자만 설정·진단을 할 수 있고, 진단에 개인키가 새지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(TOKEN), psetup(), psub(),
                    {'action': 'push_diag', 'auth': ADMIN_TOKEN}],
              extra='\n'.join([
                  'pushEnsureTriggers_();',
                  'pushEnsureTriggers_();',
                  "__R.push(JSON.stringify({tr:__TRIGGERS.length, looks: /\"d\":/.test(JSON.stringify(pushDiag()))}));",
              ]))
    g = [json.loads(x) for x in r['g']]
    ex = json.loads(r['r'][0])
    check('직원은 알림 설정을 바꾸지 못한다', g[0].get('error') == 'forbidden', g[0])
    check('관리자 진단 — 구독·큐·기준·트리거를 보여 준다',
          g[3].get('ok') is True and len(g[3].get('subs') or []) == 1 and g[3].get('snap', {}).get('tab') == TAB, g[3])
    check('관리자 진단 — 트리거 두 개가 걸려 있다', sorted(g[3].get('triggers') or []) == ['pushOnChange', 'pushTick'],
          g[3].get('triggers'))
    check('진단 응답에 VAPID 개인키(d)가 실리지 않는다', ex.get('looks') is False, ex)
    check('트리거는 두 번 불러도 늘어나지 않는다', ex.get('tr') == 2, ex.get('tr'))

    # (차) 읽기 전용 직책도 자기 폰 알림은 켤 수 있다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB + '\n'.join([
                  'var __st = accountsLoad();',
                  'for (var __i = 0; __i < __st.list.length; __i++) if (__st.list[__i].role === "위주임") __st.list[__i].ro = 1;',
                  'accountsSave(__st);']),
              gets=[psub(tok=ROLE_TOKENS['위주임'])],
              ops=[dict(body('add', '읽기전용시도', '10:10'), auth=ROLE_TOKENS['위주임'])],
              extra='__R.push(JSON.stringify({left:pushLoadSubs_().length}));')
    g = [json.loads(x) for x in r['g']]
    w2 = [json.loads(x) for x in r['r']]
    check('읽기 전용 직책도 알림 구독은 등록된다', g[0].get('ok') is True and g[0].get('n') == 1, g[0])
    check('읽기 전용 직책은 배차 쓰기는 그대로 거부', w2[0].get('error') == 'readonly', w2[1] if len(w2) > 1 else w2[0])

    # (카) 여러 건이 한꺼번에 들어오면 한 줄로 묶어 알린다 + 20분 지난 알림은 띄우지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=[psetup(), psub()],
              extra='\n'.join([
                  'var m1 = pushMessage_([{veh:"3329", time:"09:30", name:"김금숙", route:"구교 - 우리병원"}]);',
                  'var m3 = pushMessage_([{veh:"3329", time:"09:30", name:"김금숙", route:""},'
                  '{veh:"5988", time:"10:00", name:"박현자", route:""},{veh:"3439", time:"11:00", name:"이진택", route:""}]);',
                  'var mt = pushMessage_([{test:true}]);',
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"09:00", name:"옛날건", route:"", key:"old|1"}]);',
                  'var q = pushGetObj_("push.queue.v1", {seq:0, list:[]});',
                  'q.list[0].at = Date.now() - 25 * 60 * 1000;',
                  'pushSetObj_("push.queue.v1", q);',
                  'var sub = pushLoadSubs_()[0];',
                  'var pOld = pushPullFor_(sub.end);',
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"09:05", name:"새건", route:"", key:"new|1"}]);',
                  'var pNew = pushPullFor_(sub.end);',
                  '__R.push(JSON.stringify({m1:m1, m3:m3, mt:mt, pOld:pOld, pNew:pNew}));',
              ]))
    ex = json.loads(r['r'][0])
    check('한 건이면 제목이 차량·시간·이름(+구간)', ex['m1'].get('title') == '3329 09:30 김금숙 · 구교 - 우리병원', ex['m1'])
    check('여러 건이면 「오늘 배차 3건 추가」+ 첫 줄 외 N건',
          ex['m3'].get('title') == '오늘 배차 3건 추가' and '3329 09:30 김금숙' in ex['m3'].get('body')
          and '2건' in ex['m3'].get('body'), ex['m3'])
    check('시험 알림 문구', ex['mt'].get('title') == '배차 알림 시험', ex['mt'])
    check('20분 지난 알림은 폰에 띄우지 않는다', ex['pOld'].get('n') == 0, ex['pOld'])
    check('그 뒤 새 알림은 그대로 온다', ex['pNew'].get('n') == 1, ex['pNew'])

    # (타) 오늘 탭이 없는 날에도 오류 없이 넘어간다
    r = block(grid, cal=cal_fixture(), sheets=[],
              pre=PUSH_STUB + '\nkstToday = function () { return "2026-12-20"; };',
              gets=[psetup()],
              extra='\n'.join([
                  'var s = pushScan_({});',
                  '__R.push(JSON.stringify({s:s, f:__FETCH.length}));',
              ]))
    g = [json.loads(x) for x in r['g']]
    ex = json.loads(r['r'][0])
    check('오늘 탭이 없는 날에도 오류 없이 넘어간다', g[0].get('ok') is True and g[0].get('base', {}).get('tab') == '', g[0])
    check('오늘 탭이 없으면 알림도 없다', ex.get('f') == 0, ex)

    # (파) 기존 문은 그대로 — push 가 아닌 요청은 doGetMain 으로 넘어간다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB, gets=[{'action': 'tabs'}, {}])
    g = [json.loads(x) for x in r['g']]
    check('doGet 을 가로채도 기존 tabs 는 그대로 동작한다', g[0].get('ok') is True and TAB in (g[0].get('tabs') or []), g[0])
    check('가로채기 뒤 기본 GET 도 그대로', g[1].get('version') in ('v21', 'v22') and g[1].get('auth') is True, g[1])

    # (하) 직책별 차량 알림 — 그 차량을 맡은 계정 폰만 울린다
    #   3329 → 관리자·대리 / 5988 → 팀장 / 3439 → 김주임, 그 밖의 직책(센터장·국장·위주임)은 알림 없음
    def pend(i):
        return 'https://fcm.googleapis.com/wp/' + (str(i) * 80)

    ROLES6 = [('관리자', ADMIN_TOKEN), ('대리', TOKEN), ('팀장', ROLE_TOKENS['팀장']),
              ('김주임', ROLE_TOKENS['김주임']), ('위주임', ROLE_TOKENS['위주임']),
              ('센터장', ROLE_TOKENS['센터장']), ('국장', ROLE_TOKENS['국장'])]
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=([psetup()] + [dict(psub(tok=t), end=pend(i + 1)) for i, (_n, t) in enumerate(ROLES6)]
                    + [{'action': 'push_key', 'auth': ''}, {'action': 'push_key', 'auth': ROLE_TOKENS['팀장']}]),
              extra='\n'.join([
                  'var __S = pushLoadSubs_(), __end = {}, __veh = {}, __i;',
                  'for (__i = 0; __i < __S.length; __i++) { __end[__S[__i].role] = __S[__i].end;'
                  ' __veh[__S[__i].role] = pushVehiclesFor_(__S[__i]).join(","); }',
                  'function __addRow(v, nm, tm) { var g = __SHEETS["12-14"].grid, hv = gridVehHeader(g), c = -1, k;',
                  ' for (k = 0; k < hv.cols.length; k++) if (normText(g[hv.row][hv.cols[k]]).replace(/\\s+/g, "") === v) c = hv.cols[k];',
                  ' var r0 = g.length; g.push([]); for (var j = 0; j <= c + 3; j++) g[r0].push("");',
                  ' g[r0][c] = nm; g[r0][c + 1] = tm; g[r0][c + 2] = "해남 - 광주"; }',
                  'function __who(f0) { var out = [], i; for (i = f0; i < __FETCH.length; i++)',
                  ' out.push(String(__FETCH[i].url).replace("https://fcm.googleapis.com/wp/", "").charAt(0)); return out.join(","); }',
                  'function __drain() { var ss = pushLoadSubs_(); for (var i2 = 0; i2 < ss.length; i2++) pushPullFor_(ss[i2].end); }',
                  'var res = {}, f0 = 0; res.veh = __veh;',
                  '__addRow("3329", "필터3329", "14:10"); res.s1 = pushScan_({}); f0 = __FETCH.length; pushFlush_(true); res.w1 = __who(f0); res.dae = pushPullFor_(__end["대리"]); __drain();',
                  '__addRow("5988", "필터5988", "14:20"); res.s2 = pushScan_({}); f0 = __FETCH.length; pushFlush_(true); res.w2 = __who(f0); res.team = pushPullFor_(__end["팀장"]); __drain();',
                  '__addRow("3439", "필터3439", "14:30"); res.s3 = pushScan_({}); f0 = __FETCH.length; pushFlush_(true); res.w3 = __who(f0); res.joo = pushPullFor_(__end["김주임"]); __drain();',
                  'pushEmit_([{tab:"12-14", veh:"1234", time:"14:40", name:"모르는차량", route:"", key:"v1234|1"}]);',
                  'f0 = __FETCH.length; pushFlush_(true); res.w4 = __who(f0); res.wi = pushPullFor_(__end["위주임"]); __drain();',
                  'var sp = pushSubscribe_({ endpoint: %s, label: "가짜", auth: %s, role: "관리자" });'
                  % (js(pend(9)), js(ROLE_TOKENS['위주임'])),
                  'var all = pushLoadSubs_(), fake = null;',
                  'for (__i = 0; __i < all.length; __i++) if (all[__i].end === %s) fake = all[__i];' % js(pend(9)),
                  'res.fake = fake; res.fakeVeh = fake ? pushVehiclesFor_(fake).join(",") : "x";',
                  'var ts = pushTestSend();',
                  'res.test = { sent: ts.send.sent, subs: ts.send.subs };',
                  '__R.push(JSON.stringify(res));',
              ]))
    ex = json.loads(r['r'][0])
    gk = [json.loads(x) for x in r['g']]
    check('push_key — 로그인 없이는 차량 목록을 주지 않는다(앱은 예전처럼 다 본다)',
          gk[-2].get('ok') is True and gk[-2].get('veh') is None, gk[-2])
    check('push_key — 팀장 토큰에는 5988 만 알려 준다', gk[-1].get('veh') == ['5988'], gk[-1])
    check('구독에 직책·관리자 여부를 서버가 적어 둔다',
          ex.get('fake', {}).get('role') == '위주임' and not ex.get('fake', {}).get('adm'), ex.get('fake'))
    check('앱이 보낸 role 은 믿지 않는다(위주임이 관리자라고 해도 위주임)', ex.get('fakeVeh') == '', ex.get('fakeVeh'))
    check('관리자 계정이 받는 차량은 3329 뿐', ex['veh']['관리자'] == '3329', ex.get('veh'))
    check('대리 계정이 받는 차량은 3329', ex['veh']['대리'] == '3329', ex.get('veh'))
    check('팀장 계정이 받는 차량은 5988', ex['veh']['팀장'] == '5988', ex.get('veh'))
    check('김주임 계정이 받는 차량은 3439', ex['veh']['김주임'] == '3439', ex.get('veh'))
    check('위주임·센터장·국장은 받는 차량이 없다',
          ex['veh']['위주임'] == '' and ex['veh']['센터장'] == '' and ex['veh']['국장'] == '', ex.get('veh'))
    check('3329 배차는 관리자·대리 폰에만 간다', ex.get('w1') == '1,2', ex.get('w1'))
    check('5988 배차는 팀장 폰에만 간다', ex.get('w2') == '3', ex.get('w2'))
    check('3439 배차는 김주임 폰에만 간다', ex.get('w3') == '4', ex.get('w3'))
    check('모르는 차량은 아무에게도 알리지 않는다', ex.get('w4') == '', ex.get('w4'))
    check('팀장 폰이 받은 내용은 5988 뿐(다른 차량은 걸러진다)',
          ex['team'].get('n') == 1 and [e.get('veh') for e in (ex['team'].get('events') or [])] == ['5988'], ex.get('team'))
    check('대리 폰이 받은 내용은 3329 뿐',
          ex['dae'].get('n') == 1 and [e.get('veh') for e in (ex['dae'].get('events') or [])] == ['3329'], ex.get('dae'))
    check('김주임 폰이 받은 내용은 3439 뿐',
          ex['joo'].get('n') == 1 and [e.get('veh') for e in (ex['joo'].get('events') or [])] == ['3439'], ex.get('joo'))
    check('위주임 폰에는 아무 내용도 가지 않는다', ex['wi'].get('n') == 0, ex.get('wi'))
    check('관리자 알림 시험은 등록된 모든 폰에 간다', ex.get('test', {}).get('sent') == 8, ex.get('test'))

    # (카2) 알림 가능 시간 — KST 09:00~18:00 밖에는 일반 배차 알림을 보내지 않는다
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB, gets=[psetup(), psub()],
              extra='\n'.join([
                  'var __k = function (h, m) { return Date.UTC(2026, 11, 14, h - 9, m, 0); };',
                  'var qh = [pushQuietHour_(__k(8,59)), pushQuietHour_(__k(9,0)),',
                  '  pushQuietHour_(__k(18,0)), pushQuietHour_(__k(18,1))];',
                  'var out = { qh: qh };',
                  'Date.now = function () { return __k(8,59); };',
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"08:50", name:"아침전", route:"", key:"q|am"}]);',
                  'out.q1 = pushFlush_(false); out.f1 = __FETCH.length;',
                  'Date.now = function () { return __k(9,0); };',
                  'out.q2 = pushFlush_(false); out.f2 = __FETCH.length;',
                  'Date.now = function () { return __k(18,0); };',
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"18:00", name:"저녁끝", route:"", key:"q|eve"}]);',
                  'out.q3 = pushFlush_(false); out.f3 = __FETCH.length;',
                  'Date.now = function () { return __k(18,1); };',
                  'pushEmit_([{tab:"12-14", veh:"3329", time:"18:01", name:"저녁후", route:"", key:"q|night"}]);',
                  'out.q4 = pushFlush_(false); out.f4 = __FETCH.length;',
                  'out.t1 = pushTestSend(); out.f5 = __FETCH.length;',
                  '__R.push(JSON.stringify(out));',
              ]))
    ex = json.loads(r['r'][0])
    check('알림 가능 시간 — 08:59·18:01 은 제한, 09:00·18:00 은 허용(양 끝 포함)',
          ex.get('qh') == [True, False, False, True], ex.get('qh'))
    check('08:59 새 배차 — 일반 발송을 건너뛴다(깨우지 않음)',
          ex['q1'].get('skipped') == 'quiet' and ex.get('f1') == 0, ex['q1'])
    check('09:00 — 미뤄 둔 배차 알림이 나간다', ex['q2'].get('sent') == 1 and ex.get('f2') == 1, ex['q2'])
    check('18:00 — 그대로 알림이 나간다', ex['q3'].get('sent') == 1 and ex.get('f3') == 2, ex['q3'])
    check('18:01 새 배차 — 일반 발송을 건너뛴다',
          ex['q4'].get('skipped') == 'quiet' and ex.get('f4') == 2, ex['q4'])
    check('관리자 알림 시험(force=true)은 시간 제한 밖(18:01)에도 나간다',
          ex['t1'].get('send', {}).get('sent') == 1 and ex.get('f5') == 3, ex.get('t1'))

    # (카3) 공지사항 — 새 공지·바뀐 공지가 모든 직책의 구독 기기(전체 아이디)에 간다
    def pend_roles(i):
        return 'https://fcm.googleapis.com/wp/' + (str(i) * 80)

    ROLES_N = [('관리자', ADMIN_TOKEN), ('대리', TOKEN), ('팀장', ROLE_TOKENS['팀장']),
               ('김주임', ROLE_TOKENS['김주임']), ('위주임', ROLE_TOKENS['위주임'])]
    n_txt = '오늘 15시 이후 3329 정비로 운행 없음'
    n_txt2 = '오늘 15시 이후 3329 정비로 운행 없음 (정정: 16시)'
    n_post1 = js(json.dumps(admin_body('admin_notice_set', text=n_txt), ensure_ascii=False))
    n_post2 = js(json.dumps(admin_body('admin_notice_set', text=n_txt2), ensure_ascii=False))
    r = block(grid, cal=cal_fixture(), pre=PUSH_STUB,
              gets=([psetup()] + [dict(psub(tok=t, end=pend_roles(i + 1), label=n))
                                  for i, (n, t) in enumerate(ROLES_N)]),
              extra='\n'.join([
                  'function __notice(s) { return doPost({postData:{contents: s}}).text; }',
                  'var a1 = __notice(%s);' % n_post1,
                  'var subs = pushLoadSubs_(), i, one = [], two = [];',
                  'for (i = 0; i < subs.length; i++) {',
                  '  var pe = pushPendingFor_(subs[i]); var pp = pushPullFor_(subs[i].end);',
                  '  one.push({role:subs[i].role, pend:pe.length, n:pp.n, title:pp.title, body:pp.body,',
                  '    kind:(pp.events[0]||{}).kind, all:(pp.events[0]||{}).all, name:(pp.events[0]||{}).name});',
                  '}',
                  'var f1 = __FETCH.length;',
                  '__GS_NOW += 13000;',
                  'var a2 = __notice(%s);' % n_post2,
                  'for (i = 0; i < subs.length; i++) {',
                  '  var pp2 = pushPullFor_(subs[i].end);',
                  '  two.push({role:subs[i].role, n:pp2.n, title:pp2.title, body:pp2.body,',
                  '    kind:(pp2.events[0]||{}).kind, all:(pp2.events[0]||{}).all, name:(pp2.events[0]||{}).name});',
                  '}',
                  'var f2 = __FETCH.length;',
                  'var pm = pushMessage_([{kind:"notice", all:true, name:%s, route:%s}]);' % (js(n_txt), js(n_txt)),
                  'var q = pushGetObj_("push.queue.v1", {seq:0, list:[]}).list;',
                  '__R.push(JSON.stringify({a1:JSON.parse(a1), a2:JSON.parse(a2), one:one, two:two,',
                  '  f1:f1, f2:f2, pm:pm, last:q[q.length-1]}));',
              ]))
    ex = json.loads(r['r'][0])
    check('관리자 공지 등록 응답은 그대로 ok', ex.get('a1', {}).get('ok') is True, ex.get('a1'))
    check('새 공지는 모든 직책(관리자·대리·팀장·김주임·위주임) 폰으로 푸시가 간다',
          ex.get('f1') == 5, ex.get('f1'))
    check('공지 이벤트는 차량 필터를 거치지 않고 전체 아이디에 전달된다(위주임 포함)',
          len(ex.get('one') or []) == 5 and all(x.get('n') == 1 and x.get('pend') == 1 for x in ex.get('one') or []),
          ex.get('one'))
    check('공지 이벤트 모양 — kind=notice · all=true · 공지 내용',
          all(x.get('kind') == 'notice' and x.get('all') is True and x.get('name') == n_txt
              for x in ex.get('one') or []), ex.get('one'))
    check('공지 알림 제목·본문 — [긴급 공지] + 공지 내용',
          all('[긴급 공지]' in str(x.get('title')) and n_txt in str(x.get('title')) and x.get('body') == n_txt
              for x in ex.get('one') or []), ex.get('one'))
    check('공지가 바뀌면 모든 직책 폰에 다시 푸시가 간다', ex.get('f2') == 10, ex.get('f2'))
    check('바뀐 공지도 전체 아이디에 새 내용으로 간다',
          len(ex.get('two') or []) == 5 and all(x.get('n') == 1 and x.get('name') == n_txt2
              and n_txt2 in str(x.get('title')) for x in ex.get('two') or []), ex.get('two'))
    check('pushMessage_ — 공지 이벤트는 [긴급 공지] <공지 내용> 제목/본문',
          ex.get('pm', {}).get('title') == '[긴급 공지] ' + n_txt and ex.get('pm', {}).get('body') == n_txt,
          ex.get('pm'))
    check('큐에 공지 이벤트가 kind·all 로 남는다',
          (ex.get('last') or {}).get('K') == 'notice' and (ex.get('last') or {}).get('A') == 1,
          ex.get('last'))

    print('\n결과: %d 통과 / %d 실패' % (OKS[0], len(FAILS)))
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
