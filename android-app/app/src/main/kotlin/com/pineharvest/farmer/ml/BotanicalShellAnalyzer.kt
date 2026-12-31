package com.pineharvest.farmer.ml

import android.graphics.Bitmap
import android.graphics.Color
import com.pineharvest.farmer.model.BotanicalShellMetrics
import kotlin.math.max
import kotlin.math.min

enum class ShellColorZone {
  GREEN,
  TURNING,
  GOLDEN,
  AMBER,
  BROWN,
  BACKGROUND,
}

/**
 * Pure Kotlin pineapple fruit-body vs crown botanical analyzer.
 * Analyzes shell maturity inside the fruit barrel (y: 28%..94%) while
 * evaluating leafy crown freshness separately (y: 2%..26%).
 */
object BotanicalShellAnalyzer {

  fun rgbToHsvOpenCv(r: Int, g: Int, b: Int): Triple<Float, Float, Float> {
    val rf = r / 255f
    val gf = g / 255f
    val bf = b / 255f
    val cMax = max(rf, max(gf, bf))
    val cMin = min(rf, min(gf, bf))
    val delta = cMax - cMin

    val hDeg = when {
      delta < 1e-5f -> 0f
      cMax == rf -> 60f * (((gf - bf) / delta) % 6f)
      cMax == gf -> 60f * (((bf - rf) / delta) + 2f)
      else -> 60f * (((rf - gf) / delta) + 4f)
    }.let { if (it < 0f) it + 360f else it }

    val hCv = hDeg / 2f // 0..180 OpenCV scale
    val sCv = if (cMax <= 1e-5f) 0f else (delta / cMax) * 255f
    val vCv = cMax * 255f
    return Triple(hCv, sCv, vCv)
  }

  fun classifyColorZone(hCv: Float, sCv: Float, vCv: Float): ShellColorZone {
    // Suppress pure studio white/bright sky and deep black shadow backgrounds
    if (vCv < 22f || (sCv < 22f && vCv > 170f)) {
      return ShellColorZone.BACKGROUND
    }
    return when {
      hCv in 33f..92f && sCv >= 30f && vCv >= 32f -> ShellColorZone.GREEN
      hCv in 24f..32.99f && sCv >= 40f && vCv >= 55f -> ShellColorZone.TURNING
      hCv in 15f..23.99f && sCv >= 50f && vCv >= 65f -> ShellColorZone.GOLDEN
      (hCv < 18f || hCv >= 165f) && sCv >= 22f && vCv in 18f..94.99f -> ShellColorZone.BROWN
      hCv in 8f..14.99f && sCv >= 55f && vCv >= 95f -> ShellColorZone.AMBER
      else -> ShellColorZone.BACKGROUND
    }
  }

  fun analyzeBitmap(bitmap: Bitmap): BotanicalShellMetrics {
    val scaled = if (bitmap.width == 112 && bitmap.height == 112) {
      bitmap
    } else {
      Bitmap.createScaledBitmap(bitmap, 112, 112, true)
    }

    val w = scaled.width
    val h = scaled.height
    val pixels = IntArray(w * h)
    scaled.getPixels(pixels, 0, w, 0, 0, w, h)

    val bodyY0 = (h * 0.28f).toInt()
    val bodyY1 = (h * 0.94f).toInt()
    val bodyX0 = (w * 0.16f).toInt()
    val bodyX1 = (w * 0.84f).toInt()
    val third1 = bodyY0 + (bodyY1 - bodyY0) / 3
    val third2 = bodyY0 + ((bodyY1 - bodyY0) * 2) / 3

    var bodyCount = 0
    var green = 0
    var turning = 0
    var golden = 0
    var amber = 0
    var brown = 0

    var topCount = 0
    var topGold = 0f
    var baseCount = 0
    var baseGold = 0f

    for (y in bodyY0 until bodyY1) {
      for (x in bodyX0 until bodyX1) {
        val px = pixels[y * w + x]
        val (hCv, sCv, vCv) = rgbToHsvOpenCv(Color.red(px), Color.green(px), Color.blue(px))
        val zone = classifyColorZone(hCv, sCv, vCv)
        if (zone == ShellColorZone.BACKGROUND) continue
        bodyCount++
        when (zone) {
          ShellColorZone.GREEN -> green++
          ShellColorZone.TURNING -> turning++
          ShellColorZone.GOLDEN -> golden++
          ShellColorZone.AMBER -> amber++
          ShellColorZone.BROWN -> brown++
          ShellColorZone.BACKGROUND -> Unit
        }
        val gWeight = when (zone) {
          ShellColorZone.GOLDEN -> 1f
          ShellColorZone.TURNING -> 0.5f
          ShellColorZone.AMBER -> 0.7f
          else -> 0f
        }
        if (y < third1) {
          topCount++
          topGold += gWeight
        } else if (y >= third2) {
          baseCount++
          baseGold += gWeight
        }
      }
    }

    val denom = max(1, bodyCount).toFloat()
    val yellowPct = (((golden + 0.65f * turning) / denom) * 100f).coerceIn(0f, 100f)
    val greenPct = ((green / denom) * 100f).coerceIn(0f, 100f)
    val amberBrownPct = (((amber + brown) / denom) * 100f).coerceIn(0f, 100f)
    val baseGoldPct = ((baseGold / max(1, baseCount)) * 100f).coerceIn(0f, 100f)
    val topGoldPct = ((topGold / max(1, topCount)) * 100f).coerceIn(0f, 100f)

    // Crown freshness (y: 2%..26%)
    var crownGreen = 0
    var crownDry = 0
    val cy0 = (h * 0.02f).toInt()
    val cy1 = (h * 0.26f).toInt()
    val cx0 = (w * 0.20f).toInt()
    val cx1 = (w * 0.80f).toInt()
    for (y in cy0 until cy1) {
      for (x in cx0 until cx1) {
        val px = pixels[y * w + x]
        val (hCv, sCv, vCv) = rgbToHsvOpenCv(Color.red(px), Color.green(px), Color.blue(px))
        when (classifyColorZone(hCv, sCv, vCv)) {
          ShellColorZone.GREEN -> crownGreen++
          ShellColorZone.BROWN, ShellColorZone.AMBER -> crownDry++
          else -> Unit
        }
      }
    }
    val crownDenom = max(10f, (crownGreen + crownDry).toFloat())
    val crownFreshPct = ((crownGreen / crownDenom) * 100f).coerceIn(0f, 100f)

    return BotanicalShellMetrics(
      yellowPct = yellowPct,
      greenPct = greenPct,
      amberBrownPct = amberBrownPct,
      baseGoldPct = baseGoldPct,
      topGoldPct = topGoldPct,
      crownFreshPct = crownFreshPct,
    )
  }
}
