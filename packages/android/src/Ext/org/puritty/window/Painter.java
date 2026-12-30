package org.puritty.window;

/**
 * What Frames draws with (docs/android.md AN14): the app's shell gives one over Android's Canvas. Every call
 * comes from the program's thread, under Window's paint lock. Colors are 0xRRGGBB.
 */
public interface Painter {
  /** A cell in pixels and its baseline; where the underline is below it, the strikethrough above it, and how thick they are. */
  final class Metrics {
    public final int width, height, ascent, underline, strike, thick;
    public Metrics(int width, int height, int ascent, int underline, int strike, int thick) {
      this.width = Math.max(1, width); this.height = Math.max(1, height); this.ascent = ascent;
      this.underline = Math.max(1, underline); this.strike = strike; this.thick = Math.max(1, thick);
    }
  }

  /** The terminal's font from now on. */
  Metrics font(String family, String language, float pixels);
  void ligatures(boolean on);
  /** A new picture to draw on, of this many pixels. */
  void target(int width, int height);
  void fill(int rgb, int x, int y, int width, int height);
  /** A color through a mask: a byte of coverage a pixel. */
  void mask(int rgb, byte[] alpha, int width, int height, int x, int y);
  /** The rows of pixels from `from` moved to `to`. */
  void scroll(int from, int to, int height);
  /** What is drawn until the next unclip stays in this rectangle. */
  void clip(int x, int y, int width, int height);
  void unclip();

  /** Whether the terminal's font has the character, one cell wide, so that a run of such may be drawn at once. */
  boolean plain(int point, int variant);
  /** Characters of the terminal's font, or whatever has them, from a pen; variant 1 is bold and 2 italic. Kept within `box` pixels where that is not 0. */
  void text(String text, int variant, int rgb, int x, int baseline, int box);
  /** Where that text's ink is from its pen: left, top, right, bottom. */
  int[] ink(String text, int variant, int box);

  void interfaceFont(String family);
  int measure(String text, String family, int pixels);
  void interfaceText(String text, String family, int pixels, int rgb, int x, int baseline);

  /** A picture kept, of pixels as 0xAARRGGBB, not premultiplied. */
  Object picture(int[] argb, int width, int height);
  void picture(Object picture, int sx, int sy, int sw, int sh, int dx, int dy, int dw, int dh);
  void forget(Object picture);
}
