package org.puritty.app;

/** The settings' window, `puritty settings`: the same program in a process of its own, as it is on a desktop. */
public final class Settings extends Puritty {
  @Override String[] arguments() { String[] it = super.arguments(); return it.length == 0 ? new String[] {"settings"} : it; }
}
