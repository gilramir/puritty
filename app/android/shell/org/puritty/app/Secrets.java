package org.puritty.app;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.io.File;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Remembered passwords and passphrases (docs/android.md AN17): each encrypted with AES-GCM by a key of Android's
 * Keystore, which uses it for this app and never gives it out, and kept in a file of its own, since each window is
 * a process. Its name is authenticated with it, so that one host's cannot be put in another's place.
 */
final class Secrets {
  private Secrets() {}

  private static final String STORE = "AndroidKeyStore", KEY = "remembered", HOW = "AES/GCM/NoPadding";
  private static final int NONCE = 12, TAG = 128;

  /** A name may be longer than a file's, and has what one may not. */
  private static File file(Context context, String name) throws GeneralSecurityException {
    StringBuilder hex = new StringBuilder();
    for (byte b : MessageDigest.getInstance("SHA-256").digest(name.getBytes(StandardCharsets.UTF_8))) hex.append(String.format("%02x", b));
    return new File(context.getDir("secrets", Context.MODE_PRIVATE), hex.toString());
  }
  private static KeyStore store() throws GeneralSecurityException, IOException { KeyStore s = KeyStore.getInstance(STORE); s.load(null); return s; }

  /** The secret, or null for none. */
  static String read(Context context, String name) throws GeneralSecurityException, IOException {
    File file = file(context, name);
    if (!file.exists()) return null;
    Key key = store().getKey(KEY, null);
    if (key == null) return null;
    byte[] all = Files.readAllBytes(file.toPath());
    Cipher c = Cipher.getInstance(HOW);
    c.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(TAG, all, 0, NONCE));
    c.updateAAD(name.getBytes(StandardCharsets.UTF_8));
    return new String(c.doFinal(all, NONCE, all.length - NONCE), StandardCharsets.UTF_8);
  }

  /** A new key, in place of any other. */
  private static Key made() throws GeneralSecurityException {
    KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE);
    g.init(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
    return g.generateKey();
  }

  static void keep(Context context, String name, String secret) throws GeneralSecurityException, IOException {
    Key key;
    // One window at a time, or two could each make the key, and the first one's secrets be lost.
    try (FileChannel turn = FileChannel.open(new File(context.getFilesDir(), "secrets.turn").toPath(), StandardOpenOption.WRITE, StandardOpenOption.CREATE)) {
      turn.lock();
      key = store().getKey(KEY, null);
      if (key == null) key = made();
    }
    Cipher c = Cipher.getInstance(HOW);
    c.init(Cipher.ENCRYPT_MODE, key);
    c.updateAAD(name.getBytes(StandardCharsets.UTF_8));
    byte[] nonce = c.getIV(), sealed = c.doFinal(secret.getBytes(StandardCharsets.UTF_8)), all = Arrays.copyOf(nonce, NONCE + sealed.length);
    System.arraycopy(sealed, 0, all, NONCE, sealed.length);
    File file = file(context, name), written = File.createTempFile("new", null, file.getParentFile());
    Files.write(written.toPath(), all);
    Files.move(written.toPath(), file.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
  }

  static boolean forget(Context context, String name) throws GeneralSecurityException { return file(context, name).delete(); }
}
