package org.puritty.app;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import org.puritty.window.Window;

/** The Activity: a window for the one View. */
public class Puritty extends Activity {
  private App app;

  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    app = App.of(this);
    Trace.say("made " + getClass().getSimpleName() + ", several windows " + isInMultiWindowMode() + ", " + getResources().getConfiguration());
    Terminal view = new Terminal(this, app.drawing);
    android.widget.FrameLayout around = new android.widget.FrameLayout(this);
    around.setBackgroundColor(0xFF1D1F21);
    KeyRow row = view.row = new KeyRow(this, view);
    row.setVisibility(view.rowWanted(false) ? View.VISIBLE : View.GONE);
    // From Android 15 a window reaches under the system's bars, so the View is kept out from under them.
    around.setOnApplyWindowInsetsListener((v, insets) -> {
      if (Build.VERSION.SDK_INT >= 30) {
        int bars = WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout();
        android.graphics.Insets in = insets.getInsets(bars | WindowInsets.Type.ime());
        if (tooTall(in.bottom)) in = insets.getInsets(bars);
        v.setPadding(in.left, in.top, in.right, in.bottom);
      } else v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(), insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
      return insets;
    });
    // Before Android 15 the window makes room for the keyboard itself and tells no View of it, but it is laid out again.
    around.getViewTreeObserver().addOnGlobalLayoutListener(() -> {
      WindowInsets root = around.getRootWindowInsets();
      int now = view.rowWanted(keyboardUp(root)) ? View.VISIBLE : View.GONE;
      if (row.getVisibility() != now) row.setVisibility(now);
    });
    android.widget.LinearLayout both = new android.widget.LinearLayout(this);
    both.setOrientation(android.widget.LinearLayout.VERTICAL);
    both.addView(view, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
    both.addView(row, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));
    around.addView(both);
    setContentView(around);
    app.shownBy(this, view);
    view.typing(app.typing);
    low(row);
    view.requestFocus();
    asked(getIntent());
  }
  private KeyRow row;
  /** A phone held sideways has few rows to spare: the system's bar at the top goes, and comes back for a while by a drag from the edge. */
  private void low(KeyRow it) {
    row = it;
    boolean low = getResources().getConfiguration().screenHeightDp < 480;
    row.low(low);
    if (Build.VERSION.SDK_INT < 30) return;
    android.view.WindowInsetsController bars = getWindow().getInsetsController();
    if (bars == null) return;
    bars.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    if (low && !isInMultiWindowMode()) bars.hide(WindowInsets.Type.statusBars()); else bars.show(WindowInsets.Type.statusBars());
  }
  @Override public void onConfigurationChanged(android.content.res.Configuration now) { Trace.say("changed: " + now); super.onConfigurationChanged(now); low(row); }
  boolean keyboardUp() { return keyboardUp(getWindow().getDecorView().getRootWindowInsets()); }
  /** Whether a keyboard is on the screen: with a real one, a method may be there with no height, or a strip of its words alone. */
  private boolean keyboardUp(WindowInsets root) {
    if (Build.VERSION.SDK_INT < 30 || root == null || !root.isVisible(WindowInsets.Type.ime())) return false;
    int height = root.getInsets(WindowInsets.Type.ime()).bottom;
    return !tooTall(height) && height - root.getInsets(WindowInsets.Type.systemBars()).bottom > 100 * getResources().getDisplayMetrics().density;
  }
  /** A keyboard that says it takes nearly the whole window is over it, or wrong: puritty is not to be left with nothing. */
  private boolean tooTall(int keyboard) { return keyboard > getResources().getDisplayMetrics().heightPixels * 4 / 5; }
  @Override protected void onNewIntent(Intent intent) { super.onNewIntent(intent); asked(intent); }
  /** The notification's Close: as the window's close button, which asks. And a trace build's Send trace. */
  private void asked(Intent intent) {
    if (intent.getBooleanExtra(Alive.TRACE, false)) { intent.removeExtra(Alive.TRACE); app.sendTrace(); }
    if (!intent.getBooleanExtra(Alive.CLOSE, false)) return;
    intent.removeExtra(Alive.CLOSE);
    if (App.started()) Window.close();
  }
  /** A session opened while Android let nothing start is kept from now on. */
  @Override protected void onResume() { Trace.say("resumed"); super.onResume(); app.alive(); }
  @Override public void onRequestPermissionsResult(int request, String[] names, int[] results) { super.onRequestPermissionsResult(request, names, results); app.alive(); }
  @Override protected void onActivityResult(int request, int result, Intent data) {
    super.onActivityResult(request, result, data);
    if (request == App.PICK_FONTS) {
      java.util.List<android.net.Uri> files = new java.util.ArrayList<>();
      android.content.ClipData all = result == RESULT_OK && data != null ? data.getClipData() : null;
      if (all != null) for (int i = 0; i < all.getItemCount(); i++) files.add(all.getItemAt(i).getUri());
      else if (result == RESULT_OK && data != null && data.getData() != null) files.add(data.getData());
      app.pickedFonts(files);
    }
    if (request == App.PICK) app.picked(result == RESULT_OK && data != null ? data.getData() : null);
  }
  /** What the program is started with. */
  String[] arguments() { String[] it = getIntent().getStringArrayExtra(ARGUMENTS); return it == null ? new String[0] : it; }
  static final String ARGUMENTS = "arguments";
  void sized(int width, int height) { app.sized(width, height); }
  /** A window not in front when it is closed is paused already, and hears of it here in onStop. */
  @Override protected void onPause() { Trace.say("paused"); app.leaving(this); super.onPause(); }
  @Override protected void onStop() { Trace.say("stopped"); app.leaving(this); super.onStop(); }
  @Override protected void onDestroy() { app.leftBy(this); super.onDestroy(); }
  /** Back leaves puritty running, as another app opened over it would. */
  @SuppressWarnings("deprecation")
  @Override public void onBackPressed() { moveTaskToBack(true); }
}
