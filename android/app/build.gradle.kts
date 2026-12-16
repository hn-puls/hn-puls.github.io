import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "io.github.hn_puls.app"
    compileSdk = 34

    defaultConfig {
        // 기존 설치형 앱(io.github.hn_puls.twa)과 같은 패키지·같은 서명 키로 업데이트 설치되게 한다.
        applicationId = "io.github.hn_puls.twa"
        minSdk = 26
        targetSdk = 34
        versionCode = 10
        versionName = "2.1.6"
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
