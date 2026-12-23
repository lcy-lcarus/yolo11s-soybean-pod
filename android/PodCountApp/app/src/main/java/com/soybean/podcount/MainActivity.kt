package com.soybean.podcount

import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.abs
import kotlin.math.min
import kotlin.math.roundToInt

class MainActivity : ComponentActivity() {

    private val vm: PodViewModel by viewModels()

    private val pickLauncher = registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (!uris.isNullOrEmpty()) vm.addPending(uris)
    }

    private val exportLauncher = registerForActivityResult(ActivityResultContracts.CreateDocument("text/csv")) { uri ->
        if (uri != null) {
            val ok = runCatching {
                contentResolver.openOutputStream(uri)?.use { out ->
                    out.write(vm.csv().toByteArray(Charsets.UTF_8))
                } ?: error("无法打开输出文件")
            }.isSuccess
            Toast.makeText(this, if (ok) "CSV 已保存" else "保存 CSV 失败", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val dark by vm.darkTheme.collectAsStateWithLifecycle()
            PodCountTheme(darkTheme = dark) {
                val state by vm.state.collectAsStateWithLifecycle()
                val scene by vm.scene.collectAsStateWithLifecycle()
                val pending by vm.pending.collectAsStateWithLifecycle()
                val history by vm.history.collectAsStateWithLifecycle()
                val prefix by vm.prefix.collectAsStateWithLifecycle()
                val startNo by vm.startNo.collectAsStateWithLifecycle()
                val thresholds by vm.thresholds.collectAsStateWithLifecycle()
                val calibState by vm.calibState.collectAsStateWithLifecycle()
                val snackbar = remember { SnackbarHostState() }

                LaunchedEffect(Unit) {
                    vm.messages.collect { snackbar.showSnackbar(it) }
                }

                val bg = MaterialTheme.colorScheme.background
                LaunchedEffect(dark) {
                    window.statusBarColor = bg.toArgb()
                    window.navigationBarColor = bg.toArgb()
                    WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = !dark
                }

                BackHandler(enabled = state is UiState.Processing) { vm.cancel() }
                BackHandler(enabled = state is UiState.Results) { vm.goHome() }

                Scaffold(
                    containerColor = bg,
                    snackbarHost = { SnackbarHost(snackbar) },
                ) { inner ->
                    Box(Modifier.fillMaxSize().padding(inner)) {
                        when (val st = state) {
                            is UiState.Home -> HomeScreen(
                                scene = scene,
                                dark = dark,
                                pending = pending,
                                history = history,
                                prefix = prefix,
                                startNo = startNo,
                                onScene = vm::setScene,
                                onPrefix = vm::setPrefix,
                                onStartNo = vm::setStartNo,
                                onPick = { pickLauncher.launch(arrayOf("image/*")) },
                                onClearPending = vm::clearPending,
                                onStart = vm::startPending,
                                onToggleTheme = vm::toggleTheme,
                                onClearHistory = vm::clearHistory,
                                thresholds = thresholds,
                                calibState = calibState,
                                onSetThreshold = vm::setThreshold,
                                onResetThreshold = vm::resetThreshold,
                                onApplyCalibration = vm::applyCalibration,
                                onStartCalibration = vm::startCalibration,
                                onCancelCalibration = vm::cancelCalibration,
                                onClearCalibration = vm::clearCalibration,
                            )

                            is UiState.Processing -> ProcessingScreen(
                                total = st.total,
                                done = st.done,
                                current = st.current,
                                onCancel = vm::cancel,
                            )

                            is UiState.Results -> ResultScreen(
                                scene = st.scene,
                                threshold = st.threshold,
                                results = st.results,
                                onBack = vm::goHome,
                                onPickAgain = {
                                    vm.goHome()
                                    pickLauncher.launch(arrayOf("image/*"))
                                },
                                onExport = { exportLauncher.launch("菽图同归_计数结果.csv") },
                            )
                        }
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- 通用组件

@Composable
private fun BCard(
    modifier: Modifier = Modifier,
    padding: PaddingValues = PaddingValues(14.dp),
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.9f)),
    ) {
        Column(Modifier.padding(padding), content = content)
    }
}

@Composable
private fun CircleIconButton(icon: ImageVector, desc: String, onClick: () -> Unit) {
    Surface(
        shape = CircleShape,
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.9f)),
        modifier = Modifier.size(40.dp),
    ) {
        IconButton(onClick = onClick, modifier = Modifier.fillMaxSize()) {
            Icon(icon, contentDescription = desc, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
        }
    }
}

// ---------------------------------------------------------------- 首页

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun HomeScreen(
    scene: Scene,
    dark: Boolean,
    pending: List<PendingItem>,
    history: List<HistoryEntry>,
    prefix: String,
    startNo: Int,
    onScene: (Scene) -> Unit,
    onPrefix: (String) -> Unit,
    onStartNo: (Int) -> Unit,
    onPick: () -> Unit,
    onClearPending: () -> Unit,
    onStart: () -> Unit,
    onToggleTheme: () -> Unit,
    onClearHistory: () -> Unit,
    thresholds: Map<Scene, ThresholdSetting>,
    calibState: CalibUiState,
    onSetThreshold: (Scene, Float) -> Unit,
    onResetThreshold: (Scene) -> Unit,
    onApplyCalibration: (Scene, Float, Int, Float, Int) -> Unit,
    onStartCalibration: (Scene, List<CalibItem>) -> Unit,
    onCancelCalibration: () -> Unit,
    onClearCalibration: () -> Unit,
) {
    var showInfo by remember { mutableStateOf(false) }
    var showSettings by remember { mutableStateOf(false) }
    var showAllPending by remember { mutableStateOf(false) }
    var showAllHistory by remember { mutableStateOf(false) }
    var detail by remember { mutableStateOf<HistoryEntry?>(null) }
    var thresholdScene by remember { mutableStateOf<Scene?>(null) }

    var startText by rememberSaveable { mutableStateOf(startNo.toString().padStart(3, '0')) }
    LaunchedEffect(startNo) {
        if (startText.toIntOrNull() != startNo) startText = startNo.toString().padStart(3, '0')
    }

    val bgBrush = if (dark) {
        Brush.verticalGradient(listOf(Color(0xFF10241D), Color(0xFF0B1210), Color(0xFF070D0B)))
    } else {
        Brush.verticalGradient(listOf(MaterialTheme.colorScheme.background, MaterialTheme.colorScheme.background))
    }

    Box(Modifier.fillMaxSize().background(bgBrush), contentAlignment = Alignment.TopCenter) {
        Column(Modifier.widthIn(max = 760.dp).fillMaxSize()) {
            Column(
                modifier = Modifier
                    .weight(1f)
                    .verticalScroll(rememberScrollState())
                    .padding(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 4.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                // 顶栏
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Surface(
                        shape = RoundedCornerShape(14.dp),
                        color = Color.White,
                        modifier = Modifier.size(46.dp),
                    ) {
                        Image(
                            painter = painterResource(R.drawable.ic_launcher_foreground),
                            contentDescription = "菽图同归",
                            modifier = Modifier.fillMaxSize().padding(4.dp),
                            contentScale = ContentScale.Fit,
                        )
                    }
                    Spacer(Modifier.width(10.dp))
                    Column(Modifier.weight(1f)) {
                        Text(
                            "菽图同归",
                            fontSize = 26.sp,
                            fontWeight = FontWeight.Black,
                            letterSpacing = 1.sp,
                            color = MaterialTheme.colorScheme.onBackground,
                        )
                        Text(
                            "SOYBEAN POD COUNTER · 离线识别",
                            fontSize = 9.5.sp,
                            letterSpacing = 1.1.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    CircleIconButton(
                        icon = if (dark) AppIcons.LightMode else AppIcons.DarkMode,
                        desc = if (dark) "切换浅色" else "切换深色",
                        onClick = onToggleTheme,
                    )
                    Spacer(Modifier.width(8.dp))
                    CircleIconButton(
                        icon = Icons.Default.Settings,
                        desc = "设置",
                        onClick = { showSettings = true },
                    )
                }

                // 场景选择
                Text(
                    "SCENE · 识别场景",
                    fontSize = 11.sp,
                    letterSpacing = 1.4.sp,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Scene.entries.forEach { s ->
                        val selected = s == scene
                        val shape = RoundedCornerShape(16.dp)
                        val setting = thresholds[s] ?: ThresholdSetting(s.threshold)
                        Column(
                            modifier = Modifier
                                .weight(1f)
                                .clip(shape)
                                .background(
                                    if (selected) MaterialTheme.colorScheme.primary.copy(alpha = if (dark) 0.10f else 0.12f)
                                    else MaterialTheme.colorScheme.surface
                                )
                                .border(
                                    width = if (selected) 1.5.dp else 1.dp,
                                    color = if (selected) MaterialTheme.colorScheme.primary
                                    else MaterialTheme.colorScheme.outlineVariant,
                                    shape = shape,
                                )
                                .selectable(selected = selected, onClick = { onScene(s) }, role = Role.RadioButton)
                                .padding(horizontal = 12.dp, vertical = 12.dp),
                        ) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(
                                    s.title,
                                    fontSize = 15.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onBackground,
                                    modifier = Modifier.weight(1f),
                                )
                                Box(
                                    Modifier
                                        .clip(RoundedCornerShape(50))
                                        .background(
                                            if (selected) MaterialTheme.colorScheme.primary.copy(alpha = 0.18f)
                                            else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.45f)
                                        )
                                        .clickable {
                                            onScene(s)
                                            thresholdScene = s
                                        }
                                        .padding(horizontal = 9.dp, vertical = 5.dp),
                                ) {
                                    Text(
                                        "${formatThreshold(setting.value)} ▾",
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = if (selected) MaterialTheme.colorScheme.primary
                                        else MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                            Spacer(Modifier.height(4.dp))
                            Text(
                                s.hint,
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 2,
                            )
                            Spacer(Modifier.height(3.dp))
                            Text(
                                when (setting.source) {
                                    "calibrated" -> "已校准" + if (setting.samples > 0) " · ${setting.samples} 张" else ""
                                    "manual" -> "手动设置"
                                    else -> "默认阈值"
                                },
                                fontSize = 9.5.sp,
                                color = if (setting.isDefault) MaterialTheme.colorScheme.onSurfaceVariant
                                else MaterialTheme.colorScheme.primary,
                                maxLines = 1,
                            )
                        }
                    }
                }

                // 编号设置
                BCard(padding = PaddingValues(horizontal = 12.dp, vertical = 12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            Modifier.size(38.dp).clip(RoundedCornerShape(11.dp))
                                .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.13f)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text("#", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                        }
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("编号设置", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                            Text(
                                "前缀 + 起始号 · 按编号顺序编号",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                        NumberField(
                            label = "前缀",
                            value = prefix,
                            numeric = false,
                            width = 64.dp,
                            onValue = { onPrefix(it) },
                        )
                        Text(
                            "·",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 4.dp),
                        )
                        NumberField(
                            label = "起始号",
                            value = startText,
                            numeric = true,
                            width = 66.dp,
                            onValue = { v ->
                                val digits = v.filter { it.isDigit() }.take(4)
                                startText = digits
                                digits.toIntOrNull()?.takeIf { it > 0 }?.let(onStartNo)
                            },
                        )
                    }
                }

                // 选择图片
                val ctaBrush = if (dark) {
                    Brush.horizontalGradient(listOf(Color(0xFF4CC38A), Color(0xFF7BE3B0)))
                } else {
                    Brush.horizontalGradient(listOf(Color(0xFF1F6B45), Color(0xFF2E8B5B)))
                }
                Box(
                    Modifier
                        .fillMaxWidth()
                        .height(54.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(ctaBrush)
                        .clickable(onClick = onPick),
                    contentAlignment = Alignment.Center,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            AppIcons.PhotoLibrary,
                            contentDescription = null,
                            tint = if (dark) Color(0xFF062B1B) else Color.White,
                            modifier = Modifier.size(20.dp),
                        )
                        Spacer(Modifier.width(8.dp))
                        Text(
                            "选择图片 / 批量导入",
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (dark) Color(0xFF062B1B) else Color.White,
                        )
                    }
                }

                // 本次任务预览
                BCard(padding = PaddingValues(horizontal = 14.dp, vertical = 12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("本次任务预览", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                        Spacer(Modifier.width(8.dp))
                        Box(
                            Modifier
                                .clip(RoundedCornerShape(50))
                                .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f))
                                .padding(horizontal = 8.dp, vertical = 3.dp),
                        ) {
                            Text(
                                "${pending.size} 张待计数",
                                fontSize = 10.sp,
                                color = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Medium,
                            )
                        }
                        Spacer(Modifier.weight(1f))
                        TextButton(
                            onClick = onClearPending,
                            enabled = pending.isNotEmpty(),
                            contentPadding = PaddingValues(horizontal = 6.dp),
                        ) {
                            Text(
                                "清空",
                                fontSize = 12.sp,
                                color = if (pending.isEmpty()) MaterialTheme.colorScheme.outline
                                else MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    if (pending.isEmpty()) {
                        Row(Modifier.padding(top = 8.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(
                                Modifier.size(36.dp).clip(RoundedCornerShape(9.dp))
                                    .background(MaterialTheme.colorScheme.surfaceVariant),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(
                                    AppIcons.PhotoLibrary,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(18.dp),
                                )
                            }
                            Spacer(Modifier.width(10.dp))
                            Text(
                                "还没有选择图片\n点击上方按钮从相册或文件批量导入，编号会按顺序排好",
                                fontSize = 11.sp,
                                lineHeight = 16.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    } else {
                        val shown = pending.take(4)
                        shown.forEachIndexed { idx, item ->
                            PendingRow(
                                noText = formatPodNumber(prefix, startNo, idx),
                                item = item,
                            )
                            if (idx != shown.lastIndex || pending.size > shown.size) {
                                HorizontalDivider(
                                    color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f),
                                    modifier = Modifier.padding(vertical = 8.dp),
                                )
                            }
                        }
                        if (pending.size > shown.size) {
                            Text(
                                "还有 ${pending.size - shown.size} 张 · 点击查看全部",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.padding(top = 4.dp).clickable { showAllPending = true },
                            )
                        }
                    }

                    Spacer(Modifier.height(10.dp))
                    val enabled = pending.isNotEmpty()
                    Box(
                        Modifier
                            .fillMaxWidth()
                            .height(44.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .background(
                                if (enabled) MaterialTheme.colorScheme.primary.copy(alpha = 0.10f)
                                else if (dark) Color(0xFF0C1612) else MaterialTheme.colorScheme.surfaceVariant
                            )
                            .border(
                                1.dp,
                                if (enabled) MaterialTheme.colorScheme.primary.copy(alpha = 0.45f)
                                else MaterialTheme.colorScheme.outlineVariant,
                                RoundedCornerShape(12.dp),
                            )
                            .clickable(enabled = enabled, onClick = onStart),
                        contentAlignment = Alignment.Center,
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(
                                Icons.Default.PlayArrow,
                                contentDescription = null,
                                tint = if (enabled) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.size(18.dp),
                            )
                            Spacer(Modifier.width(4.dp))
                            Text(
                                if (enabled) "开始计数 · ${pending.size} 张" else "请先选择图片",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (enabled) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }

                // 历史记录
                BCard(padding = PaddingValues(horizontal = 14.dp, vertical = 12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("历史记录", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                        Spacer(Modifier.weight(1f))
                        TextButton(
                            onClick = { showAllHistory = true },
                            contentPadding = PaddingValues(horizontal = 6.dp),
                            enabled = history.isNotEmpty(),
                        ) {
                            Text("全部记录", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    if (history.isEmpty()) {
                        Text(
                            "还没有记录，完成一次计数后会自动保存在本机。",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(top = 6.dp, bottom = 4.dp),
                        )
                    } else {
                        history.take(3).forEachIndexed { idx, entry ->
                            HistoryRow(entry = entry, onClick = { detail = entry })
                            if (idx != history.take(3).lastIndex) {
                                HorizontalDivider(
                                    color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f),
                                    modifier = Modifier.padding(vertical = 2.dp),
                                )
                            }
                        }
                    }
                }

                Spacer(Modifier.height(4.dp))
            }

            // 最下方：识别说明（点击展开）
            BottomInfoBar(onClick = { showInfo = true })
        }
    }

    if (showInfo) {
        ModalBottomSheet(
            onDismissRequest = { showInfo = false },
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
            containerColor = MaterialTheme.colorScheme.surface,
        ) {
            InfoSheetContent(thresholds)
        }
    }

    thresholdScene?.let { ts ->
        val setting = thresholds[ts] ?: ThresholdSetting(ts.threshold)
        ThresholdSheet(
            scene = ts,
            setting = setting,
            calibState = calibState,
            onDismiss = {
                onClearCalibration()
                thresholdScene = null
            },
            onSetThreshold = { v -> onSetThreshold(ts, v) },
            onResetThreshold = { onResetThreshold(ts) },
            onApplyCalibration = { v, samples, mae, maxErr ->
                onApplyCalibration(ts, v, samples, mae, maxErr)
            },
            onStartCalibration = { items -> onStartCalibration(ts, items) },
            onCancelCalibration = onCancelCalibration,
            onClearCalibration = onClearCalibration,
        )
    }

    if (showAllPending && pending.isNotEmpty()) {
        Dialog(onDismissRequest = { showAllPending = false }) {
            DialogCard(title = "本次任务预览 · ${pending.size} 张", onClose = { showAllPending = false }) {
                LazyColumn(Modifier.heightIn(max = 440.dp)) {
                    itemsIndexed(pending) { idx, item ->
                        PendingRow(
                            noText = formatPodNumber(prefix, startNo, idx),
                            item = item,
                            showDivider = idx != pending.lastIndex,
                        )
                    }
                }
            }
        }
    }

    if (showAllHistory) {
        Dialog(onDismissRequest = { showAllHistory = false }) {
            DialogCard(title = "全部历史记录", onClose = { showAllHistory = false }) {
                if (history.isEmpty()) {
                    Text("暂无记录", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    LazyColumn(Modifier.heightIn(max = 460.dp)) {
                        items(history) { entry ->
                            HistoryRow(entry = entry, onClick = {
                                showAllHistory = false
                                detail = entry
                            })
                        }
                    }
                }
            }
        }
    }

    detail?.let { entry ->
        HistoryDetailDialog(entry = entry, onClose = { detail = null })
    }

    if (showSettings) {
        AlertDialog(
            onDismissRequest = { showSettings = false },
            confirmButton = {
                TextButton(onClick = { showSettings = false }) { Text("知道了") }
            },
            dismissButton = {
                TextButton(onClick = {
                    onClearHistory()
                    showSettings = false
                }) { Text("清除历史记录", color = MaterialTheme.colorScheme.error) }
            },
            title = { Text("设置与关于") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("菽图同归 · 版本 1.4（离线版）", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                    Text(
                        "模型：YOLO11s 双场景（密植 崇州 ${formatThreshold(thresholds[Scene.MIZHI]?.value ?: Scene.MIZHI.threshold)} / 稀植 仁寿 ${formatThreshold(thresholds[Scene.XIXI]?.value ?: Scene.XIXI.threshold)}），1024px ONNX，全部在本机离线推理，不联网、不上传照片。",
                        fontSize = 12.sp,
                        lineHeight = 18.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    OutlinedButton(
                        onClick = {
                            showSettings = false
                            thresholdScene = scene
                        },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
                    ) {
                        Text(
                            "阈值与校准（当前 ${formatThreshold(thresholds[scene]?.value ?: scene.threshold)}）",
                            fontSize = 12.sp,
                        )
                    }
                    Text(
                        "历史记录最多保留 50 次任务，仅保存在本机；卸载应用或清除数据后不可恢复。",
                        fontSize = 12.sp,
                        lineHeight = 18.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        "数据来源：Project-AgML YOLOPOD Soyabean Pod Counting Dataset（CC BY 4.0）。",
                        fontSize = 12.sp,
                        lineHeight = 18.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            },
        )
    }
}

@Composable
private fun NumberField(
    label: String,
    value: String,
    numeric: Boolean,
    width: Dp,
    onValue: (String) -> Unit,
) {
    Column(
        Modifier
            .width(width)
            .clip(RoundedCornerShape(11.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(11.dp))
            .padding(horizontal = 4.dp, vertical = 5.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(label, fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        BasicTextField(
            value = value,
            onValueChange = onValue,
            singleLine = true,
            textStyle = TextStyle(
                color = MaterialTheme.colorScheme.onSurface,
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center,
            ),
            keyboardOptions = if (numeric) KeyboardOptions(keyboardType = KeyboardType.Number) else KeyboardOptions.Default,
            cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
            modifier = Modifier.fillMaxWidth(),
            decorationBox = { inner ->
                Box(contentAlignment = Alignment.Center) {
                    if (value.isEmpty()) {
                        Text("---", fontSize = 12.sp, color = MaterialTheme.colorScheme.outline)
                    }
                    inner()
                }
            },
        )
    }
}

@Composable
private fun PendingRow(
    noText: String,
    item: PendingItem,
    showDivider: Boolean = false,
) {
    Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        PendingThumb(item.uri)
        Spacer(Modifier.width(8.dp))
        Box(
            Modifier
                .clip(RoundedCornerShape(7.dp))
                .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.13f))
                .padding(horizontal = 7.dp, vertical = 3.dp),
        ) {
            Text(
                noText,
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary,
            )
        }
        Spacer(Modifier.width(8.dp))
        Text(
            item.name,
            fontSize = 13.sp,
            color = MaterialTheme.colorScheme.onSurface,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        Spacer(Modifier.width(6.dp))
        Text("待计数", fontSize = 11.sp, color = MaterialTheme.colorScheme.secondary)
    }
}

@Composable
private fun PendingThumb(uri: String) {
    val ctx = LocalContext.current
    val bmp by produceState<Bitmap?>(initialValue = null, uri) {
        value = withContext(Dispatchers.IO) {
            runCatching { ImageLoader.loadBitmap(ctx, Uri.parse(uri), 200) }.getOrNull()
        }
    }
    Box(
        Modifier.size(52.dp, 38.dp).clip(RoundedCornerShape(8.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant),
        contentAlignment = Alignment.Center,
    ) {
        val b = bmp
        if (b != null) {
            Image(
                bitmap = b.asImageBitmap(),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
            )
        } else {
            Icon(
                AppIcons.PhotoLibrary,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f),
                modifier = Modifier.size(16.dp),
            )
        }
    }
}

@Composable
private fun HistoryRow(entry: HistoryEntry, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier.size(36.dp).clip(RoundedCornerShape(10.dp))
                .background(MaterialTheme.colorScheme.secondary.copy(alpha = 0.14f)),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                AppIcons.Schedule,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.secondary,
                modifier = Modifier.size(19.dp),
            )
        }
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text(entry.scene.title, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
            Text(
                "${fmtDateTime(entry.ts)} · ${entry.items.size} 张 · 平均 ${String.format(Locale.US, "%.1f", entry.average)}",
                fontSize = 11.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(Modifier.width(6.dp))
        Column(horizontalAlignment = Alignment.End) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(
                    "${entry.total}",
                    fontSize = 18.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(" 荚", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Text("查看详情", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun DialogCard(
    title: String,
    onClose: () -> Unit,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(title, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.weight(1f))
                TextButton(onClick = onClose) { Text("关闭") }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f))
            content()
        }
    }
}

@Composable
private fun HistoryDetailDialog(entry: HistoryEntry, onClose: () -> Unit) {
    Dialog(onDismissRequest = onClose) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            color = MaterialTheme.colorScheme.surface,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        ) {
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(entry.scene.title, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                        Text(
                            "阈值 ${formatThreshold(if (entry.threshold > 0f) entry.threshold else entry.scene.threshold)} · ${fmtDateTime(entry.ts)}",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    TextButton(onClick = onClose) { Text("关闭") }
                }
                Row(
                    Modifier.fillMaxWidth().padding(vertical = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column {
                        Text("总荚数", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(verticalAlignment = Alignment.Bottom) {
                            Text("${entry.total}", fontSize = 26.sp, fontWeight = FontWeight.Black, color = MaterialTheme.colorScheme.primary)
                            Text(" 荚", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Column {
                        Text("图片", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("${entry.items.size} 张", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                    }
                    Column {
                        Text("平均", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            String.format(Locale.US, "%.1f 荚/张", entry.average),
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f))
                LazyColumn(Modifier.heightIn(max = 420.dp)) {
                    items(entry.items) { item ->
                        Row(
                            Modifier.fillMaxWidth().padding(vertical = 7.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                item.no,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.width(70.dp),
                            )
                            Column(Modifier.weight(1f)) {
                                Text(
                                    item.name,
                                    fontSize = 13.sp,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                Text(
                                    "置信度 ${String.format(Locale.US, "%.3f", item.meanConf)}",
                                    fontSize = 10.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            Spacer(Modifier.width(6.dp))
                            Text(
                                "${item.count} 荚",
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                        }
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.45f))
                    }
                }
            }
        }
    }
}

@Composable
private fun BottomInfoBar(onClick: () -> Unit) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.9f)),
        modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp).padding(bottom = 10.dp, top = 4.dp).clickable(onClick = onClick),
    ) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(30.dp).clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.13f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    AppIcons.Info,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
            }
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text("识别说明", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                Text(
                    "模型、阈值与计数口径 · 点击展开详情",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Icon(
                Icons.Default.KeyboardArrowDown,
                contentDescription = "展开",
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(20.dp),
            )
        }
    }
}

@Composable
private fun InfoSheetContent(thresholds: Map<Scene, ThresholdSetting>) {
    Column(
        Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(start = 20.dp, end = 20.dp, bottom = 28.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text("识别说明", fontSize = 20.sp, fontWeight = FontWeight.Black, color = MaterialTheme.colorScheme.onSurface)
        InfoSection(
            "模型与场景",
            "YOLO11s 双场景模型（1024×1024 ONNX），完全在本机离线推理。\n" +
                "密植 · 崇州：分支少、豆荚分布较均匀，当前阈值 ${formatThreshold(thresholds[Scene.MIZHI]?.value ?: Scene.MIZHI.threshold)}（默认 0.43），默认阈值下本产区测试集 MAE 2.05 荚/张。\n" +
                "稀植 · 仁寿：分支多、荚体互相叠压，当前阈值 ${formatThreshold(thresholds[Scene.XIXI]?.value ?: Scene.XIXI.threshold)}（默认 0.31），默认阈值下本产区测试集 MAE 3.93 荚/张。\n" +
                "阈值按各自验证集平均误差最优选定，不是越高越好也不是越低越好；也可以按自己的照片重新校准。",
        )
        InfoSection(
            "阈值与校准",
            "阈值决定哪些框被计入：阈值调高 → 只保留把握大的框，漏检变多、计数偏少；阈值调低 → 框变多、计数偏多。\n" +
                "入口：点场景卡上的阈值胶囊，或右上角设置里的「阈值与校准」。\n" +
                "手动调整：拖动滑块，范围 0.05–0.90，保存后立即用于下一次计数。\n" +
                "用照片校准：选 3–10 张同一场景、不同荚数的照片并填写每张真实荚数；App 每张图只推理一次，然后扫描阈值，按平均绝对误差（MAE）最小给出建议，并显示逐图对比；可微调后保存。\n" +
                "校准阈值只作用于当前场景；换拍摄条件或新场景建议重新校准，也可一键恢复默认。",
        )
        InfoSection(
            "计数口径",
            "模型在照片上为每个豆荚画一个矩形框并给出置信度：\n" +
                "① 低于当前场景阈值的框丢弃；\n" +
                "② 重叠框按 IoU 0.7 去重；\n" +
                "③ 剩下的框数就是这张图的荚数。\n" +
                "照片会先按 EXIF 摆正方向，再等比缩放到长边 2048 像素读取，最后送进模型。",
        )
        InfoSection(
            "编号与导出",
            "编号 = 前缀 +（起始号 + 导入顺序），至少 3 位数字，例如 CZ-001、CZ-002。\n" +
                "编号会显示在本次任务预览、结果列表和导出的 CSV 里，不会修改照片原文件名。\n" +
                "CSV 每张照片一行：编号、文件名、场景、阈值、荚数、平均置信度；阈值列为该次任务实际使用的值。",
        )
        InfoSection(
            "注意事项",
            "密集叠压、严重遮挡或反光时可能漏检或多检，单张误差约 ±1–3 荚属正常波动；\n" +
                "换到新的拍摄环境或新的品种前，建议先用十几张已知荚数的照片验证效果，或用「阈值与校准」重新校准；\n" +
                "历史记录只保存在本机，最多 50 次任务，卸载或清除应用数据后不可恢复。",
        )
    }
}

@Composable
private fun InfoSection(title: String, body: String) {
    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.width(3.dp).height(14.dp).clip(RoundedCornerShape(2.dp))
                    .background(MaterialTheme.colorScheme.primary),
            )
            Spacer(Modifier.width(8.dp))
            Text(title, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        }
        Text(body, fontSize = 12.sp, lineHeight = 20.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

// ---------------------------------------------------------------- 阈值与校准

private data class CalibDraft(val uri: String, val name: String, val truth: String)

private fun snapThreshold(v: Float): Float =
    (v.coerceIn(0.05f, 0.90f) * 100f).roundToInt() / 100f

private fun format2(v: Float): String = String.format(Locale.US, "%.2f", v)

private fun pointAt(curve: List<CalibSweepPoint>, threshold: Float): CalibSweepPoint =
    curve.minByOrNull { abs(it.threshold - threshold) } ?: curve.first()

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ThresholdSheet(
    scene: Scene,
    setting: ThresholdSetting,
    calibState: CalibUiState,
    onDismiss: () -> Unit,
    onSetThreshold: (Float) -> Unit,
    onResetThreshold: () -> Unit,
    onApplyCalibration: (Float, Int, Float, Int) -> Unit,
    onStartCalibration: (List<CalibItem>) -> Unit,
    onCancelCalibration: () -> Unit,
    onClearCalibration: () -> Unit,
) {
    val context = LocalContext.current
    var page by remember { mutableIntStateOf(0) } // 0 = 阈值设置, 1 = 用照片校准
    var drafts by remember { mutableStateOf(listOf<CalibDraft>()) }
    var slider by remember(scene, setting.value) { mutableStateOf(setting.value) }
    var adopted by remember { mutableStateOf<Float?>(null) }

    val doneResult = (calibState as? CalibUiState.Done)?.result
    LaunchedEffect(doneResult) {
        if (doneResult != null) adopted = doneResult.bestThreshold
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (!uris.isNullOrEmpty()) {
            val existing = drafts.map { it.uri }.toSet()
            val fresh = uris.filter { it.toString() !in existing }
            val room = (10 - drafts.size).coerceAtLeast(0)
            val take = fresh.take(room)
            if (fresh.size > room) {
                Toast.makeText(context, "校准最多 10 张，已保留前 $room 张", Toast.LENGTH_SHORT).show()
            }
            drafts = drafts + take.map { u ->
                CalibDraft(u.toString(), ImageLoader.displayName(context, u), truth = "")
            }
        }
    }

    fun startAnalysis() {
        val items = drafts.mapNotNull { d ->
            val n = d.truth.toIntOrNull() ?: return@mapNotNull null
            CalibItem(d.uri, d.name, n)
        }
        if (items.size < 3) {
            Toast.makeText(context, "至少需要 3 张已填真实荚数的照片", Toast.LENGTH_SHORT).show()
            return
        }
        onStartCalibration(items)
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
                .padding(bottom = 28.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("阈值与校准", fontSize = 20.sp, fontWeight = FontWeight.Black, color = MaterialTheme.colorScheme.onSurface)
                    Text(scene.title, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                TextButton(onClick = onDismiss) { Text("关闭") }
            }
            if (page == 0) {
                ThresholdMainContent(
                    scene = scene,
                    setting = setting,
                    slider = slider,
                    onSlider = { slider = snapThreshold(it) },
                    onSet = { onSetThreshold(snapThreshold(slider)) },
                    onReset = {
                        onResetThreshold()
                        slider = scene.threshold
                    },
                    onCalibrate = {
                        page = 1
                        adopted = null
                        if (calibState !is CalibUiState.Running) onClearCalibration()
                    },
                )
            } else {
                when (calibState) {
                    is CalibUiState.Running -> CalibrationRunningContent(
                        total = calibState.total,
                        done = calibState.done,
                        current = calibState.current,
                        onCancel = onCancelCalibration,
                    )
                    is CalibUiState.Done -> {
                        val result = calibState.result
                        val adopt = adopted ?: result.bestThreshold
                        CalibrationResultContent(
                            result = result,
                            adopted = adopt,
                            onAdopted = { adopted = snapThreshold(it) },
                            onApply = {
                                val p = pointAt(result.curve, adopt)
                                onApplyCalibration(adopt, result.samples, p.mae, p.maxErr)
                                onDismiss()
                            },
                            onRedo = {
                                onClearCalibration()
                                adopted = null
                            },
                            onDiscard = {
                                onClearCalibration()
                                adopted = null
                                page = 0
                            },
                        )
                    }
                    is CalibUiState.Failed -> CalibrationFailedContent(
                        message = calibState.message,
                        onBack = { onClearCalibration() },
                        onRetry = { startAnalysis() },
                    )
                    else -> CalibrationEditContent(
                        scene = scene,
                        drafts = drafts,
                        onDrafts = { drafts = it },
                        onPick = { picker.launch(arrayOf("image/*")) },
                        onStart = { startAnalysis() },
                        onBack = { page = 0 },
                    )
                }
            }
        }
    }
}

@Composable
private fun ThresholdMainContent(
    scene: Scene,
    setting: ThresholdSetting,
    slider: Float,
    onSlider: (Float) -> Unit,
    onSet: () -> Unit,
    onReset: () -> Unit,
    onCalibrate: () -> Unit,
) {
    val changed = abs(slider - setting.value) > 0.004f
    BCard(padding = PaddingValues(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("当前生效阈值", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    formatThreshold(setting.value),
                    fontSize = 34.sp,
                    fontWeight = FontWeight.Black,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                Text(
                    when (setting.source) {
                        "calibrated" -> "已校准"
                        "manual" -> "手动设置"
                        else -> "默认阈值"
                    },
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (setting.isDefault) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.primary,
                )
                if (setting.source == "calibrated" && setting.samples > 0) {
                    Text(
                        "${setting.samples} 张 · MAE ${format2(setting.mae)}",
                        fontSize = 10.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(fmtDateTime(setting.ts), fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }

    BCard(padding = PaddingValues(14.dp)) {
        Text("手动调整", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        Text(
            "阈值越高，只保留把握大的框 → 漏检变多、越数越少；阈值越低，框变多、越数越多。",
            fontSize = 11.sp,
            lineHeight = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("0.05", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Slider(
                value = slider,
                onValueChange = { onSlider(it) },
                valueRange = 0.05f..0.90f,
                steps = 84,
                modifier = Modifier.weight(1f).padding(horizontal = 6.dp),
            )
            Text("0.90", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                "拖动值：${formatThreshold(slider)}",
                fontSize = 13.sp,
                fontWeight = FontWeight.Bold,
                color = if (changed) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.weight(1f))
            if (!setting.isDefault) {
                TextButton(
                    onClick = onReset,
                    contentPadding = PaddingValues(horizontal = 6.dp),
                ) { Text("恢复默认 ${formatThreshold(scene.threshold)}", fontSize = 12.sp) }
            }
        }
        Button(
            onClick = onSet,
            enabled = changed,
            modifier = Modifier.fillMaxWidth().height(46.dp),
            shape = RoundedCornerShape(12.dp),
        ) {
            Text(if (changed) "保存阈值 ${formatThreshold(slider)}" else "当前阈值已保存")
        }
    }

    BCard(padding = PaddingValues(14.dp)) {
        Text("用照片校准", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        Text(
            "选 3–10 张同一场景、不同荚数的照片，填入每张真实荚数；App 每张图只推理一次，然后扫描阈值，按平均绝对误差（MAE）最小给出建议，可微调后保存。",
            fontSize = 11.sp,
            lineHeight = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(4.dp))
        Button(
            onClick = onCalibrate,
            modifier = Modifier.fillMaxWidth().height(46.dp),
            shape = RoundedCornerShape(12.dp),
        ) {
            Text("用照片校准")
        }
    }
}

@Composable
private fun CalibrationEditContent(
    scene: Scene,
    drafts: List<CalibDraft>,
    onDrafts: (List<CalibDraft>) -> Unit,
    onPick: () -> Unit,
    onStart: () -> Unit,
    onBack: () -> Unit,
) {
    Text("选择校准照片", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
    Text(
        "建议 3–10 张同一场景（${scene.title}）、不同荚数的照片，尽量覆盖稀疏到密集；每张都要填写真实荚数。少于 5 张时结果可能不稳定。",
        fontSize = 11.sp,
        lineHeight = 16.sp,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    OutlinedButton(
        onClick = onPick,
        modifier = Modifier.fillMaxWidth().height(44.dp),
        shape = RoundedCornerShape(12.dp),
    ) {
        Icon(AppIcons.PhotoLibrary, contentDescription = null, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(6.dp))
        Text("选择照片（可多选）")
    }
    if (drafts.isEmpty()) {
        Text("还没有选择照片", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
    } else {
        Text("已选 ${drafts.size} / 10 张", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        drafts.forEachIndexed { idx, d ->
            Surface(
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f)),
            ) {
                Row(
                    Modifier.fillMaxWidth().padding(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    PendingThumb(d.uri)
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.weight(1f)) {
                        Text(
                            d.name,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text("第 ${idx + 1} 张", fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    NumberField(
                        label = "真实荚数",
                        value = d.truth,
                        numeric = true,
                        width = 76.dp,
                        onValue = { v ->
                            val digits = v.filter { it.isDigit() }.take(4)
                            onDrafts(drafts.map { if (it.uri == d.uri) it.copy(truth = digits) else it })
                        },
                    )
                    Spacer(Modifier.width(2.dp))
                    Text(
                        "移除",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier
                            .clickable { onDrafts(drafts.filterNot { it.uri == d.uri }) }
                            .padding(4.dp),
                    )
                }
            }
        }
    }
    val filled = drafts.count { it.truth.toIntOrNull() != null }
    when {
        drafts.size < 3 -> Text(
            "还需要 ${3 - drafts.size} 张才能开始",
            fontSize = 11.sp,
            color = MaterialTheme.colorScheme.secondary,
        )
        filled < drafts.size -> Text(
            "还有 ${drafts.size - filled} 张没填真实荚数",
            fontSize = 11.sp,
            color = MaterialTheme.colorScheme.secondary,
        )
        drafts.size < 5 -> Text(
            "少于 5 张，建议阈值可能不稳定，仅供参考",
            fontSize = 10.5.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        OutlinedButton(
            onClick = onBack,
            modifier = Modifier.weight(1f).height(46.dp),
            shape = RoundedCornerShape(12.dp),
        ) { Text("返回") }
        Button(
            onClick = onStart,
            enabled = drafts.size >= 3 && filled == drafts.size,
            modifier = Modifier.weight(1f).height(46.dp),
            shape = RoundedCornerShape(12.dp),
        ) { Text("开始分析") }
    }
}

@Composable
private fun CalibrationRunningContent(total: Int, done: Int, current: String, onCancel: () -> Unit) {
    Column(
        Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("正在分析校准照片", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        LinearProgressIndicator(
            progress = { if (total <= 0) 0f else done.toFloat() / total },
            modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
        )
        Text(
            "${(done + 1).coerceAtMost(maxOf(total, 1))} / $total",
            fontSize = 14.sp,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.primary,
        )
        Text(
            current.ifBlank { "准备模型…" },
            fontSize = 11.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        Text(
            "每张图只推理一次，之后只按阈值过滤候选框，不会重复跑模型。",
            fontSize = 11.sp,
            lineHeight = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        OutlinedButton(onClick = onCancel, shape = RoundedCornerShape(12.dp)) { Text("取消分析") }
    }
}

@Composable
private fun CalibrationFailedContent(message: String, onBack: () -> Unit, onRetry: () -> Unit) {
    Text("分析失败", fontSize = 17.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.error)
    Text(message, fontSize = 12.sp, lineHeight = 18.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        OutlinedButton(onClick = onBack, modifier = Modifier.weight(1f)) { Text("返回修改") }
        Button(onClick = onRetry, modifier = Modifier.weight(1f)) { Text("重试") }
    }
}

@Composable
private fun CalibrationResultContent(
    result: CalibrationResult,
    adopted: Float,
    onAdopted: (Float) -> Unit,
    onApply: () -> Unit,
    onRedo: () -> Unit,
    onDiscard: () -> Unit,
) {
    val point = pointAt(result.curve, adopted)
    val suggested = abs(adopted - result.bestThreshold) < 0.004f
    val bestImproves = result.bestMae < result.defaultMae - 0.005f

    BCard(padding = PaddingValues(14.dp)) {
        Text("建议阈值", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Row(verticalAlignment = Alignment.Bottom) {
            Text(
                formatThreshold(result.bestThreshold),
                fontSize = 34.sp,
                fontWeight = FontWeight.Black,
                color = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.width(8.dp))
            Text(
                "默认 ${formatThreshold(result.defaultThreshold)}",
                fontSize = 11.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(bottom = 7.dp),
            )
        }
        Text(
            if (bestImproves) {
                "这 ${result.samples} 张图上：建议阈值平均误差 ${format2(result.bestMae)} 个/张，默认阈值 ${formatThreshold(result.defaultThreshold)} 为 ${format2(result.defaultMae)} 个/张，平均少偏 ${format2(result.defaultMae - result.bestMae)}。"
            } else {
                "这 ${result.samples} 张图上：默认阈值 ${formatThreshold(result.defaultThreshold)} 已是最小平均误差（${format2(result.defaultMae)} 个/张），可以保持默认。"
            },
            fontSize = 11.sp,
            lineHeight = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(2.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            CalibStat("平均误差", format2(point.mae), "个/张", Modifier.weight(1f))
            CalibStat("最大误差", point.maxErr.toString(), "个", Modifier.weight(1f))
            CalibStat("偏差", String.format(Locale.US, "%+.2f", point.bias), "个", Modifier.weight(1f))
            CalibStat("样本", result.samples.toString(), "张", Modifier.weight(1f))
        }
        Text(
            "平均误差 = 每张图 |预测 − 真实| 的平均；偏差 = 预测 − 真实的平均（正数表示偏多）。",
            fontSize = 10.sp,
            lineHeight = 14.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }

    BCard(padding = PaddingValues(14.dp)) {
        Text("阈值–平均误差曲线", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        MaesChart(result.curve, best = result.bestThreshold, default = result.defaultThreshold, current = adopted)
        Text(
            "横轴：阈值 0.05–0.90；纵轴：平均绝对误差。橙线为默认阈值，绿点为建议阈值，灰线为当前滑块阈值。",
            fontSize = 10.sp,
            lineHeight = 14.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }

    BCard(padding = PaddingValues(14.dp)) {
        Text(
            "建议阈值 ${formatThreshold(result.bestThreshold)} 下的逐图对比",
            fontSize = 14.sp,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onSurface,
        )
        result.perImage.forEachIndexed { idx, row ->
            Row(
                Modifier.fillMaxWidth().padding(vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    row.name,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    "真值 ${row.truth} · 预测 ${row.pred}",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    String.format(Locale.US, "%+d", row.err),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (row.err == 0) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary,
                )
            }
            if (idx != result.perImage.lastIndex) {
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
            }
        }
    }

    BCard(padding = PaddingValues(14.dp)) {
        Text("手动微调并保存", fontSize = 14.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
        Text(
            "可拖动微调后保存；上方平均误差、最大误差和偏差会随所选阈值变化。",
            fontSize = 11.sp,
            lineHeight = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Slider(
            value = adopted,
            onValueChange = { onAdopted(it) },
            valueRange = 0.05f..0.90f,
            steps = 84,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                "采用阈值 ${formatThreshold(adopted)}",
                fontSize = 15.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.weight(1f))
            Text(
                if (suggested) "建议值" else "已微调（建议 ${formatThreshold(result.bestThreshold)}）",
                fontSize = 11.sp,
                color = if (suggested) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary,
            )
        }
        Button(
            onClick = onApply,
            modifier = Modifier.fillMaxWidth().height(48.dp),
            shape = RoundedCornerShape(12.dp),
        ) { Text("采用并保存阈值 ${formatThreshold(adopted)}") }
    }

    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        OutlinedButton(
            onClick = onRedo,
            modifier = Modifier.weight(1f).height(44.dp),
            shape = RoundedCornerShape(12.dp),
        ) { Text("重新选图") }
        TextButton(
            onClick = onDiscard,
            modifier = Modifier.weight(1f).height(44.dp),
        ) { Text("放弃本次校准") }
    }
}

@Composable
private fun MaesChart(
    curve: List<CalibSweepPoint>,
    best: Float,
    default: Float,
    current: Float,
) {
    val primary = MaterialTheme.colorScheme.primary
    val amber = MaterialTheme.colorScheme.secondary
    val grid = MaterialTheme.colorScheme.outlineVariant
    val muted = MaterialTheme.colorScheme.onSurfaceVariant
    val maxMae = (curve.maxOfOrNull { it.mae } ?: 1f).coerceAtLeast(1f) * 1.1f
    Column {
        Canvas(
            Modifier
                .fillMaxWidth()
                .height(140.dp)
                .padding(4.dp),
        ) {
            val minT = 0.05f
            val maxT = 0.90f
            fun px(t: Float) = (t - minT) / (maxT - minT) * size.width
            fun py(m: Float) = size.height * (1f - (m / maxMae).coerceIn(0f, 1f))
            for (frac in listOf(0f, 0.5f, 1f)) {
                val y = size.height * (1f - frac)
                drawLine(grid, Offset(0f, y), Offset(size.width, y), strokeWidth = 1f)
            }
            val path = Path()
            curve.forEachIndexed { i, p ->
                val x = px(p.threshold)
                val y = py(p.mae)
                if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)
            }
            drawPath(path, primary, style = Stroke(width = 2.dp.toPx()))
            drawLine(amber, Offset(px(default), 0f), Offset(px(default), size.height), strokeWidth = 1.5.dp.toPx())
            drawLine(muted.copy(alpha = 0.6f), Offset(px(current), 0f), Offset(px(current), size.height), strokeWidth = 1.dp.toPx())
            val bp = curve.minByOrNull { abs(it.threshold - best) }
            if (bp != null) {
                drawCircle(primary, radius = 4.dp.toPx(), center = Offset(px(bp.threshold), py(bp.mae)))
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("0.05", fontSize = 9.5.sp, color = muted)
            Text("阈值 0.90", fontSize = 9.5.sp, color = muted)
        }
        Text(
            "纵轴最高约 ${String.format(Locale.US, "%.1f", maxMae)} 个/张误差",
            fontSize = 9.5.sp,
            color = muted,
        )
    }
}

@Composable
private fun CalibStat(label: String, value: String, unit: String, modifier: Modifier = Modifier) {
    Column(
        modifier
            .clip(RoundedCornerShape(12.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .padding(horizontal = 6.dp, vertical = 8.dp),
    ) {
        Text(label, fontSize = 9.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
        Row(verticalAlignment = Alignment.Bottom) {
            Text(value, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
            Spacer(Modifier.width(2.dp))
            Text(unit, fontSize = 8.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
        }
    }
}

// ---------------------------------------------------------------- 处理中

@Composable
private fun ProcessingScreen(total: Int, done: Int, current: String, onCancel: () -> Unit) {
    Box(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background),
        contentAlignment = Alignment.Center,
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().widthIn(max = 560.dp).padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("正在计数", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(4.dp))
            LinearProgressIndicator(
                progress = { if (total == 0) 0f else done.toFloat() / total },
                modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
            )
            Text("$done / $total", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
            Text(
                if (current.isBlank()) "准备模型…" else current,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Spacer(Modifier.height(12.dp))
            OutlinedButton(onClick = onCancel, shape = RoundedCornerShape(12.dp)) { Text("取消") }
            Text(
                "首次使用某个场景会把模型从安装包复制到本地，会多等几秒。",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
    }
}

// ---------------------------------------------------------------- 结果

@Composable
private fun ResultScreen(
    scene: Scene,
    threshold: Float,
    results: List<ImageResult>,
    onBack: () -> Unit,
    onPickAgain: () -> Unit,
    onExport: () -> Unit,
) {
    var index by remember { mutableIntStateOf(0) }
    val context = LocalContext.current
    val bg = MaterialTheme.colorScheme.background
    val activeThreshold = if (threshold > 0f) threshold else scene.threshold

    if (results.isEmpty()) {
        Box(Modifier.fillMaxSize().background(bg), contentAlignment = Alignment.Center) {
            Button(onClick = onBack) { Text("返回") }
        }
        return
    }

    val selected = results[index.coerceIn(0, results.lastIndex)]
    val bmp by produceState<Bitmap?>(initialValue = null, selected.uri) {
        value = withContext(Dispatchers.IO) {
            runCatching { ImageLoader.loadBitmap(context, Uri.parse(selected.uri), 1600) }.getOrNull()
        }
    }

    Box(Modifier.fillMaxSize().background(bg), contentAlignment = Alignment.TopCenter) {
        Column(
            modifier = Modifier
                .widthIn(max = 900.dp)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onBack) {
                    Icon(Icons.Default.ArrowBack, contentDescription = "返回", tint = MaterialTheme.colorScheme.onBackground)
                }
                Column(Modifier.weight(1f)) {
                    Text("计数结果", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text(
                        "${scene.title} · 阈值 ${formatThreshold(activeThreshold)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                TextButton(onClick = onExport) {
                    Icon(Icons.Default.Share, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("导出 CSV")
                }
            }

            if (results.size > 1) {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    itemsIndexed(results) { i, r ->
                        val sel = i == index
                        Box(
                            Modifier
                                .clip(RoundedCornerShape(50))
                                .background(
                                    if (sel) MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)
                                    else MaterialTheme.colorScheme.surface
                                )
                                .border(
                                    1.dp,
                                    if (sel) MaterialTheme.colorScheme.primary.copy(alpha = 0.55f)
                                    else MaterialTheme.colorScheme.outlineVariant,
                                    RoundedCornerShape(50),
                                )
                                .clickable { index = i }
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                        ) {
                            Text(
                                "${r.no.ifBlank { (i + 1).toString() }} · ${r.name}",
                                style = MaterialTheme.typography.labelMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.widthIn(max = 190.dp),
                                color = if (sel) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                            )
                        }
                    }
                }
            }

            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            ) {
                Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        "${selected.count}",
                        style = MaterialTheme.typography.displaySmall,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.weight(1f)) {
                        Text("个荚", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface)
                        if (selected.no.isNotBlank()) {
                            Text(
                                "编号 ${selected.no}",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary,
                            )
                        }
                        Text(
                            selected.name,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("平均置信度", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            String.format(Locale.US, "%.3f", selected.meanConf),
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
            }

            val shape = RoundedCornerShape(16.dp)
            Box(Modifier.fillMaxWidth().clip(shape).background(MaterialTheme.colorScheme.surfaceVariant)) {
                val b = bmp
                if (b == null) {
                    Box(
                        Modifier.fillMaxWidth().aspectRatio(4f / 3f),
                        contentAlignment = Alignment.Center,
                    ) { CircularProgressIndicator() }
                } else {
                    Box(Modifier.fillMaxWidth().aspectRatio(b.width.toFloat() / b.height.toFloat())) {
                        Image(
                            bitmap = b.asImageBitmap(),
                            contentDescription = "豆枝照片与检测框",
                            modifier = Modifier.fillMaxSize(),
                            contentScale = ContentScale.Fit,
                        )
                        Canvas(Modifier.fillMaxSize()) {
                            val s = minOf(size.width / b.width, size.height / b.height)
                            val dw = b.width * s
                            val dh = b.height * s
                            val ox = (size.width - dw) / 2f
                            val oy = (size.height - dh) / 2f
                            val stroke = (2.dp.toPx()).coerceAtLeast(2f)
                            selected.boxes.forEach { bx ->
                                drawRect(
                                    color = Color(0xFFF0B429),
                                    topLeft = Offset(ox + bx.x1 * dw, oy + bx.y1 * dh),
                                    size = Size((bx.x2 - bx.x1) * dw, (bx.y2 - bx.y1) * dh),
                                    style = Stroke(width = stroke),
                                )
                            }
                        }
                    }
                }
            }

            if (results.size > 1) {
                Text("全部结果", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surface,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                ) {
                    Column {
                        results.forEachIndexed { i, r ->
                            Row(
                                Modifier.fillMaxWidth().clickable { index = i }.padding(horizontal = 14.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    r.no.ifBlank { (i + 1).toString() },
                                    style = MaterialTheme.typography.labelMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = if (i == index) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.width(72.dp),
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                Text(
                                    r.name,
                                    style = MaterialTheme.typography.bodyMedium,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f),
                                    color = MaterialTheme.colorScheme.onSurface,
                                )
                                Text(
                                    "${r.count} 荚",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = if (i == index) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                                )
                            }
                            if (i != results.lastIndex) {
                                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f))
                            }
                        }
                    }
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedButton(
                    onClick = onPickAgain,
                    modifier = Modifier.weight(1f).height(52.dp),
                    shape = RoundedCornerShape(14.dp),
                ) { Text("重新选图") }
                Button(
                    onClick = onExport,
                    modifier = Modifier.weight(1f).height(52.dp),
                    shape = RoundedCornerShape(14.dp),
                ) { Text("导出 CSV") }
            }
            Text(
                "导出的 CSV 每张图一行：编号、文件名、场景、阈值、荚数、平均置信度。\n编号只写入列表与 CSV，不修改照片原文件名。",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(8.dp))
        }
    }
}

private fun fmtDateTime(ts: Long): String =
    if (ts <= 0L) "未知时间" else SimpleDateFormat("MM-dd HH:mm", Locale.CHINA).format(Date(ts))
