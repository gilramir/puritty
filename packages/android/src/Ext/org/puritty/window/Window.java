package org.puritty.window;

import geng.Task;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

/**
 * puritty's one window on Android (docs/android.md AN14): the rows of this package's modules, and the queue of
 * what happened, whose records are the ones packages/x11's Window decodes. The app's shell gives the Screen
 * before the program starts, and tells of sizes, keys and the pointer from its own thread.
 */
public final class Window {
  private Window() {}

  private static Screen screen;
  private static Frames frames;
  /** Held while the picture is drawn on, and by the shell while it shows it. */
  public static final Object PAINT = new Object();

  public static void on(Screen it) { screen = it; frames = new Frames(it.painter()); }

  private static byte[] utf8(String s) { return s.getBytes(StandardCharsets.UTF_8); }
  private static String text(byte[] b) { return new String(b, StandardCharsets.UTF_8); }

  // THE QUEUE

  private static final Object QUEUE = new Object();
  private static final ByteArrayOutputStream queue = new ByteArrayOutputStream();
  private static byte[] motion;
  private static Task.Post post;
  /** The program's thread's. */
  private static Task.Wait pending;

  /** From any thread. A motion waits apart, so that a later one takes its place. */
  private static void record(byte[] it, boolean moves) {
    synchronized (QUEUE) {
      boolean was = queue.size() > 0 || motion != null;
      if (moves) motion = it;
      else { settle(); queue.write(it, 0, it.length); }
      if (!was && post != null) post.send(Window::wake);
    }
  }
  private static void settle() { if (motion != null) { queue.write(motion, 0, motion.length); motion = null; } }
  private static void wake() { Task.Wait w = pending; pending = null; if (w != null) w.succeed(1); }
  private static byte[] bytes(int... all) { byte[] b = new byte[all.length]; for (int i = 0; i < b.length; i++) b[i] = (byte) all[i]; return b; }
  private static byte[] with(byte[] head, byte[] tail) { byte[] b = java.util.Arrays.copyOf(head, head.length + tail.length); System.arraycopy(tail, 0, b, head.length, tail.length); return b; }

  public static Task events() {
    return Task.binding(wait -> {
      synchronized (QUEUE) { if (queue.size() > 0 || motion != null) { wait.succeed(1); return null; } }
      pending = wait;
      return () -> { pending = null; return null; };
    });
  }
  public static Task take() {
    return row(() -> { synchronized (QUEUE) { settle(); byte[] all = queue.toByteArray(); queue.reset(); return all; } });
  }

  private interface Row { Object run(); }
  private static Task row(Row it) { return Task.binding(wait -> { wait.succeed(it.run()); return null; }); }

  // SIZE

  private static int paddingX, paddingY, padX, padY, atX, atY, wide, high, cols = -1, rows = -1;
  private static float pixels(int points) { return points * screen.dotsPerInch() / 72; }
  private static int cell() { return frames.cell.width << 16 | frames.cell.height; }

  /** Under PAINT: the cells that fit, centered in what they leave, and told when they changed or `again`. */
  private static void fit(boolean again) {
    if (frames.cell == null) return;
    int width, height, c, r;
    synchronized (QUEUE) {
      padX = Math.round(pixels(paddingX)); padY = Math.round(pixels(paddingY));
      width = Math.max(0, wide - 2 * padX); height = Math.max(0, high - 2 * padY);
      c = Math.max(1, Math.min(65535, width / frames.cell.width)); r = Math.max(1, Math.min(65535, height / frames.cell.height));
      atX = padX + Math.max(0, width - c * frames.cell.width) / 2;
      atY = padY + Math.max(0, height - r * frames.cell.height) / 2;
      if (c == cols && r == rows && !again) return;
      cols = c; rows = r;
      record(bytes(2, c >> 8, c, r >> 8, r), false);
    }
  }
  /** The shell's: the window has this size now. */
  public static void sized(int width, int height) {
    synchronized (PAINT) {
      synchronized (QUEUE) { wide = width; high = height; }
      fit(false);
    }
    screen.shown(0, 0, width, height);
  }
  /** Where the picture's corner is in the window, and the color around it. The shell asks under PAINT. */
  public static int left() { return atX; }
  public static int top() { return atY; }
  public static int around() { return frames.background(); }

  private static int font(int points, byte[] family, byte[] language) {
    Painter.Metrics m = screen.painter().font(text(family), text(language), pixels(Math.max(4, Math.min(200, points))));
    if (m == null) return -1;
    frames.font(m);
    fit(true);
    frames.resize(cols, rows);
    return cell();
  }
  private static byte[] family = {}, language = {};
  public static Task open(int c, int r, int points, byte[] font, byte[] lang, int cap, byte[] title, int x, int y) {
    return row(() -> {
      post = new Task.Post();
      synchronized (QUEUE) { wide = screen.width(); high = screen.height(); paddingX = x; paddingY = y; }
      screen.title(text(title));
      return refont(points, font, lang, cap);
    });
  }
  private static Object refont(int points, byte[] font, byte[] lang, int cap) {
    int cell;
    synchronized (PAINT) {
      cell = font(points, font, lang);
      if (cell >= 0) { family = font; language = lang; }
    }
    all();
    return cell;
  }
  private static void all() { screen.shown(0, 0, screen.width(), screen.height()); }
  public static Task setFont(int points, byte[] font, byte[] lang, int cap) { return row(() -> refont(points, font, lang, cap)); }
  public static Task zoom(int points) { return row(() -> refont(points, family, language, 0)); }
  /** The window's size is Android's to give, so what fits it is told again instead. */
  public static Task resize(int c, int r) { return row(() -> { synchronized (PAINT) { fit(true); } return 0; }); }
  public static Task padding(int x, int y) {
    return row(() -> {
      synchronized (PAINT) { synchronized (QUEUE) { paddingX = x; paddingY = y; } fit(true); }
      all();
      return 0;
    });
  }

  // DRAWING

  private static int around;
  public static Task draw(byte[] list) {
    return row(() -> {
      byte[] ink;
      boolean margins;
      synchronized (PAINT) {
        ink = frames.draw(list);
        margins = frames.sized || frames.background() != around;
        around = frames.background();
      }
      if (margins) all();
      else if (frames.last >= frames.first) screen.shown(atX, atY + frames.first * frames.cell.height, frames.cols * frames.cell.width, (frames.last - frames.first + 1) * frames.cell.height);
      return with(new byte[1], ink);
    });
  }
  public static Task interfaceFont(byte[] name) { return row(() -> { synchronized (PAINT) { screen.painter().interfaceFont(text(name)); } return 0; }); }
  public static Task ligatures(int on) { return row(() -> { synchronized (PAINT) { screen.painter().ligatures(on != 0); } return 0; }); }
  public static int width(byte[] it, int size) { synchronized (PAINT) { return screen.painter().measure(text(it), null, size); } }

  // WHAT THE SHELL TELLS

  public static void focused(boolean on) { record(bytes(3, on ? 1 : 0), false); }
  public static void close() { record(bytes(4), false); }
  /** Text of an input method's: committed, or being composed; and the end of that. */
  public static void commit(String it) { byte[] b = cut(it); record(with(bytes(5, b.length >> 8, b.length), b), false); }
  private static int composing;
  public static void compose(String it) {
    byte[] b = cut(it);
    int count = it.codePointCount(0, it.length()), was = composing;
    composing = count;
    record(with(bytes(6, count >> 8, count, 0, 0, was >> 8, was, b.length >> 8, b.length), with(b, bytes(0, 0))), false);
  }
  public static void composed() { if (composing == 0) return; composing = 0; record(bytes(7), false); }
  private static byte[] cut(String it) { byte[] b = utf8(it); return b.length <= 65535 ? b : new byte[0]; }

  /**
   * A key: action 0 released, 1 pressed, 2 repeated; Android's key code and Linux's, its meta state; the character
   * its layout has for it with Shift, Caps Lock and AltGr as they are, or a dead key's accent; and with none of them.
   */
  public static void key(int action, int android, int scan, int meta, int character, boolean dead, int plain, boolean level3) {
    int mods = Keys.mods(meta, level3), sym = Keys.sym(android, mods), consumed = 0, unshifted = plain, typed = 0;
    if (dead) { sym = Keys.characterSym(character); consumed = 1; }
    else if (sym != 0) {
      typed = Keys.text(sym);
      if (Keys.pad(android)) { consumed = 1 | 32; unshifted = 0; } else unshifted = Keys.text(Keys.sym(android, 0));
      if (android == 61) consumed = 1;
    } else {
      sym = Keys.characterSym(character);
      typed = character;
      if (character != plain && (mods & 1) != 0) consumed |= 1;
      if (character != plain && (mods & 16) != 0) consumed |= 16;
    }
    byte[] b = action == 0 || typed == 0 ? new byte[0] : utf8(new String(Character.toChars(typed)));
    int code = Keys.code(android, scan);
    record(with(bytes(1, action, code, mods >> 8, mods, consumed >> 8, consumed, unshifted >> 24, unshifted >> 16, unshifted >> 8, unshifted, sym >> 24, sym >> 16, sym >> 8, sym, b.length), b), false);
  }

  private static volatile boolean everyMotion;
  private static volatile int held;
  /** The pointer: action 0 pressed, 1 released, 2 moved; Ghostty's button; its place in the window. */
  public static void pointer(int action, int button, int meta, int x, int y) {
    if (action == 0 && button < 4) held |= 1 << button;
    if (action == 1) held &= ~(1 << button);
    if (action == 2 && held == 0 && !everyMotion) return;
    if (action == 2 && button == 0) for (int b = 1; b < 4 && button == 0; b++) if ((held & 1 << b) != 0) button = b;
    int mods = Keys.mods(meta, false), width, height, px, py;
    synchronized (QUEUE) {
      if (frames == null || frames.cell == null) return;
      px = x - atX; py = y - atY; width = Math.max(0, wide - 2 * padX); height = Math.max(0, high - 2 * padY);
    }
    int w = frames.cell.width, h = frames.cell.height;
    record(bytes(9, action, button, mods >> 8, mods, px >> 8, px, py >> 8, py, width >> 8, width, height >> 8, height, w >> 8, w, h >> 8, h), action == 2);
  }
  private static volatile boolean fingers;
  /** Whether fingers are what presses the window: said as it changes, and asked as a session begins, which the host list before it is not. */
  public static void fingers(boolean on) { if (on == fingers) return; fingers = on; if (post != null) record(bytes(20, on ? 1 : 0), false); }
  private static volatile boolean finger;
  /** What pressed the window last, said at each press. */
  public static void pressedBy(boolean it) { finger = it; }
  public static Task pressedByFinger() { return row(() -> finger ? 1 : 0); }
  public static Task byFingers() { return row(() -> fingers ? 1 : 0); }
  /** An end of the selection is under a finger: its motions and its release are the pointer's after this. */
  public static void gripped(boolean last) { held |= 2; record(bytes(21, last ? 1 : 0), false); }
  public static int cellWidth() { return frames.cell == null ? 1 : frames.cell.width; }
  public static int cellHeight() { return frames.cell == null ? 1 : frames.cell.height; }
  /** A finger drawn across the window: to the next tab, or the one before. */
  public static void swiped(boolean next) { record(bytes(19, next ? 1 : 0), false); }
  /** The device woke, and has a network, so what was connected before can be asked whether it still is (docs/android.md AN29). */
  public static void woke() { record(bytes(22), false); }
  private static volatile int network;
  /** Kept too, for a session to ask of as it begins: the host list before it has taken what was told. */
  public static void network(boolean present, boolean chromebook) {
    network = 1 | (present ? 2 : 0) | (chromebook ? 4 : 0);
    record(bytes(23, present ? 1 : 0, chromebook ? 1 : 0), false);
  }
  public static void pointerLeft() { record(bytes(18), false); }

  /** Another app's files over the window, and gone from it. */
  public static void draggedOver(int x, int y) {
    int px, py, width, height;
    synchronized (QUEUE) {
      if (frames == null || frames.cell == null) return;
      px = x - atX; py = y - atY; width = Math.max(0, wide - 2 * padX); height = Math.max(0, high - 2 * padY);
    }
    int w = frames.cell.width, h = frames.cell.height;
    record(bytes(15, px >> 8, px, py >> 8, py, width >> 8, width, height >> 8, height, w >> 8, w, h >> 8, h), true);
  }
  public static void dragLeft() { record(bytes(16), false); }
  private static byte[] droppedList = {};
  /** They were let go, and are being read: the tab they are for is the one shown now. */
  public static void dropping() { record(bytes(17, 1), false); }
  /** Their list, as X11 gives it. */
  public static void dropped(byte[] list) { synchronized (QUEUE) { droppedList = list; record(bytes(17, 0), false); } }
  public static Task takeDropped() { return row(() -> { synchronized (QUEUE) { byte[] it = droppedList; droppedList = new byte[0]; return it; } }); }

  // WHAT THE PROGRAM ASKS

  public static Task motion(int all) { return row(() -> { everyMotion = all != 0; return 0; }); }
  public static Task pointerShape(int shape) { return row(() -> { screen.pointer(shape); return 0; }); }
  public static Task title(byte[] title) { return row(() -> { screen.title(text(title)); return 0; }); }
  public static Task spot(int x, int y) {
    return row(() -> { screen.caret(atX + x * frames.cell.width, atY + y * frames.cell.height, frames.cell.height); return 0; });
  }
  public static Task typing(int on) { return row(() -> { screen.typing(on != 0); return 0; }); }
  public static Task grips(int shown, int firstX, int firstY, int lastX, int lastY, byte[] name, byte[] uri) {
    return row(() -> {
      screen.grips(shown == 0 ? null : new int[] {atX + firstX, firstY < 0 ? -1 : atY + firstY, atX + lastX, lastY < 0 ? -1 : atY + lastY}, text(name), text(uri));
      return 0;
    });
  }
  public static Task sound(int id, int volume) { return row(() -> { if (id >= 0 && id < 2 || volume == 0) return 0; screen.bell(); return 1; }); }
  /** Always as large as Android lets it be, and nothing to change. */
  public static Task maximized(int want) { return row(() -> 1); }

  private static volatile byte[] primary = {}, pasted = {};
  public static Task select(int which, byte[] it) { return row(() -> { if (which == 0) primary = it; else screen.copy(text(it)); return 0; }); }
  public static Task paste(int which) {
    return row(() -> {
      String clip = which == 0 ? null : screen.clipboard();
      pasted = which == 0 ? primary : clip == null ? new byte[0] : utf8(clip);
      record(bytes(11, 0), false);
      return 1;
    });
  }
  /** The shell's own Copy and Paste, for a finger. */
  public static void copySelected() { byte[] it = primary; if (it.length > 0) screen.copy(text(it)); }
  public static void pasteClipboard() {
    String clip = screen.clipboard();
    if (clip == null || clip.isEmpty()) return;
    pasted = utf8(clip);
    record(bytes(11, 0), false);
  }
  public static Task pasted() { return row(() -> { byte[] it = pasted; pasted = new byte[0]; return it; }); }

  public static Task fonts() { return row(() -> utf8(String.join("\n", screen.fonts()))); }
  public static Task fontUsed(byte[] name) { return row(() -> utf8(screen.fontUsed(text(name)))); }

  // PHONE

  public static Task environment() {
    return row(() -> { String[] all = screen.environment(); byte[][] out = new byte[all.length][]; for (int i = 0; i < out.length; i++) out[i] = utf8(all[i]); return out; });
  }
  public static Task notify(byte[] title, byte[] body) { return row(() -> screen.notify(text(title), text(body)) ? 1 : 0); }
  /** 1 once Android has said anything of its network, 2 for one there, 4 on a Chromebook. */
  public static Task networkNow() { return row(() -> network); }
  public static Task show() { return row(() -> { screen.show(); return 0; }); }
  public static Task start(byte[] args) { return row(() -> screen.start(text(args).split("\n")) ? 1 : 0); }
  public static Task sessions(byte[] hosts) { return row(() -> { screen.sessions(hosts.length == 0 ? new String[0] : text(hosts).split("\n")); return 0; }); }
  public static Task sharedFiles() { return row(() -> { String at = screen.sharedFiles(); return at == null ? new byte[][] {} : new byte[][] {utf8(at)}; }); }
  public static Task askFiles() { return row(() -> { screen.askFiles(); return 0; }); }
  private static final Object PICK = new Object();
  private static byte[][] key;
  private static Task.Wait picking;
  /** The shell's, from any thread: the chosen file's name and what it holds, null for one not read; no name for none chosen. */
  public static void picked(String name, byte[] text) {
    synchronized (PICK) { key = name == null ? new byte[][] {} : text == null ? new byte[][] {utf8(name)} : new byte[][] {utf8(name), text}; }
    if (post != null) post.send(() -> { Task.Wait w = picking; picking = null; if (w != null) w.succeed(1); });
  }
  public static Task pickKey() { return row(() -> { synchronized (PICK) { key = null; } screen.pickKey(); return 0; }); }
  public static Task pickFont() { return row(() -> { synchronized (PICK) { key = null; } screen.pickFont(); return 0; }); }
  public static Task keyPicked() {
    return Task.binding(wait -> {
      synchronized (PICK) { if (key != null) { wait.succeed(1); return null; } }
      picking = wait;
      return () -> { picking = null; return null; };
    });
  }
  public static Task takeKey() { return row(() -> { synchronized (PICK) { byte[][] it = key; key = null; return it == null ? new byte[][] {} : it; } }); }

  private static String why(Exception e) { return e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage(); }
  /** Nothing for none, why it could not be read, or an empty text and the secret. */
  public static Task secret(byte[] name) {
    return row(() -> {
      try { String it = screen.secret(text(name)); return it == null ? new byte[][] {} : new byte[][] {{}, utf8(it)}; }
      catch (Exception e) { return new byte[][] {utf8(why(e))}; }
    });
  }
  public static Task keepSecret(byte[] name, byte[] secret) {
    return row(() -> { try { screen.keepSecret(text(name), text(secret)); return new byte[0]; } catch (Exception e) { return utf8(why(e)); } });
  }
  public static Task forgetSecret(byte[] name) { return row(() -> { try { return screen.forgetSecret(text(name)) ? 1 : 0; } catch (Exception e) { return 0; } }); }
  public static Task openLink(byte[] link) { return row(() -> screen.open(text(link)) ? 1 : 0); }
}
