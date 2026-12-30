package org.puritty.crypto.bc.crypto.digests;

import java.security.*;
import org.puritty.crypto.bc.crypto.Digest;

/** puritty's own, not Bouncy Castle's: Java's SHA-512 as the one Ed25519 asks for (docs/android.md AN13). */
public final class SHA512Digest implements Digest {
  private final MessageDigest it;
  public SHA512Digest() {
    try { it = MessageDigest.getInstance("SHA-512"); } catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
  }
  @Override public String getAlgorithmName() { return "SHA-512"; }
  @Override public int getDigestSize() { return 64; }
  @Override public void update(byte in) { it.update(in); }
  @Override public void update(byte[] in, int at, int count) { it.update(in, at, count); }
  @Override public int doFinal(byte[] out, int at) {
    byte[] sum = it.digest();
    System.arraycopy(sum, 0, out, at, 64);
    java.util.Arrays.fill(sum, (byte) 0);
    return 64;
  }
  @Override public void reset() { it.reset(); }
}
