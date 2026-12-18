package io.github.hn_puls.app

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * 웹앱(src/app.js)의 30가지 알림음(Web Audio 합성)을 안드로이드 AudioTrack 용 PCM 으로 똑같이 만든다.
 *  1~9 : 짧은 알림음 · 10 : 진동만 · 11~20 : 크고 약 5초 길게 우는 알림음
 *  21~30 : 한국어 음성 알림 — 저마다 다른 고유 앞멜로디(cue)를 먼저 울리고 그 말투로 읽는다.
 */
object SoundSynth {
    private const val SR = 44100
    private const val CUE_GAP = 0.40     // 앞멜로디를 두 번 울릴 때의 쉼(초) — 웹 SND_CUE_GAP 과 같다

    data class Note(
        val at: Double,      // 시작 지연(초)
        val f: Double,       // 주파수(Hz)
        val dur: Double,     // 길이(초)
        val type: String,    // sine | triangle | square
        val vol: Double,     // 음량
        val to: Double = 0.0 // 끝 주파수(있으면 지수적으로 미끄러진다)
    )

    private fun notesFor(v: Int): List<Note> {
        val q = ArrayList<Note>()
        fun add(at: Double, f: Double, dur: Double, type: String, vol: Double, to: Double = 0.0) {
            q.add(Note(at, f, dur, type, vol, to))
        }
        fun knock(at: Double) {
            add(at, 190.0, 0.08, "triangle", 0.30, 95.0)
            add(at, 120.0, 0.10, "sine", 0.16, 70.0)
        }
        when (v) {
            1 -> {
                add(0.0, 1318.5, 0.60, "sine", 0.20)
                add(0.01, 1975.5, 0.45, "sine", 0.09)
            }
            2 -> {
                add(0.0, 1046.5, 0.22, "sine", 0.28)
                add(0.24, 784.0, 0.42, "sine", 0.24)
            }
            3 -> {
                add(0.0, 880.0, 0.90, "sine", 0.17)
                add(0.0, 1320.0, 0.90, "sine", 0.07)
            }
            4 -> {
                add(0.0, 1046.5, 0.12, "triangle", 0.24)
                add(0.14, 1318.5, 0.12, "triangle", 0.24)
                add(0.28, 1568.0, 0.20, "triangle", 0.24)
            }
            5 -> {
                add(0.0, 1300.0, 0.16, "sine", 0.26, 620.0)
                add(0.17, 1000.0, 0.18, "sine", 0.18, 520.0)
            }
            6 -> {
                add(0.0, 523.25, 1.00, "sine", 0.14)
                add(0.0, 659.25, 1.00, "sine", 0.11)
                add(0.0, 783.99, 1.00, "sine", 0.09)
            }
            7 -> {
                add(0.0, 1568.0, 0.07, "square", 0.10)
                add(0.12, 1568.0, 0.07, "square", 0.10)
            }
            8 -> {
                knock(0.0)
                knock(0.19)
            }
            9 -> {
                add(0.0, 659.25, 0.14, "triangle", 0.20)
                add(0.10, 783.99, 0.14, "triangle", 0.20)
                add(0.20, 1046.5, 0.14, "triangle", 0.20)
                add(0.30, 1318.5, 0.30, "triangle", 0.22)
            }
            11 -> {
                for (i in 0 until 3) {
                    val a = i * 1.65
                    add(a, 1318.5, 1.55, "sine", 0.64)
                    add(a + 0.01, 1975.5, 1.25, "sine", 0.46)
                    add(a + 0.02, 2637.0, 0.70, "sine", 0.45)
                }
            }
            12 -> {
                for (i in 0 until 3) {
                    val a = i * 1.7
                    add(a, 1318.5, 0.30, "sine", 0.60)
                    add(a + 0.33, 1046.5, 0.30, "sine", 0.56)
                    add(a + 0.66, 1174.7, 0.30, "sine", 0.58)
                    add(a + 0.99, 1568.0, 0.62, "triangle", 0.68)
                }
            }
            13 -> {
                for (i in 0 until 8) {
                    val a = i * 0.63
                    add(a, 1568.0, 0.55, "triangle", 0.52)
                    add(a + 0.005, 1975.5, 0.50, "sine", 0.46)
                    add(a + 0.01, 2349.3, 0.45, "sine", 0.45)
                }
            }
            14 -> {
                for (i in 0 until 3) {
                    val a = i * 1.65
                    add(a, 523.25, 0.18, "triangle", 0.58)
                    add(a + 0.16, 659.25, 0.18, "triangle", 0.60)
                    add(a + 0.32, 783.99, 0.18, "triangle", 0.62)
                    add(a + 0.48, 1046.5, 0.30, "triangle", 0.66)
                    add(a + 0.80, 1318.5, 0.85, "triangle", 0.70)
                }
            }
            15 -> {
                for (i in 0 until 4) {
                    val a = i * 1.3
                    for (j in 0 until 2) {
                        val b = a + j * 0.55
                        for (c2 in 0 until 6) {
                            add(b + c2 * 0.07, if (c2 % 2 == 1) 1650.0 else 1320.0, 0.065,
                                "triangle", if (c2 % 2 == 1) 0.58 else 0.62)
                        }
                    }
                }
            }
            16 -> {
                for (i in 0 until 8) {
                    val a = i * 0.62
                    add(a, 880.0, 0.26, "triangle", 0.70)
                    add(a + 0.30, 659.25, 0.26, "triangle", 0.62)
                }
            }
            17 -> {
                val mf = listOf(523.25, 659.25, 783.99, 659.25, 587.33, 659.25, 523.25, 783.99)
                val mv = listOf(0.60, 0.64, 0.62, 0.56, 0.58, 0.60, 0.56, 0.64)
                for (i in 0 until 16) {
                    add(i * 0.30, mf[i % 8], if (i == 15) 0.50 else 0.34, "triangle", mv[i % 8])
                }
            }
            18 -> {
                val of = listOf(1318.5, 1174.7, 1046.5, 1174.7, 1318.5, 1568.0, 1318.5, 1046.5)
                for (i in 0 until 2) {
                    val a = i * 2.4
                    for (j in 0 until 8) {
                        add(a + j * 0.30, of[j], if (j == 7) 0.55 else 0.30, "sine",
                            if (j % 2 == 1) 0.55 else 0.60)
                    }
                }
            }
            19 -> {
                for (i in 0 until 4) {
                    val a = i * 1.5
                    add(a, 150.0, 0.45, "triangle", 0.72, 80.0)
                    add(a + 0.005, 320.0, 0.30, "triangle", 0.52)
                    add(a + 0.01, 90.0, 0.50, "sine", 0.55)
                }
            }
            20 -> {
                for (i in 0 until 8) {
                    val a = i * 0.62
                    val f1 = if (i % 2 == 0) 600.0 else 980.0
                    val f2 = if (i % 2 == 0) 980.0 else 600.0
                    add(a, f1, 0.60, "sine", 0.52, f2)
                }
            }
            else -> return notesFor(1)
        }
        return q
    }

    private fun wave(type: String, phase: Double): Double {
        val s = sin(2.0 * PI * phase)
        return when (type) {
            "square" -> if (s >= 0) 1.0 else -1.0
            "triangle" -> (2.0 / PI) * asin(s)
            else -> s
        }
    }

    /** 음성 알림(21~30) 앞에 먼저 울리는 고유 멜로디 — 소리마다 곡이 달라 목소리·속도와 상관없이 귀로 구분된다.
     *  1~20번과도 겹치지 않게 골랐고, 웹앱의 `SND_CUE` 와 같은 음을 쓴다.
     *  음성을 못 쓰는 기기에서는 이 멜로디를 두 번 울려 10가지가 서로 다르게 들리게 한다(11번 하나로 몰지 않는다). */
    fun cueNotes(kind: String): List<Note> = when (kind) {
        "v22" -> listOf(                                                   // 짧고 또렷한 2음
            Note(0.00, 1174.7, 0.10, "sine", 0.34),
            Note(0.13, 1568.0, 0.18, "sine", 0.30)
        )
        "v23" -> listOf(                                                   // 3음 하행
            Note(0.00, 1046.5, 0.20, "sine", 0.30),
            Note(0.22, 880.0, 0.20, "sine", 0.28),
            Note(0.44, 659.25, 0.45, "sine", 0.26)
        )
        "v24" -> listOf(                                                   // 부드러운 5도
            Note(0.00, 587.33, 0.35, "sine", 0.26),
            Note(0.30, 880.0, 0.55, "sine", 0.24)
        )
        "v25" -> listOf(                                                   // 낮고 긴 2음
            Note(0.00, 523.25, 0.45, "sine", 0.30),
            Note(0.60, 440.0, 0.60, "sine", 0.28)
        )
        "v26" -> listOf(                                                   // 빠른 4음 상승
            Note(0.00, 1318.5, 0.08, "triangle", 0.30),
            Note(0.09, 1568.0, 0.08, "triangle", 0.30),
            Note(0.18, 2093.0, 0.08, "triangle", 0.30),
            Note(0.27, 2637.0, 0.20, "triangle", 0.28)
        )
        "v27" -> listOf(                                                   // 낮은 2음
            Note(0.00, 392.0, 0.40, "sine", 0.34),
            Note(0.45, 329.63, 0.55, "sine", 0.30)
        )
        "v28" -> listOf(                                                   // 띵동(2번보다 한옥타브 위)
            Note(0.00, 1174.7, 0.24, "sine", 0.28),
            Note(0.26, 880.0, 0.45, "sine", 0.24)
        )
        "v29" -> listOf(                                                   // 같은 2음 모티프 두 번
            Note(0.00, 783.99, 0.16, "triangle", 0.28),
            Note(0.18, 1046.5, 0.16, "triangle", 0.30),
            Note(0.44, 783.99, 0.16, "triangle", 0.28),
            Note(0.62, 1046.5, 0.30, "triangle", 0.30)
        )
        "v30" -> listOf(                                                   // 긴급 벨
            Note(0.00, 988.0, 0.12, "square", 0.26),
            Note(0.16, 1318.5, 0.12, "square", 0.26),
            Note(0.32, 988.0, 0.12, "square", 0.26),
            Note(0.48, 1318.5, 0.28, "square", 0.30)
        )
        "ding" -> cueNotes("v28")                                          // 옛 이름
        "warn" -> cueNotes("v30")                                          // 옛 이름
        else -> listOf(                                                    // 21 · 모르는 이름 — 따뜻한 2음 상승
            Note(0.00, 659.25, 0.26, "triangle", 0.30),
            Note(0.16, 880.0, 0.40, "triangle", 0.30)
        )
    }

    /** 음성 알림 한 가지(21~30)의 앞멜로디 이름 */
    fun cueKind(id: Int): String = "v" + id.coerceIn(21, 30)

    fun renderCue(kind: String): Pair<ShortArray, Int> = renderNotes(cueNotes(kind))

    /** 음성을 못 쓸 때 — 그 소리의 멜로디를 쉼(CUE_GAP)을 두고 두 번 울린 PCM (11번 차임벨 대신) */
    fun renderVoiceFallback(id: Int): Pair<ShortArray, Int> {
        val base = cueNotes(cueKind(id))
        val span = base.maxOf { it.at + it.dur } + CUE_GAP
        return renderNotes(base + base.map { it.copy(at = it.at + span) })
    }

    /** 알림음 하나를 44.1kHz 모노 16-bit PCM 으로 렌더 */
    fun render(id: Int): Pair<ShortArray, Int> = renderNotes(notesFor(id))

    private fun renderNotes(notes: List<Note>): Pair<ShortArray, Int> {
        if (notes.isEmpty()) return Pair(ShortArray(0), 0)
        val total = notes.maxOf { it.at + it.dur }
        val n = max(1, ((total + 0.05) * SR).toInt())
        val buf = DoubleArray(n)
        for (note in notes) {
            val start = (note.at * SR).toInt()
            val len = (note.dur * SR).toInt()
            val peakT = min(0.02, note.dur * 0.25)
            var ph = 0.0
            for (i in 0 until len) {
                val idx = start + i
                if (idx >= n) break
                val t = i.toDouble() / SR
                val f = if (note.to > 0.0) note.f * (note.to / note.f).pow(t / note.dur) else note.f
                ph += f / SR
                val env = if (t <= peakT) {
                    0.0001.pow(1.0 - t / peakT) * note.vol.pow(t / peakT)
                } else {
                    val r = ((t - peakT) / (note.dur - peakT)).coerceIn(0.0, 1.0)
                    note.vol.pow(1.0 - r) * 0.0001.pow(r)
                }
                buf[idx] += wave(note.type, ph) * env
            }
        }
        // 겹치는 음이 찢어지지 않게: 최고점이 0.98 을 넘으면 전체를 같은 비율로 낮춘다(웹의 압축기 대응)
        var peak = 0.0
        for (s in buf) if (abs(s) > peak) peak = abs(s)
        val scale = if (peak > 0.98) 0.98 / peak else 1.0
        val out = ShortArray(n)
        for (i in 0 until n) {
            val x = (buf[i] * scale).coerceIn(-1.0, 1.0)
            out[i] = (x * 32767.0).toInt().toShort()
        }
        return Pair(out, ((total + 0.1) * 1000).toInt())
    }

    /** 실제 재생 — 호출 스레드를 막지 않게 새 스레드에서 AudioTrack 으로 쓴다 */
    fun play(ctx: Context, id: Int) {
        val v = id.coerceIn(1, 20)
        if (v == 10) {
            SoundAlert.vibrate(ctx, longArrayOf(0, 200, 100, 200))
            return
        }
        val (samples, durMs) = render(v)
        playPcm(ctx, samples, durMs)
    }

    /** v2.1.16 — 기상 알람용 반복 재생기. stop() 을 부를 때까지 같은 소리를 끝없이 되풀이한다. */
    class PcmLoop internal constructor(private val track: AudioTrack?) {
        @Volatile private var stopped = false
        val isStopped: Boolean get() = stopped
        internal fun markStopped() { stopped = true }
        fun stop() {
            stopped = true
            try { track?.pause() } catch (e: Exception) {}
            try { track?.flush() } catch (e: Exception) {}
            try { track?.stop() } catch (e: Exception) {}
            try { track?.release() } catch (e: Exception) {}
        }
    }

    /** PCM 을 알람 스트림(기본 USAGE_ALARM)으로 반복 재생한다 — 3329 기상 알람(1~9·11~20번)용 (v2.1.16)
     *  · SoundAlert 와 똑같은 합성 음원(SoundSynth.render)을 쓰되 스트림만 USAGE_ALARM 이다.
     *  · 「알람 해제」를 누를 때까지(자동 종료 없음) 끊이지 않게 이어서 울린다. */
    fun playLoop(ctx: Context, samples: ShortArray, usage: Int = AudioAttributes.USAGE_ALARM): PcmLoop? {
        if (samples.isEmpty()) return null
        val track = try {
            val attrs = AudioAttributes.Builder()
                .setUsage(usage)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build()
            val minBuf = try {
                AudioTrack.getMinBufferSize(SR, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
            } catch (e0: Exception) { 4096 }
            val fmt = AudioFormat.Builder()
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setSampleRate(SR)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                .build()
            AudioTrack.Builder()
                .setAudioAttributes(attrs)
                .setAudioFormat(fmt)
                .setBufferSizeInBytes(max(minBuf, 8192))
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build()
        } catch (e: Exception) { null } ?: return null
        val loop = PcmLoop(track)
        try { track.play() } catch (e: Exception) { loop.stop(); return null }
        try {
            Thread {
                try {
                    var off = 0
                    while (!loop.isStopped) {
                        val chunk = minOf(4096, samples.size - off)
                        val n = track.write(samples, off, chunk)
                        if (n <= 0) break
                        off += n
                        if (off >= samples.size) off = 0
                    }
                } catch (e: Exception) {
                    // 해제·중지로 끊기면 조용히 빠져나온다
                } finally {
                    loop.markStopped()
                }
            }.apply { name = "hn-puls-alarm-sound"; isDaemon = true }.start()
        } catch (e: Exception) { loop.stop(); return null }
        return loop
    }

    /** PCM 을 그대로 재생(음성 알림의 선행 차임도 이 길로 낸다) */
    fun playPcm(ctx: Context, samples: ShortArray, durMs: Int) {
        if (samples.isEmpty()) return
        Thread {
            var track: AudioTrack? = null
            try {
                val minBuf = AudioTrack.getMinBufferSize(
                    SR, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT
                )
                val attrs = AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_NOTIFICATION_EVENT)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build()
                val fmt = AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(SR)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
                track = AudioTrack.Builder()
                    .setAudioAttributes(attrs)
                    .setAudioFormat(fmt)
                    .setBufferSizeInBytes(max(minBuf, samples.size * 2))
                    .setTransferMode(AudioTrack.MODE_STATIC)
                    .build()
                track.write(samples, 0, samples.size)
                track.play()
                Thread.sleep(durMs.toLong().coerceAtLeast(200))
            } catch (e: Exception) {
                // 소리를 못 내도 알림 자체는 그대로 남는다
            } finally {
                try { track?.stop() } catch (e: Exception) {}
                try { track?.release() } catch (e: Exception) {}
            }
        }.start()
    }
}
