package com.pineharvest.farmer.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.pineharvest.farmer.ui.theme.PineHarvestTheme
import com.pineharvest.farmer.model.FarmerAccount
import com.pineharvest.farmer.model.HarvestStage
import com.pineharvest.farmer.ui.theme.EmeraldBright
import com.pineharvest.farmer.ui.theme.EmeraldPrimary
import com.pineharvest.farmer.ui.theme.ForestCard
import com.pineharvest.farmer.ui.theme.ForestDark
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.TextMuted

@Composable
fun AccountGuideScreen(
  account: FarmerAccount?,
  onManageAccount: () -> Unit,
  onSignOut: () -> Unit,
) {
  Column(
    modifier = Modifier
      .fillMaxSize()
      .background(ForestDark)
      .verticalScroll(rememberScrollState())
      .padding(horizontal = 16.dp, vertical = 14.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp),
  ) {
    Text(
      text = "Farmer Account & Field Guide",
      style = MaterialTheme.typography.titleLarge,
      fontWeight = FontWeight.Bold,
      color = Color.White,
    )

    // Account Card
    Card(
      colors = CardDefaults.cardColors(containerColor = ForestCard),
      shape = RoundedCornerShape(18.dp),
      modifier = Modifier.fillMaxWidth(),
    ) {
      Column(modifier = Modifier.padding(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
          Box(
            modifier = Modifier
              .size(50.dp)
              .clip(CircleShape)
              .background(EmeraldPrimary),
            contentAlignment = Alignment.Center,
          ) {
            Text(
              text = (account?.displayName?.firstOrNull() ?: 'F').uppercase(),
              color = ForestDark,
              style = MaterialTheme.typography.titleLarge,
              fontWeight = FontWeight.ExtraBold,
            )
          }
          Spacer(modifier = Modifier.width(12.dp))
          Column(modifier = Modifier.weight(1f)) {
            Text(
              text = account?.displayName ?: "Guest Farmer",
              color = Color.White,
              style = MaterialTheme.typography.titleMedium,
              fontWeight = FontWeight.Bold,
            )
            Text(
              text = account?.farmName ?: "Quick Field Mode (Not Linked)",
              color = EmeraldBright,
              style = MaterialTheme.typography.bodySmall,
            )
            if (!account?.email.isNullOrBlank()) {
              Text(
                text = if (account.authProvider == "google") "Google: ${account.email}" else account.email,
                color = TextMuted,
                style = MaterialTheme.typography.labelSmall,
              )
            }
          }
        }
        Spacer(modifier = Modifier.height(14.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          Button(
            onClick = onManageAccount,
            colors = ButtonDefaults.buttonColors(containerColor = HarvestGold),
            modifier = Modifier.weight(1f),
            shape = RoundedCornerShape(10.dp),
          ) {
            Text(
              text = if (account == null) "Link Google / Profile" else "Edit / Link Google",
              color = ForestDark,
              fontWeight = FontWeight.Bold,
            )
          }
          if (account != null) {
            OutlinedButton(
              onClick = onSignOut,
              shape = RoundedCornerShape(10.dp),
            ) {
              Text("Sign Out", color = Color.White)
            }
          }
        }
      }
    }

    Card(
      colors = CardDefaults.cardColors(containerColor = ForestCard),
      shape = RoundedCornerShape(14.dp),
      modifier = Modifier
        .fillMaxWidth()
        .border(1.dp, EmeraldBright.copy(alpha = 0.35f), RoundedCornerShape(14.dp)),
    ) {
      Column(modifier = Modifier.padding(14.dp)) {
        Text(
          text = "Data Protection & Farm Privacy",
          color = EmeraldBright,
          fontWeight = FontWeight.Bold,
          style = MaterialTheme.typography.titleSmall,
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
          text = "Account details and tokens are encrypted with Android Keystore AES-256-GCM, backups are disabled, and all AI crop scans run 100% offline on your phone.",
          color = Color(0xFFD1FAE5),
          style = MaterialTheme.typography.bodySmall,
        )
      }
    }

    Text(
      text = "Quick Field Ripeness Guide",
      style = MaterialTheme.typography.titleMedium,
      fontWeight = FontWeight.Bold,
      color = Color.White,
    )

    val stages = listOf(
      HarvestStage.READY_TO_HARVEST to "Golden-yellow covers 35–85% of the shell from base upward; eyes look rounded and flat; crown leaves are fresh green.",
      HarvestStage.ALMOST_READY to "Base 15–35% turns yellow while upper eyes stay green. Sweetest if left 3–7 more days unless shipping long distance.",
      HarvestStage.UNRIPE to "Deep green body with tight pointed eyes. Never pick early—pineapples stop accumulating sugar once cut from the plant.",
      HarvestStage.OVERRIPE to "Deep amber-brown patches or drying crown tips. Harvest immediately for juice, canning, or same-day sale.",
    )
    stages.forEach { (stage, desc) ->
      Card(
        colors = CardDefaults.cardColors(containerColor = ForestCard),
        shape = RoundedCornerShape(14.dp),
        modifier = Modifier
          .fillMaxWidth()
          .border(1.dp, stage.accentColor.copy(alpha = 0.45f), RoundedCornerShape(14.dp)),
      ) {
        Column(modifier = Modifier.padding(14.dp)) {
          Text(
            text = "${stage.label} • ${stage.actionBadge}",
            color = stage.accentColor,
            fontWeight = FontWeight.Bold,
            style = MaterialTheme.typography.titleSmall,
          )
          Spacer(modifier = Modifier.height(4.dp))
          Text(text = desc, color = Color(0xFFD1FAE5), style = MaterialTheme.typography.bodySmall)
        }
      }
    }
    Spacer(modifier = Modifier.height(16.dp))
  }
}

@Preview(showBackground = true)
@Composable
fun AccountGuidePreview() {
  PineHarvestTheme {
    AccountGuideScreen(
      account = FarmerAccount(
        uid = "google_demo",
        displayName = "Ramesh Kumar",
        farmName = "Green Valley Pineapple Farm",
        email = "ramesh.farm@gmail.com",
        authProvider = "google",
      ),
      onManageAccount = {},
      onSignOut = {},
    )
  }
}
