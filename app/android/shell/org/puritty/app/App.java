package org.puritty.app;

import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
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
  private App(Context context) { this.context = context; Trace.open(context); Fonts.own = new java.io.File(context.getFilesDir(), ".local/share/fonts"); }

  /** The Activity on the screen now. */
  void shownBy(Puritty activity, Terminal view) {
    Alive.window = WINDOWS.indexOf(activity.getClass());
    this.activity = activity; this.view = view; activity.setTitle(title);
    Alive.asked(context);
    wanted = false;
    letGo();
  }
  /** Closed for good is by its close button, or from the list of recent apps: Android tells of it only now, and the program is to end, or ask. */
  void leftBy(Puritty activity) {
    Trace.say("destroyed: finishing " + activity.isFinishing() + ", the one " + (this.activity == activity));
    if (this.activity != activity) return;
    this.activity = null; view = null;
    if (activity.isFinishing() && started) { again = activity.getClass(); Window.close(); }
  }
  private volatile Class<? extends Activity> again;
  private static final java.util.List<Class<? extends Activity>> HOLDERS = java.util.List.of(Again.class, Again2.class, Again3.class, Again4.class);
  private volatile boolean ending;
  private volatile boolean leaving;
  private boolean wanted;
  private volatile Activity holder;
  /** Where the window was, for it to come back there: a new one has a size of its own. */
  private android.graphics.Rect place;
  private boolean floating;
  /** Its place alone is not heeded where windows are full screen unless they say they float, for which the options have a name and no method. */
  private android.os.Bundle there() {
    if (place == null) return null;
    android.os.Bundle it = android.app.ActivityOptions.makeBasic().setLaunchBounds(place).toBundle();
    it.putInt("android.activity.windowingMode", floating ? 5 : 1);
    return it;
  }
  /** Being closed, and not gone yet: the last moment Android lets puritty open a window, which the question may need (docs/android.md AN25). */
  void leaving(Puritty it) {
    int window = WINDOWS.indexOf(it.getClass());
    Trace.say("leaving: finishing " + it.isFinishing() + ", hosts " + hosts.length + ", already " + leaving + ", window " + window + ", focus " + it.hasWindowFocus());
    if (activity != it || !it.isFinishing() || ending || leaving || hosts.length == 0 || window < 0) return;
    leaving = true;
    place = Build.VERSION.SDK_INT < 30 ? null : it.getWindowManager().getCurrentWindowMetrics().getBounds();
    floating = it.isInMultiWindowMode();
    Trace.say("was at " + place + ", several windows " + it.isInMultiWindowMode() + ", " + it.getResources().getConfiguration());
    context.startActivity(new Intent(context, HOLDERS.get(window)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_ANIMATION));
    main.postDelayed(this::letGo, 5000);
  }
  /** One that Android opens by itself, in a process with no program, has nothing to hold, and the process nothing to do: it would be taken for a window (`free`). */
  void held(Activity it) {
    Trace.say("holder made, leaving " + leaving);
    holder = it;
    if (!leaving) letGo();
    if (!started) main.postDelayed(() -> { if (!started && activity == null) System.exit(0); }, 500);
  }
  /** As the process ends. A holder left would have Android start the process again for it, so one still being made is waited for. */
  private void ended() {
    ending = true;
    Alive.asked(context);
    Alive.over(context);
    for (int i = 0; leaving && holder == null && i < 40; i++) android.os.SystemClock.sleep(25);
    for (Activity a : new Activity[] {activity, holder}) if (a != null) a.finishAndRemoveTask();
  }
  private void letGo() { leaving = false; Activity h = holder; holder = null; if (h != null) h.finishAndRemoveTask(); }
  /** The window, if the program asked for it and it is not there: refused before, it is let now. */
  void back() { Trace.say("back: wanted " + wanted + ", window there " + (activity != null)); if (wanted && activity == null) context.startActivity(new Intent(context, again).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), there()); }

  /** The program starts once the window has a size, since its first question is of the cells that fit. */
  void sized(int w, int h) {
    if (w <= 0 || h <= 0) return;
    width = w; height = h;
    Trace.say("sized " + w + " by " + h);
    if (started) { Window.sized(w, h); return; }
    Window.on(this);
    if (WINDOWS.contains(activity.getClass())) links = new Links(context, main);
    String[] arguments = activity.arguments();
    // When the program ends so does the process, and Android is not to start the Activity again.
    Runtime.getRuntime().addShutdownHook(new Thread(this::ended));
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
  /** Kept for a View made after it was told. */
  volatile boolean typing = true;
  @Override public void typing(boolean on) { typing = on; main.post(() -> { Terminal v = view; if (v != null) v.typing(on); }); }
  private int[] ends;
  private String linkName = "", link = "";
  @Override public void grips(int[] now, String name, String uri) {
    if (java.util.Arrays.equals(now, ends) && uri.equals(link)) return;
    ends = now; linkName = name; link = uri;
    main.post(() -> { Terminal v = view; if (v != null) v.grips(now, name, uri); });
  }
  @Override public void caret(int x, int y, int height) { Terminal v = view; if (v != null) v.post(() -> v.caret(x, y, height)); }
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
  @Override public boolean notify(String title, String body) { return Alive.said(context, title, body); }
  private String[] hosts = {};
  private Links links;
  @Override public void sessions(String[] hosts) { Trace.open = hosts.length > 0; main.post(() -> { this.hosts = hosts; if (links != null) links.open(hosts.length > 0); alive(); }); }
  /** Android's own question is asked once, when the first session opens: refused, the sessions are kept all the same, and nothing is shown. */
  void alive() {
    if (links != null) links.look();
    Alive.keep(context, hosts);
    Activity a = activity;
    if (hosts.length == 0 || a == null || Build.VERSION.SDK_INT < 33 || context.checkSelfPermission(Alive.MAY) == PackageManager.PERMISSION_GRANTED) return;
    SharedPreferences asked = context.getSharedPreferences("asked", Context.MODE_PRIVATE);
    if (asked.getBoolean(Alive.MAY, false)) return;
    asked.edit().putBoolean(Alive.MAY, true).apply();
    a.requestPermissions(new String[] {Alive.MAY}, 1);
  }
  @Override public boolean open(String link) {
    try { context.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(link)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
    catch (ActivityNotFoundException | SecurityException e) { return false; }
  }
  /** Android may refuse an app with no window another, and says so to nobody: then a notification asks in the window's place (docs/android.md AN23). */
  @Override public void show() {
    main.post(() -> {
      if (activity != null || again == null) return;
      wanted = true;
      back();
      main.postDelayed(() -> { if (activity == null) { Trace.say("no window came: a notification"); Alive.ask(context); } }, 1500);
    });
  }
  @Override public boolean start(String[] args) {
    // The settings already open are brought forward, as they are: the Activity is a singleTask.
    Class<?> window = args[0].equals("settings") ? Settings.class : free();
    if (window == null) {
      main.post(() -> android.widget.Toast.makeText(context, "puritty has " + WINDOWS.size() + " windows open, and can have no more", android.widget.Toast.LENGTH_LONG).show());
      return false;
    }
    context.startActivity(new Intent(context, window).putExtra(Puritty.ARGUMENTS, args).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    return true;
  }
  /** The windows of terminals, each a process of its own that ends with its program: Android has them named beforehand. */
  static final java.util.List<Class<? extends Puritty>> WINDOWS = java.util.List.of(Puritty.class, Puritty2.class, Puritty3.class, Puritty4.class);
  private final long[] given = new long[WINDOWS.size()];
  /** One whose process is not running, and that was not given in the last moments, when it may not run yet; or null. */
  private Class<?> free() {
    java.util.Set<String> running = new java.util.HashSet<>();
    for (android.app.ActivityManager.RunningAppProcessInfo p : context.getSystemService(android.app.ActivityManager.class).getRunningAppProcesses()) running.add(p.processName);
    long now = android.os.SystemClock.elapsedRealtime();
    for (int i = 0; i < given.length; i++) {
      if (running.contains(context.getPackageName() + (i == 0 ? "" : ":window" + (i + 1))) || given[i] != 0 && now - given[i] < 5000) continue;
      given[i] = now;
      return WINDOWS.get(i);
    }
    return null;
  }
  /** Before Android 11 the permission is another one, which puritty does not ask for. */
  @Override public String sharedFiles() {
    if (Build.VERSION.SDK_INT < 30) return null;
    return Environment.isExternalStorageManager() ? Environment.getExternalStorageDirectory().getPath() : "";
  }
  @Override public void askFiles() {
    if (Build.VERSION.SDK_INT < 30) return;
    main.post(() -> {
      Intent own = new Intent(android.provider.Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.fromParts("package", context.getPackageName(), null));
      try { context.startActivity(own.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
      catch (ActivityNotFoundException e) {
        // A system without a page for one app may have the list of them all.
        try { context.startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
        catch (ActivityNotFoundException none) { Log.w("puritty", "no page to allow files on", none); }
      }
    });
  }
  @Override public void pickKey() { pick(PICK); }
  @Override public void pickFont() { pick(PICK_FONTS); }
  /** Every kind of file is shown: a key has no kind of its own that every app gives it, and a font several. */
  private void pick(int what) {
    main.post(() -> {
      Activity a = activity;
      try {
        if (a == null) Window.picked(null, null);
        else a.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, what == PICK_FONTS)
          // where a browser or a cable puts one; a system without that folder opens where it would have
          .putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, android.provider.DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Download")), what);
      } catch (ActivityNotFoundException e) { Window.picked("", null); }
    });
  }
  static final int PICK = 2, PICK_FONTS = 3;
  /** What the page came to. The file may be another device's or a cloud's, so it is read on a thread of its own. */
  void picked(Uri file) {
    if (!started) return;
    if (file == null) { Window.picked(null, null); return; }
    new Thread(() -> {
      String name = called(context, file);
      try (java.io.InputStream in = context.getContentResolver().openInputStream(file)) {
        byte[] some = new byte[65536];
        int n = 0;
        for (int got; n < some.length && (got = in.read(some, n, some.length - n)) > 0; n += got) {}
        Window.picked(name, java.util.Arrays.copyOf(some, n));
      } catch (java.io.IOException | RuntimeException e) { Log.w("puritty", "the file was not read", e); Window.picked(name, null); }
    }, "picked").start();
  }
  static String called(Context context, Uri file) {
    try (android.database.Cursor c = context.getContentResolver().query(file, new String[] {android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
      if (c != null && c.moveToFirst() && !c.isNull(0)) return c.getString(0);
    } catch (RuntimeException e) { Log.w("puritty", "a file with no name", e); }
    return "";
  }
  /** Fonts chosen, several for a family's bold and italic: the first kept is told of, or why the first was not. */
  void pickedFonts(java.util.List<Uri> files) {
    if (!started) return;
    if (files.isEmpty()) { Window.picked(null, null); return; }
    new Thread(() -> {
      String[] said = null;
      for (Uri file : files) {
        String name = called(context, file);
        String[] it;
        try (java.io.InputStream in = context.getContentResolver().openInputStream(file)) { it = Fonts.keep(name, in); }
        catch (java.io.IOException | RuntimeException e) { Log.w("puritty", "the font was not kept", e); it = new String[] {"unkept", String.valueOf(e.getMessage())}; }
        if (said == null || it[0].equals("kept") && !said[0].equals("kept")) said = it;
      }
      Window.picked(said[0], said[1].getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }, "picked").start();
  }
  private boolean dropping;
  /** Files let go over the window, read on a thread of their own, as a cloud's may take a while. False when they are not taken. */
  boolean dropped(ClipData clip, android.view.DragEvent event) {
    java.util.List<Uri> files = new java.util.ArrayList<>();
    for (int i = 0; clip != null && i < clip.getItemCount(); i++) if (clip.getItemAt(i).getUri() != null) files.add(clip.getItemAt(i).getUri());
    Activity a = activity;
    if (files.isEmpty() || a == null || dropping) return false;
    android.view.DragAndDropPermissions leave = a.requestDragAndDropPermissions(event);
    dropping = true;
    Window.dropping();
    Runnable slow = () -> android.widget.Toast.makeText(context, "Reading what was dropped…", android.widget.Toast.LENGTH_LONG).show();
    main.postDelayed(slow, 1000);
    new Thread(() -> {
      java.util.List<String> not = new java.util.ArrayList<>();
      byte[] list = {};
      try { list = Dropped.list(context, files, not); }
      catch (RuntimeException e) { Log.w("puritty", "nothing dropped", e); }
      Window.dropped(list);
      main.post(() -> {
        main.removeCallbacks(slow);
        dropping = false;
        if (leave != null) leave.release();
        if (!not.isEmpty()) android.widget.Toast.makeText(context, "Could not be read, " + not.get(0), android.widget.Toast.LENGTH_LONG).show();
      });
    }, "dropped").start();
    return true;
  }
  /** The trace and a picture of the window, sent as files dropped are: to the tab's host, asked first where they go. */
  void sendTrace() {
    Activity a = activity; Terminal v = view;
    if (a == null || v == null || !started || !Trace.on() || dropping) return;
    Trace.say("the trace is sent");
    dropping = true;
    // Once the window is in front and drawn, the notifications gone from over it.
    main.postDelayed(() -> {
      android.graphics.Bitmap picture = android.graphics.Bitmap.createBitmap(Math.max(1, a.getWindow().getDecorView().getWidth()), Math.max(1, a.getWindow().getDecorView().getHeight()), android.graphics.Bitmap.Config.ARGB_8888);
      try { android.view.PixelCopy.request(a.getWindow(), picture, result -> traced(v, result == android.view.PixelCopy.SUCCESS ? picture : null), main); }
      catch (IllegalArgumentException e) { Log.w("puritty", "no picture of the window", e); traced(v, null); }
    }, 600);
  }
  private void traced(Terminal v, android.graphics.Bitmap picture) {
    Window.draggedOver(v.getWidth() / 2, v.getHeight() / 2);
    Window.dropping();
    new Thread(() -> {
      byte[] list = {};
      String not = null;
      try { list = Dropped.trace(context, picture); }
      catch (java.io.IOException | RuntimeException e) { Log.w("puritty", "no trace sent", e); not = e.getMessage(); }
      Window.dropped(list);
      String why = not;
      main.post(() -> { dropping = false; if (why != null) android.widget.Toast.makeText(context, "The trace could not be read, " + why, android.widget.Toast.LENGTH_LONG).show(); });
    }, "trace").start();
  }
  @Override public String secret(String name) throws Exception { return Secrets.read(context, name); }
  @Override public void keepSecret(String name, String secret) throws Exception { Secrets.keep(context, name, secret); }
  @Override public boolean forgetSecret(String name) throws Exception { return Secrets.forget(context, name); }
  @Override public String[] fonts() { return Fonts.names(); }
  @Override public String fontUsed(String family) { return Fonts.used(family); }
  @Override public String[] environment() {
    Locale l = Locale.getDefault();
    String home = context.getFilesDir().getPath();
    return new String[] {"HOME", home, "LANG", l.getLanguage() + (l.getCountry().isEmpty() ? "" : "_" + l.getCountry()) + ".UTF-8", "TMPDIR", context.getCacheDir().getPath()};
  }
}
