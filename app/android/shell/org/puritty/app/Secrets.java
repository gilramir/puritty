package org.puritty.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyStore;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Remembered passwords and passphrases (docs/android.md AN17): each encrypted with AES-GCM by a key of Android's
 * Keystore, which uses it for this app and never gives it out, and kept in the app's own files by its name. The name
 * is authenticated with it, so that one host's cannot be put in another's place.
 */
final class Secrets {
  private Secrets() {}

  private static final String STORE = "AndroidKeyStore", KEY = "remembered", HOW = "AES/GCM/NoPadding";
  private static final int NONCE = 12, TAG = 128;

  private static SharedPreferences kept(Context context) { return context.getSharedPreferences("secrets", Context.MODE_PRIVATE); }
  private static KeyStore store() throws GeneralSecurityException, java.io.IOException { KeyStore s = KeyStore.getInstance(STORE); s.load(null); return s; }

  /** The secret, or null for none. */
  static String read(Context context, String name) throws GeneralSecurityException, java.io.IOException {
    String sealed = kept(context).getString(name, null);
    if (sealed == null) return null;
    Key key = store().getKey(KEY, null);
    if (key == null) return null;
    byte[] all = Base64.decode(sealed, Base64.NO_WRAP);
    Cipher c = Cipher.getInstance(HOW);
    c.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(TAG, all, 0, NONCE));
    c.updateAAD(name.getBytes(StandardCharsets.UTF_8));
    return new String(c.doFinal(all, NONCE, all.length - NONCE), StandardCharsets.UTF_8);
  }

  static void keep(Context context, String name, String secret) throws GeneralSecurityException, java.io.IOException {
    Key key = store().getKey(KEY, null);
    if (key == null) {
      KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE);
      g.init(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
      key = g.generateKey();
    }
    Cipher c = Cipher.getInstance(HOW);
    c.init(Cipher.ENCRYPT_MODE, key);
    c.updateAAD(name.getBytes(StandardCharsets.UTF_8));
    byte[] nonce = c.getIV(), sealed = c.doFinal(secret.getBytes(StandardCharsets.UTF_8)), all = Arrays.copyOf(nonce, NONCE + sealed.length);
    System.arraycopy(sealed, 0, all, NONCE, sealed.length);
    if (!kept(context).edit().putString(name, Base64.encodeToString(all, Base64.NO_WRAP)).commit()) throw new java.io.IOException("not written");
  }

  static boolean forget(Context context, String name) { return kept(context).contains(name) && kept(context).edit().remove(name).commit(); }
}
