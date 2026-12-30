package org.puritty.crypto;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** SSH's own encoding (RFC 4251 section 5), read and written. */
final class Wire {
  /** What was read is not what was asked for. */
  static final class Bad extends Exception {
    private static final long serialVersionUID = 1;
    Bad() { super(null, null, false, false); }
  }

  /** Reads, each answering a copy. */
  static final class Reader {
    private final byte[] from;
    private int at;
    private final int end;
    Reader(byte[] from) { this(from, 0); }
    Reader(byte[] from, int at) { this.from = from; this.at = at; this.end = from.length; }
    int at() { return at; }
    boolean done() { return at == end; }
    byte[] bytes(int n) throws Bad {
      if (n < 0 || n > end - at) throw new Bad();
      at += n;
      return Arrays.copyOfRange(from, at - n, at);
    }
    int u32() throws Bad {
      if (end - at < 4) throw new Bad();
      at += 4;
      return big(from, at - 4);
    }
    /** A length over 2^31 is negative, and refused. */
    byte[] string() throws Bad { return bytes(u32()); }
    String text() throws Bad { return new String(string(), StandardCharsets.ISO_8859_1); }
    /** One not negative, which no number here is. */
    BigInteger mpint() throws Bad {
      byte[] b = string();
      if (b.length > 0 && b[0] < 0) throw new Bad();
      return b.length == 0 ? BigInteger.ZERO : new BigInteger(b);
    }
  }

  /** Writes. What it outgrows is cleared, since a secret may be in it. */
  static final class Writer {
    private byte[] to = new byte[256];
    private int n;
    private void room(int more) {
      if (more <= to.length - n) return;
      byte[] old = to;
      to = Arrays.copyOf(old, Math.max(n + more, 2 * n));
      Arrays.fill(old, (byte) 0);
    }
    Writer raw(byte[] b) { return raw(b, 0, b.length); }
    Writer raw(byte[] b, int at, int count) { room(count); System.arraycopy(b, at, to, n, count); n += count; return this; }
    Writer u8(int v) { room(1); to[n++] = (byte) v; return this; }
    Writer u32(int v) { room(4); putBig(to, n, v); n += 4; return this; }
    Writer string(byte[] b) { return u32(b.length).raw(b); }
    Writer text(String s) { return string(s.getBytes(StandardCharsets.ISO_8859_1)); }
    Writer mpint(BigInteger v) { return v.signum() == 0 ? u32(0) : string(v.toByteArray()); }
    byte[] done() {
      byte[] out = Arrays.copyOf(to, n);
      Arrays.fill(to, (byte) 0);
      return out;
    }
  }

  static int big(byte[] b, int at) { return (b[at] & 255) << 24 | (b[at + 1] & 255) << 16 | (b[at + 2] & 255) << 8 | b[at + 3] & 255; }
  static void putBig(byte[] b, int at, int v) { b[at] = (byte) (v >> 24); b[at + 1] = (byte) (v >> 16); b[at + 2] = (byte) (v >> 8); b[at + 3] = (byte) v; }
  static int little(byte[] b, int at) { return b[at] & 255 | (b[at + 1] & 255) << 8 | (b[at + 2] & 255) << 16 | (b[at + 3] & 255) << 24; }
  static void putLittle(byte[] b, int at, int v) { b[at] = (byte) v; b[at + 1] = (byte) (v >> 8); b[at + 2] = (byte) (v >> 16); b[at + 3] = (byte) (v >> 24); }

  private Wire() {}
}
