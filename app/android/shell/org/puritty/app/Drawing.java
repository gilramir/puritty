package org.puritty.app;

import android.graphics.*;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import org.puritty.window.Painter;

/** Painter over a bitmap of the window's cells, which the View shows. Android shapes, falls back and rasterizes. */
final class Drawing implements Painter {
  private Bitmap picture = Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888), spare = picture;
  private Canvas on = new Canvas(picture);
  /** The terminal's font by its variant, 1 bold and 2 italic, and the interface's. */
  private final Paint[] fonts = new Paint[4];
  private final Paint flat = new Paint(), copy = new Paint(), smooth = new Paint(Paint.FILTER_BITMAP_FLAG), masked = new Paint(), words = paint();
  private final byte[][] plain = new byte[4][0x250];
  private final Map<String, Typeface> named = new HashMap<>();
  private String interfaceFamily = "sans-serif";
  private boolean ligatures = true;
  private int cell;
  private float size;

  Drawing() { flat.setAntiAlias(false); copy.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC)); for (int v = 0; v < 4; v++) fonts[v] = paint(); }
  private static Paint paint() { return new Paint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG | Paint.LINEAR_TEXT_FLAG); }

  Bitmap picture() { return picture; }

  /** How far the text moves the pen. Paint.measureText rounds it up to a whole pixel, which a cell's width cannot be made from. */
  private static float advance(Paint p, String text) { return p.getRunAdvance(text, 0, text.length(), 0, text.length(), false, text.length()); }
  private static boolean even(Typeface it) { Paint p = paint(); p.setTypeface(it); p.setTextSize(100); return Math.abs(advance(p, "i") - advance(p, "M")) < 0.05f; }
  /** The family a name is shown in: Android answers a name it does not have with another font, so one whose letters are not all as wide is not it. */
  static String used(String family) { return !family.isEmpty() && even(Typeface.create(family, Typeface.NORMAL)) ? family : "monospace"; }

  @Override public Metrics font(String family, String language, float pixels) {
    Typeface it = Typeface.create(used(family), Typeface.NORMAL);
    Paint p = fonts[0];
    p.setTypeface(it);
    p.setTextSize(pixels);
    // The size nearest the one asked whose cells are whole pixels wide, so that a run drawn at once stays on them.
    float advance = advance(p, "0");
    cell = Math.max(1, Math.round(advance));
    size = pixels * cell / advance;
    Locale locale = language.isEmpty() ? Locale.getDefault() : Locale.forLanguageTag(language);
    for (int v = 0; v < 4; v++) {
      fonts[v].setTypeface(Typeface.create(it, v));
      fonts[v].setTextSize(size);
      fonts[v].setTextLocale(locale);
      java.util.Arrays.fill(plain[v], (byte) 0);
    }
    features();
    Paint.FontMetrics m = p.getFontMetrics();
    int ascent = (int) Math.ceil(-m.ascent), height = ascent + (int) Math.ceil(m.descent + m.leading);
    return new Metrics(cell, height, ascent, Math.round(p.getUnderlinePosition()), ascent * 3 / 10, Math.round(p.getUnderlineThickness()));
  }
  private void features() { for (Paint p : fonts) p.setFontFeatureSettings(ligatures ? null : "\"calt\" 0, \"liga\" 0, \"dlig\" 0"); }
  @Override public void ligatures(boolean on) { ligatures = on; features(); }

  @Override public void target(int width, int height) {
    picture = Bitmap.createBitmap(Math.max(1, width), Math.max(1, height), Bitmap.Config.ARGB_8888);
    picture.setHasAlpha(false);
    spare = null;
    on = new Canvas(picture);
  }
  @Override public void fill(int rgb, int x, int y, int width, int height) { flat.setColor(0xFF000000 | rgb); on.drawRect(x, y, x + width, y + height, flat); }
  @Override public void mask(int rgb, byte[] alpha, int width, int height, int x, int y) {
    int[] argb = new int[width * height];
    for (int i = 0; i < argb.length; i++) argb[i] = (alpha[i] & 0xFF) << 24 | rgb;
    on.drawBitmap(argb, 0, width, x, y, width, height, true, masked);
  }
  @Override public void scroll(int from, int to, int height) {
    if (spare == null) spare = Bitmap.createBitmap(picture.getWidth(), picture.getHeight(), Bitmap.Config.ARGB_8888);
    Rect source = new Rect(0, from, picture.getWidth(), from + height), there = new Rect(0, to, picture.getWidth(), to + height);
    new Canvas(spare).drawBitmap(picture, source, source, copy);
    on.drawBitmap(spare, source, there, copy);
  }
  @Override public void clip(int x, int y, int width, int height) { on.save(); on.clipRect(x, y, x + width, y + height); }
  @Override public void unclip() { on.restore(); }

  @Override public boolean plain(int point, int variant) {
    if (point >= 0x250) return false;
    byte known = plain[variant][point];
    if (known == 0) {
      String it = String.valueOf((char) point);
      plain[variant][point] = known = (byte) (fonts[variant].hasGlyph(it) && Math.abs(advance(fonts[variant], it) - cell) < 0.05f ? 1 : 2);
    }
    return known == 1;
  }

  /** The font for a cluster of its own, made to fit its cells: an emoji smaller, and anything else narrower. Its pen's place in them is in `inset`. */
  private Paint fitted(String text, int variant, int box) {
    Paint p = fonts[variant];
    inset = 0;
    if (box == 0) return p;
    float advance = advance(p, text);
    if (advance <= box) { if (box > cell) inset = (box - advance) / 2; return p; }
    boolean whole = text.codePointAt(0) >= 0x2190;
    if (whole) p.setTextSize(size * box / advance); else p.setTextScaleX(box / advance);
    return p;
  }
  private float inset;
  private void restore(Paint p) { p.setTextSize(size); p.setTextScaleX(1); }

  @Override public void text(String text, int variant, int rgb, int x, int baseline, int box) {
    Paint p = fitted(text, variant, box);
    p.setColor(0xFF000000 | rgb);
    on.drawText(text, x + inset, baseline, p);
    if (box != 0) restore(p);
  }
  @Override public int[] ink(String text, int variant, int box) {
    Paint p = fitted(text, variant, box);
    Rect r = new Rect();
    p.getTextBounds(text, 0, text.length(), r);
    if (box != 0) restore(p);
    int left = (int) Math.floor(r.left + inset), right = (int) Math.ceil(r.right + inset);
    return new int[] {left, r.top, right, r.bottom};
  }

  @Override public void interfaceFont(String family) { interfaceFamily = family; }
  private Paint words(String family, int pixels) {
    words.setTypeface(named.computeIfAbsent(family == null ? interfaceFamily : family, f -> Typeface.create(f, Typeface.NORMAL)));
    words.setTextSize(pixels);
    return words;
  }
  @Override public int measure(String text, String family, int pixels) { return Math.round(words(family, pixels).measureText(text)); }
  @Override public void interfaceText(String text, String family, int pixels, int rgb, int x, int baseline) {
    Paint p = words(family, pixels);
    p.setColor(0xFF000000 | rgb);
    on.drawText(text, x, baseline, p);
  }

  @Override public Object picture(int[] argb, int width, int height) { return Bitmap.createBitmap(argb, width, height, Bitmap.Config.ARGB_8888); }
  @Override public void picture(Object it, int sx, int sy, int sw, int sh, int dx, int dy, int dw, int dh) {
    on.drawBitmap((Bitmap) it, new Rect(sx, sy, sx + sw, sy + sh), new Rect(dx, dy, dx + dw, dy + dh), smooth);
  }
  @Override public void forget(Object it) { ((Bitmap) it).recycle(); }
}
