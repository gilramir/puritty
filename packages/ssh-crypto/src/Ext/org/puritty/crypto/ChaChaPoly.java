package org.puritty.crypto;

import java.util.Arrays;

/**
 * chacha20-poly1305@openssh.com (OpenSSH's PROTOCOL.chacha20poly1305). Java has ChaCha20 and Poly1305 only as
 * RFC 8439 joins them, which this is not. Nothing here branches on a secret, or looks one up.
 */
final class ChaChaPoly {
  private ChaChaPoly() {}
  /** The key's halves: the packet's first, then the length field's. */
  static final int PACKET = 0, LENGTH = 32;

  private static void start(int[] state, byte[] key, int half, int sequence) {
    state[0] = 0x61707865; state[1] = 0x3320646e; state[2] = 0x79622d32; state[3] = 0x6b206574;
    for (int i = 0; i < 8; i++) state[4 + i] = Wire.little(key, half + 4 * i);
    // The block's number is 64 bits, and so is the nonce, the sequence number with its high byte first.
    state[12] = state[13] = state[14] = 0;
    state[15] = Integer.reverseBytes(sequence);
  }

  private static void block(int[] state, int[] x) {
    int a0 = state[0], a1 = state[1], a2 = state[2], a3 = state[3], b0 = state[4], b1 = state[5], b2 = state[6], b3 = state[7];
    int c0 = state[8], c1 = state[9], c2 = state[10], c3 = state[11], d0 = state[12], d1 = state[13], d2 = state[14], d3 = state[15];
    for (int i = 0; i < 10; i++) {
      a0 += b0; d0 = Integer.rotateLeft(d0 ^ a0, 16); c0 += d0; b0 = Integer.rotateLeft(b0 ^ c0, 12); a0 += b0; d0 = Integer.rotateLeft(d0 ^ a0, 8); c0 += d0; b0 = Integer.rotateLeft(b0 ^ c0, 7);
      a1 += b1; d1 = Integer.rotateLeft(d1 ^ a1, 16); c1 += d1; b1 = Integer.rotateLeft(b1 ^ c1, 12); a1 += b1; d1 = Integer.rotateLeft(d1 ^ a1, 8); c1 += d1; b1 = Integer.rotateLeft(b1 ^ c1, 7);
      a2 += b2; d2 = Integer.rotateLeft(d2 ^ a2, 16); c2 += d2; b2 = Integer.rotateLeft(b2 ^ c2, 12); a2 += b2; d2 = Integer.rotateLeft(d2 ^ a2, 8); c2 += d2; b2 = Integer.rotateLeft(b2 ^ c2, 7);
      a3 += b3; d3 = Integer.rotateLeft(d3 ^ a3, 16); c3 += d3; b3 = Integer.rotateLeft(b3 ^ c3, 12); a3 += b3; d3 = Integer.rotateLeft(d3 ^ a3, 8); c3 += d3; b3 = Integer.rotateLeft(b3 ^ c3, 7);
      a0 += b1; d3 = Integer.rotateLeft(d3 ^ a0, 16); c2 += d3; b1 = Integer.rotateLeft(b1 ^ c2, 12); a0 += b1; d3 = Integer.rotateLeft(d3 ^ a0, 8); c2 += d3; b1 = Integer.rotateLeft(b1 ^ c2, 7);
      a1 += b2; d0 = Integer.rotateLeft(d0 ^ a1, 16); c3 += d0; b2 = Integer.rotateLeft(b2 ^ c3, 12); a1 += b2; d0 = Integer.rotateLeft(d0 ^ a1, 8); c3 += d0; b2 = Integer.rotateLeft(b2 ^ c3, 7);
      a2 += b3; d1 = Integer.rotateLeft(d1 ^ a2, 16); c0 += d1; b3 = Integer.rotateLeft(b3 ^ c0, 12); a2 += b3; d1 = Integer.rotateLeft(d1 ^ a2, 8); c0 += d1; b3 = Integer.rotateLeft(b3 ^ c0, 7);
      a3 += b0; d2 = Integer.rotateLeft(d2 ^ a3, 16); c1 += d2; b0 = Integer.rotateLeft(b0 ^ c1, 12); a3 += b0; d2 = Integer.rotateLeft(d2 ^ a3, 8); c1 += d2; b0 = Integer.rotateLeft(b0 ^ c1, 7);
    }
    x[0] = a0 + state[0]; x[1] = a1 + state[1]; x[2] = a2 + state[2]; x[3] = a3 + state[3]; x[4] = b0 + state[4]; x[5] = b1 + state[5]; x[6] = b2 + state[6]; x[7] = b3 + state[7];
    x[8] = c0 + state[8]; x[9] = c1 + state[9]; x[10] = c2 + state[10]; x[11] = c3 + state[11]; x[12] = d0 + state[12]; x[13] = d1 + state[13]; x[14] = d2 + state[14]; x[15] = d3 + state[15];
    if (++state[12] == 0) state[13]++;
  }

  /** The four bytes of a length field, encrypted or decrypted, which are the same. */
  static void length(byte[] key, int sequence, byte[] from, byte[] to) {
    int[] state = new int[16], x = new int[16];
    start(state, key, LENGTH, sequence);
    block(state, x);
    Wire.putLittle(to, 0, Wire.little(from, 0) ^ x[0]);
    Arrays.fill(state, 0); Arrays.fill(x, 0);
  }

  /** What follows the length field, encrypted or decrypted, from one array to the same place in another. */
  static void packet(byte[] key, int sequence, byte[] from, byte[] to, int at, int end) {
    int[] state = new int[16], x = new int[16];
    start(state, key, PACKET, sequence);
    state[12] = 1;
    for (; end - at >= 64; at += 64) {
      block(state, x);
      for (int i = 0; i < 16; i++) Wire.putLittle(to, at + 4 * i, Wire.little(from, at + 4 * i) ^ x[i]);
    }
    if (at < end) {
      block(state, x);
      for (int i = 0; at + i < end; i++) to[at + i] = (byte) (from[at + i] ^ x[i >> 2] >>> 8 * (i & 3));
    }
    Arrays.fill(state, 0); Arrays.fill(x, 0);
  }

  /** The tag of the first count bytes, under the packet's own key: Poly1305 (RFC 8439 section 2.5), in limbs of 26 bits. */
  static byte[] tag(byte[] key, int sequence, byte[] of, int count) {
    int[] state = new int[16], x = new int[16];
    start(state, key, PACKET, sequence);
    block(state, x);
    long r0 = x[0] & 0x3ffffff, r1 = (x[0] >>> 26 | x[1] << 6) & 0x3ffff03, r2 = (x[1] >>> 20 | x[2] << 12) & 0x3ffc0ff, r3 = (x[2] >>> 14 | x[3] << 18) & 0x3f03fff, r4 = x[3] >>> 8 & 0x00fffff;
    long s1 = 5 * r1, s2 = 5 * r2, s3 = 5 * r3, s4 = 5 * r4, h0 = 0, h1 = 0, h2 = 0, h3 = 0, h4 = 0;
    byte[] last = new byte[16];
    for (int at = 0; at < count; at += 16) {
      byte[] b = of;
      int k = at, high = 1 << 24;
      if (count - at < 16) {
        System.arraycopy(of, at, last, 0, count - at);
        last[count - at] = 1;
        b = last; k = 0; high = 0;
      }
      int m0 = Wire.little(b, k), m1 = Wire.little(b, k + 4), m2 = Wire.little(b, k + 8), m3 = Wire.little(b, k + 12);
      h0 += m0 & 0x3ffffff; h1 += (m0 >>> 26 | m1 << 6) & 0x3ffffff; h2 += (m1 >>> 20 | m2 << 12) & 0x3ffffff; h3 += (m2 >>> 14 | m3 << 18) & 0x3ffffff; h4 += m3 >>> 8 | high;
      long d0 = h0 * r0 + h1 * s4 + h2 * s3 + h3 * s2 + h4 * s1;
      long d1 = h0 * r1 + h1 * r0 + h2 * s4 + h3 * s3 + h4 * s2;
      long d2 = h0 * r2 + h1 * r1 + h2 * r0 + h3 * s4 + h4 * s3;
      long d3 = h0 * r3 + h1 * r2 + h2 * r1 + h3 * r0 + h4 * s4;
      long d4 = h0 * r4 + h1 * r3 + h2 * r2 + h3 * r1 + h4 * r0;
      d1 += d0 >>> 26; h0 = d0 & 0x3ffffff;
      d2 += d1 >>> 26; h1 = d1 & 0x3ffffff;
      d3 += d2 >>> 26; h2 = d2 & 0x3ffffff;
      d4 += d3 >>> 26; h3 = d3 & 0x3ffffff;
      h0 += 5 * (d4 >>> 26); h4 = d4 & 0x3ffffff;
      h1 += h0 >>> 26; h0 &= 0x3ffffff;
    }
    // Every carry, then less the prime when that is not below nothing.
    h2 += h1 >>> 26; h1 &= 0x3ffffff;
    h3 += h2 >>> 26; h2 &= 0x3ffffff;
    h4 += h3 >>> 26; h3 &= 0x3ffffff;
    h0 += 5 * (h4 >>> 26); h4 &= 0x3ffffff;
    h1 += h0 >>> 26; h0 &= 0x3ffffff;
    long g0 = h0 + 5, g1 = h1 + (g0 >>> 26), g2 = h2 + (g1 >>> 26), g3 = h3 + (g2 >>> 26), g4 = h4 + (g3 >>> 26) - (1 << 26);
    long less = g4 >> 63;
    h0 = h0 & less | g0 & 0x3ffffff & ~less; h1 = h1 & less | g1 & 0x3ffffff & ~less; h2 = h2 & less | g2 & 0x3ffffff & ~less; h3 = h3 & less | g3 & 0x3ffffff & ~less; h4 = h4 & less | g4 & ~less;
    byte[] tag = new byte[16];
    long f = (h0 | h1 << 26 & 0xffffffffL) + (x[4] & 0xffffffffL);
    Wire.putLittle(tag, 0, (int) f);
    f = (h1 >>> 6 | h2 << 20 & 0xffffffffL) + (x[5] & 0xffffffffL) + (f >>> 32);
    Wire.putLittle(tag, 4, (int) f);
    f = (h2 >>> 12 | h3 << 14 & 0xffffffffL) + (x[6] & 0xffffffffL) + (f >>> 32);
    Wire.putLittle(tag, 8, (int) f);
    f = (h3 >>> 18 | h4 << 8 & 0xffffffffL) + (x[7] & 0xffffffffL) + (f >>> 32);
    Wire.putLittle(tag, 12, (int) f);
    Arrays.fill(state, 0); Arrays.fill(x, 0);
    return tag;
  }
}
