package com.pineharvest.farmer.auth

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import com.google.android.libraries.identity.googleid.GetGoogleIdOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.pineharvest.farmer.BuildConfig
import com.pineharvest.farmer.model.FarmerAccount
import java.security.MessageDigest

sealed interface GoogleSignInOutcome {
  data class Success(val account: FarmerAccount, val idToken: String) : GoogleSignInOutcome
  data class NotConfigured(val message: String) : GoogleSignInOutcome
  data class Failed(val message: String) : GoogleSignInOutcome
}

/**
 * Handles Google Account Sign-In via Android Credential Manager and deterministic
 * local farmer account UID creation.
 */
object GoogleAuthHelper {

  fun isGoogleClientConfigured(): Boolean = BuildConfig.GOOGLE_WEB_CLIENT_ID.isNotBlank()

  suspend fun signInWithGoogle(context: Context, farmName: String): GoogleSignInOutcome {
    val clientId = BuildConfig.GOOGLE_WEB_CLIENT_ID
    if (clientId.isBlank()) {
      return GoogleSignInOutcome.NotConfigured(
        "Google Cloud OAuth Client ID is not configured yet. Add GOOGLE_WEB_CLIENT_ID in app/build.gradle.kts, or link your Gmail below as a Farmer Account right now.",
      )
    }

    return try {
      val credManager = CredentialManager.create(context)
      val googleOption = GetGoogleIdOption.Builder()
        .setFilterByAuthorizedAccounts(false)
        .setServerClientId(clientId)
        .setAutoSelectEnabled(false)
        .build()
      val req = GetCredentialRequest.Builder()
        .addCredentialOption(googleOption)
        .build()
      val res = credManager.getCredential(context, req)
      val googleCred = GoogleIdTokenCredential.createFrom(res.credential.data)
      val email = googleCred.id
      val displayName = googleCred.displayName ?: email.substringBefore("@")
      val uid = "google_" + sha256Short(email.lowercase())
      GoogleSignInOutcome.Success(
        account = FarmerAccount(
          uid = uid,
          displayName = displayName,
          farmName = farmName.ifBlank { "My Pineapple Farm" },
          email = email,
          authProvider = "google",
          avatarUrl = googleCred.profilePictureUri?.toString().orEmpty(),
        ),
        idToken = googleCred.idToken,
      )
    } catch (exc: Exception) {
      GoogleSignInOutcome.Failed(exc.localizedMessage ?: "Google Sign-In cancelled or failed.")
    }
  }

  fun createLocalFarmerAccount(
    displayName: String,
    farmName: String,
    email: String,
  ): FarmerAccount {
    val key = email.trim().lowercase().ifBlank { displayName.trim().lowercase() }
    val provider = if (email.trim().lowercase().endsWith("@gmail.com")) "google_linked_profile" else "farmer_local"
    return FarmerAccount(
      uid = "farmer_" + sha256Short(key),
      displayName = displayName.trim(),
      farmName = farmName.trim().ifBlank { "My Pineapple Farm" },
      email = email.trim(),
      authProvider = provider,
    )
  }

  private fun sha256Short(input: String): String {
    val bytes = MessageDigest.getInstance("SHA-256").digest(input.toByteArray())
    return bytes.take(8).joinToString("") { "%02x".format(it) }
  }
}
