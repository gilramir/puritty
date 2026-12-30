package org.puritty.crypto;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;

/**
 * OpenSSH's bcrypt_pbkdf, which a key file's passphrase goes through. As any Blowfish it looks things up by
 * its key, so a program that shares the processor's cache could learn of the passphrase, as with OpenSSH's own.
 */
final class BcryptPbkdf {
  private BcryptPbkdf() {}

  /** Blowfish begins as the fraction of pi: 18 words, then four tables of 256. */
  private static final class Pi {
    static final int[] WORDS = words();
    private static int[] words() {
      int count = 18 + 1024, spare = 64, bits = 32 * count + spare;
      // Machin's formula.
      BigInteger pi = arctan(5, bits).shiftLeft(4).subtract(arctan(239, bits).shiftLeft(2));
      BigInteger fraction = pi.subtract(BigInteger.valueOf(3).shiftLeft(bits)).shiftRight(spare);
      byte[] b = fraction.toByteArray();
      byte[] all = new byte[4 * count];
      int n = Math.min(b.length, all.length);
      System.arraycopy(b, b.length - n, all, all.length - n, n);
      int[] words = new int[count];
      for (int i = 0; i < count; i++) words[i] = Wire.big(all, 4 * i);
      return words;
    }
    private static BigInteger arctan(int of, int bits) {
      BigInteger square = BigInteger.valueOf((long) of * of), power = BigInteger.ONE.shiftLeft(bits).divide(BigInteger.valueOf(of)), sum = power;
      for (int k = 3; power.signum() != 0; k += 2) {
        power = power.divide(square);
        BigInteger term = power.divide(BigInteger.valueOf(k));
        sum = (k & 2) != 0 ? sum.subtract(term) : sum.add(term);
      }
      return sum;
    }
  }

  private static final int[] TEXT = new int[8];
  static {
    byte[] b = "OxychromaticBlowfishSwatDynamite".getBytes(StandardCharsets.US_ASCII);
    for (int i = 0; i < 8; i++) TEXT[i] = Wire.big(b, 4 * i);
  }

  /** Two words encrypted in place. The tables follow the 18 words in one array. */
  private static void encrypt(int[] s, int[] w, int at) {
    int l = w[at] ^ s[0], r = w[at + 1];
    for (int i = 1; i <= 16; i += 2) {
      r ^= (s[18 + (l >>> 24)] + s[274 + (l >>> 16 & 255)] ^ s[530 + (l >>> 8 & 255)]) + s[786 + (l & 255)] ^ s[i];
      l ^= (s[18 + (r >>> 24)] + s[274 + (r >>> 16 & 255)] ^ s[530 + (r >>> 8 & 255)]) + s[786 + (r & 255)] ^ s[i + 1];
    }
    w[at] = r ^ s[17];
    w[at + 1] = l;
  }

  /** Blowfish's key schedule, with bcrypt's salt or none. Both are 16 words. */
  private static void expand(int[] s, int[] key, int[] salt) {
    for (int i = 0; i < 18; i++) s[i] ^= key[i & 15];
    int[] w = new int[2];
    for (int i = 0; i < s.length; i += 2) {
      if (salt != null) { w[0] ^= salt[i & 15]; w[1] ^= salt[i + 1 & 15]; }
      encrypt(s, w, 0);
      s[i] = w[0];
      s[i + 1] = w[1];
    }
  }

  private static byte[] hash(byte[] pass, byte[] salt) {
    int[] p = new int[16], q = new int[16], s = Pi.WORDS.clone(), text = TEXT.clone();
    for (int i = 0; i < 16; i++) { p[i] = Wire.big(pass, 4 * i); q[i] = Wire.big(salt, 4 * i); }
    expand(s, p, q);
    for (int i = 0; i < 64; i++) { expand(s, q, null); expand(s, p, null); }
    for (int i = 0; i < 64; i++) for (int k = 0; k < 8; k += 2) encrypt(s, text, k);
    byte[] out = new byte[32];
    for (int i = 0; i < 8; i++) Wire.putLittle(out, 4 * i, text[i]);
    Arrays.fill(p, 0); Arrays.fill(q, 0); Arrays.fill(s, 0); Arrays.fill(text, 0);
    return out;
  }

  static byte[] derive(byte[] passphrase, byte[] salt, int rounds, int length) {
    MessageDigest sha = Rows.digest("SHA-512");
    byte[] pass = sha.digest(passphrase), out = new byte[length];
    int blocks = (length + 31) / 32;
    for (int block = 1; block <= blocks; block++) {
      sha.update(salt);
      byte[] number = new byte[4];
      Wire.putBig(number, 0, block);
      byte[] step = hash(pass, sha.digest(number)), sum = step.clone();
      for (int i = 1; i < rounds; i++) {
        byte[] next = hash(pass, sha.digest(step));
        Arrays.fill(step, (byte) 0);
        step = next;
        for (int k = 0; k < 32; k++) sum[k] ^= step[k];
      }
      // A block's bytes are spread over the whole answer.
      for (int k = 0; k < 32 && k * blocks + block - 1 < length; k++) out[k * blocks + block - 1] = sum[k];
      Arrays.fill(step, (byte) 0); Arrays.fill(sum, (byte) 0);
    }
    Arrays.fill(pass, (byte) 0);
    return out;
  }
}
