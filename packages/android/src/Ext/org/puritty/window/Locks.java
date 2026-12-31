package org.puritty.window;

import geng.Task;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.Map;

/**
 * Locks between puritty's processes (docs/android.md AN14). The system's lock is the process's, and goes when any
 * handle on its file is closed, so each is on a file nothing else opens, PATH.held, and this table keeps two
 * in one process apart.
 */
public final class Locks {
  private Locks() {}
  private static final Map<String, FileChannel> HELD = new HashMap<>();

  static synchronized boolean taken(String path) {
    if (HELD.containsKey(path)) return false;
    FileChannel it = null;
    try {
      it = FileChannel.open(Paths.get(path + ".held"), StandardOpenOption.WRITE, StandardOpenOption.CREATE);
      if (it.tryLock() != null) { HELD.put(path, it); return true; }
    } catch (IOException | OverlappingFileLockException e) { /* not taken */ }
    close(it);
    return false;
  }
  static synchronized void given(String path) { close(HELD.remove(path)); }
  private static void close(FileChannel it) { if (it != null) try { it.close(); } catch (IOException e) { /* it is given up */ } }

  public static Task take(byte[] path) { return Task.binding(wait -> { wait.succeed(taken(new String(path, StandardCharsets.UTF_8)) ? 1 : 0); return null; }); }
  public static Task give(byte[] path) { return Task.binding(wait -> { given(new String(path, StandardCharsets.UTF_8)); wait.succeed(0); return null; }); }
}
