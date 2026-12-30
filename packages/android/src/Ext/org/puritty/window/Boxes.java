package org.puritty.window;

/**
 * Box drawing and blocks, U+2500 to U+259F, as packages/text's draw_box draws them: a byte of coverage a pixel,
 * so that they join across cells whatever the font. A change to one is a change to both.
 */
final class Boxes {
  private final int w, h, t, heavy;
  private final byte[] out;
  private Boxes(int w, int h) { this.w = w; this.h = h; t = Math.max(1, (w + 4) / 9); heavy = 2 * t; out = new byte[w * h]; }

  static boolean has(int point) { return point >= 0x2500 && point <= 0x259F; }
  static byte[] draw(int point, int width, int height) {
    Boxes it = new Boxes(width, height);
    if (point >= 0x2580) it.block(point - 0x2580); else it.lines(point);
    return it.out;
  }

  /** An arm each way, up, right, down, left: 0 none, 1 light, 2 heavy, 3 double. */
  private static final String[] ARMS = {
    "0101", "0202", "1010", "2020", "h3", "H3", "v3", "V3", "h4", "H4", "v4", "V4",
    "0110", "0210", "0120", "0220", "0011", "0012", "0021", "0022",
    "1100", "1200", "2100", "2200", "1001", "1002", "2001", "2002",
    "1110", "1210", "2110", "1120", "2120", "2210", "1220", "2220",
    "1011", "1012", "2011", "1021", "2021", "2012", "1022", "2022",
    "0111", "0112", "0211", "0212", "0121", "0122", "0221", "0222",
    "1101", "1102", "1201", "1202", "2101", "2102", "2201", "2202",
    "1111", "1112", "1211", "1212", "2111", "1121", "2121", "2112", "2211", "1122", "1221",
    "2212", "1222", "2122", "2221", "2222",
    "h2", "H2", "v2", "V2",
    "0303", "3030", "0310", "0130", "0330", "0013", "0031", "0033",
    "1300", "3100", "3300", "1003", "3001", "3003",
    "1310", "3130", "3330", "1013", "3031", "3033",
    "0313", "0131", "0333", "1303", "3101", "3303", "1313", "3131", "3333",
    "a", "a", "a", "a", "d", "d", "d",
    "0001", "1000", "0100", "0010", "0002", "2000", "0200", "0020",
    "0201", "1020", "0102", "2010",
  };

  private void rect(int x, int y, int width, int height, int alpha) {
    for (int j = Math.max(0, y); j < Math.min(h, y + height); j++) for (int i = Math.max(0, x); i < Math.min(w, x + width); i++) pixel(i, j, alpha);
  }
  private void rect(int x, int y, int width, int height) { rect(x, y, width, height, 255); }
  private void pixel(int i, int j, int alpha) { if ((out[j * w + i] & 0xFF) < alpha) out[j * w + i] = (byte) alpha; }
  /** A pixel's coverage by a band as thick as a line around a distance of 0. */
  private int cover(double d) { double c = t / 2.0 + 0.5 - Math.abs(d); return c <= 0 ? 0 : c >= 1 ? 255 : (int) (c * 255 + 0.5); }

  /** Quadrants: upper left 1, upper right 2, lower left 4, lower right 8. */
  private static final int[] QUADRANTS = {4, 8, 1, 13, 9, 7, 11, 2, 6, 14};
  private void block(int k) {
    int hw = w / 2, hh = h / 2;
    if (k == 0x00) rect(0, 0, w, hh);
    else if (k <= 0x08) { int e = (h * k + 4) / 8; rect(0, h - e, w, e); }
    else if (k <= 0x0F) rect(0, 0, (w * (0x10 - k) + 4) / 8, h);
    else if (k == 0x10) rect(hw, 0, w - hw, h);
    else if (k <= 0x13) rect(0, 0, w, h, 64 * (k - 0x10));
    else if (k == 0x14) rect(0, 0, w, (h + 4) / 8);
    else if (k == 0x15) rect(w - (w + 4) / 8, 0, (w + 4) / 8, h);
    else {
      int q = QUADRANTS[k - 0x16];
      if ((q & 1) != 0) rect(0, 0, hw, hh);
      if ((q & 2) != 0) rect(hw, 0, w - hw, hh);
      if ((q & 4) != 0) rect(0, hh, hw, h - hh);
      if ((q & 8) != 0) rect(hw, hh, w - hw, h - hh);
    }
  }

  private void lines(int point) {
    String a = ARMS[point - 0x2500];
    char kind = a.charAt(0);
    if (kind == 'h' || kind == 'H' || kind == 'v' || kind == 'V') dashes(kind == 'v' || kind == 'V', a.charAt(1) - '0', kind < 'a' ? heavy : t);
    else if (kind == 'a') corner(point);
    else if (kind == 'd') diagonal(point);
    else arms(kind - '0', a.charAt(1) - '0', a.charAt(2) - '0', a.charAt(3) - '0');
  }
  private void dashes(boolean vertical, int n, int thick) {
    int length = vertical ? h : w;
    for (int k = 0; k < n; k++) {
      int s0 = length * k / n, s1 = length * (k + 1) / n, gap = Math.max(1, (s1 - s0) / 3), a0 = s0 + gap / 2, a1 = s1 - (gap - gap / 2);
      if (vertical) rect((w - thick) / 2, a0, thick, a1 - a0); else rect(a0, (h - thick) / 2, a1 - a0, thick);
    }
  }
  /** A quarter circle from the middle of one edge to the middle of the next, joining its neighbors' straight lines. */
  private void corner(int point) {
    double lx = (w - t) / 2 + t / 2.0, ly = (h - t) / 2 + t / 2.0, r = Math.min(lx, ly);
    int sx = point == 0x256D || point == 0x2570 ? 1 : -1, sy = point == 0x256D || point == 0x256E ? 1 : -1;
    double ox = lx + sx * r, oy = ly + sy * r;
    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
      double px = i + 0.5, py = j + 0.5;
      if ((sx > 0 ? px <= ox : px >= ox) && (sy > 0 ? py <= oy : py >= oy)) pixel(i, j, cover(Math.sqrt((px - ox) * (px - ox) + (py - oy) * (py - oy)) - r));
    }
    int x0 = (w - t) / 2, y0 = (h - t) / 2, ry = (int) (oy + 0.5), rx = (int) (ox + 0.5);
    if (sy > 0) rect(x0, ry, t, h - ry); else rect(x0, 0, t, ry);
    if (sx > 0) rect(rx, y0, w - rx, t); else rect(0, y0, rx, t);
  }
  private void diagonal(int point) {
    double length = Math.sqrt((double) w * w + (double) h * h);
    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
      double px = i + 0.5, py = j + 0.5;
      if (point != 0x2572) pixel(i, j, cover((px * h + py * w - (double) w * h) / length));
      if (point != 0x2571) pixel(i, j, cover((px * h - py * w) / length));
    }
  }
  private void arms(int up, int right, int down, int left) {
    int[] arm = {up, right, down, left}, th = {0, t, heavy, t};
    int cx = (w - t) / 2, cy = (h - t) / 2, hmax = Math.max(th[left], th[right]), vmax = Math.max(th[up], th[down]);
    int xL = cx - t, xR = cx + t, yT = cy - t, yB = cy + t;
    boolean dv = up == 3 || down == 3, dh = left == 3 || right == 3;
    for (int k = 0; k < 4; k++) {
      if (arm[k] != 1 && arm[k] != 2) continue;
      int wt = th[arm[k]];
      if (k == 0 || k == 2) {
        int x0 = (w - wt) / 2, across = Math.max(hmax, wt), c0 = dh ? yT : (h - across) / 2, c1 = dh ? yB + t : c0 + across;
        if (k == 0) rect(x0, 0, wt, c1); else rect(x0, c0, wt, h - c0);
      } else {
        int y0 = (h - wt) / 2, across = Math.max(vmax, wt), c0 = dv ? xL : (w - across) / 2, c1 = dv ? xR + t : c0 + across;
        if (k == 3) rect(0, y0, c1, wt); else rect(c0, y0, w - c0, wt);
      }
    }
    // Double arms: two lines, each stopping where it meets its corner.
    boolean sv = up == 1 || down == 1, sh = left == 1 || right == 1;
    if (up == 3) {
      rect(xL, 0, t, left == 3 ? yT + t : right == 3 ? yB + t : sh ? cy : yB + t);
      rect(xR, 0, t, right == 3 ? yT + t : left == 3 ? yB + t : sh ? cy : yB + t);
    }
    if (down == 3) {
      int s1 = left == 3 ? yB : right == 3 ? yT : sh ? cy : yT, s2 = right == 3 ? yB : left == 3 ? yT : sh ? cy : yT;
      rect(xL, s1, t, h - s1);
      rect(xR, s2, t, h - s2);
    }
    if (left == 3) {
      rect(0, yT, up == 3 ? xL + t : down == 3 ? xR + t : sv ? cx : xR + t, t);
      rect(0, yB, down == 3 ? xL + t : up == 3 ? xR + t : sv ? cx : xR + t, t);
    }
    if (right == 3) {
      int s1 = up == 3 ? xR : down == 3 ? xL : sv ? cx : xL, s2 = down == 3 ? xR : up == 3 ? xL : sv ? cx : xL;
      rect(s1, yT, w - s1, t);
      rect(s2, yB, w - s2, t);
    }
  }
}
