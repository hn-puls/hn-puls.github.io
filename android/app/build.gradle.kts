import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "io.github.hn_puls.app"
    compileSdk = 34

    defaultConfig {
        // 버전은 두 앱(일반용·관리자용)이 함께 쓴다 — 한 번 올리면 두 APK가 같은 버전으로 나온다.
        minSdk = 26
        targetSdk = 34
        versionCode = 24
        versionName = "2.1.20"
        resourceConfigurations += listOf("ko")
    }

    signingConfigs {
        create("release") {
            val ksPath = System.getenv("HN_KEYSTORE_PATH")
            val ks: File = if (!ksPath.isNullOrBlank()) File(ksPath) else rootProject.file("release.keystore")
            if (ks.exists()) {
                storeFile = ks
                storePassword = System.getenv("HN_KEYSTORE_PASSWORD") ?: ""
                keyAlias = System.getenv("HN_KEY_ALIAS") ?: "dispatch"
                keyPassword = System.getenv("HN_KEY_PASSWORD") ?: (System.getenv("HN_KEYSTORE_PASSWORD") ?: "")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            isShrinkResources = false
            if (signingConfigs.getByName("release").storeFile != null) {
                signingConfig = signingConfigs.getByName("release")
            }
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
    }

    // 일반용·관리자용 두 갈래. 같은 소스·같은 버전·같은 서명 키로 함께 빌드한다.
    flavorDimensions += "edition"
    productFlavors {
        // 일반용 — 이미 깔린 앱(io.github.hn_puls.twa)을 덮어쓰는 업데이트. 배포 파일 이름 app.apk
        // ADMIN_EDITION=false — 알림을 허용하지 않으면 앱을 쓸 수 없다(관리자 예외 아님, v2.1.14)
        create("standard") {
            dimension = "edition"
            applicationId = "io.github.hn_puls.twa"
            resValue("string", "app_name", "hn-puls")
            buildConfigField("boolean", "ADMIN_EDITION", "false")
        }
        // 관리자용 — 같은 폰에 나란히 설치되는 별도 앱. 배포 파일 이름 admin.apk
        // ADMIN_EDITION=true — 알림 허용을 강제하지 않는 관리자 예외(알림이 꺼져 있어도 그대로 쓴다, v2.1.14)
        create("admin") {
            dimension = "edition"
            applicationId = "io.github.hn_puls.admin"
            resValue("string", "app_name", "hn-puls 관리자")
            buildConfigField("boolean", "ADMIN_EDITION", "true")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")
    testImplementation("junit:junit:4.13.2")
}

// ── 두 APK 함께 내보내기 ─────────────────────────────────────────────
// `gradle publishApks` 한 번이면 일반용(app.apk)과 관리자용(admin.apk)을 같이 만들어
// 저장소 루트에 둔다. 버전·기능이 어긋난 채 하나만 배포되는 일을 막는다.
// 다른 곳에 모으려면 `-PapkOut=<경로>`.
val apkOutDir: File = (project.findProperty("apkOut") as String?)?.let { file(it) }
    ?: rootProject.projectDir.parentFile

val publishApks by tasks.registering(Copy::class) {
    group = "hn-puls"
    description = "일반용 app.apk 와 관리자용 admin.apk 를 같은 빌드에서 함께 저장소 루트로 내보낸다."
    dependsOn("assembleStandardRelease", "assembleAdminRelease")
    from(layout.buildDirectory.file("outputs/apk/standard/release/app-standard-release.apk")) {
        rename { "app.apk" }
    }
    from(layout.buildDirectory.file("outputs/apk/admin/release/app-admin-release.apk")) {
        rename { "admin.apk" }
    }
    into(apkOutDir)
}

// 두 APK의 versionCode·versionName 이 같은지 확인한다(하나만 올라간 배포 사고 방지).
val checkApkPair by tasks.registering {
    group = "hn-puls"
    description = "app.apk 와 admin.apk 의 패키지·버전이 짝이 맞는지 확인한다."
    val outDir = apkOutDir
    doLast {
        val aapt2 = File(System.getenv("ANDROID_HOME") ?: System.getenv("ANDROID_SDK_ROOT") ?: "", "build-tools/34.0.0/aapt2")
        fun badging(f: File): Pair<String, String> {
            val p = ProcessBuilder(aapt2.absolutePath, "dump", "badging", f.absolutePath)
                .redirectErrorStream(true).start()
            val text = p.inputStream.bufferedReader().readText()
            p.waitFor()
            val line = text.lineSequence().first { it.startsWith("package:") }
            val pkg = Regex("name='([^']+)'").find(line)!!.groupValues[1]
            val ver = Regex("versionCode='([^']+)' versionName='([^']+)'").find(line)!!
            return pkg to "${ver.groupValues[1]}/${ver.groupValues[2]}"
        }
        val (appPkg, appVer) = badging(File(outDir, "app.apk"))
        val (adminPkg, adminVer) = badging(File(outDir, "admin.apk"))
        check(appVer == adminVer) { "버전이 다르다: app=$appVer admin=$adminVer" }
        check(appPkg == "io.github.hn_puls.twa") { "일반용 패키지가 다르다: $appPkg" }
        check(adminPkg == "io.github.hn_puls.admin") { "관리자용 패키지가 다르다: $adminPkg" }
        println("OK  app.apk=$appPkg $appVer   admin.apk=$adminPkg $adminVer")
    }
}

tasks.named("publishApks") { finalizedBy("checkApkPair") }
