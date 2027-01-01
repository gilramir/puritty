package org.puritty.drag;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.*;

/** content://org.puritty.drag/KIND/NAME: `plain`, and `slow`, which comes over six seconds; `shared`, a file of the device's Download; `broken`, which ends in the middle; `none`, which cannot be read. */
public final class Files extends ContentProvider {
  /** What a file holds: its name again and again, 300,000 bytes. */
  static byte[] held(String name) {
    byte[] it = (name + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8), all = new byte[300000];
    for (int i = 0; i < all.length; i++) all[i] = it[i % it.length];
    return all;
  }
  @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
    String kind = uri.getPathSegments().get(0), name = uri.getPathSegments().get(1);
    if (kind.equals("none")) throw new FileNotFoundException("not to be read");
    if (kind.equals("shared")) return ParcelFileDescriptor.open(new File("/storage/emulated/0/Download", name), ParcelFileDescriptor.MODE_READ_ONLY);
    try {
      ParcelFileDescriptor[] ends = ParcelFileDescriptor.createReliablePipe();
      new Thread(() -> {
        byte[] all = held(name);
        try (OutputStream out = new ParcelFileDescriptor.AutoCloseOutputStream(ends[1]) ) {
          for (int i = 0; i < 6; i++) {
            if (kind.equals("slow")) Thread.sleep(1000);
            if (kind.equals("broken") && i == 3) { ends[1].closeWithError("the cloud went away"); return; }
            out.write(all, i * 50000, 50000);
          }
        } catch (IOException | InterruptedException e) { android.util.Log.w("drag", e); }
      }).start();
      return ends[0];
    } catch (IOException e) { throw new FileNotFoundException(e.getMessage()); }
  }
  @Override public Cursor query(Uri uri, String[] columns, String where, String[] args, String order) {
    MatrixCursor it = new MatrixCursor(new String[] {OpenableColumns.DISPLAY_NAME});
    it.addRow(new Object[] {uri.getPathSegments().get(1)});
    return it;
  }
  @Override public boolean onCreate() { return true; }
  @Override public String getType(Uri uri) { return "application/octet-stream"; }
  @Override public Uri insert(Uri uri, ContentValues values) { return null; }
  @Override public int delete(Uri uri, String where, String[] args) { return 0; }
  @Override public int update(Uri uri, ContentValues values, String where, String[] args) { return 0; }
}
