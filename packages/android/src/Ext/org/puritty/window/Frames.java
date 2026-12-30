package org.puritty.window;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Executes a frame's display list, whose definition is `Vt.View`'s comment, as packages/text's pt_frame does
 * for the desktops: the same records, the same three passes and the same answer, each drawn cell's ink. What
 * differs is that a font is Android's to shape, fall back from and draw.
 */
final class Frames {
  private final Painter to;
  Painter.Metrics cell;
  int cols, rows;

  /** A style's colors, flags and line kinds by its id; from SELECTED on, the same style with its colors swapped. */
  private static final int SELECTED = 65536;
  private final int[] fg = new int[2 * SELECTED], bg = new int[2 * SELECTED], line = new int[2 * SELECTED];
  private final byte[] flags = new byte[2 * SELECTED], kinds = new byte[2 * SELECTED];
  private int selectedFrom, selectedTo;

  private static final class Image { Object picture; int width, height; }
  private final Map<Integer, Image> images = new HashMap<>();
  private final Map<Integer, byte[]> boxes = new HashMap<>();
  private final Map<Long, int[]> inks = new HashMap<>();
  private final ByteArrayOutputStream ink = new ByteArrayOutputStream();

  private byte[] p;
  private boolean clipped;

  Frames(Painter to) { this.to = to; }

  int background() { return bg[0]; }
  void font(Painter.Metrics metrics) { cell = metrics; boxes.clear(); inks.clear(); }
  void resize(int c, int r) { cols = c; rows = r; to.target(c * cell.width, r * cell.height); to.fill(bg[0], 0, 0, c * cell.width, r * cell.height); }

  private int u8(int at) { return p[at] & 0xFF; }
  private int u16(int at) { return u8(at) << 8 | u8(at + 1); }
  private int s16(int at) { return (short) u16(at); }
  private int rgb(int at) { return u8(at) << 16 | u16(at + 1); }
  private int i32(int at) { return u16(at) << 16 | u16(at + 2); }

  /** What a frame drew: its rows, a glyph's reach into those beside them included. */
  int first, last;
  boolean sized;

  private static final int PLACED = 38;

  /** Draws a list, and answers the cells' ink: a row and a column in two bytes each, and the edges crossed in one. */
  byte[] draw(byte[] list) {
    p = list;
    ink.reset();
    first = rows; last = -1; sized = false; clipped = false;
    selectedFrom = selectedTo = -1;
    int at = 0, end = list.length, runs = -1, over = -1;
    List<Integer> places = new ArrayList<>();
    while (at < end) {
      int kind = u8(at);
      if (kind == 4 && at + 5 <= end) {
        if (u16(at + 1) != cols || u16(at + 3) != rows) resize(u16(at + 1), u16(at + 3));
        sized = true; first = 0; last = rows - 1;
        at += 5;
      } else if (kind == 3 && at + 14 <= end) {
        int id = u16(at + 1);
        fg[id] = rgb(at + 3); bg[id] = rgb(at + 6); line[id] = rgb(at + 9);
        flags[id] = p[at + 12]; kinds[id] = p[at + 13];
        at += 14;
      } else if (kind == 5 && at + 9 <= end) {
        selectedFrom = u16(at + 1) * cols + u16(at + 3);
        selectedTo = u16(at + 5) * cols + u16(at + 7);
        at += 9;
      } else if (kind == 1 && at + 7 <= end) {
        scroll(u16(at + 1), u16(at + 3), s16(at + 5));
        touched(u16(at + 1), u16(at + 3));
        at += 7;
      } else if (kind == 2 && at + 7 <= end) {
        if (runs < 0) runs = at;
        touched(u16(at + 1), u16(at + 1));
        at = run(at, end, 0);
      } else if (kind == 0x0A) {
        at = define(at, end);
        if (at < 0) break;
      } else if (kind == 0x0B && at + 5 <= end) {
        forget(i32(at + 1));
        at += 5;
      } else if (kind == 0x0C && at + PLACED <= end) {
        places.add(at);
        int y = s16(at + 31);
        touched(Math.max(0, y), Math.min(rows, y + u16(at + 35)) - 1);
        at += PLACED;
      } else if (kind >= 6 && kind <= 9) {
        // The interface over the cells is drawn after their glyphs (docs/ssh-client.md SC23).
        if (runs >= 0) { over = at; break; }
        at = interfaceRecord(at, end);
        if (at < 0) break;
        touched(0, rows - 1);
      } else break; // a record this does not know: the rest is not read
    }
    // The runs come last in a list, so the first to where the backgrounds stopped is all of them.
    int stop = over >= 0 ? over : at < 0 ? end : at;
    for (int it : places) if (p[it + PLACED - 1] == 0) place(it);
    for (int pass = 1; pass <= 2 && runs >= 0; pass++) for (int r = runs; r < stop && u8(r) == 2;) r = run(r, stop, pass);
    for (int it : places) if (p[it + PLACED - 1] != 0) place(it);
    for (int u = over; u >= 0 && u < end && u8(u) >= 6 && u8(u) <= 9;) u = interfaceRecord(u, end);
    if (over >= 0) touched(0, rows - 1);
    if (last >= first) { first = Math.max(0, first - 1); last = Math.min(rows - 1, last + 1); }
    if (clipped) { to.unclip(); clipped = false; }
    p = null;
    return ink.toByteArray();
  }
  private void touched(int from, int upTo) { if (upTo >= from) { first = Math.min(first, from); last = Math.max(last, upTo); } }

  private void scroll(int top, int bottom, int k) {
    int height = cell.height;
    // Rows top to bottom take what the rows k below them held, where there are such rows.
    int from = Math.max(top, -k), upTo = Math.min(bottom, rows - 1 - k);
    if (upTo >= from) to.scroll((from + k) * height, from * height, (upTo - from + 1) * height);
  }

  // RUNS

  private int style(int id, int y, int x) {
    int i = y * cols + x;
    if (selectedFrom < 0 || i < selectedFrom || i > selectedTo || id >= 0x8000) return id;
    int s = SELECTED + id;
    fg[s] = bg[id]; bg[s] = fg[id];
    line[s] = line[id] == fg[id] ? bg[id] : line[id];
    flags[s] = flags[id]; kinds[s] = kinds[id];
    return s;
  }

  private int[] styles = new int[256];
  /** One of a frame's three passes over a run: 0 its backgrounds, 1 its glyphs, 2 its lines. Answers past it. */
  private int run(int at, int end, int pass) {
    int y = u16(at + 1), x = u16(at + 3), n = u16(at + 5), cells = at + 7, q = cells, got = 0;
    if (styles.length < n) styles = new int[n];
    for (; got < n && q + 3 <= end; got++) { styles[got] = style(u16(q + 1), y, x + got); q += 3 + 3 * (u8(q) & 63); }
    // Fewer cells than the run says: the frame is given up.
    if (got < n || q > end) return end;
    if (pass == 1) glyphs(y, x, n, cells);
    else for (int from = 0, i = 1; i <= n; i++) {
      if (pass == 0 && (i == n || bg[styles[i]] != bg[styles[from]])) { to.fill(bg[styles[from]], (x + from) * cell.width, y * cell.height, (i - from) * cell.width, cell.height); from = i; }
      if (pass == 2 && (i == n || styles[i] != styles[from])) { lines(y, x + from, i - from, styles[from]); from = i; }
    }
    return q;
  }

  private static final class Cluster { int cell, width, style, point, count; String text; int wordFrom, wordTo; boolean plain; }

  private void glyphs(int y, int x, int n, int q) {
    List<Cluster> all = new ArrayList<>();
    boolean[] blank = new boolean[n + 1];
    int[] starts = new int[n];
    StringBuilder text = new StringBuilder();
    for (int i = 0; i < n; i++) {
      int wide = u8(q) >> 6, count = u8(q) & 63, style = styles[i];
      q += 3;
      int one = count == 0 ? 0 : rgb(q);
      blank[i] = wide != 2 && (count == 0 || count == 1 && one == ' ');
      starts[i] = blank[i] ? i + 1 : i > 0 ? starts[i - 1] : 0;
      // A tail or a spacer is its head's to draw, a blank the fill's, and an invisible one nobody's.
      if (wide < 2 && count > 0 && !blank[i] && (flags[style] & 0x20) == 0) {
        Cluster c = new Cluster();
        c.cell = i; c.width = wide == 1 ? 2 : 1; c.style = style; c.point = one; c.count = count;
        text.setLength(0);
        for (int k = 0; k < count; k++) text.appendCodePoint(Math.min(rgb(q + 3 * k), 0x10FFFF));
        c.text = text.toString();
        c.plain = count == 1 && wide == 0 && !Boxes.has(one) && to.plain(one, variant(style));
        all.add(c);
      }
      q += 3 * count;
    }
    for (int i = 0, end = -1; i < all.size(); i++) {
      Cluster c = all.get(i);
      if (c.cell >= end) { end = c.cell; while (end < n && !blank[end]) end++; }
      c.wordFrom = starts[c.cell];
      c.wordTo = Math.max(end, c.cell + c.width);
    }
    for (int i = 0; i < all.size();) {
      Cluster c = all.get(i);
      if (Boxes.has(c.point) && c.count == 1) { box(c, y, x); i++; continue; }
      int j = i + 1;
      // A stretch of plain characters in one style and side by side is drawn at once, so that the font's ligatures
      // form in it; the cursor's cell, whose style is its own, stays out of one (docs/renderer.md R19).
      text.setLength(0);
      text.append(c.text);
      if (c.plain) while (j < all.size() && all.get(j).plain && all.get(j).style == c.style && all.get(j).cell == all.get(j - 1).cell + 1) text.append(all.get(j++).text);
      boolean cut = false;
      for (int k = i; k < j; k++) cut |= inked(all.get(k), y, x);
      int px = (x + c.cell) * cell.width, base = y * cell.height + cell.ascent;
      if (cut) to.clip((x + c.wordFrom - 1) * cell.width, (y - 1) * cell.height, (all.get(j - 1).wordTo - c.wordFrom + 2) * cell.width, 3 * cell.height);
      to.text(text.toString(), variant(c.style), fg[c.style], px, base, c.plain ? 0 : c.width * cell.width);
      if (cut) to.unclip();
      i = j;
    }
  }
  /** Bold 1 and italic 2, of the flags `Vt.Style.Attrs` has. */
  private int variant(int style) { return (flags[style] & 1) | ((flags[style] & 4) >> 1); }

  /** Notes which of its cells' edges a cluster's ink crosses, and says whether it reaches past what the view redraws with it. */
  private boolean inked(Cluster c, int y, int x) {
    int variant = variant(c.style);
    int[] it = c.plain ? inks.get((long) c.point << 2 | variant) : null;
    if (it == null) {
      it = to.ink(c.text, variant, c.plain ? 0 : c.width * cell.width);
      if (c.plain) inks.put((long) c.point << 2 | variant, it);
    }
    if (it[2] <= it[0] || it[3] <= it[1]) return false;
    int left = (x + c.cell) * cell.width + it[0], right = left - it[0] + it[2], base = y * cell.height + cell.ascent, top = base + it[1], bottom = base + it[3];
    int x0 = (x + c.wordFrom - 1) * cell.width, x1 = (x + c.wordTo + 1) * cell.width, y0 = (y - 1) * cell.height, y1 = (y + 2) * cell.height;
    boolean cut = left < x0 || right > x1 || top < y0 || bottom > y1;
    left = Math.max(left, x0); right = Math.min(right, x1); top = Math.max(top, y0); bottom = Math.min(bottom, y1);
    // A wide character's two cells each say which of their edges it crosses.
    for (int i = 0; i < c.width; i++) {
      int at = x + c.cell + i, cell0 = at * cell.width, row0 = y * cell.height;
      int bits = (left < cell0 ? 1 : 0) | (right > cell0 + cell.width ? 2 : 0) | (top < row0 ? 4 : 0) | (bottom > row0 + cell.height ? 8 : 0);
      if (bits != 0) { ink.write(y >> 8); ink.write(y); ink.write(at >> 8); ink.write(at); ink.write(bits); }
    }
    return cut;
  }

  private void box(Cluster c, int y, int x) {
    int width = c.width * cell.width;
    byte[] mask = boxes.computeIfAbsent(c.point << 1 | c.width - 1, k -> Boxes.draw(c.point, width, cell.height));
    to.mask(fg[c.style], mask, width, cell.height, (x + c.cell) * cell.width, y * cell.height);
  }

  private void across(int rgb, int x, int n, int y, int top, int height) {
    to.fill(rgb, x * cell.width, y * cell.height + Math.max(0, Math.min(top, cell.height - height)), n * cell.width, height);
  }
  /** Underlines (1 single, 2 double, 3 curly, 4 dotted, 5 dashed), the strikethrough, the overline and the cursor's shape. */
  private void lines(int y, int x, int n, int style) {
    int kind = kinds[style] & 15, shape = (kinds[style] & 0xFF) >> 4, t = cell.thick, top = cell.ascent + cell.underline, color = line[style];
    if (kind == 0 && shape == 0 && (flags[style] & 0xC0) == 0) return;
    if ((flags[style] & 0x20) == 0) {
      if (kind == 1 || kind == 2) across(color, x, n, y, top, t);
      if (kind == 2) across(color, x, n, y, top + 2 * t, t);
      if (kind >= 3 && kind <= 5) {
        int from = x * cell.width, end = (x + n) * cell.width, step = kind == 3 ? 2 : kind == 4 ? 2 * t : 3 * t, base = y * cell.height + Math.min(top, cell.height - 2 * t);
        for (int at = from; at < end; at += step) to.fill(color, at, base + (kind == 3 && (at - from) / 2 % 4 >= 2 ? t : 0), Math.min(kind == 3 ? 2 : kind == 4 ? t : 2 * t, end - at), t);
      }
      if ((flags[style] & 0x40) != 0) across(fg[style], x, n, y, cell.ascent - cell.strike, t);
      if ((flags[style] & 0x80) != 0) across(fg[style], x, n, y, 0, t);
    }
    int px = x * cell.width, py = y * cell.height, width = n * cell.width;
    if (shape == 2) { int h = Math.max(2, cell.height / 8); across(color, x, n, y, cell.height - h, h); }
    if (shape == 3) to.fill(color, px, py, Math.max(2, cell.width / 6), cell.height);
    if (shape == 4) {
      to.fill(color, px, py, width, 1); to.fill(color, px, py + cell.height - 1, width, 1);
      to.fill(color, px, py, 1, cell.height); to.fill(color, px + width - 1, py, 1, cell.height);
    }
  }

  // THE INTERFACE (docs/settings-gui.md SG2)

  private void rect(int rgb, int x, int y, int width, int height) { if (width > 0 && height > 0) to.fill(rgb, x, y, width, height); }
  /** 6 a box, 7 text, 8 a clip, 9 text in a named font. Answers past it, or -1 for one that does not fit. */
  private int interfaceRecord(int at, int end) {
    int kind = u8(at);
    if (kind == 6 && at + 13 <= end) {
      int x = u16(at + 1), y = u16(at + 3), w = u16(at + 5), h = u16(at + 7), color = rgb(at + 10), r = Math.min(u8(at + 9), Math.min(w, h) / 2);
      rect(color, x + r, y, w - 2 * r, h);
      rect(color, x, y + r, r, h - 2 * r);
      rect(color, x + w - r, y + r, r, h - 2 * r);
      if (r > 0) for (int q = 0; q < 4; q++) to.mask(color, corner(r, q), r, r, (q & 1) == 0 ? x : x + w - r, (q & 2) == 0 ? y : y + h - r);
      return at + 13;
    }
    if (kind == 7 && at + 11 <= end) return text(at, null, at + 9, end);
    if (kind == 9 && at + 12 + u8(at + 9) <= end) return text(at, new String(p, at + 10, u8(at + 9), StandardCharsets.UTF_8), at + 10 + u8(at + 9), end);
    if (kind == 8 && at + 9 <= end) {
      if (clipped) to.unclip();
      clipped = u16(at + 5) > 0;
      if (clipped) to.clip(u16(at + 1), u16(at + 3), u16(at + 5), u16(at + 7));
      return at + 9;
    }
    return -1;
  }
  private int text(int at, String family, int counted, int end) {
    int n = u16(counted), from = counted + 2;
    if (from + n > end) return -1;
    to.interfaceText(new String(p, from, n, StandardCharsets.UTF_8), family, u8(at + 5), rgb(at + 6), s16(at + 1), s16(at + 3));
    return from + n;
  }
  /** A rounded corner's mask, from 4 by 4 samples a pixel. */
  private byte[] corner(int r, int q) {
    return boxes.computeIfAbsent(-1 - (r << 2 | q), k -> {
      byte[] out = new byte[r * r];
      for (int i = 0; i < r; i++) for (int j = 0; j < r; j++) {
        int in = 0;
        for (int s = 0; s < 16; s++) {
          double a = i + (s / 4 + 0.5) / 4, b = j + (s % 4 + 0.5) / 4, px = (q & 1) != 0 ? b : r - b, py = (q & 2) != 0 ? a : r - a;
          if (px * px + py * py <= (double) r * r) in++;
        }
        out[i * r + j] = (byte) (in * 255 / 16);
      }
      return out;
    });
  }

  // IMAGES (docs/images.md IM2)

  private void forget(int id) { Image it = images.remove(id); if (it != null && it.picture != null) to.forget(it.picture); }
  private int define(int at, int end) {
    if (at + 10 > end) return -1;
    int w = u16(at + 5), h = u16(at + 7), each = u8(at + 9) == 3 ? 3 : 4, from = at + 10;
    if ((long) w * h * each > end - from) return -1;
    forget(i32(at + 1));
    Image it = new Image();
    it.width = w; it.height = h;
    if (w > 0 && h > 0) {
      int[] argb = new int[w * h];
      for (int i = 0, q = from; i < argb.length; i++, q += each) argb[i] = (each == 4 ? u8(q + 3) : 255) << 24 | rgb(q);
      it.picture = to.picture(argb, w, h);
    }
    images.put(i32(at + 1), it);
    return from + w * h * each;
  }
  private void place(int at) {
    Image it = images.get(i32(at + 1));
    if (it == null || it.picture == null) return;
    int x = u16(at + 5), y = s16(at + 7), sx = u16(at + 13), sy = u16(at + 15), dw = u16(at + 25), dh = u16(at + 27);
    int sw = Math.min(u16(at + 17), it.width - sx), sh = Math.min(u16(at + 19), it.height - sy);
    int x0 = Math.max(x, u16(at + 29)), y0 = Math.max(y, s16(at + 31));
    int x1 = Math.min(x + u16(at + 9), u16(at + 29) + u16(at + 33)), y1 = Math.min(y + u16(at + 11), s16(at + 31) + u16(at + 35));
    if (sw <= 0 || sh <= 0 || dw <= 0 || dh <= 0 || x1 <= x0 || y1 <= y0) return;
    to.clip(x0 * cell.width, y0 * cell.height, (x1 - x0) * cell.width, (y1 - y0) * cell.height);
    to.picture(it.picture, sx, sy, sw, sh, x * cell.width + u16(at + 21), y * cell.height + u16(at + 23), dw, dh);
    to.unclip();
  }
}
