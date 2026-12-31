package com.pineharvest.farmer.ui.screens

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccountCircle
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.pineharvest.farmer.ui.theme.PineHarvestTheme
import com.pineharvest.farmer.R
import com.pineharvest.farmer.auth.GoogleAuthHelper
import com.pineharvest.farmer.auth.GoogleSignInOutcome
import com.pineharvest.farmer.model.FarmerAccount
import com.pineharvest.farmer.ui.theme.EmeraldPrimary
import com.pineharvest.farmer.ui.theme.ForestCard
import com.pineharvest.farmer.ui.theme.ForestDark
import com.pineharvest.farmer.ui.theme.HarvestGold
import com.pineharvest.farmer.ui.theme.TextMuted
import kotlinx.coroutines.launch

@Composable
fun AccountOnboardingScreen(
  initialAccount: FarmerAccount? = null,
  onAccountReady: (FarmerAccount) -> Unit,
  onContinueGuest: () -> Unit,
) {
  val context = LocalContext.current
  val scope = rememberCoroutineScope()

  var farmerName by remember { mutableStateOf(initialAccount?.displayName ?: "") }
  var farmName by remember { mutableStateOf(initialAccount?.farmName ?: "My Pineapple Farm") }
  var email by remember { mutableStateOf(initialAccount?.email ?: "") }
  var statusMessage by remember { mutableStateOf<String?>(null) }
  var busy by remember { mutableStateOf(false) }

  Column(
    modifier = Modifier
      .fillMaxSize()
      .background(ForestDark)
      .verticalScroll(rememberScrollState())
      .padding(24.dp),
    horizontalAlignment = Alignment.CenterHorizontally,
    verticalArrangement = Arrangement.Center,
  ) {
    Image(
      painter = painterResource(id = R.drawable.app_logo),
      contentDescription = "PineHarvest",
      modifier = Modifier
        .size(84.dp)
        .clip(RoundedCornerShape(20.dp)),
    )
    Spacer(modifier = Modifier.height(14.dp))
    Text(
      text = "Farmer Account",
      style = MaterialTheme.typography.headlineSmall,
      fontWeight = FontWeight.Bold,
      color = Color.White,
    )
    Spacer(modifier = Modifier.height(6.dp))
    Text(
      text = "Link your Google account or save your farm profile so every field check stays in your personal log.",
      style = MaterialTheme.typography.bodyMedium,
      color = TextMuted,
      textAlign = TextAlign.Center,
    )
    Spacer(modifier = Modifier.height(20.dp))

    // Google Account Link Button
    OutlinedButton(
      onClick = {
        busy = true
        statusMessage = null
        scope.launch {
          when (val outcome = GoogleAuthHelper.signInWithGoogle(context, farmName)) {
            is GoogleSignInOutcome.Success -> {
              busy = false
              onAccountReady(outcome.account)
            }
            is GoogleSignInOutcome.NotConfigured -> {
              busy = false
              statusMessage = outcome.message
            }
            is GoogleSignInOutcome.Failed -> {
              busy = false
              statusMessage = outcome.message
            }
          }
        }
      },
      enabled = !busy,
      modifier = Modifier
        .fillMaxWidth()
        .height(52.dp),
      shape = RoundedCornerShape(14.dp),
    ) {
      Icon(Icons.Rounded.AccountCircle, contentDescription = null, tint = HarvestGold)
      Spacer(modifier = Modifier.width(10.dp))
      Text("Link Google Account", fontWeight = FontWeight.Bold, color = Color.White)
    }

    Spacer(modifier = Modifier.height(16.dp))
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
      HorizontalDivider(modifier = Modifier.weight(1f), color = Color.White.copy(alpha = 0.12f))
      Text("  or farm profile  ", color = TextMuted, style = MaterialTheme.typography.labelMedium)
      HorizontalDivider(modifier = Modifier.weight(1f), color = Color.White.copy(alpha = 0.12f))
    }
    Spacer(modifier = Modifier.height(16.dp))

    Card(
      colors = CardDefaults.cardColors(containerColor = ForestCard),
      shape = RoundedCornerShape(18.dp),
      modifier = Modifier.fillMaxWidth(),
    ) {
      Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(
          value = farmerName,
          onValueChange = { farmerName = it },
          label = { Text("Your Name") },
          placeholder = { Text("e.g. Ramesh Kumar") },
          singleLine = true,
          modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
          value = farmName,
          onValueChange = { farmName = it },
          label = { Text("Farm / Plot Name") },
          singleLine = true,
          modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
          value = email,
          onValueChange = { email = it },
          label = { Text("Gmail / Email (optional)") },
          placeholder = { Text("farmer@gmail.com") },
          singleLine = true,
          modifier = Modifier.fillMaxWidth(),
        )

        Button(
          onClick = {
            if (farmerName.trim().length < 2) {
              statusMessage = "Please enter your name to create your farmer account."
            } else {
              onAccountReady(
                GoogleAuthHelper.createLocalFarmerAccount(farmerName, farmName, email),
              )
            }
          },
          modifier = Modifier
            .fillMaxWidth()
            .height(50.dp),
          shape = RoundedCornerShape(12.dp),
          colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary),
        ) {
          Text("Save & Start Scanning", fontWeight = FontWeight.Bold)
        }
      }
    }

    if (statusMessage != null) {
      Spacer(modifier = Modifier.height(12.dp))
      Text(
        text = statusMessage!!,
        color = HarvestGold,
        style = MaterialTheme.typography.bodySmall,
        textAlign = TextAlign.Center,
      )
    }

    Spacer(modifier = Modifier.height(12.dp))
    TextButton(onClick = onContinueGuest) {
      Text("Skip for now (Quick Field Mode)", color = TextMuted)
    }
  }
}

@Preview(showBackground = true)
@Composable
fun AccountOnboardingPreview() {
  PineHarvestTheme {
    AccountOnboardingScreen(
      onAccountReady = {},
      onContinueGuest = {},
    )
  }
}
