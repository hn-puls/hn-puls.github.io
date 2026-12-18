#!/usr/bin/env python3
"""차량–직책 알림 규칙 서버 시험 (v38, 2026-12-18) — dukpy + 가짜 SpreadsheetApp

지니 요청(6개월 안정화 ②)의 서버 쪽을 실제 `apps-script.gs` 로 확인한다.
  · `?action=push_rules` 가 지금 쓰는 규칙({no, roles})을 내려주는가
  · 관리자가 차량을 **넣으면** 새 차의 알림이 담당 폰으로 가는가(앱 재설치 없이)
  · **번호를 바꾸면** 알림이 새 번호를 따라가고 옛 번호는 멈추는가(관리자 알림도 함께)
  · **지우면** 그 차 알림이 멈추고, **다시 넣으면** 살아나는가
  · 담당(vehicles.v1 driver)을 고치면 규칙이 따라오는가
  · 차량 목록에 아직 없는 기본 표 번호(5330)는 그대로 살아 있는가
  · 무인증은 unauthorized(규칙이 새지 않는다)

    python3 tools/test_push_rules.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gstest as G                                   # noqa: E402

G.GS_PATH = os.path.join(ROOT, 'apps-script.gs')
G.GS_TODAY = '2026-12-18'

ADMIN = G.ADMIN_TOKEN
TOK_DAERI = G.ROLE_TOKENS['대리']
TOK_HJ = G.ROLE_TOKENS['김주임']
TOK_WJ = G.ROLE_TOKENS['위주임']
TOK_TJ = G.ROLE_TOKENS['팀장']

GRID = [
    ['12월 18일 (금)', '', '', '', '', '', '', '', '', '', '', '', ''],
    ['3329', '시간', '출발', '도착', '5988', '시간', '출발', '도착', '3439', '시간', '출발', '도착', ''],
    ['김금숙', '09:10', '북일', '터미널', '박일수', '10:00', '화산', '우리병원', '이순자', '11:00', '옥동', '복지관', ''],
]


def q(js_list, expr):
    """요청 하나를 큐에 넣는다"""
    js_list.append('__q(%s);' % expr)


def get(action, auth=None, **kw):
    pr = {'action': action}
    if auth is not None:
        pr['auth'] = auth
    pr.update(kw)
    return '__G.push(doGet({parameter:%s}).text);' % G.js(pr)


def post(body):
    return '__G.push(doPost({postData:{contents:%s}}).text);' % G.js(json.dumps(body))


def admin(op, **kw):
    b = {'auth': ADMIN, 'secret': 'pickle-bus-2026', 'action': 'admin', 'op': op, 'actor': '관리자'}
    b.update(kw)
    return post(b)


def veh_of(resp, role_tok):
    """push_rules 응답에서 그 계정이 받는 차량"""
    return resp.get('veh') or []


def rules_map(resp):
    return {r['no']: r['roles'] for r in (resp.get('rules') or [])}


def main():
    c = []
    # 1) 직책별 규칙 — 기본 3대 + 목록에 없는 5330
    c.append(('대리 push_rules', get('push_rules', TOK_DAERI)))
    c.append(('위주임 push_rules', get('push_rules', TOK_WJ)))
    c.append(('팀장 push_key', get('push_key', TOK_TJ)))
    c.append(('김주임 push_rules', get('push_rules', TOK_HJ)))
    # 2) 무인증 — 규칙이 새지 않는다
    c.append(('무인증 push_rules', get('push_rules')))
    # 3) 새 차량 7777(담당 위주임) 추가 → 위주임이 7777 도 받는다
    c.append(('차량 추가 7777', admin('vehicles_add', no='7777', color=4, driver='위주임')))
    c.append(('위주임 push_rules(추가 후)', get('push_rules', TOK_WJ)))
    # 4) 3439 담당을 다른 이름(김재성)으로 — 김주임 알림은 기본 표로 이어진다
    c.append(('3439 담당 변경', admin('vehicles_driver', no='3439', driver='김재성')))
    c.append(('김주임 push_rules(담당 변경 후)', get('push_rules', TOK_HJ)))
    # 5) 3329 → 3333 번호 변경 → 관리자·대리 알림이 새 번호로 따라간다
    c.append(('3329 → 3333', admin('vehicles_update', oldNo='3329', no='3333', color=1)))
    c.append(('대리 push_rules(번호 변경 후)', get('push_rules', TOK_DAERI)))
    c.append(('관리자 push_rules(번호 변경 후)', get('push_rules', ADMIN)))
    # 6) 3439 삭제 → 김주임 알림이 멈춘다 / 다시 넣으면 살아난다
    c.append(('3439 삭제', admin('vehicles_del', no='3439')))
    c.append(('김주임 push_rules(삭제 후)', get('push_rules', TOK_HJ)))
    c.append(('3439 다시 추가', admin('vehicles_add', no='3439', color=3, driver='김주임')))
    c.append(('김주임 push_rules(다시 추가)', get('push_rules', TOK_HJ)))
    # 7) 5330 을 목록에 넣었다가 지우면 — 기본 표에 있어도 알림이 멈춘다
    c.append(('5330 추가', admin('vehicles_add', no='5330', color=4, driver='위주임')))
    c.append(('위주임 push_rules(5330 추가)', get('push_rules', TOK_WJ)))
    c.append(('5330 삭제', admin('vehicles_del', no='5330')))
    c.append(('위주임 push_rules(5330 삭제)', get('push_rules', TOK_WJ)))
    # 8) 서버 발송 판단(pushAllows_)도 같은 규칙을 보는가 — 구독 모양으로 직접 확인
    c.append(('푸시 발송 판단', '''__G.push(JSON.stringify({wj: pushVehiclesFor_({role:'위주임', adm:false}),
        daeri: pushVehiclesFor_({role:'대리', adm:false}),
        adm: pushVehiclesFor_({role:'', adm:true}),
        hj: pushVehiclesFor_({role:'김주임', adm:false}),
        nobody: pushVehiclesFor_({role:'센터장', adm:false})}));'''))

    r = G.block(GRID, gets=[expr for _label, expr in c])

    out = r if isinstance(r, dict) else json.loads(r)
    res = [x if isinstance(x, dict) else json.loads(x) for x in out['g']]
    idx = {label: i for i, (label, _) in enumerate(c)}

    def R(label):
        v = res[idx[label]]
        return v if isinstance(v, dict) else json.loads(v)

    # ── 1) 기본 규칙 ─────────────────────────────────────────────
    d = R('대리 push_rules')
    m = rules_map(d)
    check = G.check
    check('대리 — 실제 규칙 3329 가 관리자·대리를 함께 갖는다', m.get('3329') == ['관리자', '대리'], m)
    check('대리 — 3329 만 받는다', d.get('veh') == ['3329'], d.get('veh'))
    check('규칙에 5988·3439·5330 도 있다', all(k in m for k in ('5988', '3439', '5330')), list(m))
    w = R('위주임 push_rules')
    check('위주임 — 차량 목록에 없어도 기본 표 5330 을 받는다', w.get('veh') == ['5330'], w.get('veh'))
    t = R('팀장 push_key')
    check('push_key 에도 rules·veh 가 함께 온다(옛 앱 호환)', t.get('ok') is True and t.get('veh') == ['5988']
          and isinstance(t.get('rules'), list), {k: t.get(k) for k in ('ok', 'veh')})
    h = R('김주임 push_rules')
    check('김주임 — 3439', h.get('veh') == ['3439'], h.get('veh'))
    u = R('무인증 push_rules')
    check('무인증 → unauthorized', u.get('ok') is False and u.get('error') == 'unauthorized', u)

    # ── 2) 새 차량 추가 ──────────────────────────────────────────
    a = R('차량 추가 7777')
    check('관리자가 7777 추가', a.get('ok') is True, a)
    w2 = R('위주임 push_rules(추가 후)')
    # 차량 목록 순서가 먼저, 목록에 없는 기본 표 번호는 뒤에 붙는다
    check('새 차 7777 이 위주임에게 바로 붙는다(앱 재설치 없이)', w2.get('veh') == ['7777', '5330'], w2.get('veh'))
    check('7777 직책은 담당 이름에서 뽑힌다', rules_map(w2).get('7777') == ['위주임'], rules_map(w2))

    # ── 3) 담당 변경 ────────────────────────────────────────────
    h2 = R('김주임 push_rules(담당 변경 후)')
    check('담당 이름을 김재성으로 바꿔도 3439 김주임 알림 유지', h2.get('veh') == ['3439'], h2.get('veh'))
    check('3439 규칙에 김재성도 함께 붙는다', '김재성' in (rules_map(h2).get('3439') or []), rules_map(h2).get('3439'))

    # ── 4) 번호 변경 ────────────────────────────────────────────
    d2 = R('대리 push_rules(번호 변경 후)')
    check('번호 변경 3329→3333 — 대리는 3333 을 받는다', d2.get('veh') == ['3333'], d2.get('veh'))
    check('옛 번호 3329 는 규칙에서 사라진다', '3329' not in rules_map(d2), list(rules_map(d2)))
    ad = R('관리자 push_rules(번호 변경 후)')
    check('관리자 알림도 새 번호 3333 을 따라간다', ad.get('veh') == ['3333'], ad.get('veh'))

    # ── 5) 삭제·재추가 ──────────────────────────────────────────
    h3 = R('김주임 push_rules(삭제 후)')
    check('3439 를 지우면 김주임 알림이 멈춘다', h3.get('veh') == [], h3.get('veh'))
    check('지운 3439 는 규칙에도 없다', '3439' not in rules_map(h3), list(rules_map(h3)))
    h4 = R('김주임 push_rules(다시 추가)')
    check('3439 를 다시 넣으면 알림이 살아난다', h4.get('veh') == ['3439'], h4.get('veh'))

    w3 = R('위주임 push_rules(5330 추가)')
    check('5330 을 목록에 넣어도 위주임은 5330', sorted(w3.get('veh')) == ['5330', '7777'], w3.get('veh'))
    w4 = R('위주임 push_rules(5330 삭제)')
    check('5330 을 지우면 기본 표에 있어도 알림이 멈춘다', w4.get('veh') == ['7777'], w4.get('veh'))

    # ── 6) 서버 발송 판단도 같은 규칙 ───────────────────────────
    pj = R('푸시 발송 판단')
    if isinstance(pj, str):
        pj = json.loads(pj)
    check('발송 판단 — 위주임은 7777', pj.get('wj') == ['7777'], pj)
    check('발송 판단 — 대리는 3333', pj.get('daeri') == ['3333'], pj)
    check('발송 판단 — 관리자는 3333', pj.get('adm') == ['3333'], pj)
    check('발송 판단 — 김주임은 3439', pj.get('hj') == ['3439'], pj)
    check('발송 판단 — 센터장은 없음', pj.get('nobody') == [], pj)

    print('\n통과 %d · 실패 %d' % (G.OKS[0], len(G.FAILS)))
    return 0 if not G.FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
