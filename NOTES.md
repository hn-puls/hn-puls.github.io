# 🌐 배차 일정표 — 독립 웹앱(GitHub Pages) 작업 기록

## v34 (2026-12-14 11:50~12:1x) — Apps Script **v20 배포 완료** · 편집기 프로젝트를 **파일 4개**로 분할

라이브 웹 앱 `https://script.google.com/macros/s/AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r/exec`
이 **v20**(`build=v20-2026-12-14a`)으로 바뀌었다 — **주소 그대로**, 활성 배포를 수정해 새 버전(23)으로 올렸다. v33의 막힌 항목(5번)이 풀렸다.
달력 일정 추가·수정·삭제가 `calendar day not found` 없이 정상 동작한다.

### 왜 4개 파일인가
- 152,710자(178,863B) 단일 파일을 편집기에 붙여넣으면 `프로젝트 저장 중…`이 4분 넘게 계속되고 `저장하지 못했습니다`로 끝났다(전날 4회, 주석을 걷어낸 판본까지 실패).
- 편집기 프로젝트 파일을 **4개로 나누니 각 파일이 10~100초 안에 저장**됐다. Apps Script 는 한 프로젝트의 `.gs` 들이 전역 스코프를 공유하고,
  이 파일의 최상위 문장은 전부 리터럴 `var`·함수 선언·주석이라 파일 순서와 무관하다(실행문 없음 — 확인함).

| 편집기 파일 | 저장소 원본 | 크기 |
|---|---|---|
| `Code.gs` | `apps-script.gs` 1~922행 | 50,515 B |
| `Calendar.gs` | 923~1852행 (`function csvFromGrid` 부터) | 41,496 B |
| `Admin.gs` | 1853~2745행 (`function pushSearchRow` 부터) | 42,099 B |
| `More.gs` | 2746~3718행 (`function adminMonth` 부터) | 44,750 B |

- 저장소는 **여전히 단일 `apps-script.gs`** 를 원본으로 둔다. 편집기에 넣을 때는 `python3 tools/split_gs.py` 로 `parts/part1..4.gs` 를 만들어
  **Code.gs ← part1, Calendar.gs ← part2, Admin.gs ← part3, More.gs ← part4** 로 각각 덮어쓴다(같은 자리에서 4등분 — `--check` 로 확인 가능).
- **주의: 단일 파일을 Code.gs 에 통째로 붙여넣지 말 것** — 나머지 3개 파일과 함수가 겹쳐 `Identifier ... has already been declared` 가 난다.

### 붙여넣기 방법(원격 브라우저에서 실제로 통한 길)
1. 임시 브랜치에 part 파일을 올려 raw URL 로 연다(`raw.githubusercontent.com/.../partN.gs`).
2. raw 화면에서 `Ctrl+A` → `Ctrl+C`, 편집기 탭에서 코드 영역을 클릭 → `Ctrl+A` → `Ctrl+V` → `Ctrl+S`.
   - 편집기 저장 중에는 저장 버튼이 비활성으로 보이고, 끝나면 `프로젝트 저장 중…` 이 사라진다(41KB 파일이 52초 걸린 적도 있음 — 기다린다).
   - 새 파일은 `＋ → 스크립트` 로 만들고 이름을 `Calendar`/`Admin`/`More` 로 준다(확장자 `.gs` 는 자동).
3. `배포 → 배포 관리 옵션 → (활성 배포) 수정 → 버전: 새 버전 → 배포`. **`새 배포` 를 누르면 주소가 바뀌므로 반드시 활성 배포를 수정한다.**

### 검증(실제 응답)
- `?action=ping` → `{"version":"v20","build":"v20-2026-12-14a"}`, 액션 19종 전부 응답. 무인증 토큰은 여전히 `unauthorized`.
- `12월달력` 14일에 대해 `op:add` → `{"ok":true,"row":21}` / `op:edit` / `op:del` 모두 성공, 시트는 테스트 전과 **바이트까지 동일**하게 복구(438B).
- 라이브 384×821(`/frame.html` 임시 프레임, 검증 후 삭제): 달력 탭 → `일정 · 연차 추가 / 고치기` → `연동점검 1214 화면` 추가(`일정을 넣었습니다`),
  수정(`일정을 고쳤습니다`, 시트에도 반영), `삭제 → 한 번 더`(`일정을 지웠습니다`) → 14일 `적힌 일정·연차가 없습니다`.
- 스크린샷: `downloads/hn-puls-달력-추가-384x821-2026-12-14.png` · `-수정-` · `-삭제-`
- 남은 흔적: 활동기록(비공개 시트)에 관리자 이름으로 `일정 추가·수정·삭제` 3줄이 남았다(시트 값은 원상복구).

## v33 (2026-12-14 10:4x~11:4x) — 지금 배차 펄스 · 차량 15분 겹침 확인 · 입력 중 한 줄 · TV 끊김 방어 · (Apps Script v20 배포는 막힘)

앱 `index.html`(v33) · TV `tv.html`·`tv/index.html` · `sw.js` **v25** · Apps Script **v20**(저장소만 — 편집기 저장이 막혀 배포 못 함, 아래 6).

### 1) 폰 앱 — 지금 배차 은은한 펄스 + `지금` 배지
- 규칙은 TV 와 같다: `nowKeys()` — 차량마다 **출발했고 40분이 안 지난 가장 최근 배차** 하나(`NOW_MIN=40`).
  오늘 탭을 보고 있을 때만(M.today 와 같은 날). `nowMinutes()` 는 `window.__NOWMIN`(테스트) 또는 KST 현재 분.
- 행: `<li class="r now" aria-current="true">` + 시간 옆 `<span class="nw">지금</span>`.
- CSS: `animation:nowPulse 2s ease-in-out infinite` — **box-shadow·border-color·background 만** 움직여 폭·높이·여백 불변.
  `prefers-reduced-motion` 이면 끔. 어두운 테마 값도 따로.
- 384×821 실측: 행 높이 51px(다른 행과 같음) · 가로 넘침 0 · 이름·구간 잘림 없음(지금 행 구간만 146→112px).

### 2) 같은 차량 15분 겹침 — 저장 전 한 번 확인(강제 차단 아님)
- `overlapRun(date,veh,time,exceptKey)` — 같은 차량의 그 날 배차와 `|차이| <= 15분`(같은 시간 포함).
  수정 중인 행 자신은 제외(`EDIT.key`), **날짜·차량·시간을 그대로 두고 이름·구간만 고칠 때는 묻지 않는다**(`EDIT.odate/oveh/otime` 와 비교 —
  처음엔 `EDIT.veh === EDIT.veh` 로 잘못 써서 차량만 바꾼 경우를 놓쳤고, 라이브 확인 중 09:05 김금숙 행이 이진택으로 덮여 **직접 POST 로 원복**했다).
- 1번째 저장: `#e_warn` 에 "같은 차량(3329) 10:40 김금숙 배차와 시간이 겹칩니다. 그래도 저장할까요?" + 버튼이 **그래도 저장**(주황)으로.
  2번째 누름에서 저장. 차량 칩을 바꾸거나 창을 닫으면 경고가 사라진다.

### 3) 다른 직원 입력 중 — 헤더 아래 한 줄
- `#editBar`(헤더 안, 노란 한 줄): `✏️ 대리 입력 중` + `저장하면 사라집니다`. 접속 중 칩에도 `✏️ … 입력 중`.
- **관리자·나 자신은 서버(presenceEditing)·앱(presenceTick·renderPresence·renderEditBar) 양쪽에서 제외**(이중 안전장치).
- `presenceTick` 이 `PRES.editing` 을 **그리기 전에** 채우도록 순서를 고쳤다(전에는 한 주기 늦게 반영).

### 4) TV 관제 — 네트워크 끊김 방어 + 소스 정합
- `LS_CACHE='tv.data.v1'` — 성공한 마지막 배차 CSV·달력 CSV·공지·차량 목록·메모를 저장. `cacheLoad()` 는 **오늘 날짜 캐시만** 복원.
  첫 요청이 끊기면 `start()` 가 캐시로 먼저 그리고, 갱신 실패면 화면을 비우지 않고 `T.bad` 만 세운다.
  정상 응답에 오늘 탭이 없을 때만 비우고 캐시도 지운다. `T.at` 은 **성공한 순간에만** 갱신.
- 하단 상태 줄: `연결됨 · 5초마다 자동 갱신` / `연결이 끊겼습니다 · 마지막 화면 유지 · 다시 연결 중`(25초 넘게 갱신이 없어도 같은 문구).
- **소스 정합**: `tv.html` 은 오랫동안 직접 고쳐 와서 `src/tv.html`·`src/core.js` 가 낡아 있었다(다시 빌드하면 TV 화면이 되돌아가고,
  달력 파서도 옛 8열 기준이라 TV 의 연차·일정이 어긋날 수 있었다). 현재 `tv.html` 에서 core 부분을 `@@CORE@@` 로 되돌려 `src/tv.html` 을 다시 만들고
  `python3 src/build_tv.py` 로 재생성 — 앱과 같은 `src/core.js`(7열 감지·차량 정렬)를 쓴다.
  컬럼·요약 배지 순서는 `orderVehs()` 로 차량 목록(3329·5988·3439) 순서 고정(파서가 번호순으로 정렬해도 화면 자리는 그대로).

### 5) 검증
- `sttest/run.py` **1211항목 0실패**(49번 신규 44항목: 지금 판정·펄스 CSS·겹침 확인·차량만 바꾼 겹침·입력 중 표시),
  `tools/tvtest.py` **113 0실패**(캐시·끊김 21항목), `tools/gstest.py` **356 0실패**(7열 달력 규격으로 갱신 + `calCellAt_` 안전 읽기),
  `parity 35` · `installtest 59` · `xlsxtest 17` · `build_ui 152` 0실패.
  `live_urls.py` 18/19 — 실시트에 빈 `시트12` 탭이 생겨 그 항목만 실패(데이터 문제, 코드 아님).
- 라이브 캡처: `downloads/hn-puls-지금깜빡임-384x821-2026-12-14.png`, `…-입력중표시-384x821-…png`, `…-차량겹침경고-…png`, `…-TV-1920x1080-2026-12-14-v33.png`.
  (384×821 은 같은 사이트의 임시 호스트 페이지에 384×821 iframe 을 띄워 그 영역을 캡처 — 검증 뒤 `frame.html` 삭제)

### 6) 막힌 것 — Apps Script 편집기 저장
- 구글 로그인은 됐고 편집기에서 v20(3718줄)을 붙여넣기까지 했다(찾기로 `calCellAt_` 1976행·`doGet` 539행 = 저장소 파일과 일치).
  그런데 **"프로젝트 저장 중…"이 4분 넘게 계속되고** 배포를 누르면 "저장하지 못했습니다 / 문제 발생" — 3회 반복 모두 같다(파일 152KB).
  → 라이브 웹앱은 **v17 그대로**이고 달력 추가는 여전히 `calendar day not found` 로 실패한다.
- 남은 일: 편집기에 저장소 `apps-script.gs` 를 붙여넣고 저장 → 배포 관리 → 활성 배포 수정 → 새 버전 → 배포(주소 그대로).

## v32 (2026-12-14 09:5x~10:2x) — TV 관제 배차 카드를 **두 줄**롤 (시간·이름 크게 / 이름 바로 아래 목적지 크게) · 지금 배차만 크게

사용자 지시(09:59): **“해당시간 이용자는 기존이름보다 크게해주고 / 날짜(시간) 이름 크게써주고 / 이름밑에 목적지 써줘 크게”**

- 배차 카드를 **2줄 그리드**로 다시 짬: 1줄 `시간 이름`(+ 오른쪽 끝 `지금`/`다음`), 2줄은 **이름 바로 아래** `출발 → 도착`.
  `.run{display:grid;grid-template-columns:var(--tw,3em) minmax(0,1fr) auto;grid-template-rows:auto auto}`,
  `.tm`=1/1 · `.nm`=1/2 · `.tag`=1/3 · `.rt`=2/2(목적지). 크기 변수 `--r1`(시간·이름)·`--r2`(목적지).
- 크기(1920 기준): 일반 **34/29px**, **지금 46/36px**, 다음 32/27px, 지난 26/23px.
  지금 카드는 `inset 0 0 0 3px #2563EB` 굵은 테두리 + 연파랑 그라데이션 + 카드 높이 11rem(다른 카드 8rem)로 압도적으로 크게.
- 지난 배차는 한 단 작게 하되 `#334155` 로 선명하게(흐림 없음).
- **자동 맞춤**: `fitCols()` 가 칸 세로 넘침·목적지 가로 잘림을 보고 배율 `--k` 를 0.04씩 낮춘다(0.6까지).
  `syncTw()` 가 그 칸의 **시간 칸 폭을 한 값**으로(`--tw`) 잡아 행마다 글씨가 달라도 이름·목적지 왼쪽 끝이 같은 선에 선다.
  그래도 넘치면 lvl1 → lvl2(지난 줄 접기). 칸 간격 `column-gap:.7rem`·좌우 여백 `.8rem` 은 em 이 아니라 고정 값이라 정렬이 흔들리지 않는다.
  `resize`·`document.fonts.ready` 에서도 다시 맞춘다(웹폰트가 늦게 와도 잘리지 않게).
- 검증: `tools/tvtest.py` **88 0실패**(2줄 구조·지금 확대·계층·`--tw`·refit 검사 추가).
  라이브 1920×1080: 3329 7건 잘림 0(`body 880/880`), 지금 46/36px·지난 26/23px. 1280×720(브라우저 150%): 7건 스크롤 없음(배율 0.92).
- 커밋: 5fb42eb(2줄 구조) → f45dd3b(720p 여백·refit) → 1ed742d(`--tw`) → 18b9b5f(간격·여백 고정) → b0f4010(계층 유지 --l)
- **상단 바(사용자 확정, 10:45~10:36)**: 왼쪽 `건수 배지` ↔ 가운데 **`해남군시각장애인플러스지원센터`**(`.ctr`, flex:1·text-align:center·한 줄, 상단 바 높이 54px 그대로) ↔ 오른쪽 **`날짜 → 시간 → 날씨(맨 오른쪽)`**.
  `.sum` 을 `flex:0 1 auto` 로 바꾸고 `.clk` 안에서 `dt` 를 `clk` 앞으로, `#wx` 를 `clockbox` 끝으로 옮겼다. 760px 이하에서는 센터명 숨김.
  실측(1920): 센터명 720~1068(중간 여백 가운데) · 날짜 1337~1539 · 시간 1551~1735 · 날씨 1752~1899(오른쪽 끝), 상단 바 높이 54px.
- ⚠️ `src/tv.html`·`src/core.js` 는 이미 예전 상태다(최근 TV 수정은 `tv.html` 을 직접 고쳐 온다).
  `src/build_tv.py` 로 다시 만들면 지금 TV 화면이 되돌아간다 — 빌드 전에 `tv.html` 과 맞춘 뒤 할 것.

## v31 (2026-12-14 08:4x~09:0x) — 배차 탭 '고정 운행 N건 빠짐' 알림 줄 제거 · 달력 날짜 탭은 시트를 열지 않음

앱 `index.html`(v31) · `sw.js` **v23** (Apps Script v18 그대로).

- 사용자 요청(2026-12-14 08:38): **“고정운행 4건빠짐 알림ui제거해줘”**.
- `src/app.js` `busExtras()` 에서 `fixedMissing(d, p.dow)` 호출과 `ⓘ 고정 운행 N건 빠짐 · 이름 시간 …` 배너 마크업(`.fixbar`)을 삭제했다.
  이제 이 함수는 **차량 담당 연차 배지(`.vleav`)만** 그린다. 배차 탭은 헤더 → 연차 배지(있을 때만) → 오전/오후 칸막이 → 배차 목록으로 바로 이어진다.
- `src/shell.html` 의 `.fixbar` CSS 8줄(밝은/어두운 테마 포함)도 삭제. 빌드본 `index.html` 전체에서 `.fixbar{`·`class="fixbar"` 는 0개.
- **남긴 것**: `fixedMissing()` 함수(`src/core.js`)와 `고정운행·전달사항` 시트의 `고정 운행 확인` 버튼(`data-act="fixcheck"`, 결과는 토스트 한 줄), `고정 운행 보충` 시트(`openBPick('fixed')`).
  알림 줄만 없애 달라는 요청이라 판단 로직 자체는 지우지 않았다 — 시트 안에서 확인·보충하는 길은 그대로다(자동으로 화면에 뜨지만 않는다).
- 검증: `sttest/run.py` **1164 0실패**(배너 관련 3항목 → '알림이 없다'·'CSS/렌더 코드 제거'·'고정 운행이 빠진 실제 날짜에도 목록 위가 깔끔하다' 로 교체, 연차 배지·`fixcheck` 검사는 유지),
  `tools/gstest.py` 356 · `tools/tvtest.py` 52 · `tools/installtest.py` 59 · `sttest/parity.py` 35 · `tools/xlsxtest.py` 17 모두 0실패.

### 2) 달력 — 날짜 칸을 눌러도 일정 시트가 저절로 열리지 않는다
- 사용자 요청(2026-12-14 08:53): **“날짜를 누르면 이탭이뜨는데 구지 안떠도 날짜 아래 일정표보여서 자동으로 안떠도 되”**.
- `src/app.js` `onAction` 의 `calday`: `S.sel` 만 바꾸고 `renderCal()` — `openCalDay(S.sel)` 호출을 뺐다.
  이제 날짜 칸을 누르면 **아래 선택 날짜 카드(그 날 일정·연차 목록 + 장거리 예약 + `일정 · 연차 추가 / 고치기` 버튼)만** 그 날짜로 갱신된다.
- 시트는 카드의 `data-act="calopen"` 버튼을 눌렀을 때만 `openCalDay()` 로 열린다(수정·삭제·추가 모두 시트 안).
- 검증: `sttest/run.py` **1167 0실패** — 새 검사 3항목(날짜를 눌러도 `calSheet` 가 숨어 있다 / 아래 카드는 그 날짜로 바뀌고 버튼이 있다 / `calopen` 을 누르면 열린다),
  기존 일정 시트 검사들은 시트를 여는 단계에 `calopen` 클릭을 넣어 그대로 유지. `installtest` 의 sw 캐시 검사를 v21 이상으로 일반화.
- **라이브 384×821 실측(2026-12-14 08:49, 관리자)**: 달력 탭 16일 클릭 → `calSheet.hidden = true`, 열린 시트 0, 아래 카드 `12월 16일 (수)`;
  8일 클릭 → 카드 `12월 8일 (화) · 일정 · 연차 2 · 행사 체육회 송년의 밤 · 카멜리아웨딩홀 5시30분`, 시트 그대로 닫힘;
  카드의 `일정 · 연차 추가 / 고치기` 클릭 → 시트 열림(`12월달력 · 12/16`, 제목 `12월 16일 (수)`, 입력칸·추가·닫기) → `닫기` 로 저장 없이 닫음.
  캡처: `downloads/hn-puls-달력-날짜클릭-2026-12-14.png`, `downloads/hn-puls-달력-시트열기-2026-12-14.png`.

## v30 (2026-12-14 07:4x~) — 달력 7열 넘침 · 헤더 정돈 · 연차↔장거리 차단 · 저장 즉시 반영

앱 `index.html`(v30) · Apps Script **v18**(저장소만 — 편집기 붙여넣기·재배포 필요) · `sw.js` **v21**.

### 1) 달력 7열이 카드 밖으로 밀리던 문제
- 원인: `.grid7{grid-template-columns:repeat(7,1fr)}` — `1fr` 은 최소값이 `auto` 라, 날짜 칸 내용(날짜 배지·일정 라벨)의 최소 폭이 열 폭을 밀어냈다. 360px 폰에서 7열 합계가 카드보다 27px 넓어 페이지 전체가 가로로 넘쳤다(좌우가 잘려 보임).
- 수정: `repeat(7,minmax(0,1fr))` + `.gd{min-width:0;overflow:hidden}` + `.gd .hol{text-align:center}` + 날씨 아이콘 `.52rem`(절대 배치 유지, `pointer-events:none`).
- 확인: 360/412px · 글자 크기 md/lg 모두 `documentElement.scrollWidth === window.innerWidth`, 7열이 카드 안에 일치.

### 2) 헤더·툴바 정돈
- `.hdrow` 1줄(날짜·오늘 + ‹ › ·⚙) + 새 둘째 줄 `.hdrow.hdact2`(왼쪽 `차량 메모` 칩, 오른쪽 전달사항·추가 아이콘). 좌우 끝선이 본문과 같다.
- `차량 메모` 칩이 혼자 떠 있던 `.vbar` 줄을 헤더 안으로 옮겼다(`#vbar` 는 그대로, 위치만).
- `한 번에 보충` 버튼 삭제 — 고정 운행 빠짐은 아이콘 + 한 줄 안내(넘치면 …). `.fixbar` 를 얇게.
- 날씨 배지: `해남` 지명 + 이모지·기온을 카드형 배지로(`#hWx` 안 `<i>해남</i>`).
- 400px 이하 wrap 규칙은 369px 이하로 내려, 384px 에서 날짜가 잘리지 않고 한 줄에 들어간다.

### 3) 연차 ↔ 장거리 예약 (사용자 확정 규칙)
- **차량 담당(vehicles.v1 의 driver — 박대리·김팀장·김주임)의 연차만** 해당. 김재성연차 같은 다른 직원 연차는 막지 않는다.
- 앱: `calLeaveLabels`·`drvLeaves`·`drvLeaveText`·`drvLeaveNos`. 예약 창 날짜 아래 연차 안내, 구분이 장거리면 경고 + 저장 잠금(`#r_save.disabled`), `resSave` 도 한 번 더 막는다. 예약 카드에는 `⚠️ 3329 박대리 연차 — 장거리 불가`(장거리 아닌 카드도 연차 안내), 배차로 넣기 시트에도 연차 차량 표시(`연차 · 넣기`) + 장거리면 두 번 눌러 확인(`BPICK.arm`).
- 서버(v18): `reserveDriverLeaves_(iso)` 로 `reserve` add/edit 에서 `leave_long` 거부(+`leave` 목록).

### 4) 저장·삭제는 즉시 화면, 서버는 뒤에서
- **버그**: `closeSheets()`/`anySheetVisible()` 의 시트 id 목록에 `rSheet`·`bSheet` 가 빠져 있어 [취소]·바깥 클릭·저장 뒤에도 예약 창이 그대로 남았다.
- 예약 추가·수정·삭제, 배차로 넣기, 연락처 추가·수정·삭제(상세 삭제 포함), 달력 일정 추가·수정·삭제를 **낙관적 UI**로 바꿨다: 검증 통과 → 화면에 먼저 반영하고 창을 바로 닫음 → 서버 실패 시에만 롤백 + 토스트. 달력은 `calLocalApply()` 로 파싱 캐시를 먼저 고치고, 실패하면 `refreshCalThen` 이 시트 기준으로 되돌린다.

### 5) 연락처 행이 2배로 커지던 문제
- 보호자 번호 링크에 `class="gd"` 를 써서 **달력 날짜 칸 규칙**(`aspect-ratio:1/1` 등)이 함께 걸렸다 → 행 높이가 정사각형만큼 커졌다.
- `.crow .cp .gd` 에서 `aspect-ratio:auto` 등으로 되돌리고, `.cp` 를 세로 촘촘 정렬로. 본인 번호가 없으면 `번호 없음` 대신 보호자 번호 한 줄만.

### 6) 검증
- `sttest/run.py` **1161 0실패**(48번 신규 21항목: 연차 차단·즉시 닫힘·즉시 반영·연락처 한 줄), `gstest.py` **356 0실패**(20-1 신규 4항목: `leave_long`·관내 허용·김재성 예외), `parity 35` · `installtest 59` · `tvtest 52` · `build_ui 152` · `xlsxtest 17` 0실패.
- `live_urls.py` 18/19 — 연락처 인원만 스냅샷(310)과 라이브(308)가 다르다(명부에서 2명 줄어든 시트 쪽 변화, 배포본에서도 동일하게 실패).

## v29 (2026-12-14 06:0x~) — 예약현황판 · 달력 확장 · 연락처 관리 · 관리자 격자/보고 · 감사 증빙 · TV 라이트

사용자가 확정한 15건(UI 대개편 2 + 실무 기능 13). 앱 `index.html`(v29) · Apps Script **v17**(배포 버전 21·22) · `sw.js` **v20** · TV `/tv`.

### 1) Apps Script v17
- **`예약현황` 탭** — 열 `날짜|구분|시간|이용자|출발|도착|차량|비고|상태`. `reserveSheet_()` 가 없으면 만들고,
  처음 만들 때만 날짜 탭 전달사항에서 날짜가 박힌 앞으로의 예약을 옮긴다(글은 지우지 않는다). `?action=tabs` 때 하루 한 번 `reserveEnsureOnce_`.
  `GET ?action=reserve` · `POST {action:'reserve', op:'add'|'edit'|'del'|'dispatch'}`. `dispatch` 는 `sheet_add` 로 그 날짜 탭을 확보한 뒤 배차를 넣고
  예약 줄의 차량·상태를 바꾼다. 관내/장거리는 `LONG_PLACES`(관외 지명)로 자동 분류하고, 사람이 고른 `kind` 가 있으면 그것을 먼저 믿는다.
- **연락처 쓰기** `POST {action:'contact', op:'add'|'edit'|'del'}` — `시각회원 입력셀`/`이용자 입력셀` 의 A(성명)·B(전화)·C(주소).
  보호자 번호는 B 칸 둘째 줄 `010-…(보호자)`(시트에 원래 쓰던 표기, 열 추가 없음). `deleteRow` 로 삭제.
- **차량 담당** — `vehicles.v1` 에 `driver`(기본 3329 박대리 · 5988 김팀장 · 3439 김주임), `op:'vehicles_driver'`.
- **입력 중 표시** — presence 저장 값을 `{t,e}` 로 바꿔 옛 숫자 값도 읽는다(`presEntry_`). `presenceList`/`presenceEditing`(30초)을 나눠 응답에 `editing` 을 싣고,
  **관리자 닉네임은 editing 에서 뺀다**.
- **월/연 보고** — `GET ?action=admin_month&month=` (배차 줄·차량별·이용자별·관내/장거리·전월 대비·달력 일정·활동기록) ·
  `GET ?action=admin_year&year=` (1~12월, `startYear:2027`). 둘 다 관리자 토큰만.
- `VERSION v17` / `BUILD v17-2026-12-14a`.

### 2) 앱 v29 (`src/core.js`·`src/app.js`·`src/shell.html`·`index.html`)
- **예약 탭** — 하단 `배차|예약|연락처|달력|관리자`. `renderRes()`(전체/관내/장거리 필터, 오늘·내일·D-N 배지, 지난 예약 숨김/보기,
  카드마다 `배차로 넣기`·`수정`·`삭제(두 번)`), `#rSheet` 입력 시트(출발/도착을 치면 구분을 자동으로 다시 칠한다), `#bSheet` 차량 고르기.
- **달력** — `calMarks()` 로 성격 점(연차 초록·출장 파랑·행사 보라)·장거리 주황 점, `calBadge()` 로 날짜 상자 목록에 배지,
  `wxfLoad()`(Open-Meteo `daily=weather_code`, 30분 캐시 `ds.wxf.v1`)로 🌧️/❄️. 고른 날에 `장거리 예약` 목록도 함께.
- **배차** — `busExtras()`: 담당 연차 배지(달력 글에 담당 이름 + 연차/휴가/반차) · `fixedMissing()` 고정 운행 대조 배너 + `한 번에 보충`.
  `driverOf()` 가 `vehicles.v1.driver` 를 먼저 보고 없으면 기본 이름.
- **연락처** — `parseRoster` 가 `010-…(어머니)` 같은 번호를 `guards` 로 나눈다. 카드에 `최근 이용 12/14`·보호자 전화, 상세에 `이름 보호자` 블록과 `최근 배차 5건`
  (`buildRideIndex()` 가 `M.lastRide`·`M.recent` 를 만든다). `+ 이용자 추가`·`수정`·`삭제(두 번)` → `action:'contact'`.
- **관리자 격자** — `renderAdmin()` 재작성: `noticeAdminHtml()` + `admNumsHtml()`(2×2 오늘 요약) + `admGridHtml()`(11개, 가로 스크롤 없음) + `admBodyHtml()`.
  `통계·보고` = `reportHtml()`(월별 보고서·주간 비교·3대 균형·연간 결산) + 기존 `statsHtml()`. `감사 증빙` = `auditAdmHtml()`, `운영` = `opsAdmHtml()`.
- **`.xlsx` 생성기** — `xlsxBytes()`(ZIP 무압축 + 최소 OpenXML, `crc32`·`xBytes`) · `auditSheets()` 5장 · `downloadBytes()`.
- `M.reserves`/`M.resTab` 는 `buildModel` 이 `예약현황` 탭을 `parseReserve` 로 읽어 채운다(탭이 없으면 빈 배열).

### 3) TV 라이트 (`src/tv.html`)
- 다크 팔레트를 **라이트**(`--bg:#F5F7FA`, 흰 카드, 옅은 그림자)로 바꾸고 `theme-color` 도 라이트.
- 배차 줄을 flex 로 `시간 · 이름 · 목적지` 를 **바로 붙여** 배치(오른쪽 끝 정렬 제거), `flex:1 1 0; min-height:3.3rem; max-height:7.4rem` 로 화면 높이를 채운다.
  차량 머리에 담당(`drvOf`) 이름. 반응형(가로/세로/좁은 화면) 규칙 유지.

### 4) 검증
- `tools/gstest.py` **352 0실패**(20번: 예약현황 생성·자동 분류·중복 방지·수정·배차로 넣기·연락처 추가/수정/삭제·차량 담당·입력 중·월/연 보고·권한).
- `sttest/run.py` **1125 0실패**(47번: 예약 탭·달력 점/날씨·담당 연차·고정 운행·입력 중·연락처·관리자 격자·증빙 5장), `parity 35` · `live_urls 19` · `installtest 59` · `tvtest 52` · `build_ui 152`.
- **`tools/xlsxtest.py` 신규 17 0실패** — `xlsxBytes` 로 만든 파일을 `downloads/hn-puls-감사증빙-2026-12.xlsx` 로 저장하고 **openpyxl 로 열어** 5장·머리글·값(총 운행 3·관내 2·장거리 1·이용자별·활동) 확인.
- 실서버(v17): `?action=tabs` 에 `예약현황` 등장, `?action=reserve` 12줄, `vehicles` 에 `driver`, `admin_month`/`admin_year` 응답 확인.
- 실시트: `예약현황` 초기 이관에서 잘못 읽힌 `(수)` 줄을 김석(1/20 09:00 해남평동→광주전대병원)으로 고치고,
  12/16 김광준 · 12/18 김일호 · 12/21 박현자·김세진 · 12/23 강현수 · 1/11 홍영묘·양기호 · 1/14 양기호 · 1/18 정석기 · 1/19 임상옥 을 넣어 **12줄**로 정리.

### 5) 배포 뒤에 잡은 것 (같은 날, 앱만 다시 올림)
- **예약 탭이 비어 보임** — `parseByKind` 에 `reserve` 분기가 없어 예약현황 탭이 `{rows:n}` 으로만 읽혔다. 분기를 넣고, `buildModel` 은 `parseByKind` 가 이미 읽은 배열을 그대로 담게 고쳤다(harness 에 CSV→분류→파서→모델 경로 검사 추가).
- **감사 증빙 활동 칸이 0건** — 시트 활동기록의 시각이 `12-14 06:23`(연도 없음)이라 서버 `admin_month` 가 달로 거르지 못했다. 앱이 `admin_logs`(최근 1,000줄)를 한 번 받아 그 달 것만 골라 `activity` 에 넣는다(`fillMonthActivity`).
- **활동 줄의 직책이 빔** — `admin_logs` 는 `actor`, `admin_month` 는 `who` 로 준다. 둘 다 받게 고쳤다.
- 실제 시트로 만든 증빙 파일: `downloads/hn-puls-감사증빙-2026-12-실데이터.xlsx` (5장 · 30/33/15/16/100행 · openpyxl 로 확인).
- 배포 커밋: `62d9283`(v29 첫 배포) → `b2f31c8`(parseByKind 분기) → `63d29ac`(모델 조립) → `9dfcf55`(활동 채우기·프레임 제거) → `132ddcd`(직책 칸). `sw.js` 캐시 `hn-puls-shell-v20`.

### 6) 알아둘 점
- **편집기 코드와 저장소 `apps-script.gs` 가 한 군데 다르다** — 배포된 편집기에는 초기 이관 파서 첫 판(요일 괄호를 이름으로 읽던 것)이 남아 있고,
  저장소에는 개선판(`reserveNoteParse_`)과 `reserve_reseed` 가 들어 있다. 예약현황은 이미 만들어져 12줄로 정리했으므로 지금 동작에는 차이가 없고,
  **다음에 편집기를 열 때 저장소 파일을 다시 붙이면** 맞춰진다(이번에는 편집기 붙여넣기가 두 번째부터 먹지 않아 첫 배포본이 그대로 남았다).
- 예약현황 줄은 시트에서 날짜순으로 다시 정렬하지 않았다(추가한 순서대로 아래로 붙는다). 앱은 날짜·시간순으로 정렬해 보여 준다.
- TV 관제는 여전히 기기별 1회 비밀번호다(강제 로그아웃 시 5초 내 잠금).


## v28 (2026-12-14 05:0x~) — 휴지통·날짜 시트 관리·과거 검색·차량 관리·해남 날씨·TV 관제 · 달력 없는 달 저장

사용자가 확정한 기능들. 앱 `index.html`(v28) · Apps Script **v16** · 새 화면 `/tv`.

### 1) Apps Script v16 — 새 속성·API
- `vehicles.v1` = `{v:1, list:[{no,color}], updatedAt}` — 기본 3329(1)·5988(2)·3439(3). `GET ?action=vehicles`(직원 가능),
  `POST {action:'admin', op:'vehicles_add|vehicles_update|vehicles_del'}`(관리자만). 마지막 한 대 삭제 금지(`vehicle_last`), 8대까지.
  `vnoteLoad`·`statVehSlots`·`adminStats.veh` 가 이 목록을 따라간다.
- `trash.v1` = `{v:1,seq,list:[{id,at,by,tab,date,veh,time,name,route,memo,restoredAt}]}` 최근 **100건**.
  `applyDispatch` 의 `del` 이 지운 원본을 남기고 응답에 `trash:id` 를 싣는다.
  `GET ?action=admin_trash` · `POST op:'restore_trash'`(관리자만) — 원래 탭(없으면 같은 날짜 탭)에 `add`, 두 번 복구는 `already_restored`.
- `hidePastDateTabs_(force)` — 오늘(KST) 이전 날짜 탭을 스냅샷 확인 후 `hideSheet()`. `sheetProtected_` 로 달력·공휴일·입력셀·사본은 제외.
  `?action=tabs` 에서 **1시간에 한 번**(CacheService `hide.past.v1`) 자동, `GET ?action=admin_hidepast` 는 즉시.
  `tabNames()` 는 **숨긴 탭을 빼고** 돌려준다(read 는 이름으로 찾으므로 숨긴 탭도 읽힌다).
- `GET ?action=admin_sheets` — 탭마다 `{name,hidden,date,dispatch,runs,protected,past}` + `vehicles`.
- `POST op:'sheet_add' {date}` — 그 날짜 탭이 없으면, 그 날짜보다 앞선 **가장 최근 배차 탭을 `copyTo`** 해 이름(`MM/DD`)·제목(`M월  D일  (요일)`)만
  새로 쓰고 `clearDispatchValues_` 로 차량 3칸(B~M) 값만 지운다(서식·2행 병합·비고 O~R 유지). 복사할 탭이 없으면 `buildDispatchSheet_`.
  날짜순 자리(`dispatchInsertIndex_`)로 옮긴다. `POST op:'sheet_del' {tab, confirm}` — 이름 확인 필수, 보호 탭·날짜 없는 탭 거부, 지우기 전 스냅샷.
- `POST op:'trash_clear'`(관리자) — 휴지통을 비운다(`cleared`). 실검증 뒤 테스트 항목 정리에 썼다.
- `GET ?action=admin_search&q=` — 스냅샷 전체 + 열린 날짜 탭에서 이름(`normKey`)·구간(소문자) 검색, 최신 날짜 → 시간순, 최대 200(`limit`).
- `POST op:'cal_del' {tab, confirm}`(관리자) — **빈 달력 탭만** 지운다(날짜 숫자·수식 제외하고 적힌 글이 0). 테스트로 만든 달 정리용.
- **달력 없는 달 저장** — `applyCalendar` 가 탭을 못 찾으면 `calYearMonthFromName_(b.tab)`/`b.year`·`b.month` 로 `ensureCalendarSheet` 를 먼저 돌리고
  `b.tab` 을 새 탭으로 바꿔 그 칸에 저장한다(`created:true` 반환). 방금 만든 탭은 수식이 계산 전이라 `calWeeksFromYM_` 로 자리를 계산하는 fallback 을 뒀다.
- `buildCalendarSheet_` 의 월~금 병합을 **가로(C:G) → 날짜별 세로(2줄+2줄)** 로 바꿨다(실제 12월달력과 같은 모양, 화요일 일정이 월요일 칸에 보이던 문제 제거).
  달력 탭 병합 수 49 → **89**(5주 기준 16×5+9).
- `VERSION v16` / `BUILD v16-2026-12-14a`.

### 2) 앱 v28 (`src/app.js`·`src/shell.html`·`index.html`)
- 헤더 `id="hWx"` — `⛅ 7°` 날씨 배지. `wxLoad` 가 Open-Meteo(해남 34.5735/126.5992)를 10분 캐시(`ds.wx.v1`)로 읽고 WMO 코드→이모지.
  실패해도 배지만 숨는다. `.wx` 는 `white-space:nowrap` 으로 360px 에서도 줄바꿈 없음.
- `vehicles.v1` 을 `loadVehicles()` 로 받아 `VEH.list` 에 두고 `orderVehicles()` 가 모델 차량 순서를 맞춘다(시트에 없는 새 차량도 0건으로 탭에 등장).
  `vcolor()` 가 서버 색을 먼저 본다. `stVehOrder` 도 같은 순서.
- 관리자 세그먼트 9개 + 새 화면: 과거 검색(`src_q`·`srcgo`·`srccsv`), 휴지통(`trres`), 날짜 시트(`sh_date`·`shadd`·`shdel`·`shhide`·`shref`·TV 주소 복사),
  차량 관리(`vn_<no>`·`vcol`·`vnum`·`vdel`·`vn_new`·`vncol`·`vadd`). 모두 관리자 토큰으로만 요청하고 직원은 `forbidden`.
- 달력: 탭이 없는 달이면 `cal_eb` 에 `달력 시트 자동 생성`, 빈 목록 안내도 "저장하면 표준 달력 시트를 만들어 바로 저장".
  `calSend` 가 `tab:''` + `year` 를 보내고, 응답 `created` 면 `loadAll(true)` 후 새 탭으로 다시 읽는다.
- `.seg.admseg button{flex:0 0 auto}` — 9개 구역이 눌려 찌그러지지 않고 가로로 밀린다.

### 3) TV 관제 (`src/tv.html` + `src/core.js` → `tv.html`·`tv/index.html`, `src/build_tv.py`)
- 첫 진입 잠금 → `?action=login`(SHA-256(pw+SALT)) → `localStorage tv.auth.v1` 저장. 이후 바로 열림. `unauthorized` 면 잠금으로 복귀.
- 5초마다 `tabs`→오늘 탭 `read`→`notice`→달력 `read`, 10분마다 `vehicles`·`vnotes`·날씨.
- 상단: 센터명·실시간 시계/날짜·날씨·오늘 연차/일정 pill·긴급 공지 배너.
- 차량 수만큼 컬럼(최대 6). **반응형** — 가로 와이드(landscape)는 차량 수만큼 가로로 꽉 차게, 세로 모니터(portrait)는 1~2단(배지·본문 세로 스크롤), 좁은 화면은 1단. 지난 건 흐린 줄, **지금(40분 이내)·다음** 배차는 큰 카드 + `지금`/`다음` 태그, 하단 연결 상태·마지막 갱신.
- `sw.js` v19 — `/tv` 요청은 서비스워커가 가로채지 않는다(앱 껍데기 폴백 방지).

### 3-1) 사용자 제보 수정 (같은 날 05:4x)
- **날짜가 잘린다** — 해남 날씨 배지가 날짜 줄에 있어 360~400px 에서 `2026년 12월 1…` 로 잘렸다.
  → 배지를 **맨 윗줄(`#topbar`: 접속 중 줄)의 오른쪽 끝**으로 옮기고, `syncTopbar()` 로 접속 중·날씨가 모두 없을 때만 줄을 숨긴다.
  → 400px 이하에서는 `.hdrow` 가 줄바꿈해 **날짜가 첫 줄을 다 쓰고 버튼(‹ › 📄 ＋ ⚙)이 둘째 줄**로 내려간다(날짜 절대 안 잘림).
- **달력 숫자 들쑥날쑥** — `.gd` 를 `justify-content:center` → **`flex-start` + `padding-top:.34rem`** 으로 바꿔 일정·공휴일 글 유무와 상관없이 숫자가 같은 수평선에 놓인다.
  오늘 표시(파란 테두리)·선택(파란 사각형)도 칸 전체가 아니라 **숫자 배지(`.gd .n`)** 에 두어 한 줄이 정돈돼 보인다.
- **TV 1920×1080 캡처** — TV 탭에서 F11(전체화면)+`Ctrl+0` 으로 뷰포트를 정확히 1920×1080 으로 만든 뒤 찍었다:
  `downloads/hn-puls-TV-1920x1080-2026-12-14.png`(1920×1080, 오늘 12/14 데이터 13건).

### 4) 배포
- 앱: `hn-puls/hn-puls.github.io` main **ab51a0d**(Apps Script v16) → **1d69614**(앱 v28·TV·sw v19). `/`·`/tv`·`/tv.html` 200.
- Apps Script: 편집기 코드에 v16 전체를 붙여 넣고 **버전 19** 배포 → `trash_clear` 를 더해 **버전 20** 재배포(05:29, 주소 그대로). `BUILD v16-2026-12-14a` 확인.
- 앱: 다듬기 커밋 **b64744f**(휴지통 날짜 중복·날짜 시트 목록 필터·새 차량칸 폭), **52ab9dd**(trash_clear 문서).

### 5) 검증
- `tools/gstest.py` **321항목 0실패**(12 차량 목록 15, 13 휴지통·복구 11, 14 지난 날짜 숨김 9, 15 날짜 시트 13, 16 과거 검색 7, 17 달력 자동 생성 5, 18 빈 달력 정리 7).
- `sttest/run.py` **1040항목 0실패**(46 날씨·차량·관리자 새 구역 56항목), `parity.py` 35 · `live_urls.py` 19 · `installtest.py` 59(v19) · `build_ui/test.py` 152 · **`tools/tvtest.py` 40 0실패**.
- **실서버(curl, v16)**: `action=vehicles` → 3329·5988·3439 / `admin_trash` → 비어 있음 / `admin_search q=김금숙` → 12/14 2건·12/11 2건(스냅샷) / `admin_sheets` → 탭 11개.
- **실시트 조작(모두 테스트 뒤 원복)**
  - `sheet_add 2026-12-16` → `12/16` 탭 생성(12-14 복사, 배차 값 3칸 비움, 제목 `12월  16일  (수)`, 비고 열은 그대로) → 확인.
  - 그 탭에 `테스트 23:50` 배차 추가 → 삭제(휴지통 `t1`에 원본 저장) → `restore_trash` 로 **B4 에 그대로 복구** → 두 번째 복구 `already_restored` → 다시 삭제(`t2`) → **시트 삭제**(`sheet_del`, 스냅샷 저장)로 원복.
  - `sheet_add 2026-12-13`(지난 날짜) → **표준 뼈대**(`12월  13일  (일)`) → `admin_hidepast` → `hidden:true`, `tabs` 목록에서 빠짐(읽기는 여전히 됨) → `sheet_del` 로 원복.
  - **달력 없는 달**: `POST calendar add year=2027 month=7 day=20 '통합 테스트 일정'` → `27년 07월` 이 그 자리에서 만들어지고 **D열 25행(20일 화요일)** 에 저장, 날짜 줄에 `19 대체공휴일(제헌절)`(공휴일 연동) 확인 → 일정 삭제 → `cal_del` 로 **27년 07월 탭 삭제**(남은 탭 = 원래 11개).
- **반응형·모바일 정돈 (같은 날 추가 요청)**: TV 컬럼은 가로 와이드에서 차량 수(1~6)만큼 가로로 꽉 차고, 세로 모니터(portrait)·좁은 화면에서는 1~2단으로 바뀐다.
  관리자 화면은 `@media (max-width:420px)` 에서 검색·휴지통·날짜 시트·차량 카드가 한 줄에 우겨넣지 않고 줄바꿈되고, 구역 칩은 가로 스크롤·스냅으로 균등하게 보인다. `run.py`·`tvtest.py` 가 이 규칙을 검사한다.
- 🚦 **GitHub Pages 빌드 실패 → 해결**:: 커밋 `b64744f`(20:21 UTC) 이후 Pages 빌드가 `Page build failed` 로 3초 만에 실패하고 `de62f40` 까지 같다.
  사이트는 `1d69614`(v28 첫 배포) 그대로 서비스 중이고, 그 뒤 커밋(휴지통 날짜 중복 제거·날짜 시트 목록 필터·TV 반응형·관리자 모바일 CSS)은 **저장소 main 에는 있으나 아직 라이브가 아니다**.
  짧은 시간에 배포가 여러 번 겹쳐 Pages 빌드 한도(시간당)에 걸린 것으로 보였다. **빈 커밋(`a8efa85`)으로 다시 트리거하니 발행됐고**,
  라이브 `index.html` md5 가 로컬·저장소와 같아졌다(297,553 B). 이후 커밋: `313a1a7`(날씨 배지 이동) → `0490087`(달력 정렬) → `a8efa85`(재빌드 트리거).
  앞으로도 같은 증상이면 10~20분 뒤 빈 커밋 한 번으로 다시 올리면 된다.
- **실브라우저**: 앱 헤더 `2026년 12월 14일 (월) 오늘 ⛅ 5°`(해남 날씨 실값), 관리자 9구역, 휴지통 2건(복구/복구됨), 과거 검색 `김금숙` 4건(12/14·12/11), 날짜 시트 목록·TV 주소, 차량 관리 3대+색 4개.
  스크린샷 `browser/hn-puls-날씨-헤더-…`, `…-관리자-휴지통-…`, `…-과거검색-김금숙-…`, `…-관리자-날짜시트-…`, `…-관리자-차량관리-…`, `browser/hn-puls-TV-관제-…`.
- **TV 라이브**: https://hn-puls.github.io/tv → 잠금 → `대리` 비밀번호(86690005) 한 번 → 3단 컬럼 13건·차량 메모·날씨 `⛅ 5°`·`연결됨 · 5초마다 자동 갱신`.
- 휴지통: 실검증에서 만든 테스트 2건은 `trash_clear` 로 비웠다(현재 0건).
- 유의: `12/10`·`12/11` 탭은 **이미 시트에서 지워져 있었다**(`admin_sheets` 목록에 없음). 스냅샷(12/10 5건·12/11 13건)은 그대로 남아 통계·검색에 나온다 — 이번 숨김 작업에서 숨길 대상이 없었다.
- 주의: `sheet_add` 로 만든 시트의 비고(O~R) 열은 원본 탭의 메모를 **그대로 복사**한다(직원이 전날 탭을 복사해 쓰는 방식). 날짜가 박힌 한 줄 메모(예: `12/14 양관영`)는 손으로 지워야 한다.

## v27 (2026-12-14 04:1x~05:0x) — 달력 시트 규격 통일 · 자동 생성 · 법정공휴일 빨간 숫자

사용자 요청: "달력시트는 니가 자동으로 만들고 규격화 시켜줘 사이즈가 재각각이네 같은규격으로 해주고
빨간날 공휴일 니가 알아서 연동시키고 빨간숫자로 보이게해줘"

### 1) 원인 — 열 너비가 탭마다 달랐다
- `12월달력`·`27년 01월`·`11월달력` 은 A 8px · B(일) 44px · **C(월) 159px** · D~G 106px · H(토) 38px · I 21px · J 66px …
  같은 표인데 탭마다 B/H 폭이 3.71~5.57자로 달랐고, 일·토가 좁은 조각처럼 보였다. 날짜 행 27pt(36px) vs 일정 행 13.5pt(18px) 로
  날짜 줄이 오히려 더 두꺼운 것도 눈에 거슬렸다.
- 날짜 숫자 색은 조건부 서식 1개(`ISNUMBER(SEARCH(" ",B6))` — 칸에 공백이 있으면 빨강)뿐이라
  일요일은 빨강이 아니었고, 공휴일 이름은 수식이 `공휴일` 탭에서 찾아 붙이는 구조였다(이 구조는 그대로 살렸다).

### 2) Apps Script v15 (`apps-script.gs`)
- `CAL_SPEC` 하나로 **모든 달력 탭**의 규격을 맞춘다 — 열: 비고 90 · 일~토 150(7열 동일) · 칸막이 24 · 공지 48 /
  행: 20·36·30·16·32(머리말) · 날짜 행 44 · 일정 행 52 · 글꼴 맑은 고딕.
- `styleCalendarSheet_(sh, year, month)` — 열 너비·행 높이·글꼴·정렬을 맞추고, 날짜 숫자를
  **일요일·공휴일 빨강(#d93025)·토요일 파랑(#1a73e8)·평일 검정**으로 칠한다(굵게 12pt). 적힌 일정 글·수식은 건드리지 않는다.
- `ensureCalendarSheet(year, month)` — 그 달 달력 탭이 없으면 **표준 규격으로 새로 만들고**(5행 머리말 + 주마다 6행:
  날짜 1 + 일정 5), 있으면 규격만 다시 맞춘다. 새 탭 이름은 기존 규칙(`12월달력` / `27년 02월`)이고
  달력 탭 순서(1월 뒤·공휴일 앞)에 끼워 넣는다.
- 새 탭의 날짜 칸은 기존과 같은 수식(`=IF(MONTH(DATE($C$3,$E$3,1)-…+n)<>$E$3,"",DAY(…)&IFERROR(" "&INDEX('공휴일'!$B:$B,MATCH(…))))`)을 쓴다.
- `calEnsure` — 이번 달+다음 달(또는 지정한 한 달). `calAutoEnsure_` 는 **앱이 `?action=tabs` 를 읽을 때 6시간에 한 번**만 돈다.
- `formatAllCalendars()` — 모든 달력 탭 규격 맞추기(편집기·관리자 버튼).
- `installCalendarTrigger()` / `removeCalendarTrigger()` / `calDailyEnsure()` — 매일 한 번 다음 달 준비(트리거).
- HTTP: `GET ?action=cal_ensure&year=&month=`, `POST {action:'calendar', op:'ensure', year, month}` — **관리자 또는 서비스 토큰만**.
- `calWeeksFromYM_` — 날짜 칸이 수식이라 화면값을 못 읽는 경우(방금 만든 탭)에도 주 행을 계산해 색을 칠한다.
- ⚠️ 새 탭은 **열 고정을 하지 않는다**(`setFrozenRows(5)` 만). `setFrozenColumns(1)` 은 제목 병합(A1:H1)을 가로질러
  "병합된 셀의 일부만 포함된 열을 고정할 수 없습니다" 로 거부된다(기존 탭은 예전에 만들어져 B6 고정이 남아 있다).

### 3) 공휴일 탭 최신화 (`공휴일`, 295줄 · 2025-01-01~2039-12-26)
- 2027년을 우주항공청 「2027년 월력요항」(2026-06-29) 기준 **24일**로 맞췄다:
  2/9 `설날연휴` → **대체공휴일(설날)**, `2027-06-07 대체공휴일(현충일)` **삭제**(현충일은 대체 없음),
  `2027-05-01 노동절` · `2027-05-03 대체공휴일(노동절)` · `2027-07-19 대체공휴일(제헌절)` · `2027-12-27 대체공휴일(크리스마스)` 추가,
  `2026-05-01 노동절` 추가.
- 날짜는 **진짜 날짜값**으로 써야 수식의 `MATCH(DATE(...),'공휴일'!A:A,0)` 이 걸린다(`USER_ENTERED` 로 `2027-02-06` 문자열을 넣으면 날짜로 저장됨 — UNFORMATTED 로 확인).

### 4) 앱 v27 (`src/core.js`·`src/app.js`·`src/shell.html`, `sw.js` 캐시 **v18**)
- `HOLIDAYS` 내장 목록(2025~2027, Apps Script `CAL_HOLIDAYS` 와 같은 내용) → `buildModel` 이 시트 `공휴일` 위에 얹는다
  (같은 날짜는 시트가 이긴다). 시트를 못 읽어도 색이 맞는다.
- 달력 칸: 일요일 `sun` · 공휴일 `hday`(빨강) · 토요일 `sat`(파랑) 클래스. 공휴일 이름은 괄호를 줄여 `대체공휴일` 처럼 표시(`holShort`).
  날짜를 고르면 아래 상자 제목에 `12월 25일 (금) · 크리스마스` 처럼 공휴일 이름이 붙는다.
- 관리자 화면 다섯 번째 구역 **`달력 시트`** — 이번 달·다음 달 탭 이름과 `📅 다음 달 시트 만들기 / 규격 맞추기` 버튼.
  결과는 `준비했습니다 · 12월달력 규격 맞춤 · 27년 01월 규격 맞춤` 처럼 그대로 보여 준다.

### 5) 배포
- 앱: `hn-puls/hn-puls.github.io` main **a519f38** (index.html·sw v18·apps-script.gs·README).
- Apps Script: 편집기 코드에 v15 블록 반영 → **버전 17**(동결 오류) → **버전 18** 배포(주소 그대로).
  편집기 내용은 저장소 파일과 **주석 몇 자만 다르다**(이전에 붙여 넣은 원본과 저장소 사본의 차이 — 코드·동작은 같다).
- `27년 02월` 탭을 **만들어 그대로 두었다**(2/6~9 설 연휴·대체공휴일 빨간 숫자 확인).

### 6) 검증 (전부 0실패)
- `tools/gstest.py` **260항목**(10·11번 새로 추가: 새 탭 생성·규격·병합 49개·날짜 수식·색 6항목·순서·기존 탭 보존·HTTP 권한).
- `sttest/run.py` **983항목**(공휴일 빨간 숫자 6항목, 2027 설 연휴·관리자 달력 시트 9항목, 캐시 v18), `parity.py` 35 · `live_urls.py` 19 · `installtest.py` 59 · `build_ui/test.py` 152.
- 실서버(curl): `?action=cal_ensure&year=2027&month=2` → `{created:true, tab:'27년 02월', style:{red:7, blue:3}}`.
- 실시트(xlsx export): 5개 달력 탭의 열 너비(A 90·B~H 150·I 24·J 48)·행 높이(2=36·3=30·5=32·날짜 44·일정 52)가 **같음**,
  `27년 01월` F6(1일)=빨강 `FFD93025`, `27년 02월` 2/6·2/7·2/8·2/9 빨강 · 토요일 파랑.
- 실브라우저: 시트 `27년 02월`·`12월달력` 스크린샷, 앱 달력 2026-12(25 크리스마스 빨강)·2027-01(1 신정)·2027-02(6~9 빨강) 스크린샷,
  관리자 `달력 시트` 버튼 실행 → `준비했습니다 · 12월달력 규격 맞춤 · 27년 01월 규격 맞춤`.

### 7) 못 한 것 / 다음에
- **시간 기반 트리거는 설치하지 못했다** — 편집기에서 `installCalendarTrigger()` 를 실행하면 나(chan19850228@gmail.com)의
  2단계 인증 승인(휴대전화 예/숫자 탭)이 필요해 사용자 승인 없이는 넘어갈 수 없었다. 대신 앱이 탭 목록을 읽을 때
  6시간에 한 번 `calAutoEnsure_` 가 이번 달·다음 달을 준비하므로, 앱을 한 번이라도 열면 다음 달은 자동으로 채워진다.
  트리거까지 원하면 편집기에서 그 함수를 한 번 실행하고 폰에서 승인하면 된다.
- 작업 중 `익명의 수달` 이 시트를 함께 편집하고 있었고 `12월달력` 첫 주에 빈 행 1개가 끼어들어(11행) 날짜 행이 6·12·18·24·30 으로 밀렸다.
  규격 맞추기는 그때마다 지금 배치를 읽어 칠하므로 다시 실행해 맞춰 두었다(내용은 그대로).
- 기존 탭의 **병합 모양**(공지 3묶음이 주마다 높이가 다름)은 손대지 않았다 — 일정 글이 들어 있는 칸이라 함부로 다시 묶지 않았다.

## v26 (2026-12-13 14:3x~14:5x) — 통계에 이용객별 차량(3329·5988·3439) 탑승 횟수

사용자 요청: "이용자가 몇번사용한것도 좋은데 3329를 몇번탔는지 이런것도 넣어줘".
관리자 `통계` 의 이용객별 목록에 이름마다 **3329·5988·3439를 각각 몇 번 탔는지**를 붙였다.

### 1) Apps Script v14 (배포 **버전 16**, BUILD `v14-2026-12-13a`)
- `admin_stats` 의 `people` 이 `[이름, 총횟수, {"3329":n,"5988":n,"3439":n}]` 로 차량별 횟수를 함께 준다.
- 스냅샷(`stats.snap.v1.*`)의 차량 칸에서 그대로 세므로 **예전 스냅샷도 그대로 집계**된다(새 속성 없음).
- `statVehSlots()` — 차량 3대는 0이어도 칸을 늘 만들어 내려준다(CSV 열이 흔들리지 않게).

### 2) 앱 v26 (`src/app.js`, `src/shell.html`)
- 이용객 행: 첫 줄 `이름 … 5회`, 둘째 줄에 작은 배지 `●3329 2  ●5988 2  ●3439 1`(차량 점 색은 차량 탭과 같다).
  **0회 차량은 배지에서 뺀다**. CSS `.prow .ph`·`.pveh`·`.pveh .pv`.
- `엑셀(CSV) 받기`: `이름, 총 횟수, 3329, 5988, 3439` 열.
- `요약 복사`: `박찬영 5회 (3329 2·5988 2·3439 1)` 처럼 차량별 횟수까지.
- 겸사 고침: 이름 검색이 글자마다 화면 전체를 다시 그려 **한 글자만 쳐지고 포커스가 끊기던 문제** —
  이제 `#st_plist` 카드만 다시 그린다(`statsPeopleHtml`/`paintStatsPeople`).

### 3) 배포
- 앱: `hn-puls/hn-puls.github.io` main **292ccff**(v26) → **9d2130a**(검색 수정). `sw.js` 캐시 **hn-puls-shell-v17**.
- Apps Script 편집기 코드 = 저장소 `apps-script.gs` → **새 버전(16) 배포**, 주소 그대로.

### 4) 검증 (전부 0실패)
- `sttest/run.py` **958항목**(차량 배지·0회 생략·CSV 열·요약·검색 카드 6항목 추가), `gstest.py` **221**(이용객별 차량 집계 5항목), `parity.py` 35 · `live_urls.py` 19 · `installtest.py` 59 · `build_ui/test.py` 152.
- **실서버(curl)**: `?action=admin_stats&month=2026-12` → 총 31건(3329 13·5988 10·3439 8), 13명, 3일치(12/10·12/11·12-14).
  시트 3개 탭을 `?action=read` 로 직접 읽어 센 값과 **차량·이용객별로 완전 일치**(불일치 0).
- **실브라우저(라이브)**: 관리자 → 통계에서 배지 표시, 이름 검색 `박일수` 3글자 정상 입력·`4회 (3329 3·5988 1)`,
  `엑셀(CSV) 받기` → `downloads/hn-puls-통계-202612-2.csv`(BOM·`박찬영,5,2,2,1`), `요약 복사` 문구 확인.
  스크린샷 `downloads/hn-puls-통계-차량별-탑승횟수-2026-12-13.png`, `downloads/hn-puls-통계-검색-박일수-차량배지-2026-12-13.png`.


## v22 (2026-12-13 13:0x~13:4x) — 관리자 계정 관리: 직책 수여 · 직책 변경 · 비밀번호 변경 · 삭제

사용자 요청: "관리자모드에서 직책수여하고 직책변경, 비밀번호 변경 가능하게 구성 화면 만들어줘".
계정(직책 이름·비밀번호)을 **서버(Apps Script 스크립트 속성 `accounts.v1`)로 옮기고**, 관리자 화면 세 번째
구역 `계정 관리` 에서 수여·이름 변경·비밀번호 변경·삭제를 하게 했다. 앱 파일에서 직책·해시 표(`PASS_ROLES`)를 지웠다.

### 1) `apps-script.gs` v9 (`BUILD v9-2026-12-13a`)
- `accounts.v1` = `{"seq":n,"list":[{id, role, hash, auth, isAdmin, updatedAt}]}`.
  `authOk` = 계정의 `auth` 또는 **서비스 토큰**(`service.v1`) / `adminOk` = `isAdmin` 계정의 `auth` 만.
  계정이 비어 있을 때(이전 직후)만 옛 `auth.v1`·`admin.v1` 로 넘어가는 안전판을 뒀다.
- `GET ?action=login&auth=…` → `{ok, role, isAdmin}` | `{ok:false, error:'invalid_password'}` (로그인은 토큰 없이 부르는 유일한 문).
- `GET ?action=admin_logs` → 활동기록·접속기록 + `roles`(직원 직책) + `accounts`(id·직책·isAdmin·updatedAt, **해시·토큰 없음**) + `me`.
- `POST {action:'admin', op: admin_account_add|rename|password|delete, id, role, newAuth, hash}` — **관리자 토큰만**(직원·서비스 토큰은 `forbidden`).
  검증: 직책 12자·중복 불가·`'관리자'` 불가, 새 비밀번호 6자 이상(앱이 SHA-256 두 개로 만들어 보낸다)·다른 계정과 중복 불가,
  관리자 계정은 이름 변경·삭제 불가(`admin_locked`). 모든 변경은 시트 `활동기록` 에 `계정 추가/변경/삭제` 로 남는다(12-14 탭은 그대로).
- 접속 기록(access)은 `[시각, '직책']` 으로 적고(옛 `[시각, 번호]` 도 읽는다), **그 토큰의 계정 직책과 같은 이름만** 기록한다.
- 편집기 전용: `setupAccounts(rows)` · `setupFromSeed()`(스크립트 속성 `seed.pw.v1` 의 `직책=비밀번호` 로 한 번에 심고 그 속성을 지운다) ·
  `resetAccounts()` · `checkAccounts()` · `setServiceTokens()`.

### 2) `src/app.js` — 로그인·계정 관리
- `PASS_ROLES`·`roleOf`·`hasRoles` 삭제. `AUTH_V=5`, 저장 모양 `{v:5, hash, nick:<서버가 준 직책>, auth}`.
  `tryUnlock()` 은 `hash=SHA-256(pw)`·`auth=SHA-256(pw+AUTH_SALT)` 를 만들어 `?action=login` 에 묻고,
  `invalid_password` 면 `비밀번호가 맞지 않습니다`, 응답이 없으면 `서버에 연결하지 못했습니다` (확인 중… 표시).
- 관리자 화면 세그먼트 **작업 이력 | 접속 로그 | 계정 관리**. `ADM.roles`·`ADM.accounts` 는 `admin_logs` 응답에서 온다
  → 새 직책을 수여하면 **작업 이력 필터·접속 로그 카드·계정 목록에 바로** 나타난다.
- `계정 관리`: `+ 새 직책 수여`(직책명+비밀번호), 카드마다 `직책 변경`/`비번 변경`/`삭제`(두 번 눌러야 삭제), 맨 아래 `관리자 비밀번호 변경`(새 비밀번호 2칸).
  저장은 `POST action:'admin'`(postScript) → 응답의 `accounts`·`roles` 로 목록을 즉시 갱신하고 `loadAdmin()`.
  관리자 본인 비밀번호를 바꾸면 그 자리에서 `reloginNow()` — 저장을 지우고 잠금 화면("새 비밀번호로 다시 로그인").
- 시트가 열려 있으면 폴링을 멈추도록 `acctSheet` 를 `anySheetVisible()/closeSheets()` 에 넣었다.

### 3) 배포·이전
- 앱: `hn-puls/hn-puls.github.io` main **0921365**(v22) → **0d49bfe**(setupFromSeed) → **84133e6**(시트 라벨·sw v13). `sw.js` 캐시 **hn-puls-shell-v13**.
- Apps Script: 편집기 코드 = 저장소 `apps-script.gs`(끝줄 바꿈 하나 차이) → **버전 12** 배포(주소 그대로).
- 스크립트 속성: `accounts.v1`(처음엔 관리자 1개만 심고, 나머지 6직책은 **앱의 계정 관리 화면으로** 수여) · `service.v1`(새 서비스 토큰) · `auth.v1`·`admin.v1` 은 그대로 둠(안전판).
- 미니앱 백엔드 `work/app/app.py` `DEFAULT_AUTH` 맨 앞에 서비스 토큰 추가 → `mini-app update`(api/load 200).
- README 갱신: 로그인 절·계정 관리 절·서버 인증 절.

### 4) 검증
- `sttest/run.py` **814항목 0실패**(15번을 서버 로그인으로 재작성, 37번 계정 관리 57항목 신규: 수여/이름변경/비번변경/삭제/관리자 보호/두 번 눌러 삭제/바꾸면 잠금).
- `gstest.py` **153 0실패**(9번 계정 관리 30항목: forbidden·중복·관리자 보호·옛 토큰 즉시 죽음·계정 목록에 해시 없음·서비스 토큰은 읽기만).
- `parity.py` 35 · `live_urls.py` 19 · `installtest.py` 59 · `build_ui/test.py` 152 0실패.
- **실서버(curl)**: 7개 비밀번호 `?action=login` → 각 직책(관리자만 isAdmin), 틀린 비밀번호 `invalid_password`,
  서비스 토큰 `tabs` ok · `admin_logs` forbidden, 계정 삭제 뒤 그 비밀번호 `invalid_password`.
- **실브라우저(라이브)**: 관리자 로그인 → 계정 관리에서 6직책 수여(센터장…위주임, 기존 비밀번호 그대로 → 기존 기기 그대로 열림),
  테스트주임/86699999 수여 → 로그인 확인 → `임시주임` 으로 이름 변경(같은 비번으로 그 이름) → 비번 86698888 로 변경(옛 비번 거부·새 비번 통과) →
  삭제(두 번 눌러) → 로그인 차단·목록 6직책 복구. 관리자 탭은 직원에게 없음, 대리(86690005) 로그인 정상.
  스크린샷 `browser/hn-puls-계정관리-2026-12-13-…`, `…-새직책-시트-…`, `…-직책변경-시트-…`, `…-비번변경-시트-…`, `…-삭제확인-시트-…`.

### 5) 알아둘 점
- 계정을 잃어버리면(속성 삭제 등) 편집기에서 `seed.pw.v1` 을 넣고 `setupFromSeed()`, 또는 `setupAccounts([[auth,직책,hash],…])`.
- 관리자 비밀번호를 잊으면 같은 방법(스크립트 속성 `accounts.v1` 직접 수정) 말고는 복구 문이 없다 — 설계상 의도.
- 잠금은 이제 **서버 판정**이라 처음 로그인에는 네트워크가 필요하다(이미 로그인한 기기는 오프라인에서도 캐시로 열린다).


## v21 (2026-12-13 12:5x) — 관리자 화면에 '지금 접속 중인 직원' 표시

사용자 요청: "관리자 전용에서는 누가 지금접속중인지 보여줘". 관리자로 로그인했을 때만 보이는 화면에
**지금 앱을 열어 둔 직원**이 뜨게 했다. 스텔스(관리자는 어디에도 안 남는다)는 그대로다.

### 1) `src/app.js`
- `presenceTick()` — 관리자도 5초마다 목록을 읽는다. 단 **관리자용 주소(`presenceAdminUrl()`)에는 `nick` 을 싣지 않는다** →
  서버(`presencePing`)가 관리자 토큰이면 `presenceList()` 만 돌려주므로 목록에 관리자가 더해지지 않는다.
  응답에 `관리자` 가 섞여 와도 앱이 한 번 더 걸러 낸다. 화면이 가려지면 읽지 않고, 돌아오면(visibilitychange) 바로 한 번 읽는다.
- `renderPresence()` 관리자 분기 — 상단 줄을 `● 접속 중 N` + `[🛡 관리자]` 배지 + 직원 이름 칩으로 그린다(초록 점).
  그리고 관리자 화면이 열려 있으면 `paintAdmPres()` 로 그 요약 줄만 갱신한다(전체를 다시 그리면 스크롤이 튄다).
- `admPresHtml()` / `paintAdmPres()` — 관리자 화면 맨 위 `#admPres`: `● 지금 접속 중 N  대리  김주임`,
  아무도 없으면 `지금 접속 중인 직원 없음`.
- `renderAdmin()` — 관리자 막대 바로 아래에 `#admPres` 를 넣는다(작업 이력·접속 로그 두 구역 모두 맨 위).
- `setTab('admin')` — 들어올 때 `presenceTick()` 으로 목록부터 새로 읽은 뒤 `loadAdmin()`.

### 2) `src/shell.html`
- CSS `.admpres`(카드 한 줄·가로 스크롤)·`.admpres .pdot`(초록/회색 off)·`.admpk`/`.admpn`/`.admpv`.

### 3) 배포
- `sw.js` 캐시 **hn-puls-shell-v11**. `hn-puls/hn-puls.github.io` main **8d371d9**.
- 라이브 `index.html` sha256 `d95fbbd8…b2bf` 로컬=라이브, `sw.js` 도 v11 확인.

### 4) 검증 (전부 0실패)
- `sttest/run.py` **747항목**(36번 관리자 구역을 새 동작으로 교체·추가: 관리자는 닉네임 없이 읽기 1회, 5초마다 재읽기,
  상단 '접속 중 2'+직원 칩, 서버가 `관리자` 를 섞어 보내도 걸러 냄, 관리자 화면 맨 위 요약·없음 문구, 접속 로그는 그대로).
- `parity.py` 35 · `live_urls.py` 19 · `gstest.py` 121 · `installtest.py` 59(v11) 0실패.
- **실서버 curl**: 직원 토큰 `?action=presence&nick=대리` → `online:['대리']`,
  관리자 토큰 `?action=presence&auth=…` → `{"ok":true,"admin":true,"online":['대리']}` (관리자 없음).
  관리자 세션이 2분 가까이 폴링한 뒤에도 `admin_logs.access` 에 `관리자` 0건(대리·김주임 4건 그대로).
- **실브라우저(라이브)**: 대리(86690005) 접속 중에 관리자(!86693062)로 로그인 →
  상단 `● 접속 중 1 [🛡 관리자] 대리`, 관리자 탭 맨 위 `● 지금 접속 중 1 대리`, 접속 로그 카드 6개(관리자 없음).
  관리자 로그아웃 뒤 직원 화면은 `접속 중 1 · 대리(나)` — 관리자가 섮이지 않는다.
  스크린샷 `downloads/hn-puls-관리자-상단-접속중-2026-12-13.png`, `…-관리자-탭-지금접속중-…png`,
  `…-관리자-접속로그-관리자없음-…png`, `…-직원-관리자안보임-…png`.

## v20 (2026-12-13 12:4x) — 관리자 계정(!86693062) · 작업 이력 · 직원별 접속 로그

사용자 요청으로 **관리자 전용 계정**과 **관리자 화면(작업 이력 · 접속 로그)** 을 웹앱·Apps Script 양쪽에 넣었다.
직원 화면에는 관리자의 존재가 전혀 드러나지 않는다(스텔스).

### 1) `src/app.js` — 관리자 역할
- `PASS_ROLES` 에 관리자 1차 해시 `98eb85cf…e817` → `'관리자'` 추가(이제 7종: 직책 6 + 관리자 1). 평문은 코드·저장소에 없다.
- `isAdmin()`(= `roleNow()==='관리자'`) 로만 열리는 것을 구분. `AUTH_V=4` 그대로(관리자도 같은 저장 모양).
- **스텔스**: 관리자면 `presenceTick()` 이 아예 요청을 보내지 않고, 상단 줄은 `🛡 관리자 · 관리자 모드` 한 칩만 그린다(`renderPresence`).
- 하단 탭바에 `관리자` 탭(`#tabAdmin`) — `renderTabs()` 가 `isAdmin()` 일 때만 보인다. `setTab('admin')` 도 직원이면 `bus` 로 되돌린다.
- 관리자 화면(`renderAdmin`, `#pAdmin`) 두 구역: ① 작업 이력(전체/직책별 필터) ② 접속 로그(아이디 6개 카드 → 누르면 날짜·시:분:초 펼침).
  자료는 `?action=admin_logs` 로만 받고, 관리자 토큰으로 요청한다(`loadAdmin`).
- **직원 접속 기록**: `accessPing()` — 로그인 직후(`startApp`)와 포그라운드 복귀(`visibilitychange`)에 `?action=access&role=<직책>` 한 번, 앱에서도 170초 디바운스. 관리자는 보내지 않는다.
- 로그아웃/인증 거부 시 `S.tab='bus'`, `ADM` 초기화, 관리자 탭·화면 숨김.
- `renderNick()`: 관리자면 `관리자 · 이 화면은 직원에게 보이지 않습니다`.

### 2) `src/shell.html`
- 탭바에 관리자 탭(방패 아이콘) 추가 — `hidden` 으로 시작.
- `<section id="pAdmin" class="page" hidden>` 추가. 접속 줄에 `id="presLb"`·`id="presDot"` 를 주어 관리자일 때 문구·점 색만 바꾼다.
- CSS: `.pchip.admin`·`.pdot.adm`·`.adminbar/.adminmask/.admnote`·`.seg.admseg`·`.fchips`·`.arow/.arhd/.abadge(add|edit|del)/.aw/.ad`·`.acard/.atimes/.atime/.acnone`.
- 잠금 입력칸 `inputmode="numeric"` → `"text"` (관리자 비밀번호가 `!` 로 시작해 숫자 키패드로는 넣을 수 없다).

### 3) `apps-script.gs` — v8 (`BUILD v8-2026-12-13a`)
- `admin.v1`(`{"tokens":[…]}`) + `adminTokens()/adminOk()/setAdminTokens()`. 관리자 토큰은 `auth.v1` 에도 넣는다.
- `doGet` 에 `?action=access&role=`·`?action=admin_logs` 추가. `admin_logs` 는 관리자 토큰이 아니면 `{"ok":false,"error":"forbidden"}`.
- **presence 스텔스**: `presencePing(nick, tok)` — 관리자 토큰이면 목록을 그대로만 돌려주고, `presenceUpdate` 는 닉네임 `관리자` 도 무시한다.
- **접속 기록**: `accessPing()` — 직책 6개만, 같은 직책 3분 디바운스, `access.log.v1.<n>` 조각(각 6,000자, 속성 값 9KB 한도 회피) + `access.log.v1.meta` `{"n":…}`, 최근 1,000건 유지. 관리자 토큰은 `{logged:false, admin:true}`.
- **관리자 화면 자료**: `adminLogs(limit)` — 시트 `활동기록` 최근 400줄(최신순) + 접속 기록(최신순) + 직책 목록.
- 달력 일정 추가·수정·삭제는 v5부터 이미 `활동기록`(`일정 추가/수정/삭제`)에 남는다 — 그대로 확인.

### 4) 배포 (2026-12-13 12:43~12:49)
- 스크립트 속성: `auth.v1` = 기존 6개 + 관리자 토큰 `832b942f…8cd3`(총 7개), `admin.v1` = `{"tokens":["832b942f…8cd3"]}`.
- Apps Script **버전 10** 새 버전 배포(주소 그대로 `…/AKfycbzMhKY…/exec`, 액세스 모든 사용자). 편집기 코드는 저장소 `apps-script.gs` 와 글자 수 34,541자까지 동일.
- `hn-puls/hn-puls.github.io` main: **f58f59a**(관리자 계정+화면+Apps Script v8+sw v10) → **fba5d41**(활동기록 시각 한 자리 시 표기 보정). 라이브 `index.html` sha256 로컬=라이브(`3e7b2606…4805`).
- 관리자 비밀번호는 코드·저장소·README 어디에도 없다. `src/build.py` 가 빌드 때 평문·관리자 토큰이 `index.html` 에 들어가면 중단한다.

### 5) 검증
- `sttest/run.py` **735항목 0실패**(36번 관리자 26항목 신규: 직원에게 탭·화면 없음, 강제 진입 차단, 접속 기록 전송·3분 디바운스, 관리자 로그인·presence 0건·관리자 화면 두 구역·필터·접속 타임·forbidden·로그아웃 정리).
- `gstest.py` **121 0실패**(v8·access·admin_logs·presence 스텔스·디바운스·1,000건 유지·조각 크기 9KB 미만).
- `parity.py` 35 · `live_urls.py` 19 · `installtest.py` 59(v10) · `build_ui/test.py` 152 0실패.
- **curl(실서버 v8)**: 직원 토큰 `?action=admin_logs` → `{"ok":false,"error":"forbidden"}` · 기본 GET → `version:"v8"`, `actions:[…,"access","admin_logs"]` · 관리자 `?action=presence&nick=관리자` → `{"ok":true,"admin":true,"online":[]}` · 관리자 `?action=access` → `{logged:false,admin:true}` · 직원 `access 대리` → `{logged:true,count:1}`, 같은 직책 즉시 재요청 → `{logged:false,debounced:true}`, `김주임` → `{logged:true,count:2}` · `admin_logs` → 활동기록 32건(시트의 실제 이력, `일정 삭제/일정 추가` 포함) + 접속 2건(최신순, 관리자 없음).
- **실브라우저(라이브)**: ① 대리(86690005) → 하단 탭 3개(관리자 탭 없음), 상단 `접속 중 1 · 대리(나)` ② 관리자(!86693062) → 환영 인사, 상단 `● 관리자 모드 [🛡 관리자]`, 하단 탭 4개 ③ 관리자 화면 — 작업 이력 32건(추가/수정/삭제 배지·작성자·시각·탭·내용, 직원별 필터 7개), 접속 로그 6개 카드(대리 `최근 12-13 12:44 · 총 1회` → 펼치면 `12:44:08`) ④ 다시 대리로 들어가 새로고침하자(index 로드) 서버 접속 기록에 `12:49:18 대리` 추가. 스크린샷 `downloads/hn-puls-관리자-*.png` 4장.
- 참고(내 변경과 무관): `build_ui/api_test.py` 의 `최신 순` 1건 실패 — 시트 `활동기록` 에 `2026-12-13 9:32:08` 처럼 시(hour)가 한 자리인 줄이 있어 문자열 비교가 어긋난다(그 줄은 이번 작업 전에 이미 있던 행). 실패 1건은 이 때문이고 미니앱 코드는 건드리지 않았다.

## v19 (2026-12-13 12:1x) — 검색엔진 차단 · Apps Script 서버 인증(auth)

사용자 승인("ㅇㅇ", 구글 시트는 절대 건드리지 말 것)으로 **검색엔진 노출 차단**과 **Apps Script 서버 인증**을 적용·배포했다.

### 1) 검색엔진 차단
- 저장소 루트 `robots.txt` = `User-agent: *` / `Disallow: /` (라이브 200 `text/plain`).
- `src/shell.html` head 에 `<meta name="robots" content="noindex, nofollow">`, `src/install.html` 도 `noindex` → **`noindex, nofollow`** 로 바꿈.
  빌드 결과 `index.html`·`install.html`·`install/index.html` 세 곳 모두 들어간다(라이브 바이트 일치 확인).

### 2) Apps Script v7 — `auth` 검증 (`apps-script.gs`)
- 모든 GET(`tabs`·`read`·`presence`·기본 정보)과 POST(`dispatch`·`calendar`)가 `auth` 를 요구한다.
  `auth = SHA-256(직책 비밀번호 원문 + ':hn-puls-auth-2026')` — 앱이 로그인할 때 만든다. `AUTH_SALT` 는 **공개 상수**다(비밀번호는 없다).
- 허용 목록은 **스크립트 속성** `auth.v1` = `{"tokens":[<64 hex>×6]}` 에만 둔다. 편집기 전용 `setAuthTokens(list)` / `authTokens()` 로 읽고 쓴다.
  웹 앱 주소로는 이 목록을 바꿀 수 없다(HTTP 로 여는 문은 두지 않았다).
- 없거나 틀리면 `{"ok":false,"error":"unauthorized"}` 이고 **시트를 열지도 않는다**(`SpreadsheetApp.openById` 앞에서 거른다).
- `VERSION='v7'`, `BUILD='v7-2026-12-13a'`, 기본 GET 에 `auth:true` 표시.
- 배포: 배포 관리 → 편집 → **새 버전(버전 9)** → 주소 그대로(`AKfycbz…/exec`) 유지. (전파 지연으로 1~2분 섞였다가 v7 로 통일)
- **토큰 심는 법**(다음에 비밀번호를 바꿀 때): 편집기에서
  `setAuthTokens([sha256('새번호' + ':hn-puls-auth-2026'), …])` 를 한 번 실행. 앱 소스의 `PASS_ROLES`, 미니앱 `app.py` 의 `DEFAULT_AUTH` 도 같이 고친다.

### 3) 웹앱 `src/app.js` — v:4 · 모든 요청에 auth
- `AUTH_SALT=':hn-puls-auth-2026'`, `AUTH_V=4`. 로그인하면 `{v:4, hash, nick, auth}` 를 `ds.auth.v1` 에 저장(비밀번호 원문은 저장하지 않는다).
  `authToken()` 이 비었거나 `v!==4` 면 잠금(v:1·v:2·v:3 기기는 한 번 재로그인).
- `scriptGet`·`presenceUrl` 은 `&auth=`, `postScript` 는 본문에 `auth` 를 싣는다.
- **로그인 전에는 시트·스크립트에 아무것도 보내지 않는다**: `scriptGet`/`fetchTab`/`fetchTabNames` 가 토큰 없으면 네트워크로 나가지 않고, `postScript` 는 `denied`.
- 응답이 `{ok:false, error:'unauthorized'}` 면 `authLost()` — 저장된 인증을 지우고 폴링·접속 알림을 멈추고 **잠금 화면**으로("다시 로그인해 주세요"). 쓰기 중 거부되면 화면도 시트 그대로 되돌린다.
- `sw.js` 캐시 **v9**.

### 4) 피클 미니앱 `work/app/app.py`
- `gs_auth()` 로 지금 토큰을 골라 `script_get`(tabs·read)·`script_presence`·`script_post` 에 `auth` 를 싣는다.
- 토큰 6개를 `DEFAULT_AUTH`(쉼표)로 두고, 서버가 `unauthorized` 로 답하면 **다음 토큰으로 자동 전환**(직책 비밀번호 하나가 바뀌어도 나머지로 계속 동작). `GS_AUTH` 환경변수로 덮어쓸 수 있다.
  백엔드는 비밀번호 원문을 갖지 않는다. 이 파일은 공개되지 않으므로 2차 해시를 두어도 되지만, **평문 비밀번호는 여기에도 없다**.
- `mini-app update` → 백엔드 2파일(`app.py`·`sheetparse.py`) 올라감.

### 5) 검증 (전부 0실패)
- `sttest/run.py` **697항목**(15번 v:4·토큰 저장·v:3 재잠금 6항목, **35번 서버 인증 33항목** 신규 — 모든 요청의 `auth`, POST 본문 auth, 로그인 전 요청 0건, unauthorized→잠금/재로그인, 쓰기 거부 시 되돌림).
- `parity.py` 35 · `live_urls.py` 19 · `gstest.py` **102**(인증 11항목 신규: auth 없는/틀린 GET·POST·presence → unauthorized, 인증 실패는 시트를 안 건드림, 코드에 토큰 없음) · `installtest.py` 59 · `build_ui/test.py` 152 · `build_ui/api_test.py` OK.
- curl: `?action=tabs` auth 없음/틀림 → `{"ok":false,"error":"unauthorized"}`, `?action=read&tab=12-14` auth 없음 → unauthorized, 정상 토큰 → CSV/탭목록. POST(no auth/틀린 auth) → unauthorized, 정상 토큰 → `tab not found`·`vehicle empty`·`text empty`(쓰기 없음).
- 라이브: `https://hn-puls.github.io/robots.txt` 200 `Disallow: /`, 세 페이지 모두 `noindex, nofollow`, `index.html`·`sw.js`(v9)·`install*`·`robots.txt` sha256 로컬=라이브.
- 실브라우저(배포본): v:3 기기라 **잠금 화면** → `86690005` → `대리 님, 환영합니다` · 맨 위 `접속 중 1 · 대리(나)` · 12/14 `전체 13건 · 3329 7 · 5988 5 · 3439 1` · 달력 12월 일정 정상 · 새로고침해도 자동 로그인. 스크린샷 `browser/hn-puls-auth-live-2026-12-13-2026-12-13-121038.png`.
- 미니앱: `api/load` 200(2.7초) · `api/load?mode=cal` 200 · `api/presence` → `gs:true, online:[대리, 미니앱]`(백엔드가 인증해 스크립트에 닿음) · `POST api/calendar`(없는 일정 del) → `note:\"entry not found (already gone)\"`, 12/14 13건 그대로.

### 6) 남은 것 / 알아둘 점
- 시트 공유 설정·시트 내용은 **전혀 건드리지 않았다**(활동기록도 새로 쓰지 않음 — 검증은 모두 거부 경로).
- 구버전(v:3·v8 캐시) 기기는 앱을 다시 열면 새 껍데기(v9)를 받아 **한 번만** 직책 비밀번호를 넣으면 된다. 그 전까지는 시트 읽기가 gviz 로 넘어가 보이긴 하고, 쓰기는 `unauthorized` 로 거부된다.
- 잠금 해시(`PASS_ROLES`)는 여전히 공개 파일에 있고 8자리 숫자라 **오프라인 대입으로 알아낼 수 있는 여지**가 있다. 이번 2차 해시는 '주소를 아는 사람이 API 를 직접 두드리는 것'을 막는 층이고, 그 위의 보호는 비밀번호 길이/복잡도에 달려 있다.
- 시트 자체는 여전히 "링크가 있는 사용자" 공개다(앱 잠금·robots 는 시트를 감추지 않는다).

---

## v18 (2026-12-13 11:4x) — 달력에서 배차 표시 제거 · 일정 입력 시트의 설명·라벨·예시 제거

사용자 요청(2026-12-13, 스크린샷 2장 + 빨간 X): ① 달력 날짜 칸의 **배차 파란 점**과 달력 아래 상자의 **배차 13건 · 3329 7 · … 목록**을 없애고 일정/연차만 보이게 ② 일정 시트의 **저장 설명 문구**·**「내용」라벨**·**예시(placeholder)** 삭제.

### 1) `src/app.js` — `renderCal()`
- 날짜 칸: `hasBus`(배차 있음) 를 아예 읽지 않는다. 표시는 `<i class="s">`(일정 회색 점) + 공휴일/일정 앞 5글자만. 이제 배차 있는 날(12/14 등)은 숫자만 남는다.
- 날짜 아래 상자: 배차 건수 줄(`배차 N건 · 차량별`)·배차 6줄 목록·`배차표 열기` 버튼·`배차표가 없는 날입니다` 를 모두 삭제. 일정이 있으면 `일정 · 연차 N` + 목록, 없으면 `적힌 일정·연차가 없습니다.`(달력 탭이 없는 달이면 `이 달 달력 탭이 없습니다.`) + `일정 · 연차 추가 / 고치기` 버튼만.
- `vehSummary`·`listRuns` 는 다른 화면(세그먼트 건수·배차 탭)에서 그대로 쓰므로 남긴다.

### 2) `src/app.js` — `renderCalSheet()` · `onAction`
- `배차표 열기 (배차 N건)` 버튼 삭제, `calbus` 액션 처리도 삭제.
- `cal_note` 는 **수정 모드에서만** (`“…” 를 고치는 중입니다.`) 보이고, 추가 모드에서는 숨긴다(시트 저장 설명 문구 삭제).

### 3) `src/shell.html`
- 일정 입력칸: `<label class="fld"><span>내용</span><input … placeholder="예: 박대리 연차, …">` → **라벨·placeholder 없는** `<input class="calfield" … aria-label="일정 내용">` 한 칸(회색 바탕 1rem 글자, 포커스에 파란 테두리). 라벨이 없어 화면 낭독용 `aria-label` 만 둔다.
- CSS: `.calfield`(높이 3rem·radius .85rem·`--seg` 바탕·`:focus` 파란 링), `.daybox .sect{padding:.7rem 0 .1rem}`(배차 목록이 빠져 제목이 카드 맨 위에 오므로), `.calnote` 는 수정 모드에서만 보임.
- `sw.js` 캐시 **hn-puls-shell-v8**.

### 4) 피클 미니앱(`work/app/index.html`) — 같은 변경 그대로
- 같은 위치·같은 규칙으로 달력 칸/날짜 상자/일정 시트를 고쳤다(`sects` 클래스명만 다름). `mini-app update` 로 배포(백엔드 `api/load` 200).

### 5) 테스트 (전부 0 실패)
- `sttest/run.py` **664항목 0실패**: 10번을 `배차 13건`·`배차표 열기` → "배차 점 없음/배차 건수·목록·버튼 없음/일정·연차 버튼만" 으로 교체. 33번에 칸 단위 검사(12/8 일정 회색 점+글자, 12/14 배차만 있는 날은 점·글자 없음), 달력 상자에 `배차` 없음, `calSheet` 마크업에 `저장하면`/`예: 박대리`/`>내용<`/`placeholder` 없음, 추가 모드에서 `cal_note` 숨김을 추가(650 → 664항목, 2개 교체). 28번 sw 캐시 이름 v8.
- `parity.py` 35 · `live_urls.py` 19 · `gstest.py` 91 · `installtest.py` 59 0실패. `build_ui/test.py` 152항목 0실패(미니앱: 배차 점·배차 목록 없음, 설명/라벨/예시 없음 추가), `build_ui/api_test.py` OK.

### 6) 배포·라이브 확인 (2026-12-13 11:4x, 커밋 `972aa6e`)
- 라이브 `index.html` sha256 로컬=라이브(`187f33c5…`), `sw.js` v8, `/install`·`/install.html`·`/app.apk`(2,422,830 B)·`/.well-known/assetlinks.json`·`manifest.webmanifest` 모두 200 그대로.
- 실브라우저(배포본, `86690005` 대리 로그인): 달력 12월 — 10·11·14일에 파란 점 없음, 14일 상자는 `12월 14일 (월) / 적힌 일정·연차가 없습니다. / 일정 · 연차 추가 / 고치기`. 28일 — `일정 · 연차 1 · 박대리 연차`, 시트에 설명 문구·`내용` 라벨·예시가 없고 빈 입력칸만, 수정을 누르면 `“박대리 연차” 를 고치는 중입니다.` 한 줄만. 배차 탭은 그대로 `전체 13건 · 3329 7건 · 5988 5건 · 3439 1건`.
- 스크린샷: `browser/hn-puls-live-calendar-2026-12-13-114801.png`(달력), `browser/hn-puls-live-calsheet-28-2026-12-13-114808.png`(28일 시트), `browser/hn-puls-live-calsheet-edit-2026-12-13-114815.png`(수정 모드), `browser/hn-puls-live-calendar-28-daybox-2026-12-13-114833.png`(28일 상자).

---

## v17 (2026-12-12 19:xx) — 직책별 비밀번호 6종 로그인(닉네임 입력칸 제거)

사용자 요청(2026-12-12 18:53): "닉네임 입력칸을 없애고 비번입력시 바로 닉네임 만들어줘" — 번호 6개 → 직책 6개.

### 1) `src/app.js` — `PASS_HASH` 하나 → `PASS_ROLES` 표
- `var PASS_ROLES = { '<sha256>': '센터장' | '국장' | '팀장' | '대리' | '김주임' | '위주임' }` (번호 6개). 파일에는 **해시만** 두고 평문 번호는 어디에도 없다(이 저장소는 공개).
- `roleOf(hex)` 로 해시→직책, `roleNow()` 로 지금 직책을 **해시에서 다시 계산**(저장된 nick 과 화면이 어긋나지 않게). `nick()` 은 그 직책을 돌려준다 → 접속 줄·활동기록 actor·설정 표시가 모두 직책 이름.
- 인증 저장 포맷 **`v:3`** (`{v:3, hash, nick}`). `AUTH_V = 3`; `needLock()` 은 `v !== 3` 이거나 해시가 표에 없으면 참 → **v:1(해시만)·v:2(해시+자유 닉네임) 기기는 한 번 다시 잠긴다**.
- `showLock()` / `tryUnlock()` 에서 닉네임 칸 관련 코드 제거. 빈 값 → `비밀번호를 입력해 주세요`, 표에 없는 해시(예전 공통 비밀번호 포함) → `비밀번호가 맞지 않습니다`. 맞으면 `passLock(hex, role)` → `saveAuth` → `직책 님, 환영합니다` 토스트.
- `openNickEdit()`·`saveNick()`·`LS_NICK_LAST` 삭제. `renderNick()` 은 `내 계정` 값을 `센터장 · 이 이름으로 활동기록에 남습니다` 로.
- Enter 키는 `#lk` 에서만 동작(닉네임 칸 제거).

### 2) `src/shell.html`
- 잠금 화면: `#lk_nick` 입력·`.lock-in.nick` CSS 삭제, 안내 `직책 비밀번호를 넣으면 바로 열립니다.` + 어느 직책으로 열리는지 한 줄.
- 설정: `내 닉네임` + `닉네임 변경` + `#nickRow` 입력 → **`내 계정` + `로그아웃`** 만.
- 설정 안내 문구의 `닉네임` → `로그인한 직책 이름`.

### 3) `src/core.js` — `parseDispatch` 에 `date_from` 추가
- v7 에서 `sheetparse.py` 에만 들어간 `date_from('tab'|'cell')` 이 JS 코어에 없어 **parity 5건이 실패**하고 있었다(내 변경과 무관한 기존 어긋남). JS 파서는 여기서 `'cell'`(표의 날짜 칸)만 표시하고, 탭 이름 날짜 우선은 `buildModel` 이 한다.

### 4) 테스트 `work/sttest/`
- `roles.json`(테스트 전용 픽스처: 번호→직책 6쌍)을 `run.py` 가 `FIX.roles` 로 넘긴다. **harness.js 에는 평문 번호를 두지 않고**, 앱 소스의 `PASS_ROLES` 를 정규식으로 읽어 대조한다.
- 15번(잠금) 재작성: 표가 6종인지·6개 번호가 각 직책으로 매핑되는지·예전 번호 거부·닉네임 칸 없음·v:2/v:1 재잠금·여섯 번호가 각자 직책으로 열리는지.
- 31번 재작성: 설정 `내 계정` 표시, 닉네임 변경 UI 없음, actor=직책, 로그아웃 → 다른 번호로 전환.
- 32·33번 actor `김기사` → `김주임`(기본 시드 직책), 34번 접속 줄: 직책 이름으로 표시·전환.
- 시트 데이터가 바뀌어(12/14 14→13건, 연락처 310명) `regen_expected.py` 로 `expected_model.json` 을 갱신.

### 5) 검증 (2026-12-12 18:5x)
- `run.py` **650항목 0실패**, `parity.py` **35항목 0실패**, `live_urls.py` **19항목 0실패**, `gstest.py` **91항목 0실패**.
- `index.html`·`src/app.js` 에 여섯 번호·예전 번호 문자열이 **하나도 없다**(grep 0).
- `sw.js` 캐시 `hn-puls-shell-v5` → **`hn-puls-shell-v6`**(앱을 껐다 켜면 새 잠금 화면).

### 6) 배포·라이브 확인 (2026-12-12 18:58, 커밋 `869a534`)
- 라이브 `https://hn-puls.github.io/` 의 `index.html` sha256 이 로컬 빌드와 같고 `sw.js` 가 v6, `lk_nick` 없음.
- 실브라우저: 잠금 화면에 **비밀번호 칸 하나**(닉네임 칸 없음) → `86690001` → `센터장 님, 환영합니다` · 상단 `● 접속 중 2 · 센터장(나) · 원탁의기사` · 12/14 14건.
- ⚙ 설정: `내 계정 / 센터장 · 이 이름으로 활동기록에 남습니다` + `로그아웃`만(닉네임 변경 없음).
- 로그아웃 → 예전 비밀번호 `86698669` → `비밀번호가 맞지 않습니다`(거부) → `86690007` → `위주임 님, 환영합니다` · 상단 `접속 중 3 · 센터장 · 원탁의기사 · 위주임(나)` → **새로고침해도 잠금 없이 자동 로그인**, 설정도 `위주임`.
- 스크린샷: `browser/hn-puls-v17-센터장-로그인-접속중-2026-12-12-185816.png`, `browser/hn-puls-v17-설정-화면-위주임-2026-12-12-185854.png`.
- 참고: 라이브 12/14 건수가 14 → 13 으로 바뀌었다(17:15 `테스트` 행이 시트에서 빠짐). 시트는 사용자가 실시간으로 고치는 중.

---

## v16 (2026-12-12 18:4x) — 맨 위 '접속 중' 닉네임 표시(presence) · 탭 이름 날짜 우선 테스트 보강

사용자 요청: "앱에 누가 접속중인지 표시해줘 맨위에 예를들어 박대리 김팀장 김주임 위주임 성국장 센터장".
커밋 `a679176`(웹앱+README+apps-script.gs) → `hn-puls/hn-puls.github.io` main.

### 1) Apps Script v6 — `?action=presence&nick=<닉네임>`
- 시트는 건드리지 않고 **`CacheService.getScriptCache()` 키 하나**(`presence.v1`)에 `{닉네임: 마지막 활동 ms}` JSON 을 담는다(수명 900초 — 아무도 없으면 저절로 사라진다).
- 요청이 오면 ① 그 닉네임 시각을 지금으로 ② 60초(`PRES_KEEP`) 넘게 조용한 닉네임은 버리고 ③ 남은 닉네임을 `localeCompare(…,'ko')` 로 가나다순 정렬해 `{ok:true, online:[…], me, keep:60, now, saved}` 로 돌려준다.
- 읽고-고쳐-쓰는 사이 끼어들기를 막으려고 `LockService.getScriptLock().tryLock(300)` 로만 감싸고, 잠금을 못 잡아도 실패시키지 않는다(다음 5초에 다시 맞는다).
- 닉네임은 앱과 같은 규칙(`presenceNick`: 보이지 않는 문자·연속 공백 정리, 12자)으로 다듬는다. 한 번에 40명(`PRES_MAX`)까지, 내 닉네임은 잘리지 않게 보정.
- `활동기록`·배차/달력 쓰기·`action=tabs`/`read` 는 그대로. 기본 GET 이 `actions:['tabs','read','presence']`, `version:'v6'`, `build:'v6-2026-12-12a'`.
- 배포: 프로젝트 `19kE6WS7…` 에서 **버전 8** 로 새 버전 배포(주소 그대로 `…/AKfycbz…/exec`). 배포 직후 몇 분간 서버에 따라 v5/v6 응답이 섞였고(전파 지연), 1분 뒤 전부 v6 — `?action=presence` 가 `{"ok":true,"online":[…]}` 를 돌려주는 것 확인.

### 2) 웹앱 — 헤더 맨 위 접속 줄
- `#pres`(`.pres`)를 `<header class="hd">` 안 맨 위에 넣고 기존 헤더 내용은 `.hdrow` 로 감쌌다. `.hd` 는 `flex-direction:column` + 높이 auto, 날짜 줄 높이는 3.45rem 그대로 → sticky 한 덩어리로 붙어 스크롤해도 위에 남는다(스크린샷으로 확인).
- 표시: 초록 점 + `접속 중 N` + 닉네임 칩(내 칩은 파란 바탕 + `(나)`). 가로가 넘치면 **칩 목록만** 옆으로 스크롤(`.plist{overflow-x:auto}`), 점·라벨은 고정.
- 5초(`PRES_MS`)마다 `presenceTick()` — `startPoll()` 이 시트 폴링과 함께 인터벌 등록. 앱을 열 때·닉네임을 바꿀 때도 바로 한 번. 화면이 가려지면(`visibilityState!=='visible'`) 보내지 않아 60초 뒤 자동 퇴장.
- 응답이 없거나 에러 JSON 이면 마지막 목록 유지. 서버가 아직 내 이름을 못 봤어도 내 닉네임은 늘 보여 준다(혼자여도 표시되는지 알 수 있게). 로그아웃하면 줄을 숨기고 알림도 멈춘다.
- `sw.js` 캐시 `hn-puls-shell-v5`.

### 3) 탭 이름 날짜 우선(추가 요청 확인)
- 요청: `12-14` 복사 → `12-15` 로 이름만 바꾸고 칸의 `12월 14일` 을 안 고치면 두 탭이 같은 날짜로 읽혀 `12-14` 가 덮이는 문제.
- **이미 v7 에서 구현되어 있었다**: `core.js` `dayFromTabName()` 이 `12-15`·`12/14`·`12.15`·`12월 15일` 을 모두 읽고, `buildModel()` 이 탭 이름 날짜를 먼저 믿는다(`if (!iso) iso = isoOf(…data.month/day)`). 이번에 **테스트를 보강**해 증상을 고정했다: 슬래시 이름(`12/16`) 탭에 `12월 14일` 칸을 그대로 둔 픽스처로 12/16 으로 들어오고, 12/14 는 중복·덮임이 없음을 확인.

### 4) 검증
- `work/sttest/run.py` **650항목 0실패**(34번 접속 줄 34항목 새로, 20번에 탭 이름 12/16·12/14 8항목 추가), `tools/gstest.py` **91항목 0실패**(11번 접속자 13항목 새로 — 가나다순·60초 만료·닉네임 다듬기·잠금 해제·읽기/쓰기 무영향), `parity 35`, `live_urls 19` 0실패(`regen_expected.py` 로 days·contacts 최신화 — 시트에 12-15 탭·연락처 1명이 늘어 있던 것).
- 라이브: `index.html`·`sw.js`·`apps-script.gs`·`README.md` sha256 로컬=라이브.
- 실브라우저(배포본): 로그아웃 → 닉네임 `김주임` + 비밀번호로 들어가자 맨 위에 `● 접속 중 2  김주임(나) · 연동확인`. 그 전에는 실제 사용자 두 명(`박대리`·`원탁의기사`)이 함께 떠 있었고, 60초 지나자 목록에서 빠졌다(자동 퇴장 확인).
- 스크린샷: `browser/hn-puls-presence-live-1-2026-12-12-184046.png`(다크·3명), `browser/hn-puls-presence-sticky-2026-12-12-184101.png`(스크롤해도 위에 붙음), `browser/hn-puls-presence-light-2026-12-12-184255.png`(라이트), `browser/hn-puls-presence-login-kimjouim-2026-12-12-184340.png`(로그인 직후).

## v15 (2026-12-12 18:xx) — 닉네임 로그인 · 작성자 활동기록 · 달력 양방향 CRUD · 새 아이콘/이름(hn-puls) · 콜 버튼 · APK 재빌드

### 1) 닉네임 로그인(회원등록)
- 잠금 화면(`#lock`)에 **닉네임 칸**(`#lk_nick`, `placeholder="닉네임 (예: 김기사, 홍길동)"`, 1~12자)을 비밀번호 칸 위에 추가.
- 통과하면 `localStorage` `ds.auth.v1` 에 **`{v:2, hash, nick}`** 을 저장(해시와 닉네임을 함께). 다음 방문부터 자동 통과.
- **마이그레이션**: 예전 버전은 `ds.auth.v1` 에 해시 문자열만 넣었다 → `authRecord()` 가 그 모양을 읽어 **닉네임만 1회** 받고(비밀번호 칸 숨김, `닉네임만 넣으면 바로 열립니다`) 통과시키며, 그때 해시+닉네임으로 다시 저장한다. 비밀번호가 바뀐 기기(해시 불일치)는 두 칸 모두 받는다.
- `⚙ 설정 → 내 닉네임`: 현재 닉네임 표시 · `닉네임 변경`(인라인 입력) · `로그아웃`(인증 기록 삭제 → 잠금 화면).
- 닉네임은 12자·공백 정리(`cleanNick`), 아이디어: `nick()` 이 쓰기 요청의 actor 가 된다.

### 2) 작성자 기록(활동기록 탭)
- 모든 쓰기 POST 에 `actor: <닉네임>` 을 싣는다(배차 add/edit/del, 달력 add/edit/del).
- Apps Script v5 가 시트에 **`활동기록`** 탭이 없으면 `시각 | 작성자 | 구분 | 날짜/탭 | 내용` 헤더와 함께 만들고 매 작업 1줄 기록(`appendLog`).
  - 구분: `배차 추가/수정/삭제`, `일정 추가/수정/삭제`. 닉네임이 비면 `알 수 없음`.
  - 기록은 **셀 단위 `writeCell`** 로 쓴다. 맨 앞이 `= + - @` 인 글자는 시트가 수식으로 읽어 `#NAME?`/`#ERROR!` 가 되므로, 기록용 글자는 `logText()` 가 전각(`＝＋－＠`)으로 바꾼다.

### 3) 달력(연차·행사) 입력·수정·삭제 — 시트 양방향
- 실제 달력 탭 구조(행5 `비고|일~토`, 행6부터 날짜행, **날짜 숫자 아래 5줄**이 그 날의 칸)를 `?action=read` 로 확인하고, Apps Script `findCalHeader/calWeeks/findCalDay` 로 같은 규칙을 구현.
- `action:'calendar'` + `op:add|edit|del` + `tab`, `day`, `month`, `text`, `matchText`, `actor`.
  - add: 그 날 칸의 **첫 빈 줄**, edit/del: `matchText` 와 같은 칸. 병합에 가려진 칸은 건너뛴다. 칸이 꽉 차면 `calendar cell full` 로 거부.
  - 맨 앞이 `= + - @` 인 내용은 시트가 수식으로 읽으므로 **거부**(앱에서도 토스트로 막는다).
- 웹앱: 달력 탭에서 날짜를 누르면 `#calSheet` 가 열려 그 날 일정 목록 + `수정`/`삭제`(두 번 탭) + `추가`. 저장하면 그 달 탭을 **즉시 다시 읽어**(`refreshCalThen`) 화면·시트를 맞추고, 실패/거부면 **아무것도 그리지 않은 채** 실패 토스트(시트 그대로). 5초 폴링도 달력 탭을 함께 읽는다(달력 화면이거나 그 시트가 열려 있을 때).

### 4) 새 아이콘·이름
- `downloads/icon-hplus-kor1.png`(파란 플러스 + `해남시각플러스`) → `icon-192/512/512-maskable/180` 생성. maskable 은 512 바탕에 72%로 줄여 붙여(가장자리색 #fafbfc) 파란 플러스가 잘리지 않게.
- `manifest`: `name`/`short_name` **hn-puls**, 아이콘 3종(PNG), 옛 `icon.svg` 제거. `<title>`·`apple-mobile-web-app-title` 도 hn-puls. `sw.js` 캐시 **hn-puls-shell-v4**.
- 잠금 화면·설정에 회사명 **해남군시각장애인플러스지원센터** 표시.

### 5) 행 오른쪽 동그라미: 완료 체크 → **전화 콜 버튼**
- `.r .ck` 를 전화 아이콘 버튼(`data-act="callask"`)으로. 완료 체크(`DONE`·`toggleDone`·`ds.done.v1`)는 제거.
- 누르면 `#callSheet`: `{이름}님께 전화를 걸까요?` + 번호, **취소** / **확인**.
  - 확인은 `<a id="call_go" href="tel:010…">` — 모바일 브라우저·홈 화면 앱(TWA)·웹뷰에서 전화 앱이 확실히 열리도록 링크로 처리(자바스크립트 이동 금지).
  - 번호가 없으면 `등록된 전화번호가 없어요` 안내 + 확인 잠금(`.call.off`), 행 버튼은 점선(`.ck.no`).
- 달력 일정 삭제 확인 시간 3.5초 → **5초**(천천히 두 번 눌러도 되게).

### 6) Apps Script 배포 (기존 배포 ID 유지)
- `apps-script.gs` **v5**(BUILD `v5-2026-12-12b`), 프로젝트 `19kE6WS7…` 에서 **버전 5 → 6 → 7** 로 새 버전 배포(주소 그대로 `…/AKfycbz…/exec`).
- 확인: `GET …/exec` → `{"version":"v5","build":"v5-2026-12-12b","writes":["dispatch","calendar"],"log":"활동기록"}`.
- 실서버 E2E(curl + 브라우저, `12월달력`): 12/16 추가 → 시트 E19 = `연동확인 일정` → 수정 → 삭제 → 칸 비움. 12/8 기존 두 줄 유지 확인. `활동기록` 탭에 6줄 기록.
  - **주의**: 수식 가드 전에 넣은 테스트 기록 3~5줄이 `#NAME?`/`#ERROR!` 로 남아 있다(내용 칸). 새 코드는 전각으로 바꿔 쓰므로 재발하지 않는다.

### 7) 검증·배포
- 테스트: `run.py` **605항목 0실패**(닉네임 로그인·마이그레이션·설정 변경/로그아웃, actor, 달력 CRUD·거부·탭 없음·폴링, 콜 버튼·확인/취소·번호 없음, PWA 새 이름), `gstest.py` **74항목 0실패**(달력 add/edit/del·칸 꽉 참·1/31 칸없음·수식 글자 거부·활동기록), `parity 35`, `live_urls 19` 0실패(`regen_expected.py` 로 days·contacts·holidays 갱신).
- 커밋: `cf5a3b7`(웹앱 v15) → `3f8c765`(시트 수식 글자) → `a1d3e98`(수식 거부·기록 안전) → `6981686`(콜 버튼) → `481b559`(삭제 확인 5초) → `4d52232`(app.apk 교체·assetlinks 지문 수정).
- 라이브: `index.html` sha256 로컬=라이브, `manifest.webmanifest`(hn-puls) 200, `icon-512.png`/`icon-512-maskable.png` 해시 일치.

### 8) APK (PWABuilder → 기존 키로 서명)
- `pwabuilder.com` 에 `https://hn-puls.github.io/` → Google Play 패키지(패키지 ID `io.github.hn_puls.twa`, 이름 `hn-puls`, **versionCode 2 / versionName 1.0.1.0**, 서명키 `None`(unsigned)).
- `zipalign -p 4` → `apksigner sign --ks downloads/배차일정-apk/dispatch-keystore.jks --ks-key-alias dispatch` → `apksigner verify` **v2·v3 통과**, 인증서 SHA-256 `32:4F:…:34:B8:68:…`(기존 앱과 동일 → 업데이트 설치 가능).
- `app.apk` 교체(2,422,830 bytes, sha256 `c8b946f4…`), `assetlinks.json` 지문 오타(`…34:B4:68…` → `…34:B8:68…`) 수정. 라이브 `https://hn-puls.github.io/app.apk` 200 · `application/vnd.android.package-archive` · sha256 일치.
- APK 안 런처 아이콘도 새 파란 플러스(`res/FS.png` 확인).

## v14 (2026-12-12 17:xx) — 주소 https://hn-puls.github.io/ · 오전 칸막이 · 헤더 년월일요일 · 시트 100% 미러링(유령 기록 제거)

### 0) 주소 단축 (저장소 이름 변경)
- 저장소를 `hn-puls/haenam-bus` → **`hn-puls/hn-puls.github.io`** 로 바꿔 사용자 홈사이트 주소 **https://hn-puls.github.io/** 에서 열린다.
  - `gh repo rename` 은 Pickle GitHub App 권한에서 `HTTP 403 Resource not accessible by integration` 로 거부 → 사용자가 GitHub Settings 에서 직접 이름을 바꿨다(2026-12-12 17:0x). 그 뒤 `origin` 을 `https://github.com/hn-puls/hn-puls.github.io.git` 로 바꿔 푸시.
  - **옛 주소 `https://hn-puls.github.io/haenam-bus/` 는 404**(GitHub 은 저장소 URL 만 리다이렉트하고 Pages 경로는 넘겨주지 않는다). 홈 화면 바로가기는 새 주소로 다시 추가해야 한다.
  - `manifest.webmanifest` 의 `start_url`·`scope` 는 그대로 `./` 라서 루트 주소에서도 그대로 동작(200 `application/manifest+json` 확인). `preview.html`(jsdelivr `hn-puls/hn-puls.github.io@main`), `README.md`, `sttest/regen_expected.py`·`live_urls.py` 의 Origin, `harness.js` manifest 기대값(`./` 또는 `/`)도 새 주소로 정리.

### 1) 목록 맨 위 `오전` 칸막이 (사용자 요청 "오후는 있는데 오전글자가없다")
- `renderBus()` 가 행을 그리면서 각 묶음의 **첫 행 바로 위**에 그 묶음 이름을 단다: 오전(< 12:00) 행이 있으면 맨 위 `오전`, 오후(>= 12:00·시간 없음) 행이 있으면 경계에 `오후`. 둘 다 있으면 `오전` → `오후` 두 줄, 한쪽만 있으면 그 이름 한 줄만.
- `.sep` 는 `data-act` 도 `li.r` 도 아니라 건수·클릭·`rowKey()` 에 영향 없음(13건 그대로).

### 2) 맨 위 날짜에 년·월·일·요일 (사용자 요청)
- 헤더: `2026년 12월 14일 (월)` — 년도는 `.yr`(작은 회색) 로 붙이고, 제목 폰트는 `clamp(.92rem, 4.1vw, 1.24rem)` 로 폰 폭에 맞춰 줄여 한 줄에 들어가게 했다(360px 에서도 `(월)` 까지 보임, 실측 137px vs 172px). `.hact` 아이콘 폭도 조금 줄여 자리를 만들었다.
- 년/요일 사이 접근성 낭독을 위해 마크업에 실제 공백 텍스트 노드를 넣었다(스크린리더가 `2026년12월14일(월)` 로 붙여 읽지 않게).

### 3) 처음 열 때 날짜 = 오늘 시트 우선 (사용자 요청)
- `defaultDate()` 규칙을 테스트로 고정: **오늘(Asia/Seoul) 탭이 있으면 무조건 오늘** → 없으면 오늘 이후 가장 가까운 시트 → 그도 없으면 남은 가장 최근 시트 → 시트가 없으면 오늘. 요일은 시트 제목이 아니라 **날짜에서** 계산(`d.w`).

### 4) 이름 옆 `[앱]` 배지 제거 · 시트 100% 미러링 (사용자 제보: 12-15 유령 행)
- 목록·상세에서 `[앱]` 배지 삭제(`.ap` CSS 도 삭제). 화면의 행은 전부 시트 행과 같은 모양.
- **시트에 못 들어간 수정은 화면에 남기지 않는다**: 저장 직전 `ds.edits.v1` 스냅숏을 떠 두고, Apps Script 가 거부(`ok:false`)·네트워크 실패·응답 확인 실패(불투명 응답 후 재읽기에서 확인 안 됨)면 `revertEdits(snap)` 로 그대로 되돌리고 실패 토스트(`시트에 저장하지 못했어요 … (시트 그대로 되돌렸어요)`).
- **시트에 없는 날짜는 만들지도 적지도 않는다**: `applyEdits` 가 `ensureDay` 대신 `dayOf` 만 쓰고, 없는 날짜 기록은 그리지 않는다. 저장 전에도 `day.tab` 이 없으면 `토스트: 시트에 그 날짜 탭이 없어 저장할 수 없어요` 로 막는다(Apps Script 로 나가지 않음).
- **유령 기록 자기 치유**: `dropConfirmedEdits()` 가 시트에 날짜 탭이 아예 없는 기록(`12-15` 등)을 버린다. 게다가 한 번짜리 정리 플래그를 **`ds.migrated.v7` → `v8`** 로 올려, 폰에 남아 있던 옛 `12-15 김금숙` 같은 기록을 새로고침 한 번에 비운다.
- 안내 문구(추가 시트 힌트·설정 안내)도 "저장하면 시트에 바로 기록, 못 하면 되돌림"으로 수정. `sw.js` 캐시 이름 `dispatch-shell-v3`(네트워크 우선이라 즉시 갱신).

### 5) 검증
- 테스트: `run.py` **0 실패 / 496항목**(27번 칸막이 26항목 재작성 · 29번 헤더 년월일·기본 날짜 14항목 · 30번 미러링 8항목 · 21번 v8 마이그레이션에 유령 날짜 4항목 추가), `parity 35`, `live_urls 19`, `gstest 40` 모두 0 실패.
- 배포: `479d338`(오전 칸막이·헤더·오늘 우선) → `c5f374a`(배지 제거·실패 되돌림) → `011a824`(v8 정리·없는 날짜 금지·폰 폭) → `afb08a4`(clamp) → `fd89df9`(안내 문구·sw v3). 라이브 `https://hn-puls.github.io/` md5 로컬과 동일, manifest·sw·아이콘 200.
- **실서버 E2E(2026-12-12 17:0x, 배포본)**: 앱에서 `05:20 연동확인 3329 지회-화산` 추가 → `전체 14건`·`오전` 칸막이 아래 표시 → Apps Script `action=read&tab=12-14` 에 `,연동확인,5:20,지회 - 화산` 실제 기록 확인 → 새로고침해도 유지 → 앱에서 삭제(두 번 탭) `시트에서도 지웠어요` → 시트에서 사라짐(0건), 목록 13건 복귀. 이때 설정의 `임시 수정 없음 · 시트 원본과 같음` → 기기에 오버레이가 남지 않음.
- 스크린샷: `browser/v14-live-light-2026-12-12-171640.png`, `browser/v14-live-dark-list-2026-12-12-171725.png`, `browser/live-root-v14-top-2026-12-12-170939.png`.

## v13 (2026-12-12 16:5x) — 차량 탭 옆 배차 건수 · 오전/오후 칸막이 · PWA standalone 정리

### 1) 차량 탭(세그먼트) 옆에 그 날짜 배차 건수 (사용자 요청 "3329옆에 몇건인지 써줘")
- `renderSeg()` 가 `dayCounts(M.byId[S.date])` 로 그 날짜의 차량별·전체 건수를 세어 `전체 13 · 3329 7 · 5988 5 · 3439 1` 처럼 붙였다(회색 알약 `span.vc`, 선택된 탭은 연한 파랑 + 파란 숫자).
- 세는 곳이 **모델(EDITS 반영본)** 이라 추가·수정·삭제·시트 폴링 반영이 `renderAll → renderSeg` 로 바로 따라온다(따로 갱신 코드 없음).
- 건수는 **그 날짜 전체 기준** — 차량 필터를 골라도 숫자는 안 바뀐다(그 차가 그 날 몇 건인지가 목적).
- 버튼에 `aria-label="3329 7건"` 도 넣어 화면 낭독에서 숫자가 붙어 읽히지 않게 했다(보이는 글자는 `3329`+`7` 이라 `33297` 로 읽힐 수 있음).

### 2) 오전 / 오후 칸막이 ("오전 오후 칸막이 하니라인그어줘")
- `renderBus()` 가 행을 그리면서 `runMinutes(time)` 로 오전(< 720분 = 12:00)과 오후를 나누고, **오전 → 오후로 넘어가는 자리에만** `<li class="sep"><span>오후</span></li>` 한 줄을 끼운다(양쪽이 얇은 `--ln2` 선 + 작은 `오후`).
- 오전만 있거나 오후만 있는 목록(차량 필터·그런 날짜)에는 긋지 않는다. `12:00` 은 오후 쪽. 시간이 없는 행은 오후로 본다(정렬상 맨 뒤).
- `.sep` 는 `data-act` 가 없고 `<li class="r…">` 도 아니라서 **건수·행 클릭·`rowKey()` 에 영향 없음**(기존 테스트 13건·행 순서 검사 그대로 통과).

### 3) 홈 화면에 추가 = 주소창 없는 전체화면(PWA) (사용자 추가 요청)
- manifest 는 v6부터 이미 있었고 Pages 가 `application/manifest+json` 으로 200 서빙 중이었다. 요청대로 이름·아이콘 연결만 정리:
  `name` **해남군 배차 일정표**, `short_name` **배차일정**, `display: standalone`, `start_url`/`scope` `./`, `background_color`/`theme_color` `#F4F5F7`, icons 192·512 PNG(any) + 512 maskable + svg.
- `head`: `apple-touch-icon` → **icon-192.png**(요청대로. 180 은 `sizes="180x180"` 로 함께 둠), `apple-mobile-web-app-title` **배차일정**, PNG `rel=icon` 192 추가. `mobile-web-app-capable`·`apple-mobile-web-app-capable`·`viewport-fit=cover`·`safe-area-inset-top` 는 원래 있던 것 그대로.
- 아이콘은 이미 `icon-192.png`(192×192)·`icon-512.png`(512×512)·`icon-512-maskable.png` 가 있어 **다시 만들지 않고 그대로** 썼다(파란 바탕 + 흰 일정 카드, 1~3KB 팔레트 PNG).
- `sw.js` 캐시 이름 `dispatch-shell-v1` → `v2` (껍데기 새로 받게). sw 는 manifest·아이콘도 미리 캐시한다.

### 4) 검증
- 테스트: `sttest` **27번 묶음 24항목**(건수 4개·필터와 무관·추가 +1/삭제 −1·폴링 반영·칸막이 위치·12:00 은 오후·한쪽만일 때 없음) + **28번 묶음 18항목**(manifest display·name·short_name·start_url·scope·색·아이콘 실제 픽셀 크기·head 태그·sw 캐시·viewport·safe-area). `run.py` 가 이제 `manifest`·`sw`·아이콘 PNG 헤더를 `FIX` 로 넘긴다. 기존 `apple-touch-icon` 검사는 192 로 교체.
- 결과: `parity 35 / run 458 / live_urls 19` 0 실패, `gstest 40` 통과.
- `live_urls` 는 시트가 실제로 바뀌어(12/14 `77김금숙`→`김금숙`, 사본 탭의 시험행 `탭확인` 삭제) 2개가 실패해 `regen_expected.py` 로 `expected_model.json` days 를 다시 만들었다(코드 문제 아님).
- 배포: **31d2e86**(건수·칸막이) → **cab8f71**(PWA). 라이브 `index.html` md5 `b405cf9e…` 로컬과 동일, `manifest.webmanifest` 200 `application/manifest+json`, `icon-192.png`/`icon-512.png`/`icon-512-maskable.png` 200 `image/png`.
- 실브라우저(배포본, 2026-12-12 16:48~16:52): 12/14 `전체 13건 · 3329 7건 · 5988 5건 · 3439 1건`, 10:40과 13:05 사이 `오후` 칸막이, 5988 필터에서도 08:20 다음 15:10 앞에 한 줄, 3439 필터(9:05 한 건)엔 없음. 밝게/어둡게 스크린샷 `downloads/배차앱-v13-차량별-건수-오전오후-칸막이-*.png`. 브라우저에서 manifest 링크·apple-touch-icon(192)·sw 컨트롤 확인.

## v12 (2026-12-12 16:4x) — 접속 비밀번호 `+86698669` → `86698669`

- 사용자 요청: 비밀번호에서 `+` 를 뺀 숫자만으로. (잠금 칸이 `inputmode="numeric"` 이라 폰 숫자 키패드로는 `+` 를 칠 수 없었다.)
- `src/app.js` `PASS_HASH` = `6c3248ec202767220012de58babcb60795c920f31cdf70c61545f731a99aa4ea` (`sha256('86698669')`). 주석의 예전 비밀번호 안내도 같이 고쳤다.
- **기기 자동 통과 키는 그대로 안전하다**: `ds.auth.v1` 에는 `PASS_HASH` 값이 들어 있어, 비밀번호를 바꾸면 예전 해시가 저장된 기기는 `needLock()` 이 참이 되어 **새 비밀번호를 한 번 다시 받는다**(그 기기만 다시 잠기고, 새 비밀번호를 넣으면 새 해시로 교체). `+86698669` 는 이제 어느 기기에서도 거부.
- 테스트 15번(24항목): 새 해시가 `sha256('86698669')` 인지, `+86698669` 는 거부되는지, 통과 기록이 `6c3248ec…` 로 저장되는지, **예전 해시가 남은 기기는 다시 잠기고 새 비밀번호로 열리는지**를 검사.
- 검증(v12 시점): `parity 35 / run 412 / live_urls 19` 전부 0 실패, `gstest 40` 통과.
- 시트 쪽 변동(사용자가 직접 한 것): `12-15`·`12-9` 탭이 지워져 이제 12탭, 그리고 12-14 의 09:05 이름 칸이 `김금숙` → `77김금숙`. 이 때문에 (1) `expected_model.json` days 를 시트 기준으로 두 번 다시 만들었고(탭 삭제 후 · 이름 수정 후), (2) `tools/gstest.py` 의 기준 탭을 `12-15` → `12-14` 로 바꾸고 라이브 대신 **동결 스냅샷 `tools/fixtures/tab-12-14.csv`** 로 돌게 했다(사용자가 시트를 계속 고쳐도 결과가 흔들리지 않는다. `GS_LIVE=1` 을 주면 라이브 탭을 읽는다). 가짜 시트에 같이 만들던 작은 탭 이름도 `12-14` → `__other__` 로(같은 이름이 기준 시트를 덮어쓰던 문제).
- 라이브 브라우저 확인(배포본, 2026-12-12 16:5x): 잠금 화면에서 `+86698669` → `비밀번호가 맞지 않습니다`, `86698669` → 열려 12/14 13건, 새로고침해도 잠금 없이 바로 열림.

## v11 (2026-12-12 15:5x) — 앱→시트 쓰기(add·edit·del) 안 되던 문제

### 1) 앱 쪽 버그: 삭제 요청에 차량 번호가 빠졌다 (`doDelete`)
- `findRun(key)` 는 `{ run, veh: v.no, day }` — `veh` 가 **차량 번호 문자열**인데 `doDelete` 가 `f.veh.no` 로 읽어 `undefined` 가 되었고, JSON 에서 사라져 Apps Script 가 `vehicle column not found` 로 거부했다(삭제가 조용히 실패).
- 수정: `vno = (typeof f.veh === 'string' ? f.veh : (f.veh && f.veh.no)) || ''`.
  - 테스트 26번: 삭제 POST 본문의 `veh === '3329'`, `matchName/matchTime` = 시트 값.

### 2) 앱 쪽 버그: 앱에서 넣은 행을 다시 수정하면 시트에서 못 찾음
- `saveEdit` 은 기록이 있으면 `op:'edit'` 으로 보내는데, 앱에서 방금 추가한 행은 시트에 아직 없어 `row not found (edit)` 로 끝났다(값이 기기에만 남음).
- 수정: ① add 기록에도 처음 `{time,name}` 을 `src` 로 남겨, 나중에 그 값으로 시트 행을 찾는다. ② 이름·시간으로 못 찾으면(`row not found`) `canAdd`(앱이 넣은 행이거나 매칭값이 없음)일 때 **`add` 로 한 번 더** 보낸다. ③ 시트가 거부하면 이유를 토스트로 그대로 보여 준다. ④ `already exists` 면 `시트에 같은 배차가 이미 있어요`.
- 구간 비교는 `normRoute()`(대시·공백 정규화)로 — 시트 `구교 주공 - 우리병원` 과 앱 `구교 주공 → 우리병원` 을 같은 것으로 본다(확인 후 기록 정리가 막히지 않게).

### 3) 스크립트 v4 (`apps-script.gs`) — 실제 원인 2가지
- **2행 세로 병합**: 12-15 탭은 배차 한 건이 2행으로 병합(`B4:B5`, `B6:B7`…)돼 있어, 빈 줄 찾기가 병합에 가려진 아래 행(row 5 등)을 골라 거기에 썼다 → 화면에 안 보였다. 이제 `getMergedRanges()` 로 가려진 행을 건너뛰고 **병합 윗행**에만 쓴다.
- **시간 매칭**: `getValues()` 의 시간은 1899년 Date 라 서울 LMT(+8:27) 때문에 `23:55` 가 몇 분 어긋났다 → 읽기·매칭을 `getDisplayValues()` 로. `(이름+시간)` 으로 못 찾으면 그 차량 칸에서 그 시간의 행이 **하나뿐일 때만** 그 행으로 쓴다(`how:'time-only'`).
- 덧붙임: 이름 비교는 공백·보이지 않는 문자 무시, 시간을 안 바꾼 수정은 시트 표기(`9:05`)를 그대로 둔다, 병합 칸은 왼쪽 위에만, `오후 11:55` 같은 표기도 읽는다.
- 읽기(`?action=tabs`, `?action=read&tab=`)도 같은 웹 앱에 포함 — 주소 하나로 양방향.
- 검증: `python3 work/standalone/tools/gstest.py` — 가짜 SpreadsheetApp 에 시트 CSV 를 올려 add·edit·del·병합·시간표기 40항목을 실제 코드로 실행(전부 통과).

### 4) 검증
- `parity 35 / run 401 / live_urls 19` 전부 0 실패, `gstest 40` 통과.
- 시트가 실제로 바뀌어(`스케줄 사본` 탭이 12/10 내용으로 교체됨) `regen_expected.py` 로 `expected_model.json` days 만 다시 만들었다.

### 5) 실브라우저 E2E (배포본, 2026-12-12 15:48~15:52)
배포본 `https://chan19850228-blip.github.io/haenam-bus/` → `12-15` 탭에서 실탄 3단계.
1. `+` 추가: 3439 · 23:55 · `연동테스트` · `테스트 - 테스트` → 토스트 `시트에 저장했어요` → 시트 `J6` 에 `연동테스트/23:55/테스트 - 테스트` (읽기 API + Drive xlsx export 둘 다 확인). 2행 병합 탭이라 **병합 윗행(6행)** 에 들어갔고 아래 배차(이진택 9:05)는 그대로.
2. 수정: 그 행 → `수정` → 이름 `연동테스트2` → 저장 → 시트가 `연동테스트2` 로 바뀜(옛 이름 중복 없음).
3. 삭제: 그 행 → `삭제` → `한 번 더` → 토스트 `시트에서도 지웠어요` → 시트에서 사라짐.
- 삭제 전/후 `12-15` 셀 단위 비교: **30행 전부 동일(차이 0칸)** — 기존 배차 데이터는 건드리지 않았다. xlsx export 에도 `연동테스트` 흔적 없음.
- 삭제 2단계는 원격 브라우저의 클릭 왕복(4초)이 3.5초 무장 시간보다 길어 클릭으로는 두 번째 탭이 안 닿였다. `Shift+Tab Enter`(무장) → `Enter`(삭제) 키보드로 처리해 성공. 실기기에서는 문제되지 않는 테스트 도구 제약.
- 증거 캡쳐: `downloads/배차앱-E2E-추가-연동테스트-23시55분.png`, `downloads/배차앱-E2E-삭제후-12-15-목록.png`

## v10 (2026-12-12 15:5x) — 배차 행을 한 줄로 (시간 · 이름 · 구간)

- 사용자 요청: "9:05 김금숙 구교주공 - 우리병원 이렇게 한 줄로 보이게, 누르면 세부정보".
- `renderBus()` 행 마크업: `<b class="t">09:05</b><span class="n">김금숙</span><span class="g">구교 주공 → 우리병원</span>` + (전체 탭일 때만) `<span class="v"><span class="dot v2"></span>5988</span>` + 완료 `button.ck`(1.3rem로 축소).
  - 없어진 것: 차량 알약 줄(`.tm i .pn` 테두리 박스), 행 안의 전화번호 `tel:` 링크(`.ph`), `.tm/.mid/.nm/.rt` 2단 구조.
  - 행 높이: `.7rem` 패딩·2줄 → `.55rem` 패딩·1줄, 카드 간격 `.5rem` → `.28rem`, 라운드 1.05 → .78rem.
  - 차량 필터(3329 등)를 고르면 행에서 차량 표시를 빼고, `전체` 일 때만 색 점 + 4자리를 보여 준다.
  - 행 탭 → 기존 상세 시트(전화·지도·주소·복사·수정·삭제) 그대로. 완료 동그라미 탭도 그대로.
- 테스트: 2번 묶음을 "한 줄 순서(시간<이름<구간)", "행에 전화번호 없음", "행 안쪽 div 없음", "전체 탭에서만 차량 표시 13개 / 차량 필터 때 0개"로 교체. `run 380` 항목.

## v9 (2026-12-12 15:4x) — Apps Script 직접 읽기(gviz 1분 캐시 우회) · 운행 진행 카드 삭제

### 1) Apps Script 웹 앱(버전 2) 직접 읽기 — 시트 수정이 5~7초 안에
- `scriptGet(action, tab, cb)` 신설: `SCRIPT_URL?action=tabs&_=<ts>` / `SCRIPT_URL?action=read&tab=<이름>&_=<ts>` (XHR, 캐시 우회).
- `fetchTabNames`: 스크립트 `tabs` → `{ok:true,tabs:[…]}` 이면 그대로 쓰고, 2개 미만·에러 JSON·HTTP 실패면 `fetchTabNamesHtml()`(`/edit` 스크래핑) 폴백.
- `fetchTab`: 스크립트 `read` → 본문이 CSV(`isCsvBody`: `{`·`[`·`<` 로 시작하지 않음)면 바로 `gridFromCsv`, 아니면 기존 gviz CSV → JSONP 폴백.
- 실서버 확인: `action=tabs` `{ok:true,tabs:[…13개]}` 1.4초, `action=read` 2.2~2.6초, 둘 다 `access-control-allow-origin: *`(302 응답에도 있음). **응답 CSV가 gviz CSV와 같은 모델로 파싱됨**을 8개 탭에서 대조(달력·공휴일·12/11·12-14·12-15 동일).
  - 부수 효과: 예전부터 풀리지 않던 **`이용자 입력셀` 앞부분 15명의 번호·주소가 살아남**(gviz CSV에서 `raw:1` 로 뭉개지던 것). 12/10 한 줄의 메모가 `김성님` 대신 `김성님 "` 로 오는 정도의 차이만 있다(셀에 든 따옴포 문자).
- 주의: gviz(0.2~0.4초)보다 느리고(2.5초) 초기 적재는 탭 13개를 한꾸번에 요청한다. 폴링은 보던 날짜 1탭이라 5초 주기 안에 끝나고, 60초짜리 전체 읽기는 13요청이된다(Apps Script 하루 요청 한도 주의).

### 2) "운행 진행 몇 건" 카드 삭제 (사용자 요청)
- `shell.html`에서 `<section class="prog">`(운행 진행 / 남은 N건 / 전체 N건 / % / 진행바 / 13건 메타줄) 통째로 삭제, `.prog*`·`.track`·`.meta` CSS 와 `renderProg()`·`renderMeta()` 및 호출처도 함께 삭제. 헤더 바로 아래가 세그먼트다.
- 테스트: `meta` 검사들을 "운행 진행 카드 없음"·"행마다 차량 번호 7·5·1"로 교체.

### 3) 검증
- `parity 35 / run 377 / live_urls 19` 전부 0 실패.
- 새 묶음 25번: 첫 요청이 `action=tabs`, 탭 13개를 `action=read` 로 읽고 gviz·/edit 를 안 거침, 스크립트 CSV 파싱 키 동일, 스크립트 500·에러 JSON 일 때 `/edit`+gviz 폴백으로도 13건. (`harness.js` XHR 스텝에 `SCRIPT_MODE = ok|fail|jsonerr` 와 `action=tabs`/`action=read` 응답 추가.)

## v8 (2026-12-12 15:2x) — 수정 창 시간 자동 채움 버그 · 폴링이 잠기는 구멍 3개

### 1) 제보 버그: 배차 수정 창의 시간 칸이 비어 열림 ("시간을 골라 주세요")
- 원인: 시트 시간이 `9:05`처럼 **한 자리 시**로 저장돼 있는데, `fillEditForm`이 `byId('e_time').value = EDIT.time`으로 **그대로** 넣고 있었다. `<input type="time">`는 형식이 틀린 값을 **조용히 버려 빈 값**으로 만들기 때문에, 부제(`padTime`을 거쳐 `09:05`)만 맞고 칸은 비었고 저장에서 시간 검사에 걸렸다.
- 수정: `timeVal()` 신설(`9:05`·`9:5`·`0905`·`11시5분`·`13:05:00` → `HH:MM`, 못 읽으면 `''`), `padTime()`은 분도 두 자리로, `setTimeInput()`이 항상 5자리를 넣고 웹뷰가 value 대입을 무시하면 `setAttribute('value')`로 한 번 더. `openSheet('eSheet')`에서 **화면에 띄운 뒤 한 번 더** 채운다(숨은 동안 값이 지워지는 웹뷰 대비). `saveEdit`은 시간칸이 비어 돌아오면 `EDIT.time`(이미 잡혀 있던 시간)으로 저장하고, 날짜도 같은 방식으로 폴백.
- 테스트: `sttest` 22번 묶음(27항목). DOM 스텁이 이제 `type="time"/"date"` 칸에 형식이 틀린 값을 넣으면 실제 브라우저처럼 **빈 값으로 버린다**(`El.prototype._clean`). 예전 코드로 되돌리면 이 묶음에서 6개가 실제로 실패해 제보 증상을 그대로 재현한다.

### 2) 5초 폴링이 잠기던 구멍 3개 (시트를 고쳐도 한참 안 바뀌던 문제)
1. `SHEET_OPEN` 하나로 폴링 전체가 멈췄다 → **시트가 열려 있어도 5초마다 읽는다.** 다시 그리기만 `paintQuiet()`로 미루고(`PENDING_RENDER`), `closeSheets()`에서 즉시 반영. `SHEET_OPEN`이 화면과 어긋나면(웹뷰 뒤로가기 등) 매 폴링에 `anySheetVisible()`로 자동 교정.
2. 응답을 못 받으면 `POLL.busy`가 영구 true → 25초 지나면 버리고 재개(`POLL.since`).
3. 같은 식으로 `LOADING`이 멈추면 폴링 정지 → 30초 지나면 리셋(`LOADING_SINCE`).
4. 시트를 닫으면 `pollSoon()`(40ms)으로 한 번 더 맞춘다.
- 구간 변경 감지 자체는 문제 없었다: 지문이 `parseDispatch` 결과 전체(`JSON.stringify`)라 구간만 바뀌어도 잡힌다. 23번 묶음에서 시트의 `해남 평동 - 복지관`을 고치면 **폴링 1회에 목록·상세 글자까지 바뀌는 것**을 확인. 24번 묶음은 SHEET_OPEN/POLL.busy/LOADING 자동 복구 10항목.

### 3) 매 폴링마다 화면을 통째로 다시 그리던 문제 (지문 비교가 깨져 있었음)
- `buildModel`이 run 객체에 `key`·`src`·`ad`·`mq`·`ar`를 **덮어 붙이므로**, `LD.map[탭].data`를 나중에 `JSON.stringify`한 것과 새로 파싱한 것은 **영영 달라** `got>0`이 매번 참이 되었다(그래서 5초마다 목록 전체를 다시 그림 — 스크롤·CPU 낭비, "바뀔 때만 다시 그린다"가 실제로는 동작 안 함).
- 수정: `putTab()`이 **막 파싱한 그대로의 지문(`sig`)** 을 함께 저장하고, `tabFingerprint`는 그 `sig`를 쓴다. `loadAll`·`quietSync`·`refreshTabThen`·캐시 그리기(`paintFromCache`)·`probeDate` 모두 `putTab` 경유.
- 23번 묶음에 "바뀐 게 없으면 다시 그리지 않음(rc=0)" · "바뀔 때만 한 번(rc=1)" 검사 추가.

### 4) 검증·배포
- `parity 35 / run 368 / live_urls 19` 전부 0 실패.
- `expected_model.json` days 는 시트가 실제로 바뀐 것(`9:10 박찬영` 구간 `남 평동` → `해남 평동`) 때문에 `regen_expected.py`로 다시 만들었다.

## v7 (2026-12-12 16:0x) — 새 날짜 탭·지운 탭 10초 동기화 · 탭 이름 날짜 · v7 한 번짜리 정리

- **탭 이름으로 날짜 읽기** (`core.js` `dayFromTabName`): 탭을 복사해 이름만 바꾸면 안의 제목이 예전 날짜(`12월 14일 (월)`)로 남아 12/15 탭이 12/14 로 두 번 나오던 문제. 이제 `12-15`·`12/15`·`12.15`·`12월 15일`·`12월15일`·`12-15 (사본)` 모두 인식하고, 이름에 날짜가 있으면 그 날짜를 먼저 믿는다(이름에 날짜가 없으면 제목). `buildModel` 은 이 날짜로 day 를 만들고, `probeDate` 도 이름 날짜를 인정한다.
- **탭 추가·삭제 동기화**: 폴링이 2번째(10초)마다 `/edit` 탭 목록을 읽어 → 새 탭은 바로 fetch 해서 날짜 목록에 넣고, **사라진 탭은 `LD.map`·`localStorage(ds.tab.v1.*)`·`LD.names` 에서 지운다**. 보던 날짜(`S.date`)가 사라졌으면 `defaultDate()` 로 이동. (지운 탭을 같은 회전에서 다시 읽어 되살리는 일이 없게 `gone` 은 want 에서 뺀다.)
- **v7 한 번짜리 정리** (`migrateOnce`): `ds.migrated.v7` 플래그가 없으면 `ds.edits.v1` 을 비우고 플래그를 저장 — 구버전·시험 중에 쌓인 임시 수정이 시트 원본 행(예: `09:05 김금숙`)을 가리는 문제를 새로고침 한 번으로 해결. 이후 실행부터는 건드리지 않는다.
- 폴링 간격: 5초(보던 날짜 탭) / 10초(탭 목록) / 60초(모든 탭). `/edit` 페이지가 gzip 73KB 라 매 5초는 무리여서 10초로 뒀다.
- 검증: `sttest` 20·21번 묶음 추가(탭 이름 날짜 11항목, 새 탭 등장·이름 탭으로 쓰기·탭 삭제·날짜 이동·캐시 삭제 12항목, v7 정리 9항목). `parity 35 / run 312 / live_urls 19` 전부 0 실패.

## v6 (2026-12-12 15:0x) — Apps Script 자동 연동(기본 주소) + 5초 폴링 + 응답 확인

- **기본 주소 내장**: `DEFAULT_SCRIPT_URL` 에 배포된 웹 앱(`…/AKfycbzMhKyEzeuYJpu70…/exec`)을 박았다. `ds.script.v1` 이 비어 있으면 언제나 이 주소를 쓴다 → 새 기기·새 브라우저도 ⚙ 설정에서 아무것도 안 해도 첫 접속부터 시트 양방향 연동. 설정 칸을 비우고 저장해도 기본 주소로 돌아온다(`saveScriptUrl`).
- **응답을 읽는 POST**: 예전 `mode:'no-cors'` 는 응답이 불투명해 성공 여부를 몰랐다. 이제 `Content-Type: text/plain;charset=utf-8` **단순 요청**(preflight 없음)으로 보내고 302→echo 리다이렉트를 따라가 JSON `{ok:…}` 을 읽는다(두 응답 모두 `access-control-allow-origin: *`).
  - `ok:true` → `시트에 저장했어요` / `시트에서도 지웠어요`, `ok:false` → `시트에 넣지 못했어요 · <이유>`, 응답을 못 읽으면(opaque·CORS 실패) `no-cors` 로 한 번 더 보내고 `시트로 보냈어요 · 확인은 잠시 뒤`.
  - 같은 요청을 두 번 보내도 Apps Script 가 중복을 막는다(add: `already exists`, edit: `row not found (edit)`, del: `row not found (already gone)`).
- **기기 수정 기록 자동 정리**: 시트를 다시 읽을 때(`dropConfirmedEdits`) 시트에 이미 반영된 `EDITS` 항목을 지운다. add/edit 는 (시간·이름·구간, 메모가 있으면 메모까지) 일치, del 은 그 행이 사라졌을 때만. 실패한 읽기(LD.map 이 옛것)에서는 지우지 않는다. 쓰기 성공 직후에는 그 탭만 다시 읽어(`refreshTabThen`) 바로 정리한다.
- **5초 폴링**: `setInterval(pollTick, 5000)` — 화면이 보이고(`visibilityState==='visible'`) 바텀시트가 닫혀 있고(`SHEET_OPEN`) 다른 읽기가 없을 때(`LOADING`)만. 보던 날짜 탭 하나만 조용히 다시 읽고, 12번째(60초)마다 탭 목록+13탭 전체. 데이터가 실제로 달라졌을 때만 `rebuild()+renderAll()`(로딩 바·토스트 없음).
- 설정 문구·README 갱신. `apps-script.gs` 는 배포본과 같게 그대로 둠(메모는 시트에 안 씀 → 메모 있는 수정은 기기 기록으로 남아 정리되지 않는다).
- 검증: `sttest` 19번 묶음 41항목 추가(기본 주소·POST 헤더/본문·거부/불투명/실패·폴링 쉼/반영/정리). `parity 35 / run 274 / live_urls 19` 전부 0 실패.
- 실제 Apps Script 확인(curl): GET `{"ok":true,"service":…}`, 그리고 쓰기 없는 경로로 전체 경로 검증 — `secret` 틀림·`action` 틀림·없는 탭(`tab not found: __test__`)·실재 탭 `12-14` 에 없는 차량(`vehicle column not found: 0000`)·없는 행 수정(`row not found (edit)`), 모두 200 JSON.

## v5 (2026-12-12 13:00) — 설정 ⚙ 에 `기기 임시 수정 지우기`

- 설정 시트에 행 추가: 제목 `기기 임시 수정 지우기`, 부제 `이 기기에만 저장된 수정 N건 · 지우면 시트 원본대로`(0건이면 `임시 수정 없음 · 시트 원본과 같음`), 오른쪽 빨간 `지우기` 칩.
- `data-act="clearEdits"` → `clearEditsTap()`: 1번째 탭은 무장(`한 번 더`, 3.5초 뒤 풀림 — 삭제 확인과 같은 2단계), 2번째 탭에 `EDITS.items=[]` → `saveEdits()` → `rebuild()` → `renderAll()` → 토스트 `기기 수정 기록을 지웠습니다`.
  모델은 `rebuild()`가 `buildModel(LD.map)` 로 원본에서 다시 만들므로 시트 원본 그대로 돌아온다(계획서의 `MODEL=applyEdits(RAW_MODEL)` 에 해당). 0건이면 버튼 `disabled`.
- `renderEditCount()` 를 `renderAll()` 과 설정 열기(`act==='settings'`)에서 호출. CSS `.chip.danger` / `.chip.danger.on` / `.setrow .chip[disabled]{opacity:.55}` 추가.
- README 사용법·알아둘 점에 항목 추가.
- 검증: `sttest` 에 **18번 묶음 16항목** 추가(건수 표시 → 무장 → 무장 중에는 안 지움 → 두 번째 탭에 0건·localStorage 비움·토스트·목록에서 사라짐·시트 원본 건수 복귀 → 빈 상태 안내 → 다시 열어도 유지). `parity 35 / run 229 / live_urls 19` 전부 0 실패.
- 배포: `214490f`(버튼 도입) → `481cfa5`(비활성 대비 0.4→0.55). live `index.html` 로컬 빌드와 **바이트 동일**, 200 OK.
- 실제 브라우저 검증(이번엔 브라우저 사용 가능): 배포본에서 `13:00 테스트` 1건 추가 → 설정에 `1건` 표시 → 두 번 탭 → 목록 14→13건·`임시 수정 없음`·토스트, 새로고침 후에도 13건 유지. 밝게/어둡게 스크린샷 `downloads/배차앱-설정-임시수정-지우기-*.png`.

2026-12-12. 미니앱(v4, `work/app/`)과 별개로, **백엔드 없이 브라우저가 구글 시트를 직접 읽고 쓰는** 정적 웹앱.

## 파일

| 경로 | 설명 |
|---|---|
| `work/standalone/index.html` | 앱 전부 (CSS·코어 파서·UI 인라인). 이 파일 하나로 동작 |
| `work/standalone/src/` | 조립용 원본: `shell.html`(head+CSS+마크업, `@@CORE@@` 자리) + `core.js` + `app.js` + `build.py` |
| `work/standalone/apps-script.gs` | 시트에 배차를 써 넣는 Apps Script (사용자가 시트에 붙여 배포) |
| `work/standalone/manifest.webmanifest`, 아이콘, `sw.js` | PWA·아이콘·오프라인 껍데기 |
| `work/standalone/README.md` | 사용·배포 안내 (저장소에도 올라감) |
| `work/standalone/preview.html` | (개발용, 저장소 main 에는 안 올림) 390px 프레임 미리보기. `?dark=1`, `?open=run\|tel\|cal\|settings\|memo\|contact`, `?sha=<커밋>` |
| `work/sttest/` | 검증 도구. `tabs/`=시트 CSV 스냅샷, `edit.html`, `expected_model.json` |

`index.html` 은 반드시 `python3 src/build.py` 로 다시 만든다(직접 고치면 다음 조립에서 사라짐).

## 구조 (index.html)

- `<script id="core">` — `sheetparse.py` + `app.py` 이식. DOM·네트워크 없는 순수 함수:
  `gridFromCsv` / `gridFromGvizJson` / `classifyGrid` / `parseDispatch` / `parseCalendar` /
  `parseRoster` / `parseHolidays` / `cleanName` / `cleanAddr` / `mapQuery` / `inferYear` /
  `sheetRunKey` / `buildModel` / `choOf`(초성) / `digitsOf`.
- `<script id="app">` — 네트워크·캐시·상태·렌더. **ES5 만** 쓴다(dukpy 로 실제 실행해 테스트하려고).
- 데이터 경로: `XHR GET /edit` → `docs-sheet-tab-caption` 정규식으로 탭 이름 → 탭마다
  `gviz/tq?tqx=out:csv&sheet=<이름>` → 실패하면 **JSONP** 폴백. `docs.google.com` 이 Origin 을 되돌려 주므로
  GitHub Pages 에서 XHR 로 읽힌다(`Origin: null`, 즉 file:// 에서는 막히므로 JSONP 폴백).
- 캐시: `localStorage` — `ds.tabs.v1` / `ds.tab.v1.<탭>` / `ds.done.v1`(완료) / `ds.pref.v1`(글자·테마·차량) / `ds.edits.v1`(내가 적은 일정) / `ds.script.v1`(Apps Script URL) /
  **`ds.auth.v1`(잠금 통과 기록 = PASS_HASH)**.
- **캐시는 화면을 먼저 그려 주는 용도 + 오프라인 폴백으로만** 쓴다. 앱을 열 때(`startApp`)와 화면으로 돌아올 때
  (`visibilitychange === 'visible'`, 3초 디바운스) **탭 목록과 13탭을 무조건 네트워크에서 새로 읽는다**(TTL 스킵 없음).
  그래서 시트를 고치면 앱을 다시 열기만 해도 바로 반영된다. 캐시로 먼저 그리므로 깜빡임 없이 뜨고, 자동 새로고침 동안에는 로딩 바를 띄우지 않는다.

### 디자인 (2026-12-12 전면 업그레이드)

- Pretendard Variable CDN + 시스템 폰트 폴백, 자간 `-0.03em`(제목)·`-0.02em`(본문), `tabular-nums`(시간·번호·%). `data-fs` 3단계는 root font-size(14/16/19px)라 전체가 같이 커진다.
- 토큰: 캔버스 `#F4F5F7` / `#0E1014`, 카드 `#FFFFFF` / `#181B22`, 헤어라인 `rgba(15,23,42,.06)`, 섀도 `0 1px 2px + 0 2px 8px`.
- 헤더·탭바는 글래스(`backdrop-filter: saturate(180%) blur(20px)`), 헤더 아래 **진행률 카드**(`남은 N건 / 전체 M건` + % + 블루 그라데이션 바).
- iOS 식 **세그먼트 컨트롤**(`전체 · 3329 · 5988 · 3439`, 선택 세그먼트만 흰 카드+그림자).
- 배차 행은 카드: `:active{transform:scale(.985)}`, 시간(1.05rem/750) + **차량 번호판 필**(`5988` 테두리 박스 + 색 점), 이름/구간/전화(작은 수화기 아이콘), 오른쪽 완료 원.
- 바텀시트: 드래그 핸들, `sheetup` 슬라이드업 애니메이션, veil 블러. 상세 시트는 **시그니처 블루 전화 버튼**(번호가 버튼 글자) + 네이버/카카오/구글 3종 그리드 + 복사 버튼.
- 이모지 없음, 아이콘은 전부 인라인 SVG 라인(1.75~1.9 stroke).

### 일정 추가·수정·삭제

- `EDITS.items` 에 `{op:'add'|'edit'|'del', date, from, tab, veh, key, src:{time,name}, val:{time,name,route,memo}}` 를 순서대로 쌓고,
  `buildModel()` 결과 위에 `applyEdits()` 가 덮어 그린다(빌드마다 사본을 만들어 원본 시트 모델을 오염시키지 않는다 — `cloneDays`).
- 행 식별: 키(`s|날짜|차량|시간|이름`, 앱이 만든 행은 `x|…`) → 없으면 `src`(원래 시간·이름)로 다시 찾는다.
  시트가 나중에 갱신돼 키가 바뀌어도 수정·삭제가 이어지고, 시트에 이미 반영된 `add` 는 중복으로 들어가지 않는다.
- 삭제는 **두 번 눌러** 확인(3.5초 지나면 풀림). 헤더 `＋` 로 추가, 상세 시트에서 수정·삭제.
- 시트 연동: `SCRIPT_URL`(=`DEFAULT_SCRIPT_URL` 또는 설정에서 저장한 `ds.script.v1`)이 있으면
  `{secret:'pickle-bus-2026', action:'dispatch', op, tab, veh, name, time, route, matchTime, matchName}` 를
  `Content-Type: text/plain;charset=utf-8` 로 POST(preflight 회피, `mode:'no-cors'`). 없으면 "앱에 저장됨 (시트 연동은 설정에서 연결)".
  - 기존 테스트 `ok(!has(APP,'fetch('))`(시트 읽기는 XHR+JSONP) 를 지키려고 fetch 는 `window.fetch` 를 변수에 받아 호출한다.

### 비밀번호 잠금

- `var PASS_HASH` 가 비면 잠금 없음. 있으면 `boot()` 이 잠금 화면만 보여 주고 데이터를 읽지 않는다.
- 입력 → `sha256Hex`(`crypto.subtle.digest` 있으면 그것, 없으면 **순수 JS SHA-256 폴백**) → 일치하면 `ds.auth.v1` 에 해시 저장 후 `startApp()`.
- 비밀번호 `86698669` → `6c3248ec202767220012de58babcb60795c920f31cdf70c61545f731a99aa4ea` (2026-12-12 v12 에서 `+86698669` 에서 바꿈 — 숫자만).
  `run.py` 15번 항목이 `sha256Pure('86698669')` 와 표준 벡터(`abc`), `+86698669` 거부, 예전 해시 기기 재잠금을 검사한다.
- `ds.auth.v1` 에는 `PASS_HASH` 를 그대로 넣으므로, **비밀번호를 바꾸면 모든 기기가 한 번 다시 잠긴다**(예전 해시 ≠ 새 해시). 잠금을 풀 수 있는 값은 해시뿐이고 비밀번호 원문은 파일에 없다.

## 검증 (전부 통과)

```
cd work/sttest
python3 parity.py      # 코어 파서 13탭 + 도우미 → 파이썬 원본과 값 동일 (35)
python3 run.py         # index.html 을 DOM 스텁(dukpy)에서 실행 (458)
python3 live_urls.py   # 앱이 만드는 URL 그대로 실제 시트를 받아 CORS·파싱·모델 일치 (19)
python3 ../standalone/tools/gstest.py   # Apps Script add/edit/del·병합·시간표기 (40)
```

- `run.py` 는 1~14(기존 화면·검색·전화/지도·달력·설정·오프라인) + **15 잠금** + **16 추가·수정·삭제** + **17 열 때마다 최신 시트**(캐시가 있어도 13탭을 다시 요청, 화면 복귀 3초 디바운스).
  잠금 때문에 일반 테스트는 `reset()` 에서 `ds.auth.v1` 을 미리 심어 '이미 통과한 기기'로 시작한다.
- `live_urls.py` 는 `expected_model.json`(파이썬 `app.build()` 결과 스냅샷)과 비교한다. **2026-12-12 에 시트가 실제로 고쳐져**(구간에서 '구'·'해남'이 빠지고 시간이 `9:05` 처럼 한 자리로 바뀜) `days` 부분을 그 시점 시트 기준으로 파이썬 결과에서 다시 만들었다. 시트가 또 바뀌면 같은 방법으로 다시 만들어야 한다(`work/app` 의 `read_sheet` + `merge_days`).
- 실제 브라우저(390px, 2026-12-12)에서 픽셀 확인: 잠금 카드, 배차 목록, 상세 시트, 추가 시트, 연락처, 달력, 다크 모드, 그리고 **배포본에서 `+86698669` 입력 → 열림 → 새로고침 자동 통과**까지 확인.

## 배포 상태

- 저장소 `chan19850228-blip/haenam-bus` (public) `main`. **GitHub Pages 켜짐(status: built)** → `https://chan19850228-blip.github.io/haenam-bus/` **200 OK**.
- 배포본 `index.html` 은 로컬과 바이트 동일(md5 일치) 확인.
- (Pickle GitHub App 권한으로는 Pages API 가 403 이라, Pages 는 사용자가 Settings → Pages 에서 직접 켰다.)

## 못 한 것 / 확인 필요

- **실제 시트에 쓰는 것까지는 확인하지 않았다**(기존 배차 데이터를 건드리지 않으려고). 대신 배포된 `doPost` 의 인증·탭 찾기·차량 열 찾기·행 찾기·응답 JSON 경로를 쓰기 없는 요청으로 모두 확인했고, 실제 브라우저(GitHub Pages)에서 앱의 `postScript` 로 `tab=__test__` 를 보내 `{"ok":false,"error":"tab not found: __test__"}` 를 받는 것까지 확인했다(v6·v7). 실제 쓰기는 앱에서 시험용 배차 **1건 추가 → 상세에서 삭제**로 한 번 확인하면 된다.
- `sttest/expected_model.json` 의 `days` 는 2026-12-12 15:00 시트 기준으로 다시 만들었다(탭: `12/10`·`12/11`·`12-14`·`12-15`·사본·달력·명부). 사용자가 시트를 계속 고치는 중이라 **live_urls 는 자주 흔들릴 수 있다** — 그때는 위 재생성 스크립트(같은 방식)를 한 번 돌리면 된다.
- 새로 만든 `12-15` 탭은 12-14 탭을 복사해 이름만 바꾼 것이라 **안의 제목셀은 아직 `12월 14일 (월)`** 이다. 앱은 이제 탭 이름을 믿어 12/15 로 보여 준다(제목을 고쳐도 그대로).
- 잠금은 화면을 가릴 뿐, 시트 자체는 여전히 "링크가 있는 사용자" 공개다(주소+비밀번호를 아는 사람은 명부까지 볼 수 있음).

## 설치 안내 페이지 (`/install`, 2026-12-13)

직원에게 **카카오톡 링크 한 줄**로 앱을 배포하려고 만든 정적 안내 페이지. 카톡은 `.apk` 직접 첨부를 막는다.

- 주소: **https://hn-puls.github.io/install** = **https://hn-puls.github.io/install.html** (같은 파일 두 벌, etag 동일)
- 원본: `work/standalone/src/install.html` → `python3 src/build_install.py [배포폴더]` 가 `install.html` 과 `install/index.html` 을 **바이트까지 같게** 다시 쓴다.
  - `install/index.html` 에서 상대 경로(`./app.apk`)는 `/install/app.apk` 로 깨지므로 **사이트 루트 경로**(`/app.apk`, `/icon-192.png`)만 쓴다. 빌드 스크립트가 상대 경로를 발견하면 중단한다.
  - 빌드 스크립트가 **직책 비밀번호(8자리)가 들어 있으면 중단**한다. 공개 페이지에는 `전달받으신 직책별 비밀번호를 입력해 주세요` 만 둔다.
- 화면: 화이트+블루(#3182F6, 앱과 같은 토큰)·Pretendard Variable·480px 카드형. 아이콘 + `hn-puls` + `해남군시각장애인플러스지원센터 배차 일정`.
- UA 로 갈라지는 화면 (`navigator.userAgent`, 미리보기는 `?ua=kakao|kakao-ios|ios|android`)
  - **카카오톡(안드로이드)**: 맨 위 앰버 경고 `카카오톡 안에서는 앱 설치 파일이 받아지지 않을 수 있어요` + `Chrome으로 열기`(`intent://hn-puls.github.io/install#Intent;scheme=https;package=com.android.chrome;end`) + `⋮ → 다른 브라우저로 열기`
  - **카카오톡(아이폰)**: `카카오톡 안에서는 홈 화면에 추가가 안 돼요` + `⋯ → Safari로 열기`
  - **아이폰**: 설치 파일 카드·안드로이드 3단계 카드를 숨기고 `Safari → [공유] → [홈 화면에 추가]` 3단계 + `hn-puls 바로 열기`
  - **안드로이드/PC**: `안드로이드 앱 다운로드 (.apk)` → `/app.apk` (`download="hn-puls.apk"`) + `설치 없이 웹으로 바로 열기`, 3단계(파일 열기 → 출처를 알 수 없는 앱 허용 → `세부정보 더보기 → 무시하고 설치`), 비밀번호 안내.
- `sw.js` **v7**: `/\\.apk$/` 요청과 `/install*` 요청은 `respondWith` 없이 그대로 네트워크로 보낸다. 오프라인 폴백(`index.html`)은 `request.mode === 'navigate'` 일 때만 — 예전에는 아무 GET 실패에나 앱 껍데기를 돌려줘 설치 파일이 앱 화면으로 바뀔 수 있었다.
- 검증
  - `python3 work/standalone/tools/installtest.py` — 정적 30 + UA 6종 화면 선택 29 = **59 통과 / 0 실패** (스크립트를 dukpy 로 실제 실행).
  - `sttest/run.py` 650 · `parity.py` 35 · `gstest.py` 91 전부 0 실패 (sw 캐시 이름 검사는 v7 로 갱신).
  - 라이브: `/install`·`/install.html` **200**, 둘 다 로컬과 md5 동일, `/app.apk` `application/vnd.android.package-archive` 2,422,830 B.
  - 실제 브라우저(390px): 안드로이드·카카오·아이폰·카카오+아이폰 화면 확인, 가로 스크롤 없음(`scrollWidth <= innerWidth`), 아이콘 192 로드. 서비스 워커가 켜진 상태(앱 먼저 방문)에서도 `/install.html` 이 앱 화면으로 바뀌지 않는다.
