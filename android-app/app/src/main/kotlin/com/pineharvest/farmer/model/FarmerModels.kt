package com.pineharvest.farmer.model

import androidx.compose.ui.graphics.Color
import com.pineharvest.farmer.ui.theme.HarvestAmber
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.LeafGreen
import com.pineharvest.farmer.ui.theme.NeutralSlate
import com.pineharvest.farmer.ui.theme.SproutTeal

enum class HarvestStage(
  val code: String,
  val label: String,
  val actionBadge: String,
  val harvestAction: String,
  val storageTip: String,
  val accentColor: Color,
  val scaleIndex: Int,
) {
  UNRIPE(
    code = "UNRIPE",
    label = "Not Ready Yet",
    actionBadge = "WAIT 10–21 DAYS",
    harvestAction = "Leave on the plant for 10 to 21 more days. Pineapples do not sweeten after picking.",
    storageTip = "Mark this row and re-check in two weeks when base eyes start lightening.",
    accentColor = SproutTeal,
    scaleIndex = 0,
  ),
  ALMOST_READY(
    code = "ALMOST_READY",
    label = "Almost Ready",
    actionBadge = "WAIT 3–7 DAYS",
    harvestAction = "Wait 3 to 7 days for best local sweetness, or harvest today only for multi-day transport.",
    storageTip = "Keep cool and shaded after cutting; avoid stacking heavy crates directly on crowns.",
    accentColor = HarvestGold,
    scaleIndex = 1,
  ),
  READY_TO_HARVEST(
    code = "READY_TO_HARVEST",
    label = "Ready to Harvest",
    actionBadge = "PICK TODAY",
    harvestAction = "Harvest today for peak sweetness, aroma, and market quality.",
    storageTip = "Best sold or eaten fresh within 4–6 days at ambient shade or 7–10 days chilled.",
    accentColor = LeafGreen,
    scaleIndex = 2,
  ),
  OVERRIPE(
    code = "OVERRIPE",
    label = "Overripe — Pick Now",
    actionBadge = "PICK FOR JUICE NOW",
    harvestAction = "Pick immediately for juice, canning, or local same-day sale; past peak retail window.",
    storageTip = "Inspect for soft spots or fermentation aroma and process within 24–48 hours.",
    accentColor = HarvestAmber,
    scaleIndex = 3,
  ),
  NOT_PINEAPPLE(
    code = "NOT_PINEAPPLE",
    label = "No Pineapple Found",
    actionBadge = "TRY AGAIN",
    harvestAction = "Point the camera clearly at the pineapple body and tap Scan again.",
    storageTip = "Move aside overlapping leaves or step closer so the fruit fills the center frame.",
    accentColor = NeutralSlate,
    scaleIndex = -1,
  );

  companion object {
    fun fromCode(code: String): HarvestStage =
      entries.firstOrNull { it.code == code } ?: NOT_PINEAPPLE
  }
}

data class BotanicalShellMetrics(
  val yellowPct: Float,
  val greenPct: Float,
  val amberBrownPct: Float,
  val baseGoldPct: Float,
  val topGoldPct: Float,
  val crownFreshPct: Float,
)

data class HarvestAssessment(
  val stage: HarvestStage,
  val pineappleConfidence: Float,
  val ripenessConfidence: Float,
  val stageProbabilities: Map<HarvestStage, Float>,
  val reasonText: String,
  val botanical: BotanicalShellMetrics,
  val fieldBlock: String,
  val timestampMs: Long = System.currentTimeMillis(),
)

data class FarmerAccount(
  val uid: String,
  val displayName: String,
  val farmName: String,
  val email: String = "",
  val authProvider: String = "farmer_local",
  val avatarUrl: String = "",
  val sessionToken: String = "",
)

data class FieldScanEntry(
  val id: Long,
  val userUid: String,
  val fieldBlock: String,
  val stageCode: String,
  val stageLabel: String,
  val confidence: Float,
  val reasonText: String,
  val yellowPct: Float,
  val crownFreshPct: Float,
  val createdAtIso: String,
  val imagePath: String = "",
)
