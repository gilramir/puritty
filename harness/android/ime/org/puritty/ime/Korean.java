package org.puritty.ime;

import android.inputmethodservice.InputMethodService;
import android.view.KeyEvent;
import android.view.inputmethod.*;

/**
 * A Korean input method for a real keyboard, to test puritty in an emulator, which has none
 * (docs/android.md AN19). It gives an app what ChromeOS's gives an Android app, by Chromium's
 * arc_ime_service.cc: to a view of no input type nothing but keys; to one of text each character as
 * committed text and no key, in English too; Enter, Backspace, the arrows and Ctrl's as keys, once
 * what is composed is finished. Shift+Space turns it from English to Korean and back. In English "teh" is corrected at the next
 * key, as the Chromebook's trace has it (AN27): deleted, the other word committed, and the key; "hte" the same but late, with the keys'
 * releases before and between. F8 is a Thai letter, and F7 another in its place. F9 is a method's own window used
 * with no key: a while after, two characters are deleted and "xyz" is committed. F6 has Backspace left to the app
 * from then on, as ChromeOS's does (AN30): what is composed is kept until the app says that nothing is. F4 has it left to the
 * app only while the app says there is no text before the cursor (AN31), or
 * has not told what is composed since something was last committed, as ChromeOS's does by the Chromebook's trace (AN32).
 */
public final class Korean extends InputMethodService {
  private static final String KEYS = "rRseEfaqQtTdwWczxvgkoiOjpuPhynbml";
  private static final String JAMO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎㅏㅐㅑㅒㅓㅔㅕㅖㅗㅛㅜㅠㅡㅣ";
  private static final String FIRST = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ", MIDDLE = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ", LAST = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ";
  private static final String[] JOINED = {"ㅗㅏㅘ", "ㅗㅐㅙ", "ㅗㅣㅚ", "ㅜㅓㅝ", "ㅜㅔㅞ", "ㅜㅣㅟ", "ㅡㅣㅢ", "ㄱㅅㄳ", "ㄴㅈㄵ", "ㄴㅎㄶ", "ㄹㄱㄺ", "ㄹㅁㄻ", "ㄹㅂㄼ", "ㄹㅅㄽ", "ㄹㅌㄾ", "ㄹㅍㄿ", "ㄹㅎㅀ", "ㅂㅅㅄ"};
  private boolean korean, leaves, asks, heard, left;
  private String typed = "", word = "";

  @Override public boolean onEvaluateInputViewShown() { return false; }
  @Override public void onStartInput(EditorInfo of, boolean again) { typed = ""; }

  @Override public boolean onKeyDown(int code, KeyEvent e) {
    InputConnection to = getCurrentInputConnection();
    if (to == null || getCurrentInputEditorInfo().inputType == 0 || KeyEvent.isModifierKey(code)) return super.onKeyDown(code, e);
    if (code == KeyEvent.KEYCODE_SPACE && e.isShiftPressed()) { finish(to); korean = !korean; return true; }
    int c = e.getUnicodeChar();
    if (code == KeyEvent.KEYCODE_F6) { leaves = true; asks = false; return true; }
    if (code == KeyEvent.KEYCODE_F4) { asks = true; leaves = false; return true; }
    left = code == KeyEvent.KEYCODE_DEL && leaves;
    if (code == KeyEvent.KEYCODE_DEL && (leaves || asks && (!heard || nothing(to)))) return super.onKeyDown(code, e);
    if (code == KeyEvent.KEYCODE_DEL && !typed.isEmpty()) { typed = typed.substring(0, typed.length() - 1); to.setComposingText(syllable(typed), 1); return true; }
    if (code == KeyEvent.KEYCODE_F8) { commit(to, "\u0e01", 1); return true; }
    if (code == KeyEvent.KEYCODE_F7) { to.deleteSurroundingText(1, 0); commit(to, "\u0e02", 1); return true; }
    if (code == KeyEvent.KEYCODE_F9) {
      new android.os.Handler(getMainLooper()).postDelayed(() -> { to.deleteSurroundingText(2, 0); commit(to, "xyz", 1); }, 500);
      return true;
    }
    if (c < 32 || e.isCtrlPressed() || e.isAltPressed()) { finish(to); return super.onKeyDown(code, e); }
    int at = korean ? KEYS.indexOf(c) : -1;
    if (at < 0 && korean) at = KEYS.indexOf(Character.toLowerCase(c));
    if (at < 0 && !korean) {
      if (word.equals("teh") && !Character.isLetter(c)) { to.deleteSurroundingText(3, 0); commit(to, "the", 1); }
      if (word.equals("hte") && !Character.isLetter(c)) {
        word = "";
        android.os.Handler later = new android.os.Handler(getMainLooper());
        later.postDelayed(() -> to.deleteSurroundingText(3, 0), 80);
        later.postDelayed(() -> { commit(to, "the", 1); commit(to, String.valueOf((char) c), 1); }, 200);
        return true;
      }
      word = Character.isLetter(c) ? word + (char) c : "";
    }
    if (at < 0) { finish(to); commit(to, String.valueOf((char) c), 1); return true; }
    char jamo = JAMO.charAt(at);
    if (syllable(typed + jamo) == null) {
      // A vowel after a last consonant takes it for its own syllable.
      int kept = typed.length() > 1 && vowel(jamo) && !vowel(typed.charAt(typed.length() - 1)) ? typed.length() - 1 : typed.length();
      commit(to, syllable(typed.substring(0, kept)), 1);
      typed = typed.substring(kept);
    }
    typed += jamo;
    to.setComposingText(syllable(typed), 1);
    return true;
  }
  private void commit(InputConnection to, String text, int cursor) { heard = false; to.commitText(text, cursor); }
  /** By each way there is to ask. */
  private static boolean nothing(InputConnection to) {
    CharSequence before = to.getTextBeforeCursor(1, 0);
    ExtractedText all = to.getExtractedText(new ExtractedTextRequest(), 0);
    SurroundingText around = android.os.Build.VERSION.SDK_INT >= 31 ? to.getSurroundingText(1, 1, 0) : null;
    return before == null || before.length() == 0 || all == null || all.text.length() == 0 || android.os.Build.VERSION.SDK_INT >= 31 && (around == null || around.getText().length() == 0);
  }
  @Override public void onUpdateSelection(int a, int b, int from, int to, int composedFrom, int composedTo) {
    super.onUpdateSelection(a, b, from, to, composedFrom, composedTo);
    heard = composedFrom >= 0;
    // After a commit too a field of text says that nothing is composed, and then what is: only what follows a Backspace is heeded.
    if (left && composedFrom < 0) typed = "";
  }
  @Override public boolean onKeyUp(int code, KeyEvent e) {
    if (getCurrentInputConnection() == null || getCurrentInputEditorInfo().inputType == 0 || e.getUnicodeChar() < 32 || e.isCtrlPressed() || e.isAltPressed()) return super.onKeyUp(code, e);
    return true;
  }

  /** As ConfirmCompositionText: what is composed stays, and is no longer composed. */
  private void finish(InputConnection to) {
    if (!typed.isEmpty()) { if (other = !other) to.finishComposingText(); else commit(to, syllable(typed), 1); }
    typed = "";
  }
  /** Every other time the text is committed instead, which other methods do. */
  private boolean other;
  private static boolean vowel(char c) { return c >= 'ㅏ'; }
  private static String joined(String two) { for (String j : JOINED) if (j.startsWith(two)) return j.substring(2); return null; }
  /** What some letters are as one: "" of none, null when they are more than one syllable. */
  private static String syllable(String of) {
    if (of.length() < 2) return of;
    int n = 0;
    while (n < of.length() && !vowel(of.charAt(n))) n++;
    int m = n;
    while (m < of.length() && vowel(of.charAt(m))) m++;
    String middle = of.substring(n, m), last = of.substring(m);
    if (middle.length() == 2) middle = joined(middle);
    if (last.length() == 2) last = joined(last);
    if (middle == null || last == null || middle.length() > 1 || last.length() > 1 || n > 1) return null;
    if (n == 0) return last.isEmpty() && !middle.isEmpty() ? middle : null;
    if (middle.isEmpty()) return null;
    int l = last.isEmpty() ? 0 : LAST.indexOf(last);
    return l < 0 ? null : String.valueOf((char) (0xAC00 + (FIRST.indexOf(of.charAt(0)) * 21 + MIDDLE.indexOf(middle)) * 28 + l));
  }
}
