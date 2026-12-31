package com.pineharvest.farmer.data

import android.content.ContentValues
import android.content.Context
import android.graphics.Bitmap
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import com.pineharvest.farmer.model.FarmerAccount
import com.pineharvest.farmer.model.FieldScanEntry
import com.pineharvest.farmer.model.HarvestAssessment
import com.pineharvest.farmer.security.SecurityVault
import java.io.File
import java.io.FileOutputStream
import java.time.Instant
import java.util.UUID

/**
 * Local offline SQLite persistence for per-farmer accounts (Google or Farmer Profile)
 * and field scan logs with thumbnail storage.
 */
class FarmerStore(private val context: Context) :
  SQLiteOpenHelper(context, "pineharvest_farmer.db", null, 1) {

  private val prefs = context.getSharedPreferences("pineharvest_prefs", Context.MODE_PRIVATE)

  override fun onCreate(db: SQLiteDatabase) {
    db.execSQL(
      """
      CREATE TABLE accounts (
        uid TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        farm_name TEXT NOT NULL,
        email TEXT NOT NULL,
        auth_provider TEXT NOT NULL,
        avatar_url TEXT NOT NULL,
        session_token TEXT NOT NULL
      )
      """.trimIndent(),
    )
    db.execSQL(
      """
      CREATE TABLE field_scans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_uid TEXT NOT NULL,
        field_block TEXT NOT NULL,
        stage_code TEXT NOT NULL,
        stage_label TEXT NOT NULL,
        confidence REAL NOT NULL,
        reason_text TEXT NOT NULL,
        yellow_pct REAL NOT NULL,
        crown_fresh_pct REAL NOT NULL,
        created_at_iso TEXT NOT NULL,
        image_path TEXT NOT NULL
      )
      """.trimIndent(),
    )
    db.execSQL("CREATE INDEX idx_scans_user ON field_scans(user_uid, id DESC)")
  }

  override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

  fun getActiveAccount(): FarmerAccount? {
    val activeUid = prefs.getString("active_uid", null) ?: return null
    val db = readableDatabase
    db.rawQuery("SELECT * FROM accounts WHERE uid = ?", arrayOf(activeUid)).use { cur ->
      if (!cur.moveToFirst()) return null
      return FarmerAccount(
        uid = cur.getString(cur.getColumnIndexOrThrow("uid")),
        displayName = cur.getString(cur.getColumnIndexOrThrow("display_name")),
        farmName = cur.getString(cur.getColumnIndexOrThrow("farm_name")),
        email = SecurityVault.decrypt(cur.getString(cur.getColumnIndexOrThrow("email"))),
        authProvider = cur.getString(cur.getColumnIndexOrThrow("auth_provider")),
        avatarUrl = cur.getString(cur.getColumnIndexOrThrow("avatar_url")),
        sessionToken = SecurityVault.decrypt(cur.getString(cur.getColumnIndexOrThrow("session_token"))),
      )
    }
  }

  fun saveAndActivateAccount(account: FarmerAccount): FarmerAccount {
    val cleanName = SecurityVault.sanitizeInput(account.displayName, 80)
    val cleanFarm = SecurityVault.sanitizeInput(account.farmName, 100).ifBlank { "My Pineapple Farm" }
    val cleanEmail = SecurityVault.sanitizeInput(account.email, 120)
    val cv = ContentValues().apply {
      put("uid", account.uid)
      put("display_name", cleanName)
      put("farm_name", cleanFarm)
      put("email", SecurityVault.encrypt(cleanEmail))
      put("auth_provider", account.authProvider)
      put("avatar_url", account.avatarUrl)
      put("session_token", SecurityVault.encrypt(account.sessionToken))
    }
    writableDatabase.insertWithOnConflict("accounts", null, cv, SQLiteDatabase.CONFLICT_REPLACE)
    prefs.edit().putString("active_uid", account.uid).apply()
    return account.copy(displayName = cleanName, farmName = cleanFarm, email = cleanEmail)
  }

  fun signOut() {
    prefs.edit().remove("active_uid").apply()
  }

  fun saveFieldScan(userUid: String, assessment: HarvestAssessment, thumbnail: Bitmap): FieldScanEntry {
    val scansDir = File(context.filesDir, "scans").apply { mkdirs() }
    val imgFile = File(scansDir, "scan_${System.currentTimeMillis()}_${UUID.randomUUID().toString().take(6)}.jpg")
    FileOutputStream(imgFile).use { out ->
      val scaled = Bitmap.createScaledBitmap(thumbnail, 320, 320, true)
      scaled.compress(Bitmap.CompressFormat.JPEG, 82, out)
    }
    val nowIso = Instant.ofEpochMilli(assessment.timestampMs).toString()
    val cv = ContentValues().apply {
      put("user_uid", userUid)
      put("field_block", assessment.fieldBlock)
      put("stage_code", assessment.stage.code)
      put("stage_label", assessment.stage.label)
      put("confidence", assessment.ripenessConfidence)
      put("reason_text", assessment.reasonText)
      put("yellow_pct", assessment.botanical.yellowPct)
      put("crown_fresh_pct", assessment.botanical.crownFreshPct)
      put("created_at_iso", nowIso)
      put("image_path", imgFile.absolutePath)
    }
    val id = writableDatabase.insert("field_scans", null, cv)
    return FieldScanEntry(
      id = id,
      userUid = userUid,
      fieldBlock = assessment.fieldBlock,
      stageCode = assessment.stage.code,
      stageLabel = assessment.stage.label,
      confidence = assessment.ripenessConfidence,
      reasonText = assessment.reasonText,
      yellowPct = assessment.botanical.yellowPct,
      crownFreshPct = assessment.botanical.crownFreshPct,
      createdAtIso = nowIso,
      imagePath = imgFile.absolutePath,
    )
  }

  fun listFieldScans(userUid: String): List<FieldScanEntry> {
    val result = mutableListOf<FieldScanEntry>()
    readableDatabase.rawQuery(
      "SELECT * FROM field_scans WHERE user_uid = ? ORDER BY id DESC LIMIT 100",
      arrayOf(userUid),
    ).use { cur ->
      while (cur.moveToNext()) {
        result += FieldScanEntry(
          id = cur.getLong(cur.getColumnIndexOrThrow("id")),
          userUid = cur.getString(cur.getColumnIndexOrThrow("user_uid")),
          fieldBlock = cur.getString(cur.getColumnIndexOrThrow("field_block")),
          stageCode = cur.getString(cur.getColumnIndexOrThrow("stage_code")),
          stageLabel = cur.getString(cur.getColumnIndexOrThrow("stage_label")),
          confidence = cur.getFloat(cur.getColumnIndexOrThrow("confidence")),
          reasonText = cur.getString(cur.getColumnIndexOrThrow("reason_text")),
          yellowPct = cur.getFloat(cur.getColumnIndexOrThrow("yellow_pct")),
          crownFreshPct = cur.getFloat(cur.getColumnIndexOrThrow("crown_fresh_pct")),
          createdAtIso = cur.getString(cur.getColumnIndexOrThrow("created_at_iso")),
          imagePath = cur.getString(cur.getColumnIndexOrThrow("image_path")),
        )
      }
    }
    return result
  }

  fun deleteFieldScan(scanId: Long) {
    readableDatabase.rawQuery("SELECT image_path FROM field_scans WHERE id = ?", arrayOf(scanId.toString())).use { cur ->
      if (cur.moveToFirst()) {
        val path = cur.getString(0)
        if (path.isNotBlank()) File(path).delete()
      }
    }
    writableDatabase.delete("field_scans", "id = ?", arrayOf(scanId.toString()))
  }

  fun getSyncServerUrl(): String =
    prefs.getString("sync_server_url", "") ?: ""

  fun setSyncServerUrl(url: String) {
    prefs.edit().putString("sync_server_url", url.trim()).apply()
  }
}
