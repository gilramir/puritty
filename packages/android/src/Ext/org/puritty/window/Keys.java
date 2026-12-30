package org.puritty.window;

/**
 * An Android key as Window's Key event has one: an X keycode, a keysym and Ghostty's modifier bits
 * (packages/x11's comment). A key's code is Linux's own where the event has it, which is X's less 8.
 */
public final class Keys {
  private Keys() {}

  // android.view.KeyEvent's meta state, whose numbers are its public constants.
  private static final int SHIFT = 0x1, ALT = 0x2, ALT_RIGHT = 0x20, SHIFT_RIGHT = 0x80, CTRL = 0x1000, CTRL_RIGHT = 0x4000, META = 0x10000, META_RIGHT = 0x40000, CAPS = 0x100000, NUM = 0x200000;

  /** `level3`: whether the right Alt is held as AltGr, which is then no modifier. */
  public static int mods(int meta, boolean level3) {
    if (level3) { meta &= ~ALT_RIGHT; if ((meta & 0x10) == 0) meta &= ~ALT; }
    int m = ((meta & SHIFT) != 0 ? 1 : 0) | ((meta & CTRL) != 0 ? 2 : 0) | ((meta & ALT) != 0 ? 4 : 0) | ((meta & META) != 0 ? 8 : 0) | ((meta & CAPS) != 0 ? 16 : 0) | ((meta & NUM) != 0 ? 32 : 0);
    return m | ((meta & SHIFT_RIGHT) != 0 ? 64 : 0) | ((meta & CTRL_RIGHT) != 0 ? 128 : 0) | ((meta & ALT_RIGHT) != 0 ? 256 : 0) | ((meta & META_RIGHT) != 0 ? 512 : 0);
  }

  /** By Android's key code: its X keycode, and its keysym where that is not its character. */
  private static final int[][] TABLE = new int[320][];
  private static void key(int android, int x, int sym) { TABLE[android] = new int[] {x, sym}; }
  static {
    int[] digits = {19, 10, 11, 12, 13, 14, 15, 16, 17, 18};
    for (int i = 0; i < 10; i++) key(7 + i, digits[i], 0);
    int[] letters = {38, 56, 54, 40, 26, 41, 42, 43, 31, 44, 45, 46, 58, 57, 32, 33, 24, 27, 39, 28, 30, 55, 25, 53, 29, 52};
    for (int i = 0; i < 26; i++) key(29 + i, letters[i], 0);
    key(55, 59, 0); key(56, 60, 0); key(62, 65, 0); key(68, 49, 0); key(69, 20, 0); key(70, 21, 0);
    key(71, 34, 0); key(72, 35, 0); key(73, 51, 0); key(74, 47, 0); key(75, 48, 0); key(76, 61, 0);
    key(66, 36, 0xFF0D); key(61, 23, 0xFF09); key(67, 22, 0xFF08); key(111, 9, 0xFF1B); key(112, 119, 0xFFFF);
    key(19, 111, 0xFF52); key(20, 116, 0xFF54); key(21, 113, 0xFF51); key(22, 114, 0xFF53);
    key(92, 112, 0xFF55); key(93, 117, 0xFF56); key(122, 110, 0xFF50); key(123, 115, 0xFF57); key(124, 118, 0xFF63);
    key(59, 50, 0xFFE1); key(60, 62, 0xFFE2); key(113, 37, 0xFFE3); key(114, 105, 0xFFE4); key(57, 64, 0xFFE9); key(58, 108, 0xFFEA);
    key(117, 133, 0xFFEB); key(118, 134, 0xFFEC); key(115, 66, 0xFFE5); key(143, 77, 0xFF7F); key(116, 78, 0xFF14);
    key(120, 107, 0xFF61); key(121, 127, 0xFF13); key(82, 135, 0xFF67); key(204, 130, 0xFF31); key(212, 131, 0xFF34); key(218, 130, 0xFF31);
    int[] functions = {67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 95, 96};
    for (int i = 0; i < 12; i++) key(131 + i, functions[i], 0xFFBE + i);
    int[] pad = {90, 87, 88, 89, 83, 84, 85, 79, 80, 81};
    for (int i = 0; i < 10; i++) key(144 + i, pad[i], 0xFFB0 + i);
    key(154, 106, 0xFFAF); key(155, 63, 0xFFAA); key(156, 82, 0xFFAD); key(157, 86, 0xFFAB); key(158, 91, 0xFFAE); key(160, 104, 0xFF8D);
  }
  /** What the keypad's keys are without Num Lock: Insert, End, Down ... Prior, Delete. */
  private static final int[] PAD = {0xFF9E, 0xFF9C, 0xFF99, 0xFF9B, 0xFF96, 0xFF9D, 0xFF98, 0xFF95, 0xFF97, 0xFF9A};
  private static int[] row(int android) { return android >= 0 && android < TABLE.length ? TABLE[android] : null; }

  static int code(int android, int scan) { int[] it = row(android); return scan > 0 && scan < 248 ? scan + 8 : it == null ? 0 : it[0]; }
  static boolean pad(int android) { return android >= 144 && android <= 153 || android == 158; }
  /** The keysym of a key that has one of its own, or 0. */
  static int sym(int android, int mods) {
    int[] it = row(android);
    int sym = it == null ? 0 : it[1];
    if (android == 61 && (mods & 1) != 0) return 0xFE20;
    if (pad(android) && ((mods & 32) == 0) != ((mods & 1) != 0)) return android == 158 ? 0xFF9F : PAD[android - 144];
    return sym;
  }
  static int characterSym(int c) { return c == 0 ? 0 : c < 0x100 ? c : 0x1000000 | c; }
  /** The code point a keysym has, for those that have one. */
  static int text(int sym) {
    if (sym >= 0xFF08 && sym <= 0xFF0B || sym >= 0xFFAA && sym <= 0xFFB9 || sym == 0xFF0D || sym == 0xFF1B || sym == 0xFFFF || sym == 0xFF8D) return sym & 0x7F;
    return 0;
  }
}
