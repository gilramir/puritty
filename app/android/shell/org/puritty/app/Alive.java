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
  static final String MAY = "android.permission.POST_NOTIFICATIONS", CLOSE = "close";
  private static final String OPEN = "sessions", PROGRAMS = "programs";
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
  @Override public void onDestroy() { if (it == this) it = null; super.onDestroy(); }
  @Override public IBinder onBind(Intent intent) { return null; }

  private static NotificationManager manager(Context context) {
    NotificationManager m = context.getSystemService(NotificationManager.class);
    m.createNotificationChannel(new NotificationChannel(OPEN, "Open sessions", NotificationManager.IMPORTANCE_LOW));
    m.createNotificationChannel(new NotificationChannel(PROGRAMS, "From programs", NotificationManager.IMPORTANCE_DEFAULT));
    return m;
  }
  private static PendingIntent window(Context context, boolean close) {
    Intent open = new Intent(context, App.WINDOWS.get(Math.max(0, window))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    if (close) open.putExtra(CLOSE, true);
    return PendingIntent.getActivity(context, close ? 1 : 0, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }
  /** In a group of its own, or Android folds it with programs' and its button is not seen. */
  private static Notification notification(Context context) {
    manager(context);
    return new Notification.Builder(context, OPEN).setSmallIcon(R.drawable.lambda).setColor(0xFF1F6B41)
        .setContentTitle(hosts.length == 1 ? "An ssh session is open" : hosts.length + " ssh sessions are open").setContentText(String.join(", ", hosts))
        .setContentIntent(window(context, false)).setOngoing(true).setShowWhen(false).setGroup(OPEN + window)
        .addAction(new Notification.Action.Builder(null, "Close\u2026", window(context, true)).build()).build();
  }
  /** A program's notification; false when Android lets puritty show none. */
  static synchronized boolean said(Context context, String title, String body) {
    NotificationManager m = manager(context);
    if (!m.areNotificationsEnabled()) return false;
    m.notify("window " + window, ++last, new Notification.Builder(context, PROGRAMS).setSmallIcon(R.drawable.lambda).setColor(0xFF1F6B41).setContentTitle(title).setContentText(body)
        .setStyle(new Notification.BigTextStyle().bigText(body)).setContentIntent(window(context, false)).setAutoCancel(true).build());
    return true;
  }
}
