package com.pineharvest.farmer.ml

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import com.pineharvest.farmer.model.BotanicalShellMetrics
import com.pineharvest.farmer.model.HarvestAssessment
import com.pineharvest.farmer.model.HarvestStage
import java.nio.FloatBuffer
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.pow

/**
 * Offline on-device Vision AI engine powered by ONNX Runtime (pineapple_mobile.onnx)
 * combined with botanical pineapple shell-maturity grading.
 */
class PineappleOnDeviceEngine(context: Context) {

  private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
  private val session: OrtSession

  init {
    val modelBytes = context.assets.open("pineapple_mobile.onnx").use { it.readBytes() }
    val opts = OrtSession.SessionOptions().apply {
      setIntraOpNumThreads(2)
    }
    session = env.createSession(modelBytes, opts)
  }

  private fun bitmapToRgbFloatBuffer(bitmap: Bitmap): FloatBuffer {
    val resized = if (bitmap.width == INPUT_SIZE && bitmap.height == INPUT_SIZE) {
      bitmap
    } else {
      Bitmap.createScaledBitmap(bitmap, INPUT_SIZE, INPUT_SIZE, true)
    }
    val pixels = IntArray(INPUT_SIZE * INPUT_SIZE)
    resized.getPixels(pixels, 0, INPUT_SIZE, 0, 0, INPUT_SIZE, INPUT_SIZE)

    val planeSize = INPUT_SIZE * INPUT_SIZE
    val buffer = FloatBuffer.allocate(3 * planeSize)
    // NCHW layout normalized to [0, 1] (ImageNet mean/std is inside ONNX graph)
    for (i in 0 until planeSize) {
      val px = pixels[i]
      buffer.put(i, Color.red(px) / 255f)
      buffer.put(planeSize + i, Color.green(px) / 255f)
      buffer.put(2 * planeSize + i, Color.blue(px) / 255f)
    }
    buffer.rewind()
    return buffer
  }

  private fun runOnnxCrop(bitmap: Bitmap): Pair<Float, FloatArray> {
    val buf = bitmapToRgbFloatBuffer(bitmap)
    val tensor = OnnxTensor.createTensor(
      env,
      buf,
      longArrayOf(1L, 3L, INPUT_SIZE.toLong(), INPUT_SIZE.toLong()),
    )
    tensor.use { inp ->
      session.run(mapOf("image_rgb" to inp)).use { outputs ->
        @Suppress("UNCHECKED_CAST")
        val gateOut = (outputs[0].value as Array<FloatArray>)[0][0]
        @Suppress("UNCHECKED_CAST")
        val ripeOut = (outputs[1].value as Array<FloatArray>)[0]
        return gateOut to ripeOut
      }
    }
  }

  fun analyze(bitmap: Bitmap, fieldBlock: String): HarvestAssessment {
    // Evaluate full frame + center 68% crop so wide field photos still detect centered fruit
    val (fullGate, fullRipe) = runOnnxCrop(bitmap)
    var bestCrop = bitmap
    var bestGate = fullGate
    var bestRipe = fullRipe

    if (fullGate < 0.72f && bitmap.width >= 160 && bitmap.height >= 160) {
      val cw = (bitmap.width * 0.68f).toInt()
      val ch = (bitmap.height * 0.68f).toInt()
      val cx = (bitmap.width - cw) / 2
      val cy = (bitmap.height - ch) / 2
      val centerCrop = Bitmap.createBitmap(bitmap, cx, cy, cw, ch)
      val (cGate, cRipe) = runOnnxCrop(centerCrop)
      if (cGate > bestGate) {
        bestGate = cGate
        bestRipe = cRipe
        bestCrop = centerCrop
      }
    }

    val botanical = BotanicalShellAnalyzer.analyzeBitmap(bestCrop)

    if (bestGate < PINEAPPLE_GATE_THRESHOLD) {
      return HarvestAssessment(
        stage = HarvestStage.NOT_PINEAPPLE,
        pineappleConfidence = 1f - bestGate,
        ripenessConfidence = 1f - bestGate,
        stageProbabilities = emptyMap(),
        reasonText = "No pineapple fruit was detected in this view. Frame the pineapple clearly in the center and scan again.",
        botanical = botanical,
        fieldBlock = fieldBlock,
      )
    }

    val fused = fuseRipenessSignals(bestRipe, botanical)
    val stages = listOf(
      HarvestStage.UNRIPE,
      HarvestStage.ALMOST_READY,
      HarvestStage.READY_TO_HARVEST,
      HarvestStage.OVERRIPE,
    )
    val bestIdx = fused.indices.maxByOrNull { fused[it] } ?: 0
    val bestStage = stages[bestIdx]
    val stageMap = stages.indices.associate { stages[it] to fused[it] }

    return HarvestAssessment(
      stage = bestStage,
      pineappleConfidence = bestGate.coerceIn(0f, 1f),
      ripenessConfidence = fused[bestIdx].coerceIn(0f, 1f),
      stageProbabilities = stageMap,
      reasonText = buildPlainReason(bestStage, botanical),
      botanical = botanical,
      fieldBlock = fieldBlock,
    )
  }

  private fun fuseRipenessSignals(nnProbs: FloatArray, bot: BotanicalShellMetrics): FloatArray {
    val y = bot.yellowPct / 100f
    val g = bot.greenPct / 100f
    val ab = bot.amberBrownPct / 100f
    val baseG = bot.baseGoldPct / 100f
    val topG = bot.topGoldPct / 100f
    val crown = bot.crownFreshPct / 100f

    val bUnripe = (1.15f * g - 0.65f * y - 0.35f * ab).coerceIn(0f, 1f)
    val bAlmost = (
      0.70f * exp(-((y - 0.24f).pow(2)) / 0.04f) +
        0.35f * max(0f, baseG - topG)
      ).coerceIn(0f, 1f)
    val bReady = (
      0.85f * exp(-((y - 0.62f).pow(2)) / 0.08f) +
        0.25f * crown -
        0.65f * max(0f, ab - 0.25f)
      ).coerceIn(0f, 1f)
    val bOverripe = (
      1.30f * ab +
        0.35f * max(0f, 0.45f - crown) -
        0.40f * g
      ).coerceIn(0f, 1f)

    val botArr = floatArrayOf(bUnripe + 1e-4f, bAlmost + 1e-4f, bReady + 1e-4f, bOverripe + 1e-4f)
    val botSum = botArr.sum()
    val fused = FloatArray(4) { i -> 0.64f * nnProbs[i] + 0.36f * (botArr[i] / botSum) }
    val total = max(1e-5f, fused.sum())
    return FloatArray(4) { i -> fused[i] / total }
  }

  private fun buildPlainReason(stage: HarvestStage, bot: BotanicalShellMetrics): String {
    val y = bot.yellowPct.toInt()
    val g = bot.greenPct.toInt()
    val ab = bot.amberBrownPct.toInt()
    val cr = bot.crownFreshPct.toInt()
    val bg = bot.baseGoldPct.toInt()
    val tg = bot.topGoldPct.toInt()
    return when (stage) {
      HarvestStage.READY_TO_HARVEST ->
        "Shell shows rich golden-yellow maturity ($y% golden) with a fresh green top ($cr%). Ready for harvest today."
      HarvestStage.ALMOST_READY ->
        "Color is turning golden near the bottom ($bg%) while the top remains greener ($tg%). Wait 3–7 days for full sweetness."
      HarvestStage.UNRIPE ->
        "Fruit shell is still mostly green ($g% green, $y% yellow). Leave it on the plant 10–21 more days."
      HarvestStage.OVERRIPE ->
        "Shell has deep amber-brown patches ($ab%) and a drier crown ($cr%). Pick immediately for juice or same-day sale."
      HarvestStage.NOT_PINEAPPLE ->
        "No pineapple detected."
    }
  }

  fun close() {
    session.close()
  }

  companion object {
    private const val INPUT_SIZE = 224
    private const val PINEAPPLE_GATE_THRESHOLD = 0.52f
  }
}
