package org.puritty.app;

import android.content.*;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Handler;
import android.os.SystemClock;
import org.puritty.window.Window;

/**
 * Tells the program when Android's network comes and goes, and when the device woke (docs/android.md AN29). On a Chromebook the two
 * come together: ChromeOS stops Android with the lid, and may leave it without a network for minutes after. The main thread's.
 */
final class Links {
  /** A network gone this long is told of; one between two others is not. */
  private static final int GONE = 3000;
  /** How often the clocks are compared while a session is open, and the difference that is a sleep. */
  private static final int LOOK = 5000, SLEPT = 5000;
  private final Handler main;
  private final ConnectivityManager networks;
  private final boolean chromebook;
  private final Runnable gone = this::gone;
  private boolean open;
  private long apart, told = -SLEPT, off;

  Links(Context context, Handler main) {
    this.main = main;
    networks = context.getSystemService(ConnectivityManager.class);
    chromebook = chromebook(context);
    apart = apart();
    Trace.say("a Chromebook: " + chromebook + ", a network: " + there());
    networks.registerDefaultNetworkCallback(new ConnectivityManager.NetworkCallback() {
      @Override public void onAvailable(Network it) { main.removeCallbacks(gone); Trace.say("network " + it + " is there"); Window.network(true, chromebook); }
      @Override public void onLost(Network it) { Trace.say("network " + it + " is gone"); main.postDelayed(gone, GONE); }
      @Override public void onCapabilitiesChanged(Network it, NetworkCapabilities now) { Trace.say("network " + it + ": " + now); }
      @Override public void onLinkPropertiesChanged(Network it, LinkProperties now) { Trace.say("network " + it + ": " + now); }
    }, main);
    // With none at the start the callback says nothing.
    if (!there()) main.postDelayed(gone, GONE);
    IntentFilter screen = new IntentFilter(Intent.ACTION_SCREEN_ON);
    screen.addAction(Intent.ACTION_SCREEN_OFF);
    context.registerReceiver(new BroadcastReceiver() {
      @Override public void onReceive(Context c, Intent it) {
        boolean on = Intent.ACTION_SCREEN_ON.equals(it.getAction());
        Trace.say("screen " + (on ? "on" : "off"));
        if (!on) off = SystemClock.elapsedRealtime();
        else if (off != 0 && SystemClock.elapsedRealtime() - off > SLEPT) woke("the screen came on");
        look();
      }
    }, screen);
  }
  static boolean chromebook(Context context) {
    android.content.pm.PackageManager it = context.getPackageManager();
    return it.hasSystemFeature("org.chromium.arc") || it.hasSystemFeature("org.chromium.arc.device_management");
  }
  private void gone() { if (!there()) { Trace.say("no network"); Window.network(false, chromebook); } }
  private boolean there() { return networks.getActiveNetwork() != null; }

  /** Whether a session is open: only then is the time looked at again and again. */
  void open(boolean now) {
    if (now == open) return;
    open = now;
    main.removeCallbacks(again);
    if (now) { apart = apart(); main.postDelayed(again, LOOK); }
  }
  private final Runnable again = new Runnable() { @Override public void run() { look(); main.postDelayed(this, LOOK); } };

  /** The time of day less the time awake grows by what the device slept, even one stopped whole by the system around it. */
  private static long apart() { return System.currentTimeMillis() - SystemClock.uptimeMillis(); }
  void look() {
    long now = apart(), slept = now - apart;
    apart = now;
    if (slept > SLEPT) woke("slept " + slept / 1000 + " s");
  }
  /** Without a network there is nobody to ask yet, and its coming back is told of. */
  private void woke(String why) {
    long now = SystemClock.uptimeMillis();
    Trace.say("woke: " + why + ", a network: " + there());
    if (!open || !there() || now - told < SLEPT) return;
    told = now;
    Window.woke();
  }
}
