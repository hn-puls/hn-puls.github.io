#!/usr/bin/env bash
# 일반용(app.apk)과 관리자용(admin.apk)을 같은 버전·같은 기능으로 함께 빌드해 저장소 루트에 둔다.
#
#   사용:  HN_KEYSTORE_PATH=/경로/release.keystore HN_KEYSTORE_PASSWORD=... \
#          JAVA_HOME=/경로/jdk17 ANDROID_HOME=/경로/android-sdk  tools/build-apks.sh
#
# 이 스크립트는 두 APK를 함께 만들고, 패키지·버전이 짝이 맞는지 확인한 뒤에야 파일을 남긴다.
# 하나만 빌드해 배포하는 길은 없다 — 그게 "매번 같이"를 지키는 방법이다.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # 저장소 루트
ANDROID_DIR="$HERE/android"

: "${JAVA_HOME:?JAVA_HOME 을 지정하세요(JDK 17)}"
: "${ANDROID_HOME:=${ANDROID_SDK_ROOT:-}}"
: "${ANDROID_HOME:?ANDROID_HOME 을 지정하세요(Android SDK)}"
: "${HN_KEYSTORE_PATH:?HN_KEYSTORE_PATH 를 지정하세요(서명 키스토어)}"
: "${HN_KEYSTORE_PASSWORD:?HN_KEYSTORE_PASSWORD 를 지정하세요}"
export JAVA_HOME ANDROID_HOME ANDROID_SDK_ROOT="$ANDROID_HOME"
export HN_KEYSTORE_PATH HN_KEYSTORE_PASSWORD
export HN_KEY_ALIAS="${HN_KEY_ALIAS:-dispatch}"
export HN_KEY_PASSWORD="${HN_KEY_PASSWORD:-$HN_KEYSTORE_PASSWORD}"
export PATH="$JAVA_HOME/bin:$PATH"

if [ -x "$ANDROID_DIR/gradlew" ] && [ -f "$ANDROID_DIR/gradle/wrapper/gradle-wrapper.jar" ]; then
  GRADLE=("$ANDROID_DIR/gradlew" -p "$ANDROID_DIR")
else
  GRADLE=(gradle -p "$ANDROID_DIR")
fi

APK_OUT="${APK_OUT:-$HERE}"   # 다른 곳에 모을 때만 APK_OUT 을 준다(기본: 저장소 루트)
mkdir -p "$APK_OUT"

echo "▶ 일반용(app.apk) + 관리자용(admin.apk) 함께 빌드 → $APK_OUT"
"${GRADLE[@]}" --offline publishApks -PapkOut="$APK_OUT"

echo "▶ 단위 시험(두 갈래 모두)"
"${GRADLE[@]}" --offline testStandardReleaseUnitTest testAdminReleaseUnitTest

echo
echo "완료 — $APK_OUT:"
ls -l "$APK_OUT/app.apk" "$APK_OUT/admin.apk"
echo "이제 둘 다 함께 커밋·푸시하세요:  git add app.apk admin.apk && git commit -m '...' && git push"
