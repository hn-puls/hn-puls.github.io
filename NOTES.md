## APK v2.1.20 알림 규칙 (2026-12-30) — **출발지 기준 출발 전 알림: 영암에서 출발하면 15분 전이 아니라 50분 전** (Android `ReminderRule.kt` 만 변경 · 웹 `index.html`·`sw.js`·TV·Apps Script 변경 없음 · APK 재빌드 대기)

chris 님 지시(2026-12-30 14:58, 캡처 `attachments/2026-12-30/1000096499-…jpg` — 오후 2:55 「[3329호 15분 전] 15:10 전… / 영암 은광 → 구교 공간」·「[3329호 15분 전] 15:10 김… / 영암 은광 → 해리 주공」): **"(기준지:해남) 영암에서 출발이면 50분전에 알림가게해야지 / 15분전에 이야기하면 어떻게하냐"**

### 1) 원인 — 네이티브 APK 로컬 미리알림이 출발지를 안 보고 도착지만 봤다
- 캡처의 `[차량호 N분 전] 시각 이름` 형식은 **Android 앱의 로컬 미리알림**(`DispatchMonitorService.processReminders` → `ReminderRule.title/body`) 한 곳에서만 만든다. 웹(`index.html`)·`sw.js` 에는 로컬 리마인더 계산이 없고, 서버 푸시(`apps-script.gs` `farRemindRule_`)는 제목이 「⏰ 50분 뒤 영암권 출발」 형식이다.
- `ReminderRule.minutesBefore()` 는 2) 도착지가 목포·영암(남악·삼호) → 50분, 3) 그 밖의 관외(`LONG_PLACES`) → 15분 차례라 **`영암 은광 → 구교 공간`(출발지 영암·도착지 해남)이 3)에 걸려 15분 전**으로 떨어졌다.
- 서버 푸시 `farRemindRule_` 는 이미 출발지 기준 6단계다 — 같은 두 구간을 dukpy 하니스로 돌려 보니 **`rem50` / 50분**으로 맞다. 그래서 고칠 곳은 Android Kotlin 한 곳.

### 2) 수정 — `android/app/src/main/java/io/github/hn_puls/app/ReminderRule.kt`
- `minutesBefore()` 에 **출발지 기준 5단계**(`originLead(from)`)를 2) 자리에 추가 — 앱 `지금` 배지 `nowWinMin` · Apps Script `farRemindRule_` 과 같은 지역 목록:
  - **영암권(영암·은광·강진·완도·진도·장흥) 출발 → 50분 전** · **목포권(목포·무안·신안·나주·함평) 출발 → 60분 전** · 광주권·그 밖의 장거리(화순·순천·여수·전주·서울…) 출발 → 90분 전. 여러 곳이 섞이면 더 넓은 쪽. 한 곳만 적힌 줄(도착지 표기)은 출발지가 아니므로 뺀다.
  - 새 상수 `MIN_MOKPO_ORIGIN = 60` · 지역 표 `ORIGIN_NEAR`·`ORIGIN_MOKPO`·`ORIGIN_FAR`. 나머지 규칙 순서와 값(광주 탑승 90 · 해남 출발 목적지 목포·영암 50 · 해남 출발 장거리 15 · 면 20 · 읍내 10)은 12-16 지시 그대로.
- 결과: `영암 은광 → 구교 공간` · `영암 은광 → 해리 주공` 15 → **50** (`[3329호 50분 전] 15:10 이름` · 본문 `영암 은광 → 구교 공간`). `목포 - 해남` 15 → 60(`1시간 전`) · `순천/서울 → 해남` 15 → 90.
- **해남 출발 → 영암·목포 도착은 50 그대로** — 12-16 chris 님 지시 "장거리 해남에서출발 해서 목적지가 목포 영암이면 50분전 알림"과 기존 단위시험(`구교 공간 - 영암 은광` 50)·서버 푸시(50)가 일치하므로 바꾸지 않았다(양방향 50).
- `GRACE_MIN = 15`(알림 시각 ~ +15분 창)는 그대로 — 50분 선행이면 창은 「50분 전 ∼ 35분 전」이다. 기존 목적지 목포·영암 50분 줄과 같은 창이라 그대로 두었고, 알림 창이 지난 뒤에 새로 적힌 배차는 울리지 않는다(기존 50분 줄과 같은 성질).

### 3) 시험
- `android/app/src/test/java/io/github/hn_puls/app/ReminderRuleTest.kt` — **4개 추가(13 tests OK)**: `originYeongamIs50`(영암 은광 → 구교 공간 / 해리 주공, 은광학교, 강진·완도·진도·장흥, 제목 `[3329호 50분 전] 15:10 …`) · `originMokpoIs60`(목포·무안·신안·나주·함평 → `1시간 전`) · `originGwangjuAndFarIs90`(순천·여수·화순·서울·담양·부산) · `originHaenamStaysShort`(해리 주공 → 구교 공간 10 · 산이 20 · 구교 공간 → 영암 50).
  - 실행: JDK17 + gradle 동봉 kotlinc 1.9.23(`K2JVMCompiler`) + JUnit 4.13.2 (이 환경에 kotlinc 배포판이 없어 `~/.tools/gradle-8.9/lib` 의 kotlin-compiler-embeddable 로 컴파일) — **OK (13 tests)**.
- `tools/test_v45_features.py` 에 서버 규칙 잠금 2줄 추가(`영암 은광 → 구교 공간`, `영암 은광 → 해리 주공` → `rem50`/50) — **통과 99 · 실패 0**.
- `tools/test_notifier_icon.py` **316항목 실패 0**.

### 4) 빌드·배포 상태 (⬜ 스테이징 APK v2.1.20 빌드 완료 · 공개 교체는 승인 대기)
- 폰에 깔린 APK 는 **v2.1.19**(versionCode 23)이고, 저장소 소스는 이미 **v2.1.20 / versionCode 24** 빌드 대기분이다(5330 대체 파싱 포함). 이 수정도 그 v2.1.20 에 들어간다 — `build.gradle.kts` 버전 변경 없음.
- 빌드 완료(스테이징 `work/hn-puls-return-build/apkout2120/`): `app.apk` 2,296,757 B sha256 `db39b01211aa2cd04450a34f3ead34b3cdb139f59846dea780202963276a6d0a` (`io.github.hn_puls.twa` 24/2.1.20) · `admin.apk` 2,305,633 B sha256 `61c545b84e8193633c5b9452d6dd9db2dec135e4334fac4f62ccc9a5a862699f` (`io.github.hn_puls.admin` 24/2.1.20) · 서명 인증서 SHA-256 `324f20e3…aaac`(v2.1.19 와 같은 키 → 덮어쓰기 설치 가능) · `apksigner verify` 통과 · `aapt2 dump badging` 확인.
  - 명령: `work/hn-puls-return-build/build-2120.sh` (오프라인 gradle 8.9 + JDK17 + android-sdk 34 · `GRADLE_USER_HOME=work/hn-puls-android/?/.gradle` · 키 암호는 기존 파일 `/workspace/downloads/배차일정-apk/keystore-password.txt` → 환경변수로만, 기록·화면에 안 남김).
  - gradle 단위 시험 두 갈래 `testStandardReleaseUnitTest`·`testAdminReleaseUnitTest` **각 83 tests 0 fail**(ReminderRuleTest 13 포함) — `work/hn-puls-return-build/test-2120.sh`.
- **공개 교체는 아직 안 함**(v2.1.20 은 12-25부터 빌드 결정 대기 중이던 5330 대체 파싱도 함께 들어간 판이라 임의로 공개하지 않았다). 승인 시: `apkout2120/app.apk`·`admin.apk` → 저장소 루트 교체 · `build.json` `apk` `v2.1.20` · `install/index.html`·`install.html` `data-apk-ver` `v2.1.20` · `tools/test_install_ver.py`·`test_web_notif_guide.py`·`test_morning_alarm.py` 기대값 갱신 · NOTES v2.1.20 기록 · 커밋·푸시.
- 웹(`hn-puls.github.io` Pages)·`sw.js` 버전·Apps Script 재배포·TV 변경 **없음** — 서버 푸시는 이미 출발지 기준 6단계다.

---

## TV 장거리 순서 (2026-12-29 17:10) — **TV 관제 하단 상태 줄 가운데 장거리 순서 자동 연동** (TV_VER `tv261214-20261229T171048-06c4be6f61` · tv-ver.json 동일 · sw/앱 변경 없음 · 커밋 `832e691`)

chris 님 요청(2026-12-29 16:55, 지니 전달): "이거 자동연동되게 넣어줘 티비용에다가 하단중앙부분 장거리 순서 연동" — 시안은 TV 하단 상태 줄 가운데 파란 굵은 글씨 `12.23-3329 / 12.24-3439 / 12.28-5988`.

### 1) 계산 — 메인 앱과 같은 데이터·같은 규칙 (앱 `index.html` 변경 없음 · Apps Script 재배포 없음)
- **TV 가 이미 5초마다 읽는 배차표(action=read)의 O~R열 「장거리 3건」 표**(예: `12.23-3329 / 12.24-3439 / 12.28-5988`)를 이력으로 쓴다. 정규식·해석은 앱 `longQueueFromTail` 과 같다(`LONG_TAIL_NOTE_RE`, 슬래시·쉼표·가운뎃점 구분, 기본 순환 `3439 → 5988 → 3329` 밖의 5330 등은 제외).
- **실제 장거리 운행 규칙**(`longRunHit`)도 앱과 같다 — 관외 지명(`longPlaceHit`)이 있고 `은광` 통학이 아니며 취소가 아닌 줄. 화면에 걸린 배차표가 **오늘**이면 그 탭의 오늘 실제 장거리 운행도 오늘 날짜로 반영한다(앱 `longActualRuns` 와 같은 규칙). 내일 이후 날짜의 메모 토큰·배차는 이력으로 치지 않는다.
- 차량(3329·5988·3439)마다 **가장 최근 날짜**를 골라 오래된 날짜 → 최신 날짜 순으로 `M.D-차량번호`(앞자리 0 없이)를 ` / ` 로 잇는다 — **왼쪽이 다음 차례(LRU 순번)**. 일부 차량 이력이 없으면 있는 차량만, 하나도 없으면 빈 글자(숨김 — 날짜를 지어내지 않음).
- 날짜가 바뀌면(자정·오늘 탭 → 내일 탭 전환) 5초 폴링의 `render()` 가 그대로 다시 계산하므로 새로고침 없이 따라온다.

### 2) 화면·디자인 (tv261214 유지)
- `tv.html`·`tv/index.html`(바이트 동일) 하단 `.foot` 에 `<span class="longord" id="longord">` 추가 — 왼쪽 `● 연결됨 · 5초마다 자동 갱신  마지막 갱신  tv261214` 와 오른쪽 `접속 직책 · 로그아웃` 은 **그대로**, 가운데 `left:50% + translate(-50%,-50%)` 절대 배치로 화면 정중앙(`#1d4ed8` · 900 · `clamp(15px,1.55vw,30px)` — 1483px 에서 약 23px, 시안 22~24px). 상단바·3칸 차량 카드·우측 예약 패널·색·글씨 크기 변경 없음.
- `fitLongord()` — 양옆(왼쪽 상태 문구·오른쪽 직책)과 겹치지 않게 남는 폭이 모자라면 그 자리에서 글씨를 줄이고(최소 11px), 11px 로도 안 들어가면 그 상태에서만 숨긴다(예: 1280×720 에서 연결 끊김 문구가 길어졌을 때 16.1px 로 줄어 겹침 없음). `:empty` 면 숨김. 좁은 화면(≤760px)은 상태 줄 아래 줄 가운데로 내려온다.
- `tv-ver.json` 을 새 `TV_VER` 로 갱신 — 사무실 TV 가 60초 안에 새 판을 받아 스스로 새로고침한다. 판 이름 라벨은 `tv261214` 그대로.

### 3) 시험·검증
- 신규 `tools/test_tv_longord.py` **48 통과 / 0 실패** — longRunHit(관외·은광·취소·관내) · 토큰 파싱(첫 표 하나·5330 제외) · 최근 날짜 정렬/중복·누락·연도 넘김·앞자리 0·같은 날짜 순환 순서 · 오늘 탭 실제 장거리 반영(3329 광주 → 맨 뒤)·은광/관내/취소 제외·내일 탭 미반영 · drawFoot `#longord`·빈 글자 · CSS/마크업 · tv.html=tv/index.html · TV_VER=tv-ver.json.
- 전체 `tools/test_*.py` **39파일 0 실패**(TV 기존 11파일 포함).
- **실제 시트(2026-12-29 17:07 KST, 오늘 탭 `12/29`)**: O~R열 표 = `12.23-3329 / 12.24-3439 / 12.28-5988` → TV 표시 글자와 같음(오늘 장거리 운행 없음). 12/30 탭 표도 같은 값.
- **라이브 검증**(Playwright Firefox, `https://hn-puls.github.io/tv/` 위주임 로그인 · 실제 API): 1280×720 · 1920×1080 각 **10항목 20 통과 / 0 실패** — 글자 `12.23-3329 / 12.24-3439 / 12.28-5988` · 정중앙 offset **0px** · 왼쪽 문구와 86/211px · 오른쪽 직책과 234/416px 여유(겹침 없음) · clip 0 · 스크롤 없음(1280×720 · 1920×1080 그대로) · 차량 3칸 그대로 · `#1d4ed8`/900 · 판 이름 tv261214.
- 캡처·측정: `work/hn-puls/verification/tv-live-1280x720.png` · `tv-live-1920x1080.png` · `tv-live-report.json`(개인정보 때문에 커밋 안 함).

### 커밋·라이브 확인
- 커밋 **`832e691`** → `hn-puls/hn-puls.github.io` `main` 푸시. 라이브 `https://hn-puls.github.io/tv/` (HTTP 200 · 218,868 B) 로컬과 바이트 일치 · `tv-ver.json` = `{"v":"tv261214-20261229T171048-06c4be6f61"}`.

---

## v114 (2026-12-25 12:05) — **달력 일정(연차)·예약현황 등록 일시(KST)·등록자 직책 기록·표시 — 수정 시 최초 등록 보존** (웹 sw v113→**v114** · 화면 2026-12-25 12:05 · Apps Script v49→**v50** `BUILD v50-2026-12-25a` · TV 변경 없음)

chris 님 요청(2026-12-25, 지니 전달): 연차·장거리 예약 선착순 확인용으로 **등록 일시(KST `YYYY-MM-DD HH:mm`)와 등록자 직책**을 자동 기록·표시. 편집·수정해도 **최초 등록 일시는 보존**, 수정 일시는 따로 표시.

### 1) 저장 구조 (기존 달력 탭·예약현황 A~I열·파서·TV 그대로)
- **달력 일정(연차·행사)**: 시트 달력 칸 글자는 **그대로** 두고(셀 모양·파서·TV·연차 판정 그대로) 스크립트 속성 `cal.meta.v1.YYYY-MM` 에 따로 남긴다 — 키는 `cal.owners.v1` 과 같은 `YYYY-MM-DD|공백 뺀 글`, 값 `{at,by,mat,mby}`. 속성 값 한도(9KB)를 넘지 않게 달마다 속성 하나로 나눠 담는다. `?action=cal_owners` 응답에 `meta` 를 함께 싣는다(앱은 이 한 번의 응답으로 작성자·등록 일시를 모두 받는다).
- **예약현황**: A~I열(날짜·구분·시간·이용자·출발·도착·차량·비고·상태)은 손대지 않고 오른쪽 **J~M열**을 더한다 — `등록일시 | 등록자 | 수정일시 | 수정자`. 머리글이 없으면 `reserveMetaEnsure_` 가 머리글·너비·글자서식만 붙인다(데이터 줄 A~I 그대로). `reserveRows_`·`GET ?action=reserve` 행에 `regAt·regBy·modAt·modBy` 가 실린다(네이티브 앱은 기존 필드만 읽어 그대로 호환).
- **비공개 활동기록 시트 연계 검토**: 활동기록은 ①12-12 이후만 있고 ②기존 연차(예: 12월 달력의 연차 줄)는 시트에 직접 적혀 기록이 없으며 ③줄이 글자라 달력 칸·예약현황 줄과 1:1 로 이어지지 않고 ④관리자 전용이라 직원 화면에 띄우려면 별도 권한이 필요하다 → 저장소로는 쓰지 않는다. 활동기록의 `일정 추가/수정/삭제`·`예약 추가/수정` 감사 줄은 지금처럼 그대로 남는다.
- 예전부터 시트에 있던 일정·예약(기록 없음)은 수정해도 **등록 일시를 지어내지 않는다**(빈 값).

### 2) Apps Script v50 (`apps-script.gs`, 편집기 Code·Admin·More 갱신 후 배포)
- `stampMinute_()` = KST `YYYY-MM-DD HH:mm` · `calMetaGet_/Put_/Del_/Rec_`·`calMetaLoadAll_` 신설.
- `applyCalendar`: add → `{at: 지금, by: 작성 직책}` · edit → 기존 `at·by` 보존 + `{mat: 지금, mby: 직책}` · del → meta 삭제. 응답에 `regAt·regBy·modAt·modBy` 추가.
- 예약현황: `reserveApply` add → J/K 에 등록일시·등록자 · edit·dispatch → J/K 보존, L/M 에 수정일시·수정자 · `reserveSyncNotes_` 시트 전달사항 자동연동도 새 줄에 등록일시·등록자(`시트 편집`), 고친 줄은 등록 보존·수정 기록. `reserveSheet_` 새 탭은 13열 머리글, `reserveReseed` 는 J~M 도 비운다.

### 3) 웹 (`index.html`)
- `parseReserve` 가 머리글 이름으로 `등록일시·등록자·수정일시·수정자`(J~M)를 읽는다(9열 옛 시트면 빈 값 — 그대로 동작).
- 표시 「등록 2026-12-25 11:52 · 대리 · 수정 2026-12-25 13:01 · 대리」(`.cmeta`·`.rmeta`): ①달력 날짜 상세(일정·연차 줄 + 장거리 예약 줄) ②달력 고치기 목록(작성자 배지 옆) ③예약 탭 카드 ④예약 수정 창(`#r_meta`).
- `CALOWN.meta` — `loadCalOwners()` 가 `cal_owners` 의 `meta` 도 받고, 앱 열 때(`finishLoad`)·달력 탭에 들어올 때·저장 뒤에 새로 받는다.
- `resDelete` 되돌리기 백업에 등록·수정 칸도 포함.

### 4) 네이티브 APK — **재빌드 필요 없음**
- 달력 칸 글자·예약현황 A~I열·`?action=reserve` 기존 필드가 그대로라 Android v2.1.19/2.1.20(대기) 네이티브 파서·알람은 그대로 동작한다. 등록 일시 표시는 웹 화면이라 APK 웹뷰에 바로 반영된다.

### 5) 시험·검증
- 신규 `tools/test_reg_meta.py` **52 통과 / 0 실패** — 달력 add(등록 11:52·대리)·edit(최초 보존+수정 13:01)·del(meta 삭제)·옛 일정(등록 지어내지 않음) · 예약 add/edit/dispatch·9열 옛 시트 머리글 자동·예약현황 자동연동(신규 등록·수정 시 등록 보존) · 웹 parseReserve(J~M)·달력 상세·고치기 목록·예약 카드·예약 수정 창·CSS·버전.
- 전체 `tools/test_*.py` **38파일 0 실패**(버전 기대값 v113→v114 · BUILD v50 · `gstest.py` 가짜 PropertiesService 에 getProperties 추가).
- 라이브 편집기 진단(임시 diag50, 실행 후 삭제): `stampMinute_` `2026-12-25 12:09` · cal meta 저장→읽기→삭제 왕복 OK · 예약현황 머리글 J~M 추가됨(`head` 13열·`rows` 19) · 기존 줄 등록 칸 빈 값 확인.

### 커밋·라이브 확인
- 커밋 **`2e7859c`** → `hn-puls/hn-puls.github.io` `main` 푸시.
- `https://hn-puls.github.io/build.json` HTTP 200 · `build: 2026-12-25 12:05` · `sw: hn-puls-shell-v114` · `apk: v2.1.19` · `index.html` · `sw.js`(CACHE `hn-puls-shell-v114`) · `tv-ver.json` 모두 라이브 로컬 바이트 일치.
- Apps Script **버전 50(2026-12-25 12:07)** — 기존 웹앱 URL·배포 ID 그대로. 라이브 `?action=push_key` → **`build: v50-2026-12-25a`** · 무토큰 `?action=tabs` → `unauthorized`.
- 트리거 4개 유지(`pushTick` 1분 · `pushOnChange` · `reserveOnEdit` · `reserveHidePastRows` 매일 04:10 · 오류율 0.01%·0%·0%·0%).
- 예약현황 라이브 머리글 `A1:M1` = 날짜…상태, 등록일시, 등록자, 수정일시, 수정자 (기존 18줄 A~I 그대로).

---

## v113 (2026-12-25 11:30) — **차량 대체 표기 자동 인식: 시간 칸 단독 4자리 차량번호(5330 등) — 그 줄부터 대체 차량 전환 · 원래 차량은 그날 휴무·대체 · TV 관제는 쉬는 차량 칸을 5330(위주임)으로 바꿔 정확히 3칸** (웹 sw v112→**v113** · 화면 2026-12-25 11:30 · TV_VER 갱신 · Apps Script v48→**v49** `BUILD v49-2026-12-25a` · Android v2.1.20/versionCode 24 소스 반영·빌드 대기 · APK 공개본 v2.1.19 그대로)

chris 님 지시(2026-12-25, 지니 전달): 배차 탭 차량 블록의 시간 칸에 `5330`이 단독으로 적혀 있으면(12/23 K6 · 12/24 L21 · 12/28 D8) 그 줄부터 그 블록의 배차를 5330(위주임)으로 자동 전환하고 원래 차량은 그날 쉬는 날(휴무·대체)로 처리. TV 관제판은 4번째 칸을 만들지 않고 쉬는 차량 칸을 5330(위주임)으로 바꿔 **정확히 3칸** 유지.

### 1) 파서 (`parseDispatch` — index.html · tv.html/tv/index.html 공통)
- `vehReplaceNo(cell)` — 시간 칸이 단독 4자리 차량번호(`5330` · `5330.0` · 숫자 5330)면 대체 차량 번호로 읽는다.
- 차량 블록을 읽다가 시간 칸에서 대체 차량 번호를 만나면: 그 블록의 배차를 새 대체 차량 개체(`no: '5330'`, `orig: 원래 번호`)로 옮겨 담고, 원래 차량에는 `by: '5330'` · 결과에 `replaced: {원래: 대체}` 를 남긴다. 표기 줄 자체는 배차·메모로 읽지 않는다.
- 표기 **위** 행은 원래 차량 그대로(12/24 위 08:25·13:00 → 3439, 아래 14:20 두 줄 → 5330). 12/23·12/28 은 표기 아래에만 배차가 있어 원래 차량은 0건.
- 머리글 자체가 5330 인 날(12/18)은 그대로 — `replaced` 없음.
- 웹: 하루 모델(`buildModel`)이 `replaced` 를 싣고 `busExtras(d)` 가 「○○ 휴무 · 5330 대체」 배지(달력 연차 배지와 함께) · 배차 0건 차량을 고르면 「○○ 휴무 · 5330 대체」 안내.

### 2) TV 관제 (`tv.html` · `tv/index.html`) — 정확히 3칸 유지
- `dayRuns()`: `replaced` 의 원래 차량 칸 배차(표기 위)를 대체 차량 칸에 합쳐 한 건도 숨기지 않는다 · 원래 차량 칸은 0건.
- `orderVehs()`: 쉬는 차량 자리를 대체 차량 번호로 바꿔 같은 자리에 놓는다(12/23·12/24 → `3329·5988·5330`, 12/28 → `5330·5988·3439`). `TV_MAX_COLS = 3` 그대로 — 4번째 칸 없음.
- 칸 머리: 차량 번호(대체 차량) + 담당(위주임) + 작은 배지 「3439 대체」/「3329 대체」(`.vsub`) + 건수. 요약 배지·차량 메모도 대체 차량 기준(원래 차량 메모가 있으면 함께).
- `TV_VER` `tv261214-20261218T181606-8b5b8647e8` → `tv261214-20261225T113000-1c191df4e7` · `tv-ver.json` 같은 값.

### 3) Apps Script v49 (`apps-script.gs`, 편집기 Code·Calendar·Admin·More·PushCore 갱신 후 배포)
- `vehReplaceNo_(cell)` 신설 · `BUILD = v49-2026-12-25a`.
- `statSnapFromGrid`: 표기 줄부터 대체 차량 것으로 스냅샷(`v['5330']`), 원래 차량은 그 위 줄만. `longTailTripsOf_`·`eungwangTueVeh_`·`pastCalRowsFromDayGrid_`·`pushEntriesFromGrid_` 도 같은 규칙.
- `findVehColumn(grid, veh)`: 머리글에 없어도 시간 칸에 단독 차량번호로 적힌 블록의 열을 찾아 `{row, col, from: 표기행}` 반환 → 웹에서 대체 차량(5330) 배차를 수정·삭제·추가할 때 그 블록 열을 그대로 쓴다(추가는 표기 행 아래에만).

### 4) Android (`v2.1.20` · versionCode 24 · 소스 반영 · 빌드 대기)
- `DispatchParser.kt`: `vehReplaceNo` 추가 · `runsForVehicles` 가 블록의 시간 칸에서 대체 차량 번호를 만나면 그 줄부터 `cur` 차량 것으로 읽는다(표기 줄은 건너뜀) · `headerVehicles` 에도 대체 차량 번호를 넣는다.
- `ParserSoundTest.kt`: `replacementVehicle5330` 추가(12/28·12/24 모양·머리글 5330 인 날).
- `build.gradle.kts`: `versionName 2.1.20` · `versionCode 24`. **APK 재빌드 필요**(지니 빌드) — 지금 휴대폰 네이티브 알림·리마인더는 이전 APK(v2.1.19)의 파서를 쓰므로, 5330 대체 날 위주임(5330) 알림이 새 APK 전까지는 오지 않는다.

### 5) 시험·검증
- 신규 `tools/test_veh_replace_5330.py` **72 통과 / 0 실패** — 12/23·12/24·12/28 모양 그리드(가짜 이름)로 웹·TV 파서, TV 3칸·대체 배지·칸 순서·숨김 0, 웹 배지, Apps Script 스냅샷·푸시·장거리·findVehColumn·applyDispatch(add/edit/del), 12/18(머리글 5330) 유지.
- 전체 `tools/test_*.py` **37파일 0 실패** (버전 기대값 v112→v113 · BUILD v49 · gradle 2.1.20/24 갱신).
- Playwright(실제 Chromium, 실제 시트 API 대신 실제 데이터로 대체한 tv.html·라이브 tv.html): 12/23 · 12/24 · 12/28 모두 **`.vcol` 3칸 + 예약칸 1**(`cols n4 res`) · 5330 칸 머리 「위주임」·대체 배지 · 12/28 `5330·5988·3439`, 12/23·12/24 `3329·5988·5330` · 가로 넘침 0 · pageerror 0. 스크린샷 `downloads/tv-veh-replace-1223.png` · `1224.png` · `1228.png`.

### 커밋·라이브 확인
- 커밋 **`9df1e4f`** → `hn-puls/hn-puls.github.io` `main` 푸시.
- `https://hn-puls.github.io/build.json` HTTP 200 · `build: 2026-12-25 11:30` · `sw: hn-puls-shell-v113` · `apk: v2.1.19` (로컬과 바이트 일치 · SHA-256 `3344f65a…`).
- `index.html` · `sw.js`(CACHE `hn-puls-shell-v113`) · `tv.html` = `tv/index.html` · `tv-ver.json`(`tv261214-20261225T113000-1c191df4e7`) 모두 라이브 바이트 일치.
- Apps Script **버전 49(2026-12-25 11:40)** — 기존 웹앱 URL·배포 ID 그대로. 라이브 `?action=push_key` → **HTTP 200 · `build: v49-2026-12-25a`** · 무토큰 `?action=tabs` → `unauthorized`.
- 편집기 진단(임시 diag49, 실행 후 삭제): 라이브 `12/28` 탭에서 `statSnapFromGrid` → `v["5330"]` 10:30 한 줄 · `v["3329"]` 0건 · `n` 9 · `findVehColumn(grid,"5330")` `{row:2,col:2,from:7}` · `pushEntriesFromGrid_` 5330 1줄 · 3329 0줄. 실행 완료.
- 트리거 4개 유지(`pushTick` 1분 · `pushOnChange` · `reserveOnEdit` · `reserveHidePastRows` 매일 04:10 · 오류율 0%·0.01%) · 최근 실행 50건 모두 완료(실패 0).

---

## v2.1.19 APK 공개 배포 (2026-12-24 06:39) — **APK v2.1.19 · versionCode 23 공개 배포(일반용·관리자용) · 설치 안내 페이지·build.json `apk` v2.1.19** (웹 화면 sw v112 · build 2026-12-23 21:50 그대로 · APK v2.1.18→**v2.1.19** · Apps Script·시트·TV 변경 없음)

chris 님 승인(2026-12-24 06:36): v2.1.19 APK 2종 공개 배포 및 설치 안내 페이지 갱신.

### 배포한 APK (`work/hn-puls-return-build/apkout2119/` → 저장소 루트)
| 파일 | 패키지 | versionCode / versionName | 크기 | SHA-256 |
|---|---|---|---|---|
| `app.apk` | `io.github.hn_puls.twa` (일반용) | 23 / 2.1.19 | 2,296,213 B | `e244f80ae5de58f76bf30fa01a211dd1d2473e9d58d04faa85476fce6a08b015` |
| `admin.apk` | `io.github.hn_puls.admin` (관리자용) | 23 / 2.1.19 | 2,304,961 B | `86f8b21da347d25962de0b933473457fc8dc319ffab7f2a9e209fa000888ba2f` |
- 서명 키 기존과 동일(`CN=Haenam Dispatch, O=hn-puls.github.io, C=KR` · 인증서 SHA-256 `324f20e3…aaac`) — v2.1.18 위에 덮어쓰기 업데이트. `apksigner verify --print-certs` 두 파일 통과.
- `aapt2 dump badging`: `app.apk` = `io.github.hn_puls.twa` 23/2.1.19 · `admin.apk` = `io.github.hn_puls.admin` 23/2.1.19.
- v2.1.19 내용(v112): 대리 알람 단순화 — 배차 연동 알람(08시대·09시대·배차 없음) 삭제, 요일별·시간별 알람 + 달력 연동(박대리 연차 · 공휴일 자동 제외)만.

### 저장소 변경
- `app.apk`·`admin.apk` 교체(v2.1.18 → v2.1.19).
- `build.json`: `"apk": "v2.1.18"` → **`"v2.1.19"`**, note 머리말 「v2.1.18 APK 배포 완료(app.apk·admin.apk, versionCode 22 · 2026-12-23 20:44)」→「v2.1.19 APK 배포 완료(app.apk·admin.apk, versionCode 23 · 2026-12-24 06:40)」 · v112 괄호 끝 「공개 APK 교체는 chris 확인 대기」→「v2.1.19 APK 공개 배포 완료」. `build`(2026-12-23 21:50)·`sw`(hn-puls-shell-v112)는 그대로 — 화면은 바뀌지 않았다.
- `install/index.html`·`install.html`: `[data-apk-ver]` 기본값 2곳 + 주석 1곳 `v2.1.18` → **`v2.1.19`** (두 파일 바이트 동일 복사).
- 시험 갱신: `tools/test_web_notif_guide.py` · `tools/test_morning_alarm.py` 의 `build.json apk` 기대값을 **v2.1.19** 로.

### 시험·검증
- `python3 tools/test_install_ver.py` → **8 통과 / 0 실패**.
- `tools/test_*.py` 전체 **36파일 실패 0** — `test_morning_alarm` 140 · `test_web_notif_guide` 120 · `test_notif_gate` 83 · `test_v39_web` 77 · `test_alarm_calendar_skip` 40 · `test_back_sheet` 40 등.
- `dpick.net`(`work/dpick`·`work/dpick-cf-prod`)는 손대지 않았다.

### 커밋·라이브 확인
- 커밋 **`9736916`** → `hn-puls/hn-puls.github.io` `main` 푸시.
- `https://hn-puls.github.io/build.json` HTTP 200 · 4,013 B · SHA-256 `730f9208…4108` · `apk: "v2.1.19"` · `sw: hn-puls-shell-v112` · `build: 2026-12-23 21:50` (로컬과 바이트 일치).
- `https://hn-puls.github.io/app.apk` HTTP 200 · **2,296,213 B** · SHA-256 `e244f80a…b015` (로컬·스테이징 일치) / `admin.apk` HTTP 200 · **2,304,961 B** · SHA-256 `86f8b21d…ba2f` (로컬·스테이징 일치).
- `https://hn-puls.github.io/install/` · `https://hn-puls.github.io/install.html` HTTP 200 · 29,473 B · SHA-256 `8734e88b…e5c7` (로컬과 바이트 일치) · `[data-apk-ver]` 기본값 `v2.1.19` 확인.

---

## v112 (2026-12-23 21:50) — **대리 알람 단순화: 08시대·09시대·배차 없음 배차 연동 알람 삭제 · 요일별 알람 + 달력 연동만** (웹 sw v111→**v112** · 화면 2026-12-23 21:50 · Android v2.1.19/versionCode 23 소스 반영 · APK v2.1.19 스테이징 빌드 완료 · 공개 APK 교체는 chris 확인 대기 · Apps Script·시트·TV 변경 없음)

chris 님 지시(2026-12-23): `"8시배차9시배차 이런거 없애라고 / 달력연동만 있으면되"`

### 바뀐 점 (`index.html` · sw v112)
- **대리 알람 탭(`#pAlarm`)**: 「배차 연동 알람」 카드(08시대·09시대·배차 없음 시각 입력 + 반복 간격·총 시간·전체해제 위치·알람음 설정)와 「배차 연동 앞으로 10일」 미리보기 카드를 **삭제**.
  - 남긴 것: 히어로(다음 알람 한 줄 `#al_next` + 켜짐/꺼짐 스위치 + 반복 안내) · **요일별 알람(최대 12개·요일 토글·시각·개별 ON/OFF·삭제·＋추가)** 카드 · 그 카드 안의 **달력 연동 토글(`#al_cal` · 「박대리 연차 · 공휴일 자동 제외」 `#al_calnote`)** · 시험 알람/오늘 전체해제 카드.
- `morningRuleFor` — 늘 꺼짐(`on:false`, `code:'off'`, `reason:'배차 연동 알람 없음'`)을 돌려준다. `morningPlanFor`·`morningNextAlarm`(null)·`morningPreview`·`morningPreviewDays` 도 배차 연동 알람을 내지 않는다.
- `morningNextLine_(on)` — 다음 울림은 **요일별 알람에서만** 계산한다(`12/23(수) 06:30 · 요일별 알람` / 없으면 `요일별 알람 없음` / 꺼짐이면 `알람 꺼짐 · 켜면 …`). 설정 줄(`set_morning_st`)·⏰ 알람 시트(`ms_st`)·알람 탭 히어로가 같은 한 줄을 쓴다.
- `hnNativeMorningSync` — `syncMorningAlarm(on, 다음 요일별 알람 날짜, 시각, '요일별 알람')` 로 보낸다. `syncCustomAlarms`·`syncAlarmSkipDays`·`syncMorningSound`·`syncMorningConfig` 는 그대로.
- 설정 줄·알람 시트 안내 문구 갱신(요일·시간별 알람 · 달력 연동: 박대리 연차 · 공휴일 제외).

### Android (`v2.1.19` · versionCode 23 · 소스 반영 · 스테이징 빌드 완료)
- `MorningAlarmRule.kt`: `evaluate` 는 늘 꺼짐(`Plan(date,false,0,"","배차 연동 알람 없음","off","none","")`) — 08시대(06:20)·09시대(07:20)·배차 없음(07:20) 규칙 제거. `nextAlarm` 은 사실상 null. `customOccurrence`·`customSkipDays`(박대리 연차·공휴일만)는 그대로.
- `MorningAlarmManager.kt`: `applyWebPlan` 은 on/직책만 보고 옛 슬롯 `cancelAuto` 후 `scheduleCustom` 만(날짜·시각 무시). `reschedule` 도 `cancelAuto`＋`scheduleCustom` 만. `schedule(plan·at)` 은 `cancelAuto` 만. `afterFire` 는 옛 정규 슬롯이 울려도 `cancelAuto`＋`scheduleCustom`. `cancelTodayMorningAlarms` 는 요일별 알람만 계산.
- `MorningAlarmReceiver.kt`: `EXTRA_CUSTOM` 없는 옛 정규 슬롯(ACTION_FIRE)은 **서비스 시작 전에 return**(울리지 않음) — `cancelAuto`＋`scheduleCustom` 후 종료.
- `DispatchMonitorService.kt`: `maybeRefreshMorningAlarm` 은 14일치 박대리 연차만 읽어 저장(`leaveForDay`) → `cancelAuto`＋`scheduleCustom`. 배차·예약현황 조회/evaluate 제거.
- `NativeBridge.kt`: `syncMorningAlarm` 의 날짜·시각은 더 이상 쓰지 않음(주석 갱신). 키스토어·서명 키 기존과 동일.
- 스테이징 산출물 `work/hn-puls-return-build/apkout2119/`:
  - `app.apk` (io.github.hn_puls.twa, 23/2.1.19, 2,296,213 B, SHA-256 `e244f80a…b015`)
  - `admin.apk` (io.github.hn_puls.admin, 23/2.1.19, 2,304,961 B, SHA-256 `86f8b21d…ba2f`)
  - Gradle `checkApkPair` OK. **저장소 루트 `app.apk`·`admin.apk`(v2.1.18)·`build.json apk`(v2.1.18)·설치 안내 버전은 교체하지 않았다** — chris 님 확인 후 진행.

### 시험·버전
- `tools/test_morning_alarm.py` v112 구조로 갱신 — **140 통과 / 0 실패**(배차 연동 알람 꺼짐 · 알람 탭 단순화 DOM · 요일별 알람 UI/동기화 · Android 정적 검증 · 버전).
- `tools/test_alarm_calendar_skip.py` **40/0** · `test_market_sheet` **26/0**(알람 시트 다음 알람 문구) · `tools/test_*.py` 전체 **36파일 실패 0**.
- Kotlin 단위시험: `standard` **78/78** · `admin` **78/78**(실패 0·오류 0). *(v112 이전 83건 중 배차 연동 규칙 9건을 꺼짐 검증으로 대체)*
- 버전 기대값 갱신: `test_back_sheet`·`test_v39_web`·`test_web_notif_guide` v111→v112 · `test_notif_gate`·`test_notifier_icon`·`test_morning_alarm`·`test_alarm_calendar_skip` 2.1.18/22→2.1.19/23, `test_install_ver` 8/0(2.1.18 공개 · 2.1.19 한 패치 빌드 대기 허용).

### 커밋·라이브 확인
- 커밋 **`e29d379`** → `hn-puls/hn-puls.github.io` `main` 푸시.
- `https://hn-puls.github.io/build.json` → `sw: hn-puls-shell-v112` · `build: 2026-12-23 21:50` · `apk: v2.1.18` (로컬과 바이트 일치).
- `https://hn-puls.github.io/index.html` → `HN_SW = 'hn-puls-shell-v112'` · `HN_BUILD = '2026-12-23 21:50'` (로컬과 바이트 일치) · `sw.js` → `CACHE = 'hn-puls-shell-v112'` (로컬과 바이트 일치).

---

## v2.1.18 APK 공개 배포 (2026-12-23 20:44) — **APK v2.1.18 · versionCode 22 공개 배포(일반용·관리자용) · 설치 안내 페이지·build.json `apk` v2.1.18** (웹 화면 sw v111 · build 2026-12-23 20:35 그대로 · APK v2.1.17→**v2.1.18** · Apps Script·시트·TV 변경 없음)

chris 님 승인: `"v2.1.18 app.apk·admin.apk를 저장소 루트에 공개 배포하고 설치 안내 페이지 버전도 올려 주세요."`

### 배포한 APK (`work/hn-puls-return-build/apkout2118/` → 저장소 루트)
| 파일 | 패키지 | versionCode / versionName | 크기 | SHA-256 |
|---|---|---|---|---|
| `app.apk` | `io.github.hn_puls.twa` (일반용) | 22 / 2.1.18 | 2,296,997 B | `1b624686c5d776b1b605c28fc78ce78dc7320b51ce8373eacc0c161227ac69b1` |
| `admin.apk` | `io.github.hn_puls.admin` (관리자용) | 22 / 2.1.18 | 2,305,845 B | `4bfc80b09d288b6e164fe57fdc1d19036e00d306b400a22a5f608c944340db52` |
- 서명 키 기존과 동일(`CN=Haenam Dispatch, O=hn-puls.github.io, C=KR` · 인증서 SHA-256 `324f20e3…aaac`) — v2.1.17 위에 덮어쓰기 업데이트. `apksigner verify --print-certs` 4파일 모두 통과.
- `aapt2 dump badging` 확인 · Gradle `checkApkPair` → `OK  app.apk=io.github.hn_puls.twa 22/2.1.18   admin.apk=io.github.hn_puls.admin 22/2.1.18`.
- `classes.dex` 에 v2.1.18 네이티브 코드(`syncCustomAlarms` · `syncAlarmSkipDays`) 포함 확인(구 v2.1.17 APK 에는 없음).
- v2.1.17 이후 들어간 것: 요일별·시간별 복수 알람(v108 · `v2.1.18` 코드) · 요일별 알람 달력 연동 — 박대리 연차·공휴일에만 안 울림(v111 · `syncAlarmSkipDays`).

### 저장소 변경
- `app.apk`·`admin.apk` 교체(v2.1.17 → v2.1.18).
- `build.json`: `"apk": "v2.1.17"` → **`"v2.1.18"`**, note 머리말 「v2.1.17 APK 배포 완료 … v2.1.18 소스 준비·빌드 대기」→「v2.1.18 APK 배포 완료(app.apk·admin.apk, versionCode 22 · 2026-12-23 20:44)」. `build`·`sw`(v111)는 그대로 — 화면은 바뀌지 않았다.
- `install/index.html`·`install.html`: `[data-apk-ver]` 기본값 2곳 + 주석 1곳 `v2.1.17` → **`v2.1.18`** (두 파일 바이트 동일 복사).
- 시험 갱신: `tools/test_web_notif_guide.py` · `tools/test_morning_alarm.py` 의 `build.json apk` 기대값을 **v2.1.18** 로.

### 시험·검증
- `python3 tools/test_install_ver.py` → **8 통과 / 0 실패**(`install/index.html = install.html` 바이트 동일 · `[data-apk-ver]` = build.json apk = build.gradle versionName v2.1.18).
- `tools/test_*.py` 전체 **36파일 실패 0** — `test_alarm_calendar_skip` 40 · `test_morning_alarm` 164 · `test_web_notif_guide` 120 · `test_notif_gate` 83 · `test_v39_web` 77 · `test_back_sheet` 40 등.
- Gradle `checkApkPair` 통과 — 두 APK 패키지·버전 짝 일치.
- `dpick.net`(`work/dpick`·`work/dpick-cf-prod`)는 손대지 않았다.

### 커밋·라이브 확인
- 커밋 **`2446256`** → `hn-puls/hn-puls.github.io` `main` 푸시.
- `https://hn-puls.github.io/build.json` → `apk: "v2.1.18"` · `sw: hn-puls-shell-v111` · `build: 2026-12-23 20:35` (로컬과 바이트 일치 · SHA-256 `69d58cc2…`).
- `https://hn-puls.github.io/app.apk` HTTP 200 · **2,296,997 B** · SHA-256 `1b624686…69b1` (로컬 일치) / `admin.apk` HTTP 200 · **2,305,845 B** · SHA-256 `4bfc80b0…db52` (로컬 일치).
- `https://hn-puls.github.io/install/` · `https://hn-puls.github.io/install.html` HTTP 200 · 바이트 일치 · `[data-apk-ver]` 기본값 `v2.1.18` 확인.

---

## v111 (2026-12-23 20:35) — **대리 알람 요일별 알람 달력 연동 — 배차 유무와 상관없이 설정한 시간·요일이면 울림 · 달력 연동은 박대리 연차·공휴일에만 적용해 안 울림** (웹 sw v110→**v111** · 화면 2026-12-23 20:35 · Android v2.1.18/versionCode 22 소스 반영 · APK v2.1.18 빌드 대기 · Apps Script·시트 변경 없음)

chris 님 지시(2026-12-23 20:31): `"8시배차9시배차 배차 없는날 상관없이 시간설정하고 요일설정하고 달력연동해서 박대리연차, 공휴일,에만 적용해서 안울리게하기"`

### 원인
- 요일별 알람(v2.1.18 · v108)은 `ds.morning.list.v1` 의 요일·시각만 보고 `morningCustomNext_` 가 다음 회차를 계산했다 — 달력의 박대리 연차·공휴일을 전혀 보지 않아 그런 날에도 울렸다.
- v110 에는 "배차 없는 날 안 울림" 조건은 없었다 — 배차 연동 알람은 08/09시대·배차 없음 모두 켜지고(배차 없음 07:20), 요일별 알람은 애초에 배차 데이터를 보지 않는다. 요일별 알람의 빠진 조각은 달력 연동(박대리 연차·공휴일 제외)이었다.

### 바뀐 점 (`index.html` · sw v111)
- `morningCalSkipOf(iso)` — 공휴일(`morningHolidayOf`: 공휴일 탭 + 내장 법정공휴일) · 박대리 연차(`morningLeaveOf`: 달력의 박대리/3329 연차·휴가)만 '안 울리는 날'로 판정. `morningCustomSkipOf(iso)` 는 달력 연동(`c.cal`)이 켜져 있을 때만 적용.
- `morningCustomNext_` — 설정 요일·시각이면 배차 0건이어도 그대로 울림. 달력 연동으로 건너뛸 날이면 다음 요일 회차로 넘어간다(탐색 8→45일). 다른 직원 연차(김재성·위주임·김팀장)는 걸리지 않는다. 달력 연동 OFF 면 박대리 연차·공휴일에도 울린다.
- `morningSkipDates_(60)` — 앞으로 60일의 '안 울리는 날' 목록을 `HnNative.syncAlarmSkipDays(JSON)` 로 APK 에 동기화.
- 알람 탭 요일별 알람 카드에 「달력 연동: 박대리 연차 · 공휴일 자동 제외」 한 줄(`#al_calnote` · `.alc-calnote`). 배차 연동 달력 연동 설명은 「주말 · 박대리 연차 · 공휴일 제외」.
- 기존 배차 연동 알람·10일 미리보기·시험 알람·전체해제는 그대로.

### Android (`v2.1.18` · versionCode 22 · 소스 반영 · 빌드 대기)
- `MorningAlarmRule.kt`: `customSkipDays(calOn, holidays, leaveDates, webSkip)` — 달력 연동 켜짐일 때 공휴일·박대리 연차만 건너뛸 날짜 집합. `customOccurrence(..., skipDays)` — 45일 탐색, `skipDays` 의 날은 건너뛰고 배차 유무는 보지 않는다(ignoreDispatch).
- `MorningAlarmManager.kt`: `scheduleCustom`·`cancelTodayMorningAlarms` 가 `customSkipDays(...)` 를 `customOccurrence` 에 넘김.
- `NativeBridge.kt`: `syncAlarmSkipDays(json)` 추가 → `Prefs.saveMorningAlarmSkipDays` → `scheduleCustom`.
- `Prefs.kt`: `KEY_MORNING_SKIP` · `morningAlarmSkipDays` · `saveMorningAlarmSkipDays`.
- `DispatchMonitorService.kt`: `maybeRefreshMorningAlarm` 이 14일치 연차를 모두 읽도록 중간 `break` 제거(주말·공휴일 포함) — 네이티브 단독으로도 요일별 알람 달력 연동이 동작.
- **APK 재빌드 필요** — v2.1.17 에는 요일별 알람·달력 연동이 없다. v2.1.18/versionCode 22 두 갈래 빌드·단위 시험 83/83 통과(스테이징 산출물 `work/hn-puls-return-build/apkout2118/`). 저장소 `app.apk`·`admin.apk`(v2.1.17)와 `build.json apk` 는 아직 그대로 — 배포 승인 대기.

### 시험·버전
- `tools/test_alarm_calendar_skip.py` 신규 **40/40** — ①배차 0건 평일 울림 ②박대리 연차 안 울림 ③공휴일 안 울림(내장·공휴일 탭) ④다른 직원 연차 울림 ⑤요일 미선택 안 울림 ⑥달력 연동 OFF ⑦다음 알람 한 줄 ⑧syncAlarmSkipDays ⑨UI 한 줄 ⑩버전 ⑪Android 정적 확인.
- 기존 Python 35파일 모두 통과(실패 0) · 버전 기대값 4파일 v110→v111.
- Android `MorningAlarmRuleTest` 신규 `customAlarmsIgnoreDispatchAndSkipOnlyHolidayAndParkLeave` 포함 **83/83**(standard·admin 두 갈래).
- `HN_BUILD` 2026-12-23 20:35 · `HN_SW`/`sw.js CACHE`/`build.json sw` **hn-puls-shell-v111**.
- 커밋 `33de8a2` → `hn-puls/hn-puls.github.io` main 푸시 · GitHub Pages 라이브 확인(sw.js v111 · build.json build 2026-12-23 20:35 · index.html HN_SW v111 · 「달력 연동: 박대리 연차 · 공휴일 자동 제외」 반영 · 로컬=라이브 SHA-256 일치).

---

## v110 (2026-12-23 19:50) — **장거리 예약 순번 고정 — 오늘 탭이 다음 날 탭으로 넘어가도 오늘 운행 앵커 유지 · 날짜 탭 전환에도 순번 불변** (웹 sw v109→**v110** · 화면 2026-12-23 19:50 · APK 변경 없음 · Apps Script·시트 변경 없음)

chris 님 제보(2026-12-23 저녁, 스크린샷): 예약 탭 장거리 순번이 「순서가 매번 바뀐다」 — 12/24 화면에서 `12/23 강현수=예약완료`, `12/24 김정남=3439 배차됨`, `1/4 김계선=3329 예정` 으로 아침(v109)의 `1/4 김계선=5988 예정`, `1/6 양기호=3329 예정`, `1/6 박현자=3439 예정` 과 달라짐.

### 원인 (실시트 읽기 전용 대조 — 2026-12-23 19:46)
- 08:01 메타데이터에는 `12/23` 탭이 있었으나 19:46 에는 **본 시트 날짜 탭이 `12/24` 하나만** 남아 있었다(`12/23` 탭 사라짐 → 오늘 다녀온 강현수 3329 실제 운행이 날짜 탭에서 빠짐).
- 그 기록은 `12/24` 탭 O~R열 `장거리 3건` 메모 `12.21-5988 / 12.23 - 3329 / 12.24 - 3439` 에만 남아 있었는데, v109 `longQueueFromTail` 이 **`iso >= today`(오늘 포함)** 를 잘라 `12.23 - 3329` 앵커를 버렸다 → 이력 [3439,3329,5988] 로 시작해 12/24 3439 앵커 후 1/4 가 3329(틀림)로 한 칸씩 밀림.
- 어제 이전 탭이 남아 있는 경우(`histLong` 참)에도 오늘 탭이 없으면 오늘 앵커가 빠지는 같은 구멍이 있었다.
- 규칙은 LRU 큐(`3439→5988→3329` 기본 순환에서 다녀온 차를 맨 뒤로): 12/21 5988 → 12/23 3329 → 12/24 3439 배차 → **다음은 5988**(가장 오래 안 간 차).

### 바뀐 점 (`index.html`)
- `longQueueFromTail`: 이력으로 받는 메모 날짜를 `iso < today` → **`iso <= today`** 로. 오늘 다녀온 건(`12.23 - 3329`)은 이력에 넣고, 내일 이후 메모(`12.24 - 3439`)는 뺀다(그 날짜 실제 배차는 날짜 탭·예약현황에서 따로 셈). 공백 있는 `12.23 - 3329` 표기도 기존 정규식 그대로 인식.
- `longPlanMap`: 오늘 날짜 탭이 로드된 `days` 에 없으면(`!hasTodayTab`) 어제 이전 탭 이력 대신(또는 이력이 비면) `장거리 3건` 메모를 기준으로 대기열을 계산한다. 순번은 선택한 날짜(`S.date`)를 쓰지 않으므로 어느 날짜를 보고 있든·언제 보든 같은 값.
- 시트·Apps Script·TV·APK 는 건드리지 않았다(시트는 읽기만).

### 수정 전/후 순번 (2026-12-23 19:46 실시트 데이터 · nowMin 19:46)
| 날짜 | 예약 | 수정 전(v109) | 수정 후(v110) |
|---|---|---|---|
| 12/23(수) 09:00 | 강현수 | 예약완료(60분 지남) | 예약완료 |
| 12/24(목) 13:00 | 김정남 | 3439 배차됨 | 3439 배차됨 |
| 1/4(월) 10:00 | 김계선 | 3329 예정 | **5988 예정** |
| 1/6(수) 09:00 | 양기호 | 5988 예정 | **3329 예정** |
| 1/6(수) 09:30 | 박현자 | 3439 예정 | 3439 예정 |
| 1/6(수) 14:00 | 전예은,김성님 | 3329 예정 | **5988 예정** |
| 1/11(월) 09:10 | 홍영묘 | 5988 예정 | **3439 예정**(3329 박대리 연차 스킵) |
| 1/13(수) 13:00 | 양기호 | 3439 예정 | **3329 예정** |
| 1/18(월) 12:30 | 정석기 | 3329 예정 | **5988 예정** |
| 1/19(화) 13:00 | 임상옥 | 5988 예정 | **3439 예정** |
| 1/20(수) 09:00 | 김석 | 3439 예정 | **3329 예정** |

### 시험·버전·배포
- `tools/test_long_date_invariance.py` 신규 **52/52** — 실제 저녁 상황(12/24 탭만) · 12/23 탭 있는 아침(08:25)/저녁(19:46) · 어제 탭 남아 있음+오늘 탭 없음 · 12/23 탭 유무·시간대 무관 미래 순번 동일 · 보는 날짜(S.date) 12/24↔1/4↔12/23 전환 시 예약 목록 HTML 동일 · 메모의 내일 이후 건은 이력 제외 · LRU 기본 규칙.
- 웹 전체 34파일 실패 0(`test_long_anchor` 35 · v109 시험 4파일은 v110 기대값으로 갱신). `HN_BUILD` 2026-12-23 19:50 · `HN_SW`/`sw.js CACHE`/`build.json sw` **hn-puls-shell-v110**.
- 커밋 `06121c8` → 후속 시험·NOTES 정리 커밋 → `hn-puls/hn-puls.github.io` main 푸시 · GitHub Pages 라이브 확인(sw.js v110 · build.json 2026-12-23 19:50 · index.html HN_SW v110).
- 라이브 스크린샷: `work/hn-puls-longdistance/live/shots/hn-puls-v110-res-live-2026-12-23.png` (예약 탭: 1/4 김계선 **5988 예정** · 1/6 양기호 **3329 예정** · 박현자 **3439 예정** · 12/24 김정남 **3439 배차됨**).

---

## v109 (2026-12-23 08:10) — **장거리 예약 순번 — 실제 배차(앵커) 기준 자동 재계산 · 「3329 배차됨」** (웹 sw v108→**v109** · 화면 2026-12-23 08:10 · APK 변경 없음 · Apps Script 변경 없음)

chris 님 지시(지니 전달 — 2026-12-23): "3329로 강현수 잡혔으면 예약사항에 강현수 5988 예정이었던 거 3329가 가니까 다시 군서 자동으로 순서 바꿔 놔".
12/23(수) 09:00 강현수(지회 → 광주조대병원)가 배차 탭(12/23 시트 3329 칸)에 실제로 잡혔는데 예약 탭은 여전히 「5988 예정」이었고, 그 뒤 1/4 김계선도 「3329 예정」으로 어긋나 있었다. 3439 김재성 연차인 12/23 에 순번 하나를 헛돌린 탓.

### 원인
- `longPlanMap` 이 예약현황의 차량 칸(`미정`)만 보고 「예정 차량」을 정했다 — 그 날짜 배차 탭에 같은 사람이 이미 장거리로 잡혀 있어도 모른 채 순번을 한 번 더 돌렸다(12/23 5988 소모 → 12/24 3439 → 1/4 3329 …).
- `longQueue` 는 오늘 날짜 탭까지 이력으로 넣어, 오늘 실제 3329 운행과 같은 예약의 가짜 예정(5988)이 둘 다 순번을 돌렸다.

### 바뀐 점 (`index.html`)
- **실제 배차 앵커**: 장거리 예약(오늘 이후·완료 전·취소 아님)이 그 날짜 배차 탭의 **장거리 운행**(취소·은광 통학 제외)과 **날짜·이름·시간**이 맞으면(`longActualRuns` · `longActualTake` · `longNameHit` — '전예은,김성님' 은 한 명만 같아도) 그 차량을 확정으로 쓴다 → plan 값 `{no:'3329', actual:true}`, 카드 배지는 초록 **「3329 배차됨」**(rveh ok). 확정 차량은 그 자리에서 대기열을 그 차 뒤로 돌려(앵커) 다음 예약부터 기존 순환 `3439→5988→3329` 으로 다시 매긴다.
- **이력은 오늘 이전 날짜만** `longQueue` 로 → 오늘 이후 실제 배차는 예약과 함께 **날짜·시간순 이벤트**로 섞어 처리한다. 예약 없는 실제 장거리 운행·예약현황에 이미 차량이 적힌 건(배차완료)도 앵커로 대기열을 돌린다. 연차 차량 건너뛰기(단, 뽑힌 차만 맨 뒤로)·세 차 모두 연차면 큐 맨 앞 표시 규칙은 그대로.
- **이력 보충(장거리 3건 메모)**: v48 지난달력 백업으로 지난 날짜 탭이 본 시트에서 빠져 `longQueue` 이력이 비면, 오늘 탭 O~R열의 `12.18-3439 / 12.21-3329 / 12.21-5988`(최근 실제 장거리 3건) 메모를 이력으로 대기열을 맞춘다(`longQueueFromTail`). 이력이 하나도 없으면 기본 순환 [3439,5988,3329] 으로 되돌아가 다음 날 순번이 어긋나는 것을 막는다.
- **카드 연차 경고**: 실제 배차로 확정된 예약(차량이 연차가 아닌 차)은 「⚠️ 3439 김재성연차」만 남기고 「— 장거리 불가」 꼬리는 뺀다. 확정 차량이 연차면 「— 배차 차량 연차」.
- 시트(`예약현황`·`12/23`·`12월달력`·`27년 01월`)·Apps Script 는 건드리지 않았다(읽기만).

### 12/23 라이브 데이터(2026-12-23 08:20 기준) 재계산 결과
| 날짜 | 예약 | 차량 |
|---|---|---|
| 12/23(수) 09:00 | 강현수 | **3329 배차됨(확정·앵커)** |
| 12/24(목) 13:00 | 김정남 | 3439 예정 |
| 1/4(월) 10:00 | 김계선 | 5988 예정 |
| 1/6(수) 09:00 | 양기호 | 3329 예정 |
| 1/6(수) 09:30 | 박현자 | 3439 예정 |
| 1/6(수) 14:00 | 전예은,김성님 | 5988 예정 |
| 1/11(월) 09:10 | 홍영묘 | 3439 예정(3329 박대리 연차 스킵) |
| 1/13(수) 13:00 | 양기호 | 3329 예정 |
| 1/18(월) 12:30 | 정석기 | 5988 예정 |
| 1/19(화) 13:00 | 임상옥 | 3439 예정 |
| 1/20(수) 09:00 | 김석 | 3329 예정 |

### 시험·버전
- `tools/test_long_anchor.py` 신규 **35/35** — 12/23 강현수 실제 3329 앵커·이후 순번(위 표) · 카드 「3329 배차됨」 · 연차 경고 문구 · 배차완료 차량 앵커 · 예약 없는 실제 운행 · 시간 불일치 미매칭 · 이름 여럿 매칭 · 이력 포함 · 취소 제외 · 장거리 3건 메모 이력 보충.
- 웹 전체 33파일 실패 0. `HN_BUILD` 2026-12-23 08:10 · `HN_SW`/`sw.js CACHE`/`build.json sw` **hn-puls-shell-v109**(v108 시험 4파일 갱신) · APK·Apps Script 변경 없음.

---

## v108 (2026-12-22 10:26) — **3329 박대리 알람 탭 요일별·시간별 복수 알람(요일 선택·시각·알람별 ON/OFF·추가/삭제) · APK 알람별 AlarmManager 예약** (앱 v2.1.18 코드 · versionCode 22 · 웹 sw v107→**v108** · 화면 2026-12-22 10:26 · v2.1.18 APK 빌드 대기)

chris 님 지시(지니 전달): 대리 전용 알람에서 요일별(월~일) · 시간별(요일마다 다른 시각, 복수 알람)로 각각 알람을 설정하고 ON/OFF. 불필요한 긴 설명 없이 직관적이고 깔끔하게. 기존 v2.1.17 기능(배차 연동 알람 · 10초 시험 · 5분 간격 반복 · 전체해제 랜덤 모서리)은 그대로.

### 1) 웹 (`index.html`, sw v108)
- **요일별 알람 카드**: 알람마다 시각(`input type=time`) · 요일 7개 토글(월~일) · 개별 ON/OFF · 삭제(×) · ＋ 알람 추가. 최대 12개. 기본 추가값 07:00 · 월~금 · 켜짐.
- **저장**: `localStorage ds.morning.list.v1` = `[{id, min, days:[1..7], on}]` → `HnNative.syncCustomAlarms(JSON)` 으로 APK 에 즉시 전달. 다음 알람(히어로)은 배차 연동 알람과 요일별 알람 중 더 이른 것.
- **기존 유지**: 배차 연동 알람(달력 연동·08시대/09시대/배차 없음 시각·반복 간격/시간·전체해제 위치·알람음) · 시험(10초·2분·5분·＋10분·＋20분) · 오늘 알람 전체해제 · 배차 연동 앞으로 10일. 알람 탭의 긴 설명 문구는 짧게 정리(셀렉트 표시는 `5분`·`60분`).
- `renderAlarm` 의 포커스 보호를 INPUT 으로 한정 — 버튼(＋ 알람 추가·요일·ON/OFF·삭제) 클릭 뒤에도 바로 다시 그린다.

### 2) Android 네이티브 (`android/app`, v2.1.18 · versionCode 22)
- **`MorningAlarmRule.kt`**: `CustomAlarm(id, minutes, days(1=월..7=일), on)` · `encodeCustomList`/`decodeCustomList`(최대 12개) · `customOccurrence(alarm, now, lastOffsetMin, skipIso)` — 오늘 반복 창이 남아 있으면 오늘, 지났으면 요일에 맞는 다음 날.
- **`MorningAlarmManager.kt`**: 요청코드 `REQ_CUSTOM_BASE=8000 + 알람번호*CUSTOM_STRIDE(200) + 슬롯번호`, `EXTRA_CUSTOM`/`EXTRA_CUSTOM_MIN` · `scheduleCustom`(알람마다 반복 간격·총 시간 슬롯을 각각 다른 요청코드로 예약, 켜졌고 요일 있는 알람만) · `afterFireCustom`(울린 뒤 남은 슬롯·다음 회차 재예약) · `cancelAllCustomSlots`/`cancelAuto` · `cancelTodayMorningAlarms` 는 요일별 알람도 오늘 건너뜀(`KEY_MORNING_CSKIP`) 후 내일부터 재예약.
- **`MorningAlarmReceiver.kt`**: 요일별 알람이면 `KEY_MORNING_CUST/CMIN/CREASON` 에 시각·"요일별 알람 · 월수금" 을 담고(정규 알람 PMIN/PREASON 은 그대로), 꺼졌거나 지워진 알람이면 울리지 않는다. 정규·테스트 알람은 CUST=false. `afterFireCustom` 호출.
- **`Notifier.alarmNotification` · `MorningAlarmActivity`**: CUST 일 때 요일별 알람의 시각·사유를 표시. **`MorningAlarmService`**: 테스트 시 CUST=false, 정지 시 정리.
- **`NativeBridge.kt`**: `@JavascriptInterface syncCustomAlarms(json)` — `JSONArray` 파싱·저장 후 `scheduleCustom`.
- **`DispatchMonitorService`**: 15분 갱신에서 `scheduleCustom` 도 함께, 배차 연동 알람이 없을 때는 `cancelAuto` 만(요일별 알람 유지). **`Prefs.kt`**: `KEY_MORNING_LIST/CSKIP/CARMED_PREFIX/CUST/CMIN/CREASON`. `build.gradle.kts` versionCode 22 · versionName 2.1.18.

### 3) 시험·검증
- Kotlin 컴파일 성공(JDK17 + kotlinc17 + 스텁) · `MorningAlarmRuleTest` **15 tests OK**(`customAlarmsWeekdayTimeMultipleOnOff` 추가).
- 예약 대역 시험 18/18 통과: 화 10:00 → 켜진 두 알람만 13슬롯×2(26) · 요청코드 8000..8012 / 8400..8412 · 첫 슬롯 직후 25 · 창 끝나면 다음 회차(금 12/25) · 오늘 전체해제 → 다음 월 12/28 · 같은 날 재동기화도 건너뜀 · 수신 시 CUST/CMIN/CREASON 세팅·정규 PMIN 유지 · OFF/비대리 시 0.
- Python 전체 32파일 실패 0: `test_morning_alarm` **164**(+30) · `test_back_sheet` 40 · `test_v39_web` 77 · `test_web_notif_guide` 120 · `test_notif_gate` 83 · `test_notifier_icon` 358 등.
- 라이브 Playwright 390×844 검증 — 아래 보고 참조 (`downloads/hn-puls-alarm-tab-v108.png`).

---

## v110 (2026-12-22 10:25) — **PC 웹 달력 한 화면 배치(달력 좌 + 선택 날짜 상세 우 2단 · 창 높이에 맞춘 칸 높이)** (웹 sw v106→**v107** · 화면 2026-12-22 10:25 · APK 변경 없음 · v2.1.17 유지)

chris 님 지시(2026-12-21, 지니 전달 — v106 확대 뒤 후속): PC 웹 달력에서 날짜 상세칸이 달력 아래에 있어 스크롤해야 보인다. 1280×720·1440×900·1920×1080 에서 달력과 상세칸을 스크롤 없이 한 화면에 함께 보이게. 모바일·APK 기존 그대로.

### 1) PC 웹 달력 2단 한 화면 (`index.html` CSS · `body.tabcal` · `@media (min-width:768px)`)
- `body.tabcal .hd/.tabbar/main` 최대 폭 78rem→**90rem**(1440px). `#pCal` 를 CSS Grid 로: 1행 `.calhd` 전체 폭, 2행 `.calcard`(좌) + `.daybox`(우). 상세칸 폭 22rem(1024~1279px 는 18rem), 열 간격 .85rem. 768~1023px 는 1단 유지(달력이 남은 높이를 채우고 상세칸은 아래에서 자기 안에서 스크롤, max-height 38%).
- `#pCal` 높이 `--calH` 는 JS `calPcFit()` 이 `window.innerHeight − pCal.top − 탭바 높이 − 10px` 로 계산(최소 300px). `.calcard` flex 열 + `.grid7{flex:1;grid-auto-rows:minmax(0,1fr)}` 로 5주·6주 모두 남은 높이를 고르게 나눈다. 한 칸 높이 상한 8.5rem(1920×1080 에서 길쭉해지지 않게).
- `--calRowH`(실측 칸 높이)로 날짜 숫자·일정 라벨 크기를 `clamp()` 로 조절 — 720px·6주·배너 2줄(헤더 144px)에서도 3줄 라벨까지 잘리지 않는다(칸 61.7px·라벨 8.32px·숫자 12.34px). 달력 칸이 좁아지면 `calPcTrim_()` 이 칸 폭에 맞게 라벨을 줄여 자른다(말줄임표 없이, `.more` 제외).
- 상세칸 `.daybox`: `overflow-y:auto`(내용이 길면 카드 안에서만 스크롤) · `margin-top:auto` 단추를 카드 바닥에 고정 · 제목 1.32rem·목록 1rem·날씨 2.1rem.
- `calPcFit()` 호출: `renderCal()` 끝(보일 때)·`renderAll()` 끝·창 `resize`/`orientationchange`·`.hd` ResizeObserver(알림 배너·비번 배너가 늦게 뜨면 높이 재계산). 768px 미만(모바일·APK 웹뷰)에서는 `--calH`·`--calRowH` 를 지우고 아무것도 바꾸지 않는다.

### 2) 버전·시험·검증
- `HN_BUILD` 2026-12-22 10:25 · `HN_SW`/`sw.js CACHE`/`build.json sw` **hn-puls-shell-v107** · build.json note 갱신 · APK v2.1.17 그대로.
- 기존 시험 전부 통과(32개): `test_calendar_cell.py` 161/0 · `test_web_notif_guide.py` 120/0(v107 반영) · `test_back_sheet.py` 40/0 · `test_morning_alarm.py` 134/0 · `test_v39_web.py` 77/0 외. (`test_market_api.py` 1건은 이전부터 있던 `parts/part1.gs` BUILD v46 불일치로 무관.)
- Playwright 로컬(가짜 백엔드 = 실제 12월달력 CSV, 헤더 80px·알림 배너 포함, 12/18 클릭): **1280×720** pCal 1240×567·달력칸 118.4×87.7·라벨 11.58px·상세 352×502·문서 720(스크롤 없음) · **1440×900** pCal 1400×747·칸 141.3×123.7·라벨 12.8px·상세 352×682·문서 900 · **1920×1080** pCal 1400×808(상한 8.5rem)·칸 141.3×135.9·상세 352×743·문서 1080 · **390×844** v106 과 동일(칸 48.8×52.8·라벨 6.24px·숫자 13.44px·daybox 113px). 세로 잘림 0·가로 넘침 0.
- 스트레스: 6주 달(2027년 1월) + 비번 경고 배너(헤더 144px) 1280×720 → 칸 61.7px·문서 720(스크롤 없음)·잘림 0.
## v111 (2026-12-22 11:06) — **지난달력 백업 시트 신설(지난 날짜 탭 통째 복사 → 검증 → 본 시트에서 삭제) · 백업요약·탭목록 · 매일 04:10 자동 백업** (Apps Script v47→**v48** `BUILD v48-2026-12-22a` · 웹·TV·APK 변경 없음)

chris 님 지시(2026-12-22, 지니 전달): "해당 시트는 백업 시키고 기존 시트에 있는 지난 날짜 시트는 지워" + "앞으로도 날짜가 지난 달력/일일 탭은 매일 04:10 트리거에 연동해 지난달력 백업에 자동 백업". 100% 백업·검증 뒤에만 본 시트에서 삭제, 오늘·미래 탭·활성 월 달력·예약현황·공휴일·입력셀·사본 등 비-지난날짜 탭은 절대 건드리지 않는다.

### 1) 새 시트 — `지난달력 백업`
- 스프레드시트 ID **`19qeDNfRM4DH2EsnpJW9EgRN8fLUoy8dOk623Y0rw4ic`** (https://docs.google.com/spreadsheets/d/19qeDNfRM4DH2EsnpJW9EgRN8fLUoy8dOk623Y0rw4ic/edit).
- 탭: **`백업요약`**(머리줄 `날짜｜요일｜구분｜내용/이름｜세부내용｜출처탭｜백업일시`) · **`탭목록`**(`탭이름｜유형｜기간｜행수｜열수｜내용해시｜원본삭제｜백업일시`) · 탭 통째 복사본 **`12-16` · `12/17` · `12/18` · `12/21` · `11월달력` · `10월달력`** · 수식용 **`공휴일`**(월 달력 날짜 수식의 `'공휴일'` 조회를 백업 시트에서도 같게 — 10월달력 검증 통과용).
- **탭 복사 6개 100% 일치검증 후 본 시트에서 삭제**: `12-16`(30행) · `12/17`(30) · `12/18`(30) · `12/21`(30) · `11월달력`(35) · `10월달력`(37). 복사본과 원본의 `getDisplayValues()` 를 글자까지 JSON 비교해 같을 때만 원본을 지운다(다르면 본 시트에 그대로 둠). 지운 날짜 탭은 스냅샷(`stats.snap.v1.<날짜>`)도 먼저 남긴다.
- **백업요약 182행**(날짜 오름차순·중복키 `날짜|구분|내용|세부내용` 없음): 전달사항 79 · 배차 57 · 회사일정 15 · 연차 15 · 예약 5 · 출장·교육 4 · 장거리표 4 · 기타 3. 출처탭별 12-16 39 · 12/18 38 · 12/21 34 · 12/17 29 · 10월달력 18 · 11월달력 10 · 12월달력 9 · 예약현황 5. 기간 **2026-10-06 ~ 2026-12-21**.
- 본 시트에 남긴 탭(10개): `12/22` · `12월달력` · `27년 01월` · `27년 02월` · `27년 05월` · `시각회원 입력셀` · `이용자 입력셀` · `복사용의 사본` · `공휴일` · `예약현황`.

### 2) Apps Script v48 (`apps-script.gs`, 편집기 Code.gs·Calendar.gs·Admin.gs·More.gs 갱신 후 배포)
- 상수 `PAST_CAL_BACKUP_ID`·`pastcal.backup.v1`(속성으로 덮어쓰기 가능) · `PAST_BACKUP_TAB='백업요약'` · `PAST_BACKUP_INDEX_TAB='탭목록'` · `PAST_BACKUP_HEAD`·`PAST_BACKUP_INDEX_HEAD` · 캐시 `pastcal.backup.at.v1`. **`BUILD = v48-2026-12-22a`**.
- **`syncPastCalendarBackup_(opts)` / `syncPastCalendarBackup()`**(편집기 1회 실행, force) / `syncPastCalendarBackupAuto(actor)`: 오늘(KST) 이전 날짜 탭 + 지난 달 월 달력 탭(`11월달력`·`27년 01월` 모양, `pastCalMonthInfo_`)을 `copyTo` → 글자 비교 → 본 시트에서 `deleteSheet` → `탭목록` 기록. `공휴일` 탭을 백업 시트에 같게 둠(`pastBackupSyncHoliday_`). 복사본은 숨김을 풀어(`showSheet`) 보이게 둔다.
- 요약 추출: 월 달력(`pastCalRowsFromCalGrid_` — 구분 연차/출장·교육/회사일정/기타) · 일일 탭(`pastCalRowsFromDayGrid_` — 차량별 배차 줄 + O~R 전달사항/장거리표 줄, 제목 줄 제외) · 예약현황 지난 줄(`pastCalRowsFromReserve_`) · 지난스케줄(앱연동)의 지난 날짜 탭(있으면). 중복키로 거르고 날짜→구분→내용 순 정렬, `setValues` 로 한 번에 기록.
- **매일 04:10 트리거 연동**: `reserveHidePastRows()` 가 `reserveHidePastRows_` 뒤에 `syncPastCalendarBackup_({actor:'일일 자동'})` 호출(결과를 `r.pastCalBackup` 으로 돌려줌). `reserveHideSafety_()`(pushTick, 05시 이후)도 같은 함수를 하루 한 번 확인(스크립트 캐시). 기존 트리거 4개(pushTick·pushOnChange·reserveOnEdit·reserveHidePastRows) 그대로, **오류율 0%**.
- **삭제 뒤에도 읽기 유지**: `pastBooks_()`(지난스케줄(앱연동)+지난달력 백업) 를 `adminPastList_`·`adminPastDay_`·`adminSearch`·`rideStats_`·`longTailPrevTab_` 이 함께 읽는다. `tabNames()` 는 백업 시트의 지난 달 달력 탭 이름을 올리고 `tabGrid()` 는 그 탭을 백업 시트에서 읽는다(달력 화면의 지난 달·`calTabForMonth` 월간 통계 유지). `dateTabAnywhere_` 로 `eungwangTueVeh_`(목요일 은광 — 그 주 화요일 탭)·`sheetAdd` 복사 원본·`reserveNoteScan_`(예약 노트가 없을 때) 도 백업 시트를 본다.
- 탭 복사·삭제가 일어난 날은 `readCacheBust_()` 로 탭 목록·읽기 캐시를 즉시 비우고, 활동기록에 `지난달력 백업` 한 줄을 남긴다.

### 3) 라이브 실행·검증 (2026-12-22)
- **배포**: 기존 웹앱 URL·배포 ID 유지, 버전 47→**48**(11:06). 라이브 `?action=push_key` → HTTP 200 · `build: v48-2026-12-22a` (무토큰 `?action=tabs` → `unauthorized`).
- **실행 1(자동)**: pushTick 안전망 경로가 10:56:34 에 `12-16`·`12/17`·`12/18`·`12/21`·`11월달력` 5개 탭 복사·검증·삭제 + 백업요약 182행 작성. `10월달력` 은 백업 시트에 `공휴일` 탭이 없어 수식 표시값이 달라 `verify_mismatch`(본 시트에 둠).
- **실행 2(편집기, v48b)**: `공휴일` 탭을 백업 시트에 복사한 뒤 `10월달력` 복사·검증·삭제 성공(`copied:['10월달력'], deleted:['10월달력'], failed:[]`). 백업요약 182행·탭목록 6줄. 복사본 6개 모두 원본과 글자까지 일치 확인(스크립트로 대조).
- **삭제 후 라이브**: 트리거 4개 0% · 실행 페이지 최근 50건 모두 완료(실패 0, 버전 48 doGet 정상 응답) · `https://hn-puls.github.io/`·`/tv/`·`/install/` HTTP 200.
- **시험**: 신규 `tools/test_past_cal_backup.py` 48 통과(복사·검증·삭제, 안전 탭 유지, 요약 정렬·중복 0, 탭목록, 멱등, admin_past·admin_search·ride_stats·tabs/read·reserveHidePastRows 연동). `test_market_api`·`test_market_alert` BUILD 단언 v48 갱신. 전체 `tools/test_*.py` 0 실패.

---

## v109 (2026-12-22 06:54) — **PC 웹 달력 확대(768px 이상 달력 탭 넓은 레이아웃) · PC 배차 알림 모달 nosub 반복 노출 수정** (웹 sw v105→**v106** · 화면 2026-12-22 06:54 · APK 변경 없음 · v2.1.17 유지)

chris 님 지시(2026-12-21 17:16·17:18, 지니 전달): PC 웹 달력이 작게 보인다("웹에서 볼때는 크게좀 보게해달라") · PC 브라우저에서 「배차 알림을 켜 주세요」 모달(`nosub`)이 반복된다("알림 켜기 눌렀는데 왜 자꾸 뜨냐").

### 1) PC 웹 달력 확대 (`index.html` CSS · `body.tabcal`)
- `@media (min-width:768px)` 안에서 달력 탭일 때만 `body.tabcal` 을 켜고(renderAll) `.hd`·`main`·`.tabbar` 최대 폭을 40rem→**78rem**, `main` 좌우 여백 1.25rem.
- 달력: `.calhd b` 1.75rem · 요일 1.02rem · `.calcard` 반경 1.6rem · **`.grid7` 행 높이 3.3rem→8rem** · `.gd` 카드형(배경 card2·테두리, 오늘/선택 강조) · 날짜 숫자 1.3rem(배지 2.1rem) · 점 .34rem · 날씨 1.1rem · **일정 라벨 .8rem**(sm .84rem · lg .72rem) · PC 한 줄 글자 수 7→**12자**(`CAL_PC_LAB_CHARS`, `matchMedia('(min-width: 768px)')` 일 때만).
- 하단 선택 날짜 상세 `.daybox`: 제목 1.5rem · 요약 1rem · 날씨 2.6rem · 본문·일정 목록 1.05rem · 배지 .82rem · 버튼 3rem.
- 모바일 390px·APK 웹뷰는 768px 미만이라 이 규칙 밖 — 실측(390px) 셀 48.8×52.8px·라벨 6.24px·날짜 13.44px·daybox 113px 로 변경 전과 동일.

### 2) PC 배차 알림 모달 `nosub` 반복 노출 수정 (`index.html` WNOTI 영역)
- 원인: `Notification.permission==='granted'` + `pushManager.getSubscription()===null` → `WNOTI.st='nosub'`. `pushSub()` → `wnSubscribe_()` 실패 시 `finish()` 마지막 줄이 무조건 `wnotiCheck(true)` 를 불러 모달이 계속 다시 떴고, `[닫기]`(`permNo()`)에도 재표시 억제 저장이 없어 탭 이동·재진입(`wnotiReentry_`)마다 반복됐다.
- `finish(msg, good)`: 성공일 때만 `wnotiCheck(true)`. 실패는 `wnState_` 로 상태를 다시 보고 — `nosub` 가 그대로면 **실패 이유를 모달 안 `.werr` 에 남기고**(예: "알림 구독을 만들지 못했어요 · 브라우저 알림 설정을 확인하거나 휴대폰에서 켜 주세요") `localStorage 'ds.wnoti.sup.v1'='1'` 로 자동 재표시를 억제. denied·default 로 상태가 바뀌면 기존처럼 그 안내로 다시 그린다.
- `wnotiCheck(show, force)`: `ok`/`exempt` 면 억제 해제(`wnUnsuppress_`). `show` 라도 억제 중이고 `force` 가 아니면 열지 않는다. `notiHomeTap()`(상단 배너 클릭)만 `wnotiCheck(true, true)` 로 force — 직접 누르면 다시 연다.
- `permNo()`: `wnSuppressSet_(); wnotiClose_();` — 닫으면 탭 이동(setTab)·날짜 이동(goDate)·재진입(wnotiReentry_)·새로고침(startApp) 때 팝업이 반복되지 않는다(배너는 남음).
- 모바일 웹 정상 구독 흐름(권한 허용→subscribe→등록)과 설정의 알림 켜기(`notiOn`) 성공 시에도 억제 해제. APK 네이티브 경로 변경 없음.
- `.permask-m .werr` CSS 추가(밝은/어두운 테마).

### 3) 버전·시험·검증
- `HN_BUILD` 2026-12-22 06:54 · `HN_SW`/`sw.js CACHE`/`build.json sw` **hn-puls-shell-v106** · build.json note 갱신 · APK v2.1.17 그대로.
- `tools/test_web_notif_guide.py` v106 반영 + PC nosub 구독 실패·[닫기] 억제·배너 클릭 재열기·재시도 성공·모바일 정상 흐름 케이스 추가(**120 통과 / 0 실패**). 버전 단언 갱신: test_v39_web·test_morning_alarm·test_back_sheet. `test_calendar_cell` 161 통과. (참고: `test_market_api` 의 "parts/part1.gs BUILD v46" 단언은 v47 이전부터 남아 있던 기존 실패 — 이번 변경과 무관.)
- Playwright(1440×1100·390×844) 렌더 측정: PC main 1248px·카드 1208px·셀 163.6×128px·날짜 20.8px·라벨 12.8px·daybox 폭 1208px, 문서 가로 넘침 0·칸 넘침/글 잘림 0. 모바일은 변경 전과 동일. 스크린샷 `downloads/hn-puls-pc-calendar.png` · `downloads/hn-puls-mobile-calendar.png`.
- Playwright 실브라우저 알림 흐름: granted·미구독 → [알림 켜기] → subscribe reject → 모달 유지·`.werr` 표시·`ds.wnoti.sup.v1=1` → 탭 이동·재진입 시 안 뜸 → 배너 클릭 시 열림 → 재시도 성공 시 `ok`·억제 해제·배너 숨김, pageerror 0. `downloads/hn-puls-pc-noti-fail.png`.

---

## v108 (2026-12-21 16:35) — **예약현황 ↔ 최신 일일 탭 O~R열 100% 단일 기준 동기화 — 시간 변경·삭제 즉시 반영 · 설치형 onEdit 트리거(reserveOnEdit) · 읽기 캐시 즉시 무효화** (커밋 `42612e2` · Apps Script v46→**v47** `BUILD v47-2026-12-21a` · 웹·TV·APK 변경 없음)

chris 님 지시(2026-12-21, 지니 전달): "구글 시트(최신 일일 탭 O~R열) 100% 단일 기준"으로 앱·웹·TV에 바로 반영되게. 12/21 `12/21` 탭 O~R ↔ `예약현황` 불일치(박현자 09:30 vs 10:30, 시트 O~R에 없는 5줄 잔존) 점검·정리·동기화 및 Apps Script 개선·배포.

### 1) 원인 (v31 `reserveSyncNotes_`)
- 예약현황으로 O~R 노트를 **추가만** 했다(`reserve.seen.v1` 로 이미 연동한 줄은 건너뜀). 기존 줄은 같은 날짜·이름에 출발·도착이 같으면 손대지 않아 **시간 변경이 반영되지 않았고**(박현자 10:30), 노트에서 지워진 줄을 지우는 로직이 없어 **잔존**했다(윤은혜 2건·은광학교 08:00·양기호 가예약 2건 — 앞의 둘은 12/14 관리자 수동 등록, 나머지는 노트 변경·삭제 뒤 남은 줄).
- `reserveNoteParse_` 는 `1/20(수) 김석09:00 …`(이름·시간 붙여쓰기)를 이미 정상 파싱했다(변경 없음, 회귀 시험 추가). `1/6(수) 08:10,08:20 전예은,김성님 - 은광학교`(12/21 O8)는 현행 파서가 예약 줄로 보지 않는다(종전과 동일 — `은광학교 08:00` 행만 삭제, 새 행은 만들지 않음).
- 편집 때 `pushOnChange`(onChange 설치형)는 돌고 있었지만 `readCacheBust_()` 를 부르지 않아 `?action=read` 가 예약현황 5초·날짜 탭 3~20초 캐시를 잠시 물고 있었고, 별도 onEdit 트리거는 없었다.

### 2) Apps Script v47 (`apps-script.gs`, 편집기 Code.gs·Admin.gs·More.gs·PushTrigger.gs 갱신 후 배포)
- **`reserveSyncNotes_` 재작성 — O~R 100% 단일 기준**: 기준 노트 = 오늘 이후 일일 탭들의 O~R(오늘 탭 포함; 그 탭들에 예약 메모가 없으면 가장 최근 지난 일일 탭 하나). 같은 날짜·이름 노트가 여러 탭에 있으면 더 새 탭의 것을 쓴다. **앞으로의 줄(date > 오늘)** 을 기준과 똑같이 맞춘다 — 기준에 없는 줄은 삭제(수동 입력 포함), 같은 날짜·이름 줄은 시간·구간·구분을 갱신, 기준에만 있는 노트는 추가. **오늘·지난 날짜 줄과 상태가 '예약'이 아닌 줄(배차완료·취소 등)은 보호**. 앱에서 삭제한 줄은 그 메모가 시트에 남아 있는 동안만 되살리지 않는다(`reserve.appdel.v1`, `reserveApply del` 기록). 바뀐 게 있으면 `readCacheBust_()` 로 읽기 캐시 세대(`read.gen`)를 즉시 바꾼다.
- **트리거**: 설치형 편집 트리거 **`reserveOnEdit(e)`** 신설 — 일일 탭 O~R열 편집만 골라 그 자리에서 `reserveSyncNotes_({force:true})` + `readCacheBust_()`. `reserveInstallOnEditTrigger()` · `pushEnsureTriggers_()` 에 편입. 기존 `pushTick`(1분)·`pushOnChange`(시트 변경)·`reserveHidePastRows`(매일 04:10) 유지 — 총 4개, 오류율 0%. `pushOnChange` 도 머리에서 `readCacheBust_()`.
- **`BUILD = v47-2026-12-21a`**.

### 3) 시트 정리 결과 (16:19:34 `예약현황`, 활동기록)
- **수정 1건**: `2027-01-06 박현자` 10:30 → **09:30** (C15. 시트 시간 서식상 표시 `9:30`, API·앱 반환 `09:30`).
- **삭제 5건**: `2027-01-11 양기호 08:30 (가예약)` · `2027-01-14 양기호 11:00 (가예약)` · `2027-01-06 윤은혜 09:00` · `2027-01-13 윤은혜 09:00` · `2027-01-06 은광학교 08:00`.
- **유지**: 오늘(12/21) 박현자·김세진, 지난(12/18) 김일호·송철섭·전예은, 비고 `재가`·`가예약`·`편도`, `1/20 김석 09:00` 등 12/21·12/22 O~R과 일치하는 10줄. 최종 머리 + 15줄.

### 4) 시험·라이브 검증
- **신규 `tools/test_reserve_sync.py` 33항목 통과** — 실제 12/21 시트 상태 재현: 시간수정·5건 삭제·김석09:00 파싱·옛 탭 메모 무시·오늘/지난 날짜 및 배차완료·취소 보호·최신 탭 우선·추가/수정/삭제 즉시·캐시 세대 변경·멱등·앱 삭제 되살림 방지. 기존 `test_eungwang.py` 를 v47 의미로 갱신(24 통과), BUILD 단언(v47) 갱신. **전체 `tools/test_*.py` 32파일 0 실패**.
- **배포**: 기존 웹앱 URL·배포 ID 유지, 버전 46→**47**(2026-12-21 16:25). 라이브 `?action=push_key` → HTTP 200 `build: v47-2026-12-21a`. 무토큰 `?action=reserve`·`?action=read` → `unauthorized`.
- **실제 편집 트리거 검증**: 브라우저로 `12/22` O26 `김석09:00` → `김석10:00` 로 고치자 5초 안에 예약현황 2행 시간이 10:00 으로 바뀌고(활동기록 16:29:25 `시트 편집` 1건 수정), 되돌리자 09:00 으로 복구(16:30:12). 편집기 진단함수로 실제 배포 URL 에 `?action=reserve` 호출 → HTTP 200 · 정리된 15줄 그대로 반환(서비스 토큰은 출력 안 함).
- **웹·TV 라이브 (Playwright, 실제 시트 CSV 모킹) 12항목 통과 / 0 실패**: 웹 예약 탭 — 예약현황 15줄, `1/6 박현자 09:30`(10:30 없음)·윤은혜 없음·양기호 1/13 한 건만·은광학교 08:00 없음·`1/20 김석 09:00`, `앞으로 10건 · 장거리 10건 · 지난 3건`, 390px 가로 스크롤 0, pageerror 0. TV — 오늘 탭 `12/21` 예약·전달 패널에 `1/6(수) 09:30 박현자 … 현산→목포치과` 등 O~R대로 표시, pageerror 0. 스크린샷 `/workspace/downloads/v47-web-reserve-390.png` · `v47-tv.png`.
- **참고(이번 변경의 결과)**: 예약현황은 이제 최신 일일 탭 O~R의 거울이라, 앱의 [예약 추가]·[수정]만으로 바꾼 값(시트 O~R에 없는 줄·다른 시간)은 다음 동기화에 O~R 기준으로 돌아간다. [삭제]는 그 메모가 시트에 남아 있는 동안만 유지된다. 상태 배차완료·취소와 오늘·지난 날짜 줄은 보호.

---

## v107 (2026-12-21 16:21) — **3329 박대리 알람 탭 신설 · 규칙 개편(달력·배차·예약현황 연동) · 08시대 06:20 / 09시대·배차 없음 07:20 · 기준 시각부터 5분 간격 1시간 반복 · 알람 해제 크기 유지·전체해제 네 모서리 랜덤** (앱 v2.1.17 코드 · versionCode 21 · 웹 sw v104→**v105** · 화면 2026-12-21 16:21 · APK v2.1.17 빌드 대기)

chris 님 지시(2026-12-21 16:15~16:20): 박대리 기상 알람 규칙을 바꾸고, **대리 직책 전용 알람 탭**을 따로 만들어 직접 설정·저장할 수 있게 하며 **달력(연차·공휴일) · 일일 배차 탭 · 예약현황(예약사항)** 모두와 연동. 기준 시각부터 **5분 간격으로 1시간 동안** 울리게 하고, **알람 해제 버튼은 기존 크기 그대로**, **전체해제 버튼은 화면 네 모서리 중 랜덤 위치**에 둔다.

### 1) 규칙 (`index.html morningRuleFor` = `MorningAlarmRule.evaluate`, v2.1.17)
- **꺼짐(달력 연동 ON · 기본)**: 토요일 · 일요일 · 공휴일 · 달력 시트의 박대리/3329 연차. 알람 탭에서 「달력 연동」을 끄면 주말·공휴일·연차에도 켜진다(배차 시각 규칙만).
- **06:20(earlyMin)**: 그 날 3329 첫 배차(일일 배차 탭) 또는 예약현황(3329/미정, 취소 제외)의 첫 예약 시각이 `08:59` 이하 — 화요일(1·8월 방학 제외) 08시대, 목요일(은광 대체) 08시대, 금요일(은광) 08시대 포함. 공통 08시대 규칙으로 처리.
- **07:20(lateMin)**: 09시대 이후 첫 배차(월요일·수요일 09시대 등). v103 의 화요일 특례(배차 시각 무관 06:20)는 제거.
- **07:20(noneMin)**: 배차·예약이 없는 평일 — **기존 09:00 에서 07:20 으로 변경**.
- **출처 표시**: 계획마다 `src`/`srcLabel`(배차 · 예약사항 · 배차 없음 · 주말 · 공휴일 · 달력 연차) — 알람 탭 미리보기·다음 알람 문구에 `출처: …`로 보인다.
- **반복**: `offsetList(intervalMin, durationMin)` — 기본 **5분 간격 · 60분 → 0,5,10,…,60 (13개)**. `+10분`·`+20분` 알람은 이 반복 안에 포함.

### 2) 웹 (`index.html`, sw v105 · 빌드 2026-12-21 16:21)
- **대리 전용 알람 탭** — 하단 탭바 `#tabAlarm`(대리만 보임 · 다른 직책은 hidden, `setTab('alarm')` 차단) · `<section id="pAlarm">` · `renderAlarm()`. 메인 ⏰ 알람 시트(`#morningSheet`)에 「알람 탭에서 설정하기」·「오늘 알람 전체해제」 버튼, 설정 줄 `#set_morning`에 「알람 탭 열기」.
- **알람 탭 구성**: 다음 알람·오늘 상태(출처 포함) · 알람 전체 ON/OFF · 달력 연동 ON/OFF · 08시대 / 09시대 / 배차 없는 평일 기상 시각(`input type=time`) · 반복 간격(1~30분 select, 기본 5) · 총 반복 시간(10~120분 select, 기본 60) · 전체해제 모서리 랜덤 ON/OFF(기본 ON) · 기상 알람음 select·미리듣기 · 시험(10초·2분·5분) + 추가 알람(＋10분·＋20분) · 오늘 알람 전체해제 · 앞으로 10일 미리보기(달력·배차·예약사항 출처 칩).
- **설정 저장**: `localStorage ds.morning.cfg.v1` JSON (`morningCfg`/`morningCfgSave_`) → `NativeBridge.syncMorningConfig(json)` + `syncMorningAlarm` 으로 APK 에 즉시 넘겨 예약을 다시 잡는다. 기존 `ds.morning.on.v1`·`ds.morning.snd.v1` 유지.
- **예약현황 연동**: `morningReserveEarliestOf(iso)` — `M.reserves`(예약현황 탭) 중 그 날짜 · 상태 취소 아님 · 차량 3329 또는 미정인 줄의 가장 이른 `time`. 일일 배차 탭이 없거나 배차보다 예약이 빨라도 그 시각으로 08/09시대를 판정.
- **버전**: `HN_SW`·`sw.js` CACHE = `hn-puls-shell-v105`, `HN_BUILD`/`build.json` build `2026-12-21 16:21`, `build.json` `apk` v2.1.16 유지(v2.1.17 빌드 후 갱신).

### 3) Android 네이티브 (`android/app`, v2.1.17 · versionCode 21)
- **`MorningAlarmRule.kt`**: `Config(calOn·earlyMin·lateMin·noneMin·intervalMin·durationMin·randomCorner)` 기본값(달력 ON · 06:20/07:20/07:20 · 5분/60분 · 모서리 랜덤 ON) · `offsetList` · `evaluate(date, holiday, leave, earliest3329, cfg, earliestReserve)` · `Plan.src/srcLabel` · `nextAlarm(..., cfg, reserveByDate)`. `TIME_NONE = 7*60+20`.
- **`MorningAlarmManager.kt`**: 반복 슬롯마다 다른 요청코드 `REQ_SLOT_BASE=7301 + 슬롯번호`(`EXTRA_SLOT`, `EXTRA_FOLLOW`=기준 시각부터의 간격 분) · `slotPending`·`armSlots`(지난 슬롯은 건너뜀) · `cancelAllSlots`(추적 개수·기본 13개 · 옛 `REQ_ALARM_10/20` 정리) · `afterFire(offset)`(오늘 남은 슬롯이 있으면 유지, 마지막 슬롯 뒤에만 `reschedule`) · `hasActiveSlotsToday`(진행 창 보호 — 다음 날 계획이 들어와도 오늘 남은 슬롯을 덮어쓰지 않음) · `cancelTodayMorningAlarms`(오늘 남은 슬롯 취소 후 내일부터 재예약) · `scheduleTest`/`REQ_TEST=7205` 유지.
- **`MorningAlarmReceiver.kt`**: `EXTRA_FOLLOW` 간격 전달 · `MorningAlarmManager.afterFire(context, offsetMin)` 호출 · 테스트 알람 분리 · 15초 WakeLock 유지.
- **`MorningAlarmService.kt`**: 무제한 반복·PARTIAL_WAKE_LOCK·잠금화면 전체화면 유지. 「알람 해제」(`ACTION_DISMISS`)는 지금 슬롯만 정지(남은 슬롯 유지), 「전체해제」(`ACTION_DISMISS_ALL`)는 `cancelTodayMorningAlarms` + 정지.
- **`MorningAlarmActivity.kt` + `activity_morning.xml`**: `FrameLayout` 루트 · 가운데 시각·사유·반복 안내·「알람 해제」(match_parent 64dp — 기존 크기 그대로) · 「전체해제」 버튼은 `wrap_content` 52dp 로 **네 모서리(TOP|START · TOP|END · BOTTOM|START · BOTTOM|END) 중 `Random().nextInt(4)` 랜덤 위치**(18dp 여백). 설정 `randomCorner=false` 면 아래 가운데. 문구: `${intervalMin}분 간격으로 ${durationMin}분 반복 · 알람 해제: 지금 알람만 · 전체해제: 오늘 남은 알람까지`.
- **`Notifier.alarmNotification`**: 제목 `⏰ 3329 기상 알람 (+N분)` · 본문에 반복 간격·시간 · 액션 「알람 해제」·「전체해제」.
- **`Prefs.kt`**: `KEY_MORNING_CAL/T8/T9/TNONE/ITV/DUR/RND` · `KEY_MORNING_ADATE/AMIN/SLOTN` · `morningConfig`/`saveMorningConfig`.
- **`NativeBridge.kt`**: `@JavascriptInterface syncMorningConfig(json)` — `JSONObject` 로 `cal·earlyMin·lateMin·noneMin·intervalMin·durationMin·randomCorner` 저장(없는 키는 기존 값 유지).
- **`DispatchMonitorService.maybeRefreshMorningAlarm`**: `reserveEarliestMap()` — `?action=reserve` JSON(`rows[].date/time/veh/status`)을 읽어 14일 안 3329/미정 · 취소 아님 첫 예약 시각을 배차 탭 첫 시각과 합쳐 평가(더 이른 쪽) · `Prefs.morningConfig(p)` 적용 · 진행 창이면 남은 슬롯 보호.

### 4) 시험·검증
- **Kotlin 컴파일 성공**(JDK17 + kotlinc17 + 스텁 · SoundAlert/VoiceAlert/MainActivity 는 기존 스텁 대역) · **단위 시험 13클래스 81 tests OK** (MorningAlarmRuleTest v2.1.17 케이스 — 08시대·09시대·배차 없음 07:20·화요일·1/8월·예약현황 출처·설정 시각/달력 연동/반복 offsets 포함).
- **Python 전체 32파일 실패 0**: `test_morning_alarm` **134** · `test_back_sheet` 40 · `test_v39_web` 77 · `test_web_notif_guide` 103 · `test_notif_gate` 83 · `test_notifier_icon` 358 · `test_install_ver` 8 등.
- **라이브 Playwright 390px 검증** — `tmpwork/v107/verify_v107.py` (아래 보고 참조).
- Apps Script는 변경 없음 — 알람 시각 계산은 웹·APK 에만 있고 Apps Script 에는 없다(`09:00` 검색 결과는 시장 운영 시간 등 무관).

---

## v106 (2026-12-19 08:04) — **일반 직원 웹 알림 허용 안내·재표시 — 메인 안내 창 [알림 켜기] · 상단 배너 · 닫아도 탭 이동/재진입/새로고침/배너 클릭 시 다시 · 차단/iOS 설정 안내 · 관리자·관제용·APK 예외** (커밋 `1b6aa00` · 웹 sw v103→**v104** · 화면 2026-12-19 08:04 · Apps Script·TV·APK 변경 없음)

chris 님 지시(2026-12-19 07:59, 지니 전달): 일반 직원이 웹(모바일 · 아이폰 홈 화면 앱 · PC 브라우저)에서 알림 허용이 안 되었거나 웹 푸시 구독이 안 됐으면 메인 화면 안내 창과 상단 배너를 띄우고, 취소·닫기를 눌러도 다시 안내가 뜨게. 차단(`denied`) 상태면 브라우저 설정 방법도 안내. 관리자·관제용·네이티브 APK는 예외.

### 1) 동작 (`index.html`, sw v104)
- **대상·예외**: `wnExempt_()` — `isNativeApp()`(HnNative) · `isAdmin()`(관리자) · `roleNow()==='관제용'` · `/tv` 관제판은 예외. 그 밖의 직원이 로그인해 `Notification` 이 없거나 `Notification.permission !== 'granted'` 이거나, 허용됐어도 `pushManager.getSubscription()` 이 없으면 대상(`wnState_()` → `default`·`denied`·`nosub`·`nosupport`).
- **메인 안내 창(`#permask`)**: 로그인 직후·메인 화면 진입(`startApp` → `wnotiCheck(true)`) 때 뜬다. `[알림 켜기]`(#permask_ok) → `pushSub()` — `Notification.requestPermission()` → `pushManager.subscribe(VAPID)` → `notiRegister`(서버 push_sub)까지 한 번에. 완료되면 상태 `ok` → 안내 창·배너 즉시 숨김. `[닫기]`(#permask_no)는 안내 창만 닫는다(옛 #permblock 「알림을 허용해야 사용할 수 있습니다」 차단 화면 제거).
- **상단 배너(`#noti_bar`)**: 허용·구독이 완료되지 않은 동안 상시 표시. 문구는 상태별 — 「알림이 꺼져 있어요 · 배차 알림 켜기」 · 「알림이 차단되어 있어요 · 설정 방법 보기」(빨간 `.warn`) · 「알림 켜는 방법 보기」. 누르면 안내 창(`wnotiCheck(true)`). 관리자·관제용·APK 예외·`ok` 이면 즉시 숨김. `notiHomeSync()` 는 `wnState_` 로 배너만 맞추고 안내 창을 저절로 다시 열지 않는다(1초마다 팝업 없음).
- **재표시**: 닫아도 배너는 그대로. 탭 이동(`setTab`) · 날짜 이동(`goDate`, 배차 상세 열 때 제외) · 앱 재진입(`visibilitychange` · `pageshow` → `wnotiReentry_()`) · 새로고침(`startApp`) · 배너 클릭 때 안내 창이 다시 뜬다. 로그아웃·인증 만료 시 배너·안내 창 닫음.
- **차단(denied) 안내**: 제목 「알림이 차단되어 있어요」 · 버튼 「다시 확인」 · 창 안에 쉬운 설정 방법 카드 3개 — 📱 안드로이드 폰(크롬·삼성 인터넷: 주소창 왼쪽 자물쇠/설정 아이콘 → 알림 허용) · 💻 PC 브라우저(주소창 왼쪽 아이콘 → 알림 허용) · 🍎 아이폰·아이패드 Safari(공유 → 홈 화면에 추가 → 홈 화면 앱으로 열기 → 알림 허용). [다시 확인] 은 설정에서 허용으로 바뀌었으면 바로 구독까지 이어 간다.
- **미지원(iPhone Safari 탭 등 Notification/PushManager 없음)**: 「아이폰은 홈 화면에 추가하면 알림을 켤 수 있어요」 + 아이폰 가이드(닫기만). 그 밖 브라우저는 최신 브라우저 안내.
- **버전**: `HN_SW`·`sw.js` CACHE = `hn-puls-shell-v104`, `HN_BUILD`/`build.json` build `2026-12-19 08:04`, `build.json` `apk` v2.1.16 유지. `build.json` note 에 v104 기록.

### 2) 시험·검증
- **신규 `tools/test_web_notif_guide.py` 103항목 통과** — 정적(마크업·CSS·예외·재표시 훅·문구·버전) + dukpy 동작(예외 4종, default/denied/nosub/nosupport/iOS, 닫기→배너 유지→탭/재진입/배너 클릭/날짜/새로고침 재표시, pushSub 허용→구독→등록→숨김·거절→차단 안내·닫음 유지·[다시 확인]).
- **기존 Python 전체 31파일 0 실패**: `test_v39_web` 77 · `test_morning_alarm` 149 · `test_back_sheet` 40 · `test_notif_gate` 83 · 나머지 전부. (v104 버전 상수 반영 · `test_morning_alarm` 의 빌드된 apk v2.1.16 반영 · 날짜에 기대던 `test_tv_fixed` 는 "12-18" 고정 픽스처로 보정.)
- **라이브 390px Playwright 검증 33 통과 / 0 실패** (`/workspace/tmpwork/v104/verify_v104.py live`): 안내 창·배너·닫기 후 탭/visibilitychange/pageshow/배너 클릭/새로고침 재표시, [알림 켜기] → 권한 요청 1회·subscribe 1회 → 숨김·toast, denied 설정 안내·빨간 배너, 관리자·관제용 미표시, 허용·구독 완료(김주임) 미표시, 아이폰 Safari 미지원 안내, 가로 스크롤 0, 콘솔 오류 0.
- **라이브 SHA-256 일치**: index.html `8d001a11…50788` · sw.js `2a2e4033…bfb4bbc` · build.json `1df77bcd…b4834` (로컬=라이브).
- **스크린샷**: `/workspace/downloads/v104-web-notif-prompt-390.png`(직원 default 안내 창+배너) · `/workspace/downloads/v104-web-notif-denied-390.png`(직원 denied 차단 설정 안내).

---

## v105 (2026-12-18 19:53) — **3329 기상 알람 최종 규칙(배차 없는 평일 09:00) · 무제한 반복·화면 꺼짐 대응 · +10분/+20분 추가 알람 · 「모두 끄기」 · 10초/2분/5분 테스트 · 개인 복귀 버튼 크기** (앱 v2.1.16 코드 · 웹 sw v102→**v103** · 화면 2026-12-18 19:53 · APK v2.1.16 빌드 대기)

사용자 추가 지시 4건을 v2.1.16(versionCode 20)에 최종 반영.
1. "알람은 끄기 전까지 무제한 계속 울림" 2. "화면 꺼진·잠금 상태에서도 확실히 깨어나 울림"
3. "`5분 뒤 테스트` 버튼 추가" → 추가로 "`2분 뒤` 테스트(120초)" 와 "화면 꺼진 상태 테스트"까지.
4. "차량 복귀버튼을 차량 메모 크기 버튼과 비슷하게 — 개인별 복귀버튼만 / 관리자 복귀버튼 말고".
5. "해당 날짜 +10분·+20분 추가 알람 · 모두 끄기 버튼 · 오늘 알람 모두 끄기".
6. 최종 규칙 확정: "모두 3329 배차 연동, 연차·공휴일·토·일 안 울림 / 배차가 없는 평일은 09:00(화요일 포함), 연차면 꺼짐(달력 연동)".

### 1) Android 네이티브 (`android/app`, v2.1.16)
- **무제한 반복 (`MorningAlarmService.kt`)**: `MAX_RING_MS`(60분) 자동 종료 타이머(`stopRun`·`postDelayed`) 제거 — 「알람 해제」·「모두 끄기」 전까지 소리·진동이 끝없이 반복. Ringtone 폴백 경로(API 28 미만)도 `ringRepeat` 4초마다 `isPlaying` 확인 후 다시 재생.
- **화면 꺼짐·잠금 대응**:
  · `MorningAlarmService`: 알람 시작 시 `PowerManager.PARTIAL_WAKE_LOCK`(`hnpuls:morning-alarm`)을 **시간 제한 없이**(`setReferenceCounted(false)` · `acquire()`) 획득, `stopRinging()`·`onDestroy()` 에서 안전하게 해제.
  · `MorningAlarmReceiver`: `onReceive` 직후 15초짜리 `PARTIAL_WAKE_LOCK`(`hnpuls:morning-rx`, `acquire(15000L)`)을 잡아 서비스가 자기 WakeLock 을 잡을 때까지 CPU 유지.
  · `MorningAlarmActivity`: Android 8.1+ `setShowWhenLocked(true)`/`setTurnScreenOn(true)` + 모든 버전에서 `FLAG_SHOW_WHEN_LOCKED | FLAG_TURN_SCREEN_ON | FLAG_DISMISS_KEYGUARD | FLAG_KEEP_SCREEN_ON` + `KeyguardManager.requestDismissKeyguard`(API 26+, 잠금 중일 때) — `onNewIntent` 에서도 재적용. 볼륨 키를 알람 스트림으로.
- **+10분·+20분 추가 알람 (`MorningAlarmManager.kt`)**: 정규 알람(REQ_ALARM=7201) 예약 시 같은 날짜 `+10분`(REQ_ALARM_10=7202) · `+20분`(REQ_ALARM_20=7203) 후속 알람 2건도 함께 예약(`EXTRA_FOLLOW`=10/20). OFF · 대리 아님 · 알람 꺼지는 날이면 세 요청 모두 취소. 오늘 후속 알람이 아직 진행 창(T~T+20분)에 있으면 다음 날 정규를 잡을 때 `REQ_ALARM_10/20` 슬롯을 덮어쓰지 않는다(`followUpsInFlight`). 진행 창이 끝나거나 「모두 끄기」 때 다음 날 +10/+20 을 새로 잡는다.
- **알람 해제 vs 모두 끄기**: `ACTION_DISMISS`(알람 해제)는 지금 알람만 정지(후속 유지, `stopRinging` 에서 reschedule 제거). `ACTION_DISMISS_ALL`(모두 끄기)은 지금 정지 + `cancelTodayMorningAlarms()` — 오늘 남은 +10/+20(아직 안 울린 오늘 정규 포함) 취소 후 내일부터 다음 켜지는 날 정규·추가 알람 재예약. 알림(`Notifier.alarmNotification`)에 「알람 해제」·「모두 끄기」 두 액션, +10/+20 제목·문구. `activity_morning.xml` 에 `morningDismissAll`(「모두 끄기」) 버튼 + `morningFollowNote` 추가, `MorningAlarmActivity` 가 `MorningAlarmService.dismissAll()` 호출. `Prefs.KEY_MORNING_FDATE/FMIN/FOLLOW` 추가, `NativeBridge.cancelTodayMorningAlarms(): Boolean`(@JavascriptInterface).
- **최종 규칙 (`MorningAlarmRule.kt`)**: `TIME_NONE = 9*60`. 3329 배차가 없는 평일(화요일·방학 화요일 포함)은 **09:00 · "배차 없음" · code `none`**. 배차가 있으면 — 비방학 화요일 06:20 · 08:59 이하 첫 배차 06:20 · 09:00 이상 첫 배차 07:20(방학 화요일 09:00+ 포함, 08:59 이하는 06:20). 토·일·공휴일·박대리/3329 연차는 꺼짐. `followMinute`/`followTimes`(+10·+20분) 추가.
- 단위 시험 `MorningAlarmRuleTest.kt`: 09:00 규칙(화요일·방학 화요일·금요일) · `followUpTimesAddTenAndTwentyMinutes` · testDelaySec 120/300 추가.

### 2) 웹 (`index.html`, sw v103)
- **테스트 버튼 3종**: `#set_morning` 에 `10초 뒤 테스트`(#set_morning_test) · `2분 뒤 테스트`(#set_morning_test120 · data-sec=120) · `5분 뒤 테스트`(#set_morning_test300 · data-sec=300), 한 줄 3등분. `#morningSheet` 도 `#ms_test` / `#ms_test120` / `#ms_test300` 나란히 3등분. `morningTestTap(sec)` — 앱은 `HnNative.testMorningAlarm(120/300/10, sndId)`, 웹은 미리듣기 + **"2분/5분/10초 뒤에 기상 알람이 울립니다"** 안내·토스트.
- **추가 알람·모두 끄기**: `morningLine` 에 **`(+10분·+20분)`** 표시(예: `12/21(월) 09:00 (+10분·+20분) · 배차 없음`). `#morningSheet` 에 `#ms_follow_note`(+10분·+20분 안내) · **`오늘 알람 모두 끄기`(#ms_cancel_all)** 버튼 → 앱은 `HnNative.cancelTodayMorningAlarms()` 호출 후 결과 안내, 웹은 "앱에서만 됩니다" 안내.
- **최종 규칙 (`morningRuleFor`)**: `MORNING_NONE_MIN = 540`. 배차 없으면 09:00 · `배차 없음` · `none`(화요일 포함), 배차 있으면 기존(화요일 06:20 / 08:59 이하 06:20 / 그 외 07:20). 토·일·공휴일·달력 연차(`calLeaveLabels` → `morningLeaveOf`) 꺼짐.
- **개인별 복귀 버튼 크기**: 390px 이하에서 `.vretbar:not(.multi) .vretb` 만 `height:28px; min-width:2.9rem; justify-content:center; padding:0 .5rem; gap:.24rem; border-radius:9px; font-size:min(.72rem,11.5px); font-weight:750` — 차량 메모·⏰ 알람·📉 증시 버튼과 같은 높이·글씨·굵기. 관리자 4대 `.multi` 는 그대로(10.2px·28px·padding 3px). 369px 도 동일 크기 유지.
- `HN_SW` · `sw.js` CACHE = `hn-puls-shell-v103`, `build.json` `sw` v103 · `build` 2026-12-18 19:53. `build.json` `apk` 는 v2.1.15 유지(지니 v2.1.16 빌드 대기).

### 3) 검증
- **Kotlin**: JDK17+kotlinc17+스텁으로 컴파일 성공(변경 파일 전부 · 전체 main 중 VoiceAlert/SoundAlert 스텁 제외) · 단위 시험 **13클래스 79 tests OK** (`/workspace/tmpwork/alarmcheck/out_v103`).
- **Python 전체 30파일 0 실패**: `test_morning_alarm.py` **149** (v103 케이스 추가) · `test_back_sheet` 40 · `test_v39_web` 77 · `test_market_sheet` 26 · 나머지 전부 통과.
- **Playwright 390px**: `tmpwork/v103/verify_v103.py` 로컬 22/22 — 3버튼 나란히·겹침 0 · `오늘 알람 모두 끄기` · `(+10분·+20분)` · 개인 복귀 버튼 28px/11.5px/750 · 369px · 관리자 `.multi` 유지.
- 라이브 스크린샷: `downloads/v103-morning-5min-test-390.png` · `downloads/v103-daeri-main-390.png`.

---

## v104 (2026-12-18 19:50) — **3329 기상 알람음 선택 + 10초 뒤 테스트 · 대리 전용 메인 ⏰ 알람/📉 증시 버튼과 확인창 · Apps Script `?action=market`(90초 캐시)** (앱 v2.1.16 · 웹 sw v101→**v102** · 화면 2026-12-18 19:50 · Apps Script v45→**v46** `BUILD v46-2026-12-18a` · APK v2.1.16 빌드 대기)

사용자 지시(추가): "대리 앱에만 주식 코스피 코스닥 확인창도 버튼으로 눌러서 확인하게해라 / 알람도 버튼이 있게해라".
기존 브리프: 3329 기상 알람의 알람음 선택 + 실기기 「10초 뒤 테스트」.

### 1) 웹 — 대리 전용 버튼·시트 (`index.html`, v102)
- **메인 배차 상단 액션 줄(`#vbar`, 차량 메모·복귀 옆)**: `roleNow() === '대리'` 일 때만 **`⏰ 알람`(#bMorning)** · **`📉 증시`(#bMarket)** 버튼이 보인다. 다른 직책(관리자·김주임·위주임·팀장·관제용 등)에서는 두 버튼 모두 `hidden`(직접 호출도 `roleNow()` 검사로 무시). 390px에서 차량 메모·복귀·문서·＋와 겹침 0·가로 스크롤 0.
- **⏰ 알람 시트(`#morningSheet`)**: 다음 알람 예정(`06:20`/`07:20`/꺼짐 사유·다음 알람), ON/OFF(#ms_on), 기상 알람음 선택(#ms_snd_sel), 미리듣기, **`10초 뒤 테스트`(#ms_test)**.
- **설정 시트 `#set_morning`(대리 전용, v2.1.15 줄 확장)**: 이제 `<div id="set_morning" hidden>` 안에 세 줄 —
  ① 3329 기상 알람 ON/OFF · ② **기상 알람음**(`#set_morning_snd_sel`, `ds.morning.snd.v1`, 기본 `'0'` = `0. 폰 기본 알람음` + SND_LIST 1~30 모두 31개 · 미리듣기) · ③ **알람 시험**(`#set_morning_test` = 「10초 뒤 테스트」, `#set_morning_test_st` 안내).
- **알람음 저장/동기화**: `morningSndId()`/`morningSndSet()` — `ds.morning.snd.v1`('0' 또는 1~30, 잘못된 값은 0). `hnNativeMorningSync` 가 `syncMorningAlarm` 뒤 **`HnNative.syncMorningSound(String(sndId))`** 도 호출. `10초 뒤 테스트` → 앱은 **`HnNative.testMorningAlarm(10, sndId)`**, 웹 브라우저는 선택한 소리 미리듣기 + **"10초 뒤에 기상 알람이 울립니다"** 문구/토스트.
- **📉 증시 시트(`#marketSheet`)**: `?action=market`(아래 v46) 응답으로 **코스피·코스닥·S&P500·나스닥** 현재 지수·전일 종가·등락률(%)·세션 날짜·최근 조회 시각(+캐시 표시)·알림 기준(`-1% / -2% / -3% 하락 시 대리 앱으로 알림` · 한국장 09:00~15:40 · 미국장 매일 08:00)·**새로고침**(`fresh=1`). 하락 카드 파랑·상승 카드 빨강(한국식), -1/-2/-3% 도달 지수는 `-N% 기준 도달` 표시. 직책이 대리일 때만 열리고 `forbidden` 응답은 안내 문구.
- `SHEET_IDS` 에 `morningSheet`·`marketSheet` 추가(15→17개). `sw.js` CACHE · `HN_SW` · `build.json` `sw` = `hn-puls-shell-v102`, `HN_BUILD`/`build.json` `build` = `2026-12-18 19:50`.

### 2) Android 네이티브 (`android/app`, **v2.1.16 / versionCode 20** — 지니 `publishApks` 빌드 대기)
- `build.gradle.kts` `versionName = "2.1.16"`, `versionCode = 20`. **app.apk·admin.apk 실물은 아직 v2.1.15** — 지니가 `gradle publishApks` 로 두 APK를 함께 빌드해야 한다.
  · 빌드 후 `build.json` `apk` 를 `v2.1.16` 으로, `install.html`·`install/index.html` 의 `[data-apk-ver]` 도 `v2.1.16` 으로 올린다. 그 전까지 `test_install_ver.py` 는 build.json apk·설치 표시 = 지난 배포본(v2.1.15), gradle 은 한 패치 앞(v2.1.16)인 '빌드 대기'를 허용한다.
- **Prefs.kt**: `KEY_MORNING_SND="morning_snd"`(기본 0, 0~30), `morningSoundId()` · `KEY_MORNING_TEST`.
- **NativeBridge.kt**: `@JavascriptInterface syncMorningSound(sndId: String?)` · **`@JavascriptInterface testMorningAlarm(delaySec: Int, soundId: Int)`** (선택 알람음 저장 → `MorningAlarmManager.scheduleTest(ctx, sec)`).
- **MorningAlarmManager.kt**: `ACTION_TEST` · `REQ_TEST=7205`(정규 REQ_ALARM=7201 과 분리 — 정규 예약을 덮어쓰지 않음) · **`scheduleTest(ctx, delaySec=10)`** — `System.currentTimeMillis()+delaySec*1000` 에 예약, 정확 알람 권한 없으면 `setExactAndAllowWhileIdle → setAndAllowWhileIdle` 폴백(기존 `arm()` 공통부).
- **MorningAlarmReceiver.kt**: `ACTION_TEST` 는 알람 ON/OFF 와 무관하게 `MorningAlarmService.start(context, isTest=true)`(정규 재예약 없음). 정규 알람은 이전과 같음.
- **MorningAlarmService.kt**: `Prefs.morningSoundId()` 에 따라 —
  · `0` → 기존처럼 `RingtoneManager.getDefaultUri(TYPE_ALARM)`(없으면 `TYPE_NOTIFICATION` → `TYPE_RINGTONE`) MediaPlayer 반복.
  · `1~9·11~20` → `SoundSynth.render` 로 같은 합성음 PCM → **`SoundSynth.playLoop(..., USAGE_ALARM)`** 로 반복(AudioTrack 반복 쓰기, `PcmLoop.stop()`).
  · `10` → 진동만(소리 없음). · `21~30` → 내장 `res/raw/v21~v30.mp3` MediaPlayer `USAGE_ALARM` `isLooping=true` 반복.
  · 진동 반복(`createWaveform(pattern, 0)`) · 전체화면 `MorningAlarmActivity` · 「알람 해제」 · 최대 60분(`MAX_RING_MS`) 모두 그대로. 테스트 알람은 알림 제목 `⏰ 3329 기상 알람 테스트`, 전체화면 사유 `10초 테스트`.
- **MorningAlarmRule.kt**: 순수 규칙 `soundIdOf(v)`(0 또는 1~30 보정) · `testDelaySec(v)`(0 이하면 10초, 최대 3600초) + `MorningAlarmRuleTest` 케이스 추가.
- **성공 판정 X**: 이 환경에는 Android SDK/Gradle 이 없어 실제 APK 빌드·실기기 확인은 못 했다(JDK17+kotlinc+스텁으로 컴파일·단위 시험만). 지니가 빌드해야 실기기에서 알람음·10초 테스트가 동작한다.

### 3) Apps Script v46 (`apps-script.gs` · 편집기 Code.gs·PushTrigger.gs 갱신 후 배포 완료)
- **`?action=market`** — 대리 앱 「📉 증시」 확인창용. `authOk` 필요 · 계정 직책이 정확히 `대리` 가 아니면 `forbidden`(서비스 토큰은 통과). 응답:
  `{ok:true, at, atIso(+09:00), cached, ttlMs:90000, liveCount, indices:[{key,name,sym,ok,price,prevClose,pct,level,sessionDay,err}…]}`
  (순서 `ks` 코스피 · `kq` 코스닥 · `sp` S&P500 · `nd` 나스닥 — 기존 `mktFetchQuote_` 재사용).
- **90초 캐시** 스크립트 속성 `mkt.quote.v1` — 두 번째 호출은 Yahoo 재호출 0(`cached:true`). `fresh=1`(새로고침)은 캐시를 건너뛰되 10초 안에는 재호출하지 않음. 실패한 지수는 직전 캐시 값으로 대신(`stale:true`, `err`), 캐시도 없으면 그 지수만 `ok:false`.
- 편집기용 `marketApiProbe()` 추가 · **`BUILD = v46-2026-12-18a`**. 편집기에서 `marketApiProbe` 실행(19:37) — 실 Yahoo 4지수 성공: 코스피 `5150.48 -0.06%`, 코스닥 `746.92 +0.47%`, S&P500 `7196.60 +3.19%`, 나스닥 `24420.18 +4.14%`.
- **배포 v46(2026-12-18 19:38)** — 기존 배포 ID·웹앱 URL 그대로. 라이브 `push_key` → `build:"v46-2026-12-18a"` 확인, `?action=market` 무토큰 → `unauthorized`. 트리거 3종 그대로(`pushTick`·`pushOnChange`·`reserveHidePastRows`).

### 4) 검증
- **Kotlin**: 전체 main(스텁 제외 3파일) + 단위 시험 10클래스 컴파일 성공 · **61 tests OK** (기존 60 + `morningSoundIdAndTestDelayRules`) — `/workspace/tmpwork/alarmcheck/`.
- **Python 전체 스위트 30개 파일 0 실패**: 신규 `test_market_api.py` 25 · `test_market_sheet.py` 26 · `test_morning_alarm.py` 116(v2.1.16 케이스 추가) · `test_install_ver.py` 8(빌드 대기 허용) · 나머지 전부 통과.
- **Playwright 라이브(390px) 30 통과 / 0 실패** (`/workspace/tmpwork/alarmcheck/verify_v102.py`): 대리 메인 ⏰ 알람·📉 증시 버튼 보임·기존 버튼과 겹침 0·가로 스크롤 0, 설정 `#set_morning` 알람음 31개(0. 폰 기본 알람음 기본값)·10초 테스트 버튼·22번 선택 저장, 알람 시트·증시 시트 4지수/등락률/최근 조회/알림 기준/새로고침(fresh=1), 관리자·김주임·위주임·팀장·관제용 두 버튼 완전 hidden.
- **라이브 일치**: `https://hn-puls.github.io/index.html`·`sw.js`·`build.json` SHA-256 로컬과 MATCH.
- **스크린샷 `/workspace/downloads/`**: `v102-morning-sound-test-390.png`(설정 #set_morning) · `v102-daeri-main-buttons-390.png`(대리 메인 버튼) · `v102-market-sheet-390.png`(📉 증시 확인창) · `v102-morning-sheet-390.png`(⏰ 알람 시트) · `v102-admin-main-buttons-hidden-390.png`(관리자 숨김 확인).
- **남은 것**: ① 지니가 `gradle publishApks` 로 v2.1.16 APK(일반·관리자)를 빌드해 커밋 → 그다음 `build.json apk`·설치 페이지 `data-apk-ver` 를 `v2.1.16` 으로. ② 실기기에서 알람음 반복·10초 테스트 확인.

## 설치 안내 (2026-12-18 19:10) — **APK 최신 버전 v2.1.15 표시** (설치 페이지 `install/index.html`·`install.html` · `build.json` apk 필드 · 웹 화면 sw·build 변경 없음)

- **상단**: 히어로 배지줄 `.hero-badges` 에 `최신 버전 v2.1.15`(흰 배경·파란 테두리, 숫자 파란 굵게) 추가 — 기존 차량 배지와 나란히(340px까지 한 줄, 넘침 0).
- **다운로드 버튼**: `#btn-apk` 안 두 줄(`.btn-txt`) — `안드로이드 앱 다운로드 (.apk)` + 아래 작은 줄 `최신 버전 v2.1.15`.
- **자동 최신화**: `build.json` 에 `"apk": "v2.1.15"` 필드 추가(APK 빌드 때 함께 올린다). 설치 페이지 스크립트가 `/build.json?t=…`(no-store)을 읽어 `[data-apk-ver]` 두 곳을 맞춘다 — 못 읽으면 HTML 기본값 `v2.1.15` 유지.
- 두 벌(`install/index.html` = `install.html`) 바이트 동일 복사. `install/` 폴더엔 `index.html` 하나뿐 — `install/admin.html` 등 다른 설치 페이지는 없다.
- 검증: 신규 `tools/test_install_ver.py` **8 통과 / 0 실패**, 기존 `tools/test_*.py` 27개 스위트 모두 0실패. Playwright 로컬(390px·340px·아이폰 UA) — 가로 스크롤 0, 배지·버튼 표시, build.json `apk` 를 v9.9.9 로 바꿔 자동 최신화 확인.
- 라이브: `https://hn-puls.github.io/install/` 갱신 확인 · 390px 스크린샷 `/workspace/downloads/install-version-390.png`.

## v103 (2026-12-18 18:45) — **3329 박대리 전용 기상 알람 · 08:00 미국장 알림 정시 깨우기 · 증시 전용 제목(📉 증시 하락) · 폰 기본 알림음 · 미리듣기 진입 네이티브 진동 · 개인 복귀 버튼/접속자 칩 크기 (앱 v2.1.15)** (웹 sw v100→**v101** · 화면 2026-12-18 18:45 · Apps Script 변경 없음 · APK v2.1.15 빌드 대기)

사용자 직접 지시: "3329 대리전용 알람 모드 가능해? … (화요일은 무조건 6시20분 … 1월달과 8월달은 방학이라 … 7시20분 … 9시 일정이 있으면 7시20분 … 일정이 없으면 무조건 7시20분 … 박대리 연차이거나 공휴일 토요일 일요일 알람금지) (박대리만 알람기능칸 밑에다 만들어 ^^)" · "3329 박대리 전용으로 주식보고 알람기능 추가" · "개인복귀버튼은 옆에 차량 메모랑 크기 같게해라" · "접속자 이미지는 작게 만들어 6명다들어오면 안보이잖아" · "알림음 설정은 핸드폰 기본 벨소리 사용가능하게해" · 갤럭시 노트9(Android 10) 알림음 미리듣기 진동 미작동 제보 · **"박대리만 보이게해라"**

### 1) 3329 박대리 전용 기상 알람 (`index.html` · Android `MorningAlarmRule/Manager/Service/Receiver/Activity.kt` · `SheetCalendar.kt`)
- **설정 줄**: 설정 시트 알림 칸(복귀 알림음) 바로 아래 `#set_morning` 「3329 기상 알람」 — **`roleNow() === '대리'` 일 때만 `morningSync()` 가 `show()`** 로 보여 주고, 다른 직책(관리자·김주임·위주임·팀장·관제용 등)은 `hidden`(기본 hidden). ON/OFF(`ds.morning.on.v1`, 기본 켜짐) + 내일 기준 미리보기 — `12/21(월) 07:20 · 일정 없음` · `12/22(화) 06:20 · 화요일` · `12/19(토) 알람 꺼짐 · 주말` · `12/22(화) 알람 꺼짐 · 박대리 연차`(꺼지는 날이면 그다음 실제 알람 줄 `다음 알람 12/21(월) 07:20 · 일정 없음` 도 함께).
- **규칙(웹 `morningRuleFor` = Kotlin `MorningAlarmRule.evaluate`)**: 금지 = 토·일·공휴일(M.holidays/HOLIDAYS)·그 날 3329/박대리 연차. **06:20** = 화요일(1월·8월 방학 제외) 또는 그 날 3329 첫 배차(취소 제외)가 08:59 이하(08:00~08:59·8시 이전 포함). **07:20** = 그 밖(09:00 이후 첫 배차·배차 없음·1·8월 화요일 → 방학 화요일 사유 표시).
- **동기화**: `hnNativeSync`·`finishLoad`·토글 때 `HnNative.syncMorningAlarm(on, date, time, reason)` — 대리 아니거나 꺼짐이면 `'0'`(예약 즉시 취소).
- **네이티브 예약**: `MorningAlarmManager` 가 `AlarmManager.setAlarmClock`(정확 알람)으로 예약, Android 12+ `canScheduleExactAlarms()` 없거나 실패 시 `setExactAndAllowWhileIdle` → `setAndAllowWhileIdle` 폴백. 매니페스트에 `SCHEDULE_EXACT_ALARM`·`USE_EXACT_ALARM`·`USE_FULL_SCREEN_INTENT`·`FOREGROUND_SERVICE_MEDIA_PLAYBACK` 추가. `MorningAlarmReceiver` → `MorningAlarmService`(Foreground Service `mediaPlayback`, 채널 `hn_puls_alarm_v1` IMPORTANCE_HIGH, 전체화면 `MorningAlarmActivity` + **「알람 해제」 액션 버튼**, `RingtoneManager.TYPE_ALARM` MediaPlayer 반복 + 진동 반복, **최대 60분(1시간)** 뒤 자동 정지, 해제 시 정지·다음 알람 재예약). `BootReceiver`·`MainActivity` onCreate/onResume 에서 캐시로 재예약.
- **자동 재예약**: `DispatchMonitorService` 가 근무시간 `tabs`/`read` 조회 때마다(15분 한도 `Prefs.morningDue`) 그 날짜 배차 탭(3329 첫 배차) + 그 달 달력 탭(`SheetCalendar.parseDays`/`leaveOn` — 박대리/3329 연차)을 읽어 다음 알람 계산·예약. 앱 복귀 시엔 웹이 불러 준 계산값을 `applyWebPlan` 으로 즉시 반영.

### 2) 08:00 정시 미국장 알림 깨우기 · 증시 전용 제목 (`DispatchMonitorService.kt` · `Notifier.kt` · `NoticeRule.kt` · `MorningAlarmRule.kt`)
- **절전 예외**: `SleepPolicy` 절전 중이어도 **대리 기기는 매일 08:00~08:10 KST** 창에서 `?action=notice` 를 1회 확인(`MorningAlarmRule.usNoticeAllowed`), 그 전에는 `usSleepDelayMs` 로 절전 확인 지연을 08:00 까지 당김. `processNotice` 는 같은 창에서 증시 글(`📉 …`)이면 알림 시간(09~18시) 밖이어도 게시. 토요일 08:00(금요일 미국장)도 포함.
- **전용 제목**: `NoticeRule.isMarket/titleBody` — 서버 문구가 `📉 코스피 …` / `📉 간밤 미국장 …` 이면 `Notifier.postNotice` 제목을 `📢 공지사항` 대신 **`📉 증시 하락`** 으로.

### 3) 알림음 '폰 기본 알림음'(id 0) · 미리듣기 네이티브 진동 (v2.1.15)
- **웹**: `SND_LIST` 맨 앞 `{id:0, name:'폰 기본 알림음'}` · `#set_snd_sel` option value 0 · `sndIsDefault()/sndId/sndSet/sndName/sndPlay/sndPreviewPlay/vretSndId/vretSndSet/sndSync/vretSync` 모두 0 허용(기존 1~30 그대로). 0 이면 자체 합성음(`sndPlay`)을 끄고 OS 알림음(`silent:false`)에 맡김, 미리듣기는 앱이면 `playPreview('0')` 로 네이티브 기본음을 재생.
- **Android**: `SoundAlert.defaultToneUri()` = `RingtoneManager.getDefaultUri(TYPE_NOTIFICATION)` (없으면 `TYPE_RINGTONE`) · `playDefaultTone`(USAGE_NOTIFICATION) — `preview(0)`/`alert(0)` 에서 재생. `Prefs.soundId/retSoundId`·`NativeBridge.syncAuth/playPreview` 가 0 을 받아들임. `Notifier` 채널은 무음 리소스 유지(기본음과 겹침 없음).
- **미리듣기 진동(노트9 Android 10)**: `NativeBridge.vibratePattern(pattern)` 추가(`SoundAlert.vibrate`), `index.html` `hnVibrate(pattern)` — `HnNative.vibratePattern` 이 있으면 네이티브 Vibrator 로 먼저 울리고, 없으면 `navigator.vibrate` 폴백. `sndPreviewPlay`·`sndVibeLong_`·`netAlert_` 가 `hnVibrate` 사용. `SoundAlert.preview` 의 중복 진동 제거(웹이 울림).

### 4) 화면 수정 (v101)
- **개인 복귀 버튼 = 차량 메모 크기**: `.vretbar:not(.multi) .vretb` 를 `.vchip` 과 같은 높이·글씨·패딩·굵기로 고정(기본 1.9rem·.62rem 패딩·.78rem·650, ≤430px 28px·3px·min(.64rem,10.2px), ≤369px 2px·min(.6rem,9.8px)). 관리자용 다대 축소(.multi)와 분리.
- **상단 접속자 칩 컴팩트**: `.pchip` .72→**.56rem**·패딩 .16/.28rem·radius .34rem, `.plb` .58rem, `.pres .plist` 가로스크롤 → **flex-wrap:wrap**(overflow visible) — 390px에서 6명이 한 줄에 모두 들어가고 날씨 배지와 겹침 0(8명이면 2줄로 접힘).

### 5) 버전·시험·검증
- `android/app/build.gradle.kts` **versionName 2.1.15 / versionCode 19**. 웹 sw v101 · build 2026-12-18 18:45.
- **Kotlin 실제 컴파일·실행**(JDK17 + kotlinc 2.0.21 + 안드로이드 스텁, `tmpwork/morningcheck`): 신규 `MorningAlarmRuleTest` **10/10** 포함 기존 규칙 시험 10개 클래스 **60/60 통과**. 수정·신규 Android 소스(`MorningAlarm*`·`NoticeRule`·`SheetCalendar`·`Prefs`·`Notifier`·`DispatchMonitorService`·`NativeBridge`·`MainActivity`·`BootReceiver`) 스텁 컴파일 오류 0.
- **Python 전체 27개 스위트 통과 / 실패 0** — 신규 `tools/test_morning_alarm.py` **93항목**(웹 규칙·미리보기·대리 전용 숨김·syncMorningAlarm·vibratePattern·기본 알림음·Android 정적 검증·CSS), `test_notifier_icon` 알림 8가지로 갱신(356항목 0 실패), `test_notif_gate`·`test_v39_web` 버전 갱신.
- **Playwright 390px 로컬 검증 28 통과 / 0 실패**(`tmpwork/morningcheck/verify_v101.py`): 대리 — 차량 메모·복귀 버튼 높이 28/28·글씨 10.2px·패딩 동일(360px도 동일), 6명 접속 칩 전부 보임·날씨 겹침 0(8명 wrap 확인), 설정 3329 기상 알람 보임(미리보기 `12/19(토) 알람 꺼짐 · 주말` + `다음 알람 12/21(월) 07:20 · 일정 없음`), 관리자·김주임·위주임·팀장·관제용은 `hidden`·높이 0. 스크린샷 `/workspace/downloads/`: `v101-daeri-vret-btn-390.png` · `v101-6online-390.png` · `v101-daeri-morning-setting-390.png`.
- **미검증**: APK 실제 빌드·실기기(알람 울림·08:00 깨우기·기본 알림음)는 Android SDK 부재로 못 했습니다 — 지니 쪽 `gradle publishApks` 로 v2.1.15 빌드 후 확인 필요.

## v102 (2026-12-18 18:23) — **뒤로 가기 버튼 → 열린 창(시트)만 닫기 — 앱 종료 대신 맨 위 시트 하나씩** (커밋 `d263d37` · 웹 sw v99→**v100** · 화면 2026-12-18 18:23 · Apps Script·TV 변경 없음 · APK 재빌드 불필요)

사용자 직접 지시: "사진속 상태에서 뒤로가기버튼 누르면 앱이 사라진다 / 그러지말고 뒤로가기 버튼 누르면 탭이 사라지는 기능으로 바꿔라" (첨부 사진: 배차 이용자 상세 바텀시트 `김준상` 열림 상태)

### 1) 원인
- Android `MainActivity.onBackPressed()`(v2.1.14)는 `webView.canGoBack()` 이면 `goBack()`, 아니면 앱 종료다.
- 시트를 열 때 `history.pushState` 를 하지 않아 히스토리가 1칸뿐 → `canGoBack()` 이 false → 시트가 열린 채로 뒤로 가기를 누르면 앱이 닫혔다.
- `index.html` 에서 히스토리를 쌓고 `popstate` 를 받아 시트를 닫으면 **이미 배포된 APK v2.1.14 와 모바일 브라우저 모두에서 바로** 동작한다(앱 코드 변경 없음).

### 2) 수정 — `index.html`
- `SHEET_HIST = { stack: [], seq: 0, skip: 0 }` — 연 순서대로의 시트 id(맨 뒤가 가장 위), pushState 토큰, 직접 닫으며 되돌린 popstate 를 건너뛸 수.
- `openSheet(id)` → `sheetHistPush_(id)`: 처음 여는 시트면 `history.pushState({ hnSheet: seq, id: id }, '')` 로 한 칸 쌓는다(이미 열린 시트는 다시 쌓지 않음 · 시트 15개 전부 `SHEET_IDS` 한 곳에서 처리).
- `sheetHistPop_()` — `popstate`(폰 뒤로 가기)가 오면 `SHEET_HIST.stack.pop()` 으로 **맨 위 시트 하나만** `hidden=true` 로 닫는다. 아래 시트가 남아 있으면 배경(veil)·본문 스크롤 잠금·`SHEET_OPEN` 은 유지하고, 마지막 시트가 닫히면 `sheetCloseDone_()`(예전 `closeSheets()` 뒷부분: veil·overflow·`OPEN.kind`·`ACCT`·겹침 경고·편집 표시·`PENDING_RENDER`·`pollSoon`)를 그대로 실행한다.
- `closeSheets()`(닫기·저장·배경 탭·Esc·자동 닫힘) — 쌓아 둔 칸 수 `n` 만큼 `sheetHistBack_(n)` 로 `history.go(-n)` 하고, 그때 돌아오는 `popstate` 한 번은 `skip` 으로 건너뛴다(1.5초 안에 안 오면 skip 자동 해제). 열기·닫기를 반복해도 히스토리 칸이 누적되지 않는다.
- `bindEvents()` → `sheetHistBind_()` 로 `window.addEventListener('popstate', sheetHistPop_)` 연결.
- 시트가 없는 다른 탭(달력·관리자 등)의 뒤로 가기는 `stack` 이 비어 있어 아무것도 하지 않는다(전과 같이 앱 이탈). `pushState`/`go` 가 없거나 오류를 내는 웹뷰에서도 시트 열기·닫기는 그대로 동작.

### 3) 버전
- `sw.js` CACHE `hn-puls-shell-v99` → **`hn-puls-shell-v100`**, `build.json` `2026-12-18 18:03` → **`2026-12-18 18:23`**, `index.html` `HN_SW`·`HN_BUILD` 동일. Apps Script·TV·APK 변경 없음.

### 4) 시험 — 전체 26개 스위트 **1709항목 통과 / 실패 0** (저장소에 fixtures 가 없어 못 도는 `gstest.py` 제외)
- 신규 `tools/test_back_sheet.py` **40항목**: 정적(HTML 시트 15개 = `SHEET_IDS`·openSheet/closeSheets/popstate 연결), 열기→`pushState` 1회·상태 `{hnSheet, id}`·스크롤 잠금, 뒤로 가기→시트만 닫힘·`SHEET_OPEN=false`·배차 탭 유지, 15개 시트 각각, 중첩 2단(상세→수정)·3단(설정→계정→비밀번호) 한 개씩 닫힘, 같은 시트 두 번 열어도 칸 1개, 직접 닫기 `history.go(-N)`·`skip` 소비·칸 누적 없음·재열기 정상, 시트 없는 달력 탭 `popstate` 무영향, `pushState`/`go` 오류·`history` 없음 환경 안전, 버전 일치.
- `test_v39_web.py` v100 반영 **77항목**, 나머지 스위트 전부 0 실패.

### 5) 배포·라이브 검증
- `main` 커밋 `d263d37` 푸시. **GitHub Pages SHA-256 로컬 일치**: `index.html 1f89ce8d…` · `sw.js c8a1b93d…` · `build.json 669d3f2e…` (푸시 후 약 30초).
- **Playwright 라이브 390px 28 통과 / 0 실패**(`tmpwork/backsheetcheck/verify_back_sheet.py live`): `김준상` 배차 클릭 → dSheet · `history.state {hnSheet}` · `page.go_back()` → 시트 닫힘·배경 풀림·`SHEET_OPEN=false`·배차 탭 유지 · 상세→수정(eSheet) 중첩에서 뒤로 가기 1회=eSheet만·2회=dSheet도 · 닫기 버튼 → `history.state null`·`history.length` 누적 0(열기·닫기 4회) · 달력 탭 calSheet 뒤로 닫힘·달력 유지 · 시트 없는 달력 popstate 무영향 · 예약 추가 rSheet 뒤로 닫힘·예약 유지 · pageerror 0.
- 스크린샷(`/workspace/downloads/`): `v100-sheet-open-390.png`(상세 열림) · `v100-sheet-back-closed-390.png`(뒤로 가기 뒤 배차 화면) · `v100-sheet-nested-390.png`(상세→수정 중첩).

## v101 (2026-12-18 18:15) — **관리자 5·6·8번 — 자주 가는 구간 자동완성 · 출발 전 알림(6단계·해당 차량 담당 직책만·ON/OFF) · 월간 운행 통계 엑셀(.xlsx 5장) · 큰글씨(lg) 차량 탭 겹침 수정** (커밋 `7767d37` · Apps Script v44→**v45** `BUILD v45-2026-12-18a` · 웹 sw v98→**v99** · 화면 2026-12-18 18:03 · v44 증시 알림 코드 유지)

사용자 직접 지시: "5번 6번 8번 관리자모드로 / 568은 실행" · "6번 관내 15분전 알림 보내" · "장거리는 1시간전이다" · "해당차량만 알림 보내라" · "목포 1시간 광주 1시간30분전 / 하지만 출발지가 해남이면 15분준" · "영암은 50분전 알림" · "면단위 20분 읍내 15분전 알림" · "큰글씨버전 차량번호랑 예약 건수랑 색상동그라미 안겹치게해"

### 1) 5번 — 이용자 자주 가는 구간 자동 완성 (관리자 모드 · `index.html`)
- **데이터**: `favRoutesFor(name, 3)` — `M.recent[이름키]`(서버 `ride_stats` 전체 기록 + `M.days` 를 합친 `buildRideIndex` 결과)에서 취소 아닌 줄의 `splitRoute()` 출발·도착이 다 있는 구간을 `출발|도착` 으로 세어 **상위 3개**(많은 순, 같으면 최근 날짜 순). 이름은 `rideNameKey`(공백·보이지 않는 문자 제거)로 비교해 "김 금 숙"도 같은 사람.
- **UI**: 배차 추가·수정 시트(`eSheet`) 이름 칸 아래 `#e_routes`, 예약 추가·수정 시트(`rSheet`)에 `#r_routes` — `isAdmin()` 일 때만 `renderFavRoutes()` 가 칩을 그린다(직원에게는 빈칸, `efavr`/`rfavr` 동작도 무시).
- 칩 문구 `출발 → 도착 · N회`(`.frchip`, `data-f`·`data-t`). 탭하면(`efavr`) 배차 `e_from`/`e_to` + `EDIT.from/to` 를 채우고, 예약(`rfavr`)은 `r_from`/`r_to` 를 채운 뒤 `RES.kindManual=false` + `resKindPaint()` 로 **구분(관내/장거리)까지 자동 재분류**.
- `e_name`/`r_name` 의 `input`·`focusin`·시트 열기(`fillEditForm`·`openResAdd`·`openResEdit`) 때 갱신.

### 2) 6번 — 출발 전 알림 (서버 `pushTick` → 웹푸시 · 관리자 ON/OFF · `apps-script.gs`·`sw.js`·`index.html`)
- **규칙 `farRemindRule_(route)`** — 앱 `nowWinMin` 의 지역 표(광주권·목포권·영암권·면 단위)와 같은 6단계, **출발지(`from`)에 '해남' 이 있으면 언제나 15분 우선**:
  - 출발지 해남(해남읍·해남평동·해남내사리…) → 15분 「⏰ 15분 뒤 출발」 (`rem15h`)
  - 그 밖의 출발 → 광주·화순·순천·여수 등 **광주권/중장거리 90분** 「⏰ 1시간 30분 뒤 광주권 장거리 출발」 (`rem90`)
  - → 목포·무안·신안·나주·함평 등 **목포권·기타 장거리 60분** 「⏰ 1시간 뒤 목포권/장거리 출발」 (`rem60`)
  - → 영암·은광·강진·완도·진도·장흥 **영암권 50분** 「⏰ 50분 뒤 영암권 출발」 (`rem50`)
  - → 면 단위 관내(화산·현산·문내·산이 등 13개 면) **20분** 「⏰ 20분 뒤 면단위 출발」 (`rem20`)
  - → 읍내 관내 **15분** 「⏰ 15분 뒤 관내 출발」 (`rem15i`)
- **`farRemindTick_()`**: 1분 `pushTick` 안에서 오늘 날짜 탭의 **취소 아닌(`cancel` 제외) 배차**를 읽어 `출발 - 지금` 이 규칙 N분 **±5분 창**에 든 줄을 큐(`pushEmit_`)에 넣는다. 보낸 배차는 `far.remind.sent.v1`(`{d, k}`)로 남겨 **당일·배차당 1회**만(시간·이름·규칙이 바뀌면 새 배차 키). `pushTick` 은 `fr` 도 `pushFlush_` 조건에 넣는다.
- **받는 대상 `farRemindAllows_(sub, veh)`**: `pushVehRules_()` 의 그 차량 규칙에서 `관리자`·`관제용` 을 뺀 **담당 직책만**(`sub.adm` 도 제외) — 3329→**대리**(관리자 아님!) · 5988→**팀장** · 3439→**김주임** · 5330→**위주임**. `pushPullFor_`·`pushPendingFor_` 둘 다 증시(v44 `market`) 분기와 나란히 이 필터를 적용해 다른 차·직책·관리자에게는 가지 않는다.
- **09~18시 밖(아침 이른 출발)에도 보낸다** — `pushPendingFor_` 의 출발 전 알림 분기는 `onlyTest`(조용한 시간)를 무시하고, `sw.js pushHandle` 도 `m.kind==='remind'` 면 `pushTimeOk_` 밖에도 `pushShow`(전용 tag `hn-puls-remind-`). `sw.js pushText` 는 `REM_TITLE` 표로 같은 제목을 만들고 여러 건이면 「… 외 N건」. 서버 `pushMessage_` 도 같은 제목·본문(`3329 10:00 김금숙 · 현산 - 광주보훈병원`).
- **관리자 ON/OFF**: 설정은 스크립트 속성 `far.remind.v1`(**없으면 켜짐**). GET `?action=far_remind`(관리자만) → `{on, at, by, rules, win}` · POST `admin` op `far_remind_set`(`on`, `actor`, 활동기록 '알림 설정' 한 줄). 관리자 화면에 새 타일 **「출발 전 알림」**(시계 아이콘) → 상태 배지 켜짐/꺼짐, `알림 끄기/알림 켜기` 버튼, 6단계 안내.
- ⚠ 현재 라이브 웹푸시 구독은 **관제용 1대뿐**(diag45 확인) — 담당 직책 폰이 웹 알림을 켜야(구독) 이 서버 푸시를 받는다. 네이티브 APK 는 자체 `ReminderRule`(v2.1.0·옛 기준: 읍내 10·목포·영암 50·광주 90·장거리 15분)으로 별도 알림 — 서버 새 기준(6단계)과 다르므로 APK 반영은 후속.

### 3) 8번 — 월간 운행 통계 엑셀 (관리자 모드 · `index.html`)
- `mstatSheets(RP.data)` → 진짜 `.xlsx` 5장: **요약 · 차량별통계(관내/장거리/날짜 수) · 이용자별통계(차량별 열) · 날짜별통계(날짜×차량·관내/장거리 합계) · 상세내역(날짜·요일·차량·시간·이용자·구간·구분)**. 기존 감사 증빙의 `xlsxBytes()`·`downloadBytes()`(외부 라이브러리 없이 ZIP+OOXML) 재사용.
- 관리자 새 타일 **「월간 통계 엑셀」** — `admin_month` 월 이동(`rpm`)·`⤓ 월간 운행 통계 .xlsx 내려받기`(`mstatdl`)·시트 5장 미리보기. 파일 이름 `hn-puls-월간통계-YYYYMM.xlsx`.

### 4) 큰글씨(lg) 차량 탭 겹침 수정 (2026-12-18 지시 · `index.html`)
- 원인: `html[data-fs="lg"]`(루트 19px)에서 `.seg button{flex:1 1 0;min-width:0}` 이 5개 탭을 67.8px 로 줄여 내용(76px)이 버튼 밖으로 넘쳐 다음 차량의 색깔 동그라미와 겹침(390px −5.4px, 360px −11.4px).
- 수정: `html[data-fs="lg"] .seg:not(.admseg)` 에서 gap .1rem·padding .18rem, 버튼 font-size .72rem·gap .1rem·padding 0 .08rem, `.vc` .56rem, `.dot` .28rem — 5개가 한 줄에 들어가고 겹침 0(실측 내용 간격 390px ≥15.3px, 360px 도 통과·가로 스크롤 없음).

### 5) 시험·배포·검증
- **전체 24개 스위트 통과 / 실패 0** — 신규 `tools/test_v45_features.py` **97항목**(규칙 12케이스·창 경계 85/95·취소 제외·중복 0·직책별 수신/비수신·관리자 ON/OFF·직원 forbidden·웹 폼/칩·5장 xlsx ZIP 검증·sw.js·lg CSS), `test_market_alert.py` 는 v45 합병에 맞춰 2개 단언 갱신(97 통과), `test_v39_web.py` 버전 v98→v99.
- **커밋** `7767d37`(v44 `77590a1`·TV 커밋 위로 rebase; `apps-script.gs` pushPullFor_/pushPendingFor_/pushMessage_/pushTick 과 `sw.js` pushText/pushShow 충돌은 v44 증시 분기와 v45 출발 전 알림 분기를 둘 다 남겨 해결). 라이브 GitHub Pages SHA-256 로컬 일치: `index.html 6d055bf8…`, `sw.js f86faa22…`, `build.json c5ea61d3…`(sw `hn-puls-shell-v99`, 빌드 `2026-12-18 18:03`).
- **Apps Script v45(18:15)** — 같은 웹앱 URL·배포 ID(`AKfycbz…KOTK1r`)·버전 45. 편집기 파일 **Code.gs·Calendar.gs·PushCore.gs·PushTrigger.gs** 갱신(v44 위에), Admin.gs·More.gs·PushCrypto.gs 그대로. 임시 `diag45.gs` 실행 확인 후 삭제 — `BUILD v45-2026-12-18a`, 기본 `on:true`, 규칙 샘플 7개 정확, 수신 판정 `{3329_daeri:true, 3329_admin:false, 3329_team:false, 5988_team:true, 3439_joo:true, 5330_wi:true, gwanje:false, center:false}`, 비밀 누출 없음. 라이브 `push_key` 응답 `build=v45-2026-12-18a`. 트리거 3종 유지(`pushTick` 18:16:30 0% · `reserveHidePastRows` · `pushOnChange` 0%).
- **라이브 Playwright 390px(관리자) 20 통과 / 0 실패**(`tmpwork/v45deploy/verify_v45_ui.py`): 타일·출발 전 알림 켜짐→끄기(POST `far_remind_set`)→켜기, 월간 통계 실제 내려받기(ZIP/OOXML 5장 확인), 배차·예약 폼 자주 가는 구간 칩 탭→출발·도착 채움. **lg 탭 겹침 10 통과 / 0 실패**(`tmpwork/v45deploy/check_lg_vtabs.py`, 390·360px `getBoundingClientRect` 겹침 0·넘침 0·가로 스크롤 없음).
- 스크린샷(`/workspace/downloads/`): **`v45-admin-features-568-390.png`**(⑤⑥⑧ 합성), `v45-admin-remind-390.png`, `v45-admin-mstat-390.png`, `v45-favroutes-390.png`, **`v45-lg-vtabs-390.png`**.

## v100 (2026-12-18 18:09) — **증시 하락(-1/-2/-3%) 알림 「대리」 직책 전용 (Apps Script v44)** (커밋 `77590a1` · Apps Script v43→**v44** · sw.js 증시 알림 시간 제한 해제(캐시 이름 v98 유지) · 웹 sw 버전은 이후 v45 커밋에서 v99)

사용자 직접 지시: "코스피 코스닥 snp 나스닥 1프로 2프로 3프로 빠질때 박대리앱에만 알림설정 해줄수있냐?" · "아니 미국장은 아침 8시에"

### 1) 서버 규칙 (`apps-script.gs` PushTrigger·Code)
- **한국장**: 코스피(`^KS11`)·코스닥(`^KQ11`) — 평일 09:00~15:40 KST(공휴일 제외) **5분마다** Yahoo 일봉 1개월을 읽어 전일 종가 대비 **-1%/-2%/-3% 단계마다 그날 1회** 알림. 갭락(-2.5% 시작)이면 최고 단계(-2%) 알림 1번만(–1% 건너뜀), 뒤 -3% 닿으면 1번 더. 상태 `mkt.kr.<YYYY-MM-DD>`(slot·ks·kq). 5분 칸은 조회 전에 찍어 실패해도 매분 재조회 0.
- **미국장**: S&P500(`^GSPC`)·나스닥(`^IXIC`) — 매일 **08:00~08:10 KST** 1회, 직전 미국 정규장(세션 날짜) 마감 등락률이 -1% 이하인 지수가 있으면 둘을 합쳐 1번(`📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%`). 같은 세션은 `mkt.us.<세션일>` 로 1번만 → 토요일 08:00 이 금요일 미국장을 잡고 일·월요일 08:00 은 중복 0. `mkt.us.done.v1` 으로 08:00~08:10 안 재조회 0. 상승 마감도 `mkt.us.<세션일>` 에 lvl 0 기록.
- **등락률 계산**: `meta.chartPreviousClose` 는 range 시작 직전 종가라 부적합(실측: ^GSPC 7340.53 vs 실제 전일 6974.08) → 일봉 `close[]` 마지막·그 앞 값으로 계산. 오늘 봉이 아직 없으면 meta 날짜를 세션일로.
- **문구(서버 생성)**: 한국장 `📉 코스피 -1.32% 하락` / `전일 종가 대비 · 1% 하락 기준 도달`, 미국장 `📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%` / `12/17(목) 미국장 마감 · 전일 종가 대비`.
- **받는 대상은 정확히 `대리` 한 직책만**(`mktRoleOk_`): 관리자·팀장·김주임·위주임·관제용·센터장·국장 전부 제외 (웹푸시 깨우기 0·push_pull 0·APK 공지 통로 0 시험 확인).
- `pushTick` 끝에 `try { marketTick_({}); } catch (errMkt) {}` — Yahoo 장애(HTTP 500·HTML·예외)에도 배차 알림/틱 무관. Yahoo 4개 지수 실측 파싱 정상(`marketProbe` 편집기 실행 18:08: KOSPI -0.06% 5150.48/5153.66, KOSDAQ +0.47% 746.92/743.46, S&P500 +3.19% 7196.60/6974.08(세션 12/17), NASDAQ +4.14% 24420.18/23448.50). `push_key` 응답에 `build` 추가, 관리자 전용 `?action=market_diag`.

### 2) 실제 수신 경로 — 브리프 가정과 달랐던 점(확인)
- 네이티브 APK v2.1.13(`DispatchMonitorService.kt`)은 **웹푸시/push_pull 을 쓰지 않는다**: 평일 09:00~18:00(공휴일 제외)에만 30초마다 `tabs`→`read`→`notice` 를 GET, 그 밖은 `SleepPolicy` 로 절전(포그라운드도 장외엔 `vret` 만). 알림은 앱이 받은 데이터로 직접 띄우고, notice 는 제목 고정 **`📢 공지사항`** + 본문=notice.text.
- 그래서 ① **웹푸시 경로**(대리 구독이 생기면): `push.queue.v1` 에 `kind:'market'`(name=제목, route=본문) → `pushPendingFor_`/`pushPullFor_`/`pushMessage_` 가 대리만 통과, `sw.js` 는 증시 이벤트를 `pushTimeOk_` 시간 제한 없이(08:00 정시에도) 띄우도록 패치(`pushMarkets_`). ② **APK 경로**: `?action=notice` 응답을 **대리+devk=apk 에만** `marketNoticeFor_` 가 대기열 `mkt.inbox.v1` 의 증시 알림으로 바꿔 줌(첫 조회 기준선·새 실제 공지 우선·기기별 서명 `mkt.apk.v1` 로 중복 알림 0). 한국장 알림은 30초 이내, **미국장 08:00분은 APK 절전으로 정시 불가 → 깨어나는 평일 09:00(주말이면 월요일 09:00)에 표시**.
- 라이브 상태(17:54 diag): `devices.v1` 에 **role `대리` 기기 0대**(SM-G986N 은 현재 관제용 2.1.13), 대리 웹푸시 구독 0건, 긴급 공지 비어 있음. 정시 08:00은 웹푸시(PWA) 구독 또는 APK 개조(v2.1.15+, 이 환경엔 JDK/SDK·워크플로·키스토어 비밀번호 없음)로만 가능.

### 3) 시험·배포·검증
- `tools/test_market_alert.py` **97항목**: 단계별 1회·중복 0·갭락·회복 재하락 0·주말/공휴일/장외 경계·5분 칸·08:00 창·세션 중복 0(토→일→월)·S&P 만 하락·상승 세션 기록·Yahoo 실패 3종·pushTick 예외 격리·역할 필터(6개 역할+웹)·APK 공지 통로(기준선/실제공지/서명)·sw.js 실행.
- 전체 **23개 스위트 1490항목 통과 / 실패 0** (v45 합치기 전 v44 기준; `test_market_alert 97` 포함).
- **Apps Script v44 배포 18:09**(기존 URL·배포 ID `AKfycbz…KOTK1r` 유지, 버전 44). 편집기 파일 Code.gs·Calendar.gs·PushCore.gs·PushTrigger.gs 갱신(Admin·More·PushCrypto 그대로), 임시 diag44.gs 삭제. 트리거 3종 유지(pushTick 18:08:30 0%·pushOnChange 0%·reserveHidePastRows). 라이브 `?action=push_key` → `"build":"v44-2026-12-18a"`.
- 미리보기(`/workspace/downloads/`): **`v44-market-alert-preview.png`**(웹알림 title/body — 서버 생성 문자열 그대로: 📉 코스피 -1.32% 하락 / 📉 간밤 미국장 하락 · S&P500 -1.45% / 나스닥 -2.18%), `v44-market-alert-preview-apk.png`(현재 APK v2.1.13 실제: 제목 📢 공지사항 + 같은 문장).

## v99 (2026-12-18 17:46) — **상단 날씨 「해남」 제거·이모지+기온 확대(v97) · 달력 큰글씨(lg) 7글자(v98) · 색깔 동그라미–라벨 간격 확대** (커밋 `a97f45a`·`54bf5ae` · 웹 sw v96→**v98** · 화면 2026-12-18 17:46 · Apps Script·TV 변경 없음)

사용자 직접 지시: ① "화면속 날씨 해남 빼고 이모티콘하고 온도만 크게 잘보이게 해줘" ② "달력에 큰글씨도 달력숫자밑에 7글자로 보이게해줘 / 가능?" ③ "달력 색깔 동구라미 밑에 조금더 간격 넓혀"

### 1) 상단 상태바 날씨 배지 (v97, `a97f45a`)
- `index.html` `wxRender()`: `<i>해남</i><span>…</span>` → `<span class="wxe">이모지</span><span class="wxt">기온</span>` — 화면에는 이모지·기온만, 지명은 `title`/`aria-label`("해남 날씨 🌤️ 6°")에만. 값이 없으면 `aria-label` 도 지우고 숨긴다.
- CSS `.wx`: .74rem → **1.1rem(800)**, 패딩 .2rem .62rem, 모서리 .66rem; `.wxe` **1.3rem**, `.wxt` **1.1rem(800)**. 390px 기준 이모지 11.8→**20.8px**, 기온 11.8→**17.6px** (lg 모드 이모지 24.7px·기온 20.9px). 모든 탭·360/340px·lg·다크에서 접속줄/관리자 칩과 겹침 0.
- `test_calendar_cell.py` 에 헤더 날씨 시험 8항목 추가(148→156).

### 2) 달력 큰글씨(lg) 7글자 (v98, `54bf5ae`)
- `CAL_LAB_CHARS` `lg: 5` → **7** (작게 8 · 중간 7 · 크게 7), 공휴일·장거리 예약 라벨에도 동일.
- lg 라벨 글씨 `.42rem` → **`.31rem`**(5.89px — md .39rem=6.24px 수준, 7자가 칸 폭에 들어가는 크기), ≤340px 는 `.29rem`(5.51px). 7글자 예: `체육회송년의밤`, `광주전대병원환`.
- `test_calendar_cell.py` lg 기대값 5자→7자, 폭 계산을 360px 칸 실측(42·41·39px)으로 갱신(161항목).

### 3) 색깔 동그라미(.marks) 아래 라벨 간격 확대
- `.gd .labs` `margin-top:.01rem` → **`.14rem`** (360px md 실측 동그라미–라벨 간격 0.3→**2.2px**, lg 2.7px, sm 2.0px).
- 3.3rem 행 높이를 지키려고 `.gd` `gap:.01rem`→0·`padding:.03rem .12rem .01rem`, `.gd .n` 1.26→**1.2rem**, `.labs` `line-height:1.04`→1·`gap:.01rem` — 4줄 칸(3건+외 N건) 아래 여유 md 2.0px·sm 1.2px·lg 8.4px, 잘림 0.

### 4) 시험·배포·검증
- 전체 **21개 스위트 1342항목 통과 / 실패 0** (`test_calendar_cell.py` 161, `test_v39_web.py` 77 등).
- 커밋 `a97f45a`(v97) → `54bf5ae`(v98). GitHub Pages SHA-256 로컬 일치: `index.html 526af57c…`, `sw.js 7a1eed97…`, `build.json 25a83ba9…`. 라이브 `HN_SW hn-puls-shell-v98` · `HN_BUILD 2026-12-18 17:46`.
- 라이브 Playwright 검증 **71 통과 / 0 실패** (`tmpwork/v97check/verify_v97_ui.py`, 390×844·360×800·340×760·lg·sm·md·다크): 날씨 배지(전 탭), lg 7글자 390/360/340 넘침 0, 동그라미–라벨 간격 ≥2px, 4줄 칸이 칸 안에 들어감, 상세 카드·버튼 탭바 위, 콘솔 오류 0.
- 스크린샷(`/workspace/downloads/`): `v97-top-weather-390.png`, `v97-cal-lg-7chars-390.png`, `v97-cal-gap-390.png` (+ `v97-cal-lg-7chars-360.png`·`v97-cal-lg-7chars-340.png`, `v97-top-weather-360.png`·`v97-top-weather-lg-390.png`·`v97-top-weather-cal-390.png`·`v97-top-weather-res-390.png`·`v97-top-weather-dark-390.png`).

## v98 (2026-12-18 17:31) — **달력 화면 개편 — 칸 균일·축소(3.3rem) · 상단 제목/설정 줄 제거 · 상세 카드 한 줄 요약·날씨+기온·슬림 버튼** (커밋 `7b7d1b4`·`5d9d4b7`·`01c81bb` · 웹 sw v93→**v96** · 화면 2026-12-18 17:31 · Apps Script·TV 변경 없음)

사용자 직접 지시 연속: ① "달력 칸을 조금만 줄이고 달력 밑에 자세한 사항좀 보이게 만들오" ② "달력모드에 달력이라는 글자도 지워" ③ "달력모드에는 설정 버튼도 없애라" ④ "달력 밑에 세부사항 일정연차 장거리 예약 제목은 한줄로 해서 칸을 줄여보자" ⑤ "세부사항에 날씨이모티콘 크게 표시해줘 / 위치는 세부사항 칸 오른쪽위에" ⑥ "일정연차1 장거리 예약 1 많이뛰우고 날씨표시해라 / 날씨랑 글자 겹침" ⑦ "달력 위아래 간격 조금만 더 줄여줘" ⑧ "전부다 달력 모두 같은 간격" ⑨ "추가고치기 버튼도 살짝 줄여줘" ⑩ "상세페이지에 큰 날씨 이모티콘 옆에 온도도 표시가능?"

### 1) 달력 탭 상단 제목·설정 줄 제거 — `index.html`
- 첫 헤더 줄에 `id="hRow1"` 을 주고 `renderHeader()` 에서 `show(row1, S.tab !== 'cal')` — 달력 탭에서는 **제목(`달력`)·설정 버튼(`bSet`) 줄을 통째로 숨긴다**(다른 탭은 그대로 복원). 달력 탭 분기에서 `#hDate.textContent = ''` 로 제목 글자도 비운다. 이제 달력은 바로 `< 2027년 1월 >` 월 선택 줄부터 시작.
- 효과: 390×844 기준 헤더 50px 절약 → 상세 카드가 한 화면에 더 잘 들어옴.

### 2) 달력 칸 — 모든 달·모든 주 균일하고 컴팩트하게
- `.grid7{grid-template-rows:auto;grid-auto-rows:3.3rem;gap:.05rem;padding:.08rem 0 .12rem}` — 요일 머리 줄(`.gh`)만 auto, **날짜 주(row)는 5주·6주·어떤 달이든 전부 3.3rem(52.8px) 고정**. 내용 줄 수로 특정 주가 벌어지지 않는다.
- `.gd{min-height:0;gap:.01rem;padding:.04rem .12rem .02rem}` · `.gd .n{min-width:1.26rem;height:1.26rem}` · `.gd .marks{height:.22rem}` · `.gd .labs{gap:.015rem;margin-top:.01rem;line-height:1.04}` — 3줄 칸은 물론 4줄 칸(3건 + `외 N건`)도 52.8px 안에 잘림 없이 들어간다(4줄 내용 ≈ 51.8px). 라벨 글자 크기(작게 8자·중간 7자·크게 5자 규칙, ≤340px 보정)는 그대로.
- `.calhd`·`.calcard`·`.gh` 상하 여백도 축소. **좁은 폰(≤360px)** 은 `.gd .wxi{width:.52rem;height:.52rem;font-size:.46rem;right:.01rem;top:.1rem}` — 기본 `.gd .wxi` 규칙 **뒤에** 두어(같은 특이도에서 순서로 이김) 날짜 배지와 날씨 아이콘 겹침 0.
- 결과(390×844, 중간 글씨 · 탭바 위 781): 칸 높이 69.6→56.8→**52.8px**. 2026-12(5주) 상세 카드 끝 799→**523**(버튼 끝 512), 2027-01(6주) 상세 카드 끝 891→**587**(버튼 끝 577), `scrollHeight` 890/982→**844**(스크롤 없음). 글씨 크게(lg) 390×844 에서도 6주 달력 상세 카드 끝 696·버튼 끝 684 로 탭바(781) 위에 들어온다.

### 3) 하단 상세 카드(`.daybox`) — 한 줄 요약 · 날씨+기온 · 슬림 버튼
- **소제목 줄 제거**: `일정 · 연차 N` / `장거리 예약 N` 별도 `.sect` 줄을 없애고 날짜 옆 같은 줄 왼쪽 영역에 `일정 · 연차 1 · 장거리 예약 2` 요약으로 합쳤다.
- **좌우 2칸 flex**: `.dt` = 왼쪽 `.dtlw`(날짜·요약, `flex:1 1 auto;min-width:0;flex-wrap:wrap`, 왼쪽 정렬) + 오른쪽 `.dwx`(`flex:0 0 auto;margin-left:auto;white-space:nowrap`). 두 칸이 분리돼 글이 날씨 쪽으로 절대 들어가지 않는다(360px에서는 요약이 날짜 아래 줄로 자연스럽게 줄바꿈).
- **큰 날씨 이모티콘 + 기온**: 오른쪽 `.dwx` 에 `.dwxi`(1.9rem, 그림자) + `.dwt`(`3°/8°`, .76rem bold, tabular-nums). 예보가 없으면 블록 자체를 그리지 않는다.
- **기온 데이터**: `WXF_URL` 에 `daily=weather_code,temperature_2m_min,temperature_2m_max` 추가, `LS_WXF` `ds.wxf.v2`→`ds.wxf.v3`, `WXF.temps={iso:{lo,hi}}` 저장, `wxfTemp(iso)` 가 반올림해 `최저°/최고°`(한쪽만 있으면 그쪽만)를 만든다.
- 목록 `ul.notes`: `list-style:none;padding-left:0;margin:.32rem 0 0;line-height:1.4`; 장거리 묶음 `.notes-rv` margin-top .14rem; `li` 는 `flex-wrap:wrap`.
- **추가/고치기 버튼**: `.daybox .btn{margin-top:.42rem;height:2.38rem;border-radius:.82rem;font-size:.9rem}` — 기본 `.btn` 2.9rem 보다 슬림(다른 화면 버튼은 그대로).
- `.daybox` 여백: `margin:.4rem 0 0;padding:.58rem .95rem .62rem`.

### 4) 버전
- `sw.js` CACHE `hn-puls-shell-v93`→**v96**(v94 17:14 `7b7d1b4`, v95 17:21 `5d9d4b7`, v96 17:31 `01c81bb` — 지시가 이어져 중간 배포 뒤 최종 v96), `build.json` `2026-12-18 17:05`→**`2026-12-18 17:31`**, `index.html` `HN_SW`·`HN_BUILD` 동일. Apps Script·TV 변경 없음.

### 5) 시험 — 전체 **21개 스위트 1324항목 통과 / 실패 0**
- `test_calendar_cell.py` 114→**148 (+34)**: 달력 헤더 숨김(id=hRow1·`show(row1, S.tab !== 'cal')`·제목 ''), `grid-auto-rows:3.3rem` 균일 행, `.gd min-height:0`, 배지 1.26rem, daybox 한 줄 요약(`.sect` 없음 · `.dsum` · `.dtlw`/`.dwx`), `wxfTemp` 반올림/한쪽만/없음, URL 기온 요청·캐시 v3·파싱, 슬림 버튼 2.38rem, ≤360px `.wxi` 규칙 순서.
- `test_v39_web.py` 77 · 나머지(새 `test_notif_gate.py` 83 포함) 전부 0 실패.

### 6) 배포·라이브 검증 (`tmpwork/v94check/verify_v94_ui.py`, Playwright)
- GitHub Pages SHA-256 로컬 일치: `index.html f5a5b858…`, `sw.js 663ae0ad…`, `build.json 2b5f3bb2…`. 라이브 `HN_SW hn-puls-shell-v96` · `HN_BUILD 2026-12-18 17:31`.
- **라이브 검증 64 통과 / 0 실패** (390×844 · 360×800 · 340×760 · 글씨 크게 lg): 달력 탭에서 `#hRow1`·설정 버튼 숨김(다른 탭 복원), 12월(5주)·1월(6주) 모든 주 52.8px 균일, 3줄·4줄 칸 잘림/겹침 0, 상세 카드 소제목 없음·한 줄 요약, 12/23 날씨 `🌧️ 3°/8°`(검증용 Open-Meteo 목 응답; 실제 라이브는 실제 예보값) 오른쪽 위 표시·왼쪽 글과 간격 확보(겹침 0), 1/11 예보 없음 → 날씨 블록 없음, 탭바 위 버튼까지 들어옴·페이지 스크롤 없음, 콘솔 오류 0.
- 기존 동작 확인: 월을 넘겨도 선택 날짜(12/23)는 그대로 남아 아래 상세 카드가 12월 23일을 보여 준다(사용자 사진과 같은 기존 동작 — 변경하지 않음).
- 스크린샷(`/workspace/downloads/`): `v94-cal-2026-12-390.png`(12/23 · 🌧️ 3°/8°), `v94-cal-2027-01-390.png`(1/11 · 6주 전체와 슬림 버튼), 추가 `v94-cal-2026-12-360.png`, `v94-cal-2027-01-lg-390.png`.

## v97 (2026-12-18 17:20) — **Android 앱 알림 허용 관문 — 「허용 안 함」이면 앱 종료 · 다시 열면 「알림 허용하겠습니다」 · 관리자(관리자용 APK·직책 관리자) 예외** (앱 소스 `v2.1.14` · versionCode 18 그대로 · 웹·서버·TV 변경 없음 · APK 빌드는 지니 쪽)

사용자 직접 지시: "앱설치후 알림허용 표시되는데 허용안함 누르면 앱꺼지게하고 다시 앱실행시 알림허용하겠습니다 표시 나오게해" + "알림허용 안하면 앱사용 못하게해 / 관리자 빼고".

### 1) 순수 판단 규칙 — `android/.../NotifGateRule.kt` 신규
- `isAdminExempt(adminEdition, role)` — **관리자용 APK 이거나 저장된 직책이 `관리자`** 이면 관리자 예외(같은 폰에서 직책이 바뀌어도 매번 다시 판단).
- `mustGate(adminEdition, role, notifGranted)` — 관리자가 아니고 알림이 허용되지 않았으면 참(안내 화면·앱 종료).
- `canAskSystem(sdkInt, deniedBefore, canShowRationale)` — Android 13(API 33)+ 에서 첫 요청이거나, 거부 이력이 있어도 OS 가 다시 물을 수 있으면 시스템 창. Android 12 이하이거나 영구 거부(`deniedBefore && !canShowRationale`)면 설정 화면.
- `nextStep(...)` → `ASK_SYSTEM`(POST_NOTIFICATIONS 시스템 창) 또는 `OPEN_SETTINGS`(앱 알림 설정 화면 — OS 권한은 있는데 알림·채널이 꺼진 경우 포함).
- `resultAction(adminEdition, role, granted)` → 비관리자가 거부하면 `EXIT_APP`, 허용했거나 관리자면 `USE_APP`.

### 2) `MainActivity.kt` — 안내 화면·앱 종료·설정 이동
- `activity_main.xml` 루트를 `FrameLayout` 으로 바꾸고 `notifGate` 안내 화면을 WebView(`swipe`/`web`) 위에 겹쳤다 — 문구 「배차 알림을 받으려면 알림 허용이 필요합니다」 · 버튼 **「알림 허용하겠습니다」**(`gate_allow`) · **「허용 안 함 (앱 종료)」**(`gate_deny`). 기본 숨김, 색은 `values`/`values-night` 양쪽.
- `refreshNotifGate()` — `NotifGateRule.mustGate(BuildConfig.ADMIN_EDITION, role, Prefs.notifGranted(this))` 로 `notifGate` 표시/숨김. **onCreate**(앱 실행)·**onResume**(폰 설정에서 돌아왔을 때)·**NativeBridge.syncAuth**(로그인·로그아웃·직책 변경)에서 부른다.
- 첫 실행: onCreate 에서 안내 화면을 먼저 띄우고 기존처럼 700ms 뒤 `requestNotifPermission()` 로 시스템 권한 창을 한 번 띄운다. **거부(허용 안 함) → `finishAffinity()` 로 앱 종료**(`KEY_PERM_DENIED=true` 기록, 짧은 토스트).
- 다시 실행하면 알림이 아직 미허용이므로 안내 화면이 뜨고 「알림 허용하겠습니다」를 누르면 `NotifGateRule.nextStep` 으로: 시스템 창을 띄울 수 있으면 `requestPermissions(POST_NOTIFICATIONS)`, OS 가 창을 막았으면(영구 거부) `Settings.ACTION_APP_NOTIFICATION_SETTINGS`(`EXTRA_APP_PACKAGE`)로 이동 → 설정에서 돌아온 onResume 에서 허용됐으면 통과, 아니면 안내 화면 유지.
- Android 12 이하(API < 33): `Prefs.notifStatus` 가 `NotificationManagerCompat.from(ctx).areNotificationsEnabled()` 로 알림 꺼짐을 보고 안내 화면 → 「알림 허용하겠습니다」 → 앱 알림 설정 화면. 채널(`CH_DISPATCH`) importance NONE 도 denied.
- 안내 화면에서 뒤로 가기 → `finishAffinity()`(WebView 뒤로 가기보다 먼저). `permInFlight` 로 권한 창 중복 요청 방지.
- **관리자 예외**: `build.gradle.kts` 갈래에 `buildConfigField("boolean", "ADMIN_EDITION", ...)` — `standard=false`, `admin=true`. 관리자용 APK(`ADMIN_EDITION=true`)이거나 Prefs 직책이 `관리자` 면 안내 화면을 띄우지 않고, 권한을 거부해도 종료하지 않는다(기존처럼 첫 실행에 한 번 묻기만 함). 직책이 `관리자`→직원으로 바뀌거나 로그아웃하면 syncAuth 직후 관문이 다시 걸리고, 직원 로그인 뒤 알림이 꺼져 있으면 onResume 마다 막는다.
- 웹 쪽 `#permask` 팝업은 네이티브 앱에서 이미 열리지 않는다(`permAskable()` 의 `isNativeApp()` 가드) — 손대지 않았다.

### 3) 시험
- Kotlin 단위 시험 `NotifGateRuleTest.kt` 신규 6개 — 관리자용 APK 예외 · 직책 `관리자` 예외(공백 포함) · 직원 직책/직책 없음 관문 · 시스템 창 가능 조건(API 33+ 첫 요청/재요청/영구 거부, API 32 이하) · nextStep · 거부 → EXIT_APP(관리자 예외). JDK17 + kotlinc 2.0.21 실제 컴파일·실행 **50/50 통과**(기존 44 + 신규 6).
- `MainActivity.kt`·`NativeBridge.kt`·`Prefs.kt`·`NotifGateRule.kt` 도 kotlinc + 안드로이드 스텁으로 컴파일 확인(오류 0).
- `tools/test_notif_gate.py` 신규 **83항목** — 규칙·단위시험·MainActivity 연결(finishAffinity·onResume·onCreate 순서)·관리자 갈래 buildConfigField·레이아웃/문구/색(밤·낮)·NativeBridge syncAuth·NotificationManagerCompat·웹 팝업 비겹침.
- 전체 Python 시험 21개 스위트 **1295항목 통과 / 실패 0** (`test_notifier_icon.py` 336→341 — 새 Kotlin 2파일 tree-sitter 문법·R id 3개 포함).
- **남은 것**: APK(v2.1.14 / versionCode 18) 빌드는 지니 쪽(`gradle publishApks`). 실기기 확인은 빌드 뒤(설치 → 권한 창 「허용 안 함」 → 종료 → 재실행 「알림 허용하겠습니다」 → 허용/설정 이동, 관리자용 APK 는 막히지 않음).

## v96 (2026-12-18 17:06) — **관리자 모드에서 「배차 알림 켜기」 단추 숨김** (커밋 `2723acf` · 웹 sw v92→v93 · 화면 2026-12-18 17:05 · Apps Script·TV 변경 없음)

사용자 직접 지시: "관리자 모드애 알림켜기 버툰 없애라".

### 1) 수정 — `index.html`
- 첫 화면 파란 단추 `#noti_bar`(`🔔 배차 알림 켜기`, `data-act="notihome"`)를 `관리자` 직책(`isAdmin()`)에서는 그리지 않는다.
  - `notiHomeShow(on)` — `isAdmin()` 이면 `on=false` 로 강제(어느 경로에서 불러도 관리자에게는 hidden).
  - `notiHomeSync()` — 숨김·버튼 문구 초기화 뒤 `if (isAdmin()) return;` 으로 바로 끝내 권한·구독 조회로 가지 않는다. 앱(APK·WebView)의 네이티브 경로(권한 default → 단추 표시)에도 같은 가드가 먼저 걸려 관리자 앱에서도 안 보인다.
- 직원 직책(`대리`·`김주임`·`위주임`·`팀장` 등)은 기존 그대로 — 알림 미구독·권한 미허용이면 표시, 구독 중·허용됨이면 숨김.
- 관리자 탭 「폰별 알림 현황」의 `관리자 · 알림 꺼짐` 등 상태 표시(`devicesAdmHtml`·`devRoleNoti_`)는 그대로 유지.
- 저장소에 `#pushbtn` 같은 다른 알림 켜기 버튼은 없음을 확인 — `배차 알림 켜기` 단추는 상단 `#noti_bar` 한 곳뿐이다. 설정(⚙️)의 「배차 알림」 줄(`#set_noti`, 「켜기」 칩)과 첫 실행 허용 팝업(`#permask`)은 손대지 않았다(이번 지시는 첫 화면 단추 제거).

### 2) 버전
- `sw.js` CACHE `hn-puls-shell-v92` → **`hn-puls-shell-v93`**, `build.json` `2026-12-18 16:45` → **`2026-12-18 17:05`**, `index.html` `HN_SW`·`HN_BUILD` 동일. Apps Script·TV 변경 없음.

### 3) 시험 — 전체 20개 스위트 **1207항목 통과 / 실패 0** (웹·서버 19개 871 + `test_notifier_icon.py` 336)
- `test_v39_web.py` 61 → **77 (+16)**: 정적(단추 마크업 유지, `notiHomeShow`·`notiHomeSync` 의 `isAdmin()` 가드), 관리자(앱 native default·granted, `notiHomeShow(true)` 직접 호출, 웹 미구독) 모두 `hidden`, 직원 `대리`·`김주임`·`위주임`·`팀장` 표시, 직원 granted·구독 중 숨김, 관리자 탭 `관리자 · 알림 꺼짐` 표시 유지. v93 반영.
- 나머지 19개 스위트 전부 0 실패.

### 4) 배포·라이브 검증
- `main` 커밋 `2723acf` 푸시(기존 GitHub 연결 사용 — vault에 별도 PAT 없음).
- **GitHub Pages**: `index.html`·`sw.js`·`build.json` 라이브 SHA-256 = 로컬 일치(푸시 후 약 1분). 라이브 `HN_SW hn-puls-shell-v93` · `HN_BUILD 2026-12-18 17:05` · `hn-puls-shell-v93`.
- **Playwright 라이브 검증 13 OK / 0 FAIL**(`tmpwork/v93check/verify_v93_ui.py`, 390px):
  - 관리자 — `#noti_bar` hidden, 화면에 `배차 알림 켜기` 없음; 앱 조건 시뮬레이션(권한 default)에서도 숨김; `notiHomeShow(true)` 를 불러도 숨김.
  - 관리자 탭 폰별 현황 — 직책 행 `관리자`에 `알림 꺼짐` 유지, `앱 관리자` 기기 카드 온라인+`알림 꺼짐` 배지 유지.
  - 직원 `대리`·`김주임`·`위주임`·`팀장` — `배차 알림 켜기` 단추 그대로 표시; `대리`는 앱 알림 허용 상태면 숨김(기존과 동일).
  - 콘솔 오류 0.
- **스크린샷(`/workspace/downloads/`)**: `v93-admin-no-pushbtn-390.png`(관리자 — 상단 단추 없음), `v93-employee-pushbtn-390.png`(대리 — 단추 그대로 보임, 대조용).

## v95 (2026-12-18 16:55) — **관제용 초기비번 오표시 수정(전 계정 해시 1회 재검증·초기비번 8669+숫자4자리로 일치) · 복귀중(vret) 2시간(120분) 자동 해제** (커밋 `3ebcf10` · Apps Script **v43** `BUILD v43-2026-12-18a` · 웹 sw v91→v92 · 화면 2026-12-18 16:45 · TV `tv261214-20261218T164500-bd36ee16b6`)

지니(@chrischan 님 개인비서) 요청: ① `관제용`이 개인 비번으로 바꿨는데도 관리자 화면에 `초기비번(8669)`로 표시 ② `복귀중`(`vret`) 2시간 경과 자동 해제(자정 해제와 먼저 오는 쪽).

### 1) 원인 — 관제용 `default` 오표시 (비번 원문·해시 비노출)
- 16:40·16:51 편집기 진단(`diag43` → `build v43-2026-12-18a`, 해시 누출 없음): `accounts.v1` 전 계정 `pwState` 와 실제 해시(`86690000~86699999` 대조)는 **100% 일치**했다(관리자·대리·김주임·관제용 `changed` / 센터장·국장·팀장·위주임 `default`).
- 경위: **16:14:32** 관리자 화면에서 관제용 비번을 바꿨는데, 앱의 `pwIsDefault_` 가 **'8669 로 시작하면 초기 비번'** 으로만 판정해 새 개인 비번이 8669 로 시작하자 `pwdef=1` 을 보냈고 서버가 `default` 로 저장했다. **16:38:17** 관제용이 앱으로 로그인(접속기록)하며 또 `default`·`pwDefaultSeenAt`, **16:38:30** 본인 비번을 8669 로 시작하지 않는 비번으로 바꿔(`self_password`, v41 두 칸 창) `changed` 가 됐다. v42 `pwBackfill_` 은 unknown 만 판정해 잘못된 `default` 를 다시 보지 않았다.
- **근본 수정**: ① 웹 `pwIsDefault_` 를 `/^8669\d{4}$/`(초기 비번 86690000~86699999)로 좁혀 서버 해시 대조·자동 대조와 같은 기준으로 맞췄다(개인 비번이 우연히 8669 로 시작해도 초기 비번 아님). ② 서버 `pwBackfill_` 에 **1회 전수 재검증** — 세대 표시 `pw.verify.v1`(값 `v43-2026-12-18`)이 없으면 default/changed 계정까지 전부 해시와 다시 대조해 불일치를 바로잡고(잘못된 default → changed) 표시를 남긴다. 그 뒤로는 unknown 계정만 본다(매번 10,000회 연산 없음 — 16:51 실측: 재검증 후 호출 37~38ms, 변경 0건).

### 2) `복귀중`(vret) 2시간(120분) 자동 해제 — 서버·웹·TV 공통
- **서버 `apps-script.gs`**: `VRET_TTL_MS = 120*60*1000`, `vretAlive_(e, today, now)`(오늘 KST 것이고 `at` 으로부터 2시간 미만이면 살아 있음; `at` 은 13자리 epoch ms 만 시각으로 봄). `vretPrune_`·`vehReturnToday_`·`vehReturnApply`(저장 시 정리)·`pushTick` 안전망이 자정 경과와 2시간 경과 중 먼저 오는 쪽에서 해제·저장소 삭제. 살아있는 기준: `now - at < 2h`(정확히 2시간이면 해제).
- **웹 `index.html`**: `VRET_TTL_MS`·`vretExpired_` — `vretMap`·`vretOf` 가 2시간 지난 복귀중을 무시, `vretDayTick`(5초 presenceTick·pollTick)이 같은 날이라도 2시간 지난 항목을 RET.map 에서 지우고 칩·배너를 다시 그림.
- **TV `tv.html`·`tv/index.html`**(바이트 동일): `tvVretExpired`·`tvVretExpire` — `vretOf` 가 2시간 지난 값을 null 로 보고, 1초 `drawClock` 틱이 같은 날에도 2시간 지난 T.vret 을 지우고 다시 그림.

### 3) 시험 (전체 20개 스위트 **1191항목 통과 / 실패 0**)
- `test_pw_backfill.py` 23 (+4): 전수 재검증이 unknown 3 + 잘못 default(관제용) 1을 바로잡아 4건 변경, 맞게 바뀐 대리·팀장은 유지, 세대 표시 뒤 재호출 0건, 새 unknown 1건만 판정.
- `test_pw_default.py` 113 (+5): `pwIsDefault_('8669')`·`'8669abc'`·`'8669000'`·`'866900000'` false, `86690005`·`86699999` 등 true.
- `test_vret_midnight.py` 60 (+21): 서버 — 2시간 직전 유지·정확히 2시간/3시간 해제·vret 조회/presence/tabs/veh_return 저장 시 정리, 앱 — vretMap·vretOf·vretDayTick 같은 날 2시간 해제·applyVRet, TV — vretOf·drawClock 같은 날 2시간 해제.
- `test_v39_web.py` 61: 웹 v92·`hn-puls-shell-v92` 반영.

### 4) 배포·라이브 검증
- **Apps Script v43(16:52)** — 같은 웹앱 URL·배포 ID(`AKfycbz…KOTK1r`) 그대로, 버전 43 배포. 편집기 파일 Code.gs·Calendar.gs·Admin.gs 갱신(More.gs·Push*.gs 변경 없음), 임시 진단 파일(`diag43.gs`) 삭제. 트리거 3종 유지(`pushTick` 16:52:30 0% · `pushOnChange` 0% · `reserveHidePastRows`).
- **라이브 `admin_devices` 응답**(v43 코드, 편집기에서 `doGet` 경유 호출): accounts 8개 — 관리자 `changed`·센터장 `default`·국장 `default`·팀장 `default`·대리 `changed`·김주임 `changed`·위주임 `default`·**관제용 `changed`(16:38:30 변경)**; devices 5대(SM-G986N 관제용 2.1.13 noti 1 · 앱 관리자 2.1.13 noti 0 · 앱 김주임 2.1.10 noti 없음 · 앱 관리자 2.1.11 noti 없음 · 웹푸시 관제용 noti 1); 응답에 해시·토큰 없음. `vret` 저장소 비어 있음(활성 복귀중 0대), `VRET_TTL_MS 7200000`.
- **GitHub Pages**(`3ebcf10`): `index.html`·`sw.js`·`build.json`·`tv.html`·`tv/index.html`·`tv-ver.json` 라이브 SHA-256 = 로컬. `HN_BUILD 2026-12-18 16:45`·`hn-puls-shell-v92`·TV_VER 일치.
- **Playwright 라이브 검증 26 OK / 0 FAIL**(`tmpwork/v43deploy/verify_v43_ui.py`): 관리자 390px — 직책 8행·`미확인` 0, **관제용 `비번 바뀜 완료`(16:38 변경)+`구독중`, `초기비번` 아님**, 관리자 16:05 변경·알림 꺼짐, 대리 16:04 변경, 김주임 개인 비번 변경됨+구독중, 센터장·국장·팀장·위주임 초기비번(8669)+기록 없음, SM-G986N 관제용 카드 온라인+구독중; TV 1920×1080 자동 로그인·로그아웃 버튼 회귀 정상.
- **스크린샷(`/workspace/downloads/`)**: `v43-admin-devices-gwanzeyong-390.png`(관제용 행), `v43-admin-devices-full-390.png`, `v43-admin-pwsum-390.png`, `v43-admin-pwsum-top-390.png`, `v43-tv-*.png`.

## v94 (2026-12-18 16:35) — **전체 직책 비번 상태 서버 대조(unknown 즉시 판정) · 구버전 APK 구독 표시 보완 · TV 관제용 자동 로그인(12/18 하루) + 로그아웃 버튼** (커밋 `9b9db97` · Apps Script **v42** `BUILD v42-2026-12-18a` · 웹 sw v90→v91 · 화면 2026-12-18 16:21 · TV `tv261214-20261218T162126-1d9951b330`)

지니(@chrischan 님 개인비서) 긴급 요청(김주임 등이 `미확인`·`기록 없음`으로 뜸) + 추가 지시(TV 관제용 자동 로그인 · 12/18 하루 제한 · 기존 세션 유지 · 로그아웃 버튼).

### 1) 원인 — 서버 로그·저장소 대조 (16:16 편집기 실행, 비번 원문·해시 비노출)
- `accounts.v1` 8개: 관리자·대리 `changed`, 관제용 `default`(16:14:32 계정 변경), **센터장·국장·팀장·김주임·위주임은 `pwState` 빈 값(unknown)** 이었다. 서버 대조 결과 **김주임의 비번 해시는 86690000~86699999 밖(개인 비번으로 바뀜)** → `changed(비번 바뀜 완료)`가 맞았고, 센터장·국장·팀장·위주임은 8669 범위 안(`default`)이었다.
- `devices.v1` 5대: 대리(apk SM-G986N 2.1.13, noti 1) · 관리자(apk 2.1.13, noti 0) · **김주임(apk `앱 김주임` 2.1.10, 15:51 접속, `noti` 없음)** · 관리자 구기기(apk 2.1.11, `noti` 없음) · 관제용(웹푸시 구독, noti 1). **김주임 기기는 devices.v1에 정상 존재**했고(직전 보고의 '김주임 없음'은 정리 오류·오기), 구버전 APK가 `noti`를 안 보내 `devRoleNoti_`가 `none(기록 없음)`으로 처리한 것이 원인이었다.
- `push.subs.v1` 1건(관제용, 웹푸시).

### 2) 서버 `apps-script.gs` (v42)
- **`pwBackfill_()` / `pwDefaultHashes_()`** — `pwState` 가 unknown(빈 값)인 계정만 저장된 비밀번호 해시를 86690000~86699999 해시와 대조해 `default`(초기비번)/`changed`(개인 비번)로 채워 `accounts.v1` 에 저장. 이미 `changed`/`default` 인 계정은 건드리지 않음(관제용 default 유지). `adminDevices_()` 가 부를 때마다 자동 수행(할 일 없으면 0건·빠름). 16:28 편집기 실행: scanned 5 → 센터장·국장·팀장·위주임 `default`, 김주임 `changed` 저장. 10,000회 대조는 처음 한 번 약 7~10초, 결과엔 상태·시각만(해시·원문 없음).
- **TV 자동 로그인 세션(`tv.sess.v1`) · `?action=tv_login`** — KST 날짜가 `2026-12-18` 일 때만 새 토큰(64자리 hex)을 내주고, `2026-12-19` 부터는 `{ok:false,error:'tv_login_closed'}`. 발급 토큰은 `accountByAuth` 가 가상 계정 `{id:'tv', role:'관제용', ro:true, isAdmin:false, tv:true}` 로 인식 → `TV_ACTIONS`(tabs·read·read_many·notice·vehicles·vnotes·cal_owners·vret)만 허용, `admin_*`·`presence`·`access`·`ride_stats`·`reserve`·`push_rules/sub/unsub/added` 와 **모든 POST(쓰기·admin·self_password)** 는 `forbidden`. 한 번 발급한 토큰은 날짜가 바뀌어도 유효(로그아웃 전까지)하고, `accounts.v1`(관제용 비밀번호·pwState)은 건드리지 않는다.
- `devPing_` 은 TV 가상 계정을 기기로 남기지 않음. `BUILD v42-2026-12-18a`.

### 3) 웹 `index.html` (sw v91 · 화면 2026-12-18 16:21) — 구독 표시 보완
- `devRoleNoti_`: 구버전 APK(v2.1.10·2.1.11)는 `noti` 가 없으므로, 그 직책에 확실한 기록(`noti` 0/1·웹푸시)이 없으면 살아 있는 APK 기기를 `on(구독중)`으로 본다. 확실한 기록이 있으면 그쪽 우선(관리자: 새 기기 `noti:0` → `알림 꺼짐`, 구기기 카드는 구독 배지 없음).
- 김주임 구버전 APK 카드에도 `구독중` 배지. Android `Prefs.devParams` 에 `noti`(알림 허용 1/0) 추가 — 다음 APK 빌드부터 네이티브 하트비트도 보고.

### 4) TV `tv.html`·`tv/index.html` (TV_VER `tv261214-20261218T162126-1d9951b330`, 바이트 동일)
- **자동 로그인**: `boot()` 에 저장된 `tv.auth.v1` 이 없고 오늘(KST)이 2026-12-18 이며 `tv.logout.v1` 이 없으면 `?action=tv_login&_=…` 로 관제용 토큰을 받아 저장(`auto:1`)하고 바로 시작. 12-19 부터는 호출하지 않고 비밀번호 잠금 화면. 저장된 토큰이 있으면 날짜와 무관하게 그대로 연다.
- **「로그아웃」 버튼**: 화면 아래 오른쪽 「접속 직책 · 관제용」 옆(.foot .tvlogout). 누르면 `tv.auth.v1` 삭제 + `tv.logout.v1='1'` 저장 + 폴링 정지 + 잠금 화면 → 그날 다시 자동 로그인하지 않음. 비밀번호로 직접 로그인하면 플래그 삭제.

### 5) 시험·배포·라이브 검증
- **전체 20 스위트 1161 항목 통과**(신규 `test_pw_backfill.py` 19 · `test_tv_autologin.py` 42 포함, 실패 0).
- **Apps Script v42(16:29)** 기존 웹앱 URL·배포 ID 유지 배포, 트리거 3종(pushTick 16:30:30 0% · pushOnChange · reserveHidePastRows) 유지. 라이브 `tv_login` → 토큰 200(관제용·ro·auto), tabs/notice/vehicles/vnotes OK, admin_devices·presence·access·admin_logs·ride_stats·push_rules·reserve `forbidden`, POST self_password/admin/dispatch `forbidden`, 반복 호출 같은 토큰.
- **GitHub Pages**(`9b9db97`): `index.html`·`sw.js`·`build.json`·`tv.html`·`tv/index.html`·`tv-ver.json` HTTP 200·로컬과 SHA-256 동일. `HN_BUILD 2026-12-18 16:21`·`hn-puls-shell-v91`·TV_VER 일치.
- **Playwright 라이브 검증 24 OK/0 FAIL**(`tmpwork/v42deploy/verify_v42_ui.py`): 관리자 390px — 직책 8행 전부 로드·`미확인` 0, 김주임 `비번 바뀜 완료`+`구독중`, 관리자 `16:05 변경`+`알림 꺼짐`, 대리 `16:04 변경`+`구독중`, 센터장·국장·팀장·위주임 `초기비번(8669)`+`기록 없음`, 관제용 `초기비번(8669)`+`구독중`, 김주임 v2.1.10 카드 `구독중`; TV 1920×1080 — 자동 로그인으로 관제용 화면·우측 하단 로그아웃 버튼 → 클릭 시 잠금 화면·재접속 자동로그인 없음.
- **스크린샷(`/workspace/downloads/`)**: `v42-admin-devices-390.png` · `v42-admin-devices-full-390.png` · `v42-admin-pwsum-390.png` · `v42-tv-autologin-logout-1920.png` · `v42-tv-logout-btn.png` · `v42-tv-lock-after-logout-1920.png`.

## v93 (2026-12-18 16:10) — **복귀중(vret) 자정 자동 해제 · 초기 비번(8669) 경고·자동 대조·비번 변경 창 간소화(두 칸) · 관리자 직책별 비번/알림 현황 + APK 구독 배지** (커밋 `6020b79`·`662317e`·`2091fae` · Apps Script **v40→v41** `BUILD v41-2026-12-18a` · 웹 sw v88→v90 · 화면 2026-12-18 16:07 · TV `tv261214-20261218T155700-c33b30b4ce`)

지니(@chrischan 님 개인비서) 요청 + 추가 지시 5건 반영.

### 1) `복귀중` 자정 자동 해제 — Apps Script(v40) · 웹 · TV
- **서버 `apps-script.gs`**: `vretPrune_(today)` 신설(잠금 → `veh.return.v1` 다시 읽어 오늘(KST `todayISO`)이 아닌 차량은 지우고 남으면 다시 쓰기/없으면 삭제) · `vehReturnToday_()` 가 오늘 항목만 반환하며 옛 항목 정리 · `tabs`·`read` 등 `vret` 응답과 `pushTick()`(1분 주기) 에서 호출해 자정 넘으면 즉시 빈 상태·저장소 정리. 기존 웹앱 URL 그대로 유지, 새 버전 **v40** 배포(push_key HTTP 200·트리거 3종 `pushTick`/`pushOnChange`/`reserveHidePastRows` 유지).
- **웹 `index.html`**: `RET.day` 추가, `vretDayTick()` 이 날짜(todayISO)가 바뀌면 `RET`·`VRET_SEEN`·`VRET_MINE`·배너 무장 상태를 비우고 다시 그린다 — `presenceTick`(5초)·`pollTick` 에서 호출.
- **TV `tv.html`·`tv/index.html`**: `T.daySeen` — `drawClock` 이 날짜가 바뀌면 `T.vret` 를 비우고 공지·요약·차량 칸·하단을 다시 그림. `TV_VER=tv261214-20261218T155700-c33b30b4ce`(해시 접미사 일치)·`tv-ver.json` 동일·tv/index.html 바이트 동일.
- **안드로이드**: 수정 불필요 — `DispatchMonitorService.kt` `date != today` 로 어제 vret 무시·`savedDate != today` 기준선 재설정, `ReturnAlertRule.kt` `e.date != today`, android 전체에 `8669`·`pwState` 없음.

### 2) 초기 비밀번호(8669…) 경고·자동 대조·비번 변경 간소화 — 서버(v40→v41) · 웹(v88→v90)
- **서버 `apps-script.gs`**: `PW_DEFAULT_PREFIX='8669'` · `accountsLoad` 가 `pwState/pwChangedAt/pwDefaultSeenAt` 보존(기존 누락 수정) · `pwStateApply_` · `accountsPublic` 에 안전 필드만(해시·토큰 없음) · `login`·`presencePing`·`selfPassword`·`adminAccount`(추가/비번변경) 응답에 `pwState` · `accessPing` 이 초기비번 계정 `pwDefaultSeenAt` 갱신 · `devPing_` 가 `noti`(1/0, 생략 시 유지) 기록 · `adminDevices_` 가 `accounts`(직책·pwState·시각)와 `devices.noti` 반환.
- **v41**: `selfPassword(b)` 에서 현재 비밀번호(`curAuth`) 입력·대조 제거 — 유효한 로그인 토큰(`auth`, 없으면 옛 `curAuth`)만 확인하고 `newAuth`·중복 검사 후 변경. 앱의 「비밀번호 변경」 창에서 현재 비번 칸 제거(새 비밀번호·확인 두 칸만, `self_pw0` 삭제·설명문 변경). 라이브에서도 실제 관리자·대리 계정 변경 기록 확인(16:04/16:08).
- **웹 `index.html`**: `PWS` 상태(1 초기비번·0 변경완료·-1 모름) · 상단 주황 경고 배너 `#pwwarn`(「초기 비밀번호를 변경해 주세요」 + 8669 안내 + 「비밀번호 변경」 바로가기 → 설정 시트 비번 칸 포커스). **파란 확인 단계 없음** — 저장된 해시(SHA-256)가 8669+4자리(10,000개, WebCrypto 배치 대조 약 0.5~1.1초/폴백 pure JS)인지 기기 안에서 자동 대조(`pwAutoCheck_`/`pwScanInitial_`): 초기비번이면 배너 표시·서버 `pwdef=1`, 개인이면 배너 없이 즉시 0·서버 `pwdef=0` 기록. 로그인·비번 변경 성공(`self_password`) 즉시 `PWS.state` 갱신·배너 숨김·서버 changed. 비번 원문·해시는 저장/전송하지 않음(`pwdef`만).
- **관리자 「폰별 알림 현황」**: 맨 위 `.pwsum` 직책별 현황 — 비밀번호 배지 **`비번 바뀜 완료`** / **`초기비번(8669)`** / `미확인`, 알림 배지 **`구독중`** / **`알림 꺼짐`** / `기록 없음` 을 한 행에 나란히. **APK(앱)·웹 기기 카드 머리에도 `구독중`/`알림 꺼짐` 배지**(`devsub`, 온라인/오프라인 옆). 서버 `accounts` 가 비어도 기기 목록 직책으로 채워 「계정 목록이 없습니다」가 뜨지 않게 `devAccountsList_()` 폴백.

### 시험·배포·라이브 검증
- 전체 파이썬 시험 **18 스위트 1100 항목 통과**: 신규 `test_vret_midnight.py` 39 · `test_pw_default.py` 108 · 나머지(test_calendar_cell 114·eungwang 25·eungwang_web 19·notifier_icon 336·now_win 37·past_admin 37·past_archive 29·past_web 69·push_rules 25·read_cache 12·tv_5330 18·tv_fixed 38·tv_vret 48·v39_web 61·vret_admin 47·year_rollover 38).
- **Apps Script 라이브**: v40(16:02) → v41(16:08) 같은 URL로 배포. `?action=push_key` anon HTTP 200 · 인증 default `build=v41-2026-12-18a` · `admin_devices` HTTP 200 ok, `accounts` 8개(관리자·대리 `changed`, 나머지 `unknown`)·`devices` 5대(앱 대리 `noti:1`, 앱 관리자 `noti:0`, 김주임 없음, 웹푸시 관제용 `noti:1`) · 해시·토큰 누출 없음 · `vret` 라이브 저장소 `{"3439":{"date":"2026-12-18",...}}` 오늘 것만 노출.
- **GitHub Pages 라이브**(`main` 푸시 후): `index.html`·`sw.js`·`build.json`·`tv.html`·`/tv/`·`tv/index.html`·`tv-ver.json` 모두 **HTTP 200**, 로컬과 SHA-256 동일. 라이브 `HN_BUILD=2026-12-18 16:07`·`HN_SW=hn-puls-shell-v90`·`CACHE=hn-puls-shell-v90`·`TV_VER=tv261214-20261218T155700-c33b30b4ce`=`tv-ver.json`.
- **Playwright 390×844 라이브 화면**(`tmpwork/vret-oneline-check/verify_v40_ui.py`, 시트·Apps Script 응답 목, 25 OK/0 FAIL): ① 초기비번 자동 로그인 → 주황 경고 바로 표시(파란 확인 배너 없음·`pwdef=1` 보고·자동 대조 1.09s) → 비밀번호 변경 창 `새 비밀번호`·`확인` 두 칸만(현재 비번 없음) → 두 칸으로 변경 성공·즉시 배너 숨김 ② 개인비번 자동 로그인 → 배너 없이 `pwdef=0` 보고(0.46s) ③ 관리자 — 직책별 `비번 바뀜 완료`/`초기비번(8669)` + `구독중`/`알림 꺼짐` 나란히, 계정 7행 로드(빈 목록 문구 없음), APK 카드 `온라인`+`구독중`/`알림 꺼짐`.
- **스크린샷(`/workspace/downloads/`)**: `v40-admin-devices-390.png`(직책별 현황) · `v40-admin-devices-full-390.png`(관리자 전체 — APK 구독 배지 포함) · `v40-admin-pwsum-390.png`(요약 카드) · `v40-pw-change-sheet-390.png`(두 칸 변경 창) · `v40-pw-warning-390.png`(주황 경고 배너) · `v40-pw-personal-nobanner-390.png` · `v40-pw-after-change-390.png`.

## v92 (2026-12-18 15:28) — **TV 「복귀중」 위아래 2줄 대형 배너(14 : 30 / 복 귀 중) + 골드 글로우·shimmer 반짝임** (커밋 `d8d36d4` · tv-ver `tv261214-20261218T152837-323422b0a9`)

지니(@chrischan 님 개인비서) 요청 + 추가 디자인 지시("복귀중은 더 반짝반짝 더 빛나게"). 모바일 앱 `index.html` 은 건드리지 않음(1줄 황금빛 배너 `.vretbn` 그대로).

### 바꾼 것 (`tv.html` · `tv/index.html` 동일)
- **2줄 대형 배너** — `.vret` 을 세로 배치(flex-direction:column)로 바꿔
  윗줄 `.vret-ln.vret-top` = 맥박치는 골드 도트 `.vret-ic` + 시각 `.vret-t` 「14 : 30」 (`vretWide()` 가 `14:30` → `14 : 30`),
  아랫줄 `.vret-ln.vret-w` = 「복 귀 중」(자간 .42em). `role="status"`·`aria-label` 은 예전처럼 `14:30 복귀중`.
  글씨 크기: `.vret` 기본 `clamp(27px,2.1vw,43px)` × 시각 `1.75em`(1920 70.5px · 1280 47px) × 「복 귀 중」 `1.16em`(1920 46.7px · 1280 31px) → 배너 높이 **147.1px**(1920, 1줄 시절 ~80px 대비 약 2배) · **100.5px**(1280). `--vk`·`--fs`(가−/가+) 로 함께 확대·축소.
- **반짝임·글로우** — 3px 골드 테두리(`#D9A82C`↔`#FFD24A`) + 맥동 글로우(`vretPulse`, 2.4s, 50% 피크에 36px+58px 골드 halo) · 빛이 스쳐 지나가는 shimmer 오버레이 `.vret-sh`(`vretShimmer`, 3.0s, 금빛–흰빛 띠가 112deg 로 지나감; **글자 아래 z-index:0** 이라 글자를 가리지 않음) · 별빛 두 점 `.vret-sh::before/::after`(`vretTwinkle`, 2.8s 교대) · 골드 도트 맥박(`vretDot`, 1.8s) · 시각 금빛 그라데이션 글씨 + 금빛 세로 셔머(`vretTSheen`, `@supports background-clip:text`) + drop-shadow 발광 · 「복 귀 중」 금빛 발광(`vretWGlow`, 2.4s). `prefers-reduced-motion` 이면 모두 정지. 글자는 진한 골드브라운(#7A5200·#5C3D00) 유지로 가독성 보존.
- **fitVret** — 2줄 배너의 **넓은 줄**(`.vret-ln`) 기준으로 `--vk` 를 줄여(하한 0.50) 배너만 폭에 맞춘다. shimmer 장식 레이어는 재지 않는다.
- `TV_VER` → `tv261214-20261218T152837-323422b0a9` (버전 자리를 `@@TVVER@@` 로 바꾼 내용 sha256 앞10 = `323422b0a9`), `tv-ver.json` 같은 값, `tv/index.html` 은 `tv.html` 과 바이트 동일. 웹(`index.html`·`sw.js`·`build.json`) 변경 없음.

### 시험·배포·검증
- `tools/test_tv_vret.py` 신규 **48/48** — vretOf(오늘만) · vretWide(`14:30`→`14 : 30`) · drawCols 2줄 마크업(위 `.vret-top`: 도트+시각 / 아래 `.vret-w`: 「복 귀 중」 · shimmer `.vret-sh` · `.vbody` 바로 위 · 5988 칸에만) · CSS(세로 2줄·3px 골드·`vretPulse`·`vretDot`·`vretShimmer`·`vretTwinkle`·`vretTSheen`·`vretWGlow`·z-index·reduced-motion) · 모바일 앱 `index.html` 무변경(1줄 `.vretbn` 그대로) · fitVret(넓은 줄 기준 0.58 · 여유 있으면 그대로 · 하한 0.50).
- 전체 파이썬 시험 16개 통과: test_tv_vret 48 · test_tv_fixed 38 · test_tv_5330 18 · test_now_win 37 · test_vret_admin 47 · test_v39_web 61 · test_calendar_cell 114 · test_eungwang 25 · test_eungwang_web 19 · test_notifier_icon 336 · test_past_admin 37 · test_past_archive 29 · test_past_web 69 · test_push_rules 25 · test_read_cache 12 · test_year_rollover 38.
- **라이브**: `main` 푸시 `d8d36d4` → `tv.html`·`tv/index.html`·`tv/`·`tv-ver.json` 모두 **HTTP 200**. 라이브 `TV_VER`=`tv-ver.json`=`tv261214-20261218T152837-323422b0a9`, 라이브 `tv.html` sha256 이 로컬과 동일(`921f19e9…e975dbb`), `복 귀 중`·`vret-sh` 코드 포함 확인.
- **Playwright 라이브** (`tmpwork/tv-vret-2line-check/verify.py live` — 라이브 `tv.html`·`/tv/` 를 실제로 받고 시트·Apps Script 응답만 12/18 스냅샷 목, `vret` 5988 14:30, 로그 `live_verify.log`) **47 OK / 0 FAIL**:
  - 1920×1080: 배너 147.1px · 시각 70.5px · 「복 귀 중」 46.7px · 2줄 마크업/aria/role · 3px 골드 테두리 · 애니메이션 5종 켜짐 · shimmer z-index 0 · 배너가 칸 안·배차 목록 위(겹침 없음). 5988 배차 7건 모두 보임(숨긴 지난줄 0, body ch/sh=687/687), 3439·5330 배차 그대로, 3칸 + 예약·전달(`cols n4 res`), 예약 패널 오늘 2건·13건, 4칸 가로 배치 안 겹침, 가로 넘침·JS 오류 0.
  - 1280×720: 배너 100.5px · 시각 47px · 「복 귀 중」 31px, 5988 배차 7건 모두 보임(ch/sh=416/416), 나머지 동일(0 FAIL).
  - 2대 동시 복귀중(5988 14:30 · 3439 13:40) — 두 칸 모두 2줄 배너, 넘침 0. 어제 날짜 vret → 배너 없음. `/tv/` 도 2줄 배너 동일.
  - 글씨 최대(가+ 4회 = +20%)에서도 배너 175.3px·시각 84.7px, 5988 배차 7건 모두 보임, 넘침 0.
  - 스크린샷(`/workspace/downloads/`): `tv-vret-2line-1920.png`(전체 1920) · `tv-vret-2line-banner-1920.png`(배너 확대 — shimmer 가운데 통과·글로우 피크, 애니메이션 900ms 시점 고정) · `tv-vret-2line-1280.png` · `tv-vret-2line-banner-1280.png` · `tv-vret-2line-two-1920.png`(2대 동시).

## v91 (2026-12-18 14:42) — **모바일 앱 배차 탭 황금빛 「복귀중」 배너(● 차량 시각 복귀중) · 상단 복귀 칩 컴팩트(「5988 복귀」 금빛 활성)로 4대 390px 한 줄** (커밋 `06b756d`·`5780033` · sw v87 · 화면 2026-12-18 14:42)

지니(@chrischan 님 개인비서) 요청 + 추가 지시 3건(① TV와 동일한 황금빛 카드 스타일을 일반 직원·관리자 모두에게 ② 표기는 `● [차량번호] [시각] 복귀중` ③ 전체 탭은 복귀중인 차량 모두·특정 차량 탭은 그 차량이 복귀중일 때만).

### 1) 배차 탭 황금빛 「복귀중」 배너 — `index.html`
- **CSS `.vretbns` / `.vretbn`** — 관제 TV 차량 칸의 `.vret` 띠와 같은 황금빛 카드: 둥근 모서리(.8rem) · 연한 골드/아이보리 바탕(`linear-gradient(180deg,#FFFDF6 0%,#FFF9E8 100%)`) · 2px 황금 테두리(`#D4A42A`) · 진한 골드브라운 글씨(`#5C3D00`) · 은은한 골드 그림자 + 안쪽 하이라이트 · 왼쪽 골드 도트 `.vretbn-ic`(방사형 골드 그라디언트 원) · 시각과 「복귀중」 사이 골드 세로 구분선 `.vretbn-w`(`border-left:2px solid rgba(212,164,42,.55)`) · TV와 같은 `vretPulse` 2.4s 맥박(+ `prefers-reduced-motion` 존중) · 다크 테마 변형. 430px 이하 높이 약 41px(글씨 1.08rem), 369px 이하 1rem.
- **JS `vretBannerHtml()`** — 배차 목록 맨 위(`busExtras(d)` 맨 앞, 연차 배지보다 위)에 표시. 한 줄 문구는 `● 5988 14:30 복귀중`(`.vretbn-no` 차량번호 · `.vretbn-t` 시각 · `.vretbn-w` 복귀중), `role="status"`, `aria-label="5988 14:30 복귀중"`.
  - **오늘 배차표(`S.date === todayISO()`)에서만** — 어제/다른 날짜의 복귀 값은 무시(`vretOf` 도 오늘 것만). 다른 날짜를 넘겨보는 중에는 뜨지 않는다.
  - **전체 탭(`S.veh === 'all'`)**: 오늘 복귀중인 차량을 **모두**(여러 대면 차량 순서대로 위아래로 쌓아 보여 줌).
  - **특정 차량 탭**: 선택한 그 차량이 복귀중일 때만 그 차량 배너 — 다른 차량 탭에서는 표시하지 않는다.
  - **일반 직원·관리자 모두** — 서버 presence `vret`(`RET.map`)을 그대로 읽어 그리므로 직원도 담당 밖 차량의 복귀중 상태를 전체 보기·차량 탭에서 본다(상단 복귀 버튼은 예전처럼 직원은 담당 차량 1개, 관리자는 전 차량).
  - 배너는 상태 표시 전용(누르는 버튼 아님). 해제는 기존 상단 「복귀」 칩(복귀중일 때 한 번 더 눌러 확인 → 해제) 그대로.
- **바로 갱신**: `vretTap` 성공(`veh_return` 응답 `returns`) 뒤 배차 탭이면 `renderBus()` 도 불러 배너를 즉시 맞춘다. 5초 presence 폴링에서 `vret` 이 바뀌면 기존처럼 `renderBus()`+`renderVBar()`.

### 2) 상단 「복귀」 칩 컴팩트 — 복귀중에도 4대 390px 한 줄
- **원인**: 복귀중인 칩이 `5988 <b>14:30</b> 복귀중`으로 길어져 `.vretbar`(wrap) 안에서 `5330 복귀`가 둘째 줄로 밀렸다(v89 기록).
- 복귀중 칩 글자를 **「5988 복귀」 그대로**(직원 1대는 「복귀」) 두고 `.on` 금빛 활성 강조 + 금빛 점으로 표시. 시각·복귀중 문구는 아래 배너에서 크게 보여 준다. `data-ret="14:30"`·`aria-label="5988 14:30 복귀중 · 해제"` 로 접근성 정보는 유지.
- 해제 확인 단계(arm, 3.5초)에서는 같은 두 글자 폭 **「해제」**(관리자 multi 는 「3439 해제」)로 바꾸고 기존 `.arm` 빨간 테두리. → 모든 상태에서 칩 너비가 비활성 칩과 같아 4개+차량 메모+문서·＋ 가 390px(글씨 크게 lg 포함)·360px 에서 한 줄 유지.

### 시험·배포·검증
- `tools/test_vret_admin.py` **47/47** (기존 27 + 20: 칩 컴팩트·data-ret/aria 유지, 배너 관리자 전체 2대·차량 탭 1대만·복귀중 아님 탭 없음·다른 날짜/어제 값 없음·`busExtras` 맨 앞 포함, 직원(대리) 전체 2대·5988 탭·상단 칩 1개 「복귀」, CSS 황금 카드·골드 도트·구분선·vretPulse·reduced-motion·다크·JS 재렌더 고리).
- `tools/test_v39_web.py` **61/61** (v87: HN_SW·build.json·sw.js 캐시 이름 ↔ 「웹 v87」 표시).
- 전체 파이썬 시험 15개 통과: test_vret_admin 47 · test_v39_web 61 · test_now_win 37 · test_calendar_cell 114 · test_eungwang 25 · test_eungwang_web 19 · test_notifier_icon 336 · test_past_admin 37 · test_past_archive 29 · test_past_web 69 · test_push_rules 25 · test_read_cache 12 · test_tv_5330 18 · test_tv_fixed 38 · test_year_rollover 38.
- **라이브**: `main` 푸시 `06b756d`·`5780033` → `index.html`·`sw.js`·`build.json` **HTTP 200**. 라이브 `HN_SW`=`CACHE`=`build.json.sw`=`hn-puls-shell-v87`, `HN_BUILD`=`build.json.build`=`2026-12-18 14:42`.
- **Playwright 라이브 390px** (시트·API 응답만 12/18 스냅샷 목, `tmpwork/vret-banner-check/verify.py`, 로그 `final_verify.log`) **128 OK / 0 FAIL**:
  - 관리자 390(md·lg): 초기 복귀 4칩(`3329`·`5988`·`3439`·`5330 복귀`) 한 줄(top 87.0 · 행 40px, lg 105.6 · 47.5px) → `5988 복귀` 클릭 → `veh_return(set)` 요청, 5988 칩 금빛 `.on` + 글자 「5988 복귀」 그대로, **4칩 한 줄 유지** → 전체 탭에 `● 5988 14:30 복귀중` 황금 카드 배너(2px rgb(212,164,42) 테두리·아이보리 그라디언트·골드 그림자·방사형 골드 도트·높이 41px·목록 위) → `3439` 도 복귀 → 전체 탭 배너 2개(5988·3439)에서도 4칩 한 줄 → 5988 탭=5988 배너만, 3439 탭=3439 배너만, 3329 탭=배너 없음, 전체=2개 → 두 번 눌러 해제(`3439 해제` 확인 단계 → clear) 후 배너·칩 원복. 페이지·콘솔 오류 0, 가로 넘침·겹침·글자 잘림 0.
  - 직원(대리, isAdmin false, ret `['3329']`) 390: 상단 칩 담당 1개 「복귀」(금빛 활성, 한 줄) · 전체 탭에 `● 3329 14:38 복귀중`·`● 5988 14:30 복귀중` 두 배너 모두 TV 스타일로 표시 → 5988 탭=5988 배너만, 3329 탭=3329 배너만, 3439 탭=배너 없음(복귀중 아님) → 본인 3329 칩 두 번 눌러 해제하면 배너 5988만·칩 비활성 → 다시 누르면 배너 2개 원복. 오류 0.
  - 스크린샷(`/workspace/tmpwork/vret-banner-check/`): `admin-390-banner-5988.png`(상단 행 `admin-390-banner-5988-row.png`) · `admin-390-two-banners.png` · `admin-390-tab-3329-nobanner.png` · `admin-390-cleared.png` · `admin-390-lg-banner.png` · `staff-390-all-banners.png`(행 `staff-390-row.png`) · `staff-390-tab-5988.png` · `staff-390-tab-3439-nobanner.png` · `staff-390-reteung-again.png`.

## v90 (2026-12-18 14:38) — **TV 예약·전달 — 오늘 예약은 접지(숨기지) 않고 전부 표시** (커밋 `cb040b7` · tv-ver `tv261214-20261218T143808-11f1bc26fe`)

지니(@chrischan 님 개인비서) 요청. TV 오른쪽 `예약 · 전달` 패널에서 `오늘` 예약이 `fitPanel` 공간 부족으로 접히며 `오늘 1/2`·`12/13건`으로 숨겨지던 증상 수정.

### 원인
- `reserveModel()` 이 오늘 이미 끝난(배차됨·종료·지난 시각) 예약 줄에 `r.hide`(분)을 매기고, `resRowHtml()` 이 그 값을 `data-hide` 로 붙였다. `fitPanel()` 1단계가 `panelHideOrder()` 로 `data-hide` 줄을 오래된 순부터 하나씩 `display:none` 해 공간을 만들었다 — 그래서 12/18 오늘 예약 2건(09:30 김일호·09:50 송철섭, 둘 다 배차됨) 중 1건이 가려지고 머리글이 `1/2`, 패널 건수는 `12/13건`이 됐다.

### 수정 (`tv.html` · `tv/index.html` 동일)
- `resRowHtml()` — **오늘(`cls === 'today'`) 예약 줄에는 `data-hide` 를 붙이지 않는다**. 다른 구역 줄의 `data-hide` 는 그대로(미래에 숨김 대상이 생겨도 동작).
- `panelHideOrder()` — **`.rrow.today` 줄은 `data-hide` 가 있어도 건너뛴다**(2차 안전장치). 오늘 예약은 시간이 지나거나 배차돼도 TV 화면에서 절대 가려지지 않는다.
- `fitPanel()` — 오늘 줄을 가릴 수 없으므로, 넘치면 글씨·여백 배율(`--k`)을 `K_FLOOR` 까지 이분 탐색해 **오늘 예약 전체가 잘리지 않고 보이게** 맞춘다(기존 2단계 그대로). 머리글 숫자·패널 건수(`panelCounts`)는 가린 줄이 없으면 전체 그대로(`오늘 2`·`13건`).
- `TV_VER` → `tv261214-20261218T143808-11f1bc26fe` (`TV_VER` 자리를 `@@TVVER@@` 로 바꾼 내용 sha256 앞10 = `11f1bc26fe`), `tv-ver.json` 같은 값, `tv/index.html` 은 `tv.html` 과 바이트까지 동일. 웹(`index.html`·`sw.js`·`build.json`) 변경 없음.

### 시험·배포·검증
- `tools/test_tv_fixed.py` **38/38** (기존 29 + 오늘 예약 비숨김 9) — 오늘 2건 모두 모델·`reserveHtml` 에 남고 `data-hide` 없음, `오늘` 머리글 `2`·패널 `3건`, `panelHideOrder` 가 `today` 줄을 건너뛰고 다른 구역 `data-hide` 줄만 고름, `resRowHtml(today)` 는 `data-hide` 미출력(다른 구역은 유지).
- 전체 파이썬 시험 15개 통과: test_tv_fixed 38 · test_now_win 37 · test_vret_admin 27 · test_v39_web 61 · test_calendar_cell 114 · test_eungwang 25 · test_eungwang_web 19 · test_notifier_icon 336 · test_past_admin 37 · test_past_archive 29 · test_past_web 69 · test_push_rules 25 · test_read_cache 12 · test_tv_5330 18 · test_year_rollover 38.
- **라이브**: `main` 푸시 `cb040b7` → `tv.html`·`tv/index.html`·`tv-ver.json` 모두 HTTP 200. 라이브 `TV_VER`=`tv-ver.json`=`tv261214-20261218T143808-11f1bc26fe`(해시 규칙 일치), `/tv/` 내용 `tv.html` 과 동일.
- Playwright(라이브 페이지 + 시트·API 응답만 12/18 스냅샷 목, 로그인 없음) `tmpwork/tv-today-keep-check/final_verify.py` **FAILS 0**:
  - 1920×1080: `--k=0.994`(글씨 17.89px), 오늘 2건(김일호·송철섭) 모두 표시·body 안 잘림 없음·`data-hide` 없음, `오늘 2`·`13건`, 가로 넘침·JS 오류 0.
  - 1280×720: `--k=0.853`(글씨 10.26px), 오늘 2건 모두 표시·잘림 없음, `오늘 2`·`13건`, 가로 넘침·JS 오류 0. `/tv/` 도 동일.
  - 스크린샷: `tmpwork/tv-today-keep-check/live-tv-today-1920.png`(패널 `live-tv-rescol-1920.png`) · `live-tv-today-1280.png`(`live-tv-rescol-1280.png`).

## v89 (2026-12-18 14:29) — **관리자 복귀 버튼 4대 390px 한 줄 배치 · '지금' 강조 창 nowWinMin 5단계(웹·TV)** (커밋 `6aca03d` · sw v86 · 화면 2026-12-18 14:29 · tv-ver `tv261214-20261218T142943-e4bcd9cf7a`)

지니(@chrischan 님 개인비서) 요청 2건.

### 1) 관리자 배차 탭 — 차량 복귀 4대 + 차량 메모 + 문서·＋ 390px 한 줄 배치 (`index.html` CSS)
- **원인**: 390px에서 `차량 메모` 칩(88px) 옆 `.vretbar.multi` 칩 4개(각 77~79px + gap 4.8px)가 한 줄에 안 들어가 `.vbar`(flex-wrap:wrap)가 복귀 칩 줄을 아래로 내리고, 그 안에서도 `5330 복귀`만 둘째 줄로 접혔다(둘째 줄 높이 103px).
- **수정 — 좁은 폰 컴팩트 CSS**: `@media (max-width:430px)` · `@media (max-width:369px)` 블록 추가(기본 데스크톱 스타일 유지).
  - `.hdrow.hdact2` 좌우 패딩 12→6px(369px 이하 4px)·gap 3px·`flex-wrap:nowrap`, 오른쪽 `.hact2` 아이콘 23/24px(문서·＋), `gap:2px`.
  - `.vbar{flex-wrap:nowrap}` — 차량 메모는 한 줄 유지, `.vretbar{flex-wrap:wrap}` 만 자기 안에서 접힘. `.vretb{flex:0 0 auto}` 로 찌그러짐 없음.
  - `.vretbar.multi .vretb` 패딩 3px(369px 이하 2px)·gap 2px·높이 28px·글자 `min(.64rem,10.2px)`(369px 이하 `min(.6rem,9.8px)`) — 글씨 크기 설정(크게)에서도 px 상한이라 줄이 넘치지 않는다(작게는 rem 대로 더 작아짐). 점(`.vri`) 3px, 차량 메모 칩 높이 28px·패딩 3px·아이콘 11px.
- **결과(Playwright 라이브 390/375/360 · 크게 글씨 390)**: 복귀 4개 + 차량 메모 + 문서/＋ 모두 같은 세로 중심선 한 줄(행 높이 40px, lg 47.5px), 가로 넘침·겹침·글자 잘림 0, 칩 높이 28px.
- **복귀중 상태**(5988 누름 → `5988 14:30 복귀중`): 긴 칩은 글자 자르지 않고 `.vretbar` 안에서 `5330 복귀`만 둘째 줄로 접힘(행 60.5px) — 4개 모두 터치 가능·겹침/잘림/가로 넘침 0, 오른쪽 문서/＋ 는 같은 자리. 320px 에서도 3+1 로만 접히고 넘침 없음.
- **시험**: `tools/test_vret_admin.py` **27/27** (기존 20 + CSS 7: 430px 블록·nowrap·컴팩트 칩·높이/점/아이콘·369px 블록·flex:0 0 auto 등).

### 2) '지금' 강조 시간 창 `nowWinMin(route)` 5단계 — 웹/앱·TV 동일 (`index.html`, `tv.html`, `tv/index.html`)
- 2026-12-18 지시로 기존 「관내 ±15 · 관외 ±60」 2단계를 5단계로 세분화(최대 ±90 — 서울 등 타 시도는 운행하지 않아 ±120 단계 없음).
  - ① **해남 읍내(기본) ±15**  ② **해남 면단위 ±20** — `삼산·화산·현산·송지·북평·북일·옥천·계곡·마산·황산·산이·문내·화원` 또는 `~면`
  - ③ **영암(은광학교·영암 포함)·강진·완도·진도·장흥 ±50**  ④ **목포·무안·신안·나주·함평 ±60**
  - ⑤ **광주·화순(전대·조대·보훈·밝은안과·보라안과·시립요양원 등)·순천·여수 등 전남 중장거리, 그 밖의 `LONG_PLACES` 장거리 기본 ±90**
  - 여러 곳이 섞인 구간은 더 넓은 창(`현산 - 목포치과` 60 · `문내 - 광주보훈병원` 90 · `영암 - 광주` 90 · `은광학교 - 목포평화광장→해남` 60). 구현은 `NOW_WIN_IN/MYEON/NEAR/MOKPO/FAR` 상수 + `NOW_MYEON_PLACES·NOW_NEAR_PLACES·NOW_MOKPO_PLACES·NOW_FAR_PLACES` 목록(앱·TV 글자 그대로 동일, `LONG_PLACES` 직접 대조로 `longPlaceHit` 의 은광 우선 규칙과 결과 차이 없음).
  - `longRunHit` 의 은광학교 제외는 그대로 유지(`longPlaceHit`·`inPlaceHit` 미변경).
- `tv-ver.json`·`TV_VER` 를 `build_tv.py` 해시 규칙(`TV_VER` → `@@TVVER@@` 내용 sha256 앞10)으로 갱신: `tv261214-20261218T142943-e4bcd9cf7a`, `tv/index.html` 은 `tv.html` 과 같은 내용.
- **시험**: `tools/test_now_win.py` **37/37** 신규 — 상수 5단계·±120 없음, 5단계 구간 70여 건(실데이터 구간 포함), index·tv 결과 일치, `nowKeys()` 경계값(15/16·20/21·50/51·60/61·90/91), `longRunHit` 은광 제외·`longQueue` 은광 이력 제외 유지, 사용처 확인, `tv/index.html` 동일성.

### 시험·배포·검증
- 전체 파이썬 시험 15개 통과: test_now_win 37 · test_vret_admin 27 · test_v39_web 61(v86) · test_calendar_cell 114 · test_eungwang 25 · test_eungwang_web 19 · test_notifier_icon 336 · test_past_admin 37 · test_past_archive 29 · test_past_web 69 · test_push_rules 25 · test_read_cache 12 · test_tv_5330 18 · test_tv_fixed 29 · test_year_rollover 38.
- **라이브**: `main` 푸시 `6aca03d` → `index.html`·`sw.js`·`build.json`·`tv.html`·`tv/index.html`·`tv-ver.json` 모두 HTTP 200. 라이브 `HN_SW=hn-puls-shell-v86`·`HN_BUILD=2026-12-18 14:29`·`CACHE=hn-puls-shell-v86`·`TV_VER`=`tv-ver.json`=`tv261214-20261218T142943-e4bcd9cf7a`(해시 규칙 일치).
- Playwright(라이브 페이지 + 시트·API 응답만 픽스처 목, 로그인 없음) `tmpwork/vret-oneline-check/final_verify.py` **FAILS 0**:
  - 웹 390(md·lg)·375·360: 복귀 4버튼 한 줄(top 87.0 / lg 105.6 / 360 96.8 — 모두 한 값), 행 높이 40px(lg 47.5), 차량 메모·문서·＋ 세로 중심 같은 선, 겹침·잘림·가로 넘침 0, 5988 누름 → `5988 14:30 복귀중` set 요청·복귀중 상태 겹침/잘림 0 → 두 번 눌러 clear·원복, 오류 0.
  - 웹·TV 라이브에서 `nowWinMin` 5단계 70여 건과 `nowKeys` 경계값 모두 기대대로, TV 오류 0, `/tv/` TV_VER 일치.
  - 스크린샷: `tmpwork/vret-oneline-check/live-admin-vret-one-line-390.png`(전체 `live-admin-vret-one-line-full-390.png`) · `live-admin-vret-reteung-390.png`(전체 `live-admin-vret-reteung-full-390.png`) · `live-admin-vret-one-line-360.png`.

## v88 (2026-12-18 14:2x) — **고정 운행 요일 태그 항상 표시(웹·TV·관리자) · 달력 칸 순서 연차→회사일정→장거리·중간 7자·말줄임표 제거 · 관리자 차량 복귀 전 차량 버튼** (커밋 `0a91279`·`ed34fc0`·`c7a72bc` · sw v85 · 화면 2026-12-18 14:14 · tv-ver `tv261214-20261218T140948-ca8dff9486`)

지니(@chrischan 님 개인비서) 요청 3건.

### 1) 고정 운행 요일 태그 항상 표시 — 웹·앱·TV·관리자 전수 점검
- **원인**: 요일 태그를 `fx.today`(오늘 요일 여부)·`f.today === false` 조건으로 감춰 오늘 요일 줄에는 `(월,금)` 이 보이지 않았다.
- `index.html` `fixedListHtml()` — 예약 탭 고정 운행 줄은 **오늘 요일 줄도 맨 앞에 `<span class="fxd">(월,금)</span>`** 를 그대로 표시(다른 요일 줄은 흐림 off·오늘 줄은 done/`1/2` 유지). `fixedTodayList()` 의 태그 추출은 `f.raw`(trim 된 원문) 기준 — 시트 줄 앞 공백이 있어도 읽는다.
- `index.html` 관리자 「요일별 고정 운행 불러오기」 — `fixPlan()` 항목에 `dayTag` 를 넣고 `fixAdmHtml()` 의 넣을 목록·건너뜀 목록 각 줄 앞에 태그(`span.fxtg`, CSS 추가)를 표시.
- `tv.html` / `tv/index.html` `reserveHtml()` 고정 운행 줄 — 왼쪽 첫 칸(`.rd`)은 **언제나 요일 태그**(`(월,금)`·`(매일)` 등, 없으면 sheetLabel), 오늘 요일 줄의 `배차됨` 은 구간 오른쪽 배지(`<i class="b-done">`)로, `1/2` 은 그대로 `b-pre` 로. `reserveModel()` 태그 추출도 `f.raw` 기준.
- 그 밖에 고정 운행을 그리는 곳: 「고정운행·전달사항」 시트(`m_fixed`)·관리자 지난 날짜(`admnote`)는 시트 원문 그대로라 괄호 태그가 늘 있음. `apps-script.gs` 는 시트 O~R 원문을 그대로 `read` CSV 로 내려 주고 `daysLabel` 류로 조건부 생략하는 곳이 없다(`fixedRunEntries_`·`fixedLinesFromGrid_` 는 참조 없는 유틸). **서버 코드 변경 없음.**

### 2) 달력 날짜 칸 — 표시 순서 · 글자 수(8/7/5) · 말줄임표 제거 (`index.html`)
- **순서**: `calCellLabels()` 가 시트 라벨을 ① 연차(`calKindOf === 'lv'`) → ② 회사일정(출장 `bs`·행사 `ev`·일반, 같은 묶음 안 시트 차례) → ③ 장거리 예약(`rv`, 시간순) 으로 합친다. 시트에 회사일정이 연차보다 위에 적혀 있어도 연차가 맨 위. 공휴일 이름은 예전처럼 첫 줄(개수와 별개). 3줄 제한(`CAL_CELL_MAX 3`)은 이 우선순위대로 앞에서 3건 + `외 N건`.
- **글자 수**: `CAL_LAB_CHARS = { sm: 8, md: 7, lg: 5 }` (중간 6 → 7). `calCut()` 은 **`…` 를 붙이지 않고** 정해진 수만큼만 남기고 끝 공백만 뺀다(이모지도 1글자).
- **CSS**: `.gd .labs .lb` 의 `text-overflow:ellipsis` → `clip` (CSS 말줄임 강제 없음). 중간 모드 7자가 390·360px 칸에 들어가게 `html[data-fs="md"] .gd .labs` `.44rem` → `.39rem`, 좁은 폰(≤340px) md `.38rem` → `.33rem` (작게 .40/.34, 크게 .42/.37 그대로 — 8·7·5자가 들어가는 크기).

### 3) 관리자 모드 차량 복귀 버튼 전 차량 표시·동작 (`index.html`)
- **원인**: `vretBarHtml()`·`vretTap()` 이 서버 `push_key.ret` 로 온 `retVehs()`(localStorage `ds.ret.veh.v1`)만 봤다 — 옛 서버·캐시·부분 응답이면 관리자도 일부 차량만 보이거나 누를 수 없었다.
- `vretList()` 신규 — **관리자(`isAdmin()`)는 담당 제한 없이** `VEH.list` + `M.vehicles` + 지금 날짜 차량(`M.byId[S.date].vehicles`) + `retVehs()` + 지금 복귀중(`RET.map`)을 합친 전 차량(비면 기본 3329·5988·3439). 직원은 예전처럼 `retVehs()` 만.
- `vretBarHtml()` 는 `vretList()` 를 그리고 여러 대면 `vretbar multi` (번호 붙은 칩). `vretTap()` 의 허용 검사도 `vretList()` 기준 → 관리자는 어느 차량이든 `veh_return` set/clear 요청(두 번 눌러 해제 포함)이 나간다.
- CSS: `.vbar`·`.vretbar` 를 `flex-wrap:wrap`(overflow hidden 제거), `.hdrow.hdact2` `height:auto;min-height:2.5rem` — 390px 에서 4대 칩이 두 줄로 접혀 모두 보인다(직원 한 줄은 예전 그대로).
- **서버 확인(변경 없음)**: `apps-script.gs` `vehReturnCan_()` 은 `a.isAdmin` 이면 전 차량 true, `vehReturnMine_()`(`push_key.ret`)은 관리자에게 `vehiclesLoad()` 전 차량을 주도록 이미 되어 있고(`a5ed47b`, v39 배포 포함), `veh_return` → `vehReturnApply()` 로 연결된다. 라이브 계정 로그인은 하지 않아 실서버 응답 대신 코드·단위시험으로 확인.

### 시험·배포·검증
- `tools/test_calendar_cell.py` **114/114** — 순서(연차→회사일정→장거리, 시트 역순·공휴일·3줄 초과·모드별)·8/7/5자·`…` 없음·CSS clip·중간 글자 크기 검증, 기존 기대값 8/7/5·말줄임표 없음으로 갱신.
- `tools/test_tv_fixed.py` **29/29** · `tools/test_past_web.py` **69/69** · `tools/test_v39_web.py` **61/61** (v85) — 오늘 요일 `(월,금)`·`(매일)` 도 태그 맨 앞, TV `배차됨` 은 `b-done` 배지.
- `tools/test_vret_admin.py` **20/20** 신규 — 관리자 전 차량(`ret` 부분 응답·VEH 비어도)·직원 제한 유지·관리자 5988 set/clear·직원 담당 밖 거절·줄바꿈 CSS·서버 `vehReturnCan_`/`vehReturnMine_` 확인.
- 기존 13개 시험 모두 통과(합계 신규 포함 14개): test_eungwang 25 · test_eungwang_web 19 · test_notifier_icon 336 · test_past_admin 37 · test_past_archive 29 · test_push_rules 25 · test_read_cache 12 · test_tv_5330 18 · test_year_rollover 38.
- **라이브**: `main` 푸시 `0a91279` → `ed34fc0` → `c7a72bc`. `index.html`·`sw.js`·`build.json`·`tv.html`·`tv/index.html`·`tv-ver.json` 모두 HTTP 200, 라이브 `HN_SW=hn-puls-shell-v85`·`HN_BUILD=2026-12-18 14:14`·`CACHE=hn-puls-shell-v85`·`TV_VER`=`tv-ver.json`=`tv261214-20261218T140948-ca8dff9486`(build_tv.py 규칙: `TV_VER` 를 `@@TVVER@@` 로 바꾼 sha256 앞10, `c7a72bc` 에서 해시 규칙 교정).
- Playwright(라이브 프런트 + 시트·API 응답만 스냅샷 목으로 대체, 로그인 없음): 픽스처 `tmpwork/fixed-daytag-check/` — 12/18 시트에 다른 요일 고정 줄 `(화) 이성근 09:00 해산 - 화산`·`(수,목) 김주임 08:00 현산 - 우리병원` 추가, 12월달력 18일에 회사일정 `전남지부행운권라이브` 를 연차 `박대리 연차` 위에 두고 장거리 예약 김일호(실데이터)와 함께 배치. `push_key.ret` 은 `['3329']` 만 주는 부분 응답으로 가정.
  - 웹 390px: 예약 탭 고정 4줄 모두 맨 앞 태그 `(월,금)`·`(매일)`·`(화)`·`(수,목)`(오늘 줄 done·다른 줄 off), 관리자 배차 탭에 4대 복귀 버튼(3329·5988·3439·5330) 두 줄로 모두 보임, 5988 누름 → `veh_return set` POST·`14:30 복귀중` 표시 → 두 번 눌러 `clear` POST·원복, 콘솔·페이지 오류 0, 가로 넘침 없음.
  - 달력 390px: 18일 칸 `박대리 연차(lv) → 전남지부행운권(일반, 중간 7자) → 김일호(rv)` 순서·`…` 없음·`text-overflow:clip`·7자 `scrollWidth 44 = clientWidth 44`(잘림 0), 12월 모든 라벨 넘침 0. 크게(5자 `박대리 연`·`전남지부행`)·작게(8자 `전남지부행운권라`)도 순서·넘침 없음.
  - TV 1920×1080·1280×720: 고정 운행 4줄 첫 칸이 `(월,금)`·`(매일)`·`(화)`·`(수,목)`, 오늘 줄 구간 오른쪽 `배차됨` 배지, 줄 넘침 없음·오류 0.
  - 스크린샷: `tmpwork/fixed-daytag-check/web-res-fixed-390.png`(전체 `web-res-fixed-full-390.png`) · `web-cal-390.png`(전체 `web-cal-full-390.png`, 18일 칸 `web-cal-cell-18-390.png`) · `web-admin-vret-390.png`(전체 `web-admin-vret-full-390.png`, 누른 뒤 `web-admin-vret-set-390.png`) · `tv-fixed-1920.png`(`tv-rescol-1920.png`) · `tv-fixed-1280.png`(`tv-rescol-1280.png`).

## v87 (2026-12-18 13:5x) — **달력 칸 장거리 예약 라벨 표시 · 메뉴 하단 버전 정보(웹 v83 · 설치 APK v)** (커밋 `da68abe` · sw v83 · 화면 2026-12-18 13:45 · 앱 v2.1.14)

지니(@chrischan 님 개인비서) 요청 2건. 달력 날짜 칸에 `예약현황` 장거리 예약이 주황 점만 보이고 글씨가 없던 버그와, 메뉴(설정) 맨 아래 현재 버전 표시.

### 1) 달력 칸 장거리 예약 라벨 (`index.html`)
- **원인**: `renderCal()` 이 `calCellLabels(labels, hol)` 로 달력 시트(`M.cals[].days`)의 일정·연차 라벨만 읽었고, `M.reserves` 의 장거리 예약은 `calMarks()` 의 주황 점(`i.rv`)에만 쓰였다. 그래서 장거리 예약만 있는 날(4·6·14·18·19·20일)은 점만 보였다.
- **수정**: `calLongLabels(iso)` — 그 날 `예약현황` 의 `kind === '장거리'` 줄 이름을 시간순으로 뽑는다(관내 제외·빈 이름 제외). `calCellLabels(labels, hol, far)` 가 **일정·연차 라벨 뒤에 장거리 예약 이름 라벨**을 합쳐 그린다.
  - 라벨은 이용자 이름(예: `김석`·`양기호`), `span.lb.rv` 주황색 계열(`#B54708`, 다크 `#FFC46B` — `.cbadge.rv` 와 같은 색). 시간·구간은 날짜를 누르면 아래 상자의 장거리 예약 목록에 그대로 전문(예: `09:00 김석 해남평동 → 광주전대병원`).
  - 기존 규칙 유지: 글씨 크기별 1줄 글자 수(작게 8 · 중간 6 · 크게 5, `calCut`)로 자르고, 공휴일 이름 다음에 일정·연차 + 장거리 예약을 **합쳐 최대 3줄**, 4건부터 마지막 줄 `외 N건`. 한 줄 고정(nowrap/ellipsis)·칸 밖 넘침 없음.
  - 주황 점(`i.rv`)은 그대로. 장거리 예약이 있는 11일은 연차 라벨(lv 초록) + 장거리 라벨 2줄(rv 주황) = 3줄(양기호 8:30 → 홍영묘 9:10).
- `sw.js` `hn-puls-shell-v83`, `build.json` `2026-12-18 13:45`/v83, `index.html` `HN_BUILD`/`HN_SW` 맞춤.

### 2) 메뉴(설정) 맨 아래 버전 정보 (`index.html` + `android/`)
- 설정 시트(`#setSheet`) 맨 아래 회사 안내 밑에 **버전 정보** 줄(`#set_verrow`) 추가.
  - 웹 브라우저: `웹 v83 · 빌드 2026-12-18 13:45` 한 줄(`#set_ver`). APK 버전 줄(`#set_ver_app`)은 숨김 — 오류 없이 웹 버전만.
  - 안드로이드 앱(WebView): `HnNative.appVersion()` 을 읽어 `앱 v2.1.13` 처럼 설치된 APK 버전을 위에 한 줄 더 표시(`hnAppVersion_()` — 이미 `v` 로 시작하거나 공백이 있어도 정리, 값이 비거나 브리지 오류면 조용히 숨김). `startApp()` 과 설정을 열 때마다 `hnVerPaint_()` 로 다시 그린다. 새 화면 준비 문구(`→ … 준비됨`)도 기존처럼 웹 줄 뒤에 붙는다.
- **Android**: `NativeBridge.appVersion()` — 기존 `BuildConfig.VERSION_NAME` 반환에 더해 값이 비면 `PackageManager.getPackageInfo().versionName` 으로 한 번 더 읽는다(Android 13+ `PackageInfoFlags` 분기). dev 하트비트(`appv=`)·알림음 판정이 쓰는 값이라 `v` 없이 숫자(`2.1.14`)만 돌려준다.
  - `android/app/build.gradle.kts` **versionCode 18 · versionName "2.1.14"**(다음 APK 빌드용 — 저장소 루트 `app.apk`/`admin.apk` 바이너리는 이 환경에서 다시 빌드하지 않았다. 지니/빌드 쪽에서 `gradle publishApks`). `tools/test_notifier_icon.py` 의 versionCode/versionName 기대값도 18/2.1.14 로 갱신.

### 시험·배포·검증
- `tools/test_calendar_cell.py` **102/102** — 장거리 라벨 신규 38항목(2027-01 4·6·14·18·19·20일 단독, 11일 연차+장거리 시간순, 관내 제외, 일정2+장거리2 / 일정3+장거리3 3줄 초과 `외 1건`·`외 3건`, sm/md/lg 8·6·5자 제한 및 잘림, 상자 전문 유지, CSS `.lb.rv` 색·다크 색).
- `tools/test_v39_web.py` **61/61** — 메뉴 하단 버전 정보 신규 14항목(웹 전용·APK 줄 숨김, `HnNative.appVersion` 2.1.14→`앱 v2.1.14`, `v`/공백 정리, 빈 값·브리지 오류 fallback, 준비 문구, sw.js/build.json/HN_SW/HN_BUILD 일치).
- 기존 파이썬 시험 13개 모두 통과(`test_notifier_icon.py` 336항목 포함). `NativeBridge.kt` 는 kotlinc 2.0.21 + 스텁으로 컴파일·`appVersion()` 실행 확인(`2.1.14`).
- **라이브 배포**: `hn-puls.github.io` `main` 푸시 `da68abe` → `index.html`·`sw.js`·`build.json` HTTP 200, 라이브 `HN_SW=hn-puls-shell-v83`, `HN_BUILD=2026-12-18 13:45`.
- Playwright(390×844, dpr2, 모바일, 라이브 페이지 + 시트 응답만 공개 시트 스냅샷으로 대체 — 로그인 없이 확인): 2027년 1월 `4·6·14·18·19·20` 칸 이름 라벨·주황 점, `11` 칸 `박대리 연차`+`양기호`+`홍영묘` 3줄, 모든 라벨 `scrollWidth <= clientWidth`(잘림 0)·칸 안, 가로 넘침 없음, 콘솔·페이지 오류 0. 메뉴 하단 브라우저 `웹 v83 · 빌드 …` / 앱(WebView) `앱 v2.1.13`+`웹 v83` 확인.
  - 스크린샷: `tmpwork/cal-long-check/cal-2027-01-390.png` · `cal-2027-01-pcal-390.png` · `menu-version-browser-390.png` · `menu-version-app-390.png`

## v86 (2026-12-18 11:48) — **5대 개선: 지난스케줄(앱연동) 분리·자동 이관 · 달력 공휴일 중복 제거 · 연결 끊김 경고 · 평일 09:00~18:00 외 절전 · 관리자 폰별 알림 현황** (앱 v2.1.13 · versionCode 17 · Apps Script 버전 39 · 커밋 `f7f009c`)

지니(@chrischan 님 개인비서) 요청 5건. 유지 항목(`3329` vs `5330` 규칙 · 예약현황 2행 `김석` · `5330` 차량 메모 · TV 4대 동시 운행)은 건드리지 않았다.

### 1) 지난 날짜 시트 분리 — `지난스케줄(앱연동)` (`apps-script.gs`, BUILD `v39-2026-12-18a`)
- 새 스프레드시트 **`지난스케줄(앱연동)`** ID `1Ze4Q0PxckSX12bdtB5PyxwUzGUfuJQsu_QdP7V8Cypk` (chan19850228 내 드라이브, 메인 시트와 같은 위치). `PAST_SHEET_ID` 상수 + 스크립트 속성 `past.sheet.v1` 로 바꿀 수 있다.
- `migratePastDateTabs_` — 오늘(KST) 기준 **최근 7일(오늘 포함 6일 전까지)** 보다 오래된 날짜 탭만 보관 시트로 옮긴다. 옮기기 전 스냅샷(`statMaybeSave`) → 보관 시트에 복사 → `getDisplayValues()` 가 원본과 글자까지 같은지 확인 → 같은 날짜의 옛 보관 탭 정리 → 이름 유지·날짜순 정렬 → 본 시트 탭 삭제. 실패하면 본 시트 탭은 그대로 둔다.
- 자동 실행: `hidePastDateTabs_` 끝에서 호출(탭 조회·숨김 때), `pushTick` 에서 하루 한 번(캐시), `pushSetup` 이 매일 03:40 트리거(`installPastArchiveTrigger`) 설치. 수동·즉시 실행: 편집기 함수 `migratePastDateTabs()` 또는 관리자 「지난 날짜 스케줄표 보기 → 오래된 날짜 이관 실행」(`adminExtra` op `past_archive`).
- 과거 조회 연동: `admin_past` 목록·하루 보기(archive 소스) · `ride_stats` · `adminSearch` · 장거리 `longTailPrevTab_` 가 보관 시트까지 읽는다(이미 스냅샷이 있는 날짜는 이중 집계하지 않음).
- 속도·안정화: `adminExtra` 성공 시 `readCacheBust_()` 누락 수정(`doPost`), `복사용의 사본` 은 초기 읽기·폴링에서 제외(`lazyTab_`), 새 `?action=read_many` 로 여러 탭을 **한 번의 doGet**(≤20탭)으로 묶어 읽는다(실패 시 탭별 `read` 로 폴백).

### 2) 달력 공휴일 두 번 겹침 수정 (`index.html`)
- 달력 시트에 이미 적힌 `25 크리스마스`·`1 신정` 같은 라벨과 `공휴일` 탭 명칭(`M.holidays`)이 겹치던 것을 `buildModel` 에서 `holKeyOf()` 비교로 한 번만 보이게 했다(대체공휴일 괄호 이름 포함).

### 3) 연결 끊김 경고 배너·알림
- 웹(`index.html`): 상단 `#netbar` 빨간 배너 — 「⚠ 연결 끊김 — 최신 배차표를 받지 못했습니다 · 마지막 수신 12-18 11:53 (방금) · 다시 시도」. 2회 연속 실패(또는 브라우저 오프라인) 시 표시하고, 성공하면 자동 해제 + 토스트. `확인 필요` 알림음·진동(`netAlert_`). `sw.js` 캐시 `hn-puls-shell-v82`.
- 안드로이드: 새 `NetWatchRule.kt`(연속 실패 2회 → 알림, 복구 시 알림 자동 취소) · `Notifier.postNetDown/cancelNet` · `DispatchMonitorService` 가 네트워크 실패를 감지해 「연결 끊김 · 마지막 수신 HH:MM」 알림을 띄운다.

### 4) 평일 09:00~18:00 외 완전 절전 — 직원 폰에만, 서버는 24시간
- 안드로이드 새 `SleepPolicy.kt`: `isSleeping(dt, holidays, foreground)` — 평일 09:00~18:00(양 끝 포함) 밖 · 토·일 · 공휴일이면 절전. **앱 화면이 켜져 있으면(foreground) 언제나 깸**. `DispatchMonitorService.pollOnce` 는 절전이면 **네트워크 요청을 전혀 하지 않고** 다음 깨어날 시각(09:00/15분)까지 대기하며, 알림(`processDispatch/processReminders/processNotice`)도 `Prefs.alertsAllowed` 로 막는다. 상태바 상시 알림은 「절전 중」으로 바뀐다.
- 공휴일 목록: 서버 `push_rules`·`push_key` 응답에 `holidays` 추가(`pushHolidaysOut_`, `공휴일` 탭·달력 기준 오늘−3일~+400일). 앱은 `Prefs.saveHolidays` 로 캐시하고 내장 `DEFAULT_HOLIDAYS`(2025~2027)와 합쳐 판정.
- 웹: `sleepNow_()` · `pollTick`/`presenceTick` 은 화면이 보일 때만(`isForeground_`) 폴링한다 — 백그라운드 탭은 폴링 안 함, 앱을 다시 열면 즉시 깨어나 정상 조회.
- 서버(새벽 백업·이관·트리거·API)는 시간과 무관하게 24시간 그대로 돈다.

### 5) 관리자 「폰별 알림 현황」 (`index.html` + `apps-script.gs` + APK)
- 서버: 모든 doGet 이 `dev`(기기 ID)·`devk`(apk/web)·`appv`·`devlbl` 을 싣으면 `devPing_` 이 `devices.v1` 에 id·종류·라벨·직책·관리자 여부·버전·마지막 접속을 남긴다(45초 쓰로틀·30일 지움). 새 `?action=admin_devices`(관리자) — 웹 푸시 구독(`push.subs.v1`) + 기기 하트비트에 받는 차량(`pushVehiclesFor_`)을 합쳐 돌려준다.
- 웹: 관리자 카드 `폰별 알림 현황` — 종류(앱(APK)/웹 푸시) · 라벨·직책 · 받는 차량 · 앱 버전 · 온라인(2분 내) · 마지막 접속/등록 시각.
- 안드로이드: `Prefs.deviceId/deviceLabel/devParams` 로 모든 API 요청에 기기 정보를 붙이고(`NativeBridge.deviceId/deviceLabel`), 앱 버전 **2.1.13 / versionCode 17** 로 올렸다(빌드는 지니 쪽).

### 시험·배포·검증
- `tools/test_past_archive.py` **29/29** · `tools/test_v39_web.py` **47/47** · 기존 12개 파이썬 시험 모두 통과(`test_notifier_icon.py` 336항목 · `test_push_rules` 25 · `test_read_cache` 12 등).
- Kotlin: JDK17+kotlinc 실제 컴파일(순수 모듈+스텁) · `SleepPolicyTest` **8/8**, `NetWatchTest` **5/5**, `VehRulesTest` 7/7, `ReminderRuleTest` 9/9 등 통과.
- Playwright(390px, 운영 페이지): 달력 12/25 「크리스마스」 1회 · 2027-01-01 「신정」 1회 · 연결 끊김 배너+마지막 수신 시각 표시와 복구 시 자동 해제 · 관리자 폰별 알림 현황 화면, 가로 넘침 없음(390=390).
- **Apps Script 버전 39 배포 완료(2026-12-18 11:48)** — 활성 배포 수정 → 새 버전(배포 ID·웹 앱 URL 그대로). 편집기 파일 7개 글자 수·해시 대조(PushCrypto·PushCore 는 그대로). 라이브: `build`=`v39-2026-12-18a` · `push_rules` 에 `holidays` 26개(크리스마스·신정) · `admin_devices`(관리자만) · `admin_past` 6일 · `read_many` 두 탭 · `ride_stats` · 무인증 차단 모두 HTTP 200 확인.
- **남은 것**: APK v2.1.13 빌드는 지니 쪽. 매일 새벽 백업 대상에 새 시트 ID `1Ze4Q0PxckSX12bdtB5PyxwUzGUfuJQsu_QdP7V8Cypk` 를 등록해야 한다(`scheduled-actions/💾-hn-puls-시트-매일-자동-백업/backup.py` SOURCES).

## v85 (2026-12-18 10:35) — **6개월 안정화: 읽기 캐시(v38) · 차량–직책 알림 규칙 서버 연동(앱 v2.1.12) · 2026→2027 연도 전환 점검 · 저장소 임시 파일 정리**

지니(@chrischan 님 개인비서) 요청 4건. 서버·안드로이드 코드와 시험, **Apps Script 배포(v38, 10:35)** 까지 완료(아래 5).

### 1) 서버 doGet 가볍게 — 읽기 단기 캐시 (`apps-script.gs`, BUILD `v38-2026-12-18b`)
- **읽기 캐시**: `?action=read` 응답(CSV)을 탭 이름으로 나눠 CacheService 에 담는다 — 오늘 날짜 탭 3초 · 지난/미래 날짜 탭 20초 · 달력 탭 60초 · 입력셀·공휴일 120초 · 예약현황 5초 · 활동기록 30초(`readCacheSec_`). 100KB 를 넘으면 담지 않고 그냥 계산한다.
- **무효화**: doPost(배차·달력·차량 메모·복귀·예약·연락처)가 성공하면 `readCacheBust_()` 가 세대 키(`read.gen`)를 새로 적는다. 읽기 키가 `read.v1.<세대>.<탭>` 이라 옛 캐시가 통째로 무효가 된다 — **적은 즉시 다음 읽기에 보인다.**
- **탭 목록 15초 캐시**(`tabs.v1.<세대>`), 지난 탭 숨김 때도 세대를 바꾼다.
- `hidePastDateTabs_` — 이미 숨은 탭은 **그리드를 읽지 않고** 건너뛴다(지난 탭이 쌓일수록 무거워지던 부분).
- `reserveNoteScan_` — 탭 전체가 아니라 **O~R열만** 읽는다.
- 계기: 하루 사이 `doGet` 360초(스크립트 상한) 타임아웃 12건. 실행 목록상 정상 doGet 은 0.4~2.8초이고, 웹 화면 한 번 열 때 **탭 수만큼(수십 건) doGet 이 몰려** 동시 실행 한도에 걸리는 모양이 관측됐다(10:15:14~10:16:05 에 50건). 위 캐시로 같은 탭을 다시 세지 않게 해 그 몰림을 줄인다.

### 2) 차량–직책 알림 규칙 서버 연동 — **APK 재설치 없이** (핵심)
- **서버**: `?action=push_rules`(인증 필요) 신규 — `{ok, rules:[{no, roles:[…]}], veh:[내 차량], at}`. `?action=push_key` 응답에도 같은 `rules`/`rulesAt` 를 더했다(옛 앱·웹 호환). `push_diag`(관리자)에 `rules`·`vehicles` 를 싣는다.
- **실제 규칙** `pushVehRules_()` = ① 기본 표(`PUSH_VEH_RULES`)의 번호별 직책 + ② **차량 목록(`vehicles.v1`)의 담당 이름에서 뽑은 직책**('박대리'→'대리', '위주임'→'위주임') + ③ 번호를 바꿔 온 차가 물려받은 직책(`veh.rules.v1`). 지운 번호(`veh.retired.v1`)는 기본 표에 있어도 알림이 멈추고, 다시 넣으면 살아난다. 목록에 아직 없는 기본 표 번호(5330)는 그대로 살아 있다(알림 공백 방지). 60초 캐시 + 차량 관리 저장 때 `pushRulesBust_()` 로 즉시 반영.
- 서버 발송 판단(`pushAllows_`·`pushVehiclesFor_`)도 **같은 표**를 본다 → ①푸시 ②앱에 내려주는 규칙 ③앱 로컬 판단이 한 표로 일치.
- **안드로이드(v2.1.12)**: 새 파일 `VehRules.kt`(순수 Kotlin — 규칙 파싱·직책 매칭·`covers()`), `Prefs.kt`(`allowedVehicles(p, role)` = 서버 규칙 → 없으면 `DEFAULT_RULES` 폴백, 5분 주기·1분 재시도 판단), `DispatchMonitorService.kt`(`refreshRules()` — `push_rules` 실패 시 `push_key` 로 한 번 더, **빈 응답·실패·무인증이면 저장하지 않음**, 오늘 탭 머리글에 규칙에 없는 새 차량이 보이면 즉시 재조회), `DispatchParser.headerVehicles()`, `NativeBridge.syncAuth` — 앱 화면 복귀·로그인 때 재조회 예약.
- **시험**: `tools/test_push_rules.py` **25/25** (추가·번호 변경·삭제·재추가·담당 변경·무인증·발송 판단) / Kotlin `VehRulesTest` **7/7**(JDK17+kotlinc 로 실제 컴파일·실행) / 저장→조회→폴백 하니스 26/26 / `test_notifier_icon.py` 의 tree-sitter Kotlin 문법검사 328항목 통과.

### 3) 2026 → 2027 연도 전환
- `calTabName_` — 2027년부터 달력 탭 이름에 **해를 박는다**('27년 03월'). 예전에는 '올해'면 '1월달력' 이라 2028년 1월과 이름이 겹쳤다. 2026년 탭은 '12월달력' 그대로.
- 시험 `tools/test_year_rollover.py` **38/38** — 오늘을 2026-12-31·2027-01-01 로 고정해 두 번 돌린다: 탭 이름→날짜, `adminDateIso_`, 전달사항 파서(`1/3`→2027-01-03), 장거리 '12.31' 정렬, 예약현황 지난 줄 숨김(12-31만), 전달사항→예약현황 연동, `calEnsure` 가 기존 '27년 01월' 을 찾아 쓰고(새 '1월달력' 을 만들지 않음) '27년 02월' 을 만든다.
- 실시트 확인: `27년 01월`(제목 '2027년 1월', B3=2027) · `27년 02월`(2027년 2월) 정상.
- 활동기록·고정운행·장거리·새벽 백업(`backup.py`, 오늘 날짜 ISO 사용)은 연도 하드코딩 없음.
- **남은 것(사용자 결정 필요)**: `3329호(2026하).xlsx` 는 `7월~12월` 탭뿐이고 2027년 파일이 없다 → 1월 첫 평일(1/4) 16시 운행일지 작업이 쓸 곳이 없다. `3329호(2027상).xlsx`(1~6월) 를 만들거나 그 파일에 '1월' 탭을 만든 뒤 `scheduled-actions/🚐-평일-16시-3329호-운행일지-작성/action.md` 의 파일 ID·이름·월 탭 규칙을 고쳐야 한다.

### 4) 저장소 임시 파일 정리
- `git rm --cached tools/__pycache__/webtest.cpython-312.pyc` · 새 `.gitignore`(`__pycache__/`, `*.py[cod]`, 안드로이드 빌드 산출물, `parts/`).

### 5) Apps Script v38 배포 — 완료 (2026-12-18 10:35)
- 편집기 파일 7개(Code·Calendar·Admin·More·PushCrypto·PushCore·PushTrigger)에 새 코드를 붙여넣고 저장(각 파일 글자 수·해시를 parts 와 대조 확인), `PastSchedule.gs` 삭제(그 4개 함수는 Calendar.gs 안에 있다) → **활성 배포 수정 → 새 버전 = 버전 38**(배포 ID `AKfycbzMhKy…KOTK1r` · 웹 앱 URL 그대로, 새 배포 만들지 않음).
- 라이브 확인: `?action=push_key` HTTP 200(새 필드 `rules`·`rulesAt` 응답) · 무인증 `?action=push_rules` → `unauthorized` · 인증 `?action=read&tab=12/18` HTTP 200 CSV(두 번째 호출은 캐시로 더 빠름) · 인증 기본 응답 `build` = `v38-2026-12-18b`.
- APK 빌드(v2.1.12)는 지니 쪽.

## v84 (2026-12-17 12:13) — **안드로이드 알림 왼쪽 큰 원에 앱 아이콘(회색 원 + 흰 종 → 앱 아이콘) · 앱 v2.1.10 · versionCode 14** (웹 sw 변경 없음 · Apps Script 변경 없음 — 버전 35 그대로 · APK 는 지니/chris님 쪽에서 재빌드)

chris(@chrischan) 님 지시(지니 전달)로 **안드로이드 네이티브 알림의 큰 아이콘(large icon)** 만 고쳤다. 웹 화면·TV·설치 페이지·Apps Script 는 그대로다.

### 1) 원인 — 큰 아이콘이 아예 없었다
- `Notifier.kt` 의 알림 6곳(배차 추가 `postDispatch` · 구간 미리 알림 `postReminder` · 차량 복귀 `postReturn` · 배차 취소 `postCancel` · 공지 `postNotice` · 상시 대기 서비스 `serviceNotification`) 모두 **`.setLargeIcon(...)` 이 없었다.** 큰 아이콘이 없으면 안드로이드가 **작은 아이콘**(`R.drawable.ic_stat_notify` — 흰 종 실루엣)을 **회색 원** 위에 얹어 보여 준다. 사용자가 본 `[3439 복귀]`·`[5988 복귀]` 알림의 "회색 원 + 흰 종"이 그것이다.
- 작은 아이콘(`setSmallIcon`)은 안드로이드 규격상 **단색 실루엣**만 받는다(컬러 그림을 넣으면 흰 덩어리로 나온다). 앱 아이콘은 **큰 아이콘에만** 넣을 수 있다 — 그래서 작은 아이콘은 종 실루엣 그대로 두고 큰 아이콘을 채웠다.

### 2) 고친 것
- **새 파일** `android/app/src/main/java/io/github/hn_puls/app/AppIcon.kt`
  - `AppIcon.large(ctx)` — 런처 아이콘(`R.mipmap.ic_launcher`)을 **정사각 비트맵**으로 만들어 돌려준다. 크기는 안드로이드가 정한 알림 큰 아이콘 크기(`notification_large_icon_width/height`, 보통 64dp)를 쓰고 64~256px 로 자른다(256px = 256KB, 메모리 보호).
  - **한 번만 변환해 캐시** — `@Volatile` + `synchronized` 이중 확인. 알림이 여러 번 떠도 아이콘은 앱마다 한 번만 그린다.
  - **갈래별 아이콘** — `standard`(일반용)·`admin`(관리자용) 각자 `app/src/<갈래>/res/mipmap-*/ic_launcher.png` 를 갖고 있어서 `R.mipmap.ic_launcher` 하나로 **각 앱 자기 아이콘**이 잡힌다(코드가 갈래를 가르지 않는다). 관리자용은 금색 `관리자` 띠가 붙은 그 아이콘 그대로다.
  - **PNG·벡터·적응형 모두** — `Drawable` 로 받아 캔버스에 그린다. 적응형(`AdaptiveIconDrawable`)은 108dp 중 **런처가 보여 주는 가운데 72dp** 만 남겨 1.5배로 키우고 원으로 잘라 홈 화면 아이콘과 같은 모습으로 만든다(`AdaptiveFit` — 배율 1.5 · 이동 -size/6).
  - **null-safe / OOM-safe** — 아이콘을 못 찾으면 시스템 앱 아이콘으로 대체, 그리다 실패하거나 `OutOfMemoryError` 가 나면 **null** 을 돌려주고 **알림은 큰 아이콘 없이 그대로 뜬다**(알림 자체를 잃지 않는다). 원래 `bounds` 는 되돌린다.
- **`Notifier.kt`** — `NotificationCompat.Builder.largeAppIcon(ctx)` 헬퍼를 넣고, 알림 **6곳 전부** `.setSmallIcon(R.drawable.ic_stat_notify)` 바로 뒤에 `.largeAppIcon(ctx)` 를 붙였다. 알림을 만드는 파일은 `Notifier.kt` 하나뿐임을 확인했다(다른 .kt 에는 빌더가 없다).
- **`android/app/build.gradle.kts`** — `versionCode 13 → 14` · `versionName 2.1.9 → 2.1.10`. 두 갈래가 한 곳(`defaultConfig`)을 함께 쓰므로 app.apk·admin.apk 가 같은 버전이다. 웹의 앱 버전 판정(`sndNativeAlarm30` = 2.1.5+)은 3자리 비교라 `2.1.10`(c=10)을 그대로 통과한다(path 3번째 자리 `10 ≥ 5`).

### 3) 검증 — 이 환경에는 JDK·안드로이드 SDK 가 없어 APK 빌드는 돌리지 못했다(빌드는 지니/chris님 쪽). 빌드에서 깨질 수 있는 것을 소스·리소스 수준에서 미리 봤다
- **`python3 tools/test_notifier_icon.py` — 326항목 0실패**
  - 알림 6곳 모두 큰 아이콘 지정 · 작은 아이콘 유지 · 큰 아이콘에 리소스 id 를 넣지 않음(비트맵이어야 한다) · 알림을 만드는 파일은 `Notifier.kt` 하나
  - `AppIcon` 안전장치 11가지(런처 아이콘 사용·시스템 아이콘 대체·적응형 분기·둥글게 자르기·`catch (t: Throwable)`·`@Volatile` 캐시·`synchronized`·크기 상한·규격 크기·`Bitmap.createBitmap`·bounds 원복)
  - **Kotlin 문법 파서(tree-sitter-kotlin)로 앱의 .kt 25개 전부 오류 0** + 괄호 균형·탭 없음·패키지 선언·끝줄 개행
  - **Kotlin 이 R 로 참조하는 리소스 전부 실제 존재**(mipmap·drawable·raw·color·string·id — id 는 `layout` 의 `@+id`), `ic_launcher` 가 **일반용·관리자용 양쪽 5밀도**에 있음, `values/strings.xml` 에 `app_name` 중복 없음
  - **아이콘 PNG 20장**(2갈래 × 5밀도 × ic_launcher/round): PNG 헤더 · 크기(48/72/96/144/192) · 가운데 불투명 · 모서리가 밝은 바탕 · 둥근 원 안 채움 비율 · 관리자용이 일반용과 다름
  - 적응형 자르기 계산을 파이썬으로 **다시 계산**: 배율 1.5 · 이동 -size/6 · 보이는 영역 왼쪽 끝→0·오른쪽 끝→폭·가운데→가운데 (64~256px)
  - 버전 2.1.10/14 · 갈래가 버전을 따로 정하지 않음 · `publishApks`/`checkApkPair` 유지 · 웹의 3자리 버전 판정 통과
- **검사가 실제로 잡는지 확인(일부러 깨 보기 4가지)** — ① 알림 하나에서 `.largeAppIcon` 제거 ② versionName 2.1.9 로 되돌림 ③ `AppIcon.kt` 괄호 하나 삭제 ④ 없는 `R.mipmap.ic_launcher_nope` 참조 → **4가지를 모두 실패로 잡았고**, 되돌리면 다시 0실패.
- **그림 미리보기**(이 환경에서 실제 아이콘 PNG 로 그림) — `tmpwork/hn-puls-android-icon-preview/preview_notification.png`(수정 전 회색 원+종 / 수정 후 앱 아이콘, 일반용·관리자용), `large_icon_circle_standard.png`·`large_icon_circle_admin.png`, `appicon_bitmap_{standard,admin}_256.png`
- **단위 시험 추가** `app/src/test/java/io/github/hn_puls/app/AdaptiveFitTest.kt` — `tools/build-apks.sh` 가 두 갈래에 대해 돌리는 `testStandardReleaseUnitTest`·`testAdminReleaseUnitTest` 에서 함께 돈다(이 환경에서는 못 돌림 — JVM 만 있으면 돈다).

### 4) 남은 일 — **APK 재빌드·설치**
- 지금 폰에 깔린 앱(v2.1.9, versionCode 13)에는 큰 아이콘이 없어 **그대로 회색 원 + 종**이 뜬다. 지니/chris님 쪽에서 `tools/build-apks.sh` 로 **app.apk·admin.apk(v2.1.10)를 함께** 빌드해 설치해야 알림 큰 원에 앱 아이콘이 보인다.

## v83 (2026-12-17 12:10) — **달력 칸 글: 글씨 크기 모드별 1줄 글자 수(8·6·5자) · 하루 6건 읽기 · 세부사항 전체 표시** (sw v78 · 화면 2026-12-17 12:10 · Apps Script 변경 없음 — 버전 35 그대로)

chris(@chrischan) 님 지시(지니 전달)로 **달력 화면의 날짜 칸 글**만 고쳤다. 앱 화면·설치 페이지·TV·APK·서버는 그대로다.

### 1) 글씨 크기 모드별 1줄 글자 수 (작게 8 · 중간 6 · 크게 5)
- **데이터 쪽** — `CAL_LAB_CHARS = {sm:8, md:6, lg:5}`, `calLabChars()` 가 `S.fs` 를 읽고, `calCut()` 이 그 수로 자른다. 넘칠 때만 `…` 를 붙이고, 이모지는 한 글자로 세며, 자를 때 낭말 사이 공백은 `…` 앞에서 지운다(`관광협회 출장` → `관광협회…`). 공휴일 이름(`holShort`)도 같은 제한을 받는다.
- **CSS 쪽** — `.lb` 는 이제 `white-space:nowrap` + `overflow:hidden` + `text-overflow:ellipsis` 로 **한 줄 고정**. 예전처럼 단어 단위로 두 줄로 내리지 않는다(`word-break:keep-all`·`overflow-wrap:anywhere` 제거).
- **글자 크기를 모드별로 맞춤** — 자른 글자가 칸 안에 실제로 들어가도록 `.labs` 글자 크기를 모드별로 뒀다: 중간 `.44rem`(7.04px) · 작게 `.40rem`(5.6px) · 크게 `.42rem`(7.98px), 폭 340px 이하는 한 단계 더 줄인다(작게 `.34rem` · 중간 `.38rem` · 크게 `.37rem`). Pretendard 실측(한글 글자당 ≈ 글자크기×0.91)으로 360px 폰 칸 안쪽(41.6·40.2·37.4px)에 8·6·5자가 들어가는 값을 계산해서 골랐다.
- **모드 바꾸면 바로 다시 그림** — 설정의 `작게/중간/크게` 를 누를 때도 달력을 다시 그려(`renderCal()`) 보이는 글자 수가 그 자리에서 바뀐다(예전에는 다음 화면 전환까지 이전 모드로 남았다).
- **공휴일 줄 클래스 버그 수정** — `.lb hd` 가 엡 헤더 서식(`.hd` — 회색 유리 상자·아래 선)을 같이 받아 공휴일 이름에 회색 상자가 생겼다. 클래스를 **`lb hol`** 로 바꿔 없앴다(색은 그대로 `--warn`).

### 2) 하루 6건 — 시트·앱 확인 결과와 고친 곳
- **시트 구조 확인(2026-12-17)** — `12월달력`·`27년 01월` 모두 주(週)마다 날짜 숫자 줄 + **그 날 칸 6줄**(행 7~12 같은 간격). 시트는 이미 6건을 받을 수 있는 모양이다.
- **읽기 제한 없음 확인** — 서버 `tabGrid()` 는 `getDataRange().getDisplayValues()` 로 **행 수 제한 없이** 돌려주고, `?action=read` 도 그대로 CSV 로 내보낸다. 앱 `parseCalendar()` 는 주의 시작 줄과 다음 주 줄 **사이의 모든 줄**을 훑고, 서버 `calDayEntries()`(통계·증빙용)도 같다. 개수 상한을 두는 코드는 어디에도 없었다 → **Apps Script 수정·버전 36 배포는 필요 없다**(버전 35 그대로).
- **칸에는 최대 3건** — `calCellLabels()` 가 3건까지 쓰고 4건부터는 다음 줄에 `외 N건` 을 더한다(예전에는 2건 + `외 N건` 으로 3줄을 다 썼다).
- **세부사항은 전부** — 날짜를 고르면 그 날 상자가 `Math.min(8)` 로 **8건에서 잘리던 것**을 없애고 읽어 온 일정을 **모두** 그린다. 버튼 글·머리 건수(`일정 · 연차 N`)도 그대로다.
- **칸이 다 찼을 때** — 하루 6줄이 다 차서 서버가 `calendar cell full` 로 거부하면, 영어 오류를 그대로 보이지 않고 `그 날 칸이 모두 찼어요(6건) · 다른 일정을 지우고 넣어 주세요` 로 알린다(화면은 시트 기준으로 되돌린다 — 기존 동작).

### 검증
- **단위 시험** `tools/test_calendar_cell.py` **64항목 0실패**(전면 재작성) — 모드별 8·6·5자 자르기·`…` 규칙·이모지·공백, CSS 한 줄 고정·모드별 글자 크기·360px 칸에 들어가는지 계산, 3건+`외 N건`, 공휴일 줄, **시트 그리드(6줄·8줄)에서 6건·8건 전부 읽기**, 세부사항 6건·9건 전부, 모드 변경 시 재그림.
- **화면 검증(실제 앱 HTML + Pretendard)** — `tmpwork/hn-puls-cal-chars/visual.py` 로 모드 3 × 폭 320·360·390·1280 = **50항목 0실패**: 모든 일정 줄 **1줄**(두 줄로 내려간 줄 0) · 글자 잘림 0 · 칸·문서 가로 넘침 0. 스크린샷 `tmpwork/hn-puls-cal-chars/visual_{sm,md,lg}_{320,360,390,1280}.png` · `visual_selected_md.png`(6건 세부사항) · `zoom_17.png`(3건+외 3건) · `zoom_25.png`(공휴일).
- **실제 시트 값 확인** — `12월달력` CSV 를 그대로 `parseCalendar()` 에 넣어 3일·7일·8일(2건)·22일·25일 등이 그대로 읽히고, 8일 칸은 `체육회 송…` · `카멜리아웨…` 두 줄로 보이는 것을 확인했다.
- **회귀** — `test_past_admin` 37 · `test_past_web` 63 · `test_tv_fixed` 22 · `test_eungwang` 25 · `test_eungwang_web` 19 · `test_cancel_btn` 48 · `test_reserve_sync` 67 · `test_ride_stats` 50 전부 0실패.
  - `tmpwork/test_cancel.py` 는 121/123 — 실패 2건은 이번 변경과 무관한 옛 검사다(`sw CACHE = v75` 하드코딩, TV 취소 줄 순서 — v80·v81 TV 변경 뒤부터 어긋나 있었다).

## v82 (2026-12-17 11:55) — **설치 안내: 「아이폰 다운하기」 버튼 + 「홈 화면에 추가」 3단계 안내 시트** (sw v76 · 화면 2026-12-17 11:55 · Apps Script 변경 없음 — 버전 35 그대로)

chris(@chrischan) 님 지시(지니 전달)로 **설치 안내 페이지(`/install`)** 만 고쳤다. 앱 화면·TV·APK·서버는 그대로다.

### 고친 것
- **버튼 문구** — 안드로이드 카드 아래 보조 버튼(`설치 없이 웹으로 바로 열기`)과 아이폰 카드의 기본 버튼(`hn-puls 바로 열기`)을 **`아이폰 다운하기`** 로 바꿨다. 두 버튼 모두 `data-ios` 로 묶여 있고, `type="button"` 이라 주소 이동 없이 안내 시트만 연다. 아이폰 아이콘(`rect`+`path`)을 붙였다.
- **「홈 화면에 추가」 안내 시트** — `#ios-sheet`(어두운 바깥 + 아래에서 올라오는 흰 시트). iOS Safari 는 OS 팝업을 띄울 수 없어서 **버튼 → 바로 3단계 안내**로 바꿨다.
  - ① 화면 아래 `공유`(네모+화살표) 누르기 → ② `홈 화면에 추가` → 오른쪽 위 `추가` → ③ 홈 화면 `hn-puls` 아이콘으로 열기(= 주소창 없이 앱처럼 실행).
  - 맨 아래 **`[앱 화면 열기]`**(`href="/"` — `/install/` 의 `../` 와 같은 곳, 앱 화면) + `닫기`.
  - **카카오톡(아이폰)** 이면 시트 안에 앰버 줄 `카카오톡 안에서는 홈 화면에 추가가 안 됩니다. ⋯ → Safari로 열기` 가 함께 뜬다(`#ios-sheet-kakao`).
  - 닫기 3가지 — 오른쪽 위 **X** · 바깥 어두운 곳 누르기 · **Esc** · `닫기` 버튼. 열면 뒤 화면 스크롤을 잠그고(`documentElement.style.overflow='hidden'`) 첫 버튼으로 포커스를 옮기며, 닫으면 원래 버튼으로 돌려놓는다. Tab 은 시트 안에서만 돈다. `role="dialog" aria-modal="true"`.
  - 시트 CSS — `position:fixed;inset:0;height:100dvh`(iOS 주소창·툴바에 가리지 않게) · `align-items:flex-end`(600px 이상은 가운데 카드) · `max-height:calc(100% - 20px)` · `overflow-y:auto` · 아래 패딩 `env(safe-area-inset-bottom)`.
- **아이폰 카드** — 중복이던 3단계 목록을 시트로 옮기고 카드에는 한 줄 안내(`.share-hint`, 공유 아이콘 + `버튼을 누르면 3단계 안내가 열립니다`)와 `지금 바로 쓰려면 앱 화면 열기`(인라인 링크)만 남겼다. 아이폰으로 접속하면 이 카드의 기본 버튼(`btn-primary`)이 **`아이폰 다운하기`** 로 보이고 같은 시트를 연다.
- 안드로이드 `.apk` 다운로드 버튼·3단계·비밀번호 안내·카카오 안드로이드 경고는 그대로다.

### 검증 (로컬, 실제 Chromium)
- `python3 tmpwork/hn-puls-install-ios-check/check.py` — 저장소를 로컬 HTTP 로 띄워 `/install/`·`/install.html` 을 **안드로이드·아이폰·카카오 아이폰·카카오 안드로이드·PC UA × 폭 360·390·1280** 으로 열어 **217항목 0실패**.
  - 화면 선택(아이폰: 아이폰 카드만, 안드로이드 카드·3단계 숨김 / 안드로이드: 다운로드 카드+3단계 / 카카오 아이폰: 경고+아이폰 카드) · 문서 가로 넘침 **0**(전 폭) · 보이는 `아이폰 다운하기` 버튼 문구·클래스 · 옛 문구 `설치 없이 웹으로 바로 열기` 없음 · 안드로이드 `.apk` 버튼 유지.
  - 클릭 → 시트 즉시 열림 · `role/aria-modal` · 시트 글(공유·홈 화면에 추가·주소창 없이 앱처럼·앱 화면 열기·닫기) · 3단계 순서 · `[앱 화면 열기]` `href="/"` → 실제로 `/` 로 이동 · 카카오 아이폰에서만 Safari 안내 줄 노출 · 시트 가로 넘침 0·화면 안에 들어옴.
  - 닫기 4가지(X·바깥·Esc·`닫기`) 모두 닫힘 · 닫은 뒤 스크롤 복구 · `/install.html` 도 같은 시트.
  - 스크린샷: `tmpwork/hn-puls-install-ios-check/` (`page_{android,ios,kakao,kakao-ios,pc}_*.png` · `ios_sheet_*.png` · `ios_sheet_box_*.png`) · 결과 로그 `result.txt`.
- **`install.html` 과 `install/index.html` 은 바이트까지 같다**(md5 `713a07c2…`, 같은 파일 두 벌).
  - ⚠️ 원본은 저장소 밖 `work/standalone/src/install.html` 이고 `src/build_install.py` 가 두 벌을 다시 쓴다. 이번에는 그 원본이 작업 환경에 없어 **두 벌을 직접 고쳤으니**, 다음에 `build_install.py` 를 돌리기 전에 원본에도 같은 수정을 넣어야 한다.

## v81 (2026-12-17 11:38) — **달력 날짜 칸 레이아웃: 숫자 → 점 → 글이 위에서부터 · 하루 여러 건 줄별 표시 · 글자 잘림 없음** (sw v75 · 화면 2026-12-17 11:38 · Apps Script 변경 없음 — 버전 35 그대로)

chris(@chrischan) 님 지시(지니 전달)로 달력 화면 날짜 칸만 고쳤다. 웹만 바뀌었고 TV·APK·서버는 그대로다.

### 고친 것
- **칸 안 세로 정렬** — `.gd` 를 정사각형(`aspect-ratio:1/1`)·바닥 붙임에서 **위쪽 기준**으로 바꿨다. `justify-content:flex-start` · `align-items:stretch` · `min-height:4.35rem`(세 칸이 넉넉히 들어가는 높이) · 패딩 `.14rem .12rem`. 날짜 숫자(`.n`)는 `align-self:center` 로 가운데 정렬 그대로.
- **일정 글 슬롯 교체** — 칸 바닥에 붙던 `.hol`(`height:.72rem` · `margin-top:auto` · `white-space:nowrap` · `text-overflow:ellipsis`)을 새 `.labs`/`.lb` 로 바꿨다. 공휴일 이름 → 일정·연차·행사 순으로 **한 줄에 하나씩 위에서부터** 쌓인다.
- **잘림 제거** — 예전에는 `labels[0].slice(0, 5)` 로 첫 일정만 5자로 잘라 `박대리 연` · `체육회 송` 처럼 끊겼다. 이제 `calCellLabels()` 가 일정 이름을 **그대로** 넣고, 칸이 좁으면 CSS 가 **단어 단위로 줄을 바꾼다**(`word-break:keep-all` · `overflow-wrap:anywhere`). 글자 크기 `.48rem` · 줄간격 `1.16` 으로 360px 에서도 한 일정이 2줄 안에 들어간다.
- **여러 건** — 하루에 몇 건이든 줄별로 내려온다. 칸에 다 담기지 않을 만큼 많으면 **최대 3줄**(`CAL_CELL_MAX`)까지만 보이고 마지막 줄이 `외 N건` 이 된다(몇 건 더 있는지는 잃지 않는다). 전문은 날짜를 눌러 아래 상자에서 본다.
- **성격별 색** — 줄마다 연차 초록(`#067647`) · 출장 파랑(`#1D57D0`) · 행사 보라(`#5B3FD6`) · 공휴일 빨강(`--warn`). 다크 테마용 밝은 색을 따로 뒀다(`#5CE0A2` · `#7FB2FF` · `#B9A7FF`).

### 검증
- **새 테스트** `tools/test_calendar_cell.py` **42항목** — CSS(상단 정렬·min-height·단어 단위 줄바꿈·말줄임/nowrap 없음·옛 `.hol` 슬롯 제거)와 실제 `renderCal()` HTML(숫자→점→글 순서, 일정 3건 줄별·전문 표시, 색 클래스, `외 N건`, 공휴일+일정 동시 표시, 빈 날, `data-act=calday` 유지)을 확인. 0실패.
- **기존 회귀** — `test_past_admin` 37 · `test_past_web` 63 · `test_tv_fixed` 22 · `test_eungwang` 25 · `test_eungwang_web` 19 · `tmpwork/test_cancel` 123 · `test_cancel_btn` 48 · `test_reserve_sync` 67 · `test_ride_stats` 50 전부 통과.
- **로컬 브라우저**(Playwright, 외부 요청 차단 + 시험용 12월 달력) 360 · 390 · 데스크톱 1280 — 문서 가로 넘침 **0**, 칸 가로·세로 넘침 **0**, 모든 칸에서 숫자 → 점 → 글 y좌표 순서 정상. 칸 크기 390 기준 `48.1×73`(다건 날 `91`), 데스크톱 `83.8×69.6`. 다크 테마·연락처 줄의 `a.gd`(규칙 되돌림) 영향 없음 확인.
  - 스크린샷·측정값: `/workspace/tmpwork/hn-puls-calendar-layout-check/` (`cal-390-pcal.png` · `cal-360-pcal.png` · `cal-desk-pcal.png` · `cal-390-dark.png` · `measure.json`)

## v80 (2026-12-17 11:26) — **관리자 「지난 날짜 스케줄표 보기」·과거 검색(차량번호 포함) · 왕복 고정운행 1줄 · 앱 예약 탭 고정운행 요일 무관 전체** (sw v74 · 화면 2026-12-17 11:17 · TV tv261214-20261217T111700-f3b02725cd · Apps Script **버전 35**)

chris(@chrischan) 님 지시(지니 전달) 3건을 한 번에 반영했다. 웹·TV는 GitHub Pages(`main`), 서버는 같은 웹앱 URL·**버전 35**.

### 1) 관리자 「지난 날짜 스케줄표 보기」 (`index.html` + Apps Script `admin_past`)
- **진입** — 관리자 화면 메뉴 격자에 `지난 날짜 스케줄표 보기`(한 줄 폭 카드, `data-act="aseg" data-v="past"`). 관리자로 로그인했을 때만 그려진다(`renderAdmin` 이 `isAdmin()` 아니면 `pAdmin` 을 비운다 — 일반 직책은 이 화면 자체가 없다).
- **목록** — 서버 `?action=admin_past`(date 없음)가 오늘 이전 날짜를 최신순으로 준다: 배차 시트의 **날짜 탭(숨김 탭 포함)** + 저장된 스냅샷(`stats.snap.v1.*`, 탭이 지워진 날). 줄마다 `숨김`·`스냅샷` 배지와 건수, 누르면 그 날 일정표. 날짜 직접 이동(`<input type=date max=오늘>` + `이 날 보기`).
- **하루 배차표** — `?action=admin_past&date=YYYY-MM-DD` 가 그 날짜 탭을 **화면 그대로 CSV** 로 준다(`tabGrid` — 숨긴 탭도 읽는다). 탭이 지워졌으면 스냅샷으로 표를 되살린다(`snapGrid_` — 제목줄+차량 머리줄+이름·시각·구간 칸, `rows` 도 함께). 앱은 배차 탭과 **같은 파서**(`gridFromCsv`→`parseDispatch`)·**같은 줄 모양**(`ul.list`/`li.r`, 오전·오후·시간 없음·취소 칸막이)으로 **읽기 전용**으로 그린다(`pastDayFromCsv`·`pastDayHtml`). 차량 칩(전체·3329·5988·3439), 그 날 탭의 고정 운행·전달사항도 함께 보여 준다. 고치기 단추(상세·전화)는 없다.
- **권한** — `doGet` 의 `admin_past` 는 `adminOk(p.auth, p.ver)` 를 먼저 본다. 토큰이 없거나 틀리면 `unauthorized`, 일반 직책 토큰이면 `forbidden`. 숨긴 날짜 탭은 `tabNames()` 에 안 나오므로 일반 직책의 앱 목록에는 그대로 보이지 않는다.

### 2) 과거 검색 — 이용자 이름 · 목적지 · **차량번호** (지니 추가 요청)
- `adminSearch`(기존 `?action=admin_search`)가 이름·구간에 더해 **차량 번호**도 본다(`searchHit_(key, low, name, route, veh)`). Admin.gs 의 두 조건줄을 이 함수로 바꿨다.
- 지난 날짜 스케줄표 화면 맨 위 검색칸(`past_q`)이 같은 `admin_search` 를 부르고, **결과 줄을 누르면 그 날짜 일정표로 바로** 간다(`data-act="pastopen" data-d=날짜 data-k=배차키`). 고른 줄은 그 날 표에서 강조(`id="psf"`)되고 화면이 그 줄로 스크롤한다. 기존 「과거 검색」 구역의 결과 줄도 눌러서 그 날짜로 갈 수 있게 바꿨다(안내 문구도 함께).
- 시각 표기가 달라도(시트 `8:30` ↔ 서버 `08:30`) 강조가 맞도록 배차 키를 `padTime()` 으로 맞춘다.

### 3) 왕복 고정운행 **1줄** 통합 (앱·TV)
- `(월,금) 박일수 10시,15:40 화산 월호-우리병원` 처럼 시각이 2개 적힌 줄은 **시트에 적힌 1줄 = 화면 1줄**로 보여 준다 — 시간 칸에 `10:00, 15:40`, 구간은 적힌 방향 그대로(`화산 월호 → 우리병원`), 방향을 뒤집은 두 번째 줄은 만들지 않는다.
  - 앱: `fixedTodayList` 가 `times:[…]`·`route`(원문) 로 묶고 `fixedListHtml` 이 한 줄로 그린다.
  - TV: `reserveModel` 의 `fixed` 가 줄마다 1항목(`times`), `reserveHtml` 이 한 줄로 그린다.
- **내부 판정은 그대로** — `fixedRunDone`(시각별)·`fixedMissing`(넣을 때 중복 확인)·`fixPlan`(관리자 불러오기)은 지금처럼 **10:00 출발·15:40 복귀 두 건**으로 대조한다. 두 건 다 들어 있으면 `배차됨`, 한 건만이면 `1/2` 로 알린다(정보를 잃지 않게).

### 4) 앱 예약 탭 「고정 운행」 상자 — 요일 무관 전체 표시 (지니 추가 요청)
- TV 오른쪽 칸과 같게, 앱/웹 예약 탭도 **요일을 가리지 않고 시트에 적힌 고정 운행 전부**를 매일 보여 준다. 다른 요일 줄은 `(월,금)` 요일 태그 + 흐린 글씨(`.fxr.off`), 오늘 요일 줄만 배차표와 대조해 `배차됨`(또는 `1/2`). 머리 글도 `요일 무관 전체 · 오늘 요일만 배차됨`.
- 내부 계산(`fixedMissing`·`fixPlan`·`fixedTodayList.done`)은 **오늘 요일 해당 줄만** 판정하는 기존 규칙 그대로다.

### 5) 배포·검증
- 웹 저장소 `main`: `5cdd272`(지난 날짜 스케줄표·검색·고정운행 1줄·sw v73) → `a4b91f2`(라우트 조각) → `bf08419`(요일 무관 전체·sw v74) → `4604608`(확인용 조각) → (이 커밋, NOTES).
- Apps Script 프로젝트 `19kE6WS7S35IMS3nooiJShgU8aACwXf_xyZQo6Y3YjUI3nxcbxa8cz62K` — **버전 35**(11:21). 배포는 **같은 배포 ID** `AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r` 의 버전만 35로 올렸다(수정 → 버전 35).
  - 편집기 파일: `Code.gs`(`VERSION='v23'`, `BUILD='v35-2026-12-17a'`, `doGetMain` 에 `admin_past` 라우트), `Admin.gs`(`adminSearch` 두 조건줄 → `searchHit_`), **새 파일 `PastSchedule.gs`**(`adminPast`·`adminPastList_`·`adminPastDay_`·`snapGrid_`·`snapRows_`·`searchHit_` — 저장소 `apps-script.gs` 와 같은 코드, 붙여넣기용 사본 `tools/parts/past_schedule.gs`).
  - 처음에 「새 배포」로 잘못 만들어 **새 URL 배포**가 하나 생겨 그것을 **보관처리**했다(지금 활성 배포는 기존 URL 하나뿐).
  - 편집기에서 `adminPast` 를 직접 실행(11:26:08~09) — **실제 시트로 오류 없이 완료**. 라이브 `?action=push_key` 200(키 정상), `?action=admin_past` 무인증 → `{"ok":false,"error":"unauthorized"}` 200 확인.
- 테스트(신규): `tools/test_past_admin.py` **37항목**(숨김 탭 목록·스냅샷만 남은 날·탭이 지워진 날 CSV 되살리기·날짜 오류·무인증 unauthorized·일반 직책 forbidden·차량번호 검색) · `tools/test_past_web.py` **63항목**(관리자 전용 화면·목록/배지·검색 결과→그 날짜·CSV/스냅샷 파서·읽기 전용 줄·강조·고정운행 1줄·요일 무관 전체) · `tools/test_tv_fixed.py` **22항목**(TV 1줄·`배차됨`/`1/2`·다른 요일 태그·`fixedMissing` 내부 판정) — 모두 0실패. 시험 틀 `tools/webtest.py`(index/tv 인라인 스크립트를 dukpy 로 실행).
- 기존 회귀: `tools/test_eungwang.py` 25 · `tools/test_eungwang_web.py` 19 · `tmpwork/test_cancel.py` 123 · `test_cancel_btn.py` 48 · `test_reserve_sync.py` 67 · `test_ride_stats.py` 50 · `test_drv_alias.py` · `tvcheck_1730_btn.py` 41 전부 통과(요일 무관 전체·1줄 표시·sw v74 에 맞춰 기대값 갱신). `test_cancel_gs.py` 의 2건(「이름 없이 시간 먼저」)은 **이 작업 전 커밋 `56c6a88` 에서도 같은 실패**인 기존 문제다.
- 라이브: `build.json` `2026-12-17 11:17`/`hn-puls-shell-v74`, `sw.js` CACHE `hn-puls-shell-v74`, `index.html` HN_BUILD/HN_SW 일치, `tv-ver.json` `tv261214-20261217T111700-f3b02725cd` = `TV_VER`, 새 화면 문구(`지난 날짜 스케줄표 보기`·`요일 무관 전체`) 라이브 반영 확인.

### 남은 확인
- **관리자 로그인 실기기 확인** — 앱에서 관리자로 들어가 「지난 날짜 스케줄표 보기」 목록·하루 표·검색(차량번호 `3329`)이 실제로 뜨는지. 서버는 관리자 토큰만 받으므로 자동 검증에는 그 토큰이 필요하다(무인증 차단·편집기 실행까지는 확인).
- 일반 직책 화면에서 숨긴 지난 날짜가 그대로 안 보이는 것은 기존 동작 그대로(탭 목록이 숨김 탭을 빼고 준다).

## v79 (2026-12-17 10:41) — **은광학교는 관내(장거리 순번 제외) · 요일별 담당 차량 · 예약현황 14행 자동 정정 · ride_stats 전체 배차 기록** (sw v72 · 화면 2026-12-17 10:27 · Apps Script **버전 34**)

chris(@chrischan) 님 지시(지니 전달) 2건을 함께 반영했다.

### 1) 은광학교 = 관내 (2026-12-17 정정 지시)
- **분류** — `IN_PLACES = ['은광']`(관내 우선 지명). 구간에 `은광`/`은광학교`가 있으면 목포·광주 같은 관외 지명이 함께 적혀 있어도 **관내**다.
  - `longPlaceHit_` 가 `inPlaceHit_` 를 먼저 보고 관외 판정을 하지 않는다 → 관내/장거리 집계·`nowWinMin`(지금 창) 도 같은 규칙.
  - `reserveKind_` 는 사람이 고른 값·관외 지명보다 `inPlaceHit_` 를 먼저 본다.
- **시트 정정** — `reserveKindFixRows_` 가 예약현황을 읽을 때마다(=`reserveRows_`) 구간에 은광이 있는데 구분이 관내가 아닌 줄을 관내로 고친다. `reserveSyncNow` 실행으로 **14행 `2027-01-06 은광학교` 장거리 → 관내** 확인(gviz 재조회). 16행 `2026-12-18 전예은,김성님` 은 원래 관내 그대로.
- **장거리 순번** — 은광 줄이 관내라 `longPlanMap`(장거리 미정 줄에 순번 차량)에서 빠진다. O~R열 장거리 3건(`longTailTripsOf_`)도 예전부터 은광 통학을 뺀다.
- 앱(`index.html`)도 같은 표(`IN_PLACES`)·같은 `reserveKind` 규칙을 쓴다.

### 2) 은광학교 요일별 담당 차량
- **월 5988(김팀장) · 화 운행 없음 · 수 3439(김주임) · 목 그 주 화요일에 산이·마산(노래교실) 다녀온 차량 · 금 3329(박대리)** — `EUNGWANG_VEH`·`eungwangVeh_`(서버) / `eungwangVeh`(앱).
- 목요일은 그 주 화요일 날짜 탭에서 `산이|마산|노래교실` 구간을 다녀온 차량 번호를 찾는다(`eungwangTueVeh_`). 그 탭이 없으면 빈 값.
- 예약현황 줄에 `eplan`(예정 차량)을 실어 앱 예약 탭이 **「○○ 예정」**으로 보여 준다(`eungwangPlanFill` — 서버 `eplan` 우선, 없으면 앱이 같은 규칙으로 계산). 차량이 이미 정해진 줄·지난 줄·1시간 지난 줄은 건드리지 않는다.
- **연차 배지 경고는 그대로** — `drvLeaves`/`drvLeaveText` 는 구분과 무관하게 표시. 예정 차량이 연차면 카드 경고를 붉게(`— 예정 차량 연차`).

### 3) ride_stats 전체 배차 기록 (지니 요청)
- `More.gs` `rideStats_` 가 `p.history = rides`(전체, 최신순)를 함께 돌려준다. `recent` 는 예전 화면 호환용 5건 그대로.
  - 배포 전 라이브(v33) 응답에 `history` 키가 없던 원인은 **옛 배포본**(버전 34 이전 코드)이었고, 이 경로에는 CacheService 캐시가 없다(스냅샷은 `PropertiesService` `stats.snap.v1.*`·`stats.index.v1`). 그래서 캐시 키를 올리는 대신 코드를 올려 배포했다.

### 4) 배포·검증
- `hn-puls/hn-puls.github.io` `main` 커밋 `c4db655`(은광 규칙·요일 담당·sw v72) → `(이 커밋)`(NOTES).
- Apps Script 프로젝트 `19kE6WS7S35IMS3nooiJShgU8aACwXf_xyZQo6Y3YjUI3nxcbxa8cz62K` — **버전 34** 10:40 배포(같은 배포 ID `AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r`·웹앱 URL 유지).
  - 편집기 파일 경계가 저장소 4등분과 달라서, **Admin.gs 끝에 은광 블록을 덧붙였다**(`IN_PLACES`·`inPlaceHit_` 는 원래 자리에, 나머지는 끝에서 `longPlaceHit_`·`reserveKind_`·`reserveRows_` 를 감싸는 형태). 동작은 저장소 `apps-script.gs` 의 같은 이름 함수와 같다.
  - `More.gs` 에 `p.history = rides;` 추가.
  - `reserveSyncNow` 실행(10:41:13~10:41:18) **오류 없이 완료** → 예약현황 14행 관내 확인.
- 테스트: `tools/test_eungwang.py` 25항목(서버 — 관내 분류·요일 규칙·14행 정정·줄 수 유지·앱 추가 시 관내) · `tools/test_eungwang_web.py` 19항목(앱 — longPlaceHit·reserveKind·eungwangVeh·eungwangPlanFill) 통과.

## v78 (2026-12-17 10:18) — **배차 상세 `배차 취소` / `취소 해제` 버튼 + 공지 팝업 반복 알림 수정 + TV 고정 운행 상시 표시** (sw v71 · 화면 2026-12-17 10:18 · TV tv261214-20261217T101716-59df02a979)

chris(@chrischan) 님 요청·지니(chris 님 비서) 전달 3건을 함께 반영했다.

### 1) 배차 상세 바텀시트 — `배차 취소` / `취소 해제` 버튼 (`index.html`)
- `배차` 탭 항목의 상세 바텀시트(`#dSheet`, `수정`·`삭제`·`왕복 추가`·`닫기` 영역)에 `왕복 추가` 아래, `닫기` 위에 `id="d_cancel"` 버튼(`data-act="cancelrun"`). 일반 배차 라벨 `배차 취소`, 이미 취소된 배차는 `취소 해제`. 읽기 전용 직책에서는 숨긴다.
- **두 번 눌러 확인** — 기존 `삭제` 와 같은 인라인 확인 방식(`armCancel`, 3.5초 뒤 풀림). 첫 탭: 버튼이 `한 번 더 누르면 취소` / `한 번 더 누르면 취소 해제` 로 바뀌고 빨간 강조(`ghost danger on`), 토스트 안내. 두 번째 탭에서 저장.
- **목적지(구간) 칸 규칙** — 시간 칸은 건드리지 않고 구간 글자만 바꾼다.
  - 취소: `cancelRouteOn(route)` — 기존 목적지 뒤에 ` 취소` 추가(`평동 - 복지관` → `평동 - 복지관 취소`), 목적지가 비어 있으면 `취소`. 이미 `취소` 가 있으면 그대로.
  - 해제: `cancelRouteOff(route)` — 구간에서 `취소`·`취소됨`·`(취소)` 를 빼고 구간만(`평동 - 복지관 취소` → `평동 - 복지관`, `복지관 취소 - 평동` → `복지관 - 평동`, `취소` 한 단어 → `''`, `, 취소` 꼬리 정리).
  - 기존 `isCancelText`·`routeShow` 규칙 그대로: 목적지 칸에 `취소` 가 들어가면 취소 건(시간 유지·오전/오후 제자리·이름 취소선+`취소` 배지), 빠지면 일반 배차로 복귀.
- **시간 칸 자체가 `취소` 인 줄**(`r.cancel && !r.time && r.ctime`) — 원래 시간을 알 수 없어 앱에서 해제하지 않고 `시간 칸이 취소로 되어 있어요 · 수정에서 시간을 다시 넣으면 취소가 풀려요` 안내만 띄운다(수정 창에서 시간을 넣으면 해제).
- **저장 경로** — 기존 수정 저장 경로 그대로 `EDITS` 에 `op:'edit'` 기록을 넣고 `syncOut('edit', rec, day, snap)` → Apps Script `action:'dispatch' op:'edit'` (`name`·`time` 유지·`route` 새 구간·`matchTime`/`matchName` 원래 행·`actor`). 서버 `applyDispatch(edit)` 는 `time` 을 그대로 두고(원래 표기 `keepTime` 유지) 목적지 칸에 새 구간을 쓴다. 저장 즉시 `rebuild()`·`renderAll()` 로 앱에 취소선·`취소` 배지가 뜨고, 시트가 바뀌면 `pushOnChange` 트리거 → `pushScan_` → 당일 취소 변동 알림(앱 배너·소리·푸시·APK 감시) 과 TV 표시로 이어진다. 실패/연결 불가 시 `revertEdits(snap)` 로 화면·기록을 저장 전으로 되돌린다. Apps Script 재배포는 필요 없다.
- 목적지가 빈 배차(목적지 칸 `취소`), 시간 없는 줄(이름만 적힌 노래교실 줄 — 목적지 칸 `취소` 로 취소)도 동작.

### 2) 공지사항 팝업 반복 알림 수정 (`index.html`)
- 원인: `ntcCheck()` 가 `[확인]`(`ntcOk()`)을 눌러야 `ntcMark()` 로 확인 지문이 저장되는데, 5초 폴링마다 다시 불려 `[확인]` 전까지 `ntcPopup(true)` → 소리·진동·OS 알림이 반복 재생.
- 수정: 메모리 가드 `var ntcRangKey = '';` — `ntcPopup(true)` 가 실제로 울릴 때 `ntcRangKey = ntcKey()` 를 남기고, `ntcCheck()` 는 `ntcRangKey === k` 면 `0` 을 돌려 조용히 넘어간다(팝업은 열린 채 유지). `ntcPopup(loud)` 안에서도 `loud && ntcRangKey === ntcKey()` 면 `loud = false`. 공지 내용·시각(`ntcKey()`)이 바뀌면 새로 한 번만 울리고, `[확인]` 뒤에는 저장된 지문(`ds.ntc.v1`)으로 다시 뜨지 않는다. 09:00~18:00 밖 동작·배너로 먼저 연 공지(`ntcshow` → `ntcPopup(false)`) 후 첫 `ntcCheck` 1회 울림은 그대로.

### 3) TV 관제 화면 오른쪽 `고정 운행` 칸 상시 표시 (`tv/index.html` = `tv.html`)
- 기존 `reserveModel` 은 `indexOf(f.days, dow) < 0` 인 고정 운행을 건너뛰어 그날 요일 것만 보였다. 이제 **요일 필터 없이 시트의 고정 운행 전부**를 시각마다 한 줄(왕복 2시각은 두 번째 구간 반전 그대로) 매일 상시 보여 준다.
- 줄마다 `today`(화면에 걸린 배차표의 요일 `dow` 가 `f.days` 에 포함) · `dayTag`(`원문 괄호 그대로`, 예 `(월,금)` · `(화)` · `(토,일)`). 오늘 요일에 해당하는 것만 `fixedRunDone` 으로 배차표와 대조해 `배차됨`(흐림) / `오늘`(또는 그날 날짜) 표시. 다른 요일 줄은 왼쪽 칸에 `(월,금)` 요일 태그를 그대로 보여 주고 `배차됨` 처리하지 않는다(`rrow offday` 클래스).
- `tv-ver.json`·`TV_VER` 갱신: `tv261214-20261217T101716-59df02a979`.

### 4) 버전·테스트
- `sw.js` CACHE `hn-puls-shell-v71` · `build.json` build `2026-12-17 10:18` · `index.html` HN_BUILD/HN_SW 일치 · `tv-ver.json`/`TV_VER` 일치.
- 신규 `tmpwork/test_cancel_btn.py` **48항목 통과 0실패** — `cancelRouteOn`/`cancelRouteOff` 변형, `cancelBtnLabel`·`cancelTimeCellOnly`·`cancelNextVal`, 상세 시트 버튼 위치·문구·onAction 연결, 두 번 탭 흐름(첫 탭 미저장·armed 문구·둘째 탭 저장), 저장 payload(`dispatch` `edit`·`time` 유지·`route` `평동 - 복지관 취소`·`matchTime`/`matchName`), 저장 직후 모델(`cancel=true`·취소선·`취소` 배지), 취소→해제 왕복, 목적지 취소 건 해제, 빈 목적지 `취소`, 시간 칸 취소 안내, 시간 없는 줄, 타이머 해제, 읽기 전용, 서버 실패 되돌림.
- 신규 `tmpwork/test_cancel_btn_extra.py` **25항목 통과 0실패** — 공지 팝업 첫 호출 1회 울림·폴링 6번 추가 없음·`[확인]` 저장 후 조용·새 공지 재울림·배너 먼저 연 경우 1회·09~18시 밖 미룸, TV 고정 운행 12/17(목)·12/21(월) 5줄 전부 표시·오늘 요일만 `배차됨`·다른 요일 `(월,금)`/`(화)`/`(토,일)` 태그·HTML 머리 5·`배차됨` 개수.
- 기존 회귀: `tmpwork/test_cancel.py` **123/123**(T3 고정 운행 상시 표시·S1 sw v71 로 갱신) · `test_cancel_gs.py` 65/65 · `test_res_done.py` 64/64 · `test_reserve_sync.py` 67/67 · `test_ride_stats.py` 전부 통과(sw 버전 검사 최신화) · `test_drv_alias.py` 전부 통과 · `tvcheck_1730_btn.py` 41/41(TV_VER 해시 포함). 인라인 스크립트 2개 파일 모두 `new Function` 구문 검사 통과.

## v77 (2026-12-17 09:1x) — **`취소` 건(시간 칸 `취소` 또는 목적지 칸에 `취소`) — 취소선·`취소` 배지·묶음, 건수·통계·장거리·알림 제외 + 당일 취소 변동 알림** (sw v70 · 화면 2026-12-17 09:38 · TV tv261214-20261217T092600-e5d0ec20d7 · Apps Script 버전 32)
지니(chris @chrischan의 비서) 제보: **오늘(`12/17`) 시트 `3329`호 4~5행(실제 3329 4행 · 3439 17행)에 `박찬영 | 취소 | 평동 - 복지관` 처럼 시간 칸에 `취소`가 입력**됐는데 시간 파싱이 안 돼 앱에서 `시간 없음` 그룹 아래 시간 빈칸으로 `박찬영 평동 → 복지관`으로만 보임. 추가 요청으로 **① 당일 배차가 새로 `취소`로 바뀌면 웹 앱 배너·소리·알림창과 서버 푸시(해당 차량 담당·관리자, 09:00~18:00)도 발송**, 이어서 chris 님 결정으로 **② 취소 입력 방식이 '시간은 그대로 두고 목적지(출발·도착) 칸에 `취소` 입력'도 포함**(예: `09:00 | 평동 - 복지관 취소`, `09:00 | 취소`)으로 넓혀짐.

### 1) 취소 판정 — 앱·TV 같은 규칙 (`index.html` · `tv/index.html`= `tv.html`)
- `isCancelText(s)` — 글자에서 공백을 뺀 뒤 `취소`가 들어가면 취소(`취소` · `취소됨` · `취소(사정)` 등).
- `parseDispatch` — **시간 칸**이 `취소`(`isCancelTime`)면 `item.cancel = true` · `item.time = ''` · `item.ctime`, **목적지(출발/도착) 칸**에 `취소`가 들어가면(`isCancelRoute`) `item.cancel = true` 이되 **시간은 그대로 둔다**(예 `09:05`). 취소 글자를 동승자 이름(`ride`)이나 비고로도 읽지 않는다.
- `routeShow(r)` — 취소 건의 보여 줄 구간: 목적지 칸의 `취소` 표시는 배지가 대신하므로 빼고 구간만 (`평동 - 복지관 취소` → `평동 - 복지관`, `복지관 취소 - 평동` → `복지관 - 평동`, `취소` 한 단어 → 빈칸). 원문 `r.route` 는 시트 수정·매칭용으로 그대로 둔다. `runTimeLabel(r)` — 시간이 있으면 시간(`09:05`), 없으면 취소 건은 `취소`, 아니면 `시간 없음`.
- `sortRuns` — 취소 줄은 그 차량에서 맨 뒤.

### 2) 표시 — 이름 취소선 + `취소` 배지 + 맨 아래 `취소` 묶음
- 앱 `renderBus`/`listRuns`: **시간 값이 있는 취소 건(목적지 칸 `취소`)은 오전/오후 그 시간 자리**에 시간(`09:05`) 그대로 + `class="r cancel"`(이름 가운데 줄 빨간 취소선 + 이름 옆 빨간/주황 `취소` 배지 `.cxb`, 구간은 `routeShow`), 시간 칸이 `취소`인 건은 오전 → 오후 → 시간 없음 → **취소**(pmFirst 오후 우선일 때도 맨 아래) `취소` 칸막이(`.sep.sep-cancel`) 아래에 시간 빈칸으로. 두 경우 모두 배지 옆에 `취소` 글자가 중복되지 않게 구간에서 뺀다.
- 차량 하나를 고른 아침 시트 순서에서도 취소 줄만 맨 아래 `취소` 묶음으로 내린다. 하루가 취소 건뿐이어도 '배차 없음'이 아니라 `취소` 묶음을 그린다(`dayCancelCount`).
- TV `drawCols`/`runHtml`: 시간 값이 있는 취소 건은 그 시간의 오전/오후 자리에 `class="run cancel"`(시간 그대로 · 이름 취소선 `.nn` · `취소` 배지 `.cxb` · 구간 `routeShow`) — `지금`·`다음` 강조와 다음 배차 기준(`upAll`)에서는 뺀다. 시간 칸이 `취소`인 건은 차량 칸 맨 아래 `.sec.cancel[data-sec="cx"]`(취소) 머리글 아래 `class="run cancel"`(시간 빈칸). 차량 머리·요약 pill 건수도 취소 건 제외.

### 3) 집계·통계·알림에서 제외
- 앱: `dayCounts`(전체/차량별 세그먼트 건수) · `d.total`(빌드/편집 반영) · `admNumsHtml`(오늘 요약·남은 건수) · `vehSummary` — 취소 건 빼고 센다. `nowKeys`('지금') · `longRunHit`/`longQueue`(장거리 순번) · `fareMarks`(수급자 회차) · `buildRideIndex`(이용 횟수) · `favPlaces` · `fixPlan`(고정 운행 보충에서 취소 줄은 이미 처리된 줄로) 도 취소 건 제외.
- 앱 상세/전화/수정 창: 시간 자리에 `runTimeLabel`(시간 있는 취소는 시간, 시간 칸 취소는 `취소`), 상세 이름 취소선·구간은 `routeShow`. **취소 건을 고쳐 저장해도 시트의 취소 표시를 지우지 않는다**(시간 칸 취소는 `EDIT.cancelRaw` 로 `취소` 유지, 목적지 칸 취소는 원문 구간이 그대로 저장됨 — `applyVals` 도 시간 칸·목적지 칸의 `취소` 를 다시 취소 건으로 읽음). `overlapRun`(시간 겹침 경고)에서도 취소 건 제외.
- 서버: `isCancelText` — `statSnapFromGrid`(스냅샷·`adminMonth/Year/Stats`·`rideStats_`·`adminSearch`) · `longTailTripsOf_`(장거리 3건) · `gridRunCount_` 에서 **시간 칸 또는 목적지 칸이 취소인 줄**을 제외. `pushEntriesFromGrid_` 는 취소 줄을 `cancel:true` 로 뽑고(시간 칸 취소면 `time:''`, 목적지 칸 취소면 `time` 유지), 키·기준선의 시간 표시는 `취소`(시간 칸) / `취소@09:05`(목적지 칸, `pushCancelTag_`) — 같은 이름 여러 줄도 그 시간만 취소 이벤트가 된다. `cxRoute`/sw `cxBody` 는 목적지 칸의 `취소` 글자를 빼고 구간만 보여 준다.

### 4) 당일 취소 변동 알림
- **앱** (`sndCheck`): 오늘 배차 지문(`차량|시간|이름`) 기준선과 비교해 **기존 배차 줄의 시간 칸이 새로 `취소`로 바뀐 것만** 취소 알림. 이미 `취소` 상태이던 줄·처음부터 취소였던 줄·앱을 열 때는 울리지 않는다. 단건 제목 `[3329] 박찬영 취소` · 본문 `평동 → 복지관 배차가 취소되었습니다`(여러 건이면 `배차 N건 취소` 묶음). 새 배차 알림과 같은 방식으로 소리(`sndPlay`) + 맨 위 배너(`sndBanner`) + 알림창 기록(`sndNotify(..., 'cancel')`, tag `hn-puls-cancel-`), 09:00~18:00 만. 네이티브 앱에서는 배너만(소리·알림창은 백그라운드 서비스 몫).
- **서버** (`apps-script.gs` · 편집기 `PushCore.gs`/`PushTrigger.gs`): `push.snap.v1` 기준선(`list:[{v,t,n,k}]`, 취소 줄은 `t:'취소'`/`'취소@HH:MM'`)과 비교해 `pushScan_` 이 **시간 칸 또는 목적지 칸이 새로 취소된 기존 배차만** `kind:'cancel'` 이벤트로 큐에 넣는다(`cancel` 건수 반환). `pushOnChange`·`pushTick` 이 `r.cancel` 도 보고 `pushFlush_`. 대상은 그 차량 담당 직책 + `adm` 구독(관리자) — `pushPullFor_`/`pushPendingFor_` 에 취소는 관리자도 허용. `pushMessage_`/`sw.js pushText` 문구 `[3329] 박찬영 취소` · `평동 → 복지관 배차가 취소되었습니다`, sw 알림 tag `hn-puls-cancel-`. 이미 취소였던 건은 기준선에 `t:'취소'` 로 남아 다시 울리지 않는다.
- `sw.js` CACHE `hn-puls-shell-v70` · `build.json` build `2026-12-17 09:38` · `index.html` HN_BUILD/HN_SW · TV_VER/tv-ver.json `tv261214-20261217T092600-e5d0ec20d7` 갱신. `tools/part5.gs` · `tools/parts/push_*.gs` 도 새 `apps-script.gs` 와 맞춤.

### 5) 검증
- `python3 tmpwork/test_cancel.py` **123항목 통과 0실패** — 실제 12/17 시트(3329 4행 · 3439 17행 취소)로 파싱(`취소`/`취소됨`/`취소(사정)`/`취소선` · `9:05`·동승자 `김동호` 아님), 정렬·`취소` 묶음·배지·취소선 CSS·시간 빈칸, `d.total=5`·차량별 2/1/2, `dayCounts`·`dayCancelCount`, 취소뿐인 날, `fareMarks`·`longRunHit`·`longQueue`·`buildRideIndex` 제외, 취소 알림 단건/묶음/중복 없음/기준선/09~18시 밖/일반 새 배차 회귀 없음, 편집 창 `cancelRaw`, TV `dayRuns`·요약 pill·`drawCols` 취소 구역·`run cancel`·`cxb`·머리 건수, `sw.js pushText` 취소 문구 + **목적지 칸 `취소`**(평동 - 복지관 취소 → 시간 09:05 유지·구간 평동 → 복지관, `취소` 한 단어 → 배지·구간 빈칸, 변형 `취소됨`/`복지관 취소 - 평동`, 목적지 취소 2건도 d.total·dayCounts·지금·회차·장거리 제외, 오전/오후 제자리 표시·시간 있는 취소 1개 + 시간 칸 취소 1개 혼합 날 TV, `applyVals` 목적지 취소 → cancel·되돌리면 해제, 목적지 칸만 바뀐 취소 변동 알림·중복 없음·구간 없는 본문).
- `python3 tmpwork/test_cancel_gs.py` **65항목 통과 0실패** — `isCancelText`, `pushEntriesFromGrid_`(시간 칸 취소 `3329|취소|…`, 목적지 칸 취소 `3329|취소@09:05|…` · 시간 유지), `statSnapFromGrid`(취소 2줄 빼고 5줄 · `취소 9:05` · 목적지 취소 둘 다 제외), `longTailTripsOf_`(목적지 취소 장거리 줄 제외)·`rideStatsFromGrid_` 제외, `pushScan_`/`pushOnChange` 취소 2건 감지·재스캔 중복 없음·큐 `K:'cancel'`, 구독별 대상(대리 3329만 · 김주임 3439만 · 팀장 5988 없음 · 관리자 둘 다), `pushPullFor_` 제목/본문, 처음부터 취소인 새 줄 무알림, 일반 새 배차 추가 회귀 없음, 추가된 줄이 나중에 취소로 바뀌면 취소 1건, `pushTick` 감지+발송, `applyDispatch edit` 시간 칸 `취소` 유지, **목적지 칸만 취소로 바뀐 변동 1건·기준선 `취소@13:05`·되돌림/재취소·같은 이름 두 줄 중 한 줄만 취소 시 그 시간만 이벤트·구간에서 취소 글자 뺀 본문**.
- 기존 회귀: `test_res_done.py` 64/64 · `test_reserve_sync.py` 67/67 · `test_drv_alias.py` 전부 통과 · TV `tvcheck_1730.py` 41/41 통과(버전 해시 포함).
- 참고: `test_long_queue.py`·`test_snd_delivery.py` 는 어제 이후 바뀐 코드(resDoneAt·mp3 재생)를 아직 모르는 옛 테스트라 origin/main 에서도 같은 곳에서 실패한다. 저장소 `tools/gstest.py` 는 `tools/fixtures/*.csv` 가 저장소에 없어 돌지 않는다(같은 사정).

### 7) 요일별 왕복 고정 운행 자동 연동 (지니 추가 요청 — 일반 패턴)
- 시트 전달사항 O~R열의 `(월,금) 박일수 10시,15:40 화산 월호-우리병원` 같은 줄을 **하드코딩 없이 일반 패턴**으로 읽는다.
  - `parseFixedRun`(앱 `index.html` · TV `tv/index.html`) · `fixedRunParse_`(서버): 요일 괄호 `(월,금)`·`(화,목)`·`(월,수,금)`·`(매일)`·`(월~금)` → 매주 그 요일만. 시각 `10시`·`15:40`·`오전/오후 13:05` — **시각 2개(왕복)면 두 번째 시각은 구간 출발↔도착 반전**(`fixedReverseRoute`: `A - B`·`A-B`·`A→B`·`A~B` → `B - A` → 예: `10:00 화산 월호 → 우리병원` / `15:40 우리병원 → 화산 월호`). 시각 1개·3개 이상은 반전 없이 그대로, 괄호로 시작하지 않으면 고정 운행 아님.
  - `f.runs = [{time, route}]` — 앱·TV `fixedMissing`(빠진 고정 운행) · `fixPlan`(관리자 '고정 운행 불러오기') 이 시각마다 반짐 구간까지 쓴다. **시트 본문에 같은 이름·시간이 이미 있으면 중복으로 넣지 않는다**(`fixedMissing` 0건 / `fixPlan` skip / TV·앱 `배차됨`).
  - TV `reserveModel`/`reserveHtml` 고정 운행 칸: 한 줄에 시각을 몰아 넣지 않고 **시각마다 한 줄**로 시간·이름·구간(반전 포함) 표시, `fixedRunDone` 으로 그 시각만 `배차됨`.
  - 앱 예약 탭 `renderRes`: `fixedTodayList(날짜)` 로 그 날 지정 요일 고정 운행을 `고정 운행` 칸(.fxs/.fxr)에 시간·이름·구간(→)·`배차됨` 배지로 표시.
  - 서버: `fixedRunParse_`·`fixedRunEntries_`·`fixedLinesFromGrid_` 추가, `reserveNoteParse_` 가 고정 운행 줄을 예약으로 옮기지 않음(예약현황 연동 제외). `sheetAdd` 는 원본 탭을 복사해 O~R열 고정 운행 줄이 새 날짜 탭에도 그대로 따라가고 `clearDispatchValues_` 는 B~M열(배차 칸)만 지워 O~R열을 건드리지 않는다(확인).
  - 실제 12/17 시트에 이미 `(월,금) 박일수 10시,15:40 화산 월호-우리병원`(O열 4행) · `(매일) 박찬영 오후 13:05 복지관 - 집`(O열 5행)이 있음을 xlsx 내려받기로 확인 — 12/17(목)은 매일 줄만, 12/21(월)은 박일수 왕복 2건 + 반전 구간으로 뜬다.
  - 테스트: `test_cancel.py` [F1]/[T3] (앱·TV 파싱 변형 6종 · 반전 · fixedMissing/fixPlan 중복 제외 · TV reserveModel/reserveHtml 고정 운행 칸 · 앱 예약 탭 렌더), `test_cancel_gs.py` [G6] (서버 파서·fixedRunEntries_·fixedLinesFromGrid_ 12/17 O열 2줄·reserveNoteParse_ null/일반 예약 유지).

### 8) `reserveSyncNotes_` 파서 버그 2건 + 예약현황 14·16행 정정 (지니 요청)
- 시트 12/17 O열 10행 `1/6(수) 08:00은광학교 14:00목포평화광장-해남` → 예약현황 14행이 `['2027-01-06','관내','','(수(','','','미정','','예약']` 로 깨져 있었고, 9행 `12/18(금) 전예은,김성님 14:00은광학교-해남우리병원` → 16행이 `이용자 '전예은' · 출발 ',김성님 은광학교'` 로 잘려 있었다.
- `reserveNoteParse_`(apps-script.gs, Admin.gs) 를 **시간 기준점 파서**로 다시 씀: ① 날짜(`M/D` + 선택 `(요일)`) 먼저 떼고 ② `HH:MM`·`N시` 위치를 기준점(오전/오후 포함)으로 잡고 ③ 시간 앞쪽에서 이름(동승자 `전예은,김성님`·`홍길동·김철수` 는 쉼표/가운뎃점 그대로 한 덩어리) 또는 이름이 없으면 첫 시간 뒤 기관·첫 장소명을 이용자·출발로, 시간 뒤쪽에서 `출발-도착`(→·~·- 모두) 과 `(재가)`·`(수급자)` 꼬리 괄호 비고를 읽는다. 띄어쓰기가 빠져도(`08:00은광학교 14:00목포평화광장-해남`) 같게 읽는다. 둘째 시각 이하 글자는 비고로(`14:00 목포평화광장-해남`), 기존 `13:30 15:30 북일 - 해남 터미널` 꼴은 예전처럼 `시간 15:30`.
  - 결과: 14행 → `['2027-01-06','장거리','08:00','은광학교','은광학교','목포평화광장→해남','미정','14:00 목포평화광장-해남','예약']`(목포가 있어 구분은 장거리), 16행 → `['2026-12-18','관내','14:00','전예은,김성님','은광학교','해남우리병원','미정','','예약']`.
- `reserveSyncNotes_` 에 **기존 줄 정정**(`reserveRowFixable_`·`corrected`): 예전 파서가 깨뜨려 넣은 같은 예약 줄(① 첫 동승자만 잘린 이름 + 같은 시간·도착 또는 출발 칸이 `,이름 …` 으로 깨진 줄 ② 이름에 괄호가 섞이고 시간·출발·도착이 빈 줄)을 찾으면 새 줄을 붙이지 않고 그 행 1~8열을 새 파싱 결과로 `setValues` 로 고친다(9열 상태는 유지). 이미 정상인 줄(같은 이름·시간)과 시트에 직접 고친 차량(예: 3329)은 그대로 둔다. `reserveSyncNow()` 실행 시 이 정정까지 함께 돈다(활동기록에 `N건 정정`).
- 테스트: `test_cancel_gs.py` [G7] (기존 줄 회귀 · 동승자 복수 · 이름 없는 시간 먼저 · 띄어쓰기 변형 · 가운뎃점 · `시간 15:30` · 차량 메모/고정 운행/괄호 비고), [G8] (예약현황 14·15·16행 모의 시트로 `reserveSyncNotes_` → corrected 2 · added 0 · 14행·16행 내용 · 15행 3329 유지 · 행 수 그대로 · 재실행 시 0).

### 9) 연락처 `배차 기록` 전체 이력 (지니 요청)
- 서버 `rideStats_` 응답 사람마다 `history`(전체 배차 기록 — 최신 날짜·늦은 시간순)를 더했다(`recent` 최대 5건은 예전 화면 호환용으로 그대로). 숨긴 날짜 탭·스냅샷까지 포함해 `totalCount` 와 같은 수만큼 내려온다.
- 앱 `buildRideIndex`: 서버 `history` 를 우선 읽어 5건 제한을 없앴다(보이는 탭의 새 배차는 지금처럼 중복 키로 합산). 연락처 검색 `renderTel` 의 `배차 기록 N` 은 보이는 날짜 탭 기록 + 숨긴 날짜·스냅샷 기록(`M.recent`)을 중복 없이 합쳐 최신순으로 **40건 제한 없이 전부** 표시하고, 목록은 `.gcard.runhist`(최대 높이 `min(52vh,26rem)`·세로 스크롤)로 감싼다. 연락처 상세 `openContact` 도 `최근 배차 5건` → `배차 기록 N건` 으로 전체를 `#c_runs.runhist` 에 보여 준다.
- 테스트: `test_cancel.py` [H1] (8회 전체 8건 최신순 · 숨긴 12/14·스냅샷 12/10 포함 · 보이는 탭 기록과 중복 없음 · 렌더 8개·최신순 · runhist 스크롤 CSS · 상세 전체 표시), `test_ride_stats.py` 서버 `history` 8건 검증 추가.

### 6) 배포 (2026-12-17)
- `hn-puls/hn-puls.github.io` `main` 커밋: `e26c9e1`(1차 시간 칸 취소·sw v67) → `507261d`(2차 목적지 칸 취소 확대·v68) → `0926d3a`(3차 요일별 왕복 고정 운행·v69) → `5bda354`(4차 reserveSyncNotes_ 파서·예약현황 정정·연락처 전체 배차 기록·v70) → `3408dff`·`(정리)`(배포 조각 제거).
- 라이브 확인(캐시 무시·curl): `https://hn-puls.github.io/` 200(`build.json` build `2026-12-17 09:38` · sw `hn-puls-shell-v70` · HN_BUILD/HN_SW 일치 · 라이브 index.html 이 커밋 blob 과 같은 sha1), `/build.json` 200, `/tv-ver.json` 200 `{"v":"tv261214-20261217T092600-e5d0ec20d7"}`, `/sw.js` 200 `hn-puls-shell-v70`, `/tv.html`·`/tv/` 200 `TV_VER tv261214-20261217T092600-e5d0ec20d7`.
- Apps Script 프로젝트 `19kE6WS7S35IMS3nooiJShgU8aACwXf_xyZQo6Y3YjUI3nxcbxa8cz62K` — 편집기 7파일(Code·Calendar·Admin·More·PushCrypto·PushCore·PushTrigger)에 붙임 조각(p01~p14)으로 반영·저장, `new Function` 구문 검사 전 파일 통과.
  - **버전 32** 9:47 배포(같은 배포 ID `AKfycbzMhKyEzeuYJpu70SenI-mjHNSgLmoZ4LTuYTBwnlUF9Wv9Lms8t3VTYFhEAUKOTK1r`·웹앱 URL 유지). 직후 `reserveSyncNow` 실행에서 `FIXED_RUN_RE_ is not defined`(Admin.gs 에 고정 운행 파서 블록이 빠짐) 발견 → Admin.gs 에 p14(고정 운행 파서 블록) 추가·저장 후 **버전 33**(9:52) 긴급 보완 배포. 웹앱 URL·배포 ID·트리거 그대로.
  - 트리거 확인: `pushTick`(시간 기반, 최종 9:53:30, 오류율 0%) · `pushOnChange`(스프레드시트 변경 시, 최종 9:21:23, 오류율 0%) 유지. 웹앱 `?action=push_key` HTTP 200 `{ok:true,key:…}` · `?action=ride_stats` 무인증 200 `{ok:false,error:"unauthorized"}`.
  - `reserveSyncNow` 실행(9:53, 버전 33) → 예약현황 14·16행 **실제 정정 완료**(gviz·xlsx 재확인, 총 16줄 그대로):
    - 14행 → `2027-01-06 | 장거리 | 8:00 | 은광학교 | 은광학교 | 목포평화광장→해남 | 미정 | 14:00 목포평화광장-해남 | 예약` (목적지에 목포가 있어 구분 장거리로 바뀜, 시간 칸은 시트 서식 h:mm 이라 8:00 로 저장)
    - 16행 → `2026-12-18 | 관내 | 14:00 | 전예은,김성님 | 은광학교 | 해남우리병원 | 미정 | (비고 없음) | 예약`
    - 15행(송철섭·차량 3329) 등 정상 줄·차량 값은 그대로.

## v76 (2026-12-16 22:4x) — **예약 일시 1시간(60분) 지나면 `예약완료` 표시 · 장거리 순번·'앞으로' 카운트에서 제외** (sw v66 · 화면 2026-12-16 22:42)
사용자 제보(스크린샷 22:37): 오늘(12/16) 밤인데 예약 탭에 `오늘 12/16 (수) 12:30 김정남`(장거리)이 **`3439 예정`**, `13:30 김광준`(관내)이 **`미정`** 으로 남아 있음. 실제로 김정남 건은 5988(김팀장)이 12:00 해남-광주조대병원으로 다녀옴.

### 1) 고친 것 (`index.html`)
- `resDoneAt(r, todayIso, nowMin)` + `RES_DONE_MIN = 60` — 예약 날짜+시간으로부터 60분이 지나면 완료. 분 단위로 계산해 자정을 넘긴 어제 23:30 예약(오늘 00:30 완료)도 정확. 시간 칸이 비면 지난 날짜만 완료.
- `resCard`: 60분 지난 예약은(취소가 아니면) 상태 배지를 **`예약완료`**(초록 `rst ok` 배지, 카드 `done` 테두리)로 바꾸고, **`○○ 예정`·`미정`을 붙이지 않는다.** 이미 기록된 실제 차량(`배차완료` 행의 차량 번호)은 그대로 보여 주고, `취소` 행은 시간이 지나도 `취소` 그대로.
  - 예: 김정남(미정·예약) → `예약완료` 만, 김광준(관내 미정) → `예약완료` 만.
- `longPlanMap(list, days, todayIso, nowMin)`: 1시간 지난 예약은 순번에서 빼서 뒤 예약의 예정 차량이 밀리지 않게 함. `longQueue` 는 손대지 않았다 — 원래 예약이 아니라 날짜 탭의 **실제 장거리 운행 이력**(12/16 5988 김정남 12:00 해남-광주조대병원)만 보므로 완료 예약과 충돌이 없다. (앱은 서버 `longTail` 값을 순번 계산에 쓰지 않는다 — `longTailSync_` 는 시트 O~R 메모 `M.D-차량번호` 3건 갱신 전용.)
- `renderRes`: `앞으로 N건 · 장거리 N건` 에서 1시간 지난 오늘 예약 제외. 22:39 기준 앞으로 11건 · 장거리 10건. 오늘 완료 예약은 목록에 `예약완료` 로 남는다(지난 날짜만 기본 숨김 그대로).
- 이미 앱에서 `배차로 넣기` 한 행(`차량=5988`, `상태=배차완료`)과의 관계: 60분 전에는 `배차완료`+차량, 60분 뒤에는 `예약완료`+실제 차량(예정 아님), 순번 계산에서는 원래대로 제외.

### 2) 결과 — 사용자 확인 사항
- 12/16 김정남이 순번에서 빠지고 12/16 실제 5988 운행이 이력으로 남아(12/14 3439 이력과 함께면 큐 `[3329,3439,5988]`) → 12/18(금) `3329 박대리 연차` 스킵 → **12/18 김일호 `3439 예정`** · 12/21 08:30 김세진 `3329 예정`.

### 3) 검증
- 단위 시험 **64항목 통과 0실패** (`/workspace/tmpwork/test_res_done.py`, 실데이터 `/workspace/tmpwork/res_done_data` 22:4x KST gviz CSV):
  - 12:30 예약 — 13:29(+59분) 아직 아님 / 13:30(+60분) `예약완료` 전환. 자정 넘김 23:30→00:29 거짓·00:30 참.
  - 13:29: 김정남 `3439 예정`·김일호 `5988 예정`(기존) → 13:30: 김정남 순번 제외·`예약완료`, 김일호 `3439 예정` · 22:39: 김정남·김광준 카드 `예약완료`, `예정`/`미정` 없음, 김일호 `3439 예정`.
  - 이력(12/14 3439) 포함·미포함 모두 12/18 김일호 `3439 예정`, `longQueue` 는 12/16 실제 5988 운행 그대로 반영.
  - 카운트: 22:39 `앞으로 11건 · 장거리 10건`, 13:29 `13·11`, 13:30 `12·10`. 배차완료(과거→`예약완료`+5988, 미래→`배차완료`+3329)·취소(`취소`) 행 충돌 없음.
- `index.html` 스크립트 구문 확인(core 실행 OK, app 은 `document` 없음 ReferenceError 전까지 구문 OK).

### 4) 배포
- 커밋 `7fa402f` — `index.html` · `sw.js`(`hn-puls-shell-v66`) · `build.json`(2026-12-16 22:42), `main` 푸시 완료.
- 라이브 확인: `https://hn-puls.github.io/` HTTP 200 · `index.html` 에 `RES_DONE_MIN = 60`·`HN_BUILD '2026-12-16 22:42'`·`HN_SW 'hn-puls-shell-v66'` 반영, 라이브 파일 sha256 이 커밋 blob 과 일치(`90834f9b…`), `build.json`·`sw.js` v66 확인.

## v75 (2026-12-16 21:3x) — **날짜 탭 O~R열에 새로 적은 예약이 앱 예약 탭에 안 뜨던 문제 · O~R열 장거리 3건 자동 갱신** (Apps Script v22-2026-12-16e · 배포 버전 31)
지니(chris @chrischan의 비서) 제보: **"12-16 탭 O~R열 9·22행에 새로 적힌 `12/18(금) 송철섭 09:40 현산 - 우리병원 (재가)` · `1/4(월) 김계선 10:00 해남 - 광주시립요양원` 이 앱 예약 탭에 없다"**

### 1) 원인 — 예약현황은 처음 만들 때 한 번만 전달사항을 옮겼다
- 앱 `예약` 탭은 `예약현황` 탭만 읽는다(`index.html` parseReserve · kind `reserve`). 날짜 탭 O~R열을 앱이 직접 읽는 길은 없다.
- `예약현황` 은 `reserveSheet_` → `reserveSeed_` 로 **탭을 처음 만들 때 한 번**만 날짜 탭 글을 옮겼고, 그 뒤에 전달사항에 새로 적은 줄은 아무도 옮기지 않았다(읽기 `GET ?action=reserve` → `reserveLoad` 는 예약현황만 그대로 돌려줬다). 그래서 나중에 적은 예약은 앱에 영영 나타나지 않았다.
- 실제 시트 대조: `12/17` O10 `12/18(금) 송철섭 …`, O22 `1/4(월) 김계선 …` 가 있는데 `예약현황` 에는 12/18 김일호만, 1/4 은 아예 없었다.
- 함께 발견: `예약현황` 2행 `김석 9:00 해남평동-광주전대병원` 은 **날짜 칸이 비어** 앱에 안 뜨고 있었다(원문 `1/20(수) 김석09:00 …`).

### 2) 고친 것 — 읽을 때·시트를 고칠 때마다 O~R열을 따라간다 (`apps-script.gs`)
- `reserveSyncNotes_` — 최근 21일 날짜 탭(숨긴 탭 포함) O~R열을 훑어 `예약현황` 에 없는 줄만 덧붙인다. 원래 전달사항 글은 지우지 않는다. 한 번에 20건까지, 2분 캐시, 스크립트 잠금.
- 부르는 곳: `reserveLoad`(앱이 예약 탭을 열 때) · `pushOnChange`(시트를 고치는 그 순간) · `reserveSyncNow(actor)`(관리자·편집기에서 즉시).
- 중복 판정: 같은 날짜·이름에 **시간이 같거나 출발·도착이 같으면** 그 줄 → 사람이 앱에서 고친 값(`1/14 양기호 11:00`, `1/11 가예약`)을 덮어쓰지 않는다.
- 앱에서 지운 예약이 되살아나지 않게 연동한 줄(`날짜|이름|시간`)을 `reserve.seen.v1` 에 적어 둔다(21일 지난 줄·150건 초과분은 버림).
- 날짜가 비어 앱에 안 뜨던 줄은 원문 날짜로 채운다(김석 → 2027-01-20).
- `reserveNoteParse_` — 줄 끝 괄호를 비고로 (`우리병원 (재가)` → 도착 우리병원, 비고 재가 · 닫히지 않은 `(재가` 도).
- 연도 넘김은 `inferYearNear` 그대로: `1/4(월)` → 2027-01-04, `12/18(금)` → 2026-12-18 (원문 요일과 일치).

### 3) O~R열 파란 글씨 `M.D-차량번호` — 최근 장거리 3건 자동 갱신
- 지시: **"12/17 시트 16행 파란 줄에서 12.4-3439 를 지우고 12.16-5988 을 넣어라 · 앞으로도 자동으로"** (오늘 5988 김정남 12:00 해남-광주조대병원 실제 장거리)
- 시트 즉시 수정: `12/17` **O16** `12.4-3439/12.10-3329 / 12.14-3439` → `12.10-3329 / 12.14-3439 / 12.16-5988` (값만 썼으므로 파란 글씨 서식 그대로)
- 자동화: `longTailSync_(iso)` — 그 날짜 탭의 칸을 **내용으로 찾아**(`M.D-차량번호` 토큰만으로 된 칸) 가장 최근 앞 날짜 탭의 차량별 운행에서 관외 지명(`longPlaceHit_`)이 있고 `은광` 이 없는 줄이 있으면 `M.D-차량번호` 를 더하고, 오래된 것부터 지워 **항상 최근 3건**만 남긴다(해 넘김 정렬 포함).
- 부르는 곳: `sheetAdd`(새 날짜 시트를 만들 때 그 탭) · `longTailDaily_`(하루 한 번 **내일 탭** — `?action=tabs` 와 `pushTick` 에서 하루 1회 캐시로).

### 4) 검증
- 단위 시험 **67항목 통과 0실패** (`/workspace/tmpwork/test_reserve_sync.py`) — 실제 12-16 · 12/17 · 예약현황 값을 가짜 시트로 올려 `apps-script.gs` 함수를 dukpy 로 실행:
  송철섭(2026-12-18 관내 09:40 현산→우리병원, 비고 재가) · 김계선(2027-01-04 장거리 10:00) · 숨긴 지난 탭(12-10)의 12/20 이몽수 · 오늘 김정남 누락분이 각각 한 줄만 들어가는지, 두 번 읽어도 중복이 없는지,
  앱에서 지운 김계선이 다시 안 돌아오는지, 사람이 고친 1/14 11:00·가예약이 그대로인지, 김석 날짜가 2027-01-20 으로 채워지는지,
  고정운행·연차사항·은광학교·`12.4-3439`·입원 메모는 안 들어가는지, 원문 요일과 날짜가 맞는지.
  장거리 3건: 12.4-3439 가 빠지고 12.16-5988 이 들어가는지 · 은광 통학 제외 · 3건 유지 · 해 넘김 정렬(12.30 이 1.2 앞) · 칸 없는 탭은 그대로 · 일일 자동이 내일 탭을 고치고 캐시되는지 · 새 시트(`sheetAdd`)가 바로 맞춰지는지.

### 5) 배포 (2026-12-16 21:31 · 버전 31)
- 커밋: `81cb6ec`(본 수정·NOTES) · `05a7a87`(편집 순서 맞춤 + 붙일 조각) — `main` 푸시 완료.
- Apps Script 편집기(7파일: Code·Calendar·Admin·More·PushCrypto·PushCore·PushTrigger)에 **수정 구간만** 붙였다(파일 통째 교체 없음):
  Code.gs — BUILD `16e` 한 줄 교체 + `tabs` 훅 한 줄 · Admin.gs — `sheetAdd` 두 곳에 `longTailSync_` 한 줄씩, 장거리 3건 블록, 괄호→비고 처리, 예약 연동 블록, `reserveLoad` 한 줄 · PushTrigger.gs — `pushOnChange`/`pushTick` 한 줄씩.
  붙일 때는 각 앵커 줄로 가서(Ctrl+G) 그 줄 끝에 붙이는 방식 — 파란 글씨·서식·다른 코드는 건드리지 않았다.
- **배포 관리 → 활성 배포 수정 → 새 버전 → 배포 → 버전 31**(2026. 12. 16. 오후 9:31). 배포 ID·웹앱 URL 그대로(`AKfycbzMhKy…/exec`). 트리거도 그대로: `pushTick`(시간 기반, 21:33:30 정상 실행·오류율 -)·`pushOnChange`(스프레드시트 변경 시).
- 라이브 확인(편집기에서 `reserveSyncNow` 실행 → 21:32:27 완료, 시트 실측):
  `예약현황` 에 **13행 2026-12-18 관내 9:40 송철섭 현산→우리병원 재가** · **15행 2027-01-04 장거리 10:00 김계선 해남→광주시립요양원** · 14행 2026-12-16 김정남(오늘 누락분) 추가, **2행 김석 날짜가 2027-01-20 으로 채워짐**. 기존 줄(1/14 11:00·가예약)은 그대로.
- `12/17` O16 파란 칸: `12.4-3439/12.10-3329 / 12.14-3439` → **`12.10-3329 / 12.14-3439 / 12.16-5988`** (값만 써서 파란 글씨 서식 유지).
  ※ 값을 쓰다가 같은 탭 O17(전달사항 `12/16(수)김정남12:30 해남 - 광주조대병원`)을 한 번 덮어썼고, 바로 원문 그대로 되돌렸다(20:35 스냅샷과 O열 31줄 전수 비교로 확인). 

## v74 (2026-12-16 20:2x) — **관리자용 앱을 따로 하나 더 — 같은 폰에 나란히 2개 설치** (앱 v2.1.7 · versionCode 11 · 갈래 `standard`/`admin`)
사용자 지시: **"관리자모드용으로 어플 하나더깔게해줘"** → 이어서 **"말안해도 매일 같이연동되게해"**

### 1) 만든 것 — 빌드 갈래 두 개
- `android/app/build.gradle.kts`: `flavorDimensions += "edition"` · `productFlavors { standard / admin }`
  - `standard` → `applicationId = "io.github.hn_puls.twa"`, 이름표 `hn-puls` — **기존에 깔린 앱을 덮어쓰는 업데이트**
  - `admin` → `applicationId = "io.github.hn_puls.admin"`, 이름표 `hn-puls 관리자` — **같은 폰에 나란히 설치**
  - 버전은 `defaultConfig` 한 곳(`versionCode 11` / `versionName 2.1.7`)에서 정해지므로 두 APK는 무조건 같은 버전이다
  - 앱 이름은 갈래마다 `resValue("string", "app_name", …)`. `res/values/strings.xml` 의 `app_name` 은 지웠다(중복 리소스가 된다)
- 관리자용 아이콘: `app/src/admin/res/mipmap-*/` — 기존 아이콘 아래에 금색 `관리자` 띠(96px 이상은 글자까지, 48·72px 은 띠만). 홈 화면에서 두 아이콘이 바로 구분된다
- `publishApks`(둘을 함께 저장소 루트로 복사) + `checkApkPair`(패키지·버전 짝 검사, 어긋나면 빌드 실패) + `tools/build-apks.sh`(빌드·검사·단위시험 한 번에)

### 2) 같은 폰에 2개 깔려도 되는 이유 (충돌 점검)
- 하드코딩된 패키지 이름이 없다 — `ctx.packageName`(Notifier 알림음 URI), `packageName`(앱 정보 화면) 만 쓴다 → 패키지마다 자동으로 갈린다
- FileProvider·공유 authority 없음. 알림 채널 ID(`hn_puls_dispatch_v3`)는 앱마다 따로 관리되는 값이라 겹치지 않는다
- 권한·`BOOT_COMPLETED` 리시버·포그라운드 서비스는 각 앱이 자기 것만 받는다
- 서명 키는 기존과 동일(`dispatch`, SHA-256 `32:4F:20:E3:35:A3:91:39:CF:DC:5D:35:F0:F7:80:5D:E9:E3:B4:B4:A6:85:34:B8:68:A5:D1:A7:2E:AB:AA:AC`)

### 3) 검증
- `aapt2 dump badging`
  - 표준: `package: name='io.github.hn_puls.twa' versionCode='11' versionName='2.1.7'` · `application-label:'hn-puls'`
  - 관리자: `package: name='io.github.hn_puls.admin' versionCode='11' versionName='2.1.7'` · `application-label:'hn-puls 관리자'`
- `apksigner verify --print-certs`: 둘 다 통과(v2 서명), 인증서 동일
- 단위 시험: `testStandardReleaseUnitTest` 27개 · `testAdminReleaseUnitTest` 27개 → **0실패**
- **기존 `app.apk` 는 건드리지 않았다.** 새 표준 갈래 빌드와 zip 항목을 비교하면 바뀐 것은 `classes.dex` · `assets/dexopt/baseline.prof` 뿐(앱 이름을 resValue 로 옮기면서 R 상수 번호가 밀린 것) — 화면·동작은 그대로
- 산출물 `admin.apk` 2,251,861 B · sha256 `c1dbf1acf5bd0b1ff8546883039c7ee6fbbebf6fce8153000a024dde855e2bf8`

### 4) 앞으로의 규칙 — **둘은 늘 함께**
**앱을 고칠 때는 `app.apk`(일반용)와 `admin.apk`(관리자용)를 항상 같은 버전으로 함께 빌드해 함께 푸시한다.**
```
tools/build-apks.sh                                   # 두 APK 함께 빌드 → 저장소 루트 (버전 짝 검사 + 단위 시험)
git add app.apk admin.apk android tools README.md NOTES.md
git commit -m "..." && git push
```

## v73 (2026-12-16 17:4x) — **알림음 21~30번이 "여전히 똑같다"던 진짜 이유 — 폰이 옛 화면을 돌고 있었다 · 말소리 녹음 파일** (웹 sw v56)
사용자 지시: **"알림음 체크해봐 21부터30번 소리똑같아"** (v72 배포 4분 뒤)
### 1) 원인 — 두 가지가 겹쳤다
- **(가) 고친 화면이 폰에 닿지 않았다.** v72 푸시 17:05:20 · 라이브 반영 17:05:43 · 사용자 확인 17:09:06(3분 46초 뒤).
  깃허브 페이지는 `index.html` 에 `cache-control: max-age=600` 을 주고(지금도), 앱 WebView 는 `cacheMode=LOAD_DEFAULT`,
  `sw.js` 의 `fetch(req)` 도 그 HTTP 캐시를 그대로 쓴다. 게다가 앱은 화면으로 돌아올 때 페이지를 다시 열지 않는다(`onResume` 은 `HnNativeSync()` 만).
  → 17:09 의 폰은 **수정 전 화면**을 돌리고 있었고, 그 화면은 21~30번 미리듣기에서 멜로디를 하나도 울리지 않고 앱 TTS 만 불렀다.
- **(나) 앱 v2.1.1 의 TTS 가 그 폰에서 실패한다.** 실패하면 `VoiceAlert.fallback` 이 **모든 21~30번을 11번 큰 차임벨**로 대체한다.
  → 화면을 새로 받아도 말소리는 나오지 않고 "띵동"만 났다(사용자가 들은 것). `AndroidManifest.xml` 의 `<queries>`(TTS_SERVICE·삼성·구글)는 v2.1.1 에 이미 들어 있어 그것이 원인은 아니다.
### 2) 고친 것 — (가) 다시는 안 겪게
- `sw.js` v56: 같은 주소 자원을 `fetch(req, {cache:'no-cache'})` 로 — HTTP 캐시(max-age=600)를 믿지 않고 늘 서버에 바뀐 게 있는지 묻는다(안 바뀌면 304).
- `index.html`: `navigator.serviceWorker.register('sw.js', {updateViaCache:'none'})` + `reg.update()`.
- **화면이 스스로 새 판을 확인한다**: 5분마다 · 화면으로 돌아올 때마다 · 앱이 `HnNativeSync()` 를 부를 때(=`onResume`) `build.json` 을 `cache:'no-store'` 로 읽어
  `HN_BUILD` 와 다르면 `location.replace('/?b=<판>')` 로 **저절로 다시 연다**(`?b=` 가 HTTP 캐시를 건너뛰게 한다). 입력 중이면 입력을 마칠 때까지 미루고, 화면을 벗어날 때 바꾼다.
- 설정 맨 아래에 **화면 판**을 표시: `app261216 · sw56 · 화면 2026-12-16 17:20` — 폰이 어느 판인지 바로 알 수 있다.
### 3) 고친 것 — (나) TTS 가 죽어 있어도 21~30번이 서로 다르게
- **앞멜로디를 두 번** 울린 뒤 말소리를 낸다(미리듣기). Web Audio 를 못 만드는 WebView 에서는 같은 멜로디를 **WAV** 로 만들어 `<audio>` 로 울린다(`sndCueWav_`).
  Web Audio 가 만들어져도 잠겨 있어(자동재생 차단) 300ms 뒤에도 소리가 안 나면, 예약한 음을 멈추고 같은 멜로디를 WAV 로 대신 울린다(안전망).
- **말소리 녹음 파일** `snd/v21.mp3`~`snd/v30.mp3` (한국어 음성 6가지, 소리마다 다른 문장·목소리, 총 500KB).
  재생 순서: ①녹음 파일 ②브라우저 `speechSynthesis` ③그 소리의 멜로디 한 번 더. 앱 v2.1.2 미만에서 미리듣기를 누르면 **웹이 녹음 파일로 말하므로 앱을 부르지 않는다**(차임벨 대체가 끼어들지 않는다).
- 설정에 **「음성 알림 진단」** 줄 추가 — 앱이면 `HnNative.voiceStatus()`(기본 엔진·설치 엔진·쓰는 엔진·마지막 오류)를 그대로 보여 준다. 폰에서 TTS 가 왜 실패하는지 확인용.
### 4) 검증
- **dukpy(ES5) 148항목 통과 0실패** (`/workspace/tmpwork/test_snd_delivery.py`): 21~30 멜로디 10개 고유, 1~30 소리 30개 서로 다름,
  앱 2.1.1 → 멜로디 2회 + 앱 호출/클립 재생, 2.1.2·2.1.10·2.2.0 → 앱에 맡김, 음성 합성 없는 WebView → 클립으로 말함, Web Audio 없음 → WAV 로 울림, WAV 10개 서로 다름·실제 소리 남.
- 인라인 스크립트 2개 dukpy 구문 검사 통과. 음성 파일 10개 모두 실제 소리 있음(ffmpeg volumedetect mean −15~−20dB).
### 5) 남은 것
- **실제 알림**(앱을 꺼 둔 때 상시 서비스가 띄우는 알림)은 여전히 앱 v2.1.1 의 TTS 를 타므로, 그 폰에서는 차임벨로 대체된다 → **APK v2.1.2 빌드·설치가 필요**하다(아래 v72 5절과 같은 이유로 이 환경에서는 빌드 불가).

## v72 (2026-12-16 17:xx) — **알림음 21~30번이 다 똑같이 들리던 문제 — 소리마다 고유 앞멜로디** (앱 v2.1.2 소스 · 웹 sw v55)
사용자 지시: **"시각앱에서 21번소리부터 30번까지 소리가 다똑같다"**
### 1) 원인
- 21~30번은 소리가 아니라 **TTS 음성 알림**이었다. 10가지 모두 같은 목소리로 **거의 같은 문장**을 읽고,
  차이는 속도 ±5~18%·높낮이 약간뿐이었다. 폰 스피커로는 이 정도 차이가 구분되지 않는다.
- 21·28·29·30번은 읽는 문장이 **글자까지 동일**했고(25·26·27번도 같은 문장에 속도만 다름), 고유한 앞소리가 없어
  시작이 똑같이 들렸다. `VoiceStyle.kt` 표에서 21·23번은 속도·높낮이가**완전히 같아** 문장 말고는 차이가 없었다.
- 여기에 v2.1.1 이전 문제가 겹치면 음성 엔진 실패 시 21~30번이 **전부 11번 큰 차임벨**로 대체되어 역시 "다 똑같다"가 된다.
### 2) 고친 것 — 소리마다 고유 앞멜로디(`SND_CUE` / `SoundSynth.cueNotes("v21"…"v30")`)
| 번호 | 멜로디 | 말투(속도/높낮이) |
|---|---|---|
| 21 기본 안내 | 따뜻한 2음 상승 (659→880, 0.56초) | 1.00 / 1.00 |
| 22 간단 호출 | 짧고 또렷한 2음 (1175→1568, 0.31초) | 1.15 / 1.15 |
| 23 상세 읽기 | 3음 하행 (1046→880→659, 0.89초) | 0.98 / 1.00 |
| 24 다정한 안내 | 부드러운 5도 (587→880, 0.85초) | 0.95 / 1.25 |
| 25 천천히 또박또박 | 낮고 긴 2음 (523→440, 1.20초) | 0.72 / 0.95 |
| 26 빠르고 경쾌하게 | 빠른 4음 상승 (1318→1568→2093→2637, 0.47초) | 1.45 / 1.20 |
| 27 차분한 낮은 톤 | 낮은 2음 (392→330, 1.00초) | 0.88 / 0.60 |
| 28 띵동 + 음성 | 띵동 (1175→880, 0.71초 — 2번보다 한옥타브 위) | 1.00 / 1.05 |
| 29 2회 반복 안내 | 같은 2음 모티프 두 번 (784·1046 ×2, 0.92초) | 0.92 / 1.00 · 두 번 읽기 |
| 30 긴급 벨 + 음성 | 긴급 벨 (988·1318 ×2, 0.76초) | 1.10 / 1.30 · "확인 필요. " |
- 멜로디 길이만큼 기다렸다가 음성을 시작한다(`sndCueMs` / `runRequest` 의 `Thread.sleep`).
- **음성을 못 쓰는 기기**: 11번 차임벨 하나로 몰지 않고 **그 소리의 멜로디를 두 번** 울린다(`renderVoiceFallback`).
  이제 21~30번 어느 것이든 소리만으로 서로 구분된다.
- 속도·높낮이 폭을 넓혔다(0.72~1.45배 · 0.60~1.30). 표 안에서 속도·높낮이가 같은 짝은 없다.
- 브라우저는 한국어 음성이 여럿이면 **소리마다 다른 목소리**를 골라 읽는다(`sndVoicePick_`).
- 26·27번은 미리듣기 문장도 다르게 두어 말투가 더 드러난다(웹·앱 동일).
### 3) 앱을 새로 깔기 전에도 들리게(웹 우선)
- 앱 화면은 라이브 페이지를 띄운다. 미리듣기는 `HnNative.playPreview()` 로 가므로 앱이 2.1.2 미만이면
  **웹이 그 소리의 멜로디를 먼저 울리고** 멜로디가 끝난 뒤 앱에 음성을 청한다(`sndNativeCues()` 로 `appVersion()` 분기).
  → 새로고침만 해도 21~30번이 서로 다른 소리로 들린다. 앱이 2.1.2 이상이면 웹은 겹쳐 울리지 않고 앱에 맡긴다.
### 4) 검증
- **dukpy(ES5) 실행 검증 84항목 통과 0실패** (`/workspace/tmpwork/test_snd30.py`): 1~30번 합성음을 하나하나 지문으로 비교해 **30가지 모두 다름**(10번은 진동),
  21~30번 멜로디 10개 고유·1~20번과 중복 없음, 멜로디가 먼저 울리고 그 길이만큼 뒤에 음성, 음성 없는 기기에서 멜로디 2회(11번 차임벨과 다름),
  속도·높낮이 폭·같은 짝 없음, 한국어 음성 2개일 때 다른 목소리, 앱 2.1.1→웹 멜로디 후 앱 호출 / 2.1.2·2.1.10·2.2.0→앱에 맡김, 10번 진동·11번 큰 차임벨 회귀.
- **웹·앱 정의 일치 검사 73항목 통과 0실패** (`/workspace/tmpwork/test_snd_parity.py`): 21~30번 멜로디 10개와 속도·높낮이·반복·머리말·미리듣기 문장이 `index.html` 과 `SoundSynth.kt`·`VoiceStyle.kt`·`VoiceText.kt` 에서 **글자 그대로 동일**.
- `index.html` 인라인 스크립트 2개 모두 dukpy 구문 검사 통과, Kotlin 7개 파일 괄호 균형 검사 통과.
- Android 단위 시험(`VoiceTest`)에 `everyVoiceHasOwnCue`·`stylesAreSpreadOut` 추가 — **APK 재빌드 때 함께 돈다**.
### 5) 배포 상태 (중요)
- 웹(`index.html`·`sw.js` v55)는 푸시·라이브 반영.
- 안드로이드 소스는 v2.1.2(`versionCode 6`)로 올려 두었지만 **APK 는 아직 빌드하지 못했다** — 이 런타임에 JDK·안드로이드 SDK·gradle 이 없고,
  무엇보다 **서명 키스토어(`release.keystore`/`HN_KEYSTORE_*`)가 워크스페이스에 없다**(v71 커밋에서 공개 저장소에서 뺀 뒤 이 환경에는 없음).
  서명이 다르면 기존 앱 위에 덮어쓰기 설치가 안 되므로, 키가 있는 환경에서 `./gradlew assembleRelease` 로 빌드해 `app.apk` 를 교체해야 한다.
- 그때까지는 웹이 앞멜로디를 대신 울려 주므로(3절) 사용자 폰에서도 21~30번이 서로 다르게 들린다. 음성 자체의 말투 차이는 새 APK 부터다.

## v71 (2026-12-16 16:5x) — **음성 알림(21~30)이 전부 11번 차임벨로만 나오던 문제 수정 · APK v2.1.1** (앱)
사용자 지시: **"앱에 음성지원 알림음이 하나같이 띵동띵동이냐"**
### 1) 원인
- `VoiceAlert.ensureEngine()`이 `Executors` 워커 스레드에서 `TextToSpeech(app)`를 만들었다 — TTS 서비스 바인딩은 메인 Looper 를 쓰므로 위험하고, 실제로 첫 초기화가 실패했다.
- 더 큰 문제는 `failed = true` — 한 번 실패하면 앱 프로세스가 살아 있는 동안 **영구히** 음성 시도를 포기하고 11번 큰 차임벨만 울렸다. 그래서 21~30번 어느 것을 눌러도 똑같이 띵동띵동이 났다.
- 기기 기본 엔진이 한국어를 못 잡을 때 삼성(`com.samsung.SMT`)·구글(`com.google.android.tts`) 엔진으로 넘어가는 길이 없었고, `Locale.KOREA`(ko-KR)도 시도하지 않았다.
### 2) 고친 것 (`VoiceAlert.kt`)
- TTS 생성은 `Handler(Looper.getMainLooper()).post { }` 로 메인 스레드에서, 워커는 `CountDownLatch` 로만 대기(첫 엔진 10초·다음 엔진 4초·전체 18초). 메인 스레드에서는 기다리지 않는다.
- 영구 잠금 제거 — 기기 기본 → 삼성 → 구글 → 깔린 다른 엔진 순서로 한국어가 걸리는 엔진을 찾고, 못 찾으면 5초 뒤, 읽던 엔진이 죽으면 20초 뒤 다시 시도.
- 언어 `Locale.KOREA` → `Locale.KOREAN` 순서, 걸린 뒤 네트워크 불필요 한국어 음성 선택. `AudioAttributes` USAGE_NOTIFICATION / CONTENT_TYPE_SPEECH + 발화마다 스트림(알림)·볼륨 1.0.
- `onStart` 가 6초 안에 없으면 엔진이 죽은 것으로 보고 새로 열어 다음부터 다시 읽는다(예전엔 이 경우 아무 소리도 안 났다).
- `MainActivity.onCreate`·`DispatchMonitorService.onCreate` 에서 `VoiceAlert.warmUp()` — 앱을 열 때·감시 서비스가 뜰 때 엔진을 미리 준비해 첫 미리듣기부터 바로 읽는다.
- 진단 `VoiceAlert.diagnose(ctx)` + 브릿지 `HnNative.voiceStatus()` (기본 엔진·설치된 엔진·쓰는 엔진·마지막 오류·앱 버전).
- `AndroidManifest.xml` `<queries>` 에 `com.google.android.tts`·`com.samsung.SMT` 추가(Android 11+ 패키지 가시성).
### 3) 빌드·배포
- `versionCode 5 / versionName 2.1.1`, 기존 키로 서명(지문 `32:4F:20:…:AA:AC` 동일 → 덮어쓰기 설치). `app.apk` **1,744,861 B**, sha256 `d67a038fc5ebb62b2dc7b1e0029e0a792483c8d9a04fe96f696a01ad007a6c57`.
- 단위 시험 **20개 통과 0실패**(`ReminderRuleTest` 9 · `VoiceTest` 7 · `ParserSoundTest` 4). 웹·`sw.js`·Apps Script 는 손대지 않았다(v54 그대로).
- 빌드 중 Gradle 데몬이 메모리 부족으로 죽어 `--no-daemon -Dorg.gradle.jvmargs=-Xmx1280m -Dkotlin.compiler.execution.strategy=in-process`로 다시 빌드했다.

## v70 (2026-12-16 15:2x) — **구간별 출발 미리 알림 + 한국어 음성 알림 10가지 · APK v2.1.0** (앱 · sw v54)
사용자 지시: **"읍내 10분전 알림 면단위 20분전알림 / 장거리 해남에서 출발시 15분전 알림 / 장거리 해남에서출발 해서 목적지가 목포 영암이면 50분전 알림 / 광주에서 타서 해남올경우 1시간30분전 알림"** + **"음성알림만 10개만들어봐"**
### 1) 구간별 출발 미리 알림 (`ReminderRule.kt`)
- 배차 한 줄의 구간을 출발/경유/도착으로 나눠 **배차 시각 몇 분 전**에 울릴지 정한다(먼저 맞는 규칙 하나).
  1) 출발지가 광주 → **90분 전** 2) 도착지가 목포·영암(남악·삼호 포함) → **50분 전** 3) 그 밖의 관외·장거리(`LONG_PLACES`) → **15분 전** 4) 해남 13개 면에서 출발 → **20분 전** 5) 나머지 읍내 → **10분 전**
- 실제 시트 구간으로 확인: `주공 2차 - 우체국` 10 · `북일 - 해남 터미널` 20 · `해남 - 광주조대병원` 15 · `해리 주공 - 영암 은광` 50 · `광주 조대병원 - 해남` 90.
- `DispatchMonitorService` 가 30초 감시 때마다 오늘 배차의 `배차시각 − 분` 을 계산해 **[알림시각, 알림시각+15분] 이고 배차 전**이면 헤드업 알림. 알림 제목 `[3329호 10분 전] 09:10 김금숙`, 본문 `주공 2차 → 우체국`. 같은 건은 하루 한 번(`reminded_<날짜>_<배차키>`), 날짜가 바뀌면 옛 기록은 지운다.
- **09:00~18:00 감시 창은 그대로** — 그보다 이른 90분 전 알림(예: 08:10 광주 픽업 → 06:40)은 울리지 않는다.
### 2) 한국어 음성 알림 21~30 (`VoiceAlert.kt`·`VoiceStyles.kt`·`VoiceText.kt`)
- 21 기본 안내 · 22 간단 호출 · 23 상세 읽기 · 24 다정한 안내 · 25 천천히(0.82) · 26 빠르고 경쾌(1.18/1.08) · 27 낮은 톤(0.82) · 28 띵동 차임 + 음성 · 29 2회 반복 · 30 경고 차임 + "확인 필요."
- 안드로이드 `TextToSpeech(Locale.KOREAN)` 로 읽고, 초기화 실패·한국어 엔진 없음이면 **11번 큰 차임벨**로 대체. 알림은 단일 스레드로 하나씩 읽어 겹치지 않는다. 미리듣기(`playPreview(21~30)`)도 같은 말투.
- 웹앱은 `speechSynthesis`(ko-KR)로 rate·pitch·선행 차임(28 딩동·30 경고)·반복을 똑같이 맞췄고, 미지원 브라우저는 11번으로 대체.
### 3) 빌드·배포
- `versionCode 4 / versionName 2.1.0`, 기존 키로 서명(지문 동일 → 덮어쓰기 설치). `app.apk` **1,740,445 B**, sha256 `fc8bf8d1f4602637b21044fbbba9b8fea2aa3bcfea7f7960a4485848d7b2175c`.
- 단위 시험 **20개 통과**(`ReminderRuleTest` 9 · `VoiceTest` 7 · `ParserSoundTest` 4). 웹 `sttest` **1765 통과 0실패**(v69 고정 운행 항목 포함), `parity` 35 통과 0실패.
- `sw.js` **v54**. 설정의 「알림음」에서 1~30번을 고를 수 있다.
- **v69 「고정 운행 불러오기」와 같은 날 겹쳤다** — 그 작업의 소스가 워크스페이스 `standalone/src`에 없어 `index.html`에서 `src/app.js`·`src/shell.html`을 되살려 3-way 병합했다. 그 과정에서 그 기능의 앱 전역 변수 `FIX` 가 시험 도구(`sttest`)의 같은 이름과 부딪혀 **`FXRUN` 으로 이름을 바꿨다**(동작 변화 없음). `src`는 되살린 것으로 갱신해 두었다.

## v69 (2026-12-16 15:2x) — 관리자 모드 **요일별 고정 운행 「한 번에 불러오기」** (앱 · sw v54)
사용자 지시: **"2번 관리자모드에 추가해주ㅜ"** (추천 기능 #2 — 요일별 고정 운행 '한 번에 불러오기')
### 1) 관리자 화면에 새 구역 「고정 운행 불러오기」
- 관리자 메뉴 격자 맨 아래(운영 위)에 한 줄 전체 폭 타일 `고정 운행 불러오기`(`data-act="aseg" data-v="fix"`) 추가 — 관리자(`isAdmin()`)에게만 보인다.
- `fixAdmHtml()` — 날짜 입력(기본값: 배차 탭에서 보던 날짜 `S.date`, 「오늘로」 버튼) + 그 날짜 요일 표시 + 요일에 맞는 고정 운행 미리보기.
  · 고정 운행 줄은 배차 탭 전달사항의 `(월,수,금) 이성근 11시,15:30 황산 옥동 - 우리병원` 같은 줄(`parseFixedRun`)에서 읽는다. `(매일)`·`(월~금)`도 그대로 지원.
  · `fixPlan(iso)` 이 그 날짜 요일(`dow`)에 맞는 줄만 골라 시간마다 펼치고, 그 날 배차표(어느 차량이든)에 같은 시간·이름이 이미 있으면 `이미 있어 건너뜀`으로 분류한다(`fixedMissing` 과 같은 규칙 — 다른 차량·`9:05`↔`09:05` 표기도 중복).
  · 넣을 건마다 차량 칩(3329·5988·3439 …)을 고른다. 지난 날 배차표에서 같은 이름(시간까지 같으면 우선)이 한 대에만 보이면 그 차량을 기본값으로 추천(`fixGuessVeh`), 두 대에 걸쳐 보이거나 없으면 관리자가 고른다.
  · 날짜 탭이 아직 없으면 `관리자 sheet_add`(최근 날짜 탭 복사)로 먼저 만들고 넣는다. 고정 운행 목록은 그 날짜 탭에 없으면 가장 가까운 이전(없으면 다음) 날짜 탭의 전달사항을 기준으로 읽는다.
- `fixLoadRun()` — 「고정 운행 N건 불러오기」 → 기존 `dispatch add` 를 건마다 순서대로 보낸다(Apps Script 변경 없음). 끝나면 `고정 운행 N건 불러왔습니다 · M건 중복 건너뜀`(실패 시 `K건 실패`) 토스트 + 인라인 요약, `refreshTabsThen([탭])`(새 탭이면 `loadAll(true)`)으로 시트 기준으로 다시 맞춘다.
### 2) 검증
- `index.html` core/app 스크립트 dukpy(ES5) 실행 검증 **55 통과 0 실패** — 12/16(수: 박찬영 13:05 이미 3439 → 건너뜀 1)·12/17(목: 1건 추가·3439 추천)·12/18(금: 탭 없음 → sheet_add+3건, 목록 출처 12/17)·시간표기/다른 차량 중복·차량 추천(단일/모호)·차량 미선택 시 버튼 비활성·성공/중복/실패/unauthorized/sent 처리·미리 건너뜀 포함 요약·비관리자 빈 화면·메뉴/섹션 배선.
- Apps Script 는 손대지 않음(기존 `dispatch` add·`admin sheet_add` 그대로). `sw.js` 캐시 `hn-puls-shell-v53` → **v54**.
### 3) 배포
- `hn-puls/hn-puls.github.io` `main` 푸시. 라이브 https://hn-puls.github.io/ 에서 `sw.js` v54·`fx_card`/`fixLoadRun` 반영 확인.

## v68 (2026-12-16 14:4x) — **진짜 안드로이드 네이티브 앱(WebView + 상시 감시 서비스) · APK 교체** (앱 · sw v53)
사용자 지시: **"앱꺼도 알림이랑 알림음 제대로해줘 / 웹브라우져 앱이아니라 / 정말 정식앱처럼 만들어놔"** + 삼성 One UI 헤드업 팝업 사진과 "이와 똑같이 뜨게 해 달라"
### 1) 네이티브 안드로이드 프로젝트 (`android/`, Kotlin + Gradle)
- 기존 설치형 앱과 **같은 패키지 `io.github.hn_puls.twa`·같은 서명 키(지문 `32:4F:20:…:AA:AC`)·versionCode 3 / versionName 2.0.0** — 기존 폰의 앱 위에 바로 덮어쓰기 업데이트된다. minSdk 26 / targetSdk 34 / compileSdk 34.
- `MainActivity`: 전체화면 `WebView`(https://hn-puls.github.io/), DOM Storage·JS·캐시·뒤로가기, `tel:`·지도 등 외부 앱 연결, 당겨서 새로고침. 13+ 첫 실행 때 `POST_NOTIFICATIONS` 시스템 권한 창을 한 번 띄운다.
- `HnNative` JS 브릿지: `isNativeApp()` · `syncAuth(auth, role, soundId, ver)` · `playPreview(soundId)` · `notifStatus()` · `requestNotifPermission()` · `openNotificationSettings()`.
- `DispatchMonitorService` + `BootReceiver`: 로그인돼 있으면 앱을 스와이프로 닫아도 살아 있는 FGS(`FOREGROUND_SERVICE_TYPE_DATA_SYNC`, 상시 알림 채널 `hn_puls_service` IMPORTANCE_MIN "해남시각플러스 · 배차 알림 대기 중"). **한국 시간 09:00~18:00 에만 30초마다** Apps Script GET(`tabs` → 오늘 날짜 탭 `read` CSV → `notice`)을 읽는다. 최초 기동·날짜 변경 첫 읽기는 기준선만 잡고 울리지 않는다.
  - 오늘 배차: 내 직책 차량(`3329`: 관리자·대리 / `5988`: 팀장 / `3439`: 김주임) 새 줄을 건별 고유 notificationId로 알림(웹앱 `sndLine` 과 같은 문구). 공지사항: 직책 무관 모든 계정.
- `SoundSynth`: 웹앱 20가지 알림음을 안드로이드 `AudioTrack` PCM 합성으로 똑같이 재생(1~9 짧은 소리, 10 진동만, 11~20 큰 5초 소리). 벨소리 모드=`AudioManager.ringerMode` NORMAL 이면 고른 소리 / VIBRATE 면 진동 / SILENT 면 무음.
- 알림 채널 `hn_puls_dispatch_v2`: `IMPORTANCE_HIGH`, `NotificationCompat.Builder` PRIORITY_HIGH · CATEGORY_MESSAGE · VISIBILITY_PUBLIC, 진동 패턴, 소리 URI(무음 리소스 — 실제 소리는 AudioTrack 합성) — 삼성 One UI에서 헤드업 팝업이 뜨도록.
### 2) 웹앱 최소 연동 (`src/app.js`, sw v53)
- `hnNative()`·`isNativeApp()`·`hnNativeSync()`·`sndGet()` 추가. `saveAuth`·`startApp`·`sndSet`·`logoutTap`·`authLost` 에서 `HnNative.syncAuth(...)` 호출.
- 네이티브 앱에서는 `permGateCheck`·`permAskable`을 건너뛰고(시스템 권한 창은 MainActivity가 담당), 첫 화면 「배차 알림 켜기」·설정 「배차 알림」 줄이 네이티브 권한 상태를 그대로 보여 주고 `requestNotifPermission()`을 부른다.
- 미리듣기(`sndPreview`/`sndPick`)는 네이티브 `playPreview`로 AudioTrack 합성음을 재생. 앱이 열려 있을 때 배차·공지 알림은 네이티브 서비스가 정식 알림으로 띄우므로 웹쪽 소리·OS알림은 끄고 배너·팝업만 보여 준다(이중 울림 방지).
- `sttest/run.py` 1714 통과 0실패 · `parity.py` 35 통과 0실패.
### 3) 빌드·배포
- GitHub App 토큰에 `workflows` 권한이 없어 `.github/workflows/build-apk.yml` 푸시가 거부됨 → 같은 빌드 설정(JDK 17 · Gradle 8.9 · Android SDK platform 34 · build-tools 34.0.0)으로 로컬 빌드했다. 워크플로 파일은 `work/hn-puls-android/build-apk.yml` 에 남겨 두었다(GitHub 웹에서 `.github/workflows/` 로 올리고 저장소 Secrets 에 `HN_KEYSTORE_B64`·비밀번호를 넣으면 CI로도 돈다). 서명 키스토어는 공개 저장소에 올리지 않고 `work/hn-puls-android/release.keystore` 에만 보관한다.
- `app.apk` **1,729,333 B**, 서명 v2 검증 통과, 인증서 지문 기존과 동일. `javap`식 단위시험 4개(DispatchParser·SoundSynth) 통과.
### 4) 관리자 전용 「📒 오늘 3329호 일지 (.xlsx) 받기」 버튼 (같은 날 추가 요청)
- `renderAdmin()`(=`isAdmin()`일 때만 그려지는 관리자 탭)에 `admLogBtnHtml()` 버튼 추가 — 누르면 `https://drive.google.com/uc?export=download&id=1SMk9eykC6KVqcuWAs_Vdaul2LHen7Oq-` 를 새 창/다운로드로 연다(`target="_blank" rel="noopener"`).
- 일반 직책은 `isAdmin()` 거짓이라 관리자 화면 `innerHTML` 자체가 비고 `admLogBtnHtml()` 도 빈 문자열 — 버튼·주소가 화면에 절대 안 나온다. `sttest` 1725 통과 0실패(관리자 보임·일반 직책 숨김 9항목 추가).

## v67 (2026-12-16 13:1x) — **첫 화면 원버튼 「배차 알림 켜기」** (앱 · sw v51)
사용자 지시: **"그냥 처음화면에 뜨게해줘 버튼하나로 되게"**
### 1) 무엇을 바꿨나
- 설정(⚙️)까지 들어가지 않아도, 로그인하고 처음 보는 **배차 화면 위(긴급 공지 배너 바로 아래)** 에 파란 단추 한 줄 `#noti_bar` → `[🔔 배차 알림 켜기]`(`#noti_bar_btn`, `data-act="notihome"`).
- 단추 하나를 누르면 `notiHomeTap()` 이 **권한 요청 → `pushManager.subscribe`(VAPID) → 서버 `push_sub` 등록**까지 한 번에 끝낸다. 성공하면 단추가 사라지고 `배차 알림을 켰습니다` 토스트. 설정의 「배차 알림」 스위치도 함께 「끄기」로 바뀐다.
- 노출 규칙(`notiHomeSync()`): 아래 중 하나라도 해당하면 **그리지 않는다** — ① 이 기기가 이미 구독 중 ② `/tv` 관제판 ③ 알림 미지원 폰 ④ `Notification.permission === 'denied'` ⑤ 서버 푸시 미준비(`ds.push.cap.v1 !== '1'`) ⑥ **설정에서 직접 끈 기기**.
### 2) 사용자가 직접 끈 기기는 다시 권하지 않는다
- `var LS_PUSH_OFF = 'ds.push.off.v1'` 신설. 설정에서 끄면(`notiOff`) `'1'` 로 남기고, 켜면 지운다.
- `notiAfterGrant()` 는 이 값이 `'1'` 이면 **자동 구독을 건너뛴다**(예전에는 로그인할 때마다 다시 켜 버렸다). 그래서 "껐는데 또 켜져 있음" 이 없다. 켜고 싶으면 설정에서 켜면 된다.
### 3) 로그인 직후 자동 연결(설정 2번 항목)
- `startApp()` 의 `notiCap(cb)` 콜백에서 ① `notiHomeSync()` 로 단추 상태를 정하고 ② 서버 푸시가 준비돼 있으면 `notiAfterGrant(notiHomeSync)` — **권한은 허용됐는데 이 기기 등록만 빠진 경우** 로그인하자마자 스스로 `push_sub` 까지 잇는다. `notiAfterGrant()` 는 `Notification.permission === 'granted'` 일 때만 동작하고, 끝나면 콜백으로 단추를 다시 맞춘다.
- 화면으로 되돌아올 때(`visibilitychange`)도 `notiHomeSync()` — 폰 설정에서 알림을 바꾼 경우를 따라간다.
### 4) 설치형 APK(권한 창이 안 열림)
- `notiOn(reg, done, msgNoWin)` 에 세 번째 인자 추가 — 권한이 `default` 로 돌아오면 `이 앱에서는 알림 창이 안 열립니다 · 크롬에서 열어 주세요` 를 띄운다(설정 스위치는 예전 문구 그대로). 실패해도 단추는 제자리로 돌아와 다시 시도할 수 있다.
- 첫 실행 팝업(`permOk`)이 `default` 로 끝난 기기도 `notiHomeSync()` 로 단추를 남겨 둔다.
### 5) 테스트 (`work/sttest`)
- `run.py` **1677 통과 0실패** (v66 1645 → +32). 61장 신설: 정적 7항목(단추 하나·자리·startApp 배선·직접 끔 기억) + 동작 25항목(미구독 시 보임 / 단추 하나로 구독·push_sub·끝점 / 켜면 사라짐·토스트 / 켜진 기기엔 안 보임 / 직접 끄면 기록·안 보임·자동 연결 안 됨 / denied / 서버 푸시 미준비 / `/tv` / APK default 안내·실패 복구 / 미지원 폰 무해).
- `parity.py` **35 통과 0실패**. TV 화면(`tv.html`)은 `app.js` 를 쓰지 않아 재빌드 없음.
### 6) 배포 · 확인
- `sw.js` 캐시 `hn-puls-shell-v50` → **v51**. `src/build.py` → `index.html` → `work/hn-puls-deploy` 동기화 → `hn-puls/hn-puls.github.io` `main` 푸시 `9d4a1f8`.
- 라이브 https://hn-puls.github.io/ : `sw.js` **`hn-puls-shell-v51`** · `index.html` md5 `8fab9c88831ef5681b0756eb60e7f798`(로컬 빌드와 동일) · `#noti_bar` 5곳 · `notiHomeTap` 2곳.
- 미리보기 렌더(로컬 QtWebEngine)로 라이트·다크 모두 확인: 헤더 바로 아래 파란 단추 한 줄, 벨 아이콘 + 「배차 알림 켜기」.

## v66 (2026-12-16 13:0x) — **첫 실행 알림 허용은 기기마다 한 번만** — 「허용」을 누르면 기억한다 (앱 · sw v50)
사용자 지시: **"최초 한번만 물어보고 허용받으면 유지시켜"**
### 1) 문제
- 설치형 앱(`해남시각플러스` APK = TWA)에서는 `Notification.requestPermission()` 이 시스템 권한 창을 띄우지 못하고 곧바로 `'default'` 를 돌려준다. 권한 값이 `default` 로 남으니, v65 는 세션이 바뀔 때마다(=앱을 완전히 껐다 켤 때마다) 같은 「배차 알림 켜기」 팝업을 다시 띄웠다. 직원들이 앱을 열 때마다 허용을 다시 눌러야 했다.

### 2) 수정 (`work/standalone/src/app.js`)
- `var LS_PERM_OK = 'ds.perm.ok.v1';` — 이 기기에서 「허용」을 누른 사실. `permSolved()` 로 읽는다.
- `permAskable()`: `permSolved()` 면 `false` → 앱을 몇 번을 껐다 켜도 팝업을 다시 띄우지 않는다(같은 `if` 안에서 TV·권한값 검사보다 앞).
- `permOk()` 의 `after()`: **`granted` 든 `default` 든 「허용」을 눌렀으면 `lsSet(LS_PERM_OK, '1')`** 로 남기고 팝업을 닫는다. `granted` 면 `notiAfterGrant()`(푸시 등록), `default` 면 v65 그대로 토스트 한 번(`이 환경에서는 알림 창이 열리지 않습니다 · 크롬에서 열어 주세요`) — 이제 그 토스트도 기기당 한 번만 뜬다(다음부터는 팝업 자체가 없다).
- `perm === 'denied'`(브라우저에서 거절)는 예전처럼 알림 꺼짐 안내 화면으로 막고 **기록하지 않는다**.
- `permNo()`(취소)는 기록하지 않는다 → 앱을 다시 열면 다시 묻는다(사용자 요구 "취소하면 다시 물어보는 구조" 유지).
- 팝업 문구(`#permask_m`)는 그대로 — 무엇을 허용하는지·허용해야 쓸 수 있다는 안내.

### 3) 테스트 (`work/sttest`)
- `run.py` **1645 통과 0실패** (v65 1633 → +12). 60장을 새 규칙으로 다시 씀.
  - `granted` 환경: 허용 클릭 → `ds.perm.ok.v1='1'` · 팝업 닫힘 · 권한 granted.
  - APK(`requestPermission → default`): 허용 클릭 → 팝업 닫힘·막힘 없음·토스트 1회·`permSolved()` · `restart()`(새 세션)에서 **팝업 없음** · 토스트도 다시 안 뜸 · `restartLocked()` 후에도 없음.
  - 취소: 기록 없음(`null`) · `restart()` 에서 다시 팝업 · 막힘 화면의 「알림 허용하기」로 허용하면 기록.
  - `granted` 기기는 기록이 없어도 안 묻는다 · `/tv` 는 `permAskable()===false` 로 안 묻는다 · `denied` 는 막고 기록 없음.
- `parity.py` 35 통과 0실패. TV 화면(`tv.html`)은 `app.js` 를 쓰지 않아 재빌드 없음.

### 4) 배포·확인
- `src/build.py` → `index.html` → `work/hn-puls-deploy` 동기화(`index.html`·`sw.js`) → `hn-puls/hn-puls.github.io` `main` 푸시 `3203a45`.
- 라이브 https://hn-puls.github.io/ : `sw.js` **`hn-puls-shell-v50`** · `index.html` md5 `809ede58626860895ea164d0dad71846`(로컬 빌드와 동일) · `ds.perm.ok.v1` 6곳 · `permSolved()` 반영 확인.
- APK 는 TWA(라이브 주소를 띄움)라 앱 재빌드 없이 다음 실행 때 서비스워커가 v50 으로 갱신되면 적용된다. 이미 v65 에서 한 번 허용을 눌러 둔 기기도, 이번 버전에서 한 번 더 물은 뒤로는 다시 묻지 않는다.

## v65 (2026-12-16 12:4x) — **첫 실행 알림 허용 무한 루프 긴급 수정 + 알림음 11~20(크고 5초) 추가** (앱 · sw v49)
### 1) 긴급 핫픽스 — 설치형 APK(TWA)에서 알림 허용 팝업이 다시 뜨던 무한 루프
- 원인: `Notification.requestPermission()` 이 시스템 창을 못 띄우고 곧바로 `'default'` 를 돌려주면 `permOk()` 의 `after()` 가 `permPaint('permask', true)` 로 팝업을 그 자리에서 다시 띄워 빠져나올 수 없었다.
- 수정: `PERMGATE.asked` 추가 — `permOk()` 에서 `default` 가 돌아오면 `asked = true` · 팝업 닫기(`permPaint('permask', false)`) · `toast('이 환경에서는 알림 창이 열리지 않습니다 · 크롬에서 열어 주세요')`. `permGateCheck()` 맨 앞에 `if (PERMGATE.asked) return 0;` 으로 같은 세션(탭 전환 포함)에서는 다시 띄우지 않는다. **localStorage 에는 기록하지 않아** 앱을 완전히 다시 열면(새 세션) 한 번 더 묻는다.
- 기존 동작 유지: granted → 바로 진입 · denied → 알림 꺼짐 안내로 막음 · 취소 → 막힘 화면 · 이미 granted 인 기기/TV는 안 물음.

### 2) 알림음 10가지 추가 — 11~20번 (크고 5초 정도)
- `SND_LIST` 20개 · `SND_MAX = 20`: 11 큰 차임벨 (5초) · 12 큰 딩동댕 (5초) · 13 맑은 핸드벨 (5초) · 14 경쾌한 팡파레 (5초) · 15 전화 벨소리형 (5초) · 16 비상 호출음 (5초) · 17 마림바 연주 (5초) · 18 오르골 멜로디 (5초) · 19 큰 두드림 (5초) · 20 사이렌 약음 (5초). 1~10번은 그대로.
- Web Audio 합성(외부 파일 없음). 11~20번은 음량 0.45~0.75 · 길이 4.5~5.2초 · `DynamicsCompressorNode`(threshold -18dB · knee 24 · ratio 12 · attack 0.003 · release 0.25)를 한 번만 만들어 거쳐 겹치는 음의 클리핑을 막는다. `sndTone_` 은 `SND.out`(압축기)가 있으면 그쪽으로 연결.
- `src/shell.html` 설정 `#set_snd_sel` 에 11~20 `<option>` 추가(이름은 `SND_LIST` 와 같게 `번호. 이름`).
- `sw.js` 캐시 `hn-puls-shell-v48` → **v49**.

### 3) 테스트
- `sttest/run.py` **1633 통과 0실패** (기존 1617 + 16).
  - 60장: `requestPermission → 'default'` 시 허용 클릭 뒤 팝업 닫힘·막힘 없음·안내 토스트·`PERMGATE.asked`·localStorage 무변경·같은 세션 재확인 시 팝업 없음·`restart()`(새 세션) 시 다시 질문 = 7항목.
  - 59장: 10가지 → 20가지 갱신, FakeAC 에 `stop` 시각·gain peak·`createDynamicsCompressor` 기록 추가해 11~20번의 음 개수·길이(4.5~5.2초)·음량(0.45~0.75)·압축기 경유를 실제 재생으로 검증(9항목 추가). `ds.snd.v1='21'` 로 범위 밖 값 검사 갱신.
- `parity.py` 35 통과 0실패.

### 4) 배포·확인
- `src/build.py` → `index.html` → `work/hn-puls-deploy` 동기화 → `hn-puls/hn-puls.github.io` `main` 푸시.
- 라이브 https://hn-puls.github.io/ : `index.html` md5 로컬과 동일 · `sw.js` `hn-puls-shell-v49` 확인.

## v64 (2026-12-16) — 직책별 차량 알림 · 알림 배너/알림창 · 공지 팝업 · 첫 실행 알림 허용
사용자 지시: **"배차 예약은 3329 는 관리자 또는 대리만, 5988 은 김팀장 계정만, 3439 계정은 김주임만 뜨게"** · **"화면 상단에 먼저 뜨고 알림창에 기록되게 해줘"** · **"공지사항도 팝업 뜨게 해줘"** · **"맨처음 키면 알림켜기 허용/취소 나오게, 취소 누르면 어플 꺼지게, 다시키면 다시 물어보는 구조"**

### 1) 직책별 차량 알림 (서버 + 앱)
- 서버 `PushCrypto/PushCore/PushTrigger`(part5.gs): `PUSH_VEH_RULES` = 3329→관리자·대리 / 5988→팀장 / 3439→김주임. 그 밖의 직책은 알림 없음.
  - 구독 등록 때 `pushAccountOf_(auth)` 로 **직책·관리자 여부를 서버가 적어 둔다**(앱이 보낸 role 은 무시).
  - `pushPendingFor_` 로 **그 차량 담당 기기에만** 빈 페이로드 푸시(`pushFlush_`), `push_pull` 응답도 같은 규칙으로 거른다. 관리자 '알림 시험'은 전 기기.
  - `?action=push_key` 가 로그인 토큰의 **받는 차량 목록(`veh`)** 을 함께 준다(토큰 없으면 `null`).
- 앱: `ds.push.veh.v1` 에 그 목록을 저장해 `sndTodayKeys()` 가 그 차량만 감시(앱 소스에 직책 이름 없음 — 공개 파일 보안 규칙 유지). 목록을 아직 모르면 예전처럼 전 차량.
- 설정 「배차 알림」 안내가 `3329 배차가 추가되면…` / `이 직책은 받는 차량이 없습니다` 로 바뀐다.

### 2) 알림 배너 + 알림창 기록
- 새 배차 감지 시 ① 화면 맨 위 파란 배너 `#sndban` (`[3329호 추가] 14:20 홍길동 · 구교 → 우리병원`, 6초 뒤 사라짐) ② 알림음 ③ `showNotification`.
- `tag: 'hn-puls-add-<시각>-<순번>'` — 건마다 달라 알림창에 쌓인다(예전 고정 tag 는 덮어썼다). `renotify: true`, `vibrate: [200,100,200]`. `sw.js` push 도 같은 규칙, 캐시 `hn-puls-shell-v48`.

### 3) 공지사항 팝업
- 새 공지/바뀐 공지가 오면 **모든 직책** 화면에 모달 `#ntcpop`(「확인」) + 알림음 + `showNotification('📢 공지사항', tag 'hn-puls-notice-…')`.
- 확인하면 `ds.ntc.v1` 에 지문(`올린 시각|내용`)을 적어 같은 공지는 다시 안 뜬다. 내용이 바뀌면 다시 뜬다. 헤더 배너(`.ntc`)를 누르면 다시 열린다(소리 없이).

### 4) 첫 실행 알림 허용 안내
- `Notification.permission === 'default'` 인 기기에서 앱을 열면 `#permask` 팝업(「허용」/「취소」). `/tv` 관제판은 제외, 이미 granted 면 묻지 않는다.
- 허용 → `Notification.requestPermission()` → granted 면 닫고 진입(+ 서버 키가 있으면 `pushManager.subscribe` 까지), denied 면 안내 화면, 다시 default 면 다음에 또 묻는다.
- 취소 → `window.close()` 시도 + 못 닫히면 `#permblock`("알림을 허용해야 사용할 수 있습니다") 으로 앱을 막는다. 권한은 default 로 남아 **앱을 다시 열면 같은 팝업이 다시 뜬다.**

### 5) 테스트 · 배포
- `sttest` **1617 통과 0실패** (직책별 감시·배너·알림창 tag·공지 팝업 12항목·첫 실행 허용 21항목 신설), `parity 35`, `gstest` **439 통과 0실패**(직책별 필터 16항목 + push_key 차량 목록 2항목).
- Apps Script 편집기 저장은 이 실행 환경에서 **또 실패**(3줄 수정 후 저장이 2분 넘게 `프로젝트 저장 중...`). 붙일 파일은 `tools/parts/push_*.gs`(13.0/10.3/8.9KB) + `apps-script.gs`(v22). 사용자 PC에서 붙이면 즉시 배포 가능.

# 🌐 배차 일정표 — 독립 웹앱(GitHub Pages) 작업 기록
## v63 (2026-12-16) — **알림음 10가지 고르기**(앱) + 푸시 스위치는 서버 준비되면 저절로 나타남
사용자 지시: **"니가알아서 정해줘 그리고 선택가능한 소리는 10가지정도로 해줘"** (핸드오프 `🔔 푸시 알림 분할 배포 및 10가지 알림음 추가`).

### 1) 설정에 「알림음」 — 10가지 중 고르기 + 미리듣기
- 설정의 「배차 알림」 바로 아래에 `#set_snd` 줄: `<select id="set_snd_sel">`(10가지) + `미리듣기` 단추(`data-act="snd"`). 고르면 그 자리에서 저장(`ds.snd.v1`)하고 소리를 들려준다.
- 10가지(모두 Web Audio 로 합성 — 오디오 파일 없음): **1. 맑은 차임 · 2. 딩동 2음 · 3. 부드러운 벨 · 4. 경쾌한 3음 · 5. 물방울 · 6. 따뜻한 화음 · 7. 짧은 비프 · 8. 노크 2회 · 9. 상승 멜로디 · 10. 진동만**.
  - 음높이·음 개수·길이로 서로 구분된다(차임 2음·3음 3음·비프 2회 등). `10. 진동만`은 소리 없이 `navigator.vibrate([200,100,200])`.
  - AudioContext 는 처음 울릴 때 한 번만 만들고, 저장된 값이 이상하면 1번으로 연다.
- **언제 울리나**: 앱이 켜져 있을 때 **5초 폴링이 오늘 배차의 새 줄을 알아챈 순간**(=시트에 직접 넣어도, 다른 사람이 넣어도) 고른 소리가 난다. 앱을 열거나 새로고침할 때는 기준선만 잡고 울리지 않는다(이미 온 알림을 두 번 울리지 않게). 앱에서 직접 넣은 건 저장 직후 바로 울린다.
- **한계(사실대로)**: 폰이 완전히 꺼져 있을 때 OS 가 띄우는 알림은 **폰의 알림 설정(소리·진동·무음)** 을 따르며, 웹 표준상 백그라운드 알림에는 앱이 만든 소리를 넣을 수 없다. 즉 이 10가지는 **앱이 켜져 있을 때** 나는 소리다.

### 2) 「배차 알림」 스위치는 서버가 준비된 뒤에만 보인다
- 설정을 열 때 `?action=push_key` 로 서버에 한 번 물어보고, 푸시 모듈이 없는 서버(지금 라이브 v21)면 **알림 줄을 숨긴다**(알림음 줄은 그대로). 서버에 Push.gs 가 올라가면 다음 설정 열기에서 저절로 나타난다 — 앱을 다시 배포할 필요 없다.
- 이유: 서버 없이 스위치만 보이면 `알림 준비가 되지 않았습니다` 로 끝나 직원만 헷갈린다.

### 3) 테스트 — `sttest` **1561 통과 0실패**(59장 신설) · `parity 35`
- 정적: 설정 줄·10개 선택지(번호. 이름)·미리듣기 단추 · 앱 목록과 화면 이름이 같은지 · `AudioContext`/`createOscillator` 사용 · mp3·wav 파일 없음 · `navigator.vibrate([200, 100, 200])`.
- 동작: AudioContext 스텁으로 **10가지 모두 재생 성공** · 1~9번은 소리(진동 아님) · 10번은 소리 0·진동 1회 · 고르면 저장+즉시 재생 · 앱을 다시 열어도 유지 · 이상한 값은 1번 · 오늘 배차에 새 줄이 생기면 1건으로 세고 소리가 남 · 같은 줄로는 다시 울리지 않음 · 앱을 열 때는 기준선만.
- 서버에 푸시가 없으면 알림 줄 숨김 / 있으면 나타남.

### 4) 아직 못 한 것 — Apps Script 편집기 저장
- 서버(Push.gs · v22)는 **여전히 미배포**(라이브 v21 · 버전 24). 편집기에서 저장이 계속 실패한다:
  `프로젝트 저장 중…` → 60~70초 뒤 `문제 발생 / 나중에 다시 시도하세요`(3회) 또는 그대로 멈춤(2회, 10분 이상). **푸시 코드와 무관하게 Code.gs 3줄 수정만으로도 실패**했고, 새 브라우저 세션에서도 같다. 드라이브는 6.48GB/15GB 로 여유가 있다. 원인은 구글 쪽 저장 API 지연 또는 원격 브라우저의 프록시 문제로 보인다.
- 그래서 **프런트엔드만 먼저 배포**했다(알림음은 지금 바로 쓸 수 있다). 서버가 올라가면 알림 스위치가 자동으로 나타난다.

### 5) 다음에 서버를 올릴 때 (편집기에서)
1. `tools/parts/push_crypto.gs`(10,928B) → 새 파일 `PushCrypto.gs`, `push_core.gs`(10,166B) → `PushCore.gs`, `push_trigger.gs`(7,382B) → `PushTrigger.gs` — **하나씩 붙이고 저장**(28KB 한 번에 붙이면 편집기가 멈춘다). 빈 `Push.gs.gs` 는 지운다.
2. Code.gs 3곳: `function doGet(e)` → `function doGetMain(e)` · `var VERSION = 'v22';` · `var BUILD = 'v22-2026-12-16a';`
3. `배포 → 배포 관리 → 수정 → 새 버전`(배포 ID·URL 그대로) → 편집기에서 `pushSetup` 한 번 실행(트리거 설치·VAPID 키 생성).
4. 확인: `curl "<exec>?action=push_key"` 가 키를 돌려주면 성공. 그 뒤 앱 설정에 「배차 알림」이 나타난다.

## v62 (2026-12-16, 미배포 — Apps Script 편집기에서 막힘) — **당일 추가 배차 → 직원 폰 알림 (앱을 꺼 둬도 울린다)**
사용자 지시: **"시각앱에서 당일 추가 예약을 해당 차량에다가 입력 완료하면(구글시트포함) 알림표시와함께 알림움 내줄수 있냐?(진동모드면 진동으로 알림)"**, **"2번인데 앱을꺼도 울리게해줘"**.

### 지금 상태 (2026-12-16 10:3x)
- 앱·서비스워커·Apps Script 코드와 테스트는 **완성**(아래 1~4). VAPID 서명은 실제로 만들어 검증까지 했다.
- **배포만 못 했다** — Apps Script 편집기가 이 프로젝트 크기(4파일 178KB +Push.gs)에서 `프로젝트 저장 중…`이 끝나지 않고 탭이 얼어붙었다(3회, 2026-12-14 `v20` 때와 같은 증상). 라이브는 **그대로 v21(버전 24)** 이고 지금도 정상 동작한다. 프런트엔드도 **일부러 올리지 않았다** — 서버(Push.gs)가 없으면 설정의 🔔 스위치가 "알림 준비가 되지 않았습니다"로 끝나 사용자만 헷갈린다.
- 남은 배포 순서는 아래 `6)` 참고.

### 1) Apps Script v22 — 새 파일 `Push.gs` (`tools/part5.gs`, 28,043B)
- **감지**: 오늘(서울 날짜) 탭의 차량 칸(3329·5988·3439)에서 이름이 있는 줄을 뽑아 `push.snap.v1`(지난 목록)과 비교해 **새로 생긴 줄만** 큐(`push.queue.v1`)에 넣는다. 같은 차량에 같은 이름·시간이 이미 있으면 '수정'으로 보고 울리지 않고, 지우기·과거/미래 날짜는 대상이 아니다.
- **부르는 곳**: ① 앱이 오늘 배차를 넣은 직후 `?action=push_added` ② 구글 시트 직접 편집 → 설치형 onChange 트리거 `pushOnChange` ③ 1분 트리거 `pushTick`(안전망·밀린 알림 발송).
- **발송**: 빈 페이로드 Web Push + VAPID(ES256). Apps Script V8 에 `crypto.subtle` 이 없어 **P-256 ECDSA 서명을 BigInt 순수 JS**로 계산(low-s 정규화). `UrlFetchApp` POST 에 `Authorization: vapid t=…,k=…` · `TTL: 300` · `Urgency: high`. 12초 간격으로 도배 방지, 푸시 서버가 404/410 이면 그 구독을 지운다.
- **폰이 내용 받기**: `?action=push_pull&end=<그 기기 끝점>` — 그 기기가 못 본 알림만 주고 `seen` 을 올린다(20분 지난 알림 제외). 공개키는 `?action=push_key`(토큰 없이).
- **관리자**: `push_setup`(키·트리거·오늘 기준) · `push_test`(설정+시험 발송) · `push_diag`(상태). 개인키는 스크립트 속성에만 있고 응답에 싣지 않는다.
- **요청을 받는 문**: `Push.gs` 끝의 `doGet` 이 push 요청만 먼저 처리하고 나머지는 `doGetMain` 으로 넘긴다 → **Code.gs 는 `function doGet(e)` 를 `function doGetMain(e)` 로 이름만 바꾸면 된다**(+`VERSION` v22·`BUILD` v22-2026-12-16a). Calendar.gs·Admin.gs·More.gs 는 **손대지 않는다**(배포된 파일과 바이트 동일 — `tools/part2~4.gs` 로 확인).

### 2) 앱 — 설정에 「배차 알림」 스위치
- `#set_noti`(켜기/끄기 단추 + 한 줄 상태), 관리자에게만 `#set_noti_test`(알림 시험). `notiSupported/notiTap/notiOn/notiOff/notiSync/notiKey/notiKeyBytes/notiTest/notiAdded/pushGet`.
- 앱 판 `app261215` → **`app261216`**, `sw.js` 캐시 `v46` → **`v47`**.

### 3) 서비스워커 `sw.js`
- `push` → 그 기기 끝점으로 `?action=push_pull` → `pushText()` 가 events 로 글자를 만들고 `showNotification`(`vibrate:[200,100,200]`·`renotify`·`tag:'hn-puls-add'`·앱 아이콘). 서버가 안 되면 「앱을 열어 오늘 배차를 확인하세요」.
- `notificationclick` → 앱 창 포커스.

### 4) 테스트
- `sttest` **1522 통과 0실패**(58장 신설: 스위치·sw.js 정적 검사, 켜기/끄기 흐름, 12시간 재등록 안 함, 권한 거부, 미지원 폰, 관리자만 시험 단추).
- `gstest` **421 통과 0실패**(+54: 설정·구독·push_added·시트 직접 편집 감지·수정/삭제 무시·끝점별 pull·410 정리·도배 방지·관리자 전용·개인키 비노출·읽기 전용도 구독·문구·20분 만료·오늘 탭 없는 날·doGet 가로채기 뒤 기존 tabs/기본 GET 정상).
- `parity` **35 통과 0실패**.
- VAPID: 브라우저 V8 에서 실제 서명 코드를 실행해 파이썬 `cryptography` 로 검증 — ES256 서명 유효·공개키가 개인키 유도점과 일치·aud/exp/sub 정상·low-s (**20ms**).

### 5) 배포 시 주의
- 편집기에 붙일 것: **Code.gs**(3줄 수정), **Push.gs**(새 파일, `tools/part5.gs` = 모듈+`doGet`). Calendar/Admin/More 는 그대로.
- 붙인 뒤 `?action=push_key` 로 공개키가 나오는지, `?action=push_setup`(관리자 토큰)으로 트리거 2개가 걸리는지 확인.

### 6) 남은 배포 순서 (다음에 이어서)
1. 편집기에서 `Code.gs` 의 `function doGet(e) {` → `function doGetMain(e) {`, `var VERSION = 'v21'` → `'v22'`, `'v21-2026-12-15a'` → `'v22-2026-12-16a'`.
2. 파일 추가 → `Push` 로 새 파일을 만들고 `tools/part5.gs` 전체를 붙여넣기 → **저장**(편집기가 저장에서 멈추면 30초~2분 기다린다. 그래도 멈추면 파일을 둘로 나눠 붙인 뒤 나중에 합친다).
3. `배포 → 배포 관리 → 활성 배포 수정 → 새 버전 → 배포`(웹앱 URL·배포 ID 그대로) → **버전 25**.
4. `curl -s "<exec>?action=push_key"` 로 공개키 확인 → `curl -s "<exec>?action=push_setup&auth=<관리자토큰>&ver=0"` 로 키·트리거 설치 확인.
5. 그 뒤에 `index.html`·`sw.js` 를 GitHub 에 푸시(프런트엔드).

## v61 (2026-12-15 21:3x) — **일반 회원이 자기 비밀번호를 직접 바꾼다** (앱 + Apps Script v21)
사용자 지시: **"관리자말고 일반회원들 본인 비밀번호 바꾸기 기능넣어줘"**.

### 1) Apps Script v21 — `self_password`
- `doPost` 맨 앞(읽기 전용 검사보다 먼저)에 `if (body.action === 'self_password') return out(selfPassword(body));`
  - 시트를 쓰지 않고 계정 속성(`accounts.v1`)만 고치는 일이라 **읽기 전용(ro) 직책도 자기 비밀번호는 바꿀 수 있다**(그 뒤에도 시트 쓰기 거절은 그대로).
- `selfPassword(b)`: ① 요청 토큰(`b.auth`)의 계정이 없으면 `no_account`(서비스 토큰·옛 토큰) ② `curAuth` 빈칸 → `cur_empty` ③ `curAuth !== b.auth` 또는 그 토큰의 계정 id 가 다르면 `cur_invalid` ④ `newAuth` 가 64자리 hex 가 아니면 `password_empty` ⑤ 지금과 같으면 `password_same` ⑥ `authTaken(newAuth, 계정)` 이면 `password_duplicate` ⑦ 통과하면 그 계정의 `auth`·`hash`·`updatedAt` 갱신 → `accountsSave()` → 활동기록(`계정 변경` / `본인 비밀번호 변경(이 직책 기기 다시 로그인)`) → `{ok:true, role, isAdmin, ro, ver}`.
- `VERSION` `v20` → **`v21`**, `BUILD` **`v21-2026-12-15a`** (GET 으로 배포본 확인), 기본 GET 의 `writes` 목록에 `self_password` 추가.
- 비밀번호가 바뀌면 그 직책으로 로그인해 둔 **다른 기기**는 다음 두드림에서 `unauthorized` → 잠금 화면(토큰이 곧 비밀번호이므로). 이 기기는 앱이 새 토큰으로 바로 갈아 끼운다.

### 2) 앱 — 설정에 `비밀번호 변경`
- `src/shell.html` 설정(`setSheet`)의 '내 계정' 줄 바로 아래에 `#set_pw` 블록: **현재 / 새 비밀번호 / 확인** 세 칸(`type=password`) + `비밀번호 변경` 버튼(`data-act="selfpw"`). 라벨이 접히지 않게 `#set_pw .fld>span{white-space:nowrap}` 등 4줄 CSS 추가.
- `src/app.js` `selfPwTap()`: 빈칸·6자 미만·두 번 불일치·지금과 같음은 **서버에 보내지 않고** 그 자리에서 안내. 현재 비밀번호로 만든 토큰이 이 기기 토큰과 다르면 오타로 보고 바로 안내(서버도 같은 검사를 한다).
- `selfPwSend()`: `{action:'self_password', curAuth, newAuth, hash}` 를 POST → 성공하면 **`saveAuth()` 로 이 기기의 저장 토큰을 새 토큰으로 즉시 교체**(사용 중 튕김 방지), 입력칸 비우고 완료 안내.
- `authLost()`: 방금(15초 안) 비밀번호를 바꿨으면, 바꾸기 전에 나가 있던 요청의 늦은 `unauthorized` 로 잠금 화면에 밀리지 않게 넘긴다.
- 설정을 열 때마다 입력칸·안내를 비운다. 앱 판 이름 `app261214` → **`app261215`**, `sw.js` 캐시 `v45` → **`v46`**.

### 3) 테스트
- `sttest` **1486 통과 0실패** — 55장 신설(35항목): 칸 3개·버튼 · 빈칸/6자/불일치/같은 비밀번호 안내(서버로 안 보냄) · 현재 비밀번호 오타 · `self_password` 본문(auth·curAuth·newAuth·hash) · **저장 토큰 즉시 교체** · 옛 토큰은 서버에서 죽음 · 완료 안내 · 다른 직책 비밀번호 거부 · 관리자도 설정에서 바꿀 수 있음. 하네스에 서버 규칙과 같은 `selfPwStub()` 추가.
- `tools/gstest.py` **367 통과 0실패** — self_password 14항목 신규(cur_invalid·cur_empty·password_duplicate·password_empty·password_same·no_account·성공·옛 비밀번호 로그인 실패·옛 토큰 unauthorized·새 토큰 ok·읽기 전용도 자기 비밀번호 변경 가능·활동기록). 기준 날짜를 `GS_TODAY='2026-12-14'`(스냅샷 날짜)로 고정 — 실제 날짜로 두면 12-14 탭이 '지난 날짜'가 되어 `?action=tabs` 가 숨기면서 5항목이 깨졌다(2026-12-15 발생).
- `parity` **35항목 0실패**.

### 4) 배포
- `hn-puls/hn-puls.github.io` `main` 푸시(index.html·sw.js·NOTES.md·apps-script.gs) — 푸시 전 `git pull --rebase`, TV 파일은 손대지 않음.
- Apps Script 편집기(4파일: Code.gs·Calendar.gs·Admin.gs·More.gs)에 `parts/part1..4.gs` 를 붙이고 **배포 관리 → 편집 → 새 버전 → 배포**(웹 앱 URL 그대로).
  - 붙인 뒤 편집기에서 `function selfPassword` 1곳(484행) · 파일별 행 수(684/940/1050/1079) 확인 → **버전 24**(2026-12-15 21:14) 생성·배포, 배포 ID·URL 그대로(`AKfycbzMhKy…/exec`).
  - `tools/split_gs.py` 를 고쳤다: 예전에는 목표 바이트에 가장 가까운 함수 경계만 골라 한 파일이 52KB(Calendar.gs 53,718B)를 넘겼다 → 후보 경계 중 **가장 큰 조각을 가장 작게 만드는 조합**을 고르게 해 41,109 / 41,272 / 49,919 / 49,376B 로 나눴다.
  - 라이브 확인: https://hn-puls.github.io/ 설정(관리자)에서 `비밀번호 변경` 칸 3개+버튼이 보이고, 현재 비밀번호를 틀리게 넣으면 `지금 쓰는 비밀번호가 맞지 않습니다` 가 뜬다(서버로 보내지 않음). **실제 직원·관리자 비밀번호는 바꾸지 않았다** — 서버 성공 경로는 `gstest`(실제 .gs 코드 실행)로만 검증했다.
  - 스크린샷: `downloads/hn-puls-설정-비밀번호변경-2026-12-15.png`, `downloads/hn-puls-설정-비밀번호변경-경고-2026-12-15.png`

## v60 (2026-12-15 21:0x) — **설정 '시트 자동 연동' 칸을 관리자 전용으로** (앱)
사용자 지시: 시각 앱 설정 화면을 캡처해 보내며 **"관리자빼고 일반인들은 이거 노출시키지마"**.

### 1) 바꾼 것 — 보이는 사람을 관리자로 한정
- `src/shell.html` 설정(`setSheet`)의 **'시트 자동 연동'** 블록(`Apps Script URL 입력칸 · 설명 · 저장`)에 `id="set_link"` 를 주고 **기본값 `hidden`** — 설정을 열 때 관리자가 아니면 잠깐도 스쳐 보이지 않는다(`[hidden]{display:none!important}` 규칙이 CSS 맨 앞).
- `src/app.js` `onAction('settings')`: 시트를 열 때 `show(byId('set_link'), isAdmin())`. 관리자일 때만 주소칸·연결 상태를 채운다(직원 화면에는 주소가 아예 안 들어간다).
- `saveScriptUrl()` 맨 앞에 `if (!isAdmin()) return;` — 화면을 우회해 `data-act="savescript"` 를 불러도 주소가 바뀌지 않고 기기에도 저장되지 않는다.

### 2) 그대로 둔 것 — 연동 그 자체는 모든 직원
- 시트 읽기(5초 폴링)·쓰기(add/edit/del·reserve·contact)는 **직원도 예전 그대로** — 주소는 배포본에 박힌 기본값/기기에 저장된 값으로 쓰고, 이번 변경은 **설정 UI 노출과 주소 수정만** 관리자로 좁혔다.
- '구글 시트'(마지막 읽기·새로고침)·'원본 시트'·'기기 임시 수정 지우기' 줄은 직원에게 그대로 보인다.

### 3) 테스트
- `sttest` **1458 통과 0실패** — 11장(직원 설정: 칸 숨김 · 저장 불러도 주소 불변 · 기기 저장 없음), 54장 신설(관리자 `!86693062`: 칸 보임 · 주소 채워짐 · 저장·비우기 동작 / 직원: 안 보임), 16·19장의 주소 기본값·연결 상태 검사는 관리자 역할로 확인하도록 정리.
- `parity` **35항목 0실패** · `sw.js` 캐시 `hn-puls-shell-v44` → **`v45`**.

### 4) 배포·확인
- `hn-puls/hn-puls.github.io` `main` 푸시(푸시 전 `git pull --rebase`, TV 파일은 손대지 않음).
- 라이브 https://hn-puls.github.io/ 에서 **직원(팀장) 계정**: 설정에 '시트 자동 연동' 없음 · **관리자 계정**: 있음(주소 채워짐) — 스크린샷으로 확인.

## v59 (2026-12-15 20:3x) — **데스크탑 가로 반응형 원복 (v55 CSS·JS 전부 제거 · v56 수정은 유지)**
사용자 지시: PC 데스크탑 가로 화면을 보고 **"별론데 그전으로 되돌려"**.

### 1) 되돌린 것 — v55 데스크탑 반응형 3커밋 전부
- `37261aa` · `050d5b1` · `f7f499c` 의 변경을 **글자 하나까지** 되돌렸다.
  - `src/shell.html`: `/* ══ 데스크탑 가로 반응형 (v55 …)` 주석 + `@media (min-width:960px){ … }` 블록 **150줄 삭제**(폭·세로선, 차량 3열 카드, 달력 960px·칸 높이, 예약 3열, 연락처 2열, 관리자 격자, 알약 탭바, 가운데 시트, eSheet 2열 폼 전부).
  - `src/app.js`: `WIDE_MIN` · `isWide()` · `runRowHtml()` · `sepHtml()` · `busColsHtml()` 삭제, `renderBus()` 의 `data-mode`/`wideCols` 조기 반환 삭제 → **배차 한 줄 HTML 은 예전처럼 renderBus 안에서 직접 만든다**, `bindEvents()` 의 960px 경계 `resize`/`orientationchange` 리스너 삭제.
- 결과: 데스크탑에서 열어도 **예전(app261214) 40rem 1열 레이아웃** 그대로 — 창이 넓어도 가운데 640px 카드 하나, 하단 탭 바는 화면 아래 전체 띠.
- `sttest` 의 **52번 묶음(데스크탑 반응형, 36항목)** 도 같이 삭제했다(검사하던 기능이 없어졌으므로).

### 2) 유지한 것 — v56 버그 수정(9b50f66)은 그대로
- `SHEET_IDS` 한 곳(14개 시트, `ceSheet` 포함) + `closeSheets()`/`anySheetVisible()` 이 그것만 사용 → **연락처 입력 창이 저장·취소로 닫힌다**.
- `fmtPhone()` 자동 하이픈 + `ceSave()` 의 7자리 이상 번호 허용(일반전화·안심번호·대표번호) + placeholder.
- v55 와 v56 은 서로 다른 자리를 건드려 충돌이 없었다 — 되돌린 뒤에도 `SHEET_IDS` 3곳 · `fmtPhone` 1곳 · placeholder 그대로임을 확인.

### 3) 테스트
- `sttest/run.py` **1436 통과 0실패**(52번 36항목 제거 전 1472 → 1436) · `parity 35` 0실패.
- `src/build.py` 로 만든 `index.html`(402,815 B)이 **git 에서 되돌려 만든 기준본과 바이트 동일**임을 확인(즉 v56 외 다른 변경은 섞이지 않았다).
- `sw.js` 캐시 `hn-puls-shell-v43` → **`v44`** (옛 껍데기를 쓰던 폰·PC 가 새 화면을 받도록).

### 4) 배포·확인
- `deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main`(TV 파일 `tv.html`·`tv/index.html`·`tv-ver.json` 은 손대지 않음, 푸시 전 `git pull --rebase`).
- 라이브 https://hn-puls.github.io/ 를 **1440×900 데스크탑**과 **384×821 폰**에서 확인 — 데스크탑은 예전 1열 레이아웃, 폰은 옛 화면과 같은 배치·하단 탭 바 가림 없음, 연락처 입력 창 `취소`로 닫힘.

## v58 (2026-12-15 20:3x) — **TV 상단 가운데 센터명을 고급스러운 금색으로** (TV)
사용자 지시: **"해남군시각장애인플러스지원센터 황금색으로 바꿔줘"**

### 1) 고친 곳 — `.ctr` 하나
- `src/tv.html` 의 `.ctr`(상단 바 가운데 센터명) `color:#0F172A`(검정) → **진한 금 `#9C6F12`**(연회색 바탕 `#F5F7FA` 대비 **4.1:1**). 크기·자리·한 줄·`…` 생략 규칙은 그대로.
- 위아래로 밝게 훑는 **금속 광택**을 세로 그라데이션으로 얹었다: `linear-gradient(180deg,#B4861F 0%,#9C6F12 26%,#7E530B 54%,#9C6F12 78%,#B4861F 100%)` + `background-clip:text`(`-webkit-text-fill-color:transparent`). 세로 그라데이션이라 글자가 `…`로 잘려도 폭에 영향받지 않는다.
- **가독성**: 그라데이션의 가장 밝은 곳(#B4861F)도 대비 **3.0:1 이상**, 가운데(#7E530B)는 6.1:1 — 19~28px 굵은 글씨(850) 기준 AA 통과. TV 멀리서 보는 화면이라 밝은 금 대신 **진한 금**을 바탕으로 잡았다.
- 그라데이션은 **`@supports (-webkit-background-clip:text) or (background-clip:text)` 안에서만** 켠다 — 미지원 브라우저는 진한 금 **단색**으로 그대로 읽힌다(투명 글자로 사라지지 않는다).

### 2) 테스트 — `tools/tvtest.py` **466 통과 0실패** (새 검사 8개)
- 센터명 색이 `#9C6F12`(검정 아님) · 자리(가운데·한 줄·`…`)·크기 그대로 · 그라데이션이 `@supports` 안에만 있음 · `background-clip:text` · **모든 그라데이션 정지점의 대비 3:1 이상**(루미넌스 계산) · 가운데는 4:1 이상 · 단색 폴백도 4:1 이상.

### 3) 배포·확인
- `src/build_tv.py` 로 `tv.html`·`tv/index.html`(168,689 B, 바이트 동일)·`tv-ver.json`(`tv261214-20261215T203120-8a71e71d4a`) 재생성 → `deploy/haenam-bus` 동기화 → 커밋 `580241f` 푸시.
- 라이브 https://hn-puls.github.io/tv 잠금 해제 후 실측(1920×945): `color rgb(156,111,18)` · `-webkit-text-fill-color rgba(0,0,0,0)` · `background-clip text` · 글씨 27.84px/850 · 센터명 467~941px(잘림 없음, `scrollWidth = clientWidth = 474`). 캡처 `downloads/hn-puls-TV-제목황금색-1920x945-2026-12-15.png`.
- 잠금 화면(`.lockeb`)의 센터명은 **그대로 회색**이다(요청은 상단 가운데 하나).

## v57 (2026-12-15 20:2x) — **TV 관제: 차량 색 경계선 → 네 칸 사방 은색 테두리** (TV)
사용자 지시: **"파랑색 경계선 주황색 경계선 초록색 경계선 없애고 은은한 은색으로 눈이 편안하게 티비앱 수정해"** + **"전체테두리 적용"**, 이어서 **"오전/오후 구분 글씨와 구분선도 은색 톤으로"**(골드 '지금'만 유지).

### 1) 무엇이 색 경계선이었나
- `.vcol` 이 `border-left:.45rem solid var(--vc)` 로 **왼쪽에만 7.2px 색 띠**를 두르고, `renderCols` 가 칸마다 `style="--vc:#3182F6/#F79009/#12B76A"`(파랑·주황·초록)를 인라인으로 넣었다. 위/오른쪽/아래는 `1px var(--ln)`(거의 안 보임)이라 **왼쪽만 색, 나머지는 흐린** 모양이었다.
- 예약·전달 칸(`.rescol`)은 사방 `1px var(--ln)` 뿐이라 차량 칸과 톤이 달랐다.

### 2) 고침 — 네 칸 사방 같은 은색
- `:root` 에 `--sv:#D6DDE6`(은색) · `--svln:rgba(199,209,220,.70)`(머리 아래 구분선) 추가 — **색은 한 곳에서만 정한다**.
- `.vcol` · `.rescol` **둘 다** `border:2px solid var(--sv)` + 같은 그림자(`0 1px 2px … , 0 10px 26px …`) · `border-radius:1rem` → **차량 3칸·예약 칸 네 칸이 사방 전체 같은 은색 테두리**.
- 왼쪽 색 띠·`--vc` 인라인·`vcolHex()` 를 **지웠다**(TV 에서 차량 색 바를 쓰는 곳이 없어졌다). 차량 구분은 머리의 작은 **색 점(.dot v1/v2/v3)** 만 남긴다.
- 머리 구분선도 `var(--ln2)`(진회색) → `var(--svln)`(은색)로: `.vhd` 1px · `.reshd` 1px. 2px 진회색 선이 은색 틀 안에서 혼자 도드라지지 않게.
- 오전/오후 머리글 `.sec`: 글자 `#475569`(진회색) → **`#7F8C9C`(은은한 은색 회색)**, 구분선 `.sec .pbar` 는 `var(--sv)`→투명 그라데이션 2px 실버 헤어라인. **골드(#E8B43C)는 '지금' 배차·배지에만** 남긴다.

### 3) 테스트 — `tools/tvtest.py` **458 통과 0실패**
- 바뀐 검사: `--vc` 인라인·`vcolHex`·`border-left` 없음 / `.vcol`·`.rescol` 이 **같은 `border:2px solid var(--sv)`** / `--sv` 한 곳 정의 / 차량 구분 점은 남음 / `.sec` 은 `#7F8C9C`·`.pbar` 는 `var(--sv)`·골드 없음.

### 4) 배포
- `work/deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main`. `tv.html` · `tv/index.html`(바이트 동일) · `tv-ver.json` 동기화. 1920×1080 라이브 캡처로 네 칸 사방 은색 테두리 확인.

## v56 (2026-12-15 20:2x) — **시트가 닫히지 않던 버그(ceSheet) · 전화번호 자동 하이픈**
사용자 지시(추가 승인): ① **`ceSheet`(연락처 입력·수정)가 닫히지 않는 치명 버그** ② **전화·보호자 번호 입력 제한 완화 + 자동 하이픈**.

### 1) ceSheet 가 안 닫히던 원인과 고침
- `closeSheets()` 와 `anySheetVisible()` 이 **각자** 시트 id 목록을 들고 있었고 둘 다 `ceSheet` 가 없었다 → 저장해도 창이 그대로, 취소·배경 탭도 먹지 않았다. `anySheetVisible()` 이 못 봐서 5초 폴링이 '시트 닫힘'으로 착각하는 문제도 같이 있었다.
- 시트 id 를 **`SHEET_IDS` 한 곳**에 모으고 두 함수가 그것만 쓰게 바꿨다(누락이 다시 생기면 sttest 가 잡는다). shell 의 `<section class="sheet" id="...">` **14개**와 정확히 일치(ceSheet 포함).

### 2) 전화번호 — 숫자만 넣어도 하이픈, 7자리 이상이면 종류 불문
- `fmtPhone(v)` 신규: `01012345678`→`010-1234-5678` · `0615367711`→`061-536-7711` · `021234567`→`02-123-4567` · `0212345678`→`02-1234-5678` · `050712345678`→`0507-1234-5678` · `05051234567`→`0505-123-4567` · `15881234`→`1588-1234` · `536-7711`→그대로 · `+82 10-1234-5678`→`010-1234-5678`. 7자리 미만·글자만은 ''(번호 아님).
- `ceSave()`: 예전 `^0\d{1,2}-\d{3,4}-\d{4}$` 하나로 막던 것을 **`fmtPhone()` 통과 = 저장**으로 바꿔 일반전화·안심번호·대표번호·지역번호 없는 번호까지 받는다. 안내 문구 `전화번호를 다시 확인해 주세요 (예: 010-1234-5678, 061-536-7711)`. 입력 칸 placeholder 도 `010-1234-5678 (숫자만 넣어도 됩니다)`.
- 저장 전에 칸 값을 다듬은 번호로 맞춰 두고, 서버로도 다듬은 값이 간다.

### 3) 테스트 — `sttest/run.py` **1472 0실패**(기존 1398 + 신규 74)
- **52번 묶음**: 390px 1열·959/960 경계·3열 카드(3329 7 · 5988 5 · 3439 1, 담당 이름, 칸마다 오전/오후)·칸 안 `지금`·차량 하나 선택은 1열·4대면 4열·배차 없는 차 `0건/배차 없음`·CSS 가 데스크탑 미디어 블록 안에만 있는지·폰 기준값 그대로.
- **53번 묶음**: 시트 14개 = `SHEET_IDS`(빈 id·유령 id 0) · `cadd`→열림→`close`→닫힘 · `cesave` 후 창이 스스로 닫힘 · 하이픈 없이 넣은 번호가 다듬어져 POST · 번호 모양 15종 · 잘못된 번호는 안내 + 서버로 안 보냄 · 번호 그대로 두고 주소만 고치는 수정.
- `parity 35` · 코어 `sttest 67` · `tvtest 453` · `installtest 59` · `xlsxtest 17` 모두 0실패.
- `gstest` 는 **5항목 실패** — Apps Script 를 건드리지 않았고(파일 무변경), 라이브 시트 탭 구성이 바뀐 탓(`action=tabs` 가 지금 6개 탭만 돌려줌). 이번 변경과 무관한 기존 상태.
## v55 (2026-12-15 20:0x~) — **데스크탑 가로 반응형: 차량 3대를 가로 3열 카드로**
사용자 지시(20:03): **"https://hn-puls.github.io/ 이거 데스크탑모니터에서볼때 가로 형식으로반응형으로 해봐^^"** — 전수 점검 결과 5번 항목만 먼저 반영(1~4번은 손대지 않음).

### 1) 원칙 — 폰 화면은 한 줄도 바꾸지 않는다
- 새 규칙은 전부 **`@media (min-width:960px)` 블록 하나** 안에만 있다. 그 아래(≤959px)는 예전 40rem 1열 화면 그대로.
- 앱(JS)도 960px 이상일 때만 다른 모양을 그린다 — `isWide()` 가 `matchMedia('(min-width:960px)')` → 없으면 `innerWidth`.
  폰에서는 `#pBus` 에 `data-mode="list"` 만 붙고 **HTML 은 예전과 같은 문자열**이다(줄 그리기를 `runRowHtml()` 한 함수로 모아 폰·데스크탑이 같은 마크업을 쓴다).
- 창 폭이 960px 경계를 넘나들 때만 `resize`(180ms 디바운스)로 배차 탭을 다시 그린다 — 같은 쪽 안의 크기 변화는 CSS 가 알아서 한다.

### 2) 오늘 배차 — 차량 3대가 가로 3열
- `#pBus[data-mode="cols"] .vcols{display:grid}` + `grid-template-columns:repeat(N,minmax(0,1fr))`(인라인). 3대=3열, 4대부터 4열에서 줄바꿈.
- 카드(`.vcol`)마다 머리: **차량 색 점 · 번호 · 담당(박대리·김팀장·김주임) · `N건`**. 그 아래 그 차 배차만 폰과 같은 규칙(오전 → 오후 → 시간 없음, 오늘 오후엔 오후 먼저)으로 쌓는다.
- 카드 안 줄은 **두 줄**: 첫 줄 `시간 · 이름(+지금 배지) · 전화 버튼`, 둘째 줄 `출발 → 도착`(가로 가득). 297px(960px 화면의 한 칸)에서도 구간이 잘리지 않는다.
- 차량 하나를 고르면(`data-mode="list"`) 예전 1열 목록을 **가운데 860px** 로 좁혀 늘어지지 않게 한다.

### 3) 머리·탭·모달
- 머리(접속 중·날짜 이동·설정·긴급 공지)·본문이 **같은 세로선(최대 1440px)** 에 서고 창이 넓으면 가운데로 모인다(`.hd` 좌우 패딩 `max(0,(100%-1440px)/2)`, `main{max-width:1440px}`). 날짜 제목 1.5rem, 아이콘·글자 한 단계 확대.
- 차량 필터 `#seg` 는 1440px 로 늘어나지 않게 **가운데 640px 알약**.
- 하단 탭 바는 화면 폭 띠가 아니라 **가운데 뜬 알약**(640px·아래 14px·둥근 모서리·그림자), 토스트는 그 위로.
- 시트(모달)는 바텀시트 대신 **가운데 카드**(560px, 최대 높이 86vh, `dskIn` 페이드). 배차 입력(`#eSheet`)만 860px **2열 격자**(날짜·시간 / 차량·이름 / 출발·도착 / 메모), 저장·삭제 버튼은 460px 가운데.
- 달력 960px·예약 1180px(카드 400px 이상 자동 3열)·연락처 1040px(명부 카드 2열, 행 구분선 유지)·관리자 1180px(요약 4칸·메뉴 5열·보고 KPI 4칸)로 폭을 잡아 늘어지지 않게 했다.

### 4) 테스트
- `sttest/run.py` **1398 0실패**(기존 그대로 — 폰 화면 회귀 없음), `parity 35 0실패`.
- 신규: `sttest/harness.js` **52번 묶음 '데스크탑 가로 반응형'** — 390px 에서 `data-mode=list`·`.vcols` 없음·줄 13개·차량 배지 13개, 959/960 경계, 1440px 에서 3칸(`3329/5988/3439`)·건수 7/5/1·줄 13개·차량 배지 없음·`지금` 배지·줄 클릭 상세 열림, 4대면 4열, 차량 하나면 1열, CSS 규칙이 `@media (min-width:960px)` 안에만 있는지(원본 문자열 검사).

### 5) 배포·검증 (라이브 실측)
- `sw.js` 캐시 **v43**. 커밋 `37261aa` → `050d5b1`(머리 640px 갇힘) → `f7f499c`(달력 칸 높이·입력 2열) → `9b50f66`(v56 시트·전화번호) → 문서·임시 프레임 정리.
- **1440×900**: 차량 칸 3개 폭 **457px**(간격 15) · 3329/5988/3439 카드 · 배차 12줄 · **가로 넘침 0 · 줄 넘침 0 · 잘린 글자 0 · 화면 밖 요소 0**.
- **960×820(경계)**: 칸 **297px** 3열 · 넘침 0 · 잘림 0. **959px 이하는 예전 1열 그대로**.
- **1920×1080**: 머리 내용과 본문이 같은 세로선(**240~1680**, `--wrap` 1440) · 하단 탭 알약 640px 가운데 · 가로 넘침 0.
- **384×821(폰)**: 1열 12줄 · 차량 배지 12개 · 넘침 0. **옛 빌드(`old-index.html`)와 같은 화면을 나란히 찍어 픽셀 비교 — 315,648픽셀 중 2픽셀만 2단계 차이**(차량 색 점 가장자리 안티에일리어싱) = 폰 화면 사실상 동일.
- 달력 960px·예약 1180px(카드 2열)·연락처 1040px(2열)·관리자 1180px(요약 4·메뉴 5열) 실측, 시트는 가운데 카드(560px, 배차 입력 860px 2열).
- 라이브 `https://hn-puls.github.io/` 에서 **연락처 → 이용자 추가 → 취소 / 배경 탭으로 닫힘**(v56 수정 확인), `fmtPhone` 실값(01012345678→010-1234-5678 · 0615367711→061-536-7711 · 021234567→02-123-4567 · 050712345678→0507-1234-5678 · 15881234→1588-1234 · +82 10-1234-5678→010-1234-5678 · 123→거부) 확인. **시트 쓰기 0건**(번호 저장 시험은 하네스에서만).
- 스크린숏: `downloads/hn-puls-데스크탑-1440x900-2026-12-15.png` · `downloads/hn-puls-데스크탑-1920-2026-12-15.png` · `downloads/hn-puls-폰-384x821-2026-12-15.png`(옛 빌드와 동일 확인용 `downloads/hn-puls-폰-옛빌드-384x821-2026-12-15.png`).
## v54 (2026-12-15 17:4x) — **TV 세 차량 칸 규격·시간·이름 크기 통일** (TV)
사용자 지시: **"5988차량 박찬영하고 3439 박찬영칸하고 비교하면 왜 규격이다르냐 글자크기도 작고 큰걸로 통일시켜"**

### 1) 원인 — 한 줄이 칸 전체를 깎았다
- v53 에서 시간·이름은 이미 모든 줄 같은 크기였지만, 3439 칸에 `09:30 강성오 산이면초두길83→28→가나안요양원`
  한 줄이 있었다. 이 줄은 기준 크기에서 415px 가 필요한데 구간 칸은 217px 뿐 — 구간 배율이 **하한 0.70** 에서도 넘쳐
  `colOver` 가 넘침으로 보고 `squeezeCol` 이 **3439 칸 전체 글씨를 0.689배로 이진 탐색 축소**했다.
  → 3329·5988 은 30.72px, 3439 만 21.17px · 칸 여백(카드 위아래 5.44 → 3.75px)·줄 높이도 함께 작아져 "규격이 다르다".

### 2) 고침 — 구간 하한을 0.45 로, 그 한 줄은 그 줄에서만 맞춘다
- **`G_ROW_MIN = 0.70 → 0.45`** (1920 기준 구간 글씨 28.9px → 13px, 가독 한계선).
  실제 그 줄이 필요한 배율은 0.503 이라 하한 안에서 그 줄만 14.5px 로 줄어 **칸에 그대로 들어간다**.
- 하한까지 줄여도 넘치는 **아주 긴 구간만** `data-rtcut="1"` 을 붙이고 `.run[data-rtcut="1"] .rt{text-overflow:ellipsis}` 로
  **그 줄 하나만** …로 생략한다. `colOver` 는 이 표시가 붙은 줄의 구간 넘침을 보지 않는다(이름 넘침은 그대로 본다).
  → 어떤 경우에도 **한 줄 때문에 칸 전체(시간·이름·칸 규격)를 깎지 않는다**.
- `fitCol` 은 칸을 다시 맞출 때마다 `cutRt(r,false)` 로 표시를 지우고, `growRows` 끝에서 실제 값으로 다시 매긴다
  (세로 맞춤으로 배율을 되돌린 뒤에도 어긋나지 않게).

### 3) 결과(12/16 라이브 실측)
- **1920×1080(1080 높이 프레임에서 잰 값)**: 세 칸 모두 k=1 · 시간·이름 **30.72px** · 카드 여백 5.44px 9.92px · 칸 폭 454.2 · 칸 높이 905.7 ·
  본문 824/824(넘침 0) · 카드 잘림 0 · 구간 넘침 0 · 문서 1920×1080. 3439 만 유일하게 긴 그 줄의 구간만 14.5px.
- **1920×945(작업 브라우저 창 높이)**: 같은 값(k=1 · 30.72px · 여백 5.44px) · 본문 689/689 · 넘침 0.
- 넘침 처리(하한에서도 안 들어가는 구간) 실브라우저 확인: 아주 긴 구간을 한 줄에 넣으면 g=0.45(13.0px) · `data-rtcut="1"` · `text-overflow:ellipsis` · 칸 k=1 그대로.

### 4) 회귀 테스트 — `tools/tvtest.py` **453 통과 0실패**(447 + 신규 6)
- 신규: 하한 0.45 명시 · `data-rtcut` 표시와 `text-overflow:ellipsis` · `colOver` 가 표시된 줄의 구간 넘침을 무시(이름은 그대로) ·
  `fitCol` 의 표시 초기화 · DOM 스텁 `f`(900px → g=0.45·k=1·생략) · `g`(460px → g≈0.5·k=1·생략 없음) · `h`(긴 이름 → k<1 유지).

### 5) 배포
- `work/deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main`: `a11f7a6`(TV 최종, `tv261214-20261215T174538-20428959e5`).
  되돌릴 기준점 태그 `tv261215-before-bigfont`(=`67772a5`)는 그대로.
- 캡처: **`downloads/hn-puls-TV-전차량크기통일-1920x1080-2026-12-15.png`**(1920×1080 · 라이브 17:48, 12/16 배차 12건) ·
  `downloads/hn-puls-TV-전차량크기통일-라이브창-1920x945-2026-12-15.png`(작업 브라우저 창 그대로 1920×945).

## v53 (2026-12-15 17:1x) — **TV 시간·이름 크기 통일 + 구간만 폭 맞춤** (TV)
사용자 지시: **"시간 이름은 동일한 크기로"** — v52 에서 줄 전체에 `--g` 를 곱해 `09:05 박찬영`(5988)과 `09:30 강성오`(3439)의 시간·이름 크기가 줄마다 달라진 것을 바로잡는다.

### 1) 규칙 — `--g` 는 이제 **구간(.rt)에만** 걸린다
- `.run` 글씨: `calc(var(--r)*var(--k,1)*var(--g,1)*var(--l,1)*var(--fs,1))` → **`calc(var(--r)*var(--k,1)*var(--l,1)*var(--fs,1))`** ( `--g` 제거 )
  → **시간(.tm)·이름(.nm)은 칸 공통 배율(--k·--l·--fs)만 따른다 = 모든 줄이 같은 크기.**
- `.run .rt{font-size:calc(.94em*var(--g,1))}` · `.run.now .rt{font-size:calc(.9em*var(--g,1))}` — **구간만** 줄 배율을 받는다.

### 2) 계산 — `rowFill()` 은 **구간 폭만** 잰다
- `avail = rt.clientWidth - 6`(칸 폭, 1fr 이라 글씨 크기와 무관하게 고정) · `need = textW(rt)` → `g = avail/need`.
- 상한 **`G_ROW_MAX=1.3`**(구간이 시간·이름보다 지나치게 거대해지지 않게) · 하한 **`G_ROW_MIN=0.70`**(아주 긴 구간도 이 아래로는 줄이지 않는다).
- 반올림으로 1px 넘치면 `routeOver()` 로 그 구간만 4%씩 되돌린다(넘침 0).
- 세로가 모자라면 **키운 만큼(1 초과분)만** 같은 비율로 되돌린다(줄인 구간은 그대로).
- `fitCol()` 순서: 구간 맞춤(**growRows**) 먼저 → 그래도 넘치면(이름이 아주 길거나 구간이 3배 이상 김) 그때 `squeezeCol` 로 칸 글씨를 줄이고 **다시 구간 맞춤**.
- 구간이 빈 줄(노래교실 이름 줄·notime)은 `g=1` 그대로 — 시간·이름만 그린다.

### 3) 결과(12/16 라이브 1920×1080 실측, 17:15)
- 3329: 시간·이름 **30.7 동일**, 구간 25.9~29.1 · 5988: **30.7 동일**, 구간 28.2~37.5 · 3439: **21.2 동일**, 구간 19.9~25.9.
- 잘림 0 · 카드 안 잘림 0 · 칸 넘침 0(body 824/824) · 문서 1920×1080.
- **지금 골드 카드**(DOM 복제 검증): `"tm nm tag" "rt rt rt"` 두 줄 그대로, 시간·이름 38.4 · 구간 44.9px(374/399) · 잘림 0.
- 3439 칸이 21.2px 인 것은 **한 줄뿐인 아주 긴 구간**(`산이면초두길83→28→가나안요양원`, 기준 크기에서 415px 필요) 때문 — v52 와 같은 이유이며, 그 한 줄 때문에 칸 전체가 0.689배로 맞춰진 상태(줄끼리는 모두 동일).

### 4) 회귀 테스트 — `tools/tvtest.py` **447 통과 0실패**
- 7d절 갱신: `.run` 글씨에 `var(--g,1)` 없음 · `.rt` 만 `calc(.94em*var(--g,1))`/`calc(.9em*var(--g,1))` · `.tm` 은 줄 배율 없음 · `rowFill` 이 `.rt` 만 잼 · `G_ROW_MAX`/`G_ROW_MIN` · `routeOver` · 세로 축소식.
- DOM 스텁 6케이스: 남는 폭만큼 커짐(k=1 고정) · 짧은 구간 1.3 상한·긴 구간만 축소 · 아주 짧은 구간 1.3 상한 · 구간 없는 줄 g=1 · 세로 모자라면 키운 만큼만 축소(넘침 0) · 하한으로도 안 되는 아주 긴 구간은 칸 글씨까지 축소.

### 5) 배포
- `work/deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main`: `a3749d9`(TV 최종, `tv261214-20261215T171327-41a75966e4`).
- 되돌릴 기준점 태그 **`tv261215-before-bigfont`**(=`67772a5`)는 그대로 둠.
- 캡처: **`downloads/hn-puls-TV-시간이름통일-1920x1080-2026-12-15.png`**(라이브 17:15, 12/16 배차 12건).

## v52 (2026-12-15 16:4x~17:1x) — **TV 차량 칸 여백 축소 + 줄마다 가로 가득 글씨 확대** (TV)
사용자 지시: **"티비용에 각차량별 이용내역 한칸이 위아래 공백이 크고 기본글씨를 좌우 가득 차게 키워죠 / 효율적으로 가자 만들고나서 마음에 안들면 직전으로 돌린다"**
→ 2차(사진 제보): **"글자 적은 줄은 오른쪽 공백 채우도록 글씨 더 확대(줄마다 따로, 상한선) / 각 칸 위아래 조금만 키우기(스크롤 없이 1920×1080)"**

### 0) 되돌릴 기준점
- 태그 **`tv261215-before-bigfont`** = 커밋 `67772a5`(직전 라이브 `tv261214-20261215T111637`). `git push origin tv261215-before-bigfont` 완료.
- 되돌리기: `git revert` 대신 `git checkout tv261215-before-bigfont -- tv.html tv/index.html tv-ver.json` → 커밋·푸시(TV 는 60초 안에 스스로 새로고침).

### 1) 카드 여백 — 위아래 공백 제거, 숨 쉴 만큼만
- `.run` **`flex:0 0 auto`** — 칸 높이만큼 늘어나던 것(최대 83px)을 없애고 **글씨 높이에 딱 맞춘다**(44~55px). `max-height` 상한 삭제.
- 위아래 여백 `.3rem` → **`.22rem`**(1차) → **`.34rem`**(2차, '조금만 더'): 카드 높이 41px → 44~49px.
- `line-height:1.14~1.16` · 줄 간격 `gap:.4rem` → `.48rem`. `.run.old` 는 flex·max-height 제거(같은 규칙).
- 지금(.now) 카드도 같은 규칙(`padding:.38rem`).

### 2) 글씨 — **줄마다 제 가로 폭을 채운다**(`growRows` · `rowFill`)
- 기준 글씨 `--r`: `clamp(20px,1.44vw,29px)` → **`clamp(22px,1.6vw,33px)`**(1920에서 30.7px), 지금 카드 `clamp(28px,2vw,42px)`.
- `fitCol()` 5단계 `growRows()`: 줄마다 `rowFill()` 로 **필요 폭(시간+이름+구간+칸 사이 여백)과 쓸 수 있는 폭의 비**를 계산해 그 줄만 `--g` 로 키운다.
  - 상한 **`G_ROW_MAX=1.5`** — 짧은 줄이 지나치게 거대해지지 않게.
  - 이름 칸은 배지(수급자·재가)가 붙으면 그 칸 폭까지 포함.
  - 반올림 오차로 1px 넘치면 그 줄만 3%씩 되돌린다(넘침 0).
  - **세로가 모자라면 키운 만큼(1 초과분)을 같은 비율로 줄인다** — 스크롤 없이 1920×1080 에 다 보이게.
- 보통 줄은 **3칸(시간·이름·구간)** — 비어 있던 배지 칸(지금 카드에만 있음)과 칸 사이 여백 12px 을 글씨가 쓰게 했다.
- 화면 글씨 설정(가−/가+): 맞춤은 **--fs=1 에서** 하고 마지막에 곱한다 — '가−'는 실제로 작아지고 '가+'는 가득에서 멈춘다.
- 결과(12/16 라이브 1920 실측): 3329 29.6~31.3px · 5988 30.4~36.3px · 3439 21.2~31.7px, **오른쪽 여백 7~11px(카드 안쪽 여백 그대로)** = 가로 가득 · 잘림 0 · 겹침 0 · 문서 1920×1080.

### 3) 회귀 테스트 — `tools/tvtest.py` **442 통과 0실패**
- 7d절 신규: 카드가 늘어나지 않음 · 여백 `.34rem/.38rem` · `growRows`/`rowFill`/`G_ROW_MAX` · 세로 축소식 · DOM 스텁 4케이스(남는 폭 8% → 8% 확대 · 긴 줄 g=1·짧은 줄 1.5 상한 · 아주 짧은 줄도 1.5 상한 · 세로 모자라면 같은 비율 축소).
- 기존: 3칸 격자·`FLOOR` 등 문구 변경분만 갱신(기능·규칙 그대로).

### 4) 배포
- `work/deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main`: `3505b20` → `a92ed6a` → `c976511` → `da3e717` → **`d888cbf`**(최종, `tv261214-20261215T170802-c364bfcbd5`).
- 캡처: **`downloads/hn-puls-TV-글씨확대-1920x1080-2026-12-15.png`**(라이브 17:09 · 12/16 배차 12건).

## v51 (2026-12-15 10:5x~11:1x) — **TV 넘침 처리 — ①예약·전달 칸은 오래된 완료 건부터 가림 ②이름 줄 다건은 여백부터 조여 전건 표시** (TV)

### 1) 오른쪽 `예약 · 전달` 칸 — 넘치면 **오늘 이미 끝난 건부터** 화면에서만 가림
- 예전: 세로가 넘치면 글씨(`--k`)만 K_FLOOR(0.30)까지 줄였다 → 예약이 많으면 12px 아래로 내려가 읽기 어려웠다.
- 이제 `fitPanel()`: ①넘치면 **오늘 끝난 건부터 하나씩 `display:none`**(시트 데이터·DOM 은 그대로) ②그래도 넘칠 때만 글씨를 줄인다.
  - 가릴 대상은 `resHideRank()` 이 정한다 — **오늘이면서** ⓐ시트에 이미 배차돼 `배차됨` 배지가 붙었거나 ⓑ끝나는 시각(`~15:30 종료`)이 지났거나 ⓒ배차 시각이 지난 줄.
    순서는 **오래된 시각부터**(data-hide=그 줄의 분). 앞으로 남은 예약·고정 운행·전달·연차는 **한 줄도 가리지 않는다**(data-hide 자체가 없다).
  - 그 구역(`.rsec`) 줄이 모두 가려지면 **소제목까지 감춘다**(`panelHeads`). 오전/오후 머리글과 같은 규칙.
  - 숫자도 사실대로 — 구역 머리글은 `1/3`, 패널 머리 건수는 `20/25건`(`보이는 건/전체`). 넘침이 없으면 예전 그대로 `3`, `25건`.
- 새 값: `data-rc="1"`(예약 줄 표시) · `data-hide="<분>"`(먼저 가릴 순서).

### 2) 차량 칸 — 시간 없는 이름 줄(화요일 노래교실)이 많을 때 **카드 여백·글씨를 단계적으로 축소**
- 예전: 지난 줄(`.run.old`)을 걷어 내고도 세로가 넘치면 글씨만 이진 탐색으로 줄였다 → 이름 줄 카드가 납작해져 글자가 위아래로 1px씩 잘렸다.
- 이제 `fitCol()` 2·3단계: **①여백 배율 `--gy`(줄 간격 + 카드 안쪽 위아래 여백)를 0.92 → 0.45 로 단계적으로 조인다**
  **②그래도 모자랄 때만 글씨 `--k` 를 0.96 → 0.52(가독 하한 `K_READ`)로 줄인다** ③남은 가로 넘침은 예전처럼 이진 탐색.
- 판정은 `colSqueezed()` — **넘침 0**(1px 여유 없음). 지난 줄을 걷어 낼 때만 반올림 여유 1px(`colTall`)을 그대로 둔다.
- CSS: `.vbody` 줄 간격 `gap:calc(.4rem*var(--k,1)*var(--gy,1))` · `.run` 위아래 여백 `calc(.3rem*var(--k,1)*var(--gy,1))` · `.sec` 위아래 여백도 `--gy`. **줄은 하나도 숨기지 않는다.**

### 3) 회귀 테스트 — `tools/tvtest.py` **431 통과 0실패**(기존 402 + 신규 29)
- 15절 예약 칸(DOM 스텁으로 `fitPanel` 직접 호출): 08:00·09:05 두 건을 가려 넘침 0 · 가린 뒤에도 넘치면 앞으로 예약은 그대로 두고 글씨만 축소 ·
  오늘 구역이 비면 소제목까지 숨김 · 가릴 완료 건이 없으면 글씨만 · 넘치지 않으면 아무것도 안 가림 · `1/3`·`3/5건` 숫자.
- 15절(실제 화면, 12-15 15:00): 오늘 지난 예약에만 `data-hide="540"`, 12/21 박현자에는 없음 · 예약 줄마다 `data-rc` · 줄은 전부 그려진다(삭제 없음).
- 16절 이름 줄(`fitCol` 스텁): 10건은 **여백만**(k=1) · 15건은 여백 0.45 + 글씨(0.60 이상)로 **숨기는 줄 0** · 720p급에서도 전건 · 들어가는 날은 k=1·gy=1 그대로.
- 함께: `sttest 1398` · `sttest.py(코어) 67` · `parity 35` · `installtest 59` · `xlsxtest 17` · `build_ui 187` · `movetest OK` 0실패.
  `gstest 347통과/5실패` 는 이번과 무관한 기존 실패(고정 스냅샷 탭 목록) — `apps-script.gs` 는 손대지 않았다.

### 4) 실제 브라우저(QtWebEngine) 확인 — 넘침 0
- 검증용 가짜 시트(스텁 XHR — 실제 시트·서버에는 요청 없음)로 4가지 × 3해상도(1920×1080 · 1280×720 · 3840×2160):
  `#cols` 안 모든 칸의 세로 넘침 0 · 가로 잘림 0 · 문서 크기 = 화면 크기(스크롤 없음).
- 24건: `k=0.88`·`gy=0.45`·카드 여백 1.9px, 32건: `k=0.64` — **숨긴 줄 0**, 16건·14건은 `k=1`(조일 필요 없음).
- 캡처: **`downloads/hn-puls-TV-다건축소-1920-2026-12-15.png`**(3329 이름 줄 14건 + 오른쪽 예약 25건 중 완료 5건 가림 → `1/6`·`20/25건`),
  **`downloads/hn-puls-TV-이름줄24건축소-1920-2026-12-15.png`**(24건 — 여백·글씨 축소가 눈에 보이는 예).

### 5) 배포
- `work/deploy/haenam-bus` → `hn-puls/hn-puls.github.io` `main` 푸시(`tv.html` = `tv/index.html`, `tv-ver.json` 갱신). TV 는 60초 안에 스스로 새로고침.

## v50 (2026-12-15 09:5x~) — **'지금' 창을 배차 건별로 — 관내 ±15분 / 관외·장거리 ±60분 + 골드 반짝임 통일** (앱 · TV · 피클 미니앱)

사용자 지시: **"관내는 15분, 관외는 60분", "해당시간 이용자 말하는거다", "똑같은시간대 여러명이면 다같이 반짝이기능"**,
그리고 TV 사진과 함께 **"해당시간 이용자만 2칸(1째칸 시간·이름 / 2째칸 출발지 - 목적지), 나머지는 1칸으로 동결"**.

### 1) 시간 창 — 앱·TV·피클 미니앱이 같은 함수 하나로
- `src/core.js` 에 `NOW_WIN_IN = 15` · `NOW_WIN_OUT = 60` · `nowWinMin(route)` 추가 — 구간에 관외 지명(`LONG_PLACES`)이 있으면 60, 없으면 15.
  core.js 는 앱(`index.html`)과 TV(`tv.html`)에 그대로 인라인되므로 두 화면의 판정이 **한 곳**에서 온다.
- `src/app.js` `nowKeys()` — 예전 `NOW_BEFORE/NOW_AFTER`(10/10) 대신 **줄마다** `nowWinMin(runs[j].route)` 를 쓴다.
  같은 시각 여러 명이면(같은 차량·다른 차량 모두) 키마다 표시하므로 **전원이 동시에** 반짝인다.
- `src/tv.html` `drawCols()` — `var win = nowWinMin(runs[j].route);` 로 `past`/`nows` 분류(예전 NOW_BEFORE/NOW_AFTER 삭제).
- 피클 미니앱(`work/app/index.html`)에는 `LONG_PLACES`·`longPlaceHit`·`nowWinMin` 을 포트하고 `nowKeys` 를 같은 규칙으로 바꿨다
  (없던 함수라 새로 넣었다 — 목록·판정이 core.js 와 같다). 테스트용 `window.__NOWMIN`·`window.__TODAY` 훅도 앱과 같게 두었다.
- 시간 없는 줄(화요일 노래교실)은 예전과 같이 '지금'에서 뺀다.

### 2) 골드 반짝임 통일
- 앱(`src/shell.html`)·피클 미니앱: 파란 `.r.now`/`.nw` 를 **샴페인 골드**(`#FFF8E1 → #FFFDF4 → #FDEFC6` 그라데이션 + `#E9B01F` 테두리 +
  왼쪽 골드 기둥(`inset .19rem 0 0 0 #E9B01F`) + 흐르는 광택 `nowSheen` 2.6s + 발광 `nowPulse` 1.9s + 골드 `지금` 배지 `#FBD863→#E9B01F`)로 교체.
  줄 높이(50.8px)·글자 크기·여백은 손대지 않았다(배경 위치·그림자·테두리 색만 움직인다). 어두운 테마·동작 줄이기 규칙도 골드로 맞췄다.
- TV(`src/tv.html`): `.run.now` 를 앱과 같은 팔레트(`#FFFDF6/#FFF8E1/#FDEFC6`, 테두리 `#E9B01F`, 발광 `rgba(201,148,19,…)`)로 맞추고,
  `지금` 배지에 `.nwb` 클래스를 주어 앱 배지와 같은 골드로 통일했다.

### 3) TV — 지금 카드만 두 줄(나머지는 한 줄 동결)
- `runHtml(r,'now')` 는 `<span class="tm">시간</span><span class="nm">이름</span><span class="rt">출발지 - 목적지</span><span class="tag nwb">지금</span>`
  를 그대로 내고, CSS `.run.now{grid-template-areas:"tm nm tag" "rt rt rt"}` 가 **1째 줄 시간·이름(+배지) / 2째 줄 구간**으로 배치한다.
  구간이 비면 `run now one` 으로 한 줄. 지금이 아닌 카드는 예전 한 줄(`→`) 그대로다.
- 지금 카드의 `max-height` 를 6.8rem → 8.4rem 으로 늘려 두 줄이 잘리지 않게 하고, `fitNowRoute` 가 구간 글씨(`--rk`)를 줄여 넘침을 막는다.

### 4) 회귀 테스트 (전부 0실패)
- `sttest/harness.js` **1398 0실패** — 창 경계(관내 -16/‑15/0/+15/+16, 장거리 ‑61/‑60/+60/+61) · 같은 시각 2명(15:10 김성님·전예은) 동시 반짝임 ·
  골드 CSS(기둥·발광·배지·다크·동작 줄이기) · 줄 높이를 건드리지 않음.
- `tools/tvtest.py` **383 0실패** — 09:12 에 지금 4건(관내 3 + 장거리 08:20) · 지난 2건 · 관내 ±15 경계 · 장거리 ±60 경계 ·
  지금 카드만 두 줄 격자 · 다른 카드는 `grid-template-areas` 없음(한 줄 동결) · 지금 카드 구간은 ` - `, 다른 카드는 `→`.
- `build_ui/tests.js`(`test.py`) **187항목 OK** — 피클 미니앱도 같은 경계·같은 시각 다수·골드 CSS.
- `parity 35` · `installtest 59` · `xlsxtest 17` · `build_ui/movetest.py OK` 0실패.
- `build_ui/api_test.py` 는 **실제 시트**를 읽는 라이브 점검이고, 오늘 시트에 `12-14` 탭이 없어(12-15 만 있음) 예전부터 실패한다 — 이번 변경과 무관.

### 5) 배포
- `sw.js` **v42**. `hn-puls/hn-puls.github.io` main 에 올리고 `tv-ver.json` 도 새 값으로 갱신(TV 는 60초 안에 스스로 새로고침).
- 피클 미니앱 `f86e48e9-e28e-41e7-a0e8-6316268bd904` 도 `mini-app update` 로 같은 화면을 올린다.

## v49 (2026-12-15 09:3x~) — **배차 수정에서 차량·날짜를 바꾸면 '옮기기'(add → del)** (앱 · 피클 미니앱)

사용자 제보: **"박찬영 9시10분꺼 3329에서 3439로 바꾸려고 했는데 안바뀐다?"** — 화면에 `row not found (edit)` 토스트가 뜨고 시트 그대로 되돌아갔다.

### 1) 원인
- `saveEdit()` 이 차량(`EDIT.veh`)·날짜를 바꿔도 그냥 `op:'edit'` 으로 보냈다. `edit` 은 **요청에 실린 차량 번호 열**(새 차량 3439)에서
  `matchTime`·`matchName`(옛 행의 9:10·박찬영)을 찾는다 → 새 열에 없으니 `row not found (edit)` → `syncOut` 이 `undo` 로 되돌렸다.
- 같은 이유로 기기 수정 기록(`EDITS`)의 `src` 매칭도 새 차량으로 찾아 옛 행을 못 찾았다.
- 미니앱(`app.py` `edit_dispatch`)도 같은 구조였다 — 옛 키의 날짜로 탭을 잡고 새 차량 열에 `edit` 을 보내 실패하면 `add` 로 한 번 더 보내
  **옛 행이 그대로 남은 채 새 자리에 한 줄 더** 생겼다(중복).

### 2) 고침 — 앱(`src/app.js`, 배포된 Apps Script v20 은 그대로)
- 저장할 때 차량(`String(EDIT.veh)!==String(EDIT.oveh)`) 또는 날짜가 바뀌면 `op:'move'` 로 보낸다(`syncOut` → `moveOut`).
- `moveOut`: **① 새 탭·새 차량에 `add`(매칭값 비움) → 성공 확인 → ② 옛 탭·옛 차량에서 `del`(시트 원본 값으로 매칭)**.
  - `add` 가 실패(`ok:false`·`unauthorized`·`readonly`·네트워크·로그아웃)면 **`del` 을 보내지 않고** `revertEdits(snap)` 로 저장 전으로 되돌리고 이유를 토스트로 보여 준다.
  - `del` 이 실패하면 `'새 자리에는 넣었어요 · 옛 행은 지우지 못했어요 …'` 로 알리고(숨기지 않음) **양쪽 탭을 다시 읽어** 화면을 시트에 맞춘다.
  - `del` 의 `row not found (already gone)` 은 지울 것이 없었다는 뜻이라 성공으로 본다.
  - 응답을 못 읽는 환경(`sent`)이면 새 탭을 다시 읽어 **확인된 뒤에만** 지운다.
  - 두 탭을 다 읽은 뒤(`reloadTabThen` — 기기 기록은 건드리지 않는 읽기) 옮긴 기록을 정리(`dropMoveRec`)해 `refreshTabThen` 이후에도 화면=시트로 깔끔하다.
  - 옮긴 기록에는 `oveh`·`otab` 을 남기고, `findRunForRec` 이 새 차량이 아니라 **옛 차량**에서 옛 행을 찾게 고쳤다.
- 차량·날짜가 그대로면 예전처럼 `op:'edit'` 한 번(그대로 동작).

### 3) 고침 — 피클 미니앱(`work/app/app.py` · `work/app/index.html`)
- `edit_dispatch`: 화면이 보낸 `date` 로 새 탭을 잡고, 키가 가리키는 **옛 날짜·옛 차량**과 다르면 `moved` — 새 탭·새 차량에 `add` 성공 뒤에만 옛 탭·옛 차량에서 `del`.
  `add` 실패는 502(옛 행 그대로), `del` 실패는 `warn` 을 응답에 실어 화면이 그대로 토스트로 보여 준다. 두 탭을 다시 읽고, 메모·번호 덧그림(`rowmeta`)도 새 키로 옮긴다.
- 화면(`index.html` `saveEdit`)은 `j.warn` 이 있으면 '시트에서 고쳤어요' 대신 그 문구를 띄운다.
- 예전 방식(시트 탭이 없는 날짜의 로컬 기록 `edits.db`)도 수정에서 `date`·`veh` 를 함께 바꾸도록 했다.

### 4) 회귀 테스트
- `sttest/harness.js` 새 절 **v49** — 시트 쓰기를 실제로 반영하는 스텁(`DISPATCH_STUB`, Apps Script `applyDispatch` 규칙: 차량 열 → 이름+시간 매칭 → 빈 줄에 add) 추가.
  검사: 09:10 박찬영 3329→3439 → `add(3439)` → `del(3329, match 9:10·박찬영)` 순서·`add` 매칭값 빈 값·화면 3329 6건/3439 2건·옮긴 뒤 기기 기록 0건 · 날짜 13:05 12-14→12/11 두 탭 · `add` 실패 시 `del` 없음+화면 복구 · `del` 실패 시 경고+양쪽 재읽기+두 줄 그대로 · 같은 자리면 `edit` 1회.
- `build_ui/tests.js` **J2** — 화면이 **옛 키**(`s|2026-12-14|3329|9:05|김금숙`)로 PUT 하고 본문에는 새 차량·새 날짜를 싣는지, `warn` 이 토스트로 보이는지.
- `build_ui/movetest.py`(신규) — Flask 클라이언트 + `script_post` 스텁으로 백엔드 순서 검사(차량만·날짜+차량·add 실패·del 실패·같은 자리). 시트에는 아무것도 쓰지 않는다.

### 5) 검증 (전부 0실패)
- `sttest/run.py` **1390 0실패** · `parity 35` · `installtest 59` · `tvtest 373` · `xlsxtest 17` · `build_ui/test.py 166` · `build_ui/movetest.py OK`.
  `gstest 347통과/5실패` 는 이번과 무관한 기존 실패(고정 스냅샷의 탭 목록에 `예약현황`·`활동기록` 이 없음) — `apps-script.gs` 는 손대지 않았다.
- `sw.js` **v41**. 실제 시트(박찬영 09:10)는 건드리지 않았다 — 옮기기 검증은 전부 스텁으로만 했다.

## v48 (2026-12-15 06:3x~06:5x) — **달력 칸 날씨 아이콘 전일 표시(맑음·구름·흐림까지)** (앱 · 피클 미니앱)

사용자 지시: **"다표시해놔"** — 비·눈뿐 아니라 맑음·구름·흐림도 달력 칸에 날씨 아이콘을 다 보이게.

### 1) 원인 — 비·눈만 골라 담았다
- `src/app.js` `wxfKind(code)` 가 눈(71~77·85·86)만 `snow`, 비(51~67·80~82·95~)만 `rain` 으로 돌려주고
  **0·1(맑음)·2(구름 조금)·3·45·48(흐림·안개)는 빈 값**을 돌려줬다 → `wxfLoad` 가 그 날짜를 `WXF.days` 에 넣지 않아
  12/21(맑음)·22(흐림)·23(구름 조금) 칸이 비어 있었다(라이브 예보 코드 1·3·2).

### 2) 고침 (`src/app.js` · `src/shell.html` · 피클 미니앱)
- `wxfKind` — WMO weather_code 전체를 다섯 종류로: **0·1 `sun` · 2 `part` · 3·45·48 `cloud` ·
  51~67·80~82·95~99 `rain` · 71~77·85·86 `snow`**. `wxfIcon` 도 `☀️ ⛅ ☁️ 🌧️ ❄️` 로 늘렸다.
- 캐시 키 `ds.wxf.v1` → **`ds.wxf.v2`**: 기기에 남은 v1(비·눈만 담긴) 캐시를 30분 기다리지 않고 바로 새로 받는다.
- 아이콘 글자 `.5rem`·불투명도 `.95` → **`.6rem`·`1`**: 모든 칸에 아이콘이 생기니 작고 흐려 보여 한 단계 키웠다(상자는 `.7rem` 그대로).
- **피클 미니앱**(`f86e48e9…`, `work/app/index.html` · `work/app/app.py`): 페이지에는 같은 표(`DATA.wxf` → `wxfIcon`),
  백엔드에 `wxf_days()` 추가 — Open-Meteo `daily=weather_code` 를 **30분 파일 캐시**(`cache/wxf.json`)로 두고
  `model`/`api/load` 응답에 `wxf` 를 넣는다. 요청당 10초 제한을 넘지 않게 `timeout=3`.
  (미니앱 페이지는 바깥 네트워크를 못 쓰므로 날씨는 백엔드가 받아 모델로 준다.)

### 3) 검증 (전부 0실패)
- `sttest/run.py` **1351 0실패** — 신규 8항목: 코드→종류 18값 · 쓰는 WMO 코드에 빈 값 없음 · WMO 에 없는 코드(4·50·89·150)는 빈 값 ·
  종류→이모지(☀️ ⛅ ☁️ 🌧️ ❄️)·예보 없는 날 빈 값 · 12/21·22·23·24 칸에 아이콘 렌더 · 캐시 키 v2 · 일별 응답 파싱·저장.
- `build_ui/test.py` **159 OK** — 신규 7항목: `.wxi` CSS · 15 ☀️ · 16 ⛅ · 17 ☁️ · 18 🌧️·19 ❄️ · 30일 아이콘 없음 · 아이콘 6칸.
- `parity 35` · `installtest 59` · `tvtest 373` · `xlsxtest 17` 0실패.
- **라이브 384×821**(`frame.html` 임시 프레임 → 관리자 세션, 2026-12-15 06:48): 12월 **31칸 높이 전부 48.95px**,
  7열 **48.63px**, `scrollWidth 384 = innerWidth`, 칸 내용 넘침 0, **아이콘–날짜 배지 겹침 0**(오른쪽 여백 0.83px).
  아이콘: 15·16·17 🌧️ / 18 ☁️ / 19·20 ❄️ / **21 ☀️ / 22 ☁️ / 23 ⛅** / 24 🌧️ / 25 ☁️ / 26 🌧️ — 27~31은 12일 예보 밖이라 없음.
  (아이콘 상자가 칸 오른쪽으로 1px 넘지만 절대 배치라 글리프는 잘리지 않고, 글자·점·바닥 슬롯 위치는 그대로.)
- 캡처: **`downloads/hn-puls-달력-날씨아이콘-384x821-2026-12-15.png`**(확대 `downloads/hn-puls-달력-날씨아이콘-확대-2026-12-15.png`).
- 피클 미니앱: `mini-app update` 로 페이지·백엔드(app.py·sheetparse.py) 올림 → 백엔드 첫 `api/load` **200(3.4초)**,
  응답 `wxf` 12일(15~26) 확인.
- 배포: `hn-puls/hn-puls.github.io` main `e606024`(코드 전체 매핑, sw v39) → **`376e345`**(아이콘 크기, sw v40). 임시 `frame.html` 은 검증 뒤 삭제.

## v48 (2026-12-15 06:4x) — **TV 배지가 시트를 따라간다: 묵은 수급자·재가 배지 제거** (TV만 · 앱·미니앱 그대로)

사용자 지적(2026-12-15 06:35 TV 캡처): **"박찬영은 수급자아닌데"**. 12-14 전수 점검에서 잡아 둔
"TV `T.tags` 가 초기화되지 않아 명부에 없는 박찬영·임평규에게 수급자·2회차 유료가 붙는" 결함이 원인.

### 1) 원인 — 두 가지가 겹쳤다
- **합치기만 하는 명부 반영**: `loadRoster()` 가 받은 태그를 `T.tags[name]` 에 `s=1`/`j=1` 로 **더하기만** 했다
  (초기화 없음). 시트에서 '수급' 글자를 지우거나 재가가 끝나도, 한 번 붙은 배지는 그 TV가 켜져 있는 한 안 사라졌다.
- **캐시가 묵은 태그를 되살림**: `cacheSave()` 가 `tags` 를 저장하고 `cacheLoad()` 가 나이를 안 보고 되살렸다.
  새로고침해도 잘못된 배지가 그대로 돌아왔고, 그 상태로 다시 저장돼 영구히 남았다.
- 실제 명부 확인(2026-12-15, `action=read`): `이용자 입력셀` 박찬영 줄은 `요일=월~금 / 시간=09:3013:30` 뿐이고 '수급' 글자 없음,
  `시각회원 입력셀` 임평규 줄에는 수급·재가 칸 자체가 없다. 라이브 TV `T.tags` 48명 vs 새로 파싱한 `rosterTags()` 46명 —
  차이 2명이 정확히 박찬영·임평규였다.

### 2) 고침 (`src/tv.html` 세 곳)
- `loadRoster()` — 받은 태그를 새 객체 `nt` 에 모아 **통째로 갈아 끼운다**(`T.tags = nt`).
  · 아무 탭도 못 읽었으면(서버 끊김) 캐시 태그를 그대로 지킨다. · 한 탭이라도 못 읽었으면 `tagsAt` 을 잠그지 않고 다음 5초 갱신에 재시도.
- `cacheLoad()` — 태그는 **받은 지 10분(ROSTER_MS) 안**일 때만 되살린다(`tagsAt` 필요). 되살려도 `tagsAt` 은 0 그대로 두어 곧바로 새로 읽는다.
  예전 캐시(`tv.data.v1`, `tagsAt` 없음)의 태그는 아예 쓰지 않는다 — 사무실 TV를 손대지 않아도 잘못된 배지가 사라진다.
- `cacheSave()` — `tagsAt` 도 함께 저장.

### 3) 검증
- `tools/tvtest.py` **373 통과 / 0 실패**(이전 362). 새 항목: 명부에 수급자로 적으면 배지·2회차 유료가 붙는다(기준) ·
  **명부에서 수급자를 지우면 박찬영 배지·2회차 유료가 사라진다** · 옆 사람(김금숙 재가) 배지는 그대로 ·
  명부에서 이름이 빠지면 배지도 사라진다 · 10분 지난 캐시 태그는 안 그린다 · 시각 없는 옛 캐시 태그도 안 그린다 ·
  끊겼다 붙으면 배지가 돌아온다 · 캐시에 `tagsAt` 을 남긴다.
- 시험 도구: '시각회원 입력셀' 스텁을 빈 응답(`''` = 실패로 읽힘)에서 **머리글만 있는 CSV**(실제와 같음)로 바꿨다. `이름.replace` 는 첫 개만 바꾸므로 `split/join` 으로 고쳤다.
- 나머지 0실패: `sttest/run.py` 1351 · `parity.py` 35 · `tools/sttest.py` 67 · `installtest` 59.
  (`tools/gstest.py` 는 오늘 347/5 — 이번 변경과 무관. `work/standalone` 원본에서도 같은 5건이 실패한다: 기준 탭이 `12-14` 인데 오늘이 12-15 라 날짜 기반 항목이 어긋남.)
- 라이브 `https://hn-puls.github.io/tv` 1920×1080: 박찬영(09:10·13:05)·임평규(10:00·13:00) 배지·2회차 유료 없음,
  실제 수급자·재가(김일호·박현자·정석기·송철섭 등) 배지는 그대로 — 캡처 `downloads/hn-puls-TV-박찬영-배지수정-1920x1080-2026-12-15.png`.
- 판 이름 `tv261214` 그대로, TV_VER `tv261214-20261215T064431-c8d0b6445a` · `tv-ver.json` 도 같은 값(열려 있는 TV 60초 안에 자동 새로고침).

## v47 (2026-12-15 06:3x) — **TV 예약 칸 수급자·재가 배지를 이름 옆 한 줄로** (TV만 · 앱·미니앱 그대로)

사용자 지시(2026-12-14 TV 예약 칸 캡처와 함께): **"칸이 비효율적이야 아래칸에 수급자 재가 쓰지말고 칸뛰우지말고 이름옆에 쒀줘"**.
2026-12-15 에 전체 디자인 개편 초안(`qt12.png`)에는 "너무 화려해 바꾸지마", "수급자 재가만 진행해" — **디자인(tv261214)은 그대로 두고 이 한 곳만** 고쳤다.

### 1) 원인 — 예약 줄 이름 칸만 flex-column
- `.rrow .rn.hb{display:inline-flex;flex-direction:column}` 이라 배지가 이름 **아래** 줄로 떨어져
  그 줄만 두 줄이 됐다(라이브 실측: 배지 있는 줄 **48.2px**, 없는 줄 27.3px — 13줄 중 5줄).

### 2) 고침 (`src/tv.html` CSS 한 곳)
- `.rrow .rn.hb{display:inline-flex;flex-direction:row;align-items:center;gap:.34em;max-width:100%;overflow:hidden}` — 이름 **옆**.
- `.rrow .rn.hb .nn{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}` — 긴 이름은 이름만 …로 줄어든다.
- `.rrow .rn.hb .tgs{flex:0 0 auto}` — 배지는 줄어들지 않는다.
- 배차 카드(`.run .nm.hb`, 왼쪽 차량 칸)는 **손대지 않았다** — 그쪽은 배지가 아래 줄이어도 줄 높이가 83.2px 로 똑같고(배지 없는 줄과 동일),
  가로 공간이 빠듯해 인라인으로 바꾸면 구간 글이 밀린다. 사용자 지시도 오른쪽 예약 칸이었다.

### 3) 검증
- `tools/tvtest.py` **362 통과 / 0 실패** — 새 항목 4개: `flex-direction:row`(column 아님)·이름 …줄임·배지 flex 고정·배지 CSS 존재.
- 나머지도 0실패: `sttest/run.py` 1343 · `parity.py` 35 · `installtest` 59 · `xlsxtest` 17 · `build_ui/test.py` 152.
- **라이브 1920×1080**(F11·dpr 1·기본 글씨, `https://hn-puls.github.io/tv`, 06:35):
  예약 13줄 **전부 27.3px**(이전 48.2/27.3 섞임) · 배지 5개 모두 `sameLine` · 세로 넘침 0 · 가로 잘림 0 · `--k` 1.
  같은 화면에 옛 CSS(`flex-direction:column`)를 잠깐 덮어 재 보니 배지 줄만 48.2px — **줄당 20.9px, 다섯 줄 104px**가 줄었다.
  글씨 **+15%**에서도 배지 인라인 유지·자동 축소(`--k` 0.897)로 27.7px 균일·구간 잘림 0.
- 캡처: `downloads/hn-puls-TV-예약배지-이름옆-1920x1080-2026-12-15.png`(전체) · `downloads/hn-puls-TV-예약칸-확대-2026-12-15.png`(예약 칸).
- 판 이름 `tv261214` 그대로, TV_VER `tv261214-20261215T063326-5b42de14f6` · `tv-ver.json` 도 같은 값(열려 있는 TV 60초 안에 자동 새로고침). 커밋 `16416eb`.

## v46 (2026-12-15 04:0x~04:3x) — **달력 오와열·글자 잘림 수정** (앱 v46 · 피클 미니앱)

사용자가 2026-12-14 23:41에 달력 탭 캡처와 함께 "또 오와열 안맞아"라고 지적. (주간 사용량 소진으로 04:00 충전 뒤 착수)

### 1) 원인 — 정사각형 칸 안에서 flex 가 자식을 줄였다
- `.gd{aspect-ratio:1/1; overflow:hidden; display:flex}` 에 내용(숫자 배지 1.72rem + 점 + 일정 글)이 넘치면,
  flex-shrink 기본값 1 때문에 **`.n`(숫자 배지)과 `.hol`(일정 글) 상자가 실제로 줄었다**.
  · 일정 글이 있는 칸은 배지가 줄어 숫자가 위로 떠오르고, 없는 칸은 그대로 → **줄마다 숫자 높이가 달라짐**(사용자 캡처의 7·8·11·18).
  · `.hol` 은 실측 상자 7.34px vs 내용 9px → **글자 아래가 잘림**(사용자 캡처의 '박대리 연'·'크리스마스').
  · `.marks{flex-wrap:wrap}` 이라 점이 많은 날은 두 줄이 되어 아래 글을 더 밀었다.

### 2) 고침 (`src/shell.html`) — 세 칸 고정 슬롯
- `.gd{min-height:3.06rem; padding:.18rem .04rem .1rem; gap:.03rem}` + **`.gd > *{flex:0 0 auto}`** — 자식이 줄지도 밀지도 않는다.
- ① 숫자: `.n{min-width·height:1.52rem}` 고정 높이 → **모든 칸의 숫자가 같은 수평선**(오늘·선택 배지는 그대로).
- ② 점: `.marks{height·min-height:.34rem; flex-wrap:nowrap; overflow:hidden}` — 개수가 달라도 한 줄.
- ③ 일정 글: `.hol{height:.72rem; line-height:.72rem; margin-top:auto}` — **상자 높이 = 줄 높이**라 잘리지 않고, `margin-top:auto` 로 칸 바닥에 붙는다(글이 없는 날은 슬롯만 비어 숫자는 그대로).
- 날씨 아이콘: `.wxi` 를 `width·height:.7rem` 상자 안 가운데로 — 모서리에서 이모지가 잘리지 않고, 숫자 배지와도 겹치지 않는다.
- 연락처 보호자 번호가 쓰는 `.crow .cp .gd` 되돌림 규칙에 `min-height:0; padding:0` 추가(새 규칙이 행을 키우지 않게).
- 피클 미니앱(`work/app/index.html`)도 같은 구조(숫자·점·글 고정 슬롯, `min-height:2.78rem`)로 맞추고, `grid7` 을 `minmax(0,1fr)` 로 바꿨다.

### 3) 검증
- `sttest/run.py` **1343 0실패**(달력 칸 검사 11항목 신규: 자식 flex:0 0 auto · 고정 최소 높이 · 숫자 줄 고정 · 점 한 줄 · 글 상자 높이=줄 높이 · 바닥 슬롯 · 31칸 모두 [숫자][점] 슬롯).
- `installtest 59` · `tvtest 358` · `parity 35` · `xlsxtest 17` · `build_ui 152` 0실패.
  `gstest 347통과/5실패` 는 이번 변경과 무관 — 시트 쪽 데이터가 바뀌어(탭 목록에 `활동기록` 등 추가, 12/14 스냅샷 내용 변화) 생긴 기존 실패이고 `apps-script.gs` 는 손대지 않았다.
- **라이브 384×821 (2026-12-15 04:13, 관리자)**: 날짜 칸 31개 높이 전부 **48.95px**, 숫자 상단 y값이 **줄마다 5개 값(5·7·7·7·5칸)** 으로만 나뉨 = 같은 줄 숫자 1px도 안 틀어짐.
  글자 잘림 0(`.hol` clientHeight 12 = scrollHeight 12), 칸 넘침 0, 아이콘-숫자 겹침 0. 글자 크기 `lg`(19px)에서도 칸 높이 58.1px 통일·잘림 0.
  캡처: `downloads/hn-puls-달력-오와열-384-2026-12-15.png`, `downloads/hn-puls-미니앱-달력-오와열-384-2026-12-15.png`.
- 배포: 앱 `hn-puls/hn-puls.github.io` main **6e62fa4**(sw v38). 검증 프레임(`frame.html`·`frame2.html`·`calmini.html`)은 검증 뒤 삭제.

## v45 (2026-12-14 22:5x~23:3x) — **예약현황 카드 초슬림(한 화면 7건)** · **필터 칩 잘림 수정** · **연락처 수급자·재가 배지** (앱 · 피클 미니앱)

사용자 지시: 예약현황 화면 캡처와 함께 "예약현황 쓸데없이 빈공간이 많아 심플하게 정리 잘해줘".
이어서 "연락처 탭에서 '박현자'를 찾으면 카드에 수급자·재가 배지가 없다 — 이름 옆에 넣고 상세 모달에도" 추가 지시.

### 1) 필터 칩이 헤더에 반쯤 가려지던 원인 — 탭 전환 스크롤
- 라이브 실측: 배차 탭에서 147px 내려 둔 채 예약 탭으로 들어가면 `.resbar` 상단이 **-55px**(137px 가림).
  `setTab()` 이 `renderAll()` 뒤에 스크롤을 되돌리지 않아 **앞 탭의 스크롤이 그대로 남았다**.
- 고침: `setTab()` 끝에 `window.scrollTo(0,0)`. 384×821 실측 scrollY 0 · 가림 0.

### 2) 예약 카드 초슬림 (`app.js resCard`, `shell.html`)
- 1줄: `[오늘/D-N]` · `12/16 (수)` · `13:30` · **이름** · `수급자/재가` · `관내/장거리`
- 2줄: `북일 → 해남 터미널 · 15:30 종료 · (수)` — 구간도 비고도 없으면 줄 자체를 만들지 않는다(`.rsub`)
- 3줄: `[배차 넣기][수정][삭제]` + 오른쪽에 상태(고정·배차완료일 때만)·차량(미정/3329)
- 뺀 것: 이름 아래로 떨어지던 배지, 늘 뜨던 `미정 · 예약` 줄, `예약` 중복 텍스트
- 함정 둘: 구분점에 `.sep` 을 쓰자 배차 탭 칸막이용 전역 `.sep{display:flex;padding:…}` 가 걸려 구간줄이 3줄로 벌어졌다 → `.rdot`.
  `.btn{margin-top:.8rem}` 이 액션줄을 40px 로 만들던 것도 `.ract .btn{margin-top:0}` 로 잡았다.
- 실측(384×821 라이브): 카드 70.7px(구간 없음)·89.6px(구간)·114.1px(연차 경고) — **한 화면 7건**(이전 2.5건).

### 3) 연락처 수급자·재가 배지
- `crow()`: 이름 `<b>` 와 배지를 `.cnm` 한 줄에(긴 이름은 말줄임). 상세 시트는 이름 아래 `.ctags`.
- 데이터는 이미 `M.contacts[].s/.j` 에 있었다(명부 `이용자 입력셀` 태그) — 새 조회 없음.
- 피클 미니앱(`f86e48e9…`)도 같은 자리(`crow`, `c_tags`)에 반영. 백엔드 `api/contacts` 가 s/j 를 이미 내려준다(309명, 박현자 j=1 · 정석기 s=1 확인).

### 4) 테스트·배포
- 앱 1326 / 코어 67 / TV 356 / 설치 59 / Apps Script 352 / parity 35 — **모두 0실패**.
- 앱 `index.html` · `sw.js` **v32**. 커밋 `9008ea0` → `846c4b3`(.sep→.rdot) → `13ce95a`(버튼 여백) → `95407a5`(배지 크기) → `c66c42d`(임시 프레임 삭제).
- 라이브 384×821: 예약 탭 7건·칩 안 잘림 / 연락처 '박현자' 검색에 `재가` / 상세 시트 `이용자 · 박현자 · 재가`.
- 캡처: `downloads/hn-puls-예약현황-심플개선-2026-12-14.png` · `browser/hn-puls-연락처-박현자-384x821-2026-12-14-231504.png` · `browser/hn-puls-연락처-상세-박현자-final-2026-12-14-231511.png`
- 미니앱: `mini-app update … --file work/app/index.html` (api/load 200 · pull 바이트 동일). 미니앱은 Pickle 앱 안에서만 열려 화면 캡처는 하지 못했다.


## v42 (2026-12-14 18:5x~19:1x) — **오후에는 오후 배차가 위로(오전은 아래로)** · **12:00 자동 전환** · **`지금` 배차 블링블링** (앱 · 피클 미니앱, TV 는 그대로)

사용자 지시: “시각앱에 오전이 지나면 오후 시간대가 위로 올라가고 오전 스케줄이 아래로 내려가게 해줄 수 있냐?”,
이어서 “해당시간 이용자 더 블링블링하게 해줘”(폰 앱·피클 미니앱).

### 1) 오전/오후 순서 — 오늘 오후(12:00~)에만
- `runGroup(mins, pmFirst)` · `pmFirstOn(dayId)` · `listRuns(d, filter, pmFirst)` (`src/app.js`).
  · 평소 `오전(0) → 오후(1) → 시간 없음(2)`. 오늘 오후에는 `오후(0) → 오전(1) → 시간 없음(2)`.
  · 묶음 안 순서는 그대로 — 전체 보기는 시간 오름차순, 차량 하나를 고르면 시트 순서(안정 정렬).
  · 시간 없이 이름만 적은 줄(화요일 노래교실)은 어느 쪽이든 맨 아래.
- `pmFirstOn` 의 조건 셋: ① 날짜가 있음 ② `M.today`(오늘) ③ `nowMinutes() >= 720`. 즉 **오늘 오전·다른 날짜·날짜 없음**은 예전 그대로.
- 칸막이는 줄 순서를 따라 그대로 나온다(오후 → 오전). 오늘 오후 화면에는 `오후`가 맨 위, `오전`이 그 아래.
- 줄 식별은 `data-key`(배차 key)라서 순서를 바꿔도 클릭·수정·전화·`지금` 강조가 그대로 맞는다(테스트 8건).

### 2) 12:00 자동 전환 (`groupTick`)
- 시트가 그대로여도 정오가 지나면 순서가 바뀌어야 한다. 5초 폴링(`pollTick`)이 맨 앞에서 `groupTick()` 을 불러
  `pmFirstOn(S.date)` 가 마지막으로 그린 값과 다르면 `renderBus()` 만 다시 부른다 — **시트를 읽지 않으므로 요청은 늘지 않는다**.
- 상세 시트가 열려 있으면 `PENDING_RENDER` 로 미뤄 두고 닫을 때(`closeSheet → renderAll`) 맞춘다.
- 자정(00:00)에 오늘이 바뀌어도 같은 길로 오전 순서로 돌아간다.

### 3) `지금` 배차 — 한눈에 확 띄게 (블링블링)
- 은은한 `nowPulse 2s` 하나 → **세 겹**: ① 흐르는 광택 `nowSheen`(2.6s, `background-position` 만 이동) ② 발광 `nowPulse`(1.9s,
  바깥 `0 0 26px 6px` 번짐 + 테두리) ③ 왼쪽 파란 기둥(`inset .19rem 0 0` — 그림자로 그려 여백을 먹지 않는다).
- `지금` 배지도 `nowBadge`(1.9s)로 같이 빛난다(진한 파랑 그라데이션 + 흰 테두리 + 번지는 링).
- **줄 높이·글자 크기·여백은 그대로** — 384×821 실측 모든 줄 **50.8px**(지금 줄도 50.8px), 배지 높이 17.6px.
- `prefers-reduced-motion` 이면 애니메이션 없이 같은 강조(기둥·테두리·그림자). 어두운 테마도 같은 세기로.

### 4) 피클 미니앱(`f86e48e9…`, 원본 `work/app/index.html`)
- 같은 규칙을 그대로 넣었다 — `runGroup`·`pmFirstOn`·`listRuns(…, pmFirst)`, `groupTick`(시트를 닫을 때 다시 본다), 같은 `nowSheen`/`nowPulse`/`nowBadge` CSS.
- `mini-app update` 로 배포(백엔드 `api/load` 200, 3,586ms). `mini-app pull` 로 받은 페이지가 원본과 바이트 동일.

### 5) 검증 — **앱 1263 / 코어 파서 55 / TV 344 / 설치 59 / Apps Script 352 / parity 35, 모두 0실패**
- `work/sttest/harness.js` **50번 묶음 47건 신규**: 오후 13건 순서(13:05→13:30→15:10→15:10→15:30→08:00→…→10:40),
  칸막이 `['오후','오전']`, 12:00 경계(11:59 거짓·12:00 참), 다른 날짜·날짜 없음 거짓, 오늘 오전은 예전 그대로,
  5988 필터(15:10 두 건 위·08:00 아래, 묶음 안 시트 순서), 줄 키·상세·수정 창 매핑(13:05/양관영), 12:01 `groupTick` 자동 전환 +
  요청 수 그대로, 바뀐 게 없으면 다시 그리지 않음, 시간 없음 줄은 늘 맨 아래, `runGroup` 단위, 지금 강조 유지, 새 CSS(광택·발광·
  기둥·배지·줄 높이 불변·동작 줄이기).
- 기존 49번 묶음의 펄스 검사는 새 값(`nowSheen 2.6s, nowPulse 1.9s`)으로 갱신.
- `parity.py` 는 1건 실패가 **v41 부터 있던 것**이라 함께 고쳤다 — 파이썬 `parse_roster` 에 `today` 를 넘기지 않아
  재가 기간(송철섭·임청호 `26.08.01~27.07.31`)이 파이썬에서만 빠졌다(앱 동작은 정상, 테스트 호출만 문제).
  `core.js` 주석의 백틱 3개도 `` ` `` 금지 검사에 걸려 따옴표로 바꿨다.
- `live_urls.py` 는 **시트에서 12-14 탭이 사라져**(19:05 현재 탭: 12-15·달력·27년 01/02월·명부·공휴일·예약현황) 지금은 돌지 않는다 — 이번 변경과 무관, `expected_model.json` 도 그 상태.

### 6) 배포·라이브 실측
- 앱 `index.html` · `sw.js` **v29** — 커밋 `247d72a`. TV(`tv.html`·`tv-ver.json`)는 손대지 않았다.
- 19:08 `https://hn-puls.github.io/` 384×821(임시 `/frame.html`, 확인 후 삭제) — 12/15 15건:
  · **오후(13:00 지금 임평규·13:05 지금 박찬영) → 오전(09:10·10:00) → 시간 없음 11건**, 칸막이도 오후 → 오전.
  · 지금 두 줄: 파란 그라데이션 바탕·왼쪽 기둥·번지는 발광·`지금` 배지, 줄 높이 50.8px(다른 줄과 같음).
  · 오전 시각(nowmin=600)으로 보면 09:10·10:00(지금) → 13:00·13:05 → 시간 없음 — 예전 순서 그대로.
  · 13:00 줄을 눌러 상세 `13:00 · 5988 임평규`, 수정 창 `2026-12-15 / 13:00 / 5988 / 임평규` 까지 확인(저장 안 함).
  · 어두운 테마에서도 같은 세기. `자동` 테마로 되돌려 둠.
- 캡처: `downloads/hn-puls-v42/앱-오후우선-384x821-2026-12-14.png` · `앱-오전순서-384x821-2026-12-14.png` ·
  `앱-지금-블링-확대-2026-12-14.png` · `앱-지금-블링-다크-확대-2026-12-14.png`
- **주의(오늘 탭 없음)**: 19:05 현재 시트에 `12-14` 탭이 없어 앱은 12/15 를 연다(오늘이 아니므로 순서는 예전 그대로).
  라이브 오후 화면은 프레임이 앱의 테스트 값(`__TODAY`·`__NOWMIN`)만 12/15·13:00 으로 두고 찍었다.
- 같은 날 19:09 한 번, Apps Script 읽기가 실패해 gviz 폴백으로 떨어져 차량 이름이 `3329서달막김안자김덕모` 처럼 뭉개졌다(새로고침하면 정상).
  이번 변경과 무관한 예전 경로 문제.

## v41 (2026-12-14 17:20~17:4x) — **이름 아래 `수급자`·`재가` 배지** (앱 · TV · 피클 미니앱)

사용자 지시: “`이용자 입력셀` 시트에 적힌 수급자·재가를 앱과 TV 의 예약현황판·배차 스케줄표 **이름 아래**에 자동으로 보여 줘”.

### 1) 데이터 — 시트 `이용자 입력셀` (이름 뒤쪽 칸 전부)
- Apps Script `action=read` 로 받는 이 탭은 **한 사람 한 줄**(`성명 · 전화번호 · 목적지(집) · 보호자번호 · 요일 · 시간 · 재가기간 …`)입니다.
  gviz CSV 로 받으면 맨 윗줄이 `성명 강대웅 강성대 …` 처럼 뭉쳐 오지만, 앱·TV 가 실제로 쓰는 경로(Apps Script)는 줄이 맞습니다.
- 새 파서 `core.js` — `tagsOfText(칸, 오늘)` · `tagsOfRow(줄, 오늘)` · `rosterTags(그리드, 오늘)` · `tagBadges(tag)`:
  - `수급` → **수급자**, `재가`/`재가의료`/`재가의료급여` → **재가**.
  - `3월 21일까지 재가 끝`·`재가 종료` 처럼 **끝났다고 적힌 칸**은 재가에서 뺌.
  - `재가 25.08.29 26.08.28` 처럼 **기간 끝 날짜가 지난 칸**도 뺌(`연장`·`까지`·`부터`·`~` 가 있으면 남김). 이소례(재가 끝)·김정기(26.05.11 종료)가 빠지고, 송철섭(27.07.31)·박현자(27년 연장)는 남는다.
  - **동명이인·두 줄**은 태그를 합침(박현자 = `재가의료` 줄 + `재가 월6회 27년 연장` 줄 → 재가).
  - 이름 공백 차이는 무시(`김 일호` = `김일호`).
- 실제 시트(2026-12-14 17:33 현재) 기준 **46명**이 태그됨(수급자 21 · 재가 25, 둘 다는 없음) — 정창호(수급)·김일호(재가)·송철섭(재가)·정석기(수급)·박현자(재가).

### 2) 앱 (`index.html`) — 배차 스케줄표 · 예약현황판
- `parseRoster(grid, 오늘)` 가 이름별 `s`·`j` 를 담고, `buildModel` 이 연락처·배차 줄(`run.s`·`run.j`)까지 넘깁니다.
- 배차 한 줄: `<span class="n hb"><span class="nn">이름</span><span class="tgs"><i class="tg ts">수급자</i>…</span></span>` —
  `.n` 이 두 줄이 되어 배지가 **이름 아래**에 붙습니다(배지 없는 사람은 예전 그대로 한 줄, 높이 그대로).
- 예약 카드: 이름 `<b>` 안에서 같은 방식(초록 `재가` · 보라 `수급자`). 시트 `예약현황` 비고가 `재가` 한 마디면 배지와 겹치므로 감춥니다.
- `sw.js` 캐시 v28.

### 3) TV (`tv.html` · `/tv`) — 배차 칸 · 오른쪽 `예약·전달` 칸
- `loadRoster()` — `이용자 입력셀`·`시각회원 입력셀` 을 **10분에 한 번** 읽어 `T.tags` 에 담고(마지막 화면 캐시에도 저장) 바로 다시 그립니다. 5초 폴링은 명부를 건드리지 않습니다.
- 배차 카드·예약 줄·고정 운행 이름 아래 배지(`.nm.hb`·`.rn.hb`). 예약 칸 배지는 줄 글씨의 0.82em(1920에서 14.8px), 배차 칸은 0.5em.
- **넘침 방지**: `textW()` 가 배지 글자를 빼고 **이름만** 재도록 고쳐, 배지 때문에 글씨 배율이 꺼내려 내려가지 않습니다.
- 시트에 적힌 `(재가)`·닫는 괄호가 빠진 `(재가` 는 메모로 떼어 내 배지와 겹치지 않게 감춥니다(`noteDated` 의 괄호 정규식을 `\)?` 로).

### 4) 피클 미니앱 (`f86e48e9…`, 원본 `work/app/`)
- `sheetparse.py` 에 같은 규칙(`tags_of_text`·`tags_of_row`)을 넣고 `parse_roster(grid, 오늘)` 이 `s`·`j` 를 담게 함.
- `app.py` 가 명부 병합·배차 줄·연락처까지 태그를 넘기고, `index.html` 이 `nameCell()` 로 이름 아래 배지를 그립니다. `mini-app update` 로 배포(백엔드 `api/load` 200).

### 5) 테스트 — **앱 단위 55 / TV 344 / 설치 59, 모두 0실패**
- `tools/sttest.py`(신규 26): 수급자·재가의료·재가의료급여, `재가 끝`·`재가 종료` 제외, 기간 지난 재가 제외(26.08.28), 기간 남음·`연장`·`~` 유지, `수급 아님` 제외, 한 칸 안 여러 줄, 동명이인 합치기, 배지 HTML(없음/수급자/재가/둘 다), `buildModel` 이 연락처·배차 줄까지 태그를 넘기는지.
- `tools/tvtest.py`(신규 21): 태그 없는 배차표에 배지 없음(줄 모양 그대로), 이름 아래 재가·수급자 배지, 예약 칸 배지, 시트 `(재가)` 중복 감춤, 닫는 괄호 없는 `(재가`, 명부 10분 캐시(5초 폴링·10분 안 재읽기 없음), 명부 수정 반영, 잠금 화면에서 시트 안 읽기, 캐시에 남은 태그로 오프라인 첫 화면.
- fixture `tools/fixtures/roster-이용자.csv` 는 **Apps Script 로 받은 실제 줄 모양**으로 다시 만듦(13줄).

### 6) 배포·실측
- 앱 `index.html`(배지·메모 중복 제거) · `sw.js` v28 · `tv.html`/`tv/index.html` + `tv-ver.json`(자동 새로고침) — 커밋 `b52bba6` → `f304f71` → `bc4440f` → `d984a08`.
- 17:33 `https://hn-puls.github.io/tv` — `TV_VER 20261214T172828…`·`T.tags` 46명, 예약 칸에 김일호·박현자·송철섭 `재가`, 정석기 `수급자` 표시 확인.
  같은 화면이 17:36 에 **손대지 않은 채** `20261214T173403…`(배지 크기 조정) 으로 바뀌어 자동 갱신도 함께 확인됨.
- 17:35 앱 — 배차 `16:40 정창호` 이름 아래 `수급자`, 예약 `12/18 김일호`·`12/21 박현자`(재가)·`1/18 정석기`(수급자). 시트 비고의 `재가` 중복 없음.
- 캡처: `browser/hn-puls-TV-수급재가-1920-2026-12-14-173355.png`(전체) · `browser/hn-puls-TV-배지-확대-검증-2026-12-14-173632.png`(예약 칸) ·
  `browser/hn-puls-app-배차-1920-2026-12-14-173545.png` · `browser/hn-puls-app-예약-배지-1920-2026-12-14-173623.png`.

## v40 (2026-12-14 16:45~17:0x) — TV: **F5 없이 새 버전 자동 반영**(60초 감지) + **18:00 내일 배차표 재감지**(하루 1회)

사용자 지시: “TV 관제 화면에 앞으로 기능 업데이트·배포하면 F5 안 눌러도 TV가 스스로 새 버전으로 바뀌게 해줘”.
이어서 같은 작업에 조건 추가: “16:30 에 내일 시트가 아직 안 생겼으면 오늘 배차표로 버티고, **18:00 에도 그대로면 새로고침까지 해서**
새로 생긴 내일 시트를 띄우되 **하루 한 번만**(금요일 저녁·주말 전에 계속 깜빡이지 않게)”.

### 1) 빌드 — 버전 값과 `tv-ver.json` (`src/build_tv.py`)
- 빌드마다 `TV_VER = '20261214T165040-96e91b16d1'` 형식(**빌드 시각(KST·초) + 소스 해시 10자**)을 만들어 `src/tv.html` 의 `@@TVVER@@` 자리에 넣는다.
- 같은 값을 `tv-ver.json` (`{"v":"…"}` 한 줄, **35바이트**)으로 `tv.html` · `tv/index.html` 옆에 쓴다. 배포 폴더를 인자로 주면 양쪽에 같은 값으로 쓴다
  (`python3 src/build_tv.py ../deploy/haenam-bus` — `build_install.py` 와 같은 방식).
- 자리표시자가 남아 있거나 50바이트를 넘으면 빌드를 멈춘다. 기존 금지값(관리자 비밀번호·64자리 토큰) 검사는 그대로.

### 2) TV 화면 — 60초마다 확인, 다를 때만 한 번 새로고침 (`src/tv.html`)
- `verCheck()` — `fetch('/tv-ver.json?_=' + Date.now(), { cache: 'no-store' })` 로 **32바이트**만 받아 `TV_VER` 와 비교.
  `fetch` 가 없는 옛 TV 브라우저는 같은 XHR 로 확인하고, 둘 다 실패하면 아무것도 하지 않는다.
- **안전장치**: ① 응답 실패 · 빈 값 · JSON 아님 · `v` 없음 · 숫자 `v` · `@@` 자리표시자 · HTTP 4xx/5xx → **절대 새로고침 안 함**.
  ② `sessionStorage['tv.ver.try.v1']` 에 `{v, t, n}` 을 남겨 **같은 버전은 10분 간격 · 최대 3회**까지만 시도 — CDN 이 옛 `tv.html` 을
  계속 주는 동안 60초마다 새로고침이 도는 루프를 막는다(10분이 지나면 한 번 더 시도해 지연이 풀리는 대로 받는다).
  ③ 3회를 넘으면 그 버전은 포기하고, **다른 버전이 오면 다시 1회부터** 센다.
- `verStart()` 는 `start()` 가 아니라 `boot()` 에서 부른다 — **잠금 화면 상태로 밤새 둔 TV 도** 새 판을 받는다. 첫 확인은 5초 뒤, 그다음 60초마다.
- `/tv` · `/tv.html` · `/tv-ver.json` 은 원래 `sw.js` 가 가로채지 않으므로(`url.pathname.indexOf('/tv') === 0` → return) `location.reload()` 하면 바로 새 파일을 받는다.
  **실측**: `tv.html` 응답 헤더가 `cache-control: max-age=600` 이라, 새로고침이 옛 화면을 물고 도는 경우가 바로 이 10분 가드가 막는 상황이다.

### 3) 18:00 내일 배차표 재감지 (`RECHECK_AT = 18 * 60`, `SS_RECHECK = 'tv.recheck18.'`)
- 5초 폴링(`loadAll()`)이 끝나 `render()` 한 뒤 `recheck18()` 를 부른다. 조건은 모두 참일 때만:
  ① 18:00 이후 ② `targetISO()` 가 내일(16:30 이후) ③ `T.bad` 가 아님(방금 응답 성공) ④ **`sheetISO() === todayISO()`** (아직 오늘 배차표로 폴백 중)
  ⑤ `sessionStorage['tv.recheck18.<오늘>']` 이 비어 있음.
- 조건이 맞으면 그 키를 먼저 남기고 `location.reload()` — **하루 한 번**. 18:00 에 내일 시트가 끝내 없으면(금요일 저녁·주말 전) 다음 날이 될 때까지 다시 깜빡이지 않는다.
- 16:30~18:00 사이에 내일 시트가 생기면 5초 폴링이 그 자리에서 잡아 넘어가고(새로고침 없음), 그때는 18:00 조건(④)이 이미 거짓이라 새로고침하지 않는다.
- 18:00 에 서버가 끊겨 있으면(`T.bad`) 새로고침하지 않고 표시도 남기지 않는다 — 연결이 돌아온 첫 폴링에서 한 번 실행된다.

### 4) 검증
- `tools/tvtest.py` **323 통과 / 0 실패** (기존 273 + 신규 50). 신규: 빌드 산출물(`TV_VER` 형식·한 곳 정의·`tv-ver.json` 50바이트 미만·값 일치) /
  같은 버전 유지 / 새 버전 1회 새로고침 · 시도 기록 / 실패·빈 값·공백·JSON 아님·`v` 없음·숫자 `v`·자리표시자·404·500 아홉 경우 무시 /
  60초·10분·20분 재확인에도 1회뿐 / 10분 뒤 2번째 시도·3회 상한 / 다른 버전이면 다시 시도 / `fetch` 없는 브라우저 XHR 폴백(성공·실패) /
  잠금 화면에서도 타이머 / 16:29·16:35·17:59 무동작 / 18:00 폴백 1회 + `tv.recheck18.2026-12-14` 기록 / 18:01·18:10 추가 폴링 0 / 18:30 새로 켠 화면(표시 있음) 0 /
  어제 표시는 오늘을 막지 않음 / 18:00 내일 탭 있으면 0 / 18:00 서버 끊김 0 → 18:05 살아나면 1 / 16:30~18:00 사이 시트 생성은 폴링이 잡음(새로고침 0).
- **라이브 실측**(1920 스케일 브라우저, 로그인 저장된 상태):
  - 16:50:40 배포 `deacab6` → `https://hn-puls.github.io/tv` 200, `/tv-ver.json` 200 = `20261214T165040-96e91b16d1`(둘 다 같은 값, 36초 만에 Pages 반영).
  - 16:51:47 TV 화면을 열어 `TV_VER = 20261214T165040-96e91b16d1` · 타이머 켜짐 · 화면은 내일(12-15) 15건 확인.
  - 16:52:00 `8155b9a` 재빌드 배포(`…T165159-96e91b16d1`) → **손대지 않은 화면이 16:53:04 에 새 버전(`…T165159-96e91b16d1`)으로 바뀌어 있었다** — F5 없이 자동 새로고침 확인.
  - 캡처: `browser/hn-puls-tv-autoreload-before-2026-12-14-165147.png`(전환 전), `downloads/…` 는 필요하면 다시.
- 18:00 재감지는 현재 시각(16:5x)상 라이브로 볼 수 없어 단위 테스트로만 확인했다 — 2026-12-15 18:00 에 사무실 TV 화면으로 한 번 더 확인하면 좋다.

### 5) 앱·서버
- `index.html`(폰 앱)의 서비스워커 방식·`sw.js` 캐시 버전(v27)·Apps Script 는 **그대로** — 이번 변경은 TV 화면만이다(앱 재배포 없음).

## v39 (2026-12-14 16:2x~16:3x) — TV: **16:30 이 지나면 내일 배차표로 스스로 넘어간다** (상단 스케줄 날짜 + '내일' 배지, 내일 배차는 전부 예정)

사용자 지시: “TV 관제 화면이 매일 오후 4시 30분이 되면 자동으로 다음 날 날짜 스케줄로 바뀌게 해줘” (지시 시각 16:21 → 16:30 전 라이브 배포·검증).

### 1) 전환 규칙 (`src/tv.html` → `tv.html` · `tv/index.html`)
- `var NEXT_AT = 16 * 60 + 30` · `targetISO()` — 00:00~16:29 는 `todayISO()`, **16:30~23:59 는 `tomorrowISO()`**.
- `loadAll()` 이 5초마다 `action=tabs` 를 다시 읽어 `dayFromName(tab) === targetISO()` 로 탭을 새로 정한다 → **새로고침 없이** 16:30 에 넘어간다(자정 전환과 같은 길).
- **내일 탭이 아직 없으면**(주말·자동 생성 전) 빈 화면이 아니라 **오늘 배차표로 폴백**하고 상단도 오늘 날짜 그대로 둔다.
- `sheetISO()` = 지금 화면에 실제로 걸린 배차표 날짜(`T.gridISO` → `T.wantISO` → `targetISO()`). 탭은 내일로 바뀌었는데 읽기가 실패하면 들고 있는 오늘 배차표의 날짜로 남는다(오늘 배차를 내일로 둔갑시키지 않는다).

### 2) 내일 화면의 판정·표시
- `drawCols()` 의 `future = (sheetISO() > todayISO())` — 내일 배차표에서는 **모든 배차를 예정으로** 그린다. `지난 N건` 접기·회색(`run old`)·`지금` 골드 강조(`run now`)·첫 줄 `다음` 테두리 모두 **오늘 배차표에서만**.
- `dayRuns()` 의 요일, `leaveToday()` 의 연차, `reserveModel()` 의 `오늘` 구분·`배차됨` 배지, `calTab` 선택월이 모두 **보는 배차표 날짜** 기준(`dayHasRun` 도 `sheetISO()` 비교). 내일 배차표를 걸면 오른쪽 패널의 그 날 섹션 이름이 `오늘` 대신 `12/15` 로 바뀐다.
- 상단: 오른쪽 시계 앞에 스케줄 날짜 카드 `#sched` — `2026년 12월 15일 (화)` + 골드 `내일` 배지. 오늘 배차표일 때는 시계의 오늘 날짜와 겹치므로 숨기고, 내일을 걸면 시계의 날짜(`dt`)를 감춰 **화면에 날짜는 하나만** 보인다(시계 시각은 지금 그대로).

### 3) 캐시(`tv.data.v1`)
- `cacheLoad()` 가 `String(o.date) !== sheetISO()` 면 복원하지 않고, `cacheSave()` 는 `date` 를 `sheetISO()` 로 저장하며 **날짜가 바뀌면 내용이 같아도 다시 쓴다**(`T.savedDate`). 16:30 전환 뒤 오늘 캐시가 내일 화면을 덮지 않는다.

### 4) 검증
- `tools/tvtest.py` **273 통과 / 0 실패** — 16:29(오늘·카드 숨김) / 16:30(내일 12-15 15건·`지난`·`지금` 0·모두 예정) / 같은 화면에서 16:29→16:30 폴링 전환 / 내일 탭 없음 폴백 / 캐시 날짜 기준(오늘 캐시 무시·내일 캐시 복원·아침에 연 화면이 16:40 끊겨도 오늘로 유지). 자정 전환·기존 241 항목 회귀 없음.
- **라이브 실측**: 16:28:24 에 `https://hn-puls.github.io/tv` 를 열어 오늘(12-14) 15건 화면 → **새로고침 없이 16:30:23 에 `2026년 12월 15일 (화)` + `내일` 배지, 12-15 노래교실 15건(3329 5·5988 7·3439 3)** 으로 자동 전환됨을 확인.
- 1920×1080 캡처: `downloads/hn-puls-TV-1630-다음날전환-2026-12-14.png`(16:33 렌더, 넘침 0·`run old` 0·`run now` 0).

### 5) sw.js
- 껍데기 캐시 `hn-puls-shell-v26` → **v27**(TV 는 원래 sw 캐시에서 제외 — 앱 껍데기만 갱신).

## v38 (2026-12-14 15:0x~16:0x) — 화요일 노래교실: **이름만 적은 줄·2열 동승자·구분선 아래 줄**을 앱·TV가 그대로 / 앱 '지금'을 TV와 같은 -10~+10분 **전건** 강조

사용자 지시(시트 캡처 `1000094993` + 제보 `1000094994`): “화요일은 노래교실이라 이름만 쓴다 … 시각플러스 앱에
반영시켜 그리고 티비용에도 반영시켜봐”, “15:10 김성님·전예은처럼 같은 시간대가 여러 건이면 앱도 전부 지금 반짝임”.

### 1) 코어 파서(core.js · app/sheetparse.py 같은 규칙)
- **시간 칸(둘째 열)이 시간이 아니라 사람 이름이면 동승자(ride)** 로 읽는다: `유미대자 | 김동호` → `name=유미대자, ride=김동호`.
  판정은 `personName()` — 한글 2~5글자만(10:00·`오전 X`·6글자는 이름이 아니다). 시간 정렬·지금 판정에 끼지 않는다.
- **이름만 적은 줄**(시간·구간·비고 없음)도 배차 한 건이다. 예전에는 전달사항(memos)으로 새서 화면에서 사라졌다.
  전화번호만 있는 칸은 예전대로 앞 배차의 번호로 붙는다(배차로 만들지 않는다).
- `runLabel()` — 화면에 쓸 이름은 `유미대자 · 김동호`.
- 정렬은 그대로: 시간 있는 줄 먼저, 시간 없는 줄끼리는 **시트 위→아래 순서**(안정 정렬). 노란 구분선은 값이 아니라 서식이라
  구분선 아래 줄(김창수·임평규 13:00·박찬영)도 같은 규칙으로 순서만 지킨다.

### 2) 앱(index.html)
- 목록: 시간 없는 줄은 시간 칸을 비우고 이름만, 칸막이는 `오전`/`오후`와 별도로 **`시간 없음`** 한 줄(노래교실 명단이 '오후 배차'로 보이지 않게).
- 상세 시트는 `유미대자 · 김동호`, 번호가 없으면 동승자 번호로 대신. 검색(연락처 화면 '배차 기록')도 동승자 이름으로 찾는다.
- **수정 저장이 시간 없는 줄을 허용**한다(그 줄을 고칠 때 시간을 강요하면 시트에 없던 시간이 생긴다). 서버는 이름으로 줄을 찾고
  시간 칸의 동승자 글자는 `keepTime` 규칙으로 그대로 둔다.
- **지금 강조(v38)**: 차량마다 한 건이 아니라 **출발 -10분 ~ +10분 창 안의 모든 배차**(TV 와 같은 NOW_BEFORE/NOW_AFTER=10).
  15:10 김성님·전예은이 둘 다 골드 펄스. 시간 없는 줄은 지금이 아니다.

### 3) TV(tv.html)
- 시간 없는 줄을 **버리지 않는다**(예전 `if (m < 0) continue;` 로 컬럼에서 사라졌다). `.run.notime` 으로 지난 줄(old)도 지금도 아닌
  일반 줄로 맨 아래에 시트 순서대로. `지난 N건` 머리글은 시간 있는 지난 줄만 센다. 시간 칸은 빈칸(예전 `--:--` 제거).
- 동승자는 `유미대자 · 김동호`. fitCol 은 그대로(넘치면 지난 줄부터 → 글씨 --k).

### 4) 피클 미니앱(work/app)
- `sheetparse.parse_dispatch` 같은 규칙(ride·이름만 줄), 화면도 같은 칸막이·동승자 표기·지금 창(-10~+10). 시간 없는 줄 수정 허용.

### 5) sw.js
- 껍데기 캐시 `hn-puls-shell-v25` → **v26**(폰 앱이 옛 파일을 붙들지 않게).

### 6) 자정 전환(사용자 확인 요청)
- `loadAll()` 이 5초마다 `action=tabs` 를 다시 읽어 `dayFromName(tab) === todayISO()` 로 **T.tab 을 매번 새로 정한다**
  (T.tab 고정 없음). `cacheLoad()` 는 `o.date === todayISO()` 일 때만 복원 → 자정 뒤 14일 캐시가 15일 화면을 덮지 않는다.
  `T.tabLast` 는 **응답 실패 때만** 쓰는 임시값. 테스트로 23:59 → 00:00:20 전환을 확인.

### 7) 자정 전환(앱) · 화요일 패턴 메모
- TV 는 `loadAll()` 이 5초마다 탭 목록을 다시 읽어 `T.tab` 을 새로 정한다(자정 전환 OK, 테스트 2건).
- 앱은 보던 날짜(`S.date`)가 남아 있었다 — **어제의 '오늘'을 보고 있던 화면만** 새 '오늘'로 따라가게 고쳤다
  (`rebuild()` 에서 `prevToday !== M.today && S.date === prevToday`). 일부러 보던 다른 날짜는 그대로.
- `scheduled-actions/📊-배차-패턴-분석-및-자동생성-안내/action.md` 에 화요일 3코스 실제 구성(화산·현산·내사리 /
  산이·마산·학동·구교 / 문내·황산)과 2열 동승자 표기를 반영.

### 8) 검증
- `tools/sttest.py` **신규 24 통과 / 0 실패** — 12-15 실제 시트(이름만 13건·동승자 4건·15건·시트 순서), 12-14 회귀(15건·ride 0), personName/runLabel, 전화번호 칸.
- `tools/tvtest.py` **241 통과 / 0 실패** — 12-15 화면(15건·notime 13건·`유미대자 · 김동호`·지난 2건만) + 자정 전환 2건.
- `work/sttest/run.py` **1214 통과 / 0 실패** — 앱 '지금' 규칙(09:12 창 안 3건, 15:10 김성님·전예은 동시 강조, 시간 없는 줄 제외).
- `work/sttest/run.py` 1216 항목(자정 전환 2건 추가). `work/app/test/api.py` 는 날짜 의존 1건(오늘 12/12 기대) 실패 — 이번 변경과 무관.
- 라이브 캡처: `downloads/hn-puls-화요일노래교실-TV-2026-12-15.png`(1920×1080, 12/15 10:05 · 이름만 13건 · 동승자 4건 · 넘침 0),
  `downloads/hn-puls-화요일노래교실-앱-2026-12-15.png`(384 폭), `downloads/hn-puls-지금-동시각-다건-앱-2026-12-14.png`(15:10 김성님·전예은 둘 다 지금).
- 피클 미니앱도 같은 파서·같은 규칙으로 갱신(`mini-app update`, backend `api/load` 200 · 12/15 15건 확인).


## v37 (2026-12-14 14:3x~14:5x) — TV: 오른쪽 **예약·전달 칸을 오늘 시트 O~R열 하나로** (예약현황 탭 연동 제거)

사용자 지시: **“예약현황판은 여기꺼만 연동”** (첨부 사진 = `12-14` 탭 O~R열).
증상: 패널이 별도 `예약현황` 탭(`action=reserve`)과 오늘 배차 탭 O~R열을 섞어 읽어서
① O~R열에 없는 옛 테스트 줄(`양관영`)이 뜨고 ② O~R열의 최신 수정(`1/14 양기호 10:30`, `12/18 송철섭`)이 빠졌다.

### 1) 데이터 소스를 O~R열 하나로
- `loadReserve()`·`resSig()`·`RES_*`(5초 폴링·30초 스로틀)·`T.reserves`·`resHasDate()` 를 **전부 삭제**.
  `action=reserve` 요청이 아예 나가지 않는다(실측: 요청 목록에 login·tabs·read·notice·vehicles·vnotes·open-meteo 만).
- `cacheLoad`/`cacheSave` 에서 `res` 제거 — 캐시는 오늘 배차 CSV 하나(그 안에 O~R열이 들어 있다).
- `start()` 는 `loadAll()` 5초 폴링 하나만 — 시트 O~R열을 고치면 **배차와 같은 5초**에 바뀐다.

### 2) O~R열 줄 분류(실제 `12-14` 시트로 하나씩 확인)
| 줄 | 분류 |
|---|---|
| `(월,수,금) 이성근 11시,15:30 황산 옥동 - 우리병원` | 고정 운행 11:00·15:30 (아직 배차 전 → `오늘`) |
| `(월,금) 박일수 10시, 15:40 화산 월호 - 우리병원` | 고정 운행 10:00·15:40 (배차표는 9:50·15:30 — 시각이 달라 `오늘`) |
| `(매일) 박찬영 오후 13:05 복지관 - 집` | 고정 운행 13:05 — 배차표에 같은 시각이 있어 **`배차됨` 흐리게** |
| `12/14(월) 이진택 09:05 해남 - 광주세계로탑치과` | **오늘**(골드) — 배차표 3439 09:05 와 중복이지만 O~R열에 적힌 대로 보이고 `배차됨` 배지 |
| `12/18 김일호`·`12/21 박현자`·`12/21 김세진`·`12/23 강현수`·`1/11 홍영묘`·`1/11 양기호`·`1/14 양기호`·`1/18 정석기`·`1/19 임상옥`·`1/20 김석` | **장거리 예약 10건** (관외 지명: 광주·목포·화순 — `LONG_PLACES`) |
| `12/16(수) 김광준 13:30 15:30 북일 - 해남 터미널` | **관내 예약** — 13:30, 두 번째 시간은 `~15:30 종료` |
| `12/18(금) 송철섭 09:40 현산 - 우리병원 (재가)` | **관내 예약** — `(재가)` 는 배지 |
| `손춘남 (입원)` · `12월17일 오전 X` · `12.4-3439/12.10-3329 / 12.14-3439` · `1/4(월)까지 은광학교 이용(1/6방학)` | **전달 4건** |
| `연차사항 12월18일 … 12월30일` + 다음 줄 `12월31일` | **연차 5일** (12/18·12/23·12/28·12/30·12/31) |
- 상단 배지 = **오늘 1 + 장거리 10 + 관내 2 = 13건**, 섹션마다 건수 표시, 접기·5건 상한 없음(`fitPanel` 이 `--k` 로 축소).
- 날짜 뒤에 `까지·부터·~·-` 가 붙은 줄(`1/4(월)까지`, `12.4-3439`)은 예약이 아니라 전달로 보낸다(`PERIOD_HEAD_RE`).
- 붙여 쓴 표기도 분리: `김일호09:30문내면외암길44-광주보훈병원(재가)` → 이름 김일호 · 09:30 · `문내면외암길44→광주보훈병원` + `(재가)`,
   `1/20 (수) 김석09:00 …` → 요일 앞 공백·이름에 붙은 시간 모두 처리.
- 지난 날짜(<오늘)의 예약 줄은 띄지 않는다. `.rnote`(전달)는 줄바꿈 허용 — 잘리지 않게(`panelOver` 는 `.rrow` 만 잰다).

### 3) 검증
- `tools/tvtest.py` **211 통과 / 0 실패** — 새 항목: `action=reserve` 요청 없음·`loadReserve`/`T.reserves` 부재, 패널 13건·오늘 이진택+`배차됨`,
  장거리 10·관내 2·고정 3(박찬영 dim)·전달 4(은광학교·12.4-3439 가 전달 칸)·연차 5(12/31 포함)·`양관영` 없음, O~R열에 줄을 더하면 다음 폴링에 뜨고
  지우면 사라진다, `noteDated` 단위검사(끝 시간·(가예약) 분리·`12.4-3439` period·`1/20 (수) 김석09:00`), 캐시에 `res` 없음.
- 픽스처 `tools/fixtures/tab-12-14.csv` 를 **실제 12-14 탭(2026-12-14 14:4x 스냅샷)** 으로 교체(30행·O열 19줄).
- 라이브 `https://hn-puls.github.io/tv` 1920×1080(줌 100%·F11, dpr 1) — `downloads/hn-puls-TV-시트O열연동-2026-12-14.png`:
  · 패널 `13건`, 오늘 1(이진택 09:05 `배차됨`) · 장거리 10 · 관내 2 · 고정 3(박찬영 `배차됨`) · 전달 4 · 연차 5(12/31 포함), **`양관영` 없음**.
  · 예약 칸 `--k = 0.989`(거의 원래 크기), `scrollHeight 913 = clientHeight 913` — **넘침 0·잘림 0**(`.rrow .rn/.rr` 넘침 검사 빈 배열).
- 커밋: `bb163a2`(TV) → `main` 푸시, Pages 배포 성공.

## v36 (2026-12-14 13:3x~14:0x) — TV: **예약·전달 칸 5초 연동** · **전건 표시(접기 제거)** · **-10~+10분 지금** · **자동 축소(잘림 0)** · **글씨 13단계** · **칸 너비 조절**

사용자 지시(연속 5건): “예약 전달칸도 바로 연동되겠굼 해라” → “글씨 잘리지 않게 자동 조절” +
“현재 이용자는 -10분~+10분에 반짝” → “1건더 표기하지 말고 전부 다 보여줘(13:30 김창수)” +
“한칸더 부족하면 맨 위 지난스케줄 한 개씩 없애줘” → “글씨 조절 미세조정 여러단계” → “칸 너비 각각 조절”.
TV `/tv`·`/tv.html` (소스 `src/tv.html` → `python3 src/build_tv.py`). **앱·Apps Script 는 그대로**(서버 재배포 없음).

### 1) 예약·전달 칸도 배차와 같은 5초
- 원인: `loadReserve()` 가 폴링마다 불리긴 했지만 **`RES_AT` 30초 스로틀**로 대부분 그냥 돌아갔다(최대 30초 지연).
- `RES_EVERY = 5000`·`RES_GAP = RES_EVERY - 1500` 으로 스로틀을 폴링과 일치. `RES_BUSY` 로 요청 겹침을 막고 25초 뒤 버린다.
- `resSig()`(날짜·구분·시간·이름·구간·차량·비고·상태)가 같으면 `T.reserves` 를 갈아 끼우지도 `render()` 를 돌리지도 않는다.
- 라이브 실측: `action=reserve` 요청이 정확히 5초 간격(0·5·10·15초), 응답 2.0~2.4초 → **시트 수정이 5~7초에 화면**.

### 2) “… N건 더” 삭제 · 모든 배차 표시 · 세로가 모자라면 **맨 위 지난 배차부터** 하나씩
- `.prow`(=“지난 배차가 많으면 … N건 더”)와 6건 상한, lvl1/lvl2 접기(`.vcol.lvl2 .past,.run.old{display:none}`)를 **전부 삭제**.
- `fitCol()` 순서(사용자 확정): ① 세로가 넘치면 **맨 위 `.run.old` 부터 하나씩** 숨긴다(지금·예정은 절대 건드리지 않는다,
  `colTall()` 로 세로만 판정) → ② 지난 배차를 다 걷어 내고도 넘치면 그때만 `--k`(글씨·여백)를 0.30까지 이분 탐색으로 줄인다.
- `.past` 머리글의 “지난 N건”은 남은 수로 다시 쓰고(`syncPastHead`), 0건이면 머리글도 숨긴다.
- **가로 넘침은 지난 배차를 걷어 내지 않는다** — `colOver`(세로+가로)와 `colTall`(세로만)을 나눠, 가로일 때는 글씨만 줄인다.
  (한때 3439 처럼 배차 1건인 칸이 긴 구간 때문에 그 1건을 숨기던 버그를 라이브에서 잡아 고쳤다.)

### 3) 글씨가 잘리지 않는다 — `text-overflow:ellipsis` 제거
- `.run .nm`·`.run .rt`·`.rrow .rn`·`.rrow .rr`·`.rnote` 에서 **`text-overflow:ellipsis` 삭제**(…로 생략하지 않는다).
- 칸 배율 `--k` 가 글씨뿐 아니라 **줄 간격·여백(`calc(.4rem*var(--k,1))`, `.run` 패딩)** 까지 함께 줄여 세로도 맞춘다.
- 예약 칸 `fitPanel()` 도 접기(`data-min`) 없이 `--k` 만 0.30까지 줄여 **모든 예약·전달·연차를 다 보여 준다**(오늘 4건·장거리 10건·관내 4건 상한도 제거).
- 버그 수정: `panelOver()` 가 `.rn`(auto 칸)을 `clientWidth-2` 로 재서 항상 넘침으로 오판 → `--k` 가 0.30 바닥까지 내려가 글씨가 5px 로 보이던 문제.
  `over()` 와 같은 규칙(`rn` 은 +2px 허용, `rr` 은 -2px)으로 고쳐 라이브 k=1(18px) 복귀.

### 4) ‘지금’ = 시작 **10분 전 ~ 10분 후**(20분 창), 같은 시간대는 **전부**
- `RUN_MIN = 40`(시작~+40분)을 지우고 `NOW_BEFORE = 10`·`NOW_AFTER = 10` 으로. 판정: `m < now-10` 지난 / `now-10 ≤ m ≤ now+10` 지금 / 나머지 예정.
- 이전에는 `cur` 하나만 지금이었는데 이제 **창 안의 모든 배차가 `.run.now`**(골드·반짝임) — 13:30 김창수·13:30 강현수 둘 다.
  `fitNowRoute(row)` 도 줄마다(여러 건) 돈다.

### 5) 글씨 크기 **5% 간격 13단계**(75%~135%)
- `FS_STEPS = ['-25%' 0.75 … '기본' 1.00 … '+35%' 1.35]`(13개), `FS_BASE = 5`, 라벨은 `기본`/`+5%`/`-10%`.
- 저장 키를 **`tv.fs.v2`**(색인)로 올렸다 — v1(4단계 색인)이 남아 있으면 ‘특대’였던 기기가 90%로 보이는 사고를 막는다.
- 어떤 단계든 `fitCol` 이 다시 돌아 넘침 0.

### 6) 칸 너비 개별 조절(3329 · 5988 · 3439 · 예약·전달)
- `.cols` 를 `position:relative` 로 두고 경계 3곳에 `.split` 손잡이(16px, `cursor:col-resize`, hover 시 파랑·`touch-action:none`).
- 끌면 `dragWidths()` 가 **양옆 두 칸의 합을 유지**하며 `COL_MIN = 150px` 아래로는 안 내려간다. `grid-template-columns: 582fr 326fr …` 로 즉시 반영.
- `colsSave()` → `localStorage tv.cols.v1`(`{v,n,w}`), 새로고침해도 유지. 칸 수가 바뀌면(차량 수 변경) 저장값은 쓰지 않는다.
- 상단 `↺`(`colRst`) = `colsReset()` → 저장 삭제 + 기본 비율 + 다시 맞춤.
- 손잡이는 `role=separator`·`tabIndex=0`·**← → 키로 16px 씩** 조절(리모컨·키보드). `preventDefault` 가 초점을 막아 `h.focus()` 를 직접 준다.
- 끄는 동안 `refitSoon()`(16ms) → 글씨가 바로 다시 맞춰지고, 놓으면 저장.
- **5초마다 칸 DOM 을 통째로 다시 그리던 것도 멈췄다** — 만든 HTML(`COLS_HTML`)이 같으면 `innerHTML` 을 건드리지 않는다(깜빡임·손잡이 초점 끊김 방지). 바뀔 때만 그리고, 손잡이는 같은 요소를 다시 붙인다.

### 7) 검증
- `tools/tvtest.py` **203 통과 / 0 실패** — 새 항목: 예약 5초(30초 스로틀 없음·1초 뒤 skip·5초 뒤 반영·같으면 다시 안 그림), 지금 창 경계(-11 next/-10 now/0 now/+10 now/+11 old),
  같은 13:30 세 건 모두 지금(+배지 3개), “… N건 더” 없음·18:30 13건 전부, 15건짜리 날, `fitCol` 가짜 칸 단위검사(지난 3건만 숨김·지난 다 빼면 머리글 숨기고 축소·들어가면 안 줄임),
  글씨 13단계·5% 간격·라벨·저장(v2)·끝 단계 비활성, 칸 너비(`dragWidths` 합 유지·최소 150·저장/복원/초기화), 손잡이 role/←→, 같으면 다시 안 그림.
- 라이브 1920×1080(뷰포트 1920×1080·dpr 1, 줌 125%+F11):
  · 기본: 3329 k=1 **27.6px**·9건 전부, 5988 k=1 27.6px·5건, 3439 k=0.952 26.3px·1건, 예약 k=1 18px — **넘침 0·잘림 0·숨김 0**.
  · +35%: 3329 k=0.782 **29.2px**, 5988 k=0.771 28.8px, 3439 k=0.722 26.9px, 예약 k=0.815 19.8px — **넘침 0·잘림 0**.
  · 칸 조절: ←→ 로 3329 582px·5988 326px → 5988 k=0.541(20.2px)로 자동 축소·잘림 0, 새로고침 후에도 582/326/454/481 유지, `↺` 로 454/454/454/481 복귀.
  · 캡처: `downloads/hn-puls-TV-1920x1080-기본-2026-12-14.png`, `downloads/hn-puls-TV-1920x1080-특대+35%-2026-12-14.png`
- 커밋: 30c5c23(예약 5초) → 054d4c2(전건 표시·지금 창·축소·글씨 13단계·칸 너비) → 117a05f(가로 넘침은 숨기지 않음) →
  88e5564(예약 칸 k 바닥 버그) → a037edc(손잡이 role/키) → 13d0943(손잡이 요소 유지) → 9299bd1(같으면 다시 안 그림) → 1f6c98c(손잡이 초점).

## v35 (2026-12-14 12:2x~13:1x) — TV 관제 전면 개편: 배차 **1줄**·3단계 글씨 · 지금 **골드 반짝임** · 오른쪽 **예약·전달 칸** · 상단 **글씨 크기**

사용자 지시(12:25, 디자인 이미지 `attachments/2026-12-14/1000094985-1bf4c0647be64be2b67a30d41b61e214.jpg`):
**“예약사항전부 한줄로 깔끔하고 보기좋게 가보자”**, **“시간대에 맞는 이용자 파랑색말고 더 보기좋게 은은하고 자연스럽게 반짝이는 기능 추가”**,
**“구글시트에 있는 예약사항 연동시켜서 배차랑 같이 보여줘 더 예쁘게 디자인”**.
TV `/tv`·`/tv.html` (소스 `src/tv.html` + `src/core.js`, 빌드 `src/build_tv.py`). 앱·Apps Script 는 그대로.

### 1) 배차 카드 — **한 줄** · **전부 같은 큰 글씨**, 해당 시간 이용자만 더 크게
- 2줄(시간·이름 / 목적지) 구조를 없애고 `.run{display:grid;grid-template-columns:var(--tw,3.05em) minmax(0,auto) minmax(0,1fr) auto}`
  한 줄 — `시간 · 이름 · 출발→도착`(구간은 `→` 붙여 쓰고 `word-spacing:.08em`).
- **13:0x 사용자 재지시**: “전부다 글씨 크게 통일시켜주고 해당시간 이용자만 더 크게” — 지난·예정 구분 없이 `--r` 한 값(1920 실측 **27.6px**),
  지난 줄은 바탕만 옅은 회색(`#F4F7FA`), 다음 줄은 테두리로만 구분한다(작게 줄이지 않는다).
  해당 시간 줄만 `--r` 26~38px(**실측 36.5px = +32%**, 카드 높이 93 vs 79)에 골드 카드로 강조.
  행은 `flex:1 1 auto` + `max-height` 로 칸을 채운다.
- **칸 단위 맞춤**: `fitColScale()` 이 칸 하나의 `--k` 를 이분 탐색(5회)해 **한 칸 안 모든 줄을 같은 크기**로 맞춘다(줄마다 따로 줄이면
  큰 글씨 단계에서 줄끼리 크기가 달라져 “통일”이 깨진다). 세로가 넘치면 예전처럼 `lvl1 → lvl2`(지난 줄 접기).
  `overflow:hidden+ellipsis` 칸은 `scrollWidth` 가 잘린 폭으로 나와 넘침을 못 찾으므로, 같은 글꼴로 **보이지 않는 칸에 찍어**(`textW()`) 잰다.
  이름 칸(auto)은 글자 폭과 늘 같아서 2px 여유를 둔다.
- 시간 칸은 **`2.6em`** — 잰 px 을 박지 않아 글씨 배율(`--k`·`--fs`)을 따라 함께 늘고 줄어 정렬이 유지되고 칸을 낭비하지 않는다.
- 지금 줄은 `fitNowRoute()` 가 **구간 글씨만** `--rk`(0.94→0.66)로 먼저 줄여 이름·시간 자리를 지킨다(구간이 가장 길어서 걸린다).
- `크게·특대` 에서는 `--k` 가 `1/fs` 밑으로 내려가지 않게 막아 **가+ 를 눌러 오히려 작아지는 일**을 없앴다(들어가는 경우에만).

### 2) 지금 배차 — 파랑 대신 **따뜻한 골드가 은은하게 반짝인다**
- `#E3EEFF·#2563EB·#1D4ED8` 파랑 강조 전부 제거('다음' 배지는 없애 폭을 아꼈다 — `지금` 배지만 카드 오른쪽 위 모서리에 띄워 글자 폭을 비켜 준다).
- `.run.now` — 골드 그라데이션(105deg, 240% 크기)이 11초에 걸쳐 천천히 흐르고(`nowSheen`), 카드 테두리 빛이 4.8초 주기로 숨쉬며(`nowGlow`),
  `::after` 흰 광택이 7.2초마다 한 번 지나간다(`nowSweep`). 글씨는 진한 갈색 `#6A4200`(골드 바탕 대비 8:1), 배지도 골드.
  `prefers-reduced-motion` 이면 애니메이션 끔.
- 지금 줄은 **이름·시간을 큰 채로** 두고 구간 글씨만 `--rk`(0.94→0.80)로 먼저 줄여 맞춘다(구간이 가장 길어서 걸린다).

### 3) 오른쪽 **예약·전달 칸** — 시트 그대로 연동
- 서버 `?action=reserve`(`reserveLoad()` → `예약현황` 탭 rows)를 **처음 + 30초마다** 읽어 `T.reserves` 에 둔다(5초 폴링에 얹되 30초 스로틀). → **v36에서 5초 주기로 단축**
- `reserveModel(day)` 이 여섯 묶음으로 나눈다 — **오늘 / 장거리 예약 / 관내 예약 / 고정 운행(오늘 요일) / 전달 / 연차**.
  · 오늘·예약 줄은 한 줄: `12/18(금) 09:30 김일호 문내면 외암길44→광주보훈병원`(+`가예약` 작은 표시).
  · **고정 운행**: 배차 탭 전달사항의 `(월,수,금) 이성근 11시,15:30 황산 옥동 - 우리병원` 을 `parseFixedRun` 으로 요일·시간·구간으로 풀어
    오늘 요일 것만 — 이미 배차표에 있으면 `배차됨`(흐리게).
  · **전달**: 나머지 전달사항 한 줄씩. **중복 제거** — 예약현황에 같은 날짜·이름이 있으면(`resHasDate`) 빼고,
    오늘 배차표에 이미 있는 이름·시간이면(`dayHasRun`) 뺀다(예: `12/14(월) 이진택 09:05 …`).
  · **연차**: `연차사항 12월18일 …` 줄과, 시트가 날짜를 `46387` 같은 엑셀 일련번호로 남긴 칸을 날짜로 풀어 칩으로.
- 칸이 모자라면 `fitPanel()` 이 글씨를 0.66까지 줄이고(가로 잘림 `panelOver()` 도 함께 본다), 그래도 넘치면 아래쪽 줄(전달·연차)부터 접는다.
  오늘·예약 줄은 `data-min="1"` 로 남긴다. 캐시(`tv.data.v1`)에 `res` 도 저장 — 끊겨도 칸이 비지 않는다.

### 4) 상단 **글씨 크기** — 작게 · 보통 · 크게 · 특대
- 상단 오른쪽(날짜 앞) `가− | 보통 | 가+` — 버튼 40~54×32~44px 로 리모컨·터치로 누르기 쉽게. 끝 단계에서는 반대 버튼을 끈다.
- `FS_STEPS = [['작게',.86],['보통',1],['크게',1.14],['특대',1.3]]` → `document.documentElement --fs` 로 모든 글씨에 곱해지고,
  `localStorage tv.fs.v1` 에 저장돼 새로고침·재부팅해도 그대로. 바꿀 때마다 `fitCols()` 로 다시 맞춘다.

### 5) 검증
- `tools/tvtest.py` **144 0실패** — 1줄 구조·3단계 크기·골드 반짝임(키프레임·동작 줄이기)·예약 칸 6묶음·중복 제거·글씨 4단계 저장/한계·
  끊김 캐시(배차·달력·공지·차량메모·예약현황) + 파서 단위검사(`noteDated`·`serialIso`·`parseFixedRun`·`padHHMM`).
- 라이브 1920×1080 실측: 칸 454·454·454·**481**, 예약 칸 본문 913/913(넘침 0), 배차 칸 넘침 0,
  글씨 **27.6 통일 · 지금 36.5(구간 22, 카드 93px)** — 잘린 구간 0. `특대`·`크게` 에서도 잘림 0(예약 칸은 `--k` 0.95·0.66 로 줄여 맞춤).
  지금 줄은 13:05~13:45(13:05 박찬영) 실제 데이터로 확인해 캡처했다.
- 캡처: `downloads/hn-puls-TV-개편-1920x1080-2026-12-14.png`(지금 줄 포함), `browser/tv-stage-*`(검토용, 48시간 뒤 정리).
- 임시 스테이징(`tv-stage.html`)으로 눈으로 맞춘 뒤 최종 커밋에서 삭제 — `/tv` 는 완성본만 바뀌었다.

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

## 2026-12-18 — 예약현황 지난 줄 자동 숨김 · 푸시 규칙 5330 위주임 · TV 차량 3칸 (Apps Script v37 / TV tv261214-20261218T091721)

### Apps Script (배포 **v37** 2026-12-18 09:24, 배포 ID·웹앱 URL 그대로 `AKfycbzMhKy…/exec`)
- **`reserveHidePastRows_`** (Admin.gs) — `예약현황`에서 오늘(KST) 이전 날짜 줄을 **지우지 않고** `sheet.hideRows`로 숨긴다.
  · 헤더(1행)·오늘·앞으로 줄은 건드리지 않고, 이미 숨긴 줄은 `isRowHiddenByUser`로 건너뛴다(이어지는 줄은 한 덩이로 `hideRows`).
  · 날짜 칸은 글자(`2026-12-18`)와 진짜 `Date` 값을 모두 읽는다. 숨긴 줄도 `getDataRange`·`getLastRow`에 그대로라 앱의 「지난 예약 N건 보기」·줄 번호·`appendRow`가 예전과 같다.
  · 하루 한 번만 실제로 훑는다(캐시 `reserve.hide.at.v1`). `reserveHideNow()`는 `force` 즉시 실행, `reserveHidePastRows()`는 트리거용(캐시 존중).
- **트리거** — `reserveHideInstallTrigger()`가 `reserveHidePastRows`를 **매일 04:10**(프로젝트 시간대 Asia/Seoul, `.atHour(4).nearMinute(10).everyDays(1)`)에 걸고, 같은 함수 트리거는 지우고 하나만 남긴다. `pushSetup()`을 실행하면 이 트리거도 함께 설치된다(편집기 `pushSetup` 실행 09:16으로 등록 확인).
  · `pushTick` 안전망 `reserveHideSafety_()` — **새벽 5시(한국)가 지난 뒤** 하루 한 번만 부른다(트리거를 놓쳤을 때). 자정 직후에 지난 줄이 사라지지 않게 하는 가드다.
  · 트리거 3개 유지 확인: `pushTick`(1분) · `pushOnChange`(시트 변경) · `reserveHidePastRows`(매일 04:10).
- **`reserveReseed`** — 다시 심기 전에 `showRows(2, last-1)`로 숨김을 먼저 푼다(새 줄이 숨은 줄에 들어가지 않게).
- **실시트 확인(09:22)** — 어제 날짜(`2026-12-17`) 테스트 줄 1개를 넣고 `reserveHideNow()` 실행 → `{scanned:1, hidden:1, ranges:["17"]}`, `isRowHiddenByUser(17)=true`, 숨겨진 줄은 그 1줄뿐(오늘·앞으로 15줄 그대로), 활동기록 `1줄 숨김(17) — 오늘(2026-12-18) 이전 날짜`, 테스트 줄은 바로 삭제(마지막 줄 16 복귀).
- **`PUSH_VEH_RULES`**(PushCrypto.gs) — `{ no: '5330', role: '위주임' }` 추가. 계정 목록에 `위주임`(a7)이 이미 있어 서버 푸시가 5330 배차를 위주임 기기로 보낸다.
- BUILD `v36-2026-12-18a`(v37은 트리거 설치·진단 제거만).

### TV·웹 (`tv.html`·`tv/index.html`·`index.html`)
- **차량 칸 최대 3칸**(`TV_MAX_COLS = 3`) — 4대 이상이면 **배차 0건 차량을 빼고** 배차 있는 3대를(차량 목록 순서), 모자라면 기본 3대(`3329`·`5988`·`3439`)로 채운다. 칸 수는 늘 3+예약·전달 → 오른쪽 칸 폭(`.cols.res.n4` 1.06fr) 그대로. (`.cols.res.n5/n6`도 넣어 두었다)
- **새 차량 자동 인식** — 이미 시트 머리글 4자리 번호를 그대로 읽는다(VENDOR_ORDER에 `5330` 추가, `drvOf` 기본값 `5330 → 위주임`, `vcol` 기본 보라(4)). 차량 목록(vehicles.v1)의 5330 담당 칸이 **비어 있어도** 기본값으로 넘어가 이름이 붙는다.
- 버전: `TV_VER tv261214-20261218T091721-a0185b8a94`, `tv-ver.json` 동일, `build.json` `2026-12-18 09:17`/`hn-puls-shell-v81`, `sw.js` v81, `index.html` HN_BUILD/HN_SW 맞춤.
- 테스트: `tools/test_tv_5330.py` **18 통과 0 실패**(4대+3329 0건 → 5988·3439·5330 3칸·`cols n4 res`·담당 위주임 / 1대 → 3칸 채움 / 4대 모두 배차 → 앞 3대 / 3대 → 예전 그대로). 회귀: TV 고정운행 22 · 지난 일정 웹 63 · 관리자 37 · 은광 19 통과.

### APK
- `android/.../Prefs.kt` `allowedVehicles()`에 `if (r.contains("위주임")) out.add("5330")` 추가(서버 규칙과 같은 표). **앱을 다시 빌드해야** 위주임 계정 기기가 네이티브 알림(로컬 배차 감시)을 받는다 — 빌드는 지니 쪽.
