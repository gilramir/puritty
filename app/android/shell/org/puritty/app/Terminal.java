package org.puritty.app;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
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
  @Override public boolean onKeyDown(int code, KeyEvent e) {
    if (!composing.isEmpty() && !KeyEvent.isModifierKey(code)) {
      // A method that lets a key by has finished what it composed, but says so by another way, which the key can overtake.
      String it = composing;
      typed(it);
      finished = it;
      finishedAt = SystemClock.uptimeMillis();
    }
    return key(e.getRepeatCount() > 0 ? 2 : 1, code, e) || super.onKeyDown(code, e);
  }
  @Override public boolean onKeyUp(int code, KeyEvent e) { return asText.remove(code) != null || key(0, code, e) || super.onKeyUp(code, e); }
  @Override public boolean onKeyMultiple(int code, int count, KeyEvent e) {
    if (code != KeyEvent.KEYCODE_UNKNOWN || e.getCharacters() == null) return super.onKeyMultiple(code, count, e);
    Window.commit(e.getCharacters());
    return true;
  }

  // INPUT METHODS (docs/android.md AN19)

  /** The key an input method has now, before it says what becomes of it; and those it made text of, whose releases are told. */
  private KeyEvent offered;
  private final java.util.HashMap<Integer, KeyEvent> asText = new java.util.HashMap<>();
  @Override public boolean onKeyPreIme(int code, KeyEvent e) {
    if (KeyEvent.isModifierKey(code)) return false;
    if (e.getAction() == KeyEvent.ACTION_DOWN) { offered = e; return false; }
    offered = null;
    KeyEvent down = asText.get(code);
    // Told at once: a method that made text of a key may keep its release too.
    if (down != null) key(0, code, e);
    return false;
  }

  /**
   * Text a method commits: a program is to have a key for each letter typed, its modifiers and its release, so one that
   * came of the key just pressed is that key. A letter with no key, as a screen's keyboard gives, is the key that would make it.
   */
  private void typed(String text) {
    boolean composed = !composing.isEmpty();
    composing = "";
    Window.composed();
    if (text.isEmpty()) return;
    KeyEvent e = offered;
    if (!composed && e != null && text.length() == 1 && e.getUnicodeChar() == text.charAt(0)) {
      asText.put(e.getKeyCode(), e);
      key(e.getRepeatCount() > 0 ? 2 : 1, e.getKeyCode(), e);
      return;
    }
    KeyEvent[] made = composed || text.length() != 1 || text.charAt(0) > 126 ? null : KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD).getEvents(text.toCharArray());
    if (made == null) { Window.commit(text.replace('\n', '\r')); return; }
    for (KeyEvent k : made) key(k.getAction() == KeyEvent.ACTION_DOWN ? 1 : 0, k.getKeyCode(), k);
  }
  private String composing = "";
  /** What a key finished before its method said so, and when: the same text said just after is not a second one. */
  private String finished = "";
  private long finishedAt;
  private boolean said(String text) {
    boolean same = !finished.isEmpty() && text.equals(finished) && composing.isEmpty() && SystemClock.uptimeMillis() - finishedAt < 300;
    finished = "";
    return same;
  }

  private int caretX, caretY, caretHeight;
  private boolean caretWanted;
  void caret(int x, int y, int height) {
    if (x == caretX && y == caretY && height == caretHeight) return;
    caretX = x; caretY = y; caretHeight = height;
    if (caretWanted) caretTold();
  }
  /** Where a method's own list belongs, as Korean's of Chinese characters. */
  private void caretTold() {
    int[] at = new int[2];
    getLocationOnScreen(at);
    Matrix to = new Matrix();
    to.setTranslate(at[0], at[1]);
    getContext().getSystemService(InputMethodManager.class).updateCursorAnchorInfo(this, new CursorAnchorInfo.Builder().setMatrix(to)
        .setInsertionMarkerLocation(caretX, caretY, caretY + caretHeight, caretY + caretHeight, CursorAnchorInfo.FLAG_HAS_VISIBLE_REGION).build());
  }

  @Override public boolean onCheckIsTextEditor() { return true; }
  @Override public InputConnection onCreateInputConnection(EditorInfo out) {
    // A view of no type at all is given keys alone, and nothing is composed for it.
    out.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
    out.imeOptions = EditorInfo.IME_ACTION_NONE | EditorInfo.IME_FLAG_NO_ENTER_ACTION | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
    out.initialSelStart = out.initialSelEnd = 0;
    return new BaseInputConnection(this, false) {
      @Override public boolean commitText(CharSequence text, int cursor) { if (App.started() && !said(text.toString())) typed(text.toString()); return true; }
      @Override public boolean setComposingText(CharSequence text, int cursor) {
        if (!App.started()) return true;
        composing = text.toString();
        finished = "";
        if (composing.isEmpty()) Window.composed(); else Window.compose(composing);
        return true;
      }
      /** What is composed stays: the last syllable, when the next key is no letter. */
      @Override public boolean finishComposingText() { if (App.started() && !composing.isEmpty()) typed(composing); return true; }
      /** What is sent is the program's, and can be composed no more. */
      @Override public boolean setComposingRegion(int from, int to) { return true; }
      @Override public boolean deleteSurroundingText(int before, int after) {
        for (int n = 0; n < Math.min(before, 100); n++) sendDownUpKeys(KeyEvent.KEYCODE_DEL);
        for (int n = 0; n < Math.min(after, 100); n++) sendDownUpKeys(KeyEvent.KEYCODE_FORWARD_DEL);
        return true;
      }
      private void sendDownUpKeys(int code) { sendKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, code)); sendKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, code)); }
      @Override public boolean requestCursorUpdates(int mode) {
        caretWanted = (mode & CURSOR_UPDATE_MONITOR) != 0;
        if ((mode & CURSOR_UPDATE_IMMEDIATE) != 0) caretTold();
        return true;
      }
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
