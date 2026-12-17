/* 배포 확인용 임시 함수 (2026-12-17 v35) — 편집기에서 한 번 실행해 실제 시트로 admin_past 를 확인한다.
   console.log 로 목록 수·첫 날짜·하루 배차표(숨김 12-15)·자료 없는 날 결과를 남긴다. 확인 뒤 편집기에서 지운다. */
function pastSelftest_() {
  var a = adminPast({}), b = adminPast({ date: '2026-12-15' }), c = adminPast({ date: '2026-12-01' });
  console.log(JSON.stringify({ n: a.count, first: (a.dates || [])[0], found: b.found, tab: b.tab, hidden: b.hidden,
    src: b.source, runs: b.runs, csv: (typeof b.csv === 'string' ? b.csv.length : -1), none: c.found }));
}
