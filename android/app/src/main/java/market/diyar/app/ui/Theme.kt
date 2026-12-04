package market.diyar.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

val Brand = Color(0xFF2A78D6)
val Good = Color(0xFF1E8E4E)
val Warn = Color(0xFFD9822B)
val Bad = Color(0xFFC93C3C)
val Gold = Color(0xFFF2B33D)

private val Light = lightColorScheme(
    primary = Brand, onPrimary = Color.White, primaryContainer = Color(0xFFDCE9FA), onPrimaryContainer = Color(0xFF0C3B73),
    secondary = Color(0xFF52514E), secondaryContainer = Color(0xFFEDECE7), onSecondaryContainer = Color(0xFF1C1C1A),
    tertiary = Gold, background = Color(0xFFF7F6F2), onBackground = Color(0xFF0B0B0B), surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF0B0B0B), surfaceVariant = Color(0xFFF1F0EB), onSurfaceVariant = Color(0xFF52514E),
    outline = Color(0xFFD9D7CF), outlineVariant = Color(0xFFE6E4DD), error = Bad,
    surfaceContainer = Color(0xFFF4F3EF), surfaceContainerHigh = Color(0xFFEFEDE8), surfaceContainerLow = Color(0xFFFAF9F6),
)

private val Dark = darkColorScheme(
    primary = Color(0xFF5BA0F0), onPrimary = Color(0xFF00284F), primaryContainer = Color(0xFF16406F), onPrimaryContainer = Color(0xFFD6E6FB),
    secondary = Color(0xFFC3C2B7), secondaryContainer = Color(0xFF2C2C29), onSecondaryContainer = Color(0xFFEDECE7),
    tertiary = Gold, background = Color(0xFF111110), onBackground = Color(0xFFF0EFEC), surface = Color(0xFF1A1A18),
    onSurface = Color(0xFFF0EFEC), surfaceVariant = Color(0xFF262624), onSurfaceVariant = Color(0xFFC3C2B7),
    outline = Color(0xFF3D3D39), outlineVariant = Color(0xFF30302D), error = Color(0xFFF07070),
    surfaceContainer = Color(0xFF1F1F1D), surfaceContainerHigh = Color(0xFF262624), surfaceContainerLow = Color(0xFF171716),
)

private val Type = Typography(
    headlineSmall = TextStyle(fontSize = 24.sp, fontWeight = FontWeight.Bold, lineHeight = 30.sp),
    titleLarge = TextStyle(fontSize = 21.sp, fontWeight = FontWeight.Bold, lineHeight = 27.sp),
    titleMedium = TextStyle(fontSize = 17.sp, fontWeight = FontWeight.SemiBold, lineHeight = 23.sp),
    titleSmall = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.SemiBold, lineHeight = 20.sp),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontSize = 15.sp, lineHeight = 21.sp),
    bodySmall = TextStyle(fontSize = 13.sp, lineHeight = 18.sp),
    labelLarge = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.SemiBold),
    labelMedium = TextStyle(fontSize = 13.sp, fontWeight = FontWeight.Medium),
)

@Composable
fun DiyarTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) Dark else Light,
        typography = Type,
        shapes = Shapes(small = RoundedCornerShape(10.dp), medium = RoundedCornerShape(14.dp), large = RoundedCornerShape(20.dp)),
        content = content,
    )
}
