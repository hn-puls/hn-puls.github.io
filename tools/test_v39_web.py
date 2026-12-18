#!/usr/bin/env python3
"""웹앱 v39 시험 — 달력 공휴일 중복 제거 · 연결 끊김 배너 · 절전 판정 · 폰별 알림 현황 · read_many

    python3 tools/test_v39_web.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                   # noqa: E402

check = W.check


def main():
    w = W.Web('index.html')
    w.login('관리자')

    # ── 1. 달력 공휴일 두 번 겹침 제거 ────────────────────────────────────
    r = w.val("""(function(){
      var map = {
        '12월달력': {kind:'calendar', data:{year:2026, month:12, days:{'25':['크리스마스'], '18':['연차']}, boards:[]}},
        '27년 01월': {kind:'calendar', data:{year:2027, month:1, days:{'1':['신정']}, boards:[]}},
        '공휴일': {kind:'holiday', data:{'2026-12-25':'크리스마스','2027-01-01':'신정'}}
      };
      var m = buildModel(map, ['12월달력','27년 01월','공휴일'], '2026-12-18');
      return {d25: m.cals[0].days['25'], d18: m.cals[0].days['18'], d1: m.cals[1].days['1'], hol: m.holidays['2026-12-25']};
    })()""")
    check('공휴일 이름(크리스마스)이 달력 일정 목록에서 한 번만(중복 제거)', r['d25'] == [], r['d25'])
    check('공휴일 아닌 날 일정(연차)은 그대로', r['d18'] == ['연차'], r['d18'])
    check('1월 신정도 중복 제거', r['d1'] == [], r['d1'])
    check('공휴일 탭 이름 자체는 유지(M.holidays)', r['hol'] == '크리스마스', r['hol'])

    # 시트 날짜 칸에 적힌 '25 크리스마스' 를 parseCalendar → buildModel 흐름으로도 확인
    r2 = w.val("""(function(){
      var grid = [], gi, gw, gc, grow, gd;
      for (gi = 0; gi < 33; gi++) grid.push(['']);
      grid[1] = ['2026년 12월 일정 및 예약 현황표'];
      grid[4] = ['','일','월','화','수','목','금','토'];
      for (gw = 0; gw < 4; gw++) {
        grow = [''];
        for (gc = 0; gc < 7; gc++) { gd = 1 + gw * 7 + gc; grow.push(gd === 25 ? '25 크리스마스' : gd); }
        grid[5 + gw * 7] = grow;
      }
      var pc = parseCalendar(grid);
      var parsedCopy = (pc.days['25'] || []).slice();
      var m = buildModel({'12월달력':{kind:'calendar', data:pc}, '공휴일':{kind:'holiday', data:{'2026-12-25':'크리스마스'}}},
                         ['12월달력','공휴일'], '2026-12-18');
      var labels = m.cals[0].days['25'] || [];
      return {parsed: parsedCopy, after: labels, cell: calCellLabels(labels, m.holidays['2026-12-25'])};
    })()""")
    check('시트 셀의 공휴일 라벨을 parseCalendar 가 읽음', r2['parsed'] == ['크리스마스'], r2['parsed'])
    check('buildModel 뒤 그 라벨은 빠짐(중복 제거)', r2['after'] == [], r2['after'])
    check('달력 칸에는 공휴일 이름이 한 번만 표시', r2['cell'].count('크리스마스') == 1, r2['cell'])

    # 대체공휴일(설날) 처럼 괄호 이름도 같은 이름으로 본다
    r3 = w.val("""(function(){
      var m = buildModel({'2월달력':{kind:'calendar', data:{year:2026, month:2, days:{'17':['대체공휴일(설날)']}, boards:[]}},
                          '공휴일':{kind:'holiday', data:{'2026-02-17':'대체공휴일(설날)'}}}, ['2월달력','공휴일'], '2026-12-18');
      return m.cals[0].days['17'];
    })()""")
    check('대체공휴일(설날) 이름도 중복 제거', r3 == [], r3)

    # ── 2. 연결 끊김 경고 배너·마지막 수신 시각 ──────────────────────────
    w.set("""NET.lastOk = Date.parse('2026-12-18T09:17:00+09:00'); NET.ok = true; NET.fails = 0; NET.lastCnt = 0; NET.since = 0; renderNetBar();""")
    check('정상일 때 연결 배너 숨김', w.val("__ELS['netbar'].hidden") is True)
    w.set("netBad_('test'); NET.lastCnt = 0; netBad_('test');")
    check('연속 실패 → 연결 끊김 배너 표시', w.val("__ELS['netbar'].hidden") is False)
    txt = w.val("__ELS['netbar_t'].textContent")
    check('배너에 마지막 수신 시각 표시', '마지막 수신' in txt and '12-18 09:17' in txt, txt)
    check('NET.ok 가 false', w.val("NET.ok") is False)
    w.set("netGood_();")
    check('복구하면 배너 자동 해제', w.val("__ELS['netbar'].hidden") is True)
    check('복구하면 NET.ok true·마지막 수신 시각 갱신', w.val("NET.ok") is True and w.val("NET.lastOk > 0"))

    # ── 3. 절전 판정(주말·공휴일·평일 09:00~18:00 밖) — 포그라운드는 항상 깸 ──
    sl = w.val("""(function(){ return {
      f0859: sleepNow_(new Date(2026,11,18,8,59)),
      f0900: sleepNow_(new Date(2026,11,18,9,0)),
      f1759: sleepNow_(new Date(2026,11,18,17,59)),
      f1800: sleepNow_(new Date(2026,11,18,18,0)),
      f1801: sleepNow_(new Date(2026,11,18,18,1)),
      sat:   sleepNow_(new Date(2026,11,19,10,0)),
      sun:   sleepNow_(new Date(2026,11,20,10,0)),
      xmas:  sleepNow_(new Date(2026,11,25,10,0)),
      newy:  sleepNow_(new Date(2027,0,1,10,0)),
      nextMon: sleepNow_(new Date(2026,11,28,10,0))
    }; })()""")
    check('평일 08:59 절전', sl['f0859'] is True, sl)
    check('평일 09:00 깸', sl['f0900'] is False, sl)
    check('평일 17:59 깸', sl['f1759'] is False, sl)
    check('평일 18:00 깸(양 끝 포함)', sl['f1800'] is False, sl)
    check('평일 18:01 절전', sl['f1801'] is True, sl)
    check('토요일 10:00 절전', sl['sat'] is True, sl)
    check('일요일 10:00 절전', sl['sun'] is True, sl)
    check('크리스마스(공휴일) 10:00 절전', sl['xmas'] is True, sl)
    check('신정(2027-01-01) 10:00 절전', sl['newy'] is True, sl)
    check('연휴 다음 평일(12/28) 10:00 깸', sl['nextMon'] is False, sl)
    w.set("document.visibilityState = 'hidden';")
    check('화면이 가려지면(백그라운드) isForeground_ false', w.val("isForeground_()") is False)
    w.set("document.visibilityState = 'visible';")
    check('화면이 보이면(포그라운드) isForeground_ true', w.val("isForeground_()") is True)
    w.set("document.visibilityState = undefined;")

    # ── 4. 관리자 폰별 알림 현황 화면 ───────────────────────────────────
    w.set("""DEV.ok = true; DEV.at = 1; DEV.list = [
      {id:'d1', kind:'apk', label:'앱 대리', role:'대리', adm:false, vehicles:['3329'], appv:'2.1.13',
       lastMs: Date.parse('2026-12-18T11:30:00+09:00'), at: Date.parse('2026-12-18T11:30:00+09:00'), online:true},
      {id:'d2', kind:'webpush', label:'팀장 폰', role:'팀장', adm:false, vehicles:['5988'], appv:'',
       at:'2026-12-18 10:00:00', lastMs:0, online:false, end:'abcd1234'}
    ];""")
    html = w.html("devicesAdmHtml()")
    for tok in ('앱(APK)', '웹 푸시', '3329', '5988', '온라인', '앱 v2.1.13', '마지막 접속', '마지막 등록/확인'):
        check('폰별 알림 현황 화면에 ' + tok, tok in html, html[:200])
    sec = w.val("admSecList().map(function(x){return x.v;})")
    check('관리자 메뉴에 devices(폰별 알림 현황) 카드', 'devices' in sec, sec)
    src_line = open(os.path.join(os.path.dirname(HERE), 'index.html'), encoding='utf-8').read()
    check('관리자 메뉴를 열 때 loadDevices 호출', "ADM.seg === 'devices') loadDevices(false)" in src_line)
    check('관리자 새로고침에서도 기기 현황 새로고침', "if (ADM.seg === 'devices') loadDevices(true)" in src_line)

    # ── 5. 복사용의 사본 초기 읽기 제외 + read_many 묶음 읽기 ─────────────
    w.set("SCRIPT_URL = DEFAULT_SCRIPT_URL;")
    w.set(r"""
var __REQS = [];
function __fakeResp(url) {
  var m = /[?&]action=([^&]+)/.exec(url), act = m ? m[1] : '';
  if (act === 'tabs') return JSON.stringify({ok:true, tabs:['12/18','12월달력','복사용의 사본','공휴일'], vret:{}});
  if (act === 'ride_stats') return JSON.stringify({ok:true, people:{}, total:0});
  if (act === 'notice') return JSON.stringify({ok:true, notice:{text:'',updatedAt:''}});
  if (act === 'read_many') return JSON.stringify({ok:true, tabs:{
    '12/18':'12월 18일 (금),,,,,,,,\n3329,시간,출발,도착,5988,시간,출발,도착\n김금숙,09:10,북일,터미널,박일수,10:00,화산,우리병원',
    '12월달력':'12월달력,,,,,,,\n,일,월,화,수,목,금,토\n,20,21,22,23,24,25 크리스마스,27,,,,,,,,,,,,,,',
    '공휴일':'날짜,명칭\n2026-12-25,크리스마스'
  }});
  return '{}';
}
function FakeXHR(){ this.readyState=0; this.status=0; this.responseText=''; }
FakeXHR.prototype.open = function(m,u){ this.method=m; this.url=u; };
FakeXHR.prototype.setRequestHeader = function(){};
FakeXHR.prototype.send = function(){
  __REQS.push(this.url);
  var body = __fakeResp(this.url);
  this.status = 200; this.responseText = body; this.readyState = 4;
  if (this.onreadystatechange) this.onreadystatechange();
};
XMLHttpRequest = FakeXHR;
""")
    w.set("__REQS = []; M.loaded = false; loadAll(true);")
    reqs = w.val("__REQS")
    rm = [u for u in reqs if 'action=read_many' in u]
    per = [u for u in reqs if 'action=read' in u and 'read_many' not in u]
    check('시작할 때 read_many 한 번으로 묶어 읽는다', len(rm) == 1, rm)
    check('탭마다 따로(action=read) 읽지 않는다', len(per) == 0, per)
    check('read_many 요청에서 복사용의 사본 제외', len(rm) == 1 and '%EB%B3%B5%EC%82%AC%EC%9A%A9%EC%9D%98%20%EC%82%AC%EB%B3%B8' not in rm[0], rm[0] if rm else '')
    check('lazyTab_ 이 복사용의 사본만 참', w.val("lazyTab_('복사용의 사본')") is True and w.val("lazyTab_('12/18')") is False)
    check('LD.map 에 복사용의 사본이 없다', w.val("!!LD.map['복사용의 사본']") is False)
    check('LD.map 에 12/18·12월달력·공휴일이 들어왔다',
          all(w.val("!!LD.map[%s]" % json.dumps(k)) for k in ('12/18', '12월달력', '공휴일')))
    check('12/18 탭이 배차 2건(3329·5988)으로 파싱됨', w.val("(M.byId['2026-12-18'] && M.byId['2026-12-18'].total) || 0") == 2,
          w.val("Object.keys(M.byId)"))
    check('공휴일 맵에 크리스마스', w.val("M.holidays['2026-12-25']") == '크리스마스')
    check('read_many 실패해도 per-tab 경로가 남아 있다', "if (!tabMap) { loadTabsIndividual_(need, finishLoad); return; }" in src_line)
    # read_many 가 실패하면 예전처럼 탭마다 읽는지(폴백)
    w.set("""__REQS = [];
XMLHttpRequest = function(){ this.readyState=0; this.status=0; this.responseText=''; };
XMLHttpRequest.prototype.open = function(m,u){ this.url=u; };
XMLHttpRequest.prototype.setRequestHeader = function(){};
XMLHttpRequest.prototype.send = function(){
  __REQS.push(this.url);
  var body = '';
  if (/[?&]action=tabs/.test(this.url)) body = JSON.stringify({ok:true, tabs:['12/18','12월달력'], vret:{}});
  else if (/[?&]action=read_many/.test(this.url)) body = '';
  else if (/[?&]action=read&/.test(this.url)) body = '12월 18일 (금),,,,,,,,\\n3329,시간,출발,도착\\n김금숙,09:10,북일,터미널';
  else if (/[?&]action=ride_stats/.test(this.url)) body = JSON.stringify({ok:true, people:{}, total:0});
  else body = '{}';
  this.status = 200; this.responseText = body; this.readyState = 4;
  if (this.onreadystatechange) this.onreadystatechange();
};
LD.map = {}; loadAll(true);""")
    reqs2 = w.val("__REQS")
    per2 = [u for u in reqs2 if 'action=read&' in u or 'action=read&' in u.replace('_many', '')]
    check('read_many 실패 시 탭마다 읽기로 폴백', len([u for u in reqs2 if 'action=read&' in u]) >= 2 and len([u for u in reqs2 if 'action=read_many' in u]) == 1,
          [u[:90] for u in reqs2])

    # ── 6. 메뉴(설정) 맨 아래 버전 정보 — 웹 v · 설치된 앱(APK) v ────────
    i_set = src_line.find('id="setSheet"')
    sheet = src_line[i_set:src_line.find('</section>', i_set)]
    check('설정(메뉴) 맨 아래에 버전 정보 칸이 있다',
          'id="set_verrow"' in sheet and 'id="set_ver"' in sheet and 'id="set_ver_app"' in sheet)
    check('버전 정보는 회사 안내 뒤·닫기 버튼 앞(맨 아래)',
          sheet.find('id="set_verrow"') > sheet.find('해남군시각장애인플러스지원센터') and
          sheet.find('id="set_verrow"') < sheet.find('data-act="close"'))
    check('설정을 열 때 버전 정보를 다시 그린다',
          'hnVerPaint_();' in src_line[src_line.find("else if (act === 'settings')"):src_line.find("else if (act === 'addrun')")])

    # 일반 웹 브라우저 — HnNative 없음: 웹 버전만, 오류 없이
    w.set("window.HnNative = undefined; hnVerPaint_();")
    vweb = w.val("byId('set_ver').textContent")
    check('웹 브라우저 — 웹 버전 표시(웹 v104 · 빌드)',
          vweb.startswith('웹 v104') and '빌드' in vweb and '준비됨' not in vweb, vweb)
    check('웹 브라우저 — APK 버전 줄은 숨김',
          w.val("byId('set_ver_app').hidden") is True and w.val("byId('set_ver_app').textContent") == '',
          w.val("byId('set_ver_app').textContent"))
    check('웹 버전은 HN_SW·HN_BUILD 와 같다',
          w.val("HN_SW") == 'hn-puls-shell-v104' and w.val("HN_BUILD") in vweb, vweb)

    # 안드로이드 앱(WebView) — HnNative.appVersion() 이 있으면 앱 버전도 함께
    w.set("window.HnNative = { isNativeApp: function(){ return true; }, appVersion: function(){ return '2.1.14'; } }; hnVerPaint_();")
    check('앱(WebView) — 설치된 APK 버전 표시(앱 v2.1.14)',
          w.val("byId('set_ver_app').textContent") == '앱 v2.1.14' and w.val("byId('set_ver_app').hidden") is False,
          w.val("byId('set_ver_app').textContent"))
    check('앱(WebView) — 웹 버전도 함께 표시',
          w.val("byId('set_ver').textContent").startswith('웹 v104') and '빌드' in w.val("byId('set_ver').textContent"),
          w.val("byId('set_ver').textContent"))
    w.set("window.HnNative = { isNativeApp: function(){ return true; }, appVersion: function(){ return ' v2.1.13 '; } }; hnVerPaint_();")
    check('앱 버전이 이미 v 로 시작하거나 공백이 있어도 깔끔하게(앱 v2.1.13)',
          w.val("byId('set_ver_app').textContent") == '앱 v2.1.13', w.val("byId('set_ver_app').textContent"))
    w.set("window.HnNative = { isNativeApp: function(){ return true; }, appVersion: function(){ return ''; } }; hnVerPaint_();")
    check('앱 버전이 비어 있으면 APK 줄을 숨긴다', w.val("byId('set_ver_app').hidden") is True)
    w.set("window.HnNative = { isNativeApp: function(){ return true; }, appVersion: function(){ throw new Error('x'); } }; hnVerPaint_();")
    check('브리지가 오류를 내도 웹 버전은 그대로 보인다',
          w.val("byId('set_ver_app').hidden") is True and w.val("byId('set_ver').textContent").startswith('웹 v104'))
    # 새 화면 준비 문구는 그대로
    w.set("window.HnNative = undefined; hnPendingBuild_ = '2026-12-19 09:00'; hnVerPaint_();")
    check('새 화면이 준비되면 웹 버전 줄에 이어서 안내',
          '→ 2026-12-19 09:00 준비됨' in w.val("byId('set_ver').textContent"), w.val("byId('set_ver').textContent"))
    w.set("hnPendingBuild_ = ''; hnVerPaint_();")

    # 스크립트·빌드 파일 버전과 화면 상수 일치
    swjs = open(os.path.join(os.path.dirname(HERE), 'sw.js'), encoding='utf-8').read()
    bjson = json.load(open(os.path.join(os.path.dirname(HERE), 'build.json'), encoding='utf-8'))
    check('sw.js 캐시 이름 = HN_SW', "'hn-puls-shell-v104'" in swjs and bjson.get('sw') == 'hn-puls-shell-v104', bjson)
    check('build.json 빌드 = HN_BUILD', bjson.get('build') == w.val("HN_BUILD"), bjson)

    # ── 7. 관리자 모드에서는 첫 화면 「배차 알림 켜기」 단추를 그리지 않는다 (2026-12-18 지시) ──
    check('첫 화면 「배차 알림 켜기」 단추(#noti_bar) 마크업은 직원 화면용으로 그대로 있다',
          'id="noti_bar"' in src_line and 'id="noti_bar_btn"' in src_line and 'data-act="notihome"' in src_line)
    hs = src_line[src_line.find('function notiHomeShow'):src_line.find('function notiHomeBusy')]
    sy = src_line[src_line.find('function notiHomeSync'):src_line.find('function notiHomeTap')]
    check('notiHomeShow 가 관리자 모드에서는 단추를 그리지 않는다', 'isAdmin()' in hs, hs[:200])
    check('notiHomeSync 가 관리자 모드에서는 바로 숨김 상태로 끝난다', 'if (isAdmin()) return;' in sy, sy[:300])

    # 네이티브 앱(APK) 경로 — 관리자는 권한 상태와 무관하게 숨김, 직원은 기존대로 표시
    wa = W.Web('index.html')
    wa.set("window.HnNative = { isNativeApp: function(){ return true; }, notifStatus: function(){ return 'default'; } }; STARTED = true;")
    wa.login('관리자')
    wa.set("notiHomeSync();")
    check('관리자(앱) — 알림 미허용이어도 배차 알림 켜기 단추 숨김', wa.val("__ELS['noti_bar'].hidden") is True,
          wa.val("__ELS['noti_bar'].hidden"))
    wa.set("notiHomeShow(true);")
    check('관리자(앱) — 직접 켜더라도 배차 알림 켜기 단추는 숨김', wa.val("__ELS['noti_bar'].hidden") is True)
    wa.set("window.HnNative.notifStatus = function(){ return 'granted'; }; notiHomeSync();")
    check('관리자(앱) — 알림 허용 상태여도 단추 숨김', wa.val("__ELS['noti_bar'].hidden") is True)
    for role in ('대리', '김주임', '위주임', '팀장'):
        wa.login(role)
        wa.set("window.HnNative.notifStatus = function(){ return 'default'; }; notiHomeSync();")
        check(role + '(앱) — 배차 알림 켜기 단추 그대로 표시', wa.val("__ELS['noti_bar'].hidden") is False)
    wa.set("window.HnNative.notifStatus = function(){ return 'granted'; }; notiHomeSync();")
    check('대리(앱) — 앱 알림이 이미 허용이면 단추 숨김(기존과 동일)', wa.val("__ELS['noti_bar'].hidden") is True)
    wa.set("notiHomeShow(false);")
    check('대리(앱) — notiHomeShow(false) 는 숨김', wa.val("__ELS['noti_bar'].hidden") is True)

    # 웹 브라우저 경로 — 알림 미구독 상태에서 관리자는 숨김, 직원은 표시
    wb = W.Web('index.html')
    wb.set("""Notification = { permission: 'granted' };
navigator.serviceWorker = { getRegistration: function(){ return Promise.resolve({ pushManager: { getSubscription: function(){ return Promise.resolve(null); } } }); } };
window.PushManager = function(){};
__LS['ds.push.cap.v1'] = '1';
STARTED = true;""")
    wb.login('관리자')
    wb.set("notiHomeSync();")
    check('관리자(웹) — 알림 미구독 상태여도 배차 알림 켜기 단추 숨김', wb.val("__ELS['noti_bar'].hidden") is True,
          wb.val("__ELS['noti_bar'].hidden"))
    wb.login('대리')
    wb.set("notiHomeShow(false); notiHomeSync();")
    check('대리(웹) — 알림 미구독이면 배차 알림 켜기 단추 표시', wb.val("__ELS['noti_bar'].hidden") is False,
          wb.val("__ELS['noti_bar'].hidden"))
    wb.set("""navigator.serviceWorker = { getRegistration: function(){ return Promise.resolve({ pushManager: { getSubscription: function(){ return Promise.resolve({ endpoint: 'https://push.example/abc' }); } } }); } };
notiHomeSync();""")
    check('대리(웹) — 이미 구독 중이면 단추 숨김(기존과 동일)', wb.val("__ELS['noti_bar'].hidden") is True)

    # 관리자 탭 폰별 알림 연결 현황(관리자 · 알림 꺼짐)은 그대로 유지
    wb.login('관리자')
    wb.set("""DEV.ok = true; DEV.at = 1;
DEV.list = [{id:'ad1', kind:'apk', label:'앱 관리자', role:'관리자', adm:true, vehicles:[], appv:'2.1.13', noti:0,
  lastMs: Date.parse('2026-12-18T16:05:00+09:00'), at: Date.parse('2026-12-18T16:05:00+09:00'), online:false}];
DEV.accounts = [{role:'관리자', isAdmin:true, pwState:'changed', pwChangedAt: Date.parse('2026-12-18T16:05:00+09:00')}];""")
    dh = wb.html("devicesAdmHtml()")
    check('관리자 탭 폰별 현황 — 관리자 기기 「알림 꺼짐」 표시는 그대로',
          '앱 관리자' in dh and '알림 꺼짐' in dh and '관리자 (관리자)' in dh, dh[:240])

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
