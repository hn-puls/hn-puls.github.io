#!/usr/bin/env python3
"""차량 복귀 버튼 — 관리자(isAdmin)는 담당 제한 없이 전 차량에 표시·동작 검증.

   ① 관리자 — 서버 ret 이 일부(3329)만 와도 차량 목록(VEH.list)·배차표(M.vehicles·그 날 차량)의
      모든 차량에 「차량 복귀」 버튼을 그린다(번호 붙은 multi 칩). vretList() 가 전 차량을 돌려준다.
   ② 직원 — 예전처럼 서버가 준 담당 차량(retVehs)만 그린다.
   ③ 관리자 누르기 — 서버 ret 에 없던 차량(5988)도 veh_return(set) 요청이 나가고,
      복귀중인 차량은 두 번 눌러 해제(clear)가 나간다. 직원은 담당 밖 차량을 누를 수 없다.
   ④ 서버(apps-script.gs) — 관리자는 vehReturnCan_ 이 허용하고 vehReturnMine_ 이 전 차량을 준다.

    python3 tools/test_vret_admin.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import webtest as W  # noqa: E402

GS = open(os.path.join(ROOT, 'apps-script.gs'), encoding='utf-8').read()


def fresh(nick='관리자'):
    w = W.Web('index.html')
    w.login(nick)
    w.set('window.__TODAY = "2026-12-18";')
    return w


def bar_vehs(bar):
    import re
    return re.findall(r'data-act="vret" data-v="(\d{4})"', bar)


def main():
    # ── ① 관리자 — 전 차량 ─────────────────────────────────
    w = fresh('관리자')
    w.set("""
      VEH.list = [{no:'3329',color:1,driver:'박대리'},{no:'5988',color:2,driver:'김팀장'},
                  {no:'3439',color:3,driver:'김주임'},{no:'5330',color:1,driver:''}];
      M.vehicles = ['3329','5988','3439','5330'];
      M.byId = {'2026-12-18': {id:'2026-12-18', vehicles:[{no:'3329',runs:[]},{no:'5988',runs:[]}]}};
      S.date = '2026-12-18';
      __LS['ds.ret.veh.v1'] = '3329';                /* 옛 서버·캐시처럼 일부만 */
      RET.map = {'3439': {date:'2026-12-18', time:'13:40', at:1, by:'김주임'}};
    """)
    lst = w.val('vretList()')
    W.check('관리자 — ret 에 3329 만 있어도 전 차량 4대', lst == ['3329', '5988', '3439', '5330'], lst)
    bar = w.html('vretBarHtml()')
    W.check('관리자 — 전 차량에 복귀 버튼(4개)', bar_vehs(bar) == ['3329', '5988', '3439', '5330'], bar)
    W.check('관리자 — 여러 대는 번호를 붙인 칩(「3329 복귀」)', '3329 복귀' in bar and '5988 복귀' in bar
            and '3439 복귀' in bar and '5330 복귀' in bar, bar)
    W.check('관리자 — 복귀중 칩도 「3439 복귀」 그대로(길게 늘리지 않음 · 14:30 복귀중 문구 없음)',
            '</span>3439 복귀</button>' in bar and '복귀중</button>' not in bar and '<b>' not in bar, bar)
    W.check('관리자 — 여러 칩은 multi 클래스(모바일 한 줄 컴팩트 CSS 적용)', 'class="vretbar multi"' in bar, bar)
    W.check('관리자 — 복귀중 칩은 해제 버튼(data-act=vret, on)', 'class="vretb on" data-act="vret" data-v="3439"' in bar, bar)
    W.check('관리자 — 복귀중 칩 aria-label·data-ret 에 시각·복귀중 유지(화면 밖 접근성)',
            'aria-label="3439 13:40 복귀중 · 해제"' in bar and 'data-ret="13:40"' in bar, bar)

    # 관리자 — 차량 목록이 비어도 시트·배차표 차량은 모두 보인다
    w.set("""
      VEH.list = []; M.vehicles = ['5330','5988','3439'];
      M.byId['2026-12-18'].vehicles = [{no:'3329',runs:[]}];
      __LS['ds.ret.veh.v1'] = ''; RET.map = {};
    """)
    lst2 = w.val('vretList()')
    W.check('관리자 — VEH.list 가 비어도 시트·배차표의 전 차량(3329·5330·5988·3439)',
            sorted(lst2) == ['3329', '3439', '5330', '5988'], lst2)
    bar2 = w.html('vretBarHtml()')
    W.check('관리자 — 그 경우에도 4대 버튼 모두', bar_vehs(bar2) == lst2 and len(lst2) == 4, bar2)

    # ── ② 직원 — 담당 차량만 ────────────────────────────────
    w = fresh('대리')
    w.set("""
      VEH.list = [{no:'3329',color:1,driver:'박대리'},{no:'5988',color:2,driver:'김팀장'},
                  {no:'3439',color:3,driver:'김주임'},{no:'5330',color:1,driver:''}];
      M.vehicles = ['3329','5988','3439','5330']; S.date = '2026-12-18';
      __LS['ds.ret.veh.v1'] = '3329'; RET.map = {};
    """)
    lst3 = w.val('vretList()')
    W.check('직원 — 서버가 준 담당 차량(3329)만', lst3 == ['3329'], lst3)
    bar3 = w.html('vretBarHtml()')
    W.check('직원 — 버튼 1개(「복귀」 두 글자, 번호 없음)', bar_vehs(bar3) == ['3329']
            and '>복귀</button>' in bar3 and 'multi' not in bar3, bar3)

    # ── ②-2 복귀중 배너 — 황금빛 카드(「● 3329 14:38 복귀중」), 관리자·직원 모두 ──
    w = fresh('관리자')
    w.set("""
      VEH.list = [{no:'3329'},{no:'5988'},{no:'3439'},{no:'5330'}];
      M.vehicles = ['3329','5988','3439','5330']; M.cals = [];
      M.byId = {'2026-12-18': {id:'2026-12-18', vehicles:[{no:'3329',runs:[]},{no:'5988',runs:[]},{no:'3439',runs:[]},{no:'5330',runs:[]}]}};
      S.date = '2026-12-18'; S.veh = 'all';
      RET.map = {'3439': {date:'2026-12-18', time:'14:30', at:1, by:'김주임'},
                 '5988': {date:'2026-12-18', time:'14:38', at:1, by:'김팀장'}};
    """)
    bb = w.html('vretBannerHtml()')
    W.check('배너 — 전체 보기에서 복귀중인 차량 모두(2대)', bb.count('class="vretbn"') == 2, bb)
    W.check('배너 — 형식 ● 번호 시각 복귀중 (금빛 점 + 번호 + 시각 + 복귀중)',
            'vretbn-ic' in bb and '<span class="vretbn-no">3439</span>' in bb and
            '<span class="vretbn-t">14:30</span>' in bb and '<span class="vretbn-w">복귀중</span>' in bb and
            'aria-label="3439 14:30 복귀중"' in bb, bb)
    W.check('배너 — 차량 순서(3329·5988·3439·5330)대로 5988 다음 3439',
            bb.find('data-v="5988"') >= 0 and bb.find('data-v="5988"') < bb.find('data-v="3439"'), bb)
    w.set("S.veh = '5988';")
    b1 = w.html('vretBannerHtml()')
    W.check('배너 — 차량 탭(5988)에서는 그 차량 배너만',
            b1.count('class="vretbn"') == 1 and 'data-v="5988"' in b1 and 'data-v="3439"' not in b1, b1)
    w.set("S.veh = '3329';")
    W.check('배너 — 복귀중 아닌 차량 탭(3329)에서는 배너 없음', w.html('vretBannerHtml()') == '', w.html('vretBannerHtml()'))
    w.set("S.veh = 'all'; S.date = '2026-12-19';")
    W.check('배너 — 다른 날짜 배차표에서는 오늘 복귀중 배너를 띄우지 않는다', w.html('vretBannerHtml()') == '', w.html('vretBannerHtml()'))
    w.set("S.date = '2026-12-18'; RET.map = {'5988': {date:'2026-12-17', time:'14:38', at:1}};")
    W.check('배너 — 어제 날짜의 복귀 값은 무시', w.html('vretBannerHtml()') == '', w.html('vretBannerHtml()'))
    w.set("RET.map = {'5988': {date:'2026-12-18', time:'14:38', at:1, by:'김팀장'}};")
    bx = w.html("busExtras(M.byId['2026-12-18'])")
    W.check('배너 — busExtras(배차 목록 맨 위)에 포함된다',
            bx.startswith('<div class="vretbns"') and '5988</span>' in bx, bx)

    # 직원 화면 — 일반 직원에게도 복귀중 배너가 보인다
    w = fresh('대리')
    w.set("""
      VEH.list = [{no:'3329',driver:'박대리'},{no:'5988',driver:'김팀장'},{no:'3439',driver:'김주임'},{no:'5330',driver:''}];
      M.vehicles = ['3329','5988','3439','5330']; M.cals = [];
      M.byId = {'2026-12-18': {id:'2026-12-18', vehicles:[{no:'3329',runs:[]},{no:'5988',runs:[]}]}};
      S.date = '2026-12-18'; S.veh = 'all';
      __LS['ds.ret.veh.v1'] = '3329';
      RET.map = {'3329': {date:'2026-12-18', time:'14:38', at:1, by:'박대리'},
                 '5988': {date:'2026-12-18', time:'14:30', at:1, by:'김팀장'}};
    """)
    eb = w.html('vretBannerHtml()')
    W.check('직원(대리) — 전체 보기에서 복귀중인 다른 차량(5988)까지 황금빛 배너로 보인다',
            eb.count('class="vretbn"') == 2 and 'data-v="3329"' in eb and 'data-v="5988"' in eb, eb)
    w.set("S.veh = '5988';")
    eb2 = w.html('vretBannerHtml()')
    W.check('직원(대리) — 차량 탭(5988)에서도 그 차량 복귀중 배너 표시',
            eb2.count('class="vretbn"') == 1 and 'data-v="5988"' in eb2, eb2)
    w.set("S.veh = 'all';")
    eb3 = w.html("busExtras(M.byId['2026-12-18'])")
    W.check('직원(대리) — 배차 목록 맨 위(busExtras)에도 배너 포함',
            eb3.startswith('<div class="vretbns"') and '3329</span>' in eb3 and '5988</span>' in eb3, eb3)
    eb4 = w.html('vretBarHtml()')
    W.check('직원(대리) — 상단 칩은 담당 차량 하나 「복귀」(복귀중이어도 금빛 활성 + 짧은 글자)',
            eb4.count('data-act="vret"') == 1 and 'class="vretb on"' in eb4 and '복귀중</button>' not in eb4
            and '>복귀</button>' in eb4, eb4)

    # ── ③ 누르기 — 관리자 전 차량 동작 / 직원 제한 ────────────
    w = fresh('관리자')
    w.set("""
      VEH.list = [{no:'3329'},{no:'5988'},{no:'3439'},{no:'5330'}];
      M.vehicles = ['3329','5988','3439','5330']; S.date = '2026-12-18';
      __LS['ds.ret.veh.v1'] = '3329'; RET.map = {}; RET.arm = ''; RET.busy = '';
      var __POSTS = [];
      postScript = function (p, cb) {
        __POSTS.push(p);
        cb('ok', {ok:true, op:p.op, veh:p.veh, time:'14:30',
                  returns:{'5988':{date:'2026-12-18', time:'14:30', at:1, by:'관리자'}}});
      };
      function toast() {}
      function renderVBar() {}
    """)
    w.set('vretTap("5988");')
    r = w.val('(function(){ var p = __POSTS[0] || {}; return {n:__POSTS.length, action:p.action, op:p.op, veh:p.veh, actor:p.actor}; })()')
    W.check('관리자 — ret 에 없던 5988 복귀 누르면 veh_return(set) 요청',
            r['n'] == 1 and r['action'] == 'veh_return' and r['op'] == 'set' and r['veh'] == '5988', r)
    w.set('RET.map = {"5988": {date:"2026-12-18", time:"14:30", at:1, by:"관리자"}}; RET.arm = ""; __POSTS = [];')
    w.set('vretTap("5988");')
    arm = w.val('({arm: RET.arm, n: __POSTS.length})')
    W.check('관리자 — 복귀중 차량은 첫 누름에 확인 단계(요청 없음)', arm['arm'] == '5988' and arm['n'] == 0, arm)
    w.set('vretTap("5988");')
    r2 = w.val('(function(){ var p = __POSTS[__POSTS.length-1] || {}; return {n:__POSTS.length, op:p.op, veh:p.veh}; })()')
    W.check('관리자 — 한 번 더 누르면 veh_return(clear) 해제 요청', r2['n'] == 1 and r2['op'] == 'clear' and r2['veh'] == '5988', r2)

    w = fresh('대리')
    w.set("""
      VEH.list = [{no:'3329'},{no:'5988'}]; M.vehicles = ['3329','5988']; S.date = '2026-12-18';
      __LS['ds.ret.veh.v1'] = '3329'; RET.map = {}; RET.arm = ''; RET.busy = '';
      var __POSTS = [], __TOAST = '';
      postScript = function (p, cb) { __POSTS.push(p); cb('ok', {ok:true, op:p.op, veh:p.veh, time:'14:30', returns:{}}); };
      function toast(s) { __TOAST = String(s); }
      function renderVBar() {}
    """)
    w.set('vretTap("5988");')
    r3 = w.val('({n: __POSTS.length, toast: __TOAST})')
    W.check('직원 — 담당 밖 차량(5988)은 누를 수 없음(요청 없음)', r3['n'] == 0 and '누를 수 없' in r3['toast'], r3)
    w.set('vretTap("3329");')
    r4 = w.val('(function(){ var p = __POSTS[0] || {}; return {n:__POSTS.length, op:p.op, veh:p.veh}; })()')
    W.check('직원 — 담당 차량(3329)은 그대로 복귀 요청', r4['n'] == 1 and r4['op'] == 'set' and r4['veh'] == '3329', r4)

    # ── ④ CSS — 여러 칩 줄바꿈으로 모두 보이게 ──────────────
    src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    import re
    m = re.search(r'\.vbar\{[^}]*\}', src)
    W.check('CSS — .vbar 가 줄바꿈으로 칩을 모두 보여 준다(flex-wrap:wrap, overflow:hidden 아님)',
            m is not None and 'flex-wrap:wrap' in m.group(0) and 'overflow:hidden' not in m.group(0), m and m.group(0))
    m2 = re.search(r'\.vretbar\{[^}]*\}', src)
    W.check('CSS — .vretbar 도 줄바꿈(flex-wrap:wrap)', m2 is not None and 'flex-wrap:wrap' in m2.group(0), m2 and m2.group(0))
    m3 = re.search(r'\.hdrow\.hdact2\{[^}]*\}', src)
    W.check('CSS — 헤더 둘째 줄 높이는 최소값(늘어난 칩 줄을 담게 height:auto)',
            m3 is not None and 'height:auto' in m3.group(0) and 'min-height:2.5rem' in m3.group(0), m3 and m3.group(0))

    # ── ④-2 390px 이하 모바일 — 4대 복귀 칩 + 차량 메모 + 문서·＋ 한 줄 배치 ──
    mq = re.search(r'@media \(max-width:430px\)\{(.*?)\n\}', src, re.S)
    blk = mq.group(1) if mq else ''
    W.check('CSS — 430px 이하 컴팩트 규칙 블록 존재', mq is not None, '')
    W.check('CSS — 둘째 줄(.hdrow.hdact2)을 430px 이하에서도 한 줄 고정(nowrap·좁은 좌우 패딩 6px)',
            re.search(r'\.hdrow\.hdact2\{[^}]*flex-wrap:nowrap[^}]*\}', blk) is not None and
            re.search(r'\.hdrow\.hdact2\{[^}]*padding-left:6px[^}]*\}', blk) is not None, blk[:300])
    W.check('CSS — 차량 메모 줄(.vbar)은 한 줄 유지(nowrap) — 복귀 칩 줄(.vretbar)만 자기 안에서 접힘(wrap)',
            re.search(r'\.vbar\{[^}]*flex-wrap:nowrap[^}]*\}', blk) is not None and
            re.search(r'\.vretbar\{[^}]*flex-wrap:wrap[^}]*\}', blk) is not None, '')
    m4 = re.search(r'\.vretbar\.multi \.vretb\{([^}]*)\}', blk)
    W.check('CSS — 430px 이하 복귀 칩 컴팩트(패딩 3px·글자 10.2px 상한·간격 2px)',
            m4 is not None and 'padding:0 3px' in m4.group(1) and 'min(.64rem,10.2px)' in m4.group(1)
            and 'gap:2px' in m4.group(1), m4 and m4.group(1))
    W.check('CSS — 430px 이하 칩 높이 28px(터치 가능) · 점 3px · 오른쪽 문서/＋ 아이콘 23·24px',
            '.vchip{height:28px' in blk and '.vretb{height:28px' in blk and
            '.vretb .vri{width:3px;height:3px}' in blk and
            '.hdrow.hdact2 .ico{width:23px;height:23px' in blk and
            '.hdrow.hdact2 .ico.add{width:24px;height:24px' in blk, blk[:400])
    base_b = re.search(r'\n\.vretb\{[^}]*\}', src)
    W.check('CSS — 복귀 칩 flex:0 0 auto(찌그러짐 없음) · 글자 줄바꿈 금지(white-space:nowrap) 유지',
            '.vretb{height:28px;border-radius:9px;flex:0 0 auto' in blk and
            base_b is not None and 'white-space:nowrap}' in base_b.group(0), base_b and base_b.group(0))
    small = [b for b in re.findall(r'@media \(max-width:369px\)\{(.*?)\n\}', src, re.S) if '9.8px' in b]
    W.check('CSS — 369px 이하(360px 폰까지) 더 좁힌 규칙 존재(글자 9.8px 상한·패딩 2px)',
            len(small) == 1 and 'min(.6rem,9.8px)' in small[0] and 'padding:0 2px' in small[0],
            small and small[0][:300])

    # ── ④-3 복귀중 배너 CSS — TV 황금빛 카드와 같은 스타일 ──
    b3 = re.search(r'\.vretbn\{([^}]*)\}', src)
    blk_b = b3.group(1) if b3 else ''
    W.check('CSS — .vretbn 황금빛 카드(아이보리 그라디언트·2px 황금 테두리 #D4A42A·둥근 모서리·골드 그림자)',
            'linear-gradient(180deg,#FFFDF6 0%,#FFF9E8 100%)' in blk_b and 'border:2px solid #D4A42A' in blk_b
            and 'border-radius' in blk_b and 'rgba(212,164,42' in blk_b and '#5C3D00' in blk_b, blk_b)
    ic = re.search(r'\.vretbn-ic\{([^}]*)\}', src)
    W.check('CSS — 왼쪽 골드 도트(.vretbn-ic, 방사형 골드 그라디언트 원)',
            ic is not None and 'border-radius:50%' in ic.group(1) and 'radial-gradient' in ic.group(1),
            ic and ic.group(1))
    wd = re.search(r'\.vretbn-w\{[^}]*border-left[^}]*\}', src)
    W.check('CSS — 시각과 「복귀중」 사이 골드 세로 구분선(.vretbn-w border-left)',
            wd is not None and 'border-left:2px solid rgba(212,164,42,.55)' in wd.group(0), wd and wd.group(0))
    W.check('CSS — 배너 은은한 금빛 맥박(vretPulse) + 동작 줄이기 존중 + 다크 테마',
            '@keyframes vretPulse' in src and 'prefers-reduced-motion:reduce){.vretbn{animation:none}}' in src and
            'html[data-theme="dark"] .vretbn{' in src, '')
    W.check('JS — busExtras 가 맨 앞에 vretBannerHtml() 를 붙인다', 'var html = vretBannerHtml();' in src, '')
    W.check('JS — 복귀 저장 성공 뒤 배차 탭을 다시 그려 배너를 바로 맞춘다',
            'applyVRet(res.returns);' in src and "if (S.tab === 'bus' && !SHEET_OPEN) renderBus();" in src, '')

    # ── ⑤ 서버 권한 ─────────────────────────────────────────
    can = re.search(r'function vehReturnCan_\(a, no\)\s*\{(.*?)\n\}', GS, re.S)
    W.check('서버 — vehReturnCan_ 이 관리자(a.isAdmin)에게 전 차량 허용',
            can is not None and re.search(r'if\s*\(a\.isAdmin\)\s*return true;', can.group(1)) is not None, '')
    mine = re.search(r'function vehReturnMine_\(auth, ver\)\s*\{(.*?)\n\}', GS, re.S)
    W.check('서버 — vehReturnMine_ 이 관리자에게 vehiclesLoad() 전 차량을 돌려준다',
            mine is not None and re.search(r'if\s*\(a\.isAdmin\s*\|\|', mine.group(1)) is not None
            and 'for (i = 0; i < vs.length; i++)' in mine.group(1), '')
    app = re.search(r"else if \(body\.action === 'veh_return'\) res = vehReturnApply\(body\);", GS)
    W.check('서버 — veh_return 액션이 vehReturnApply 로 연결', app is not None, '')

    return W.report()


if __name__ == '__main__':
    sys.exit(main())
