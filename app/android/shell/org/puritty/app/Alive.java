package org.puritty.app;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;
import java.util.List;

/**
 * Keeps the process while an ssh session is open, with the notification Android wants of one kept so, and shows
 * the notifications programs ask for (docs/android.md AN16). Each window of terminals
 * is a process and has one of its own (AN18), so that one's end leaves the others kept. All but `said` is the main
 * thread's.
 */
public class Alive extends Service {
  static final String MAY = "android.permission.POST_NOTIFICATIONS", CLOSE = "close", TRACE = "trace";
  private static final String OPEN = "sessions", PROGRAMS = "programs", LEFT = "left", END = "end";
  private static final List<Class<?>> KEEPERS = List.of(Alive.class, Alive2.class, Alive3.class, Alive4.class);
  /** This process's window, by its place in App.WINDOWS, or -1 for the settings', which has no sessions. */
  static int window = -1;
  private static String[] hosts = {};
  private static Alive it;
  private static int last;

  /** The hosts of the sessions open now; none lets the process go. */
  static void keep(Context context, String[] now) {
    hosts = now;
    if (it != null) { it.show(); return; }
    if (now.length == 0 || window < 0) return;
    try { context.startForegroundService(new Intent(context, KEEPERS.get(window))); }
    catch (IllegalStateException e) { Log.w("puritty", "the session is not kept while puritty is behind", e); }
  }
  @Override public int onStartCommand(Intent intent, int flags, int id) {
    it = this;
    window = KEEPERS.indexOf(getClass());
    show();
    // The window's question is waiting, and a second close is its yes (docs/tabs.md TB18).
    if (intent != null && END.equals(intent.getAction())) { asked(this); if (App.started()) org.puritty.window.Window.close(); }
    return START_NOT_STICKY;
  }
  /** Shown first even when the last session has ended since: Android ends an app that asked for this and did not. */
  private void show() {
    Notification n = notification(this);
    if (Build.VERSION.SDK_INT >= 34) startForeground(window + 1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
    else startForeground(window + 1, n);
    if (hosts.length > 0) return;
    stopForeground(STOP_FOREGROUND_REMOVE);
    stopSelf();
    it = null;
  }
  @Override public void onTaskRemoved(Intent of) { Trace.say("task removed"); super.onTaskRemoved(of); }
  @Override public void onDestroy() { if (it == this) it = null; super.onDestroy(); }
  @Override public IBinder onBind(Intent intent) { return null; }

  private static NotificationManager manager(Context context) {
    NotificationManager m = context.getSystemService(NotificationManager.class);
    m.createNotificationChannel(new NotificationChannel(OPEN, "Open sessions", NotificationManager.IMPORTANCE_LOW));
    m.createNotificationChannel(new NotificationChannel(PROGRAMS, "From programs", NotificationManager.IMPORTANCE_DEFAULT));
    m.createNotificationChannel(new NotificationChannel(LEFT, "Sessions left open by a closed window", NotificationManager.IMPORTANCE_HIGH));
    return m;
  }
  private static PendingIntent window(Context context, boolean close) { return window(context, close ? 1 : 0, close ? CLOSE : null); }
  private static PendingIntent window(Context context, int request, String asks) {
    Intent open = new Intent(context, App.WINDOWS.get(Math.max(0, window))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    if (asks != null) open.putExtra(asks, true);
    return PendingIntent.getActivity(context, request, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }
  /** In a group of its own, or Android folds it with programs' and its button is not seen. */
  private static Notification notification(Context context) {
    manager(context);
    Notification.Builder it = new Notification.Builder(context, OPEN).setSmallIcon(R.drawable.lambda).setColor(0xFF1F6B41)
        .setContentTitle(hosts.length == 1 ? "An ssh session is open" : hosts.length + " ssh sessions are open").setContentText(String.join(", ", hosts))
        .setContentIntent(window(context, false)).setOngoing(true).setShowWhen(false).setGroup(OPEN + window)
        .addAction(new Notification.Action.Builder(null, "Close\u2026", window(context, true)).build());
    if (Trace.on()) it.addAction(new Notification.Action.Builder(null, "Send trace\u2026", window(context, 4, TRACE)).build());
    return it.build();
  }
  /** Asks what the closed window would have: whether its sessions are to end. */
  static void ask(Context context) {
    if (hosts.length == 0) return;
    PendingIntent end = PendingIntent.getForegroundService(context, 2, new Intent(context, KEEPERS.get(Math.max(0, window))).setAction(END), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    Notification.Builder it = new Notification.Builder(context, LEFT).setSmallIcon(R.drawable.lambda).setColor(0xFF1F6B41)
        .setContentTitle(hosts.length == 1 ? "End the session?" : "End the " + hosts.length + " sessions?").setContentText("The window was closed. Still open: " + String.join(", ", hosts))
        .setContentIntent(window(context, false)).setGroup(LEFT)
        .addAction(new Notification.Action.Builder(null, "End", end).build())
        .addAction(new Notification.Action.Builder(null, "Back to it", window(context, false)).build());
    // With this leave Android lets the window come back to ask, which ChromeOS does not otherwise (docs/android.md AN27).
    if (!android.provider.Settings.canDrawOverlays(context)) {
      Intent page = new Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION, android.net.Uri.fromParts("package", context.getPackageName(), null)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
      it.addAction(new Notification.Action.Builder(null, "Ask in the window\u2026", PendingIntent.getActivity(context, 3, page, PendingIntent.FLAG_IMMUTABLE)).build());
    }
    manager(context).notify(LEFT, Math.max(0, window), it.build());
  }
  /** It is answered, or the window is back to ask itself. */
  static void asked(Context context) { context.getSystemService(NotificationManager.class).cancel(LEFT, Math.max(0, window)); }
  /** As the process ends: a service left to end with it is a crashed one to Android, which starts it again, and the process for it. */
  static void over(Context context) { if (window >= 0) context.stopService(new Intent(context, KEEPERS.get(window))); }
  /** A program's notification; false when Android lets puritty show none. */
  static synchronized boolean said(Context context, String title, String body) {
    NotificationManager m = manager(context);
    if (!m.areNotificationsEnabled()) return false;
    m.notify("window " + window, ++last, new Notification.Builder(context, PROGRAMS).setSmallIcon(R.drawable.lambda).setColor(0xFF1F6B41).setContentTitle(title).setContentText(body)
        .setStyle(new Notification.BigTextStyle().bigText(body)).setContentIntent(window(context, false)).setAutoCancel(true).build());
    return true;
  }
}
