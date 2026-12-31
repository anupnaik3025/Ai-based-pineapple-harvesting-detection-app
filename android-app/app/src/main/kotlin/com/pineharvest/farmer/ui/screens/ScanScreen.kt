package com.pineharvest.farmer.ui.screens

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview as CameraPreview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.FlashOff
import androidx.compose.material.icons.rounded.FlashOn
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.pineharvest.farmer.model.BotanicalShellMetrics
import com.pineharvest.farmer.ui.theme.PineHarvestTheme
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.pineharvest.farmer.model.HarvestAssessment
import com.pineharvest.farmer.model.HarvestStage
import com.pineharvest.farmer.ui.theme.EmeraldBright
import com.pineharvest.farmer.ui.theme.EmeraldPrimary
import com.pineharvest.farmer.ui.theme.ForestCard
import com.pineharvest.farmer.ui.theme.ForestDark
import com.pineharvest.farmer.ui.theme.HarvestAmber
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.LeafGreen
import com.pineharvest.farmer.ui.theme.SproutTeal
import com.pineharvest.farmer.ui.theme.TextMuted
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private const val DEFAULT_FIELD_LABEL = "Farm"

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ScanScreen(
  farmName: String,
  onAnalyzeBitmap: suspend (Bitmap, String) -> HarvestAssessment,
) {
  val context = LocalContext.current
  val lifecycleOwner = LocalLifecycleOwner.current
  val scope = rememberCoroutineScope()

  var hasCameraPerm by remember {
    mutableStateOf(
      ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
        PackageManager.PERMISSION_GRANTED,
    )
  }
  val permLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission(),
  ) { granted -> hasCameraPerm = granted }

  var torchEnabled by remember { mutableStateOf(false) }
  var scanning by remember { mutableStateOf(false) }
  var assessment by remember { mutableStateOf<HarvestAssessment?>(null) }

  var boundCamera by remember { mutableStateOf<Camera?>(null) }
  val imageCapture = remember {
    ImageCapture.Builder()
      .setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY)
      .build()
  }

  val galleryLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.PickVisualMedia(),
  ) { uri: Uri? ->
    if (uri != null && !scanning) {
      scanning = true
      scope.launch {
        val bmp = withContext(Dispatchers.IO) { decodeUriBitmap(context, uri) }
        if (bmp != null) {
          assessment = onAnalyzeBitmap(bmp, DEFAULT_FIELD_LABEL)
        }
        scanning = false
      }
    }
  }

  Box(
    modifier = Modifier
      .fillMaxSize()
      .background(ForestDark),
  ) {
    if (hasCameraPerm) {
      AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { ctx ->
          PreviewView(ctx).apply {
            scaleType = PreviewView.ScaleType.FILL_CENTER
          }
        },
        update = { previewView ->
          val future = ProcessCameraProvider.getInstance(context)
          future.addListener(
            {
              val provider = future.get()
              val preview = CameraPreview.Builder().build().also {
                it.surfaceProvider = previewView.surfaceProvider
              }
              try {
                provider.unbindAll()
                val cam = provider.bindToLifecycle(
                  lifecycleOwner,
                  CameraSelector.DEFAULT_BACK_CAMERA,
                  preview,
                  imageCapture,
                )
                boundCamera = cam
                cam.cameraControl.enableTorch(torchEnabled)
              } catch (_: Exception) {
                // Emulator or device without rear camera falls back cleanly
              }
            },
            ContextCompat.getMainExecutor(context),
          )
        },
      )

      DisposableEffect(torchEnabled, boundCamera) {
        boundCamera?.cameraControl?.enableTorch(torchEnabled)
        onDispose { }
      }
    } else {
      Column(
        modifier = Modifier
          .fillMaxSize()
          .padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
      ) {
        Icon(
          imageVector = Icons.Rounded.CameraAlt,
          contentDescription = null,
          tint = HarvestGold,
          modifier = Modifier.size(64.dp),
        )
        Spacer(modifier = Modifier.height(14.dp))
        Text(
          text = "Allow Camera to Scan Pineapples",
          color = Color.White,
          style = MaterialTheme.typography.titleMedium,
          fontWeight = FontWeight.Bold,
          textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.height(6.dp))
        Text(
          text = "Point your phone camera at any pineapple in your field, or choose a photo from your gallery.",
          color = TextMuted,
          style = MaterialTheme.typography.bodyMedium,
          textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.height(18.dp))
        Button(
          onClick = { permLauncher.launch(Manifest.permission.CAMERA) },
          colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary),
        ) {
          Text("Enable Field Camera", fontWeight = FontWeight.Bold)
        }
        Spacer(modifier = Modifier.height(10.dp))
        OutlinedButton(
          onClick = {
            galleryLauncher.launch(
              PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
            )
          },
        ) {
          Text("Pick Photo from Gallery", color = Color.White)
        }
      }
    }

    // Center Golden Viewfinder Reticle
    if (hasCameraPerm) {
      Canvas(modifier = Modifier.fillMaxSize()) {
        val boxSide = size.minDimension * 0.68f
        val left = (size.width - boxSide) / 2f
        val top = (size.height - boxSide) / 2f - 28f
        val right = left + boxSide
        val bottom = top + boxSide
        val corner = boxSide * 0.16f
        val stroke = 7f
        val color = HarvestGold.copy(alpha = 0.9f)

        // Top-left
        drawLine(color, Offset(left, top), Offset(left + corner, top), stroke, StrokeCap.Round)
        drawLine(color, Offset(left, top), Offset(left, top + corner), stroke, StrokeCap.Round)
        // Top-right
        drawLine(color, Offset(right - corner, top), Offset(right, top), stroke, StrokeCap.Round)
        drawLine(color, Offset(right, top), Offset(right, top + corner), stroke, StrokeCap.Round)
        // Bottom-left
        drawLine(color, Offset(left, bottom - corner), Offset(left, bottom), stroke, StrokeCap.Round)
        drawLine(color, Offset(left, bottom), Offset(left + corner, bottom), stroke, StrokeCap.Round)
        // Bottom-right
        drawLine(color, Offset(right - corner, bottom), Offset(right, bottom), stroke, StrokeCap.Round)
        drawLine(color, Offset(right, bottom - corner), Offset(right, bottom), stroke, StrokeCap.Round)
      }
    }

    // Top Floating Farm Header
    Row(
      modifier = Modifier
        .fillMaxWidth()
        .align(Alignment.TopCenter)
        .padding(horizontal = 16.dp, vertical = 14.dp),
      horizontalArrangement = Arrangement.SpaceBetween,
      verticalAlignment = Alignment.CenterVertically,
    ) {
      Surface(
        color = Color(0xCC041B15),
        shape = RoundedCornerShape(999.dp),
      ) {
        Text(
          text = farmName,
          color = EmeraldBright,
          style = MaterialTheme.typography.labelLarge,
          fontWeight = FontWeight.Bold,
          modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
        )
      }

      if (hasCameraPerm) {
        Surface(
          color = Color(0xCC041B15),
          shape = CircleShape,
        ) {
          IconButton(onClick = { torchEnabled = !torchEnabled }) {
            Icon(
              imageVector = if (torchEnabled) Icons.Rounded.FlashOn else Icons.Rounded.FlashOff,
              contentDescription = "Toggle flashlight",
              tint = if (torchEnabled) HarvestGold else Color.White,
            )
          }
        }
      }
    }

    // Bottom Native Camera Action Dock
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .align(Alignment.BottomCenter)
        .background(Color(0xB8041B15))
        .padding(vertical = 16.dp, horizontal = 24.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      Text(
        text = if (scanning) "Inspecting pineapple..." else "Center the pineapple inside the yellow frame",
        color = Color.White,
        style = MaterialTheme.typography.bodySmall,
      )
      Spacer(modifier = Modifier.height(14.dp))
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceEvenly,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        // Pick from Phone Gallery
        Surface(
          color = ForestCard,
          shape = CircleShape,
          modifier = Modifier.size(54.dp),
        ) {
          IconButton(
            enabled = !scanning,
            onClick = {
              galleryLauncher.launch(
                PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
              )
            },
          ) {
            Icon(Icons.Rounded.PhotoLibrary, contentDescription = "Pick photo", tint = Color.White)
          }
        }

        // Giant Thumb-Friendly Capture Shutter Button
        Box(
          modifier = Modifier
            .size(78.dp)
            .clip(CircleShape)
            .background(if (scanning) EmeraldPrimary.copy(alpha = 0.5f) else HarvestGold)
            .border(4.dp, Color.White, CircleShape)
            .clickable(enabled = hasCameraPerm && !scanning) {
              scanning = true
              imageCapture.takePicture(
                ContextCompat.getMainExecutor(context),
                object : ImageCapture.OnImageCapturedCallback() {
                  override fun onCaptureSuccess(image: ImageProxy) {
                    scope.launch {
                      val bmp = withContext(Dispatchers.Default) { imageProxyToBitmap(image) }
                      image.close()
                      assessment = onAnalyzeBitmap(bmp, DEFAULT_FIELD_LABEL)
                      scanning = false
                    }
                  }

                  override fun onError(exception: ImageCaptureException) {
                    scanning = false
                  }
                },
              )
            },
          contentAlignment = Alignment.Center,
        ) {
          if (scanning) {
            CircularProgressIndicator(color = ForestDark, modifier = Modifier.size(30.dp), strokeWidth = 3.dp)
          } else {
            Icon(
              imageVector = Icons.Rounded.CameraAlt,
              contentDescription = "Scan Pineapple",
              tint = ForestDark,
              modifier = Modifier.size(34.dp),
            )
          }
        }

        Spacer(modifier = Modifier.size(54.dp))
      }
    }

    // Native Bottom Sheet Verdict
    assessment?.let { result ->
      val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
      ModalBottomSheet(
        onDismissRequest = { assessment = null },
        sheetState = sheetState,
        containerColor = ForestDark,
      ) {
        HarvestResultSheet(
          result = result,
          onShare = {
            val text = buildString {
              appendLine("PineHarvest Field Check ($farmName)")
              appendLine("Verdict: ${result.stage.label} (${result.stage.actionBadge})")
              appendLine("Confidence: ${(result.ripenessConfidence * 100).toInt()}%")
              appendLine("Advice: ${result.stage.harvestAction}")
            }
            val intent = Intent(Intent.ACTION_SEND).apply {
              type = "text/plain"
              putExtra(Intent.EXTRA_TEXT, text)
            }
            context.startActivity(Intent.createChooser(intent, "Share Harvest Result"))
          },
          onScanAnother = { assessment = null },
        )
      }
    }
  }
}

@Composable
private fun HarvestResultSheet(
  result: HarvestAssessment,
  onShare: () -> Unit,
  onScanAnother: () -> Unit,
) {
  val stage = result.stage
  Column(
    modifier = Modifier
      .fillMaxWidth()
      .verticalScroll(rememberScrollState())
      .padding(horizontal = 20.dp, vertical = 8.dp),
  ) {
    Surface(
      color = stage.accentColor.copy(alpha = 0.18f),
      shape = RoundedCornerShape(18.dp),
      modifier = Modifier
        .fillMaxWidth()
        .border(1.5.dp, stage.accentColor.copy(alpha = 0.6f), RoundedCornerShape(18.dp)),
    ) {
      Column(modifier = Modifier.padding(16.dp)) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Surface(color = Color.Black.copy(alpha = 0.35f), shape = RoundedCornerShape(999.dp)) {
            Text(
              text = stage.actionBadge,
              color = stage.accentColor,
              fontWeight = FontWeight.ExtraBold,
              style = MaterialTheme.typography.labelMedium,
              modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
            )
          }
          Text(
            text = "${(result.ripenessConfidence * 100).toInt()}% sure",
            color = Color.White,
            fontWeight = FontWeight.Bold,
          )
        }
        Spacer(modifier = Modifier.height(10.dp))
        Text(
          text = stage.label,
          color = Color.White,
          style = MaterialTheme.typography.headlineSmall,
          fontWeight = FontWeight.ExtraBold,
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
          text = result.reasonText,
          color = Color(0xFFE2FBE8),
          style = MaterialTheme.typography.bodyMedium,
        )
      }
    }

    if (stage != HarvestStage.NOT_PINEAPPLE) {
      Spacer(modifier = Modifier.height(14.dp))
      Text("Maturity Stage", color = TextMuted, style = MaterialTheme.typography.labelMedium)
      Spacer(modifier = Modifier.height(6.dp))
      Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        val items = listOf(
          "Unripe" to SproutTeal,
          "Almost" to HarvestGold,
          "Ready!" to LeafGreen,
          "Overripe" to HarvestAmber,
        )
        items.forEachIndexed { idx, (name, col) ->
          val active = idx == stage.scaleIndex
          Box(
            modifier = Modifier
              .weight(1f)
              .clip(RoundedCornerShape(8.dp))
              .background(col)
              .then(if (active) Modifier.border(3.dp, Color.White, RoundedCornerShape(8.dp)) else Modifier)
              .padding(vertical = 8.dp),
            contentAlignment = Alignment.Center,
          ) {
            Text(text = name, color = ForestDark, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelSmall)
          }
        }
      }
    }

    Spacer(modifier = Modifier.height(14.dp))
    GuidanceCard("What to do", stage.harvestAction)
    Spacer(modifier = Modifier.height(8.dp))
    GuidanceCard("Handling & storage", stage.storageTip)

    Spacer(modifier = Modifier.height(16.dp))
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
      OutlinedButton(
        onClick = onShare,
        modifier = Modifier.weight(1f).height(48.dp),
        shape = RoundedCornerShape(12.dp),
      ) {
        Icon(Icons.Rounded.Share, contentDescription = null, tint = HarvestGold, modifier = Modifier.size(18.dp))
        Spacer(modifier = Modifier.width(6.dp))
        Text("Share", color = Color.White, fontWeight = FontWeight.Bold)
      }
      Button(
        onClick = onScanAnother,
        modifier = Modifier.weight(1.3f).height(48.dp),
        shape = RoundedCornerShape(12.dp),
        colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary),
      ) {
        Text("Scan Next Fruit", fontWeight = FontWeight.Bold)
      }
    }
    Spacer(modifier = Modifier.height(22.dp))
  }
}

@Composable
private fun GuidanceCard(title: String, body: String) {
  Card(
    colors = CardDefaults.cardColors(containerColor = ForestCard),
    shape = RoundedCornerShape(12.dp),
    modifier = Modifier.fillMaxWidth(),
  ) {
    Column(modifier = Modifier.padding(12.dp)) {
      Text(text = title, color = EmeraldBright, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
      Spacer(modifier = Modifier.height(3.dp))
      Text(text = body, color = Color.White, style = MaterialTheme.typography.bodySmall)
    }
  }
}

private fun decodeUriBitmap(context: Context, uri: Uri): Bitmap? {
  return try {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
      val source = ImageDecoder.createSource(context.contentResolver, uri)
      ImageDecoder.decodeBitmap(source) { decoder, _, _ ->
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        decoder.isMutableRequired = false
      }
    } else {
      @Suppress("DEPRECATION")
      MediaStore.Images.Media.getBitmap(context.contentResolver, uri)
    }
  } catch (_: Exception) {
    null
  }
}

private fun imageProxyToBitmap(image: ImageProxy): Bitmap {
  val raw = image.toBitmap()
  val rotation = image.imageInfo.rotationDegrees
  if (rotation == 0) return raw
  val matrix = Matrix().apply { postRotate(rotation.toFloat()) }
  return Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, matrix, true)
}

@Preview(showBackground = true)
@Composable
fun HarvestResultSheetPreview() {
  PineHarvestTheme {
    Surface(color = ForestDark) {
      HarvestResultSheet(
        result = HarvestAssessment(
          stage = HarvestStage.READY_TO_HARVEST,
          pineappleConfidence = 0.96f,
          ripenessConfidence = 0.91f,
          stageProbabilities = mapOf(HarvestStage.READY_TO_HARVEST to 0.91f),
          reasonText = "Shell shows rich golden-yellow maturity (78% golden) with a fresh green top (96%). Ready for harvest today.",
          botanical = BotanicalShellMetrics(78f, 12f, 2f, 84f, 65f, 96f),
          fieldBlock = "Farm",
        ),
        onShare = {},
        onScanAnother = {},
      )
    }
  }
}
