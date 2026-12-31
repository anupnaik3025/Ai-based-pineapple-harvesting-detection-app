package com.pineharvest.farmer.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable

private val PineHarvestColorScheme = darkColorScheme(
  primary = EmeraldPrimary,
  onPrimary = ForestDark,
  secondary = HarvestGold,
  onSecondary = ForestDark,
  tertiary = SproutTeal,
  background = ForestDark,
  onBackground = TextPrimary,
  surface = ForestSurface,
  onSurface = TextPrimary,
  surfaceVariant = ForestCard,
  onSurfaceVariant = TextMuted,
  outline = ForestBorder,
  error = ErrorRed,
)

@Composable
fun PineHarvestTheme(content: @Composable () -> Unit) {
  MaterialTheme(
    colorScheme = PineHarvestColorScheme,
    typography = Typography,
    content = content,
  )
}
