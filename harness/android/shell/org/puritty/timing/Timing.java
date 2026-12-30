package org.puritty.timing;

import android.app.Activity;
import android.content.*;
import android.graphics.Typeface;
import android.os.*;
import android.util.Log;
import android.view.WindowManager;
import android.widget.*;
import java.io.*;

/** A button that times puritty's terminal core and shows it. It opens no connection and writes no file. */
public final class Timing extends Activity {
  private TextView out;
  private Button run, copy;

  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    LinearLayout all = new LinearLayout(this), row = new LinearLayout(this);
    all.setOrientation(LinearLayout.VERTICAL);
    all.setFitsSystemWindows(true);
    run = new Button(this); run.setText("Run"); run.setOnClickListener(v -> begin());
    copy = new Button(this); copy.setText("Copy results"); copy.setEnabled(false);
    copy.setOnClickListener(v -> getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("results", out.getText())));
    row.addView(run); row.addView(copy);
    out = new TextView(this);
    out.setTypeface(Typeface.MONOSPACE); out.setTextIsSelectable(true); out.setPadding(24, 12, 24, 24);
    out.setText("Press Run. It takes about a minute or two.\n");
    ScrollView scroll = new ScrollView(this); scroll.addView(out);
    all.addView(row); all.addView(scroll);
    setContentView(all);
    if (getIntent().getBooleanExtra("run", false)) begin();
  }

  private void begin() {
    run.setEnabled(false); copy.setEnabled(false);
    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    out.setText("");
    say("Android " + Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT + "), " + String.join(" ", Build.SUPPORTED_ABIS) + ", " + Runtime.getRuntime().availableProcessors() + " processors, heap " + (Runtime.getRuntime().maxMemory() >> 20) + " MB");
    new Thread(() -> {
      try { Runs.all(new String(asset("names")), this::asset, this::say); }
      catch (Throwable e) { say("failed: " + Log.getStackTraceString(e)); }
      runOnUiThread(() -> { run.setEnabled(true); copy.setEnabled(true); getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); });
    }, "timing").start();
  }

  private byte[] asset(String name) throws IOException {
    try (InputStream in = getAssets().open(name)) {
      ByteArrayOutputStream all = new ByteArrayOutputStream();
      byte[] part = new byte[1 << 16];
      for (int n; (n = in.read(part)) > 0;) all.write(part, 0, n);
      return all.toByteArray();
    }
  }

  private void say(String line) { Log.i("puritty-timing", line); runOnUiThread(() -> out.append(line + "\n")); }
}
