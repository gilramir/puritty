package org.puritty.window;

import geng.Task;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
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

  /**
   * A window's own lock, for its life (docs/tabs.md TB10): each opening of its file has a ticket, so that one that
   * was refused, by this process or another, lets go of nothing when it is closed. A file moved or removed takes its
   * PATH.held along.
   */
  private static final Map<Integer, String> TICKETS = new HashMap<>();
  private static int tickets;
  public static Task ticket() { return now(() -> ++tickets); }
  public static Task takeBy(int ticket, byte[] path) { return now(() -> { String at = text(path); if (!taken(at)) return 0; TICKETS.put(ticket, at); return 1; }); }
  public static Task giveBy(int ticket) { return now(() -> { String at = TICKETS.remove(ticket); if (at != null) given(at); return 0; }); }
  /** Before the file itself is moved, or it would be there for a moment as if its window were gone. */
  public static Task moving(byte[] from, byte[] to) {
    return now(() -> {
      String was = text(from), is = text(to);
      FileChannel it = HELD.get(was);
      if (it == null) return 0;
      try { Files.move(Paths.get(was + ".held"), Paths.get(is + ".held"), StandardCopyOption.ATOMIC_MOVE); } catch (IOException e) { return 0; }
      HELD.remove(was);
      HELD.put(is, it);
      TICKETS.replaceAll((n, at) -> at.equals(was) ? is : at);
      return 1;
    });
  }
  public static Task removed(byte[] path) { return now(() -> { try { Files.deleteIfExists(Paths.get(text(path) + ".held")); } catch (IOException e) { /* it stays, and is no one's */ } return 0; }); }
  private static String text(byte[] path) { return new String(path, StandardCharsets.UTF_8); }
  private static Task now(java.util.function.IntSupplier it) { return Task.binding(wait -> { int r; synchronized (Locks.class) { r = it.getAsInt(); } wait.succeed(r); return null; }); }

  public static Task take(byte[] path) { return Task.binding(wait -> { wait.succeed(taken(new String(path, StandardCharsets.UTF_8)) ? 1 : 0); return null; }); }
  public static Task give(byte[] path) { return Task.binding(wait -> { given(new String(path, StandardCharsets.UTF_8)); wait.succeed(0); return null; }); }
}
