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
    for (int end = 0; end < 2; end++) {
      if (!gripShown(end)) continue;
      float x = ends[2 * end], y = ends[2 * end + 1], r = gripSize(), to = x + gripSide(end) * r;
      // As Android's own: round, with a corner at the text it is for.
      canvas.drawCircle(to, y + r, r, grip);
      canvas.drawRect(Math.min(x, to), y, Math.max(x, to), y + r, grip);
    }
  }
  @Override public void onWindowFocusChanged(boolean on) {
    super.onWindowFocusChanged(on);
    if (App.started()) Window.focused(on);
    // A window opened over another has that one's keyboard, and may have no use for it.
    if (on) { postDelayed(settle, 400); fingers(); }
  }
  @Override protected void onConfigurationChanged(android.content.res.Configuration now) { super.onConfigurationChanged(now); fingers(); }

  // KEYS

  private static final int LETTER = KeyEvent.META_SHIFT_ON | KeyEvent.META_SHIFT_LEFT_ON | KeyEvent.META_SHIFT_RIGHT_ON | KeyEvent.META_CAPS_LOCK_ON | KeyEvent.META_NUM_LOCK_ON;
  private boolean key(int action, int code, KeyEvent e) {
    // The volume, the power and Android's own keys are Android's.
    if (!App.started() || e.isSystem() && code != KeyEvent.KEYCODE_MENU) return false;
    // Print Screen, which a Chromebook's screenshot key is, is the system's too: one the app takes never reaches it.
    if (code == KeyEvent.KEYCODE_UNKNOWN || code == KeyEvent.KEYCODE_SYSRQ) return false;
    int meta = e.getMetaState() | (row == null ? 0 : row.meta()), right = KeyEvent.META_ALT_RIGHT_ON;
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
    if (row != null && action == 1 && !KeyEvent.isModifierKey(code)) row.used();
    return true;
  }
  /** A dead key's accent, for the next character. */
  private int accent;
  private static String seen(int code, KeyEvent e) {
    int c = e.getUnicodeChar();
    return (e.getAction() == KeyEvent.ACTION_DOWN ? "down " : "up ") + (c > 32 ? Trace.letters() ? "'" + (char) c + "'" : "text" : KeyEvent.keyCodeToString(code)) + " device " + e.getDeviceId() + " flags " + Integer.toHexString(e.getFlags()) + " repeat " + e.getRepeatCount();
  }
  @Override public boolean onKeyDown(int code, KeyEvent e) {
    Trace.say("key " + seen(code, e) + ", live " + live.length() + ", composing " + composing.length());
    if (!KeyEvent.isModifierKey(code)) live = "";
    if (!composing.isEmpty() && !KeyEvent.isModifierKey(code)) {
      // A method that lets a key by has finished what it composed, but says so by another way, which the key can overtake.
      String it = composing;
      typed(it);
      finished = it;
      if (code == KeyEvent.KEYCODE_DEL) at = Math.max(0, at - 1);
      told();
    } else if (code == KeyEvent.KEYCODE_DEL && at > 0) { at--; told(); }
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
    Trace.say("key offered " + seen(code, e));
    if (e.getAction() == KeyEvent.ACTION_DOWN) { offered = e; finished = ""; return false; }
    // Another key's release, which may come between what the method makes of this one.
    if (offered != null && offered.getKeyCode() == code) offered = null;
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
    at += text.length();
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
  /** Where the cursor would be in a field of text that has what was typed: before what is composed. Only how it moves matters. */
  private int at;
  /**
   * The method is told where the cursor is and what of the text is composed, as a field of text tells it after each change: it
   * would go on with the syllable a Backspace took away. The place has to move with what is committed, since Android does not
   * pass on the same thing told twice, and ChromeOS's method, not told since a commit, never gets a Backspace (docs/android.md AN30, AN32).
   */
  private void told() {
    int end = at + composing.length();
    Trace.say("told that the cursor is at " + end + " and what is composed is " + composing.length());
    getContext().getSystemService(InputMethodManager.class).updateSelection(this, end, end, composing.isEmpty() ? -1 : at, composing.isEmpty() ? -1 : end);
  }
  /** What a key finished before its method said so: the same text, said before another key is pressed, is not a second one (docs/android.md AN33). */
  private String finished = "";
  private boolean said(String text) {
    boolean same = !finished.isEmpty() && text.equals(finished) && composing.isEmpty();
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
    out.initialSelStart = out.initialSelEnd = at + composing.length();
    return new BaseInputConnection(this, false) {
      @Override public boolean commitText(CharSequence text, int cursor) {
        Trace.say("commit " + Trace.kind(text) + " at " + cursor + ", live " + live.length() + ", same start " + same(text));
        if (!App.started()) return true;
        String it = text.toString();
        if (!live.isEmpty()) {
          if (ascii(it)) live(it); else { live(""); typed(it); }
          live = "";
        } else if (!said(it)) { typed(it); told(); }
        return true;
      }
      @Override public boolean setComposingText(CharSequence text, int cursor) {
        Trace.say("compose " + Trace.kind(text) + " at " + cursor + ", live " + live.length() + ", same start " + same(text));
        if (!App.started()) return true;
        String it = text.toString();
        if (composing.isEmpty() && ascii(it)) { live(it); return true; }
        if (!live.isEmpty()) live("");
        composing = it;
        finished = "";
        if (composing.isEmpty()) Window.composed(); else Window.compose(composing);
        told();
        return true;
      }
      /** What is composed stays: the last syllable, when the next key is no letter. */
      @Override public boolean finishComposingText() { Trace.say("finish, live " + live.length() + ", composing " + composing.length()); live = ""; if (App.started() && !composing.isEmpty()) { typed(composing); told(); } return true; }
      /** What is sent is the program's, and can be composed no more. */
      @Override public boolean setComposingRegion(int from, int to) { Trace.say("region " + from + " to " + to); return true; }
      @Override public boolean deleteSurroundingText(int before, int after) {
        Trace.say("delete " + before + " before, " + after + " after, live " + live.length());
        if (!App.started()) return true;
        // At once, and not by sendKeyEvent, which has them wait until what is committed next is there, to delete that.
        for (int n = 0; n < Math.min(before, 100); n++) pressed(KeyEvent.KEYCODE_DEL);
        for (int n = 0; n < Math.min(after, 100); n++) pressed(KeyEvent.KEYCODE_FORWARD_DEL);
        return true;
      }
      /**
       * What a field of text would say it has: what is composed, and nothing else, as the rest is the program's
       * (docs/android.md AN31).
       */
      @Override public CharSequence getTextBeforeCursor(int length, int flags) {
        String it = composing.substring(Math.max(0, composing.length() - Math.max(0, length)));
        Trace.say("asked for " + length + " before, given " + it.length());
        return it;
      }
      @Override public CharSequence getTextAfterCursor(int length, int flags) { Trace.say("asked for " + length + " after"); return ""; }
      @Override public CharSequence getSelectedText(int flags) { Trace.say("asked for what is selected"); return null; }
      @Override public SurroundingText getSurroundingText(int before, int after, int flags) {
        String it = composing.substring(Math.max(0, composing.length() - Math.max(0, before)));
        Trace.say("asked for " + before + " before and " + after + " after, given " + it.length());
        return new SurroundingText(it, it.length(), it.length(), at + composing.length() - it.length());
      }
      @Override public ExtractedText getExtractedText(ExtractedTextRequest of, int flags) {
        Trace.say("asked for all the text, given " + composing.length());
        ExtractedText it = new ExtractedText();
        it.text = composing;
        it.startOffset = at;
        it.partialStartOffset = it.partialEndOffset = -1;
        it.selectionStart = it.selectionEnd = composing.length();
        return it;
      }
      @Override public boolean requestCursorUpdates(int mode) {
        caretWanted = (mode & CURSOR_UPDATE_MONITOR) != 0;
        if ((mode & CURSOR_UPDATE_IMMEDIATE) != 0) caretTold();
        return true;
      }
    };
  }

  // A SCREEN'S KEYBOARD, and the row above it (docs/android.md AN20)

  KeyRow row;
  /** A key of the row's. What is being composed is finished first, as a real key does. */
  void press(int code) {
    if (!App.started()) return;
    long now = SystemClock.uptimeMillis();
    KeyEvent down = new KeyEvent(now, now, KeyEvent.ACTION_DOWN, code, 0), up = new KeyEvent(now, now, KeyEvent.ACTION_UP, code, 0);
    boolean had = !live.isEmpty() || !composing.isEmpty();
    if (offer != null) offer.finish();
    onKeyDown(code, down);
    key(0, code, up);
    if (had) anew();
  }
  /** The method is to forget what it composes, which is the program's now. Posted, since a method may be the one that is asking. */
  private void anew() { live = ""; post(() -> getContext().getSystemService(InputMethodManager.class).restartInput(this)); }
  void letter(char it) {
    if (!App.started()) return;
    boolean had = !live.isEmpty() || !composing.isEmpty();
    if (!composing.isEmpty()) { typed(composing); told(); }
    typed(String.valueOf(it));
    if (had) anew();
  }
  /** puritty's own menu, by its click for one, where the cursor is. */
  void menu() {
    if (!App.started()) return;
    if (offer != null) offer.finish();
    int ctrl = KeyEvent.META_CTRL_ON;
    Window.pointer(0, 2, ctrl, touchX, touchY);
    Window.pointer(1, 2, ctrl, touchX, touchY);
  }
  private boolean realKeyboard() {
    android.content.res.Configuration now = getResources().getConfiguration();
    return now.keyboard != android.content.res.Configuration.KEYBOARD_NOKEYS && now.hardKeyboardHidden != android.content.res.Configuration.HARDKEYBOARDHIDDEN_YES;
  }
  /** Whether there is something to type into, and whether the keyboard was put away for want of it. */
  private boolean wanted = true, away;
  private long tapped;
  private final Runnable settle = () -> {
    if (wanted) {
      if (away || SystemClock.uptimeMillis() - tapped < 1500) keyboard(true);
      away = false;
    } else if (((Puritty) getContext()).keyboardUp()) { keyboard(false); away = true; }
  };
  /** The program says so at each frame; one question that follows another is not to make it jump. */
  void typing(boolean on) {
    if (on == wanted) return;
    wanted = on;
    removeCallbacks(settle);
    postDelayed(settle, 100);
  }
  /** It comes where there is no real keyboard, or where the user has asked for both. */
  private void keyboard(boolean up) {
    InputMethodManager methods = getContext().getSystemService(InputMethodManager.class);
    if (up) methods.showSoftInput(this, 0); else methods.hideSoftInputFromWindow(getWindowToken(), 0);
  }
  /** The row's own key for it: a list is searched by typing, though it has no field. */
  void keyboard() { away = false; keyboard(!((Puritty) getContext()).keyboardUp()); }
  /** No real keyboard, or both asked for: what is pressed is then made for a finger. */
  private void fingers() {
    boolean both = false;
    try { both = android.provider.Settings.Secure.getInt(getContext().getContentResolver(), "show_ime_with_hard_keyboard", 0) == 1; } catch (SecurityException e) { android.util.Log.w("puritty", "not told whether both keyboards are asked for", e); }
    Window.fingers(both || !realKeyboard());
  }
  /** The row is there with the screen's keyboard, and without a real one. */
  boolean rowWanted(boolean keyboardShown) { return keyboardShown || !realKeyboard(); }

  /**
   * English a screen's keyboard composes is sent as it is typed, and put right as it changes: a program is to have each letter
   * at once, as an editor's commands are letters. What is not ASCII is shown at the cursor until it is done.
   */
  private String live = "";
  private static boolean ascii(String it) { for (int i = 0; i < it.length(); i++) if (it.charAt(i) < 32 || it.charAt(i) > 126) return false; return true; }
  private int same(CharSequence it) { int n = 0; while (n < it.length() && n < live.length() && it.charAt(n) == live.charAt(n)) n++; return n; }
  private void pressed(int code) { if (code == KeyEvent.KEYCODE_DEL) at = Math.max(0, at - 1); key(1, code, new KeyEvent(KeyEvent.ACTION_DOWN, code)); key(0, code, new KeyEvent(KeyEvent.ACTION_UP, code)); }
  private void live(String now) {
    int same = 0;
    while (same < now.length() && same < live.length() && now.charAt(same) == live.charAt(same)) same++;
    for (int n = live.length(); n > same; n--) pressed(KeyEvent.KEYCODE_DEL);
    // A letter typed with the row's Ctrl or Alt is no part of a word: taken back, it would take what was before it.
    boolean chord = row != null && row.meta() != 0;
    for (int n = same; n < now.length(); n++) typed(now.substring(n, n + 1));
    live = now;
    if (chord) anew();
  }

  // THE POINTER

  private int buttons, meta;
  private static final int[] ANDROID = {MotionEvent.BUTTON_PRIMARY, MotionEvent.BUTTON_SECONDARY, MotionEvent.BUTTON_TERTIARY};
  /** Every change of the buttons held is told, whichever event it came with. */
  private void buttons(int now, int x, int y) {
    for (int b = 0; b < 3; b++) {
      boolean was = (buttons & ANDROID[b]) != 0, is = (now & ANDROID[b]) != 0;
      if (was == is) continue;
      Trace.say("button " + (b + 1) + (is ? " down" : " up") + " at " + x + "," + y + ", meta " + Integer.toHexString(meta));
      Window.pointer(is ? 0 : 1, b + 1, meta, x, y);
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

  // A FINGER (docs/android.md AN20): each gesture is the pointer's or the wheel's own for the same

  private int touchX, touchY;
  private float turned;
  private boolean selecting, pinching;
  /** The modifiers of what a held finger does: Shift over text, and none where a thing is taken hold of. */
  private int holding;
  /** Where a finger came down, and the way it goes: 1 up or down, 2 across. */
  private float downX, downY;
  private int way;
  private android.widget.OverScroller fling;
  private ActionMode offer;
  private float step() { return 24 * getResources().getDisplayMetrics().density; }
  private final GestureDetector gestures = new GestureDetector(getContext(), new GestureDetector.SimpleOnGestureListener() {
    @Override public boolean onDown(MotionEvent e) { stop(); turned = 0; way = 0; downX = e.getX(); downY = e.getY(); return true; }
    @Override public boolean onSingleTapUp(MotionEvent e) {
      touched(e);
      if (offer != null) offer.finish();
      // Ctrl from the row too: another file chosen, a link opened.
      int with = meta | (row == null ? 0 : row.meta());
      // With something selected, a tap lets go of it, and the program has the next.
      if (with == 0 && ends != null) with = KeyEvent.META_SHIFT_ON;
      Window.pointer(0, 1, with, touchX, touchY);
      Window.pointer(1, 1, with, touchX, touchY);
      if (row != null) row.used();
      // Once the program has had the tap, which may have opened a field or closed one.
      tapped = SystemClock.uptimeMillis();
      postDelayed(() -> { if (wanted) keyboard(true); }, 120);
      return true;
    }
    @Override public boolean onScroll(MotionEvent from, MotionEvent to, float dx, float dy) {
      if (selecting || pinching) return true;
      // Which way it goes is settled as it begins: across is to another tab, and is done when it is let go.
      if (way == 0) way = to.getPointerCount() == 1 && Math.abs(to.getX() - downX) > 1.5f * Math.abs(to.getY() - downY) ? 2 : 1;
      if (way == 2) return true;
      touched(to);
      turned = wheel(turned - dy / step(), 4, 5, touchX, touchY);
      return true;
    }
    @Override public boolean onFling(MotionEvent from, MotionEvent to, float vx, float vy) {
      if (selecting || pinching || way == 2 || Math.abs(vy) < Math.abs(vx)) return true;
      fling = new android.widget.OverScroller(getContext());
      fling.fling(0, 0, 0, Math.round(vy), 0, 0, -1000000, 1000000);
      postOnAnimation(new Runnable() {
        private int was;
        @Override public void run() {
          if (fling == null || !fling.computeScrollOffset()) return;
          turned = wheel(turned + (fling.getCurrY() - was) / step(), 4, 5, touchX, touchY);
          was = fling.getCurrY();
          postOnAnimation(this);
        }
      });
      return true;
    }
    /**
     * A word, and more with a drag: a double click held, with Shift, which is puritty's own over a program that takes the mouse.
     * Where nothing is typed, as in a list of files or tmux's map, it is a button held: what is under it goes with the finger.
     */
    @Override public void onLongPress(MotionEvent e) {
      if (pinching) return;
      touched(e);
      performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
      selecting = true;
      holding = wanted ? KeyEvent.META_SHIFT_ON : 0;
      if (wanted) {
        Window.pointer(0, 1, holding, touchX, touchY);
        Window.pointer(1, 1, holding, touchX, touchY);
      }
      Window.pointer(0, 1, holding, touchX, touchY);
    }
  });
  private final ScaleGestureDetector pinch = new ScaleGestureDetector(getContext(), new ScaleGestureDetector.SimpleOnScaleGestureListener() {
    private float scale;
    @Override public boolean onScaleBegin(ScaleGestureDetector d) { if (selecting) return false; pinching = true; scale = 1; return true; }
    /** A point of the font's size for each tenth, by Ctrl and the wheel. */
    @Override public boolean onScale(ScaleGestureDetector d) {
      scale *= d.getScaleFactor();
      for (; scale > 1.1f; scale /= 1.1f) Window.pointer(0, 4, KeyEvent.META_CTRL_ON, touchX, touchY);
      for (; scale < 1 / 1.1f; scale *= 1.1f) Window.pointer(0, 5, KeyEvent.META_CTRL_ON, touchX, touchY);
      return true;
    }
  });

  // A SELECTION'S ENDS (docs/android.md AN21)

  private int[] ends;
  private String linkName = "", link = "";
  private final Paint grip = new Paint(Paint.ANTI_ALIAS_FLAG);
  { grip.setColor(0xFF0078D4); }
  /** The end under a finger, 0 or 1, or -1; and how far the finger is from the middle of the cell it is for. */
  private int gripping = -1;
  private float gripX, gripY;
  private float gripSize() { return 10 * getResources().getDisplayMetrics().density; }
  private boolean gripShown(int end) { return ends != null && ends[2 * end + 1] >= 0; }
  /** Which side of its text a handle hangs: outside what is selected, or inside where the window ends. */
  private int gripSide(int end) {
    float x = ends[2 * end], wide = 2 * gripSize();
    return end == 0 ? x < wide ? 1 : -1 : x + wide > getWidth() ? -1 : 1;
  }
  void grips(int[] now, String name, String uri) {
    boolean other = !uri.equals(link);
    ends = now; linkName = name; link = uri;
    invalidate();
    if (other && offer != null) offer.invalidate();
  }
  /** The end whose handle is near enough, the nearer of two. */
  private int gripAt(float x, float y) {
    int found = -1;
    float r = gripSize(), least = step();
    for (int end = 0; end < 2; end++) {
      if (!gripShown(end)) continue;
      float far = (float) Math.hypot(x - ends[2 * end] - gripSide(end) * r, y - ends[2 * end + 1] - r);
      if (far <= least) { least = far; found = end; }
    }
    return found;
  }
  private float middleX(int end) { return ends[2 * end] + (end == 0 ? 0.5f : -0.5f) * Window.cellWidth(); }
  private float middleY(int end) { return ends[2 * end + 1] - 0.5f * Window.cellHeight(); }
  /** A finger on a handle drags that end, the text above the finger staying in sight. Whether this was one's. */
  private boolean gripped(MotionEvent e, int what) {
    if (what == MotionEvent.ACTION_DOWN) {
      gripping = gripAt(e.getX(), e.getY());
      if (gripping < 0) return false;
      stop();
      if (offer != null) offer.finish();
      gripX = e.getX() - middleX(gripping);
      gripY = e.getY() - middleY(gripping);
      Window.gripped(gripping == 1);
      return true;
    }
    if (gripping < 0) return false;
    int x = Math.round(e.getX() - gripX), y = Math.round(e.getY() - gripY);
    if (what == MotionEvent.ACTION_MOVE) Window.pointer(2, 0, KeyEvent.META_SHIFT_ON, x, y);
    if (what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL) {
      gripping = -1;
      touchX = x; touchY = y;
      Window.pointer(1, 1, KeyEvent.META_SHIFT_ON, x, y);
      if (what == MotionEvent.ACTION_UP) offered();
    }
    return true;
  }
  /** The link the selection begins on, by the click that opens one, over a program that takes the mouse too. */
  private void openLink() {
    if (!gripShown(0)) return;
    int with = KeyEvent.META_CTRL_ON | KeyEvent.META_SHIFT_ON, x = Math.round(middleX(0)), y = Math.round(middleY(0));
    Window.pointer(0, 1, with, x, y);
    Window.pointer(1, 1, with, x, y);
  }

  // The second of two quick taps is a click as well, and the program's own double click: the detector would keep it.
  { pinch.setQuickScaleEnabled(false); gestures.setOnDoubleTapListener(null); }
  private void touched(MotionEvent e) { touchX = (int) e.getX(); touchY = (int) e.getY(); }
  private void stop() { if (fling != null) fling.abortAnimation(); fling = null; }

  /** What can be done with what was selected, by Android's own little bar. */
  private void offered() {
    int x = touchX, y = touchY;
    offer = startActionMode(new ActionMode.Callback2() {
      @Override public boolean onCreateActionMode(ActionMode mode, Menu menu) { return true; }
      /** Again when the program has said what the selection is on. */
      @Override public boolean onPrepareActionMode(ActionMode mode, Menu menu) {
        menu.clear();
        // The end of a long name is what says whose it is.
        if (!link.isEmpty()) menu.add(0, 4, 0, "Open " + (linkName.length() > 30 ? "…" + linkName.substring(linkName.length() - 29) : linkName));
        menu.add(0, 1, 1, android.R.string.copy);
        menu.add(0, 2, 2, android.R.string.paste);
        if (!link.isEmpty()) menu.add(0, 5, 3, "Copy link");
        menu.add(0, 3, 4, "Menu…");
        return true;
      }
      @Override public boolean onActionItemClicked(ActionMode mode, MenuItem item) {
        switch (item.getItemId()) {
          case 1: Window.copySelected(); break;
          case 2: Window.pasteClipboard(); break;
          case 4: openLink(); break;
          case 5: App.of(getContext()).copy(link); break;
          default: menu();
        }
        mode.finish();
        return true;
      }
      @Override public void onDestroyActionMode(ActionMode mode) { if (offer == mode) offer = null; }
      @Override public void onGetContentRect(ActionMode mode, View view, Rect out) { int by = Math.round(step()); out.set(x - by, y - by, x + by, y + by); }
    }, ActionMode.TYPE_FLOATING);
  }

  @SuppressWarnings("ClickableViewAccessibility")
  /** Files over the window (docs/android.md AN24). What they are is not known until they are let go, as apps name their kinds as they like. */
  @Override public boolean onDragEvent(DragEvent e) {
    Puritty window = (Puritty) getContext();
    if (!App.started() || window instanceof Settings) return false;
    switch (e.getAction()) {
      case DragEvent.ACTION_DRAG_LOCATION: Window.draggedOver((int) e.getX(), (int) e.getY()); return true;
      case DragEvent.ACTION_DRAG_EXITED: Window.dragLeft(); return true;
      case DragEvent.ACTION_DROP:
        Window.draggedOver((int) e.getX(), (int) e.getY());
        if (App.of(window).dropped(e.getClipData(), e)) return true;
        Window.dragLeft();
        return false;
      default: return true;
    }
  }
  @Override public boolean onTouchEvent(MotionEvent e) {
    if (!App.started()) return true;
    int x = (int) e.getX(), y = (int) e.getY();
    meta = e.getMetaState();
    int what = e.getActionMasked();
    if (what == MotionEvent.ACTION_DOWN) { requestFocus(); Window.pressedBy(!pointing(e)); }
    if (pointing(e)) {
      // A click made by a program has no button, and is the first one's.
      if (what == MotionEvent.ACTION_DOWN) buttons(e.getButtonState() == 0 ? MotionEvent.BUTTON_PRIMARY : e.getButtonState(), x, y);
      else if (what == MotionEvent.ACTION_MOVE) Window.pointer(2, 0, meta, x, y);
      else if (what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL) buttons(e.getButtonState(), x, y);
      return true;
    }
    if (gripped(e, what)) return true;
    if (what == MotionEvent.ACTION_DOWN) selecting = pinching = false;
    if (what == MotionEvent.ACTION_POINTER_DOWN) way = 1;
    pinch.onTouchEvent(e);
    gestures.onTouchEvent(e);
    if (way == 2 && what == MotionEvent.ACTION_UP && !selecting && !pinching && Math.abs(e.getX() - downX) > 2 * step()) Window.swiped(e.getX() < downX);
    if (selecting && what == MotionEvent.ACTION_MOVE) { touched(e); Window.pointer(2, 0, holding, x, y); }
    if (selecting && (what == MotionEvent.ACTION_UP || what == MotionEvent.ACTION_CANCEL)) {
      selecting = false;
      Window.pointer(1, 1, holding, x, y);
      if (what == MotionEvent.ACTION_UP && holding != 0) offered();
    }
    return true;
  }
}
