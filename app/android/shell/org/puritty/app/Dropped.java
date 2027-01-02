package org.puritty.app;

import android.content.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.system.*;
import android.util.Log;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Files dropped on the window (docs/android.md AN24). Android gives leave to read them and no path, and what sends a file needs one:
 * its own, where puritty can read it there, or a copy's.
 */
final class Dropped {
  private Dropped() {}

  private static File folder(Context context) { return new File(context.getCacheDir(), "dropped"); }
  private static int count;

  /** The list as X11 gives it, a file:// line for each. One that cannot be read has a line that names no file, and why is added to `not`. */
  static byte[] list(Context context, List<Uri> files, List<String> not) {
    tidy(folder(context));
    File to = new File(folder(context), android.os.Process.myPid() + "-" + ++count);
    StringBuilder all = new StringBuilder();
    for (int i = 0; i < files.size(); i++) {
      Uri file = files.get(i);
      String path = path(file);
      if (path == null) {
        // Each in a folder of its own, as two may have one name.
        String name = name(App.called(context, file));
        try { path = copied(context, file, new File(to, String.valueOf(i)), name); }
        catch (IOException | RuntimeException e) {
          Log.w("puritty", "a dropped file was not read: " + file, e);
          not.add(name + ": " + e.getMessage());
          path = "/" + name;
        }
      }
      line(all, path);
    }
    return all.toString().getBytes(StandardCharsets.US_ASCII);
  }
  private static void line(StringBuilder all, String path) {
    all.append("file://");
    for (byte b : path.getBytes(StandardCharsets.UTF_8)) all.append(b == '/' ? "/" : String.format("%%%02X", b & 255));
    all.append("\r\n");
  }

  /** The trace as it is now, and the window's picture when there is one, as files dropped (docs/android.md AN35). Named by the time, so that one sent before is not in the way. */
  static byte[] trace(Context context, android.graphics.Bitmap picture) throws IOException {
    tidy(folder(context));
    File to = new File(folder(context), android.os.Process.myPid() + "-" + ++count);
    if (!to.mkdirs()) throw new IOException("no folder for a copy");
    String name = "puritty-trace-" + new java.text.SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date());
    StringBuilder all = new StringBuilder();
    File words = new File(to, name + ".txt");
    java.nio.file.Files.copy(Trace.file(context).toPath(), words.toPath());
    line(all, words.getPath());
    if (picture != null) {
      File drawn = new File(to, name + ".png");
      try (OutputStream out = new FileOutputStream(drawn)) { picture.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, out); }
      line(all, drawn.getPath());
    }
    return all.toString().getBytes(StandardCharsets.US_ASCII);
  }

  /** The path of a file, or a folder, on the device's shared storage, where puritty is allowed them; or null. */
  private static String path(Uri file) {
    try {
      if ("file".equals(file.getScheme())) return readable(file.getPath());
      if (!"com.android.externalstorage.documents".equals(file.getAuthority())) return null;
      String[] id = DocumentsContract.getDocumentId(file).split(":", 2);
      return id.length < 2 ? null : readable((id[0].equals("primary") ? android.os.Environment.getExternalStorageDirectory().getPath() : "/storage/" + id[0]) + "/" + id[1]);
    } catch (RuntimeException e) { return null; }
  }
  /** Not puritty's own, which another app may name and could not read. */
  private static String readable(String path) {
    try {
      String real = path == null ? "" : new File(path).getCanonicalPath();
      return real.startsWith("/storage/") && new File(real).canRead() ? real : null;
    } catch (IOException e) { return null; }
  }

  private static String copied(Context context, Uri file, File folder, String name) throws IOException {
    // A file:// of puritty's own folder, a key's, is not another app's to send.
    if (!"content".equals(file.getScheme())) throw new IOException("not a file another app may give");
    try (ParcelFileDescriptor from = context.getContentResolver().openFileDescriptor(file, "r")) {
      if (from == null) throw new IOException("nothing there");
      String own = same(from);
      if (own != null) return own;
      if (!folder.mkdirs()) throw new IOException("no folder for a copy");
      File to = new File(folder, name);
      try (InputStream in = new ParcelFileDescriptor.AutoCloseInputStream(from); OutputStream out = new FileOutputStream(to)) {
        byte[] some = new byte[1 << 16];
        for (int n; (n = in.read(some)) > 0;) out.write(some, 0, n);
        // A pipe ends the same whether all came or its app failed, but for this.
        if (from.canDetectErrors()) from.checkError();
      } catch (IOException | RuntimeException e) { to.delete(); throw e; }
      return to.getPath();
    }
  }
  /** The path the opened file is at, if what puritty sees there is that very file. */
  private static String same(ParcelFileDescriptor from) {
    try {
      String at = readable(Os.readlink("/proc/self/fd/" + from.getFd()));
      if (at == null) return null;
      StructStat a = Os.fstat(from.getFileDescriptor()), b = Os.stat(at);
      return a.st_dev == b.st_dev && a.st_ino == b.st_ino ? at : null;
    } catch (ErrnoException e) { return null; }
  }
  /** Another app's word for a name: no path, and no longer than a name may be. */
  private static String name(String said) {
    String it = said.replaceAll("[/\\p{Cntrl}]", "_");
    if (it.isEmpty() || it.equals(".") || it.equals("..")) it = "dropped";
    while (it.getBytes(StandardCharsets.UTF_8).length > 255) it = it.substring(it.offsetByCodePoints(0, 1));
    return it;
  }
  /** Copies are kept while their window runs, for a day: when they are sent and done with is the program's to know. */
  private static void tidy(File all) {
    File[] old = all.listFiles();
    if (old == null) return;
    for (File one : old) {
      boolean runs = new File("/proc/" + one.getName().split("-")[0]).exists();
      if (!runs || System.currentTimeMillis() - one.lastModified() > 86400_000L) delete(one);
    }
  }
  private static void delete(File it) {
    File[] in = it.listFiles();
    if (in != null) for (File one : in) delete(one);
    it.delete();
  }
}
