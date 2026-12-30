package org.puritty.timing;

import java.nio.file.*;

/** The same on a desktop's Java: `Desktop DIRECTORY` of the app's assets. */
final class Desktop {
  public static void main(String[] args) throws Exception {
    Path at = Path.of(args[0]);
    Runs.all(Files.readString(at.resolve("names")), name -> Files.readAllBytes(at.resolve(name)), System.out::println);
  }
}
