package org.puritty.window;

/**
 * What puritty asks of the system its window is on (docs/android.md AN14): the app's shell answers. Every call
 * comes from the program's thread, and none of them may wait for the user.
 */
public interface Screen {
  Painter painter();
  /** The window's size in pixels, and the pixels of an inch where a font's points are of 1/72 of one. */
  int width();
  int height();
  float dotsPerInch();
  /** These pixels of the window are to be shown again. */
  void shown(int x, int y, int width, int height);
  void title(String title);
  /** The pointer's shape, by Window.Pointer's order in packages/x11. */
  void pointer(int shape);
  /** Where a composing input method's own window belongs, in pixels. */
  void caret(int x, int y, int height);
  /** Whether there is something to type into now, which a screen's keyboard is for. */
  void typing(boolean on);
  /**
   * Where a finger can take hold of the selection: its first end's x and y and its last one's, a y of -1 for one out of
   * sight, or null for none; and the link it begins on, "" for none. Told at each frame.
   */
  void grips(int[] ends, String name, String link);
  void copy(String text);
  /** The clipboard's text, or null for none. */
  String clipboard();
  void bell();
  boolean notify(String title, String body);
  /** The hosts whose ssh sessions are open now: the process is to be kept while there are any. */
  void sessions(String[] hosts);
  boolean open(String link);
  /** The window shown again, when it was closed. */
  void show();
  /** puritty again with these arguments, in a window of its own; false when there are as many as can be. */
  boolean start(String[] args);
  /** The top of the files the device's apps share, "" when Android has not let puritty see them, or null when there is no asking. */
  String sharedFiles();
  /** Android's own page for letting puritty see them, opened. */
  void askFiles();
  /** Android's own page to choose a file, opened for a private key: Window.picked is to be told what came of it. */
  void pickKey();
  /** The same for fonts, which are kept as they are chosen: Window.picked is told the word for what came of it, and the family or why. */
  void pickFont();
  /** A remembered secret, or null for none. */
  String secret(String name) throws Exception;
  void keepSecret(String name, String secret) throws Exception;
  boolean forgetSecret(String name) throws Exception;
  String[] fonts();
  /** The family shown for a name: its own, or the one in its place. */
  String fontUsed(String family);
  /** The variables the program is to have, as name and value by turns: HOME, LANG, USER. */
  String[] environment();
}
