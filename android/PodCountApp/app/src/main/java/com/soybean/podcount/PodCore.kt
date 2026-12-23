package com.soybean.podcount

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.app.Application
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import androidx.annotation.RequiresApi
import androidx.exifinterface.media.ExifInterface
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.nio.FloatBuffer
import java.util.Arrays
import java.util.Locale
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

enum class Scene(
    val key: String,
    val title: String,
    val short: String,
    val hint: String,
    val threshold: Float,
    val note: String,
    val prefix: String,
) {
    MIZHI("mizhi", "密植 · 崇州", "密植", "分支少、豆荚分布较均匀", 0.43f, "本产区 test MAE 2.05", "CZ-"),
    XIXI("xizhi", "稀植 · 仁寿", "稀植", "分支多、荚体互相叠压", 0.31f, "本产区 test MAE 3.93", "RS-"),
}

/** 按 前缀 + (起始号 + 导入顺序) 生成编号，至少补足 3 位数字 */
fun formatPodNumber(prefix: String, startNo: Int, index: Int): String {
    val n = startNo + index
    return prefix + n.toString().padStart(3, '0')
}

/** 校准扫描的最低置信度：每张校准图只推理一次，保留 ≥ 该值的候选框，之后只过滤不重跑模型 */
const val CALIB_FLOOR = 0.05f

/** 每个场景当前生效的阈值与来源（default / manual / calibrated） */
data class ThresholdSetting(
    val value: Float,
    val source: String = "default",
    val samples: Int = 0,
    val mae: Float = 0f,
    val maxErr: Int = 0,
    val ts: Long = 0L,
) {
    val isDefault: Boolean get() = source == "default"
}

fun formatThreshold(v: Float): String = String.format(Locale.US, "%.2f", v)

/** 校准向导中的一张图（truth = 人工确认的真实荚数） */
data class CalibItem(val uri: String, val name: String, val truth: Int)

/** 阈值扫描曲线上的一个点：threshold 为该档阈值，mae/maxErr/bias 为该档在全部校准图上的误差 */
data class CalibSweepPoint(
    val threshold: Float,
    val mae: Float,
    val maxErr: Int,
    val bias: Float,
)

data class CalibPerImage(
    val name: String,
    val truth: Int,
    val pred: Int,
    val err: Int,
)

data class CalibrationResult(
    val scene: Scene,
    val bestThreshold: Float,
    val bestMae: Float,
    val bestMaxErr: Int,
    val bestBias: Float,
    val defaultThreshold: Float,
    val defaultMae: Float,
    val defaultMaxErr: Int,
    val defaultBias: Float,
    val samples: Int,
    val curve: List<CalibSweepPoint>,
    val perImage: List<CalibPerImage>,
)

sealed interface CalibUiState {
    data object Idle : CalibUiState
    data class Running(val scene: Scene, val total: Int, val done: Int, val current: String) : CalibUiState
    data class Done(val result: CalibrationResult) : CalibUiState
    data class Failed(val scene: Scene, val message: String) : CalibUiState
}

/**
 * 纯函数：根据每张图在最低阈值下保留的候选框置信度列表，扫描 0.05–0.90（步长 0.01），
 * 取平均绝对误差 MAE 最小的阈值（平手时优先更接近默认阈值）。
 */
fun computeCalibrationResult(
    scene: Scene,
    items: List<CalibItem>,
    confidences: List<List<Float>>,
): CalibrationResult {
    require(items.isNotEmpty() && items.size == confidences.size)
    val truths = items.map { it.truth }
    val curve = ArrayList<CalibSweepPoint>(86)
    for (k in 5..90) {
        val t = k / 100f
        var absSum = 0
        var maxErr = 0
        var biasSum = 0
        for (i in items.indices) {
            val pred = confidences[i].count { it >= t }
            val err = pred - truths[i]
            absSum += abs(err)
            if (abs(err) > maxErr) maxErr = abs(err)
            biasSum += err
        }
        val n = items.size
        curve.add(CalibSweepPoint(t, absSum.toFloat() / n, maxErr, biasSum.toFloat() / n))
    }
    val default = scene.threshold
    val nearestDefault = curve.minByOrNull { abs(it.threshold - default) } ?: curve.first()
    var best = curve.first()
    for (p in curve) {
        val better = p.mae < best.mae - 1e-6f ||
            (abs(p.mae - best.mae) <= 1e-6f && abs(p.threshold - default) < abs(best.threshold - default))
        if (better) best = p
    }
    val perImage = items.indices.map { i ->
        val pred = confidences[i].count { it >= best.threshold }
        CalibPerImage(items[i].name, truths[i], pred, pred - truths[i])
    }
    return CalibrationResult(
        scene = scene,
        bestThreshold = best.threshold,
        bestMae = best.mae,
        bestMaxErr = best.maxErr,
        bestBias = best.bias,
        defaultThreshold = nearestDefault.threshold,
        defaultMae = nearestDefault.mae,
        defaultMaxErr = nearestDefault.maxErr,
        defaultBias = nearestDefault.bias,
        samples = items.size,
        curve = curve,
        perImage = perImage,
    )
}

data class Det(val x1: Float, val y1: Float, val x2: Float, val y2: Float, val conf: Float)

data class ImageResult(
    val name: String,
    val uri: String,
    val count: Int,
    val meanConf: Float,
    val boxes: List<Det>,
    val no: String = "",
)

/** 已导入、等待计数的图片（编号在展示/开始时按当前前缀与起始号实时计算） */
data class PendingItem(
    val uri: String,
    val name: String,
)

data class HistoryItem(
    val no: String,
    val name: String,
    val count: Int,
    val meanConf: Float,
)

data class HistoryEntry(
    val ts: Long,
    val scene: Scene,
    val items: List<HistoryItem>,
    val threshold: Float = 0f,
) {
    val total: Int get() = items.sumOf { it.count }
    val average: Float get() = if (items.isEmpty()) 0f else total.toFloat() / items.size
}

sealed interface UiState {
    data class Home(val recent: List<ImageResult> = emptyList(), val lastScene: Scene = Scene.MIZHI) : UiState
    data class Processing(val total: Int, val done: Int, val current: String) : UiState
    data class Results(val results: List<ImageResult>, val scene: Scene, val threshold: Float = 0f) : UiState
}

object ImageLoader {

    fun loadBitmap(context: Context, uri: Uri, maxSide: Int = 2048): Bitmap {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            try {
                return decodeP(context, uri, maxSide)
            } catch (_: Throwable) {
                // 小米/华为等定制系统上 ImageDecoder 偶有失败，回退到 BitmapFactory
            }
        }
        return decodeLegacy(context, uri, maxSide)
    }

    @RequiresApi(Build.VERSION_CODES.P)
    private fun decodeP(context: Context, uri: Uri, maxSide: Int): Bitmap {
        val src = ImageDecoder.createSource(context.contentResolver, uri)
        val bmp = ImageDecoder.decodeBitmap(src) { decoder, info, _ ->
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            val w = info.size.width
            val h = info.size.height
            val s = min(1f, maxSide.toFloat() / max(w, h))
            if (s < 1f) {
                decoder.setTargetSize(max(1, (w * s).roundToInt()), max(1, (h * s).roundToInt()))
            }
        }
        return bmp.copy(Bitmap.Config.ARGB_8888, false) ?: bmp
    }

    private fun decodeLegacy(context: Context, uri: Uri, maxSide: Int): Bitmap {
        val cr = context.contentResolver
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        cr.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
        var sample = 1
        while (max(bounds.outWidth, bounds.outHeight) / sample > maxSide * 2) sample *= 2
        val opts = BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }
        val raw = cr.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, opts) }
            ?: throw IllegalStateException("无法读取图片")
        val orientation = try {
            cr.openInputStream(uri)?.use {
                ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
            } ?: ExifInterface.ORIENTATION_NORMAL
        } catch (_: Throwable) {
            ExifInterface.ORIENTATION_NORMAL
        }
        val m = Matrix()
        when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90 -> m.postRotate(90f)
            ExifInterface.ORIENTATION_ROTATE_180 -> m.postRotate(180f)
            ExifInterface.ORIENTATION_ROTATE_270 -> m.postRotate(270f)
            ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> m.postScale(-1f, 1f)
            ExifInterface.ORIENTATION_FLIP_VERTICAL -> m.postScale(1f, -1f)
            ExifInterface.ORIENTATION_TRANSPOSE -> { m.postRotate(90f); m.postScale(-1f, 1f) }
            ExifInterface.ORIENTATION_TRANSVERSE -> { m.postRotate(270f); m.postScale(-1f, 1f) }
        }
        val rotated = Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, m, true)
        if (rotated != raw) raw.recycle()
        return rotated
    }

    fun displayName(context: Context, uri: Uri): String {
        try {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    val n = c.getString(0)
                    if (!n.isNullOrBlank()) return n
                }
            }
        } catch (_: Throwable) {
            // ignore and fall back
        }
        return uri.lastPathSegment?.substringAfterLast('/') ?: "image"
    }
}

class PodDetector(private val context: Context) {

    private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
    private var session: OrtSession? = null
    private var sessionModel: String = ""

    private fun ensure(model: String): OrtSession {
        session?.let { if (sessionModel == model) return it }
        session?.close()
        session = null
        val app = context.applicationContext
        val updateTime = runCatching {
            app.packageManager.getPackageInfo(app.packageName, 0).lastUpdateTime
        }.getOrDefault(0L)
        val file = File(context.filesDir, "models_${model}_$updateTime.onnx")
        if (!file.exists() || file.length() < 1024L) {
            val tmp = File(context.filesDir, "models_${model}_$updateTime.tmp")
            val assetPath = "models/$model.onnx"
            val input = try {
                context.assets.open(assetPath)
            } catch (e: Exception) {
                throw IllegalStateException("安装包缺少模型文件 $assetPath", e)
            }
            input.use { inp ->
                tmp.outputStream().use { out -> inp.copyTo(out) }
            }
            if (!tmp.renameTo(file)) {
                tmp.copyTo(file, overwrite = true)
                tmp.delete()
            }
        }
        val opts = OrtSession.SessionOptions()
        opts.setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT)
        opts.setIntraOpNumThreads(Runtime.getRuntime().availableProcessors().coerceIn(2, 4))
        val s = env.createSession(file.absolutePath, opts)
        session = s
        sessionModel = model
        return s
    }

    fun detect(bmp: Bitmap, model: String, conf: Float, iouThr: Float = 0.7f): List<Det> =
        detectCandidates(bmp, model, conf, iouThr)

    /** 只按最低分 floor 筛一次并做 NMS，返回全部候选框（供阈值扫描复用；后续只需按 conf 过滤） */
    fun detectCandidates(bmp: Bitmap, model: String, floor: Float, iouThr: Float = 0.7f): List<Det> {
        val s = ensure(model)
        val S = 1024
        val bw = bmp.width
        val bh = bmp.height
        val scale = min(S.toFloat() / bw, S.toFloat() / bh)
        val nw = max(1, (bw * scale).roundToInt())
        val nh = max(1, (bh * scale).roundToInt())
        val padX = (S - nw) / 2
        val padY = (S - nh) / 2

        val scaled = Bitmap.createScaledBitmap(bmp, nw, nh, true)
        val pix = IntArray(nw * nh)
        scaled.getPixels(pix, 0, nw, 0, 0, nw, nh)
        if (scaled != bmp) scaled.recycle()

        val plane = S * S
        val data = FloatArray(3 * plane)
        Arrays.fill(data, 114f / 255f)
        var i = 0
        for (y in 0 until nh) {
            val row = (y + padY) * S + padX
            for (x in 0 until nw) {
                val c = pix[i++]
                val o = row + x
                data[o] = ((c shr 16) and 0xFF) / 255f
                data[plane + o] = ((c shr 8) and 0xFF) / 255f
                data[2 * plane + o] = (c and 0xFF) / 255f
            }
        }

        val fb = FloatBuffer.wrap(data)
        val tensor = OnnxTensor.createTensor(env, fb, longArrayOf(1, 3, S.toLong(), S.toLong()))
        val res = s.run(mapOf("images" to tensor))
        try {
            @Suppress("UNCHECKED_CAST")
            val raw = res.get(0).value as Array<Array<FloatArray>>
            val pred = raw[0]
            val d1 = pred.size
            val d2 = pred[0].size
            // 输出为 [1, 5, 21504]（单类）：0..3 是已解码的 cx,cy,w,h（1024 输入像素坐标），4 是置信度
            // 兼顾 [1, N, 5] 布局
            val byRow = d1 <= 5
            val n = if (byRow) d2 else d1
            val cand = ArrayList<Det>()
            for (k in 0 until n) {
                val score = if (byRow) pred[4][k] else pred[k][4]
                if (score < floor) continue
                val cx = if (byRow) pred[0][k] else pred[k][0]
                val cy = if (byRow) pred[1][k] else pred[k][1]
                val w = if (byRow) pred[2][k] else pred[k][2]
                val h = if (byRow) pred[3][k] else pred[k][3]
                var x1 = (cx - w / 2f - padX) / scale
                var y1 = (cy - h / 2f - padY) / scale
                var x2 = (cx + w / 2f - padX) / scale
                var y2 = (cy + h / 2f - padY) / scale
                x1 = x1.coerceIn(0f, bw.toFloat())
                y1 = y1.coerceIn(0f, bh.toFloat())
                x2 = x2.coerceIn(0f, bw.toFloat())
                y2 = y2.coerceIn(0f, bh.toFloat())
                if (x2 > x1 && y2 > y1) {
                    // 归一化到 0..1，显示时按任意尺寸的位图等比映射
                    cand.add(Det(x1 / bw, y1 / bh, x2 / bw, y2 / bh, score))
                }
            }
            cand.sortByDescending { it.conf }
            val keep = ArrayList<Det>()
            for (c in cand) {
                var ok = true
                for (p in keep) {
                    if (iou(c, p) > iouThr) {
                        ok = false
                        break
                    }
                }
                if (ok) keep.add(c)
            }
            return keep
        } finally {
            res.close()
            tensor.close()
        }
    }

    private fun iou(a: Det, b: Det): Float {
        val ix1 = max(a.x1, b.x1)
        val iy1 = max(a.y1, b.y1)
        val ix2 = min(a.x2, b.x2)
        val iy2 = min(a.y2, b.y2)
        val iw = ix2 - ix1
        val ih = iy2 - iy1
        if (iw <= 0f || ih <= 0f) return 0f
        val inter = iw * ih
        val ua = (a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - inter
        return if (ua <= 0f) 0f else inter / ua
    }
}

class PodViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("podcount", Context.MODE_PRIVATE)
    private val detector = PodDetector(app)

    private val _scene = MutableStateFlow(
        runCatching { Scene.valueOf(prefs.getString("scene", Scene.MIZHI.name) ?: Scene.MIZHI.name) }
            .getOrDefault(Scene.MIZHI)
    )
    val scene: StateFlow<Scene> = _scene.asStateFlow()

    private val _thresholds = MutableStateFlow(loadThresholds())
    val thresholds: StateFlow<Map<Scene, ThresholdSetting>> = _thresholds.asStateFlow()

    private val _calibState = MutableStateFlow<CalibUiState>(CalibUiState.Idle)
    val calibState: StateFlow<CalibUiState> = _calibState.asStateFlow()
    private var calibJob: Job? = null

    private val _dark = MutableStateFlow(prefs.getBoolean("dark", true))
    val darkTheme: StateFlow<Boolean> = _dark.asStateFlow()

    private val _prefix = MutableStateFlow(prefs.getString("prefix", null) ?: _scene.value.prefix)
    val prefix: StateFlow<String> = _prefix.asStateFlow()

    private val _startNo = MutableStateFlow(prefs.getInt("startNo", 1).coerceAtLeast(1))
    val startNo: StateFlow<Int> = _startNo.asStateFlow()

    private val _pending = MutableStateFlow<List<PendingItem>>(emptyList())
    val pending: StateFlow<List<PendingItem>> = _pending.asStateFlow()

    private val _history = MutableStateFlow(loadHistory())
    val history: StateFlow<List<HistoryEntry>> = _history.asStateFlow()

    private val _state = MutableStateFlow<UiState>(UiState.Home())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 4)
    val messages = _messages.asSharedFlow()

    private var job: Job? = null
    private var lastResults: List<ImageResult> = emptyList()
    private var lastScene: Scene = _scene.value
    private var lastThreshold: Float = _thresholds.value[_scene.value]?.value ?: _scene.value.threshold

    fun setScene(s: Scene) {
        val old = _scene.value
        _scene.value = s
        prefs.edit().putString("scene", s.name).apply()
        // 用户没改过前缀时，切场景自动换成该产区的默认前缀（CZ- / RS-）
        if (_prefix.value == old.prefix || _prefix.value.isBlank()) {
            _prefix.value = s.prefix
            prefs.edit().putString("prefix", s.prefix).apply()
        }
    }

    fun toggleTheme() {
        _dark.value = !_dark.value
        prefs.edit().putBoolean("dark", _dark.value).apply()
    }

    fun setPrefix(v: String) {
        val clean = v.filter { it.code in 32..126 }.take(12)
        _prefix.value = clean
        prefs.edit().putString("prefix", clean).apply()
    }

    fun setStartNo(v: Int) {
        val n = v.coerceIn(1, 999999)
        _startNo.value = n
        prefs.edit().putInt("startNo", n).apply()
    }

    // ---------------------------------------------------------------- 阈值与校准

    fun thresholdFor(scene: Scene): Float = _thresholds.value[scene]?.value ?: scene.threshold

    fun setThreshold(scene: Scene, value: Float) {
        val v = snapThresholdValue(value)
        val setting = if (abs(v - scene.threshold) < 0.005f) {
            ThresholdSetting(scene.threshold, "default")
        } else {
            ThresholdSetting(v, "manual")
        }
        updateThreshold(scene, setting)
        _messages.tryEmit(
            if (setting.isDefault) "已恢复默认阈值 ${formatThreshold(scene.threshold)}"
            else "阈值已设为 ${formatThreshold(v)}"
        )
    }

    fun resetThreshold(scene: Scene) {
        updateThreshold(scene, ThresholdSetting(scene.threshold, "default"))
        _messages.tryEmit("已恢复默认阈值 ${formatThreshold(scene.threshold)}")
    }

    fun applyCalibration(scene: Scene, value: Float, samples: Int, mae: Float, maxErr: Int) {
        val v = snapThresholdValue(value)
        updateThreshold(
            scene,
            ThresholdSetting(
                value = v,
                source = "calibrated",
                samples = samples.coerceAtLeast(0),
                mae = mae.coerceAtLeast(0f),
                maxErr = maxErr.coerceAtLeast(0),
                ts = System.currentTimeMillis(),
            )
        )
        _messages.tryEmit("已应用校准阈值 ${formatThreshold(v)}")
    }

    private fun snapThresholdValue(v: Float): Float =
        (v.coerceIn(0.05f, 0.90f) * 100f).roundToInt() / 100f

    private fun updateThreshold(scene: Scene, setting: ThresholdSetting) {
        _thresholds.value = _thresholds.value + (scene to setting)
        val o = JSONObject()
        o.put("value", setting.value.toDouble())
        o.put("source", setting.source)
        o.put("samples", setting.samples)
        o.put("mae", setting.mae.toDouble())
        o.put("maxErr", setting.maxErr)
        o.put("ts", setting.ts)
        prefs.edit().putString("thr_${scene.key}", o.toString()).apply()
    }

    private fun loadThresholds(): Map<Scene, ThresholdSetting> =
        Scene.entries.associateWith { s ->
            val o = prefs.getString("thr_${s.key}", null)?.let { runCatching { JSONObject(it) }.getOrNull() }
            if (o == null) {
                ThresholdSetting(s.threshold)
            } else {
                val v = snapThresholdValue(o.optDouble("value", s.threshold.toDouble()).toFloat())
                val src = o.optString("source", "default")
                if (src == "calibrated" || src == "manual") {
                    ThresholdSetting(
                        value = v,
                        source = src,
                        samples = o.optInt("samples", 0),
                        mae = o.optDouble("mae", 0.0).toFloat(),
                        maxErr = o.optInt("maxErr", 0),
                        ts = o.optLong("ts", 0L),
                    )
                } else {
                    ThresholdSetting(s.threshold)
                }
            }
        }

    fun startCalibration(scene: Scene, items: List<CalibItem>) {
        if (items.size < 3) {
            _messages.tryEmit("至少选择 3 张校准图片")
            return
        }
        if (items.size > 10) {
            _messages.tryEmit("最多选择 10 张校准图片")
            return
        }
        calibJob?.cancel()
        calibJob = viewModelScope.launch {
            _calibState.value = CalibUiState.Running(scene, items.size, 0, "")
            try {
                val app = getApplication<Application>()
                val confs = ArrayList<List<Float>>(items.size)
                for ((i, item) in items.withIndex()) {
                    _calibState.value = CalibUiState.Running(scene, items.size, i, item.name)
                    val c = withContext(Dispatchers.Default) {
                        val bmp = ImageLoader.loadBitmap(app, Uri.parse(item.uri), 2048)
                        try {
                            detector.detectCandidates(bmp, scene.key, CALIB_FLOOR).map { it.conf }
                        } finally {
                            bmp.recycle()
                        }
                    }
                    confs.add(c)
                }
                _calibState.value = CalibUiState.Done(computeCalibrationResult(scene, items, confs))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _calibState.value = CalibUiState.Failed(scene, e.message ?: e.javaClass.simpleName)
            }
        }
    }

    fun cancelCalibration() {
        calibJob?.cancel()
        calibJob = null
        _calibState.value = CalibUiState.Idle
    }

    fun clearCalibration() {
        cancelCalibration()
    }

    fun numberFor(index: Int): String = formatPodNumber(_prefix.value, _startNo.value, index)

    /** 把选中的照片加入「本次任务预览」，按导入顺序排队（同一张图不会重复加入） */
    fun addPending(uris: List<Uri>) {
        if (uris.isEmpty()) return
        val app = getApplication<Application>()
        viewModelScope.launch {
            val existing = _pending.value.map { it.uri }.toSet()
            val added = withContext(Dispatchers.IO) {
                uris.map { u ->
                    val s = u.toString()
                    PendingItem(s, ImageLoader.displayName(app, u))
                }
            }.filter { it.uri !in existing }.distinctBy { it.uri }
            if (added.isEmpty()) {
                _messages.tryEmit("所选图片已在本次任务中")
            } else {
                _pending.value = _pending.value + added
                _messages.tryEmit("已加入 ${added.size} 张，待计数共 ${_pending.value.size} 张")
            }
        }
    }

    fun clearPending() {
        _pending.value = emptyList()
    }

    fun startPending() {
        val items = _pending.value
        if (items.isEmpty()) return
        val app = getApplication<Application>()
        val scene = _scene.value
        val thr = thresholdFor(scene)
        val numbers = items.indices.map { numberFor(it) }
        job?.cancel()
        job = viewModelScope.launch {
            _state.value = UiState.Processing(items.size, 0, "")
            val out = ArrayList<ImageResult>()
            try {
                for ((i, p) in items.withIndex()) {
                    val uri = Uri.parse(p.uri)
                    _state.value = UiState.Processing(items.size, i, p.name)
                    val r = withContext(Dispatchers.Default) {
                        val bmp = ImageLoader.loadBitmap(app, uri, 2048)
                        try {
                            val boxes = detector.detect(bmp, scene.key, thr)
                            val mean = if (boxes.isEmpty()) 0f
                            else (boxes.sumOf { it.conf.toDouble() } / boxes.size).toFloat()
                            ImageResult(p.name, p.uri, boxes.size, mean, boxes, numbers[i])
                        } finally {
                            bmp.recycle()
                        }
                    }
                    out.add(r)
                }
                lastResults = out
                lastScene = scene
                lastThreshold = thr
                _pending.value = emptyList()
                addHistory(scene, thr, out)
                _state.value = UiState.Results(out, scene, thr)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.value = UiState.Home(lastResults, lastScene)
                _messages.tryEmit("处理失败：${e.message ?: e.javaClass.simpleName}")
            }
        }
    }

    private fun addHistory(scene: Scene, threshold: Float, results: List<ImageResult>) {
        val entry = HistoryEntry(
            ts = System.currentTimeMillis(),
            scene = scene,
            items = results.map { HistoryItem(it.no, it.name, it.count, it.meanConf) },
            threshold = threshold,
        )
        val list = (listOf(entry) + _history.value).take(50)
        _history.value = list
        saveHistory(list)
    }

    fun clearHistory() {
        _history.value = emptyList()
        prefs.edit().remove("history").apply()
        _messages.tryEmit("历史记录已清空")
    }

    private fun loadHistory(): List<HistoryEntry> {
        val raw = prefs.getString("history", null) ?: return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            val list = ArrayList<HistoryEntry>()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                val sc = runCatching { Scene.valueOf(o.optString("scene", Scene.MIZHI.name)) }
                    .getOrDefault(Scene.MIZHI)
                val itemsArr = o.optJSONArray("items") ?: JSONArray()
                val items = ArrayList<HistoryItem>()
                for (j in 0 until itemsArr.length()) {
                    val it = itemsArr.getJSONObject(j)
                    items.add(
                        HistoryItem(
                            no = it.optString("no", ""),
                            name = it.optString("name", ""),
                            count = it.optInt("count", 0),
                            meanConf = it.optDouble("mean", 0.0).toFloat(),
                        )
                    )
                }
                val thr = o.optDouble("threshold", sc.threshold.toDouble()).toFloat()
                list.add(HistoryEntry(o.optLong("ts", 0L), sc, items, if (thr > 0f) thr else sc.threshold))
            }
            list
        }.getOrDefault(emptyList())
    }

    private fun saveHistory(list: List<HistoryEntry>) {
        runCatching {
            val arr = JSONArray()
            list.forEach { e ->
                val o = JSONObject()
                o.put("ts", e.ts)
                o.put("scene", e.scene.name)
                o.put("threshold", (if (e.threshold > 0f) e.threshold else e.scene.threshold).toDouble())
                val itemsArr = JSONArray()
                e.items.forEach { item ->
                    val io = JSONObject()
                    io.put("no", item.no)
                    io.put("name", item.name)
                    io.put("count", item.count)
                    io.put("mean", item.meanConf.toDouble())
                    itemsArr.put(io)
                }
                o.put("items", itemsArr)
                arr.put(o)
            }
            prefs.edit().putString("history", arr.toString()).apply()
        }
    }

    fun cancel() {
        job?.cancel()
        _state.value = UiState.Home(lastResults, lastScene)
    }

    fun goHome() {
        _state.value = UiState.Home(lastResults, lastScene)
    }

    fun viewLast() {
        if (lastResults.isNotEmpty()) _state.value = UiState.Results(lastResults, lastScene, lastThreshold)
    }

    fun csv(): String {
        val sb = StringBuilder("\uFEFF")
        sb.append("编号,文件名,场景,阈值,荚数,平均置信度\r\n")
        lastResults.forEach { r ->
            sb.append(esc(r.no)).append(',')
                .append(esc(r.name)).append(',')
                .append(lastScene.title).append(',')
                .append(formatThreshold(lastThreshold)).append(',')
                .append(r.count).append(',')
                .append(String.format(Locale.US, "%.3f", r.meanConf)).append("\r\n")
        }
        return sb.toString()
    }

    private fun esc(s: String): String =
        if (s.contains(',') || s.contains('"') || s.contains('\n')) {
            "\"" + s.replace("\"", "\"\"") + "\""
        } else s
}
