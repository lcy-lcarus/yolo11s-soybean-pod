package com.soybean.podcount

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// 方案 B「幽林墨绿」配色：深墨绿底 + 玻璃卡片 + 荧光绿强调
private val DarkColors = darkColorScheme(
    primary = Color(0xFF5FD39A),
    onPrimary = Color(0xFF052E1A),
    primaryContainer = Color(0xFF123A29),
    onPrimaryContainer = Color(0xFFD7F7E6),
    secondary = Color(0xFFF0B429),
    onSecondary = Color(0xFF2B1D00),
    background = Color(0xFF0B1210),
    onBackground = Color(0xFFE8F0ED),
    surface = Color(0xFF111C18),
    onSurface = Color(0xFFE8F0ED),
    surfaceVariant = Color(0xFF0E1815),
    onSurfaceVariant = Color(0xFF9FB3AA),
    outline = Color(0xFF5E7469),
    outlineVariant = Color(0xFF26362F),
    error = Color(0xFFF87171),
)

private val LightColors = lightColorScheme(
    primary = Color(0xFF2F8F5F),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDDF1E4),
    onPrimaryContainer = Color(0xFF0B2E1C),
    secondary = Color(0xFFB45309),
    onSecondary = Color.White,
    background = Color(0xFFF2F7F3),
    onBackground = Color(0xFF10241A),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF10241A),
    surfaceVariant = Color(0xFFEAF2EC),
    onSurfaceVariant = Color(0xFF62756A),
    outline = Color(0xFF9FB3A7),
    outlineVariant = Color(0xFFDCE8DF),
    error = Color(0xFFDC2626),
)

@Composable
fun PodCountTheme(darkTheme: Boolean, content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        content = content,
    )
}
