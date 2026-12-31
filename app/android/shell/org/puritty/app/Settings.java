package org.puritty.app;

/** The settings' window, `puritty settings`: the same program in a process of its own, as it is on a desktop. */
public final class Settings extends Puritty {
  static final String ARGUMENTS = "arguments";
  @Override String[] arguments() {
    String[] it = getIntent().getStringArrayExtra(ARGUMENTS);
    return it == null ? new String[] {"settings"} : it;
  }
}
