package org.puritty.timing;

import java.util.Arrays;
import java.util.function.Consumer;
import org.puritty.core.Core;

/** The timing itself, with nothing of Android's, so that a desktop's Java runs the same. */
final class Runs {
  static final int PASSES = 12;
  interface Input { byte[] read(String name) throws Exception; }

  /** Each input's line of names is `name hash`, the hash native's own. Says each line as it is known. */
  static void all(String names, Input input, Consumer<String> say) throws Exception {
    say.accept(String.format("%-36s %8s %8s %7s  %s", "input", "median", "best", "MB/s", "screen"));
    int wrong = 0;
    for (String line : names.trim().split("\n")) {
      String[] its = line.split(" ");
      byte[] bytes = input.read(its[0]);
      double[] ms = new double[PASSES];
      int kept = 0;
      for (int i = 0; i < PASSES; i++) {
        long from = System.nanoTime();
        kept += Core.feed(bytes);
        ms[i] = (System.nanoTime() - from) / 1e6;
      }
      Arrays.sort(ms);
      double median = ms[PASSES / 2];
      boolean same = Core.screen(bytes) == Integer.parseInt(its[1]);
      if (!same) wrong++;
      say.accept(String.format("%-36s %6.1fms %6.1fms %7.1f  %s", its[0], median, ms[0], bytes.length / 1e3 / median, same ? "right" : "WRONG") + (kept == 1 ? " " : ""));
    }
    say.accept(wrong == 0 ? "done: every screen is right" : "done: " + wrong + " WRONG");
  }
}
