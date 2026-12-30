package org.puritty.crypto;

import geng.Task;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.*;
import java.util.Arrays;
import org.puritty.crypto.bc.math.ec.rfc8032.Ed25519;

/**
 * SshCrypto's private keys for Java (docs/android.md AN13), as ssh_crypto_keys.c's are for C: an OpenSSH key
 * file read and decrypted, and signatures by it, both on a thread. The key never becomes a Geng value.
 * What is kept is the file's own bytes for it, which forget clears. Java's numbers cannot be cleared and its
 * collector moves what it keeps, so copies may stay in memory until something is written over them.
 */
public final class Keys {
  private Keys() {}

  // SshCrypto.KeyProblem's constructors.
  private static final int NOT_A_KEY_FILE = 1, WRONG_PASSPHRASE = 2, UNSUPPORTED_ENCRYPTION = 3, UNSUPPORTED_KEY = 4, MALFORMED = 5, FORGOTTEN = 6;
  private static final class Problem extends Exception {
    private static final long serialVersionUID = 1;
    final int code;
    Problem(int code) { super(null, null, false, false); this.code = code; }
  }

  // THE FILE

  private static final String BEGIN = "-----BEGIN OPENSSH PRIVATE KEY-----", END = "-----END OPENSSH PRIVATE KEY-----";
  private static final byte[] MAGIC = "openssh-key-v1\0".getBytes(StandardCharsets.US_ASCII);
  private static int find(byte[] in, String what, int from) {
    for (int at = from; at <= in.length - what.length(); at++) {
      int k = 0;
      while (k < what.length() && in[at + k] == what.charAt(k)) k++;
      if (k == what.length()) return at;
    }
    return -1;
  }
  private static int digit(int c) {
    return c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52 : c == '+' ? 62 : c == '/' ? 63 : -1;
  }
  /** What is between the armor's lines. No String is made of it, since one cannot be cleared. */
  private static byte[] dearmor(byte[] text) throws Problem {
    int from = find(text, BEGIN, 0), to = from < 0 ? -1 : find(text, END, from + BEGIN.length());
    if (to < 0) throw new Problem(NOT_A_KEY_FILE);
    Wire.Writer out = new Wire.Writer();
    int held = 0, bits = 0;
    for (int at = from + BEGIN.length(); at < to; at++) {
      int c = text[at];
      if (c == '=' || c == '\r' || c == '\n' || c == ' ' || c == '\t') continue;
      int d = digit(c);
      if (d < 0) { out.done(); throw new Problem(NOT_A_KEY_FILE); }
      held = held << 6 | d;
      if ((bits += 6) >= 8) out.u8(held >> (bits -= 8));
    }
    return out.done();
  }

  /** The file's outer parts (OpenSSH's PROTOCOL.key). */
  private static final class KeyFile {
    final boolean encrypted;
    byte[] salt;
    int rounds;
    final byte[] publicBlob, section;
    KeyFile(byte[] text) throws Problem {
      byte[] all = dearmor(text);
      try {
        if (all.length < MAGIC.length || !Arrays.equals(Arrays.copyOf(all, MAGIC.length), MAGIC)) throw new Problem(NOT_A_KEY_FILE);
        Wire.Reader in = new Wire.Reader(all, MAGIC.length);
        String cipher = in.text(), kdf = in.text();
        byte[] options = in.string();
        int count = in.u32();
        publicBlob = in.string();
        section = in.string();
        if (count != 1) throw new Problem(UNSUPPORTED_KEY);
        if (kdf.equals("bcrypt")) {
          Wire.Reader o = new Wire.Reader(options);
          salt = o.string();
          rounds = o.u32();
          if (salt.length == 0 || rounds <= 0 || rounds > 1000000) throw new Problem(MALFORMED);
        } else if (!kdf.equals("none")) {
          throw new Problem(UNSUPPORTED_ENCRYPTION);
        }
        encrypted = !cipher.equals("none");
        if (!encrypted && salt != null) throw new Problem(MALFORMED);
        if (encrypted && !cipher.equals("aes256-ctr")) throw new Problem(UNSUPPORTED_ENCRYPTION);
        if (encrypted && (salt == null || section.length % 16 != 0)) throw new Problem(MALFORMED);
      } catch (Wire.Bad e) {
        throw new Problem(MALFORMED);
      } finally {
        Arrays.fill(all, (byte) 0);
      }
    }
  }
  private static boolean known(String type) { return type.equals("ssh-ed25519") || type.equals("ssh-rsa") || Rows.Curve.of(type) != null; }

  public static byte[] keyFileInfo(byte[] text) {
    try {
      KeyFile file = new KeyFile(text);
      Arrays.fill(file.section, (byte) 0);
      if (!known(new Wire.Reader(file.publicBlob).text())) return new byte[0];
      return new Wire.Writer().u8(file.encrypted ? 1 : 0).raw(file.publicBlob).done();
    } catch (Problem | Wire.Bad e) { return new byte[0]; }
  }

  // A KEY

  /** The fields are the program's thread's; `secret` is what the file has after the type, which a signature's thread reads while it is busy. */
  private static final class Key {
    final String type;
    final byte[] publicBlob;
    byte[] secret;
    int busy;
    boolean forgotten;
    Key(String type, byte[] publicBlob, byte[] secret) { this.type = type; this.publicBlob = publicBlob; this.secret = secret; }
    void clear() { if (secret != null) Arrays.fill(secret, (byte) 0); secret = null; }
    void release() { if (forgotten && busy == 0) clear(); }
  }

  /** The key that the decrypted section holds, held to its own public half as far as native's is. */
  private static Key read(String type, byte[] secret) throws Wire.Bad, Problem {
    Wire.Reader in = new Wire.Reader(secret);
    Wire.Writer blob = new Wire.Writer().text(type);
    Rows.Curve curve = Rows.Curve.of(type);
    if (curve != null) {
      in.string();
      byte[] point = in.string();
      curve.point(point);
      if (!curve.scalar(in.mpint())) throw new Wire.Bad();
      blob.text(curve.name).string(point);
    } else if (type.equals("ssh-rsa")) {
      Rsa it = new Rsa(in);
      it.check();
      blob.mpint(it.e).mpint(it.n);
    } else {
      byte[] point = in.string(), both = in.string(), made = new byte[32];
      if (point.length != 32 || both.length != 64) throw new Wire.Bad();
      Ed25519.generatePublicKey(both, 0, made, 0);
      boolean agrees = Arrays.equals(made, point) && Arrays.equals(Arrays.copyOfRange(both, 32, 64), point);
      Arrays.fill(both, (byte) 0);
      if (!agrees) throw new Wire.Bad();
      blob.string(point);
    }
    return new Key(type, blob.done(), secret);
  }

  private static final class Rsa {
    final BigInteger n, e, d, inverse, p, q;
    Rsa(Wire.Reader in) throws Wire.Bad { n = in.mpint(); e = in.mpint(); d = in.mpint(); inverse = in.mpint(); p = in.mpint(); q = in.mpint(); }
    void check() throws Wire.Bad, Problem {
      BigInteger one = BigInteger.ONE;
      if (p.compareTo(one) <= 0 || q.compareTo(one) <= 0 || !p.multiply(q).equals(n)) throw new Wire.Bad();
      BigInteger product = e.multiply(d);
      if (!product.mod(p.subtract(one)).equals(one) || !product.mod(q.subtract(one)).equals(one) || !inverse.multiply(q).mod(p).equals(one)) throw new Wire.Bad();
      // Java signs with none shorter that has room for a SHA-512, and no server takes one.
      if (n.bitLength() < 1024 || n.bitLength() > 16384) throw new Problem(UNSUPPORTED_KEY);
    }
    PrivateKey key() throws GeneralSecurityException {
      BigInteger one = BigInteger.ONE;
      return KeyFactory.getInstance("RSA").generatePrivate(new RSAPrivateCrtKeySpec(n, e, d, p, q, d.mod(p.subtract(one)), d.mod(q.subtract(one)), inverse));
    }
  }

  private static Key load(KeyFile file, byte[] passphrase) throws Problem {
    byte[] plain = file.section;
    if (file.encrypted) {
      byte[] both = BcryptPbkdf.derive(passphrase, file.salt, file.rounds, 48), key = Arrays.copyOf(both, 32);
      plain = Rows.ctr(key, Arrays.copyOfRange(both, 32, 48), file.section);
      Arrays.fill(both, (byte) 0); Arrays.fill(key, (byte) 0);
    }
    Arrays.fill(passphrase, (byte) 0);
    byte[] secret = null;
    try {
      Wire.Reader in = new Wire.Reader(plain);
      if (plain.length < 8 || in.u32() != in.u32()) throw new Problem(file.encrypted ? WRONG_PASSPHRASE : MALFORMED);
      String type = in.text();
      if (!known(type)) throw new Problem(UNSUPPORTED_KEY);
      secret = Arrays.copyOfRange(plain, in.at(), plain.length);
      Key key = read(type, secret);
      secret = null;
      return key;
    } catch (Wire.Bad e) {
      throw new Problem(MALFORMED);
    } finally {
      Arrays.fill(plain, (byte) 0);
      if (secret != null) Arrays.fill(secret, (byte) 0);
    }
  }

  public static Task loadKey(byte[] text, byte[] passphrase) {
    return Task.binding(wait -> {
      KeyFile file;
      try { file = new KeyFile(text); } catch (Problem e) { wait.fail(e.code); return null; }
      byte[] own = passphrase.clone();
      boolean[] canceled = {false};
      Task.Post post = Task.start(() -> {
        Key key = null;
        int problem = 0;
        try { key = load(file, own); } catch (Problem e) { problem = e.code; }
        Key made = key;
        int why = problem;
        return () -> {
          if (canceled[0]) { if (made != null) made.clear(); }
          else if (made == null) wait.fail(why);
          else wait.succeed(made);
        };
      });
      return () -> { canceled[0] = true; post.quiet(true); return null; };
    });
  }
  public static Task keyPublicBlob(Object handle) {
    return Task.binding(wait -> {
      Key key = (Key) handle;
      if (key.forgotten || key.secret == null) wait.fail(FORGOTTEN); else wait.succeed(key.publicBlob);
      return null;
    });
  }
  public static Task forgetKey(Object handle) {
    return Task.binding(wait -> {
      Key key = (Key) handle;
      key.forgotten = true;
      key.release();
      wait.succeed(null);
      return null;
    });
  }

  // SIGNING

  private static byte[] signature(String type, byte[] secret, String algorithm, byte[] data) {
    try {
      Wire.Reader in = new Wire.Reader(secret);
      Rows.Curve curve = Rows.Curve.of(type);
      if (curve != null) {
        in.string();
        in.string();
        Signature it = Signature.getInstance(curve.signature);
        it.initSign(KeyFactory.getInstance("EC").generatePrivate(new ECPrivateKeySpec(in.mpint(), curve.spec)));
        it.update(data);
        return new Wire.Writer().text(type).string(Rows.undo(it.sign())).done();
      }
      if (type.equals("ssh-rsa")) {
        boolean longer = algorithm.equals("rsa-sha2-512"), shorter = algorithm.equals("rsa-sha2-256");
        Signature it = Signature.getInstance(longer ? "SHA512withRSA" : shorter ? "SHA256withRSA" : "SHA1withRSA");
        it.initSign(new Rsa(in).key());
        it.update(data);
        return new Wire.Writer().text(longer || shorter ? algorithm : type).string(it.sign()).done();
      }
      byte[] point = in.string(), both = in.string(), out = new byte[64];
      Ed25519.sign(both, 0, point, 0, data, 0, data.length, out, 0);
      Arrays.fill(both, (byte) 0);
      return new Wire.Writer().text(type).string(out).done();
    } catch (Wire.Bad | GeneralSecurityException e) {
      // The key was read once already, and its type is one that Java has.
      throw new IllegalStateException("ssh-crypto: " + type + " could not sign", e);
    }
  }
  private static Task sign(Object handle, byte[] algorithm, byte[] data, boolean once) {
    return Task.binding(wait -> {
      Key key = (Key) handle;
      if (key.forgotten || key.secret == null) { wait.fail(FORGOTTEN); return null; }
      byte[] secret = key.secret;
      String named = new String(algorithm, StandardCharsets.ISO_8859_1);
      boolean[] canceled = {false};
      key.busy++;
      Task.Post post = Task.start(() -> {
        byte[] made = signature(key.type, secret, named, data);
        return () -> {
          // The key is as it will be before the answer is handed on.
          key.busy--;
          if (once && key.busy == 0) key.clear();
          key.release();
          if (!canceled[0]) wait.succeed(made);
        };
      });
      return () -> { canceled[0] = true; post.quiet(true); return null; };
    });
  }
  public static Task signKey(Object handle, byte[] algorithm, byte[] data) { return sign(handle, algorithm, data, false); }
  public static Task signOnce(Object handle, byte[] algorithm, byte[] data) { return sign(handle, algorithm, data, true); }

  /**
   * No agent is reached from Java. Android has none, and Java alone cannot ask whose a socket is, which is
   * asked before a private key is sent to one. It is SshCrypto.AgentProblem's Unreachable.
   */
  public static Task addToAgent(Object handle, int pipe, byte[] path, byte[] comment) {
    Key key = (Key) handle;
    return Task.fail(key.forgotten || key.secret == null ? 3 : 1);
  }
}
