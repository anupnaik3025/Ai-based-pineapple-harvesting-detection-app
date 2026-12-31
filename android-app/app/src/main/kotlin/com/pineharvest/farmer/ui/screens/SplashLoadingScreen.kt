package com.pineharvest.farmer.ui.screens

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pineharvest.farmer.R
import com.pineharvest.farmer.ui.theme.EmeraldBright
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.PineHarvestTheme

@Composable
fun SplashLoadingScreen(statusText: String = "Loading offline crop AI...") {
  val transition = rememberInfiniteTransition(label = "splashPulse")
  val pulseScale by transition.animateFloat(
    initialValue = 0.96f,
    targetValue = 1.04f,
    animationSpec = infiniteRepeatable(
      animation = tween(durationMillis = 1200, easing = FastOutSlowInEasing),
      repeatMode = RepeatMode.Reverse,
    ),
    label = "logoScale",
  )

  Box(
    modifier = Modifier
      .fillMaxSize()
      .background(
        Brush.verticalGradient(
          colors = listOf(Color(0xFF0A5C46), Color(0xFF064E3B), Color(0xFF041B15)),
        ),
      ),
    contentAlignment = Alignment.Center,
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .padding(horizontal = 36.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
      verticalArrangement = Arrangement.Center,
    ) {
      Image(
        painter = painterResource(id = R.drawable.app_logo),
        contentDescription = "PineHarvest Logo",
        modifier = Modifier
          .size(132.dp)
          .scale(pulseScale)
          .clip(RoundedCornerShape(30.dp)),
      )
      Spacer(modifier = Modifier.height(22.dp))
      Text(
        text = "PineHarvest",
        color = Color.White,
        fontSize = 32.sp,
        fontWeight = FontWeight.ExtraBold,
      )
      Spacer(modifier = Modifier.height(6.dp))
      Text(
        text = "Smart Harvest Companion for Pineapple Farmers",
        color = Color(0xFFA7F3D0),
        style = MaterialTheme.typography.bodyMedium,
        textAlign = TextAlign.Center,
      )
      Spacer(modifier = Modifier.height(32.dp))
      LinearProgressIndicator(
        modifier = Modifier
          .fillMaxWidth(0.72f)
          .height(6.dp)
          .clip(RoundedCornerShape(999.dp)),
        color = HarvestGold,
        trackColor = Color.White.copy(alpha = 0.16f),
      )
      Spacer(modifier = Modifier.height(12.dp))
      Text(
        text = statusText,
        color = EmeraldBright,
        style = MaterialTheme.typography.labelMedium,
      )
    }
  }
}

@Preview(showBackground = true)
@Composable
fun SplashLoadingPreview() {
  PineHarvestTheme {
    SplashLoadingScreen()
  }
}
