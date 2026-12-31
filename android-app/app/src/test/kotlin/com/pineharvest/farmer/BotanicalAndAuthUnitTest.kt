package com.pineharvest.farmer

import com.pineharvest.farmer.auth.GoogleAuthHelper
import com.pineharvest.farmer.ml.BotanicalShellAnalyzer
import com.pineharvest.farmer.ml.ShellColorZone
import com.pineharvest.farmer.model.HarvestStage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BotanicalAndAuthUnitTest {

  @Test
  fun hsvConversionAndZoneClassificationMatchMaturityColors() {
    val (gh, gs, gv) = BotanicalShellAnalyzer.rgbToHsvOpenCv(40, 140, 45)
    assertEquals(ShellColorZone.GREEN, BotanicalShellAnalyzer.classifyColorZone(gh, gs, gv))

    val (yh, ys, yv) = BotanicalShellAnalyzer.rgbToHsvOpenCv(242, 195, 28)
    assertEquals(ShellColorZone.GOLDEN, BotanicalShellAnalyzer.classifyColorZone(yh, ys, yv))

    val (bh, bs, bv) = BotanicalShellAnalyzer.rgbToHsvOpenCv(68, 34, 15)
    assertEquals(ShellColorZone.BROWN, BotanicalShellAnalyzer.classifyColorZone(bh, bs, bv))

    val (wh, ws, wv) = BotanicalShellAnalyzer.rgbToHsvOpenCv(248, 248, 248)
    assertEquals(ShellColorZone.BACKGROUND, BotanicalShellAnalyzer.classifyColorZone(wh, ws, wv))
  }

  @Test
  fun localFarmerAccountCreatesDeterministicScopedUid() {
    val acc1 = GoogleAuthHelper.createLocalFarmerAccount("Ramesh", "Green Valley", "ramesh@gmail.com")
    val acc2 = GoogleAuthHelper.createLocalFarmerAccount("Ramesh", "Green Valley", "RAMESH@gmail.com")
    assertEquals(acc1.uid, acc2.uid)
    assertTrue(acc1.uid.startsWith("farmer_"))
    assertEquals("google_linked_profile", acc1.authProvider)
  }

  @Test
  fun harvestStageFromCodeResolvesAllStagesSafely() {
    assertEquals(HarvestStage.READY_TO_HARVEST, HarvestStage.fromCode("READY_TO_HARVEST"))
    assertEquals(HarvestStage.UNRIPE, HarvestStage.fromCode("UNRIPE"))
    assertEquals(HarvestStage.NOT_PINEAPPLE, HarvestStage.fromCode("UNKNOWN_CODE"))
  }
}
