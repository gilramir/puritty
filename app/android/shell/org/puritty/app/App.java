package org.puritty.app;

import android.app.Activity;
import android.content.*;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.PointerIcon;
import java.util.Locale;
import org.puritty.window.Painter;
import org.puritty.window.Screen;
import org.puritty.window.Window;

/** The program and its Screen, which outlive an Activity that Android closes and makes again. */
final class App implements Screen {
  private static App it;
  private static volatile boolean started;
  static App of(Context context) { if (it == null) it = new App(context.getApplicationContext()); return it; }
  static boolean started() { return started; }

  final Drawing drawing = new Drawing();
  private final Context context;
  private final Handler main = new Handler(Looper.getMainLooper());
  private volatile Puritty activity;
  private volatile Terminal view;
  private volatile int width, height;
  private volatile String title = "puritty";
  private App(Context context) { this.context = context; }

  /** The Activity on the screen now. */
  void shownBy(Puritty activity, Terminal view) { this.activity = activity; this.view = view; activity.setTitle(title); }
  /** Closed for good is by its close button, or from the list of recent apps: Android tells of it only now, and the program is to end, or ask. */
  void leftBy(Puritty activity) {
    if (this.activity != activity) return;
    this.activity = null; view = null;
    if (activity.isFinishing() && started) { again = activity.getClass(); Window.close(); }
  }
  private volatile Class<? extends Activity> again;

  /** The program starts once the window has a size, since its first question is of the cells that fit. */
  void sized(int w, int h) {
    if (w <= 0 || h <= 0) return;
    width = w; height = h;
    if (started) { Window.sized(w, h); return; }
    Window.on(this);
    String[] arguments = activity.arguments();
    // When the program ends so does the process, and Android is not to start the Activity again.
    Runtime.getRuntime().addShutdownHook(new Thread(() -> { Activity a = activity; if (a != null) a.finishAndRemoveTask(); }));
    new Thread(() -> {
      try { geng.Main.main(arguments); }
      catch (Throwable e) { Log.e("puritty", "the program did not start", e); }
    }, "puritty").start();
    started = true;
  }

  @Override public Painter painter() { return drawing; }
  @Override public int width() { return width; }
  @Override public int height() { return height; }
  /** An inch as a desktop's 96 pixels at a scale of 1, so that a font's size in points looks as it does there. */
  @Override public float dotsPerInch() { return 96 * context.getResources().getDisplayMetrics().density; }
  @Override public void shown(int x, int y, int w, int h) { Terminal v = view; if (v != null) v.postInvalidate(x, y, x + w, y + h); }
  @Override public void title(String it) { title = it; main.post(() -> { Activity a = activity; if (a != null) a.setTitle(it); }); }
  private static final int[] SHAPES = {PointerIcon.TYPE_TEXT, PointerIcon.TYPE_ARROW, PointerIcon.TYPE_HORIZONTAL_DOUBLE_ARROW, PointerIcon.TYPE_VERTICAL_DOUBLE_ARROW,
    PointerIcon.TYPE_TOP_LEFT_DIAGONAL_DOUBLE_ARROW, PointerIcon.TYPE_TOP_RIGHT_DIAGONAL_DOUBLE_ARROW, PointerIcon.TYPE_GRABBING, PointerIcon.TYPE_HAND};
  @Override public void pointer(int shape) { main.post(() -> { Terminal v = view; if (v != null) v.setPointerIcon(PointerIcon.getSystemIcon(context, SHAPES[shape])); }); }
  @Override public void caret(int x, int y, int height) {}
  private ClipboardManager clips() { return context.getSystemService(ClipboardManager.class); }
  @Override public void copy(String text) { main.post(() -> { try { clips().setPrimaryClip(ClipData.newPlainText("puritty", text)); } catch (RuntimeException e) { Log.w("puritty", "not copied", e); } }); }
  @Override public String clipboard() {
    try {
      ClipData clip = clips().getPrimaryClip();
      CharSequence text = clip == null || clip.getItemCount() == 0 ? null : clip.getItemAt(0).coerceToText(context);
      return text == null ? null : text.toString();
    } catch (RuntimeException e) { Log.w("puritty", "nothing pasted", e); return null; }
  }
  @Override public void bell() { main.post(() -> { try { new android.media.ToneGenerator(android.media.AudioManager.STREAM_NOTIFICATION, 60).startTone(android.media.ToneGenerator.TONE_PROP_BEEP, 120); } catch (RuntimeException e) { Log.w("puritty", "no bell", e); } }); }
  /** Asking to is step 5's (AN8). */
  @Override public boolean notify(String title, String body) { return false; }
  @Override public boolean open(String link) {
    try { context.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(link)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
    catch (ActivityNotFoundException | SecurityException e) { return false; }
  }
  @Override public void show() {
    main.post(() -> { if (activity == null && again != null) context.startActivity(new Intent(context, again).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); });
  }
  @Override public boolean start(String[] args) {
    if (!args[0].equals("settings")) return false;
    // A window already open is brought forward, as it is: the Activity is a singleTask.
    context.startActivity(new Intent(context, Settings.class).putExtra(Settings.ARGUMENTS, args).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    return true;
  }
  @Override public String[] fonts() { return new String[] {"monospace"}; }
  @Override public String fontUsed(String family) { return Drawing.used(family); }
  @Override public String[] environment() {
    Locale l = Locale.getDefault();
    String home = context.getFilesDir().getPath();
    return new String[] {"HOME", home, "LANG", l.getLanguage() + (l.getCountry().isEmpty() ? "" : "_" + l.getCountry()) + ".UTF-8", "TMPDIR", context.getCacheDir().getPath()};
  }
}
