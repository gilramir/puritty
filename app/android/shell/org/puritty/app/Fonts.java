package org.puritty.app;

import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.fonts.Font;
import android.graphics.fonts.FontStyle;
import android.graphics.fonts.SystemFonts;
import android.os.Build;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.TreeMap;

/** The fonts of fixed width Android has. It knows a few by a family's name, and the others only as files, from Android 10 on. */
final class Fonts {
  private static Map<String, Typeface> found;

  /** How far the text moves the pen. Paint.measureText rounds it up to a whole pixel, which a cell's width cannot be made from. */
  static float advance(Paint p, String text) { return p.getRunAdvance(text, 0, text.length(), 0, text.length(), false, text.length()); }
  private static boolean even(Typeface it) {
    Paint p = new Paint(Paint.SUBPIXEL_TEXT_FLAG | Paint.LINEAR_TEXT_FLAG);
    p.setTypeface(it);
    p.setTextSize(100);
    return Math.abs(advance(p, "i") - advance(p, "M")) < 0.05f;
  }

  static String[] names() {
    java.util.List<String> all = new java.util.ArrayList<>(files().keySet());
    if (all.isEmpty()) all.add("serif-monospace");
    all.add(0, "monospace");
    return all.toArray(new String[0]);
  }
  /** The family a name is shown in: Android answers a name it does not have with another font, so one whose letters are not all as wide is not it. */
  static String used(String family) { return named(family) != null ? family : "monospace"; }
  static Typeface of(String family) { Typeface it = named(family); return it != null ? it : Typeface.MONOSPACE; }
  /** For the interface's words, which may be in any family: one of the files', once they were listed, or one Android knows. */
  static synchronized Typeface drawn(String family) {
    Typeface it = found == null ? null : found.get(family);
    return it != null ? it : Typeface.create(family, Typeface.NORMAL);
  }
  private static Typeface named(String family) {
    if (family.isEmpty()) return null;
    Typeface it = Typeface.create(family, Typeface.NORMAL);
    return even(it) ? it : files().get(family);
  }

  /** Each by the family's name its file has. Every font is opened for it, so only when a name asks for it, and once. */
  private static synchronized Map<String, Typeface> files() {
    if (found != null) return found;
    found = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
    if (Build.VERSION.SDK_INT < 29) return found;
    for (Font font : SystemFonts.getAvailableFonts()) {
      File file = font.getFile();
      if (file == null || font.getStyle().getWeight() != FontStyle.FONT_WEIGHT_NORMAL || font.getStyle().getSlant() != FontStyle.FONT_SLANT_UPRIGHT) continue;
      try {
        Typeface it = new Typeface.Builder(file).setTtcIndex(font.getTtcIndex()).build();
        String name = it != null && even(it) ? name(file, font.getTtcIndex()) : "";
        if (!name.isEmpty()) found.putIfAbsent(name, it);
      } catch (IOException | RuntimeException unread) { android.util.Log.w("puritty", "the font " + file + " cannot be read: " + unread); }
    }
    return found;
  }

  /** The family's name in a font's `name` table, in English: its typographic one (16) before the older one (1). */
  private static String name(File file, int index) throws IOException {
    try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
      int start = 0;
      if (in.readInt() == 0x74746366) { in.seek(12 + 4L * index); start = in.readInt(); }
      in.seek(start + 4L);
      int tables = in.readUnsignedShort();
      for (int t = 0; t < tables; t++) {
        in.seek(start + 12L + 16L * t);
        if (in.readInt() != 0x6E616D65) continue;
        in.skipBytes(4);
        long at = in.readInt() & 0xFFFFFFFFL;
        in.seek(at + 2);
        int count = in.readUnsignedShort(), texts = in.readUnsignedShort();
        String old = "";
        for (int n = 0; n < count; n++) {
          in.seek(at + 6 + 12L * n);
          int platform = in.readUnsignedShort();
          in.skipBytes(2);
          int language = in.readUnsignedShort(), id = in.readUnsignedShort(), length = in.readUnsignedShort(), from = in.readUnsignedShort();
          if (platform != 3 || language != 0x409 || id != 1 && id != 16) continue;
          byte[] text = new byte[length];
          in.seek(at + texts + from);
          in.readFully(text);
          String it = new String(text, StandardCharsets.UTF_16BE);
          if (id == 16) return it;
          old = it;
        }
        return old;
      }
      return "";
    }
  }
}
