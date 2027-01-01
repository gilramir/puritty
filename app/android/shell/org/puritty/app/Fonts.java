package org.puritty.app;

import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.fonts.Font;
import android.graphics.fonts.FontFamily;
import android.graphics.fonts.FontStyle;
import android.graphics.fonts.SystemFonts;
import android.os.Build;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/** The fonts of fixed width: Android's, of which it knows a few by a family's name and the others only as files, from Android 10 on; and those brought into puritty. */
final class Fonts {
  /** Where those are, as on Linux. Another window of puritty's, which is another process, may add to it. */
  static File own;
  private static Map<String, Typeface> systems, brought = none();
  private static long stamp = -1;
  private static Map<String, Typeface> none() { return new TreeMap<>(String.CASE_INSENSITIVE_ORDER); }

  /** How far the text moves the pen. Paint.measureText rounds it up to a whole pixel, which a cell's width cannot be made from. */
  static float advance(Paint p, String text) { return p.getRunAdvance(text, 0, text.length(), 0, text.length(), false, text.length()); }
  private static boolean even(Typeface it) {
    Paint p = new Paint(Paint.SUBPIXEL_TEXT_FLAG | Paint.LINEAR_TEXT_FLAG);
    p.setTypeface(it);
    p.setTextSize(100);
    return Math.abs(advance(p, "i") - advance(p, "M")) < 0.05f;
  }

  static synchronized String[] names() {
    Map<String, Typeface> all = none();
    all.putAll(systems());
    all.putAll(brought());
    List<String> it = new ArrayList<>(all.keySet());
    if (Build.VERSION.SDK_INT < 29) it.add(0, "serif-monospace");
    it.add(0, "monospace");
    return it.toArray(new String[0]);
  }
  /** The family a name is shown in: Android answers a name it does not have with another font, so one whose letters are not all as wide is not it. */
  static String used(String family) { return named(family) != null ? family : "monospace"; }
  static Typeface of(String family) { Typeface it = named(family); return it != null ? it : Typeface.MONOSPACE; }
  private static synchronized Typeface named(String family) {
    if (family.isEmpty()) return null;
    Typeface it = brought().get(family);
    if (it != null) return it;
    it = Typeface.create(family, Typeface.NORMAL);
    return even(it) ? it : systems().get(family);
  }
  /** For the interface's words, which may be in any family: one of the files', once they were listed, or one Android knows. */
  static synchronized Typeface drawn(String family) {
    Typeface it = brought.get(family);
    if (it == null && systems != null) it = systems.get(family);
    return it != null ? it : Typeface.create(family, Typeface.NORMAL);
  }

  /** Each by the family's name its file has. Every font is opened for it, so only when a name asks for it, and once. */
  private static Map<String, Typeface> systems() {
    if (systems != null) return systems;
    systems = none();
    if (Build.VERSION.SDK_INT < 29) return systems;
    for (Font font : SystemFonts.getAvailableFonts()) {
      File file = font.getFile();
      if (file == null || font.getStyle().getWeight() != FontStyle.FONT_WEIGHT_NORMAL || font.getStyle().getSlant() != FontStyle.FONT_SLANT_UPRIGHT) continue;
      try {
        Typeface it = new Typeface.Builder(file).setTtcIndex(font.getTtcIndex()).build();
        String name = it != null && even(it) ? name(file, font.getTtcIndex()) : "";
        if (!name.isEmpty()) systems.putIfAbsent(name, it);
      } catch (IOException | RuntimeException unread) { Log.w("puritty", "the font " + file + " cannot be read: " + unread); }
    }
    return systems;
  }

  private static Map<String, Typeface> brought() {
    long now = own.lastModified();
    if (now == stamp) return brought;
    stamp = now;
    brought = none();
    Map<String, List<File>> families = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
    File[] files = own.listFiles((d, n) -> !n.startsWith("."));
    if (files == null) return brought;
    Arrays.sort(files);
    for (File file : files) {
      try { families.computeIfAbsent(name(file, 0), n -> new ArrayList<>()).add(file); }
      catch (IOException | RuntimeException unread) { Log.w("puritty", "the font " + file + " cannot be read: " + unread); }
    }
    families.forEach((name, all) -> {
      try {
        Typeface it = name.isEmpty() ? null : Build.VERSION.SDK_INT < 29 ? Typeface.createFromFile(all.get(0)) : family(all);
        if (it != null && even(it)) brought.put(name, it);
      } catch (IOException | RuntimeException unread) { Log.w("puritty", "the font " + name + " cannot be used: " + unread); }
    });
    return brought;
  }
  /** A family's files as one, so that its own bold and italic are drawn; of a variable font, its regular and its bold. */
  private static Typeface family(List<File> files) throws IOException {
    FontFamily.Builder family = null;
    Set<FontStyle> had = new HashSet<>();
    for (File file : files) {
      float[] weights = weights(file);
      List<Font> fonts = new ArrayList<>();
      if (weights == null) fonts.add(new Font.Builder(file).build());
      else for (int w : new int[] {400, 700}) {
        float at = Math.max(weights[0], Math.min(weights[1], w));
        fonts.add(new Font.Builder(file).setFontVariationSettings("'wght' " + at).setWeight(w).build());
      }
      for (Font font : fonts) {
        if (!had.add(font.getStyle())) continue;
        if (family == null) family = new FontFamily.Builder(font); else family.addFont(font);
      }
    }
    return family == null ? null : new Typeface.CustomFallbackBuilder(family.build()).setSystemFallback("monospace").build();
  }

  /** A font's file brought in: "kept" and its family's name, or the word for why it is not. */
  static String[] keep(String called, InputStream in) throws IOException {
    if (!own.isDirectory() && !own.mkdirs()) throw new IOException("no folder for it: " + own);
    File part = File.createTempFile(".brought", "", own);
    try {
      try (OutputStream out = new FileOutputStream(part)) {
        byte[] some = new byte[65536];
        long all = 0;
        for (int n; (n = in.read(some)) > 0; out.write(some, 0, n)) if ((all += n) > MOST) return new String[] {"not", called};
      }
      try (RandomAccessFile it = new RandomAccessFile(part, "r")) {
        int begins = it.length() < 12 ? 0 : it.readInt();
        if (begins >>> 16 == 0x504B) return new String[] {"zip", called};
        if (begins != 0x00010000 && begins != 0x4F54544F && begins != 0x74746366 && begins != 0x74727565) return new String[] {"not", called};
      }
      String family;
      try {
        family = name(part, 0);
        Typeface it = new Typeface.Builder(part).build();
        if (family.isEmpty() || it == null) return new String[] {"not", called};
        if (!even(it)) return new String[] {"uneven", family};
      } catch (IOException | RuntimeException damaged) { Log.w("puritty", "not a font: " + called, damaged); return new String[] {"not", called}; }
      // By its own name, so that a newer file of the same takes its place; the one open stays as it was.
      String plain = called.replaceAll("[^\\p{L}\\p{N}._ -]", "_").replaceFirst("^\\.+", "");
      if (!part.renameTo(new File(own, plain.isEmpty() ? "font" : plain))) throw new IOException("it could not be given its name");
      synchronized (Fonts.class) { stamp = -1; }
      return new String[] {"kept", family};
    } finally { part.delete(); }
  }
  private static final long MOST = 64 << 20;

  /** Where a font's table is, its start before it for the offsets in a collection; -1 for none. */
  private static long table(RandomAccessFile in, int index, int tag) throws IOException {
    long start = 0;
    in.seek(0);
    if (in.readInt() == 0x74746366) { in.seek(12 + 4L * index); start = in.readInt() & 0xFFFFFFFFL; }
    in.seek(start + 4);
    int tables = in.readUnsignedShort();
    for (int t = 0; t < tables; t++) {
      in.seek(start + 12 + 16L * t);
      if (in.readInt() != tag) continue;
      in.skipBytes(4);
      return in.readInt() & 0xFFFFFFFFL;
    }
    return -1;
  }
  /** The lightest and the heaviest of a variable font; null for another. */
  private static float[] weights(File file) throws IOException {
    try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
      long at = table(in, 0, 0x66766172);
      if (at < 0) return null;
      in.seek(at + 4);
      int axes = in.readUnsignedShort();
      in.skipBytes(2);
      int count = in.readUnsignedShort(), size = in.readUnsignedShort();
      for (int a = 0; a < count; a++) {
        in.seek(at + axes + (long) a * size);
        if (in.readInt() != 0x77676874) continue;
        float least = in.readInt() / 65536f;
        in.skipBytes(4);
        return new float[] {least, in.readInt() / 65536f};
      }
      return null;
    }
  }
  /** The family's name in a font's `name` table, in English: its typographic one (16) before the older one (1). */
  private static String name(File file, int index) throws IOException {
    try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
      long at = table(in, index, 0x6E616D65);
      if (at < 0) return "";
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
        // one line, as the settings' file and the list have it
        String it = new String(text, StandardCharsets.UTF_16BE).replaceAll("\\p{Cntrl}", " ").trim();
        if (id == 16) return it;
        old = it;
      }
      return old;
    }
  }
}
