package org.puritty.app;

import android.content.Context;
import android.graphics.*;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.*;
import org.puritty.window.Window;

/** The one View: it shows the picture, and tells Window of its size, its keys and its pointer. */
final class Terminal extends View {
  private final Drawing drawing;
  private final Paint copy = new Paint();

  Terminal(Context context, Drawing drawing) {
    super(context);
    this.drawing = drawing;
    copy.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC));
    setFocusable(true);
    setFocusableInTouchMode(true);
    setDefaultFocusHighlightEnabled(false);
  }

  @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) { ((Puritty) getContext()).sized(w, h); }
  @Override protected void onDraw(Canvas canvas) {
    if (!App.started()) { canvas.drawColor(0xFF1D1F21); return; }
    synchronized (Window.PAINT) {
      canvas.drawColor(0xFF000000 | Window.around());
      canvas.drawBitmap(drawing.picture(), Window.left(), Window.top(), copy);
    }
  }
  @Override public void onWindowFocusChanged(boolean on) { super.onWindowFocusChanged(on); if (App.started()) Window.focused(on); }

  // KEYS

  private static final int LETTER = KeyEvent.META_SHIFT_ON | KeyEvent.META_SHIFT_LEFT_ON | KeyEvent.META_SHIFT_RIGHT_ON | KeyEvent.META_CAPS_LOCK_ON | KeyEvent.META_NUM_LOCK_ON;
  private boolean key(int action, int code, KeyEvent e) {
    // The volume, the power and Android's own keys are Android's.
    if (!App.started() || e.isSystem() && code != KeyEvent.KEYCODE_MENU) return false;
    // Print Screen, which a Chromebook's screenshot key is, is the system's too: one the app takes never reaches it.
    if (code == KeyEvent.KEYCODE_UNKNOWN || code == KeyEvent.KEYCODE_SYSRQ) return false;
    int meta = e.getMetaState(), right = KeyEvent.META_ALT_RIGHT_ON;
    // The right Alt is AltGr on a layout where it makes another character.
    int bare = e.getUnicodeChar(meta & LETTER), level = (meta & right) == 0 ? bare : e.getUnicodeChar(meta & LETTER | right | KeyEvent.META_ALT_ON);
    boolean level3 = (meta & right) != 0 && level != 0 && level != bare;
    int character = level3 ? level : bare;
    boolean dead = (character & KeyCharacterMap.COMBINING_ACCENT) != 0;
    character &= KeyCharacterMap.COMBINING_ACCENT_MASK;
    if (action != 0 && !KeyEvent.isModifierKey(code)) {
      if (accent != 0 && !dead && character != 0) { int both = KeyCharacterMap.getDeadChar(accent, character); if (both != 0) character = both; accent = 0; }
      else if (dead) accent = character;
    }
    int plain = e.getUnicodeChar(0) & KeyCharacterMap.COMBINING_ACCENT_MASK;
    Window.key(action, code, e.getScanCode(), meta, character, dead, plain, level3);
    return true;
  }
  /** A dead key's accent, for the next character. */
  private int accent;
  @Override public boolean onKeyDown(int code, KeyEvent e) { return key(e.getRepeatCount() > 0 ? 2 : 1, code, e) || super.onKeyDown(code, e); }
  @Override public boolean onKeyUp(int code, KeyEvent e) { return key(0, code, e) || super.onKeyUp(code, e); }
  @Override public boolean onKeyMultiple(int code, int count, KeyEvent e) {
    if (code != KeyEvent.KEYCODE_UNKNOWN || e.getCharacters() == null) return super.onKeyMultiple(code, count, e);
    Window.commit(e.getCharacters());
    return true;
  }

  // INPUT METHODS: what one commits or composes; which keys go through one is step 8's (AN11)

  @Override public boolean onCheckIsTextEditor() { return true; }
  @Override public InputConnection onCreateInputConnection(EditorInfo out) {
    out.inputType = InputType.TYPE_NULL;
    out.imeOptions = EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
    return new BaseInputConnection(this, false) {
      @Override public boolean commitText(CharSequence text, int cursor) { if (App.started()) { Window.composed(); if (text.length() > 0) Window.commit(text.toString().replace('\n', '\r')); } return true; }
      @Override public boolean setComposingText(CharSequence text, int cursor) { if (App.started()) { if (text.length() == 0) Window.composed(); else Window.compose(text.toString()); } return true; }
      @Override public boolean finishComposingText() { if (App.started()) Window.composed(); return true; }
    };
  }

  // THE POINTER

  private int buttons, meta;
  private static final int[] ANDROID = {MotionEvent.BUTTON_PRIMARY, MotionEvent.BUTTON_SECONDARY, MotionEvent.BUTTON_TERTIARY};
  /** Every change of the buttons held is told, whichever event it came with. */
  private void buttons(int now, int x, int y) {
    for (int b = 0; b < 3; b++) {
      boolean was = (buttons & ANDROID[b]) != 0, is = (now & ANDROID[b]) != 0;
      if (was != is) Window.pointer(is ? 0 : 1, b + 1, meta, x, y);
    }
    buttons = now;
  }
  private static boolean pointing(MotionEvent e) { return e.isFromSource(InputDevice.SOURCE_MOUSE) && e.getToolType(0) != MotionEvent.TOOL_TYPE_FINGER || e.getToolType(0) == MotionEvent.TOOL_TYPE_MOUSE; }

  private float wheelX, wheelY;
  @Override public boolean onGenericMotionEvent(MotionEvent e) {
    if (!App.started() || !e.isFromSource(InputDevice.SOURCE_CLASS_POINTER)) return super.onGenericMotionEvent(e);
    int x = (int) e.getX(), y = (int) e.getY();
    meta = e.getMetaState();
    switch (e.getActionMasked()) {
      case MotionEvent.ACTION_SCROLL:
        wheelY = wheel(wheelY + e.getAxisValue(MotionEvent.AXIS_VSCROLL), 4, 5, x, y);
        wheelX = wheel(wheelX - e.getAxisValue(MotionEvent.AXIS_HSCROLL), 6, 7, x, y);
        return true;
      case MotionEvent.ACTION_BUTTON_PRESS: case MotionEvent.ACTION_BUTTON_RELEASE: buttons(e.getButtonState(), x, y); return true;
      case MotionEvent.ACTION_HOVER_MOVE: case MotionEvent.ACTION_HOVER_ENTER: buttons(e.getButtonState(), x, y); Window.pointer(2, 0, meta, x, y); return true;
      case MotionEvent.ACTION_HOVER_EXIT: if (x <= 0 || y <= 0 || x >= getWidth() - 1 || y >= getHeight() - 1) Window.pointerLeft(); return true;
      default: return super.onGenericMotionEvent(e);
    }
  }
  /** The wheel's whole steps told, and the part of one that is left. */
  private float wheel(float sum, int up, int down, int x, int y) {
    for (; sum >= 1; sum--) Window.pointer(0, up, meta, x, y);
    for (; sum <= -1; sum++) Window.pointer(0, down, meta, x, y);
    return sum;
  }

  /** A finger, until step 8 gives it more: a tap is a click, and a drag turns the wheel. */
  private float fingerY;
  private boolean dragged;
  @Override public boolean onTouchEvent(MotionEvent e) {
    if (!App.started()) return true;
    int x = (int) e.getX(), y = (int) e.getY();
    meta = e.getMetaState();
    int what = e.getActionMasked();
    if (pointing(e)) {
      // A click made by a program has no button, and is the first one's.
      if (what == MotionEvent.ACTION_DOWN) { requestFocus(); buttons(e.getButtonState() == 0 ? MotionEvent.BUTTON_PRIMARY : e.getButtonState(), x, y); }
      else if (what == MotionEvent.ACTION_MOVE) Window.pointer(2, 0, meta, x, y);
      else if (what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL) buttons(e.getButtonState(), x, y);
      return true;
    }
    float step = 24 * getResources().getDisplayMetrics().density;
    if (what == MotionEvent.ACTION_DOWN) { requestFocus(); fingerY = e.getY(); dragged = false; }
    else if (what == MotionEvent.ACTION_MOVE) {
      if (Math.abs(e.getY() - fingerY) >= step) { dragged = true; float left = wheel((e.getY() - fingerY) / step, 4, 5, x, y); fingerY = e.getY() - left * step; }
    } else if (what == MotionEvent.ACTION_UP && !dragged) { Window.pointer(0, 1, meta, x, y); Window.pointer(1, 1, meta, x, y); }
    return true;
  }
}
