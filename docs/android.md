# puritty on Android: a survey (2026-12-30)

Gilbert, 2026-12-29 and 30: after the Ghidra analyzer, puritty on Android is the
next program for Geng's JVM backend, on this branch, `android`, taken from
`proofs`. This survey says what puritty asks of a system, what Android has for
each, what was measured on nene, the main decision, and an order to build it
in. Sections are AN1, AN2, and so on; the questions are last (AN9), each with
a leaning.

What was measured is marked so. Facts read in a source name it. "General
knowledge" was not checked here, and "inferred" was reasoned and not run.
**Nothing here ran on Android**: there is no phone, emulator or SDK on nene.

## AN1 · What it would be

An ssh terminal: puritty's host list, its built-in ssh client, tabs, `tmux -CC`
and its settings, on a phone or a tablet, with the screen's keyboard or a real
one. There is no local shell at first. puritty's local terminal needs a pty,
which Java has no call for, and an app's own shell can reach little on Android.

`tmux -CC` matters more here than on a desktop: a phone drops its connection
often, and tmux keeps the session.

## AN2 · What puritty asks of a system

Android is a third platform beside Linux and Windows, not a second puritty. The
terminal (`vt`), the ssh and tmux protocols and nearly all of `app/src` are Geng
that names no system. Compiling the whole app for the JVM with nothing added
listed what it lacks (measured):

| what | how much | on Android |
|---|---|---|
| `Window` | 25 functions of C on X11 | Java, over one `View` (AN5) |
| `SshCrypto` | 20 functions of C, PuTTY's | the main open choice (AN6) |
| `Text` | 3 functions of C | Java: widths from `Paint` |
| `Os.Process` | a pty: its size, its directory, its foreground program | left out, with the local shell |
| `Os.File` | `tryLock`, `owner`, `handleMetadata` | one process has no need of the lock; the other two are to be looked at |
| `Os.Env` | `executable`, and whether output is a terminal | left out |
| `app/<platform>/src` | six modules, 504 lines on Linux, 388 on Windows | written again (AN5) |

**One assumption of the app's does not hold.** puritty opens another window, and
its settings, by starting its own program again (`Main`, `Start`,
`SettingsProgram`). An Android app cannot. Tabs cover the first. The settings
need to open in the same process, which is the largest change to shared code
seen so far.

## AN3 · What was measured

**The terminal core gives native's screen on the JVM and on arm64.** `vt` was
compiled with no change to its source, and all 13 of `harness/perf.py`'s
throughput inputs gave the same dump three ways: native x86-64, the JVM, and
native arm64 under QEMU.

**On Java it is 1.5 to 2.6 times native's time, once one limit is off.**
Milliseconds for one pass over an input, after warming up, on nene:

| input | native | Java as it comes | Java with no size limit |
|---|---|---|---|
| gitlog | 72 | 1,194 | 105 |
| ls | 39 | 616 | 64 |
| cup | 58 | 2,719 | 113 |
| dense cells | 22 | 1,477 | 58 |
| unicode | 15 | 66 | 29 |
| scrolling | 36 | 1,260 | 66 |

HotSpot never compiles a method of over 8,000 bytes, and the parser's loop is
21,683. The last column is `-XX:-DontCompileHugeMethods`. Even that column's
slowest is over 100 MB a second, far more than an ssh connection brings a phone.

**The whole app does not build for the JVM yet.** With empty stand-ins in Java
for the missing C, all 96 modules compile, and the backend then refuses two
functions whose code is longer than a branch can cross (32 KB):

| function | size | with the inliner off |
|---|---|---|
| a loop in `Main` | 44,658 bytes | 33,788 |
| the parser's loop, with everything the app adds | 52,157 bytes | 46,827 |

So Geng has to split long functions before anything else here can run. It is
one piece of work with the limit above, and every JVM program gains from it
(geng-lang `docs/m6-jvm.md` §JV29).

**Android's own limit is 10,000 instructions**
(`kDefaultHugeMethodThreshold`, ART's `compiler_options.h`, Android 16).
D8 takes the core's JAR and makes 0.8 MB of it, and the parser's loop is
4,364 instructions there. At the same rate the app's would be about 10,500,
over the limit (inferred). Which of ART's compilers hold to the limit was not
found.

**The C builds for arm64 too.** Geng's runtime, its collector, the core, and all
51 files of `ssh-crypto` compile for arm64, against musl. FreeType, HarfBuzz and
Android's own C library were not tried.

**Not measured, and it decides the most: speed on a phone.** ART is not
HotSpot, and a phone's processor is not nene's.

## AN4 · The main decision: Java's bytecode, or C

| | A. Geng to Java's bytecode | B. Geng to C, with the NDK |
|---|---|---|
| the core's speed | 1.5–2.6× native on HotSpot; ART unknown | native |
| keyboard, clipboard, service, keys, permissions | called directly: they are Java | each crosses JNI, and needs Java written as well |
| drawing text | Android shapes it, with its fonts and its emoji | FreeType and HarfBuzz, built for Android |
| ssh's cryptography | to choose (AN6) | PuTTY's C, as now |
| Geng needs | functions split; the `android` runtime (step 7) | a new C target, and the collector on Android's C library |
| processors | one APK for all | one library for each |
| debugging | Java's traces | native crash dumps |

**Leaning: A.** Most of what is new on Android is its system, and that is all
Java. B would still need a Java half, and would add JNI between the two. A is
also the backend this program was chosen to exercise. The risk is ART's speed,
so that is measured first (AN8 step 2), before any window is written. If it
fails, the core alone can be C behind JNI and the rest of A stands.

## AN5 · Each piece, on Android

- **The window.** One `Activity` with one `View`. puritty already sends its
  platform a display list as bytes, so Java reads the list and draws it on a
  `Canvas`, into a bitmap it keeps, as Windows does. Styled text, underlines, box
  drawing, images and the cursor are all in the list.
- **Text.** Android's `Paint` shapes, falls back to its fonts for Korean, Thai
  and emoji, and measures. Cells stay the core's: each cluster is drawn at its
  own cell. A user's font is a file they pick. Ligatures and the corpus of hard
  text need checking by eye and by picture.
- **The screen's keyboard.** The `View` answers with an `InputConnection`, and
  composing text, which Korean needs, becomes the `Preedit` and `Commit` events
  puritty has. This is the piece most likely to misbehave from one keyboard to
  another: Termux (`TerminalView.java`) asks for no input type at all, and keeps
  a second mode for keyboards, Samsung's among them, that mishandle it.
- **Keys a phone lacks.** Esc, Tab, Ctrl, Alt and the arrows need a row above
  the keyboard, as other terminals have.
- **Touch.** A drag scrolls, a long press selects, two fingers change the font's
  size, a tap goes to the program if it asked for the mouse. This is new design:
  puritty has only had a pointer.
- **Staying connected in the background.** This needs a foreground service with a
  notification. Its type matters: `dataSync` is stopped after 6 hours in a day;
  `specialUse` is for what no other type covers and is explained to Play's
  reviewers. ConnectBot declares `remoteMessaging`, whose text is about
  messages between devices. Leaning: `specialUse`.
- **When Android ends the app anyway**, puritty's own restoring of sessions, and
  tmux, bring the work back.
- **Secrets.** Passwords and passphrases are encrypted by a key in Android's
  Keystore, as `SecretStore`. There is no ssh agent: keys are the app's own files,
  brought in with Android's file picker.
- **The local network.** An app that targets Android 17 (API 37) must ask before
  it connects to an address on the local network, and a refusal looks like a
  timeout. puritty would target 36, where it is granted, and should ask from 37.
- **The clipboard, links and notifications** are a call each.

## AN6 · The cryptography

Android's own provider (Conscrypt's `CAPABILITIES.md`) has AES-GCM, HMAC, RSA and
the NIST curves. It lists no X25519 or Ed25519; Android 14's notes say X25519
came then, in part. Our floor is Android 8 (API 26), and
`curve25519-sha256` is puritty's only key exchange, so it is not enough alone.

- **1. Bouncy Castle's low-level classes**, plain Java with X25519, Ed25519,
  ChaCha20, Poly1305 and bcrypt (general knowledge). No NDK, one APK, and it runs
  on a desktop's Java, so ssh can be tested here against `sshd`. Opening PuTTY's
  key files would be ours to write.
- **2. PuTTY's C through JNI.** The code puritty has and trusts, key files
  included. It needs the NDK, a library for each processor, and pages of 16 KB
  (general knowledge).
- **3. Writing it in Geng.** Not proposed: nothing holds Java to constant time.

**Leaning: 1**, with AES-GCM from Android, which is faster. Whether Bouncy
Castle's X25519 and Ed25519 avoid timing that depends on secrets is to be read
before it is taken.

## AN7 · Building and testing

- **The APK** is made without Gradle: `javac`, D8, `aapt2`, zip and signing, under
  2 s in the probe (geng-lang `docs/m6-jvm.md` §JV5).
- **The SDK's license is Gilbert's to accept.** `android.jar`, the emulator and
  the NDK all need it. nene has `/dev/kvm`, so an emulator can run here.
- **Most of it can be tested on a desktop's Java**: the core's 13 dumps, ssh
  against `sshd`, tmux. The display list's drawing, the keyboard and the service
  need the emulator; speed needs a phone.
- **Handing it out.** An APK installs over `adb` or from a file. Play needs target
  API 36, and asks every developer to be verified from 2027 on (§JV5).

## AN8 · The order

Each step ends in something that runs.

1. **Geng: split long functions**, under 8,000 bytes. Ends with the table in AN3
   at its last column's speed with Java as it comes, and the whole app building.
2. **The core on a phone.** An APK that only runs the 13 inputs and shows the
   times. This needs the license, and it settles AN4. It includes Geng's
   `android` runtime, as far as a program without a window needs it.
3. **ssh on a desktop's Java**: `SshCrypto` in Java, against the real `sshd` the
   Linux tests use.
4. **The window**: the display list drawn, a hardware keyboard, one connection.
   The first usable build.
5. **A phone's hands**: the screen's keyboard, Korean, the row of keys, touch,
   selection.
6. **Staying alive**: the service, reconnecting, Keystore, permissions.
7. **Settings in the same process**, the host list for a small screen, a user
   guide, an icon.

Steps 1 and 3 need nothing from Android and can start now.

## AN9 · Questions for Gilbert, with leanings

1. **Bytecode or C** (AN4)? *Leaning: bytecode, held to step 2's times on a
   phone.*
2. **The SDK's license**: will you read and accept it? Steps 2 and 4 on wait for
   it. *Nothing that needs it has been downloaded.*
3. **Which phone or tablet**, and which Android, will you use it on? Step 2 wants
   that one.
4. **The cryptography** (AN6)? *Leaning: Bouncy Castle, with Android's AES-GCM.*
5. **No local shell at first** (AN1)? *Leaning: yes.*
6. **Is Play a goal, or only an APK to install?** *Leaning: an APK first; nothing
   above shuts Play out.*

## AN10 · Found on the way

**`harness/bench`'s own times are wrong: it prints 0 ms** for every input, on
x86-64 native. The optimizer moves the parsing, which is pure, past the second
reading of the clock. `harness/perf.py`'s times come from there; its instruction
counts are of the whole program and are not touched. AN3's times were taken with
a changed copy that uses each result before it reads the clock. The fix belongs
on `main`.
