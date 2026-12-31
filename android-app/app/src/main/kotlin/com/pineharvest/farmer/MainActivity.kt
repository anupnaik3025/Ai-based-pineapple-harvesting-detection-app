package com.pineharvest.farmer

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccountCircle
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Inventory2
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import com.pineharvest.farmer.data.FarmerStore
import com.pineharvest.farmer.ml.PineappleOnDeviceEngine
import com.pineharvest.farmer.model.FarmerAccount
import com.pineharvest.farmer.model.FieldScanEntry
import com.pineharvest.farmer.model.HarvestStage
import com.pineharvest.farmer.ui.screens.AccountGuideScreen
import com.pineharvest.farmer.ui.screens.AccountOnboardingScreen
import com.pineharvest.farmer.ui.screens.FieldLogScreen
import com.pineharvest.farmer.ui.screens.ScanScreen
import com.pineharvest.farmer.ui.screens.SplashLoadingScreen
import com.pineharvest.farmer.ui.theme.ForestSurface
import com.pineharvest.farmer.ui.theme.PineHarvestTheme
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

private enum class AppPhase {
  SPLASH,
  ONBOARDING,
  HOME,
}

class MainActivity : ComponentActivity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    enableEdgeToEdge()
    setContent {
      PineHarvestTheme {
        PineHarvestRoot()
      }
    }
  }
}

@Composable
private fun PineHarvestRoot() {
  val context = LocalContext.current
  val store = remember { FarmerStore(context) }

  var phase by remember { mutableStateOf(AppPhase.SPLASH) }
  var splashStatus by remember { mutableStateOf("Warming up offline AI...") }
  var engine by remember { mutableStateOf<PineappleOnDeviceEngine?>(null) }
  var activeAccount by remember { mutableStateOf<FarmerAccount?>(null) }
  var scans by remember { mutableStateOf<List<FieldScanEntry>>(emptyList()) }
  var selectedTab by remember { mutableIntStateOf(0) }

  LaunchedEffect(Unit) {
    val loadedAccount = withContext(Dispatchers.IO) { store.getActiveAccount() }
    activeAccount = loadedAccount
    splashStatus = "Loading pineapple maturity model..."
    val ai = withContext(Dispatchers.IO) { PineappleOnDeviceEngine(context) }
    engine = ai
    if (loadedAccount != null) {
      scans = withContext(Dispatchers.IO) { store.listFieldScans(loadedAccount.uid) }
    } else {
      scans = withContext(Dispatchers.IO) { store.listFieldScans("guest") }
    }
    splashStatus = "Ready for field scanning!"
    delay(650)
    phase = if (loadedAccount == null) AppPhase.ONBOARDING else AppPhase.HOME
  }

  when (phase) {
    AppPhase.SPLASH -> SplashLoadingScreen(statusText = splashStatus)

    AppPhase.ONBOARDING -> AccountOnboardingScreen(
      initialAccount = activeAccount,
      onAccountReady = { account ->
        val saved = store.saveAndActivateAccount(account)
        activeAccount = saved
        scans = store.listFieldScans(saved.uid)
        phase = AppPhase.HOME
      },
      onContinueGuest = {
        scans = store.listFieldScans(activeAccount?.uid ?: "guest")
        phase = AppPhase.HOME
      },
    )

    AppPhase.HOME -> {
      val currentUid = activeAccount?.uid ?: "guest"
      val currentFarm = activeAccount?.farmName ?: "My Pineapple Farm"
      Scaffold(
        bottomBar = {
          NavigationBar(containerColor = ForestSurface) {
            NavigationBarItem(
              selected = selectedTab == 0,
              onClick = { selectedTab = 0 },
              icon = { Icon(Icons.Rounded.CameraAlt, contentDescription = "Scan") },
              label = { Text("Scan") },
            )
            NavigationBarItem(
              selected = selectedTab == 1,
              onClick = {
                scans = store.listFieldScans(currentUid)
                selectedTab = 1
              },
              icon = { Icon(Icons.Rounded.Inventory2, contentDescription = "Field Log") },
              label = { Text("Field Log") },
            )
            NavigationBarItem(
              selected = selectedTab == 2,
              onClick = { selectedTab = 2 },
              icon = { Icon(Icons.Rounded.AccountCircle, contentDescription = "Account") },
              label = { Text("Account") },
            )
          }
        },
      ) { innerPadding ->
        Box(
          modifier = Modifier
            .fillMaxSize()
            .padding(innerPadding),
        ) {
          when (selectedTab) {
            0 -> ScanScreen(
              farmName = currentFarm,
              onAnalyzeBitmap = { bitmap, block ->
                val result = withContext(Dispatchers.Default) {
                  engine!!.analyze(bitmap, block)
                }
                if (result.stage != HarvestStage.NOT_PINEAPPLE) {
                  withContext(Dispatchers.IO) {
                    store.saveFieldScan(currentUid, result, bitmap)
                    scans = store.listFieldScans(currentUid)
                  }
                }
                result
              },
            )
            1 -> FieldLogScreen(
              farmName = currentFarm,
              scans = scans,
              onDeleteScan = { id ->
                store.deleteFieldScan(id)
                scans = store.listFieldScans(currentUid)
              },
            )
            2 -> AccountGuideScreen(
              account = activeAccount,
              onManageAccount = { phase = AppPhase.ONBOARDING },
              onSignOut = {
                store.signOut()
                activeAccount = null
                scans = store.listFieldScans("guest")
                phase = AppPhase.ONBOARDING
              },
            )
          }
        }
      }
    }
  }
}
