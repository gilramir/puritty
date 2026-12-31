package org.puritty.app;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowInsets;
import org.puritty.window.Window;

/** The Activity: a window for the one View. */
public class Puritty extends Activity {
  private App app;

  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    app = App.of(this);
    Terminal view = new Terminal(this, app.drawing);
    android.widget.FrameLayout around = new android.widget.FrameLayout(this);
    around.setBackgroundColor(0xFF1D1F21);
    // From Android 15 a window reaches under the system's bars, so the View is kept out from under them.
    around.setOnApplyWindowInsetsListener((v, insets) -> {
      if (Build.VERSION.SDK_INT >= 30) {
        android.graphics.Insets in = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
        v.setPadding(in.left, in.top, in.right, in.bottom);
      } else v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(), insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
      return insets;
    });
    around.addView(view);
    setContentView(around);
    app.shownBy(this, view);
    view.requestFocus();
    asked(getIntent());
  }
  @Override protected void onNewIntent(Intent intent) { super.onNewIntent(intent); asked(intent); }
  /** The notification's Close: as the window's close button, which asks. */
  private void asked(Intent intent) {
    if (!intent.getBooleanExtra(Alive.CLOSE, false)) return;
    intent.removeExtra(Alive.CLOSE);
    if (App.started()) Window.close();
  }
  /** A session opened while Android let nothing start is kept from now on. */
  @Override protected void onResume() { super.onResume(); app.alive(); }
  @Override public void onRequestPermissionsResult(int request, String[] names, int[] results) { super.onRequestPermissionsResult(request, names, results); app.alive(); }
  @Override protected void onActivityResult(int request, int result, Intent data) {
    super.onActivityResult(request, result, data);
    if (request == App.PICK) app.picked(result == RESULT_OK && data != null ? data.getData() : null);
  }
  /** What the program is started with. */
  String[] arguments() { String[] it = getIntent().getStringArrayExtra(ARGUMENTS); return it == null ? new String[0] : it; }
  static final String ARGUMENTS = "arguments";
  void sized(int width, int height) { app.sized(width, height); }
  @Override protected void onDestroy() { app.leftBy(this); super.onDestroy(); }
  /** Back leaves puritty running, as another app opened over it would. */
  @SuppressWarnings("deprecation")
  @Override public void onBackPressed() { moveTaskToBack(true); }
}
