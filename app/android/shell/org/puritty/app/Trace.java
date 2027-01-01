package org.puritty.app;

import android.content.Context;
import android.os.Build;
import android.os.SystemClock;
import android.util.Log;
import java.io.File;
import java.io.FileWriter;
import java.io.IOException;

/**
 * What Android and its input method told puritty, and when, for a device that is not at hand (docs/android.md AN26). Only a build
 * made with TRACE=1 writes it, to `puritty-trace.txt` in puritty's home. Never what was typed: text is its length and its kind.
 */
final class Trace {
  private static FileWriter to;
  private static boolean asked;
  static synchronized void open(Context context) {
    if (asked) return;
    asked = true;
    try {
      android.content.pm.PackageInfo it = context.getPackageManager().getPackageInfo(context.getPackageName(), 0);
      if (!it.versionName.endsWith("-trace")) return;
      to = new FileWriter(new File(context.getFilesDir(), "puritty-trace.txt"), true);
      say("opened " + it.versionName + " " + it.versionCode + ", Android " + Build.VERSION.SDK_INT + ", " + Build.MODEL + ", process " + android.os.Process.myPid());
    } catch (IOException | android.content.pm.PackageManager.NameNotFoundException e) { Log.w("puritty", "no trace", e); }
  }
  static synchronized void say(String what) {
    if (to == null) return;
    try { to.write(SystemClock.uptimeMillis() + " " + what + "\n"); to.flush(); } catch (IOException e) { to = null; }
  }
  static String kind(CharSequence text) {
    if (text == null) return "none";
    int letters = 0, spaces = 0, others = 0, far = 0;
    for (int i = 0; i < text.length(); i++) { char c = text.charAt(i); if (c > 126) far++; else if (Character.isLetter(c)) letters++; else if (c <= ' ') spaces++; else others++; }
    return text.length() + " long (letters " + letters + ", spaces " + spaces + ", signs " + others + ", not ASCII " + far + ")";
  }
}
