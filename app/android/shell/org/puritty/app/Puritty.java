package org.puritty.app;

import android.app.Activity;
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
  }
  /** What the program is started with. */
  String[] arguments() { return new String[0]; }
  void sized(int width, int height) { app.sized(width, height); }
  @Override protected void onDestroy() { app.leftBy(this); super.onDestroy(); }
  /** Back leaves puritty running, as another app opened over it would. */
  @SuppressWarnings("deprecation")
  @Override public void onBackPressed() { moveTaskToBack(true); }
}
