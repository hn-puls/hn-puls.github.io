/* 폰 알림(Web Push) 요청의 문 — Code.gs 의 doGet 은 doGetMain 으로 이름만 바꾸었고,
   이 함수가 push 요청만 먼저 받아 처리한 뒤 나머지는 doGetMain 으로 넘긴다. */
function doGet(e) {
  var p = (e && e.parameter) || {};
  try {
    if (p.action === 'push_key') return out({ ok: true, key: pushVapidPub() });
    if (p.action === 'push_pull') return out(pushPullFor_(p.end || p.k));
    if (p.action === 'push_sub') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushSubscribe_({ endpoint: p.end, label: p.label, auth: p.auth }));
    }
    if (p.action === 'push_unsub') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushUnsubscribe_({ endpoint: p.end, key: p.key }));
    }
    if (p.action === 'push_added') {
      if (!authOk(p.auth, p.ver)) return unauthorized();
      return out(pushAfterAdd_(p.tab, p.veh, p.time, p.name, p.route) || { ok: true, n: 0 });
    }
    if (p.action === 'push_setup') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushSetup());
    }
    if (p.action === 'push_test') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushTestSend());
    }
    if (p.action === 'push_diag') {
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(pushDiag());
    }
  } catch (err) {
    return out({ ok: false, error: String(err) });
  }
  return doGetMain(e);
}
