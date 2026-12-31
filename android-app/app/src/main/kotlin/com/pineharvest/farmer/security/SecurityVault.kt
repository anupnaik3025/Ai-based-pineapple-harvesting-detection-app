package com.pineharvest.farmer.security

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Hardware-backed Android Keystore AES-256-GCM encryption for farmer account
 * credentials, tokens, and personal identifiers.
 */
object SecurityVault {
  private const val KEYSTORE_PROVIDER = "AndroidKeyStore"
  private const val KEY_ALIAS = "pineharvest_farmer_aes_key_v1"
  private const val TRANSFORMATION = "AES/GCM/NoPadding"
  private const val GCM_TAG_BITS = 128
  private const val PREFIX = "enc_v1:"

  private fun getOrCreateKey(): SecretKey {
    val ks = KeyStore.getInstance(KEYSTORE_PROVIDER).apply { load(null) }
    val existing = ks.getEntry(KEY_ALIAS, null) as? KeyStore.SecretKeyEntry
    if (existing != null) return existing.secretKey

    val keyGen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KEYSTORE_PROVIDER)
    val spec = KeyGenParameterSpec.Builder(
      KEY_ALIAS,
      KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
    )
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
      .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
      .setKeySize(256)
      .build()
    keyGen.init(spec)
    return keyGen.generateKey()
  }

  fun encrypt(plaintext: String): String {
    if (plaintext.isEmpty()) return ""
    return try {
      val cipher = Cipher.getInstance(TRANSFORMATION)
      cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
      val iv = cipher.iv
      val ct = cipher.doFinal(plaintext.toByteArray(Charsets.UTF_8))
      val combined = ByteArray(iv.size + ct.size)
      System.arraycopy(iv, 0, combined, 0, iv.size)
      System.arraycopy(ct, 0, combined, iv.size, ct.size)
      PREFIX + Base64.encodeToString(combined, Base64.NO_WRAP)
    } catch (_: Exception) {
      ""
    }
  }

  fun decrypt(ciphertext: String): String {
    if (ciphertext.isEmpty() || !ciphertext.startsWith(PREFIX)) return ciphertext
    return try {
      val raw = Base64.decode(ciphertext.removePrefix(PREFIX), Base64.NO_WRAP)
      if (raw.size <= 12) return ""
      val iv = raw.copyOfRange(0, 12)
      val ct = raw.copyOfRange(12, raw.size)
      val cipher = Cipher.getInstance(TRANSFORMATION)
      cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(GCM_TAG_BITS, iv))
      String(cipher.doFinal(ct), Charsets.UTF_8)
    } catch (_: Exception) {
      ""
    }
  }

  fun sanitizeInput(value: String, maxLen: Int = 80): String =
    value.replace(Regex("[\\x00-\\x1F\\x7F<>]"), "").trim().take(maxLen)
}
