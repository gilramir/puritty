package org.puritty.app;

import android.app.Activity;
import android.os.Bundle;

/**
 * Nothing to be seen, opened as a window with sessions is closed, while Android still lets puritty open one: with it there the
 * window may come back to ask (docs/android.md AN25).
 */
public class Again extends Activity {
  @Override public void onCreate(Bundle state) { super.onCreate(state); App.of(this).held(this); }
  @Override protected void onResume() { super.onResume(); App.of(this).back(); }
}
