package com.pineharvest.farmer.ui.screens

import android.content.Intent
import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.pineharvest.farmer.ui.theme.PineHarvestTheme
import com.pineharvest.farmer.model.FieldScanEntry
import com.pineharvest.farmer.model.HarvestStage
import com.pineharvest.farmer.ui.theme.ForestCard
import com.pineharvest.farmer.ui.theme.ForestDark
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.LeafGreen
import com.pineharvest.farmer.ui.theme.SproutTeal
import com.pineharvest.farmer.ui.theme.TextMuted
import java.io.File

@Composable
fun FieldLogScreen(
  farmName: String,
  scans: List<FieldScanEntry>,
  onDeleteScan: (Long) -> Unit,
) {
  val context = LocalContext.current
  val readyCount = scans.count { it.stageCode == HarvestStage.READY_TO_HARVEST.code }
  val waitCount = scans.count {
    it.stageCode == HarvestStage.UNRIPE.code || it.stageCode == HarvestStage.ALMOST_READY.code
  }

  Column(
    modifier = Modifier
      .fillMaxSize()
      .background(ForestDark)
      .padding(horizontal = 16.dp, vertical = 12.dp),
  ) {
    Row(
      modifier = Modifier.fillMaxWidth(),
      horizontalArrangement = Arrangement.SpaceBetween,
      verticalAlignment = Alignment.CenterVertically,
    ) {
      Column {
        Text(
          text = "Field Harvest Log",
          style = MaterialTheme.typography.titleLarge,
          fontWeight = FontWeight.Bold,
          color = Color.White,
        )
        Text(text = farmName, style = MaterialTheme.typography.bodySmall, color = TextMuted)
      }
      IconButton(
        onClick = {
          val summary = buildString {
            appendLine("$farmName — Pineapple Harvest Summary")
            appendLine("Checked: ${scans.size} | Ready Today: $readyCount | Wait Longer: $waitCount")
            scans.take(10).forEach { s ->
              appendLine("• ${s.stageLabel} (${(s.confidence * 100).toInt()}%)")
            }
          }
          val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, summary)
          }
          context.startActivity(Intent.createChooser(intent, "Share Field Harvest Summary"))
        },
      ) {
        Icon(Icons.Rounded.Share, contentDescription = "Share field report", tint = HarvestGold)
      }
    }

    Spacer(modifier = Modifier.height(10.dp))

    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
      SummaryStatCard("Checked", scans.size.toString(), Color.White, Modifier.weight(1f))
      SummaryStatCard("Ready Today", readyCount.toString(), LeafGreen, Modifier.weight(1f))
      SummaryStatCard("Wait Longer", waitCount.toString(), SproutTeal, Modifier.weight(1f))
    }

    Spacer(modifier = Modifier.height(12.dp))

    if (scans.isEmpty()) {
      Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Text(
          text = "No field scans saved yet.\nUse the Scan tab to check your first pineapple.",
          color = TextMuted,
          style = MaterialTheme.typography.bodyMedium,
        )
      }
    } else {
      LazyColumn(
        verticalArrangement = Arrangement.spacedBy(10.dp),
        contentPadding = PaddingValues(bottom = 16.dp),
      ) {
        items(scans, key = { it.id }) { item ->
          val stage = HarvestStage.fromCode(item.stageCode)
          val thumbBitmap = remember(item.imagePath) {
            if (item.imagePath.isNotBlank() && File(item.imagePath).exists()) {
              BitmapFactory.decodeFile(item.imagePath)?.asImageBitmap()
            } else {
              null
            }
          }
          Card(
            colors = CardDefaults.cardColors(containerColor = ForestCard),
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth(),
          ) {
            Row(
              modifier = Modifier.padding(12.dp),
              verticalAlignment = Alignment.CenterVertically,
            ) {
              if (thumbBitmap != null) {
                Image(
                  bitmap = thumbBitmap,
                  contentDescription = item.stageLabel,
                  contentScale = ContentScale.Crop,
                  modifier = Modifier
                    .size(64.dp)
                    .clip(RoundedCornerShape(12.dp)),
                )
                Spacer(modifier = Modifier.width(12.dp))
              }
              Column(modifier = Modifier.weight(1f)) {
                Surface(
                  color = stage.accentColor.copy(alpha = 0.2f),
                  shape = RoundedCornerShape(999.dp),
                ) {
                  Text(
                    text = stage.actionBadge,
                    color = stage.accentColor,
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                  )
                }
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                  text = item.stageLabel,
                  color = Color.White,
                  fontWeight = FontWeight.Bold,
                  style = MaterialTheme.typography.titleMedium,
                )
                Text(
                  text = item.reasonText,
                  color = TextMuted,
                  style = MaterialTheme.typography.bodySmall,
                  maxLines = 2,
                )
              }
              IconButton(onClick = { onDeleteScan(item.id) }) {
                Icon(Icons.Rounded.DeleteOutline, contentDescription = "Delete", tint = TextMuted)
              }
            }
          }
        }
      }
    }
  }
}

@Composable
private fun SummaryStatCard(label: String, value: String, color: Color, modifier: Modifier) {
  Card(
    colors = CardDefaults.cardColors(containerColor = ForestCard),
    shape = RoundedCornerShape(14.dp),
    modifier = modifier,
  ) {
    Column(modifier = Modifier.padding(12.dp)) {
      Text(text = label, color = TextMuted, style = MaterialTheme.typography.labelSmall)
      Spacer(modifier = Modifier.height(2.dp))
      Text(text = value, color = color, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.ExtraBold)
    }
  }
}

@Preview(showBackground = true)
@Composable
fun FieldLogPreview() {
  PineHarvestTheme {
    FieldLogScreen(
      farmName = "Green Valley Pineapple Farm",
      scans = listOf(
        FieldScanEntry(
          id = 1,
          userUid = "demo",
          fieldBlock = "Farm",
          stageCode = "READY_TO_HARVEST",
          stageLabel = "Ready to Harvest",
          confidence = 0.91f,
          reasonText = "Shell shows rich golden-yellow maturity (78% golden) with a fresh green top (96%). Ready for harvest today.",
          yellowPct = 78f,
          crownFreshPct = 96f,
          createdAtIso = "2026-12-31T07:00:00Z",
        ),
        FieldScanEntry(
          id = 2,
          userUid = "demo",
          fieldBlock = "Farm",
          stageCode = "UNRIPE",
          stageLabel = "Not Ready Yet",
          confidence = 0.84f,
          reasonText = "Fruit shell is still mostly green (72% green). Leave it on the plant 10-21 more days.",
          yellowPct = 8f,
          crownFreshPct = 98f,
          createdAtIso = "2026-12-31T06:50:00Z",
        ),
      ),
      onDeleteScan = {},
    )
  }
}
