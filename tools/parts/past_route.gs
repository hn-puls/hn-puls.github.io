    if (p.action === 'admin_past') {
      /* 지난 날짜 스케줄표 — 목록·하루 배차표 모두 관리자 토큰만(일반 직책 forbidden, 무인증 unauthorized) */
      if (!adminOk(p.auth, p.ver)) return out({ ok: false, error: 'forbidden' });
      return out(adminPast({ date: p.date }));
    }
