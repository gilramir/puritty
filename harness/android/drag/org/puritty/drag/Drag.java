package org.puritty.drag;

import android.app.Activity;
import android.content.*;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.widget.TextView;

/** A small window over puritty's (docs/android.md AN24): a press on it drags what `uris` names, or the `text`; `copy` is put on the clipboard. */
public final class Drag extends Activity {
  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    android.os.StrictMode.setVmPolicy(new android.os.StrictMode.VmPolicy.Builder().build());  // a file:// is not stopped here, for puritty to refuse
    TextView it = new TextView(this);
    it.setText("DRAG");
    it.setGravity(Gravity.CENTER);
    setContentView(it);
    Window w = getWindow();
    w.addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL);
    w.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
    w.setGravity(Gravity.TOP | Gravity.END);
    w.setLayout(300, 200);
    it.setOnTouchListener((v, e) -> {
      if (e.getActionMasked() != MotionEvent.ACTION_DOWN) return true;
      String uris = getIntent().getStringExtra("uris"), type = getIntent().getStringExtra("type");
      ClipData clip = null;
      if (uris == null) clip = ClipData.newPlainText("text", getIntent().getStringExtra("text"));
      else for (String one : uris.split(",")) {
        ClipData.Item item = new ClipData.Item(Uri.parse(one));
        if (clip == null) clip = new ClipData("files", new String[] {type == null ? "application/octet-stream" : type}, item); else clip.addItem(item);
      }
      // Another app's files cannot be let read by this one.
      boolean own = uris != null && uris.startsWith("content://org.puritty.drag/");
      v.startDragAndDrop(clip, new View.DragShadowBuilder(v), null, View.DRAG_FLAG_GLOBAL | (own ? View.DRAG_FLAG_GLOBAL_URI_READ : 0));
      return true;
    });
  }
  @Override public void onWindowFocusChanged(boolean on) {
    String copy = getIntent().getStringExtra("copy");
    if (on && copy != null) getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("text", copy));
  }
}
