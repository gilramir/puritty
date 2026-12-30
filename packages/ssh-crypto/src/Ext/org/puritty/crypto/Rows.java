package org.puritty.crypto;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.*;
import java.util.Arrays;
import javax.crypto.*;
import javax.crypto.spec.*;
import org.puritty.crypto.bc.math.ec.rfc7748.X25519;
import org.puritty.crypto.bc.math.ec.rfc8032.Ed25519;

/**
 * SshCrypto's pure rows for Java (docs/android.md AN13), as ssh_crypto.c's are for C, and held to the same
 * vectors: Java's own hashes, AES, ECDSA and RSA, Bouncy Castle's X25519 and Ed25519, and ChaChaPoly. Each answers no
 * bytes, or 0, for what it cannot use. Nothing is kept between calls.
 */
public final class Rows {
  private Rows() {}
  private static final byte[] NONE = {};

  static MessageDigest digest(String name) {
    try { return MessageDigest.getInstance(name); } catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
  }

  // HASHES AND MACS

  private static final String[] HASHES = {"SHA-1", "SHA-256", "SHA-384", "SHA-512"}, MACS = {"HmacSHA1", "HmacSHA256", "HmacSHA512"};
  public static byte[] hash(int which, byte[] data) { return digest(HASHES[which]).digest(data); }
  public static byte[] hmac(int which, byte[] key, byte[] data) {
    try {
      Mac mac = Mac.getInstance(MACS[which]);
      // Java has no key of no bytes. A key is filled up with zeros, so one zero is the same key.
      mac.init(new SecretKeySpec(key.length == 0 ? new byte[1] : key, MACS[which]));
      return mac.doFinal(data);
    } catch (GeneralSecurityException e) { throw new IllegalStateException(e); }
  }
  public static int equal(byte[] a, byte[] b) { return a.length == b.length && same(a, b, 0) ? 1 : 0; }
  /** Whether b, from an index on, starts with a, in a time that a's length alone decides. */
  private static boolean same(byte[] a, byte[] b, int at) {
    int differ = 0;
    for (int i = 0; i < a.length; i++) differ |= a[i] ^ b[at + i];
    return differ == 0;
  }

  // KEY EXCHANGE

  public static byte[] x25519Public(byte[] secret) {
    if (secret.length != 32) return NONE;
    byte[] out = new byte[32];
    X25519.scalarMultBase(secret, 0, out, 0);
    return out;
  }
  /** The secret as an mpint, its length first. */
  public static byte[] x25519Shared(byte[] secret, byte[] theirs) {
    if (secret.length != 32 || theirs.length != 32) return NONE;
    byte[] k = new byte[32];
    if (!X25519.calculateAgreement(secret, 0, theirs, 0, k, 0)) return NONE;
    int skip = 0;
    while (k[skip] == 0) skip++;
    Wire.Writer out = new Wire.Writer();
    if (k[skip] < 0) out.u32(33 - skip).u8(0); else out.u32(32 - skip);
    byte[] all = out.raw(k, skip, 32 - skip).done();
    Arrays.fill(k, (byte) 0);
    return all;
  }

  // SIGNATURES

  /** A NIST curve as SSH names it. */
  enum Curve {
    P256("nistp256", "secp256r1", "SHA256withECDSA", 32), P384("nistp384", "secp384r1", "SHA384withECDSA", 48), P521("nistp521", "secp521r1", "SHA512withECDSA", 66);
    final String name, type, signature;
    /** A coordinate's length in bytes. */
    final int field;
    final ECParameterSpec spec;
    Curve(String name, String java, String signature, int field) {
      this.name = name; this.type = "ecdsa-sha2-" + name; this.signature = signature; this.field = field;
      try {
        AlgorithmParameters p = AlgorithmParameters.getInstance("EC");
        p.init(new ECGenParameterSpec(java));
        spec = p.getParameterSpec(ECParameterSpec.class);
      } catch (GeneralSecurityException e) { throw new IllegalStateException(e); }
    }
    static Curve of(String type) {
      for (Curve each : values()) if (each.type.equals(type)) return each;
      return null;
    }
    boolean scalar(BigInteger v) { return v.signum() > 0 && v.compareTo(spec.getOrder()) < 0; }
    /** Four and the two coordinates, of a point that is on the curve. */
    PublicKey point(byte[] b) throws Wire.Bad {
      if (b.length != 1 + 2 * field || b[0] != 4) throw new Wire.Bad();
      BigInteger x = new BigInteger(1, Arrays.copyOfRange(b, 1, 1 + field)), y = new BigInteger(1, Arrays.copyOfRange(b, 1 + field, b.length));
      EllipticCurve c = spec.getCurve();
      BigInteger p = ((ECFieldFp) c.getField()).getP();
      if (x.compareTo(p) >= 0 || y.compareTo(p) >= 0 || !y.multiply(y).mod(p).equals(x.multiply(x).add(c.getA()).multiply(x).add(c.getB()).mod(p))) throw new Wire.Bad();
      try { return KeyFactory.getInstance("EC").generatePublic(new ECPublicKeySpec(new ECPoint(x, y), spec)); } catch (GeneralSecurityException e) { throw new Wire.Bad(); }
    }
  }

  public static int verify(byte[] algorithm, byte[] key, byte[] signature, byte[] data) {
    String name = new String(algorithm, StandardCharsets.ISO_8859_1);
    try {
      boolean rsa = name.equals("rsa-sha2-256") || name.equals("rsa-sha2-512");
      Curve curve = name.equals(Curve.P521.type) ? null : Curve.of(name);
      if (!rsa && curve == null && !name.equals("ssh-ed25519")) return -1;
      Wire.Reader k = new Wire.Reader(key), s = new Wire.Reader(signature);
      if (!k.text().equals(rsa ? "ssh-rsa" : name) || !s.text().equals(name)) return 0;
      boolean good = rsa ? rsaVerifies(k, s, name, data) : curve != null ? curveVerifies(curve, k, s, data) : edVerifies(k, s, data);
      return good ? 1 : 0;
    } catch (Wire.Bad e) { return 0; }
  }
  private static boolean edVerifies(Wire.Reader k, Wire.Reader s, byte[] data) throws Wire.Bad {
    byte[] point = k.string(), it = s.string();
    return k.done() && s.done() && point.length == 32 && it.length == 64 && Ed25519.verify(it, 0, point, 0, data, 0, data.length);
  }
  private static boolean curveVerifies(Curve curve, Wire.Reader k, Wire.Reader s, byte[] data) throws Wire.Bad {
    String named = k.text();
    byte[] point = k.string(), both = s.string();
    if (!k.done() || !s.done() || !named.equals(curve.name)) return false;
    Wire.Reader in = new Wire.Reader(both);
    BigInteger r = in.mpint(), t = in.mpint();
    if (!in.done() || !curve.scalar(r) || !curve.scalar(t)) return false;
    try {
      Signature it = Signature.getInstance(curve.signature);
      it.initVerify(curve.point(point));
      it.update(data);
      return it.verify(der(r, t));
    } catch (GeneralSecurityException e) { return false; }
  }
  /** Java's form of an ECDSA signature: a DER sequence of two integers. */
  private static byte[] der(BigInteger r, BigInteger s) {
    byte[] a = r.toByteArray(), b = s.toByteArray();
    int n = 4 + a.length + b.length;
    Wire.Writer out = new Wire.Writer().u8(0x30);
    if (n > 127) out.u8(0x81);
    return out.u8(n).u8(2).u8(a.length).raw(a).u8(2).u8(b.length).raw(b).done();
  }
  /** And back, as SSH has it. */
  static byte[] undo(byte[] der) {
    int at = der[1] < 0 ? 3 : 2, n = der[at + 1];
    BigInteger r = new BigInteger(Arrays.copyOfRange(der, at + 2, at + 2 + n));
    at += 2 + n;
    return new Wire.Writer().mpint(r).mpint(new BigInteger(Arrays.copyOfRange(der, at + 2, at + 2 + der[at + 1]))).done();
  }

  // What RFC 8017 section 9.2 puts before a hash.
  private static final byte[] SHA256 = {0x30, 0x31, 0x30, 0x0d, 0x06, 0x09, 0x60, (byte) 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01, 0x05, 0x00, 0x04, 0x20};
  private static final byte[] SHA512 = {0x30, 0x51, 0x30, 0x0d, 0x06, 0x09, 0x60, (byte) 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x03, 0x05, 0x00, 0x04, 0x40};
  /** All of it public, so in plain arithmetic, which no provider's own limits change. The whole block is compared. */
  private static boolean rsaVerifies(Wire.Reader k, Wire.Reader s, String name, byte[] data) throws Wire.Bad {
    BigInteger e = k.mpint(), n = k.mpint();
    byte[] it = s.string();
    if (!k.done() || !s.done()) return false;
    int size = (n.bitLength() + 7) / 8;
    // 1,024 to 16,384 bits, as OpenSSH takes.
    if (n.bitLength() < 1024 || n.bitLength() > 16384 || !n.testBit(0) || e.signum() == 0 || e.bitLength() > 64 || it.length == 0 || it.length > size) return false;
    BigInteger v = new BigInteger(1, it);
    if (v.compareTo(n) >= 0) return false;
    boolean longer = name.equals("rsa-sha2-512");
    byte[] prefix = longer ? SHA512 : SHA256, sum = digest(longer ? "SHA-512" : "SHA-256").digest(data), block = new byte[size];
    Arrays.fill(block, (byte) 0xff);
    block[0] = 0;
    block[1] = 1;
    System.arraycopy(sum, 0, block, size - sum.length, sum.length);
    System.arraycopy(prefix, 0, block, size - sum.length - prefix.length, prefix.length);
    block[size - sum.length - prefix.length - 1] = 0;
    return v.modPow(e, n).equals(new BigInteger(1, block));
  }

  // PACKETS

  private static final int[] KEYS = {64, 16, 32};
  public static int tagLength(int which) { return 16; }
  public static int blockSize(int which) { return which == 0 ? 8 : 16; }
  private static boolean usable(int which, byte[] key, byte[] iv, int count) {
    return key.length == KEYS[which] && (which == 0 || iv.length == 12 && count % 16 == 0);
  }
  /** AES-GCM for the packet that is count packets after the keys were taken. */
  private static Cipher gcm(int mode, byte[] key, byte[] iv, int count) throws GeneralSecurityException {
    byte[] nonce = iv.clone();
    long more = count & 0xffffffffL;
    for (int i = 11; i >= 4; i--) { more += nonce[i] & 255; nonce[i] = (byte) more; more >>>= 8; }
    Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
    c.init(mode, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
    return c;
  }
  public static byte[] seal(int which, byte[] key, byte[] iv, int sequence, int count, byte[] packet) {
    int n = packet.length;
    if (n < 8 || !usable(which, key, iv, n - 4)) return NONE;
    byte[] out = new byte[n + 16];
    if (which == 0) {
      ChaChaPoly.length(key, sequence, packet, out);
      ChaChaPoly.packet(key, sequence, packet, out, 4, n);
      System.arraycopy(ChaChaPoly.tag(key, sequence, out, n), 0, out, n, 16);
      return out;
    }
    try {
      Cipher c = gcm(Cipher.ENCRYPT_MODE, key, iv, count);
      c.updateAAD(packet, 0, 4);
      System.arraycopy(packet, 0, out, 0, 4);
      c.doFinal(packet, 4, n - 4, out, 4);
      return out;
    } catch (GeneralSecurityException e) { throw new IllegalStateException(e); }
  }
  public static int openLength(int which, byte[] key, int sequence, byte[] first) {
    if (first.length != 4) return -1;
    if (which != 0) return Math.max(-1, Wire.big(first, 0));
    if (key.length != KEYS[0]) return -1;
    byte[] clear = new byte[4];
    ChaChaPoly.length(key, sequence, first, clear);
    return Math.max(-1, Wire.big(clear, 0));
  }
  public static byte[] open(int which, byte[] key, byte[] iv, int sequence, int count, byte[] sealed) {
    int n = sealed.length - 16;
    if (n < 8 || !usable(which, key, iv, n - 4)) return NONE;
    if (which == 0) {
      // The tag before anything is decrypted.
      if (!same(ChaChaPoly.tag(key, sequence, sealed, n), sealed, n)) return NONE;
      byte[] out = new byte[n];
      ChaChaPoly.length(key, sequence, sealed, out);
      ChaChaPoly.packet(key, sequence, sealed, out, 4, n);
      return out;
    }
    try {
      Cipher c = gcm(Cipher.DECRYPT_MODE, key, iv, count);
      c.updateAAD(sealed, 0, 4);
      byte[] rest = c.doFinal(sealed, 4, n + 12), out = new byte[n];
      System.arraycopy(sealed, 0, out, 0, 4);
      System.arraycopy(rest, 0, out, 4, n - 4);
      Arrays.fill(rest, (byte) 0);
      return out;
    } catch (AEADBadTagException e) { return NONE; }
    catch (GeneralSecurityException e) { throw new IllegalStateException(e); }
  }

  // KEY FILES

  public static byte[] aesCtr(byte[] key, byte[] iv, byte[] data) {
    if (key.length != 16 && key.length != 32 || iv.length != 16 || data.length % 16 != 0) return NONE;
    return ctr(key, iv, data);
  }
  static byte[] ctr(byte[] key, byte[] iv, byte[] data) {
    try {
      Cipher c = Cipher.getInstance("AES/CTR/NoPadding");
      c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new IvParameterSpec(iv));
      byte[] out = c.doFinal(data);
      return out == null ? NONE : out;
    } catch (GeneralSecurityException e) { throw new IllegalStateException(e); }
  }
  public static byte[] bcryptPbkdf(byte[] passphrase, byte[] salt, int rounds, int length) {
    if (rounds < 1 || rounds > 64 || length < 1 || length > 1024 || salt.length == 0) return NONE;
    return BcryptPbkdf.derive(passphrase, salt, rounds, length);
  }
}
