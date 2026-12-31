package org.puritty.app;

import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.*;
import android.view.*;
import android.widget.*;

/** The keys a screen's keyboard has none of, in a row above it (docs/android.md AN20). */
final class KeyRow extends HorizontalScrollView {
  private final Terminal terminal;
  /** Ctrl and Alt: off, for the next key, or held until touched again. */
  private final int[] held = new int[2];
  private final TextView[] holders = new TextView[2];
  private static final int[] META = {KeyEvent.META_CTRL_ON | KeyEvent.META_CTRL_LEFT_ON, KeyEvent.META_ALT_ON | KeyEvent.META_ALT_LEFT_ON};

  KeyRow(Context context, Terminal terminal) {
    super(context);
    this.terminal = terminal;
    setHorizontalScrollBarEnabled(false);
    setFillViewport(true);
    setBackgroundColor(0xFF26282B);
    LinearLayout row = new LinearLayout(context);
    key(row, "Esc", "Escape", KeyEvent.KEYCODE_ESCAPE);
    key(row, "Tab", "Tab", KeyEvent.KEYCODE_TAB);
    holder(row, "Ctrl", 0);
    holder(row, "Alt", 1);
    key(row, "←", "Left", KeyEvent.KEYCODE_DPAD_LEFT);
    key(row, "↓", "Down", KeyEvent.KEYCODE_DPAD_DOWN);
    key(row, "↑", "Up", KeyEvent.KEYCODE_DPAD_UP);
    key(row, "→", "Right", KeyEvent.KEYCODE_DPAD_RIGHT);
    button(row, "☰", "Menu").setOnClickListener(v -> terminal.menu());
    button(row, "⌨", "Keyboard").setOnClickListener(v -> terminal.keyboard());
    for (String it : new String[] {"/", "-", "|", "~"}) button(row, it, it).setOnClickListener(v -> terminal.letter(it.charAt(0)));
    key(row, "Home", "Home", KeyEvent.KEYCODE_MOVE_HOME);
    key(row, "End", "End", KeyEvent.KEYCODE_MOVE_END);
    key(row, "PgUp", "Page up", KeyEvent.KEYCODE_PAGE_UP);
    key(row, "PgDn", "Page down", KeyEvent.KEYCODE_PAGE_DOWN);
    addView(row);
  }

  private int px(float dp) { return Math.round(dp * getResources().getDisplayMetrics().density); }
  private TextView button(LinearLayout row, String label, String said) {
    TextView it = new TextView(getContext());
    it.setText(label);
    it.setContentDescription(said);
    it.setTextColor(0xFFE0E0E0);
    it.setTextSize(15);
    it.setGravity(Gravity.CENTER);
    it.setMinWidth(px(41));
    it.setPadding(px(4), 0, px(4), 0);
    StateListDrawable look = new StateListDrawable();
    look.addState(new int[] {android.R.attr.state_pressed}, new ColorDrawable(0xFF4A4E53));
    look.addState(new int[] {android.R.attr.state_activated}, new ColorDrawable(0xFF0B5A9E));
    look.addState(new int[] {}, new ColorDrawable(Color.TRANSPARENT));
    it.setBackground(look);
    // The terminal keeps the focus, and with it the screen's keyboard.
    it.setFocusable(false);
    row.addView(it, new LinearLayout.LayoutParams(LayoutParams.WRAP_CONTENT, px(44), 1));
    return it;
  }
  /** A key, again and again while it is held. */
  private void key(LinearLayout row, String label, String said, int code) {
    TextView it = button(row, label, said);
    it.setOnClickListener(v -> terminal.press(code));
    it.setOnLongClickListener(v -> {
      v.postOnAnimation(new Runnable() { @Override public void run() { if (!v.isPressed() || !v.isAttachedToWindow()) return; terminal.press(code); v.postDelayed(this, 50); } });
      return true;
    });
  }
  private void holder(LinearLayout row, String label, int which) {
    TextView it = holders[which] = button(row, label, label);
    it.setOnClickListener(v -> { held[which] = (held[which] + 1) % 3; shown(which); });
  }
  private void shown(int which) {
    holders[which].setActivated(held[which] != 0);
    holders[which].setPaintFlags(held[which] == 2 ? holders[which].getPaintFlags() | android.graphics.Paint.UNDERLINE_TEXT_FLAG : holders[which].getPaintFlags() & ~android.graphics.Paint.UNDERLINE_TEXT_FLAG);
    if (android.os.Build.VERSION.SDK_INT >= 30) holders[which].setStateDescription(new String[] {"off", "for the next key", "held"}[held[which]]);
  }
  /** Lower where the window is, a phone's held sideways. */
  void low(boolean on) {
    LinearLayout row = (LinearLayout) getChildAt(0);
    int height = px(on ? 36 : 44);
    for (int i = 0; i < row.getChildCount(); i++) row.getChildAt(i).getLayoutParams().height = height;
    row.requestLayout();
  }
  /** The modifiers held now, as a key's meta state. */
  int meta() { return (held[0] != 0 ? META[0] : 0) | (held[1] != 0 ? META[1] : 0); }
  /** A key was typed: what was for one key is over. */
  void used() { for (int i = 0; i < 2; i++) if (held[i] == 1) { held[i] = 0; shown(i); } }
}
