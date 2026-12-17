package io.github.hn_puls.app

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Path
import android.graphics.Rect
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.Drawable
import android.os.Build
import androidx.core.content.ContextCompat

/**
 * 알림 왼쪽 큰 원(large icon)에 **이 앱의 런처 아이콘**을 그대로 넣기 위한 비트맵 변환기 (v2.1.10)
 *
 * 예전에는 `setLargeIcon` 을 아예 넣지 않아서, 안드로이드가 작은 아이콘(종)을 회색 원 위에 얹어
 * 보여 주었다. 이제 런처 아이콘을 비트맵으로 만들어 넣는다.
 *
 * - 갈래(`standard` 일반용 / `admin` 관리자용)마다 `app/src/<갈래>/res/mipmap-<밀도>/ic_launcher.png` 가
 *   따로 있어서, `R.mipmap.ic_launcher` 하나로 **각 앱 자기 아이콘**이 잡힌다(코드에서 갈래를 가르지 않는다).
 * - PNG·벡터·적응형(adaptive, API 26+) 아이콘 모두 `Drawable` 로 받아 캔버스에 그려 비트맵으로 만든다.
 *   적응형은 108dp 중 런처가 보여 주는 가운데 72dp 만 남기고 키운 뒤 둥글게 잘라, 홈 화면 아이콘과 같은 모습으로 만든다.
 * - 변환은 앱마다 한 번만 하고(`cached`) 다시 쓴다. 그리다 실패하거나 메모리가 모자라면 **null 을 돌려주고**
 *   알림은 큰 아이콘 없이 그대로 뜬다(알림 자체를 잃지 않는다).
 */
object AppIcon {
    /** 알림 큰 아이콘은 보통 64dp — 화면 밀도에 맞춰 키우되 메모리를 아끼려 256px 을 넘기지 않는다 */
    private const val MIN_PX = 64
    private const val MAX_PX = 256

    @Volatile
    private var cached: Bitmap? = null

    /** 알림 큰 아이콘용 비트맵 — 실패하면 null(알림은 큰 아이콘 없이 뜬다) */
    fun large(ctx: Context): Bitmap? {
        cached?.let { return it }
        synchronized(this) {
            cached?.let { return it }
            val bmp = render(ctx.applicationContext)
            if (bmp != null) cached = bmp
            return bmp
        }
    }

    private fun render(ctx: Context): Bitmap? {
        return try {
            val size = sizePx(ctx)
            val d = drawable(ctx)
            if (d == null) null else draw(d, size)
        } catch (t: Throwable) {
            // OutOfMemoryError 까지 여기서 삼킨다 — 알림을 못 띄우는 것보다 큰 아이콘만 빠지는 편이 낫다
            null
        }
    }

    /** 그릴 크기(px) — 안드로이드가 정한 알림 큰 아이콘 크기를 쓰고, 없으면 192px */
    private fun sizePx(ctx: Context): Int {
        val res = ctx.resources
        val w = runCatching { res.getDimensionPixelSize(android.R.dimen.notification_large_icon_width) }.getOrDefault(0)
        val h = runCatching { res.getDimensionPixelSize(android.R.dimen.notification_large_icon_height) }.getOrDefault(0)
        return maxOf(w, h, 192).coerceIn(MIN_PX, MAX_PX)
    }

    /** 앱 아이콘 Drawable — 갈래별 `R.mipmap.ic_launcher`, 그것이 없으면 시스템이 아는 앱 아이콘 */
    private fun drawable(ctx: Context): Drawable? {
        runCatching { ContextCompat.getDrawable(ctx, R.mipmap.ic_launcher) }.getOrNull()?.let { return it }
        return runCatching { ctx.packageManager.getApplicationIcon(ctx.applicationInfo) }.getOrNull()
    }

    /** Drawable → 정사각 비트맵. 적응형 아이콘은 런처와 같은 모습(가운데 72dp·둥근 테두리)으로 맞춘다. */
    private fun draw(d: Drawable, size: Int): Bitmap {
        val out = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val old = Rect(d.bounds)
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && d is AdaptiveIconDrawable) {
                canvas.save()
                canvas.clipPath(Path().apply {
                    addCircle(size / 2f, size / 2f, size / 2f, Path.Direction.CW)
                })
                canvas.scale(AdaptiveFit.scale(size), AdaptiveFit.scale(size))
                canvas.translate(AdaptiveFit.shift(size), AdaptiveFit.shift(size))
                d.setBounds(0, 0, size, size)
                d.draw(canvas)
                canvas.restore()
            } else {
                d.setBounds(0, 0, size, size)
                d.draw(canvas)
            }
        } finally {
            d.bounds = old
        }
        return out
    }
}

/**
 * 적응형 아이콘(108dp 레이어) 가운데 **런처가 실제로 보여 주는 72dp 영역**을 비트맵 가득 채우는 배율·이동값.
 * (`AppIcon` 안에 두면 시험에서 검산할 수 없어 밖으로 뺐다 — `AdaptiveFitTest` 가 값을 확인한다.)
 *
 * 캔버스 변환은 `dest = scale * (src + shift)` 이고, 64~256px 어느 크기에서도
 * `scale = 1.5`(108/72)·`shift = -size/6` 이라 보이는 영역이 정확히 비트맵을 채운다.
 */
internal object AdaptiveFit {
    const val LAYER = 108f
    const val VISIBLE = 72f

    /** 보이는 영역의 한 변(px) */
    fun visibleSide(bmp: Int): Float = bmp * VISIBLE / LAYER

    /** 소스(108dp 전체) → 비트맵 배율 */
    fun scale(bmp: Int): Float = bmp / visibleSide(bmp)

    /** 배율을 곱하기 전에 옮길 거리(px) — 음수 */
    fun shift(bmp: Int): Float = -(bmp - visibleSide(bmp)) / 2f

    /** 소스 좌표 p 가 비트맵 어디로 가는지 (시험용) */
    fun mapX(bmp: Int, p: Float): Float = scale(bmp) * (p + shift(bmp))
}
