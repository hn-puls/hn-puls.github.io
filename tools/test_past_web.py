#!/usr/bin/env python3
"""앱(index.html) — 「지난 날짜 스케줄표 보기」 화면·검색·고정 운행 1줄 표시 검증 (dukpy 로 실제 스크립트 실행)

  ① 관리자 화면에만 「지난 날짜 스케줄표 보기」가 있고, 일반 직책에는 아무것도 그려지지 않는다.
  ② 날짜 목록(숨김·스냅샷 배지)과 날짜 직접 이동, 이용자·목적지·차량번호 검색 결과가 그 날짜로 이어진다.
  ③ pastDayFromCsv / pastDayFromRows — 서버 CSV(또는 스냅샷 rows)를 배차표 모델로 읽는다.
  ④ pastDayHtml — 배차 탭과 같은 줄 모양(.list/.r)으로 읽기 전용 표를 그린다(메모·취소·차량 칩).
  ⑤ fixedTodayList / fixedListHtml — 왕복 2시각 고정 운행을 시트처럼 1줄로, 배차됨 판정은 두 건 그대로.

    python3 tools/test_past_web.py
"""
import csv
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import webtest as W                                    # noqa: E402


def grid_csv(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\n').writerows(rows)
    return buf.getvalue()


def blank(n=18):
    return [''] * n


# 12-15 탭 모양 — 차량 머리 1·5·9열, 차량마다 (이름, 시각, 목적지, 메모)
r0 = blank()
r0[0] = '12월 15일 (화)'
r1 = blank()
r1[1], r1[5], r1[9] = '3329', '3439', '5988'
r2 = blank()
r2[1], r2[2], r2[3], r2[4] = '이성근', '8:30', '해남 - 화산', '보호자 동행'
r2[5], r2[6], r2[7] = '전예은', '13:00', '해남 - 우리병원'
r3 = blank()
r3[1], r3[2], r3[3] = '김금숙', '15:40', '우리병원 - 해남'
r3[9], r3[10], r3[11] = '박일수', '10:00', '화산 월호 - 우리병원'
r3[12] = '휠체어'
r4 = blank()
r4[14] = '(월,금) 박일수 10시,15:40 화산 월호-우리병원'
r5 = blank()
r5[14] = '12/18(금) 전예은,김성님 14:00 은광학교 - 해남우리병원'
CSV_1215 = grid_csv([r0, r1, r2, r3, r4, r5])


def main():
    w = W.Web('index.html')

    # ── ① 메뉴·권한 ────────────────────────────────────────
    w.login('대리')
    W.check('일반 직책 isAdmin=false', w.val('isAdmin()') is False)
    W.check('일반 직책 — 「지난 날짜 스케줄표 보기」 화면이 그려지지 않는다', w.html('pastAdmHtml()') == '')
    w.set('ADM.seg = "past"')
    w.set('renderAdmin()')
    W.check('일반 직책 — 관리자 화면(pAdmin)이 비어 있다', w.html('byId("pAdmin").innerHTML') == '')
    W.check('일반 직책 — admBodyHtml 도 past 구역을 내주지 않는다', w.html('admBodyHtml()') == '')

    w.login('관리자')
    secs = w.val('admSecList().map(function(x){return x.t;})')
    W.check('관리자 메뉴에 「지난 날짜 스케줄표 보기」', '지난 날짜 스케줄표 보기' in secs, secs)
    W.check('메뉴 격자에 past 타일(data-act=aseg data-v=past)',
            'data-act="aseg" data-v="past"' in w.html('admGridHtml()'))

    # ── ② 날짜 목록 · 검색 ──────────────────────────────────
    w.set("""PST.ok = true; PST.today = '2026-12-17'; PST.date = ''; PST.list = [
      {d:'2026-12-15', tab:'12-15', hidden:true,  runs:2, source:'tab'},
      {d:'2026-12-14', tab:'12-14', hidden:false, runs:3, source:'tab'},
      {d:'2026-12-10', tab:'12-10', hidden:false, runs:3, source:'snap'}];
      SRC.q=''; SRC.ok=false; SRC.rows=[]; SRC.total=0;""")
    html = w.html('pastAdmHtml()')
    W.check('목록 — 숨김 배지', '숨김' in html and 'class="shh"' in html)
    W.check('목록 — 스냅샷 배지', '스냅샷' in html and 'class="shp"' in html)
    W.check('목록 — 날짜 3줄이 모두 pastopen 단추',
            html.count('data-act="pastopen"') == 3, html.count('data-act="pastopen"'))
    W.check('목록 — 12/15 (화) 표시', '12/15 (화)' in html, html[:200])
    W.check('목록 — 건수 표시', '2건' in html and '3건' in html)
    W.check('날짜 직접 이동 — date 입력과 「이 날 보기」', 'id="past_d"' in html and '이 날 보기' in html)
    W.check('날짜 직접 이동 — 오늘 이후는 max 로 막는다', 'max="2026-12-17"' in html, html[:400])

    key = w.val('sheetRunKey("2026-12-14","3329","09:00","김금숙")')
    w.set('SRC.q = "김금숙"; SRC.ok = true; SRC.total = 2; SRC.busy = false; SRC.err = ""; SRC.rows = ['
          '["2026-12-14","3329","09:00","김금숙","해남 - 우리병원","snap"],'
          '["2026-12-10","3329","09:00","김금숙","해남 - 우리병원","snap"]]')
    html = w.html('pastAdmHtml()')
    W.check('검색 — 입력칸 id=past_q', 'id="past_q"' in html)
    W.check('검색 — 결과 줄에 날짜·차량·시각·이름·구간',
            all(t in html for t in ['12/14', '3329', '09:00', '김금숙', '해남 - 우리병원']), html[:300])
    W.check('검색 — 결과를 누르면 그 날짜 일정표(data-act=pastopen data-d)', 'data-act="pastopen" data-d="2026-12-14"' in html)
    W.check('검색 — 고른 배차 키를 함께 넘긴다(data-k)', 'data-k="%s"' % key in html, key)
    W.check('검색 결과가 없으면 안내', True)

    src = w.html('srcAdmHtml()')
    W.check('기존 「과거 검색」 결과도 눌러서 그 날짜로', 'data-act="pastopen" data-d="2026-12-14"' in src, src[:200])

    # ── ③ 파서 ─────────────────────────────────────────────
    w.set('PST.csvTest = %s' % json.dumps(CSV_1215))
    day = w.val('pastDayFromCsv("2026-12-15","12-15",PST.csvTest)')
    W.check('pastDayFromCsv — 날짜·요일', day['id'] == '2026-12-15' and day['w'] == '화', day.get('w'))
    W.check('pastDayFromCsv — 차량 3대(앱 차량 순서 3329·5988·3439)', [v['no'] for v in day['vehicles']] == ['3329', '5988', '3439'],
            [v['no'] for v in day['vehicles']])
    runs3329 = [r for v in day['vehicles'] if v['no'] == '3329' for r in v['runs']]
    W.check('pastDayFromCsv — 3329 두 건', len(runs3329) == 2, runs3329)
    W.check('pastDayFromCsv — 시각·이름·구간', runs3329[0]['time'] == '8:30' and runs3329[0]['name'] == '이성근'
            and runs3329[0]['route'] == '해남 - 화산', runs3329[0])
    W.check('pastDayFromCsv — 메모도 읽는다', runs3329[0].get('memo') == '보호자 동행', runs3329[0].get('memo'))
    W.check('pastDayFromCsv — 배차 키가 붙는다', runs3329[0]['key'].startswith('s|2026-12-15|3329|'),
            runs3329[0]['key'])
    W.check('pastDayFromCsv — 건수(취소 제외) 4', day['total'] == 4, day['total'])
    W.check('pastDayFromCsv — 전달사항(고정 운행 줄 말고) 1줄', len(day['notes']) == 1, day['notes'])
    W.check('pastDayFromCsv — 고정 운행 줄 분리', len(day['fixed']) == 1, day['fixed'])

    rows = [{'v': '3329', 'r': [['08:30', '이성근', '해남 - 화산'], ['15:40', '김금숙', '우리병원 - 해남']]},
            {'v': '3439', 'r': [['13:00', '전예은', '해남 - 우리병원']]}]
    day2 = w.val('pastDayFromRows("2026-12-10", %s)' % json.dumps(rows, ensure_ascii=False))
    W.check('pastDayFromRows — 스냅샷 rows 로 3건', day2['total'] == 3, day2['total'])
    W.check('pastDayFromRows — 차량·이름', [v['no'] for v in day2['vehicles']] == ['3329', '3439']
            and day2['vehicles'][0]['runs'][0]['name'] == '이성근', day2['vehicles'])

    # ── ④ 하루 화면 ────────────────────────────────────────
    w.set("""PST.date='2026-12-15'; PST.tab='12-15'; PST.hidden=true; PST.source='tab';
      PST.busyDay=false; PST.errDay=''; PST.focus=''; PST.fs='all';
      PST.day = pastDayFromCsv('2026-12-15','12-15',PST.csvTest);""")
    dhtml = w.html('pastDayHtml()')
    W.check('하루 화면 — 제목·요일', '12월 15일 (화)' in dhtml)
    W.check('하루 화면 — 숨김 탭·읽기 전용 표시', '숨김 탭' in dhtml and '읽기 전용' in dhtml)
    W.check('하루 화면 — 배차 탭과 같은 줄(.list/.r)', 'class="list"' in dhtml and 'class="r psl"' in dhtml)
    W.check('하루 화면 — 시각·이름·구간·차량', all(t in dhtml for t in ['08:30', '이성근', '해남 → 화산', '3329']), dhtml[:400])
    W.check('하루 화면 — 오전/오후 칸막이', '<span>오전</span>' in dhtml and '<span>오후</span>' in dhtml)
    W.check('하루 화면 — 메모 줄에 함께 보인다', '보호자 동행' in dhtml)
    W.check('하루 화면 — 차량 칩(전체·3329·3439·5988)', dhtml.count('data-act="pastfs"') == 4,
            dhtml.count('data-act="pastfs"'))
    W.check('하루 화면 — 전달사항·고정 운행 칸', '전달사항' in dhtml and '고정 운행' in dhtml)
    W.check('하루 화면 — 읽기 전용(배차 고치기 단추 없음)', 'data-act="open"' not in dhtml and 'data-act="callask"' not in dhtml)
    W.check('하루 화면 — 날짜 목록으로 돌아가는 단추', 'data-act="pastback"' in dhtml)

    w.set('PST.fs="3439"')
    fhtml = w.html('pastDayHtml()')
    W.check('차량 하나만 고르면 그 차 줄만', '전예은' in fhtml and '이성근' not in fhtml, fhtml[:300])

    fkey = w.val('sheetRunKey("2026-12-15","3439","13:00","전예은")')
    w.set('PST.fs="all"; PST.focus=%s; PST.day = pastDayFromCsv("2026-12-15","12-15",PST.csvTest)' % json.dumps(fkey, ensure_ascii=False))
    W.check('검색에서 연 배차는 강조 표시(id=psf)', 'id="psf"' in w.html('pastDayHtml()'))

    # 시트에 '8:30' 처럼 적혀 있어도 검색(서버는 08:30 으로 준다)에서 고른 줄이 강조된다
    skey = w.val('sheetRunKey("2026-12-15","3329", padTime("8:30"), "이성근")')
    w.set('PST.fs="all"; PST.focus=%s; PST.day = pastDayFromCsv("2026-12-15","12-15",PST.csvTest)' % json.dumps(skey, ensure_ascii=False))
    W.check('시각 표기가 달라도(8:30 ↔ 08:30) 강조가 맞는다', skey == 's|2026-12-15|3329|08:30|이성근'
            and 'id="psf"' in w.html('pastDayHtml()'), skey)
    w.set('PST.date = ""; PST.day = null; SRC.q = "08:30"; SRC.ok = true; SRC.total = 1; SRC.rows = [["2026-12-15","3329","08:30","이성근","해남 - 화산","tab"]]')
    W.check('검색줄의 data-k 가 그 날 줄의 키와 같다', ('data-k="%s"' % skey) in w.html('pastAdmHtml()'), skey)

    w.set("PST.date='2026-12-01'; PST.errDay='no_data'; PST.day=null; PST.busyDay=false")
    W.check('자료 없는 날짜 — 안내 문구', '배차표가 없습니다' in w.html('pastDayHtml()'), w.html('pastDayHtml()')[:200])

    # ── ⑤ 고정 운행 1줄 ────────────────────────────────────
    w.set("""M.today='2026-12-18';
      M.byId['2026-12-18'] = {id:'2026-12-18', w:'금', fixed:['(금,월) 박일수 10시,15:40 화산 월호-우리병원'],
        vehicles:[{no:'3329', runs:[{time:'10:00', name:'박일수', route:'해산 월호 - 우리병원'},
                                   {time:'15:40', name:'박일수', route:'우리병원 - 화산 월호'}]}]};""")
    fx = w.val('fixedTodayList("2026-12-18")')
    W.check('고정 운행 — 왕복 2시각이 1건으로', len(fx) == 1, fx)
    W.check('고정 운행 — times 두 개', fx and fx[0]['times'] == ['10:00', '15:40'], fx and fx[0].get('times'))
    W.check('고정 운행 — 구간은 시트에 적힌 방향 그대로', fx and fx[0]['route'] == '화산 월호-우리병원', fx and fx[0].get('route'))
    W.check('고정 운행 — 두 시각 다 배차되면 done', fx and fx[0]['done'] is True and fx[0]['part'] is False, fx)
    h = w.html('fixedListHtml("2026-12-18")')
    W.check('앱 예약 탭 — 한 줄(li.fxr 1개)', h.count('<li class="fxr') == 1, h.count('<li class="fxr'))
    W.check('앱 예약 탭 — 시간이 「10:00, 15:40」 한 칸', 'class="ftm">10:00, 15:40<' in h, h)
    W.check('앱 예약 탭 — 방향 반전 줄(15:40 우리병원 → 화산)을 만들지 않는다', '우리병원 → 화산' not in h, h)
    W.check('앱 예약 탭 — 배차됨 배지', '배차됨' in h and '1/2' not in h)

    w.set("""M.byId['2026-12-18'].vehicles = [{no:'3329', runs:[{time:'10:00', name:'박일수', route:'화산 월호 - 우리병원'}]}];
      M.byId['2026-12-18'].done = 1;""")
    fx2 = w.val('fixedTodayList("2026-12-18")')
    W.check('고정 운행 — 한 시각만 배차되면 done=false', fx2 and fx2[0]['done'] is False and fx2[0]['doneN'] == 1, fx2)
    h2 = w.html('fixedListHtml("2026-12-18")')
    W.check('앱 예약 탭 — 일부만이면 「1/2」 배지', 'fdn part">1/2<' in h2, h2)

    w.set("""M.byId['2026-12-18'].vehicles = [{no:'3329', runs:[]}];""")
    W.check('고정 운행 — 하나도 없으면 배지 없음', 'class="fdn' not in w.html('fixedListHtml("2026-12-18")'))

    # ── ⑥ 요일 무관 전체 표시(앱) ──────────────────────────
    w.set("""M.byId['2026-12-18'] = {id:'2026-12-18', w:'금',
      fixed:['(월,금) 박일수 10시,15:40 화산 월호-우리병원', '(화) 이성근 9시 해남-화산'],
      vehicles:[{no:'3329', runs:[{time:'10:00', name:'박일수'}, {time:'15:40', name:'박일수'}]}]};""")
    fx6 = w.val('fixedTodayList("2026-12-18")')
    W.check('앱 — 요일과 무관하게 두 줄 모두 나온다', len(fx6) == 2, fx6)
    W.check('앱 — 금요일이 아닌 (화) 줄도 today=false 로 남는다',
            fx6[1]['name'] == '이성근' and fx6[1]['today'] is False and fx6[1]['dayTag'] == '(화)', fx6[1])
    W.check('앱 — 오늘 요일(금) 줄만 today=true · done', fx6[0]['today'] is True and fx6[0]['done'] is True, fx6[0])
    h6 = w.html('fixedListHtml("2026-12-18")')
    W.check('앱 — 다른 요일 줄에 요일 태그 (화)', 'class="fxd">(화)<' in h6, h6)
    W.check('앱 — 다른 요일 줄은 흐리게(off) · 배차됨 배지 없음',
            'class="fxr off"' in h6 and h6.count('class="fdn"') == 1, h6)
    W.check('앱 — 머리 글이 요일 무관 전체', '요일 무관 전체' in h6, h6[:300])
    W.check('앱 — 다른 요일 줄도 왕복 1줄', h6.count('<li class="fxr') == 2 and '10:00, 15:40' in h6, h6)

    # ── ⑦ 요일 태그 항상 표시 — 오늘 요일 줄도 시트에 적힌 태그를 맨 앞에 ──
    W.check('앱 — 오늘 요일(금) 줄 앞에도 요일 태그 (월,금)',
            '<li class="fxr done"><span class="fxd">(월,금)</span><span class="ftm">10:00, 15:40</span>' in h6, h6)
    W.check('앱 — 오늘 요일 줄에 배차됨 배지도 그대로',
            '<li class="fxr done">' in h6 and '<span class="fdn">배차됨</span>' in h6, h6)
    # (매일) 도 시트에 적힌 그대로 — 오늘 요일(금)이라도 맨 앞에 표시
    w.set("""M.byId['2026-12-18'].fixed = ['(매일) 박찬영 오후 13:05 복지관 - 집'];
      M.byId['2026-12-18'].vehicles = [{no:'3439', runs:[]}];""")
    fx7 = w.val('fixedTodayList("2026-12-18")')
    W.check('앱 — (매일) 줄은 금요일에도 today=true · dayTag=(매일)',
            fx7 and fx7[0]['today'] is True and fx7[0]['dayTag'] == '(매일)', fx7)
    h7 = w.html('fixedListHtml("2026-12-18")')
    W.check('앱 — 오늘 요일(금)인 (매일) 줄 앞에도 태그 (매일)',
            '<li class="fxr"><span class="fxd">(매일)</span><span class="ftm">13:05</span>' in h7, h7)
    # 시트 줄 앞에 공백이 있어도 태그를 읽는다
    w.set("M.byId['2026-12-18'].fixed = ['  (월,금) 박일수 10시,15:40 화산 월호-우리병원'];")
    fx8 = w.val('fixedTodayList("2026-12-18")')
    W.check('앱 — 앞 공백이 있어도 dayTag (월,금)', fx8 and fx8[0]['dayTag'] == '(월,금)', fx8)
    h8 = w.html('fixedListHtml("2026-12-18")')
    W.check('앱 — 앞 공백 줄도 태그 (월,금) 맨 앞 표시',
            '<li class="fxr"><span class="fxd">(월,금)</span>' in h8, h8)

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
