# puritty on Android: a survey (2026-12-30)

Gilbert, 2026-12-29 and 30: after the Ghidra analyzer, puritty on Android is the
next program for Geng's JVM backend, on this branch, `android`, taken from
`proofs`. This survey says what puritty asks of a system, what Android has for
each, what was measured on nene, the main decision, and an order to build it
in. Sections are AN1, AN2, and so on; the questions are last (AN9), each with
a leaning.

What was measured is marked so. Facts read in a source name it. "General
knowledge" was not checked here, and "inferred" was reasoned and not run.
The survey was written before anything ran on Android; the terminal core has since,
in an emulator (AN3).

**Decided the same day** (AN9): Java's bytecode, Bouncy Castle, ssh only, and
Google Play as the goal. **The first machine is Gilbert's Chromebook**, which has
a keyboard; tablets, phones and the screen's keyboard come after, and are thought
out on the way (AN11).

## AN1 · What it would be

An ssh terminal: puritty's host list, its built-in ssh client, tabs, `tmux -CC`
and its settings, on a phone or a tablet, with the screen's keyboard or a real
one. There is no local shell at first. puritty's local terminal needs a pty,
which Java has no call for, and an app's own shell can reach little on Android.

`tmux -CC` matters more here than on a desktop: a phone drops its connection
often, and tmux keeps the session.

**Could it have a local shell?** In part, and it is not planned. An app may start
Android's own `/system/bin/sh`, which runs as the app and sees the app's own
files and little else (general knowledge). A program the app downloads cannot be
run: since Android 10 an app that targets it may not execute a file in its own
writable folder, only what its APK carries. A terminal also needs a pty, which
Java cannot make by itself, so it would need C. On a Chromebook the Linux
environment is another machine as far as an Android app can tell, and ssh to an
`sshd` in it is the way there.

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

**The whole app did not build for the JVM.** With empty stand-ins in Java
for the missing C, all 96 modules compile, and the backend then refuses two
functions whose code is longer than a branch can cross (32 KB):

| function | size | with the inliner off |
|---|---|---|
| a loop in `Main` | 44,658 bytes | 33,788 |
| the parser's loop, with everything the app adds | 52,157 bytes | 46,827 |

**Since step 1 (AN8), Geng cuts a long function into methods Java compiles**
(geng-lang `docs/m6-jvm.md` §JV30), and both are gone. The core on Java as it
comes, the same day and the same way:

| input | native | Java, cut |
|---|---|---|
| gitlog | 72 | 100 |
| ls | 41 | 55 |
| cup | 57 | 77 |
| dense cells | 22 | 32 |
| unicode | 15 | 26–34 |
| scrolling | 36 | 48–63 |

The whole app builds, over the empty stand-ins: a JAR of 6.5 MB, none of its
methods over 8,000 bytes, and one DEX file of 6.1 MB, which D8 makes without a
warning. `--help` prints from it. No more of it was run.

**Android's own limit is 10,000 instructions**
(`kDefaultHugeMethodThreshold`, ART's `compiler_options.h`, Android 16).
D8 takes the core's JAR and makes 0.8 MB of it, and the parser's loop is
4,364 instructions there before it was cut. Which of ART's compilers hold to the limit was not
found.

**The C builds for arm64 too.** Geng's runtime, its collector, the core, and all
51 files of `ssh-crypto` compile for arm64, against musl. FreeType, HarfBuzz and
Android's own C library were not tried.

**The core runs on Android** (2026-12-30, after the license was accepted): Android
16 in the emulator on nene, with KVM and 4 of its cores, other work running beside
it. The benchmark's DEX was run by `dalvikvm64`, with no app around it, and gave
desktop Java's `historyBound` on the two inputs whose answers were compared, gitlog
and cup. Milliseconds a pass, the median of 12, compiled ahead of time by
`dex2oat64` at `speed`:

| input | native, on nene itself | Android, cut | Android, not cut | Android, cut, a second |
|---|---|---|---|---|
| gitlog | 72 | 500 | 461 | 52 MB |
| cup | 57 | 377 | 369 | 49 MB |
| ls | 41 | 305 | 295 | 80 MB |
| dense cells | 22 | 180 | 204 | 62 MB |

- It is 5 to 8 times native's time, where desktop Java is under 2 on these. Why was not
  looked at. An emulator is part of it, and native was not run inside one.
- Cutting functions makes little difference here. ART compiled them long or short.
- Some 50 MB a second is still far more than an ssh connection brings.

**On the Chromebook** it is 10 to 52 MB a second (AN12).

## AN4 · The main decision: Java's bytecode, or C

| | A. Geng to Java's bytecode | B. Geng to C, with the NDK |
|---|---|---|
| the core's speed | 1.3–2.3× native on HotSpot; ART unknown | native |
| keyboard, clipboard, service, keys, permissions | called directly: they are Java | each crosses JNI, and needs Java written as well |
| drawing text | Android shapes it, with its fonts and its emoji | FreeType and HarfBuzz, built for Android |
| ssh's cryptography | to choose (AN6) | PuTTY's C, as now |
| Geng needs | functions split (done); the `android` runtime (step 7) | a new C target, and the collector on Android's C library |
| processors | one APK for all, and a Chromebook's may be Intel's or ARM | one library for each |
| debugging | Java's traces | native crash dumps |

**Decided: A**, held to the times of AN8 step 2. Most of what is new on Android is its system, and that is all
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
  the keyboard, as other terminals have (since done, AN20).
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

**Decided: 1**, with AES-GCM from Android, which is faster. *Built (AN13)*, with less
of Bouncy Castle than this says: its X25519 and Ed25519, which were read first.

## AN7 · Building and testing

- **The APK** is made without Gradle: `javac`, D8, `aapt2`, zip and signing, under
  2 s in the probe (geng-lang `docs/m6-jvm.md` §JV5).
- **The SDK's license** is at https://developer.android.com/studio/terms. Gilbert
  accepted it on 2026-12-30, and the SDK is in `~/Android/Sdk` on nene. `android.jar`, the emulator and
  the NDK all need it. The emulator boots Android 16 on nene in 39 s. Geng
  uses the SDK and carries none of it: `android.jar` is only compiled against,
  and whoever builds an app installs their own SDK.
- **Most of it can be tested on a desktop's Java**: the core's 13 dumps, ssh
  against `sshd`, tmux. The display list's drawing, the keyboard and the service
  need the emulator; speed needs a phone.
- **On the Chromebook**, Linux is turned on, then "Develop Android apps" and ADB
  debugging in its settings; `adb connect arc` and `adb install` from its Linux
  terminal then install an APK. Developer mode is not needed on one sold after
  2020.
- **Google Play** takes an app bundle, not an APK, from every new app, which
  Google's `bundletool` makes on a command line; target API 36; and a declaration
  of each foreground service, with a description of what it is for. Developers
  are to be verified (§JV5). **A personal account made after 2023-11-13 must run a
  closed test first, with at least 12 testers for 14 days without a break.** That
  takes people as well as time, so it is worth starting early. Gilbert has no
  developer account yet (2026-12-30), so a personal one would be new and this
  applies to it.

## AN8 · The order

Each step ends in something that runs.

1. **Geng: split long functions.** *Done 2026-12-30* (AN3).
2. **The core on the Chromebook.** An APK that only runs the 13 inputs and shows
   the times. It settles AN4. *Done 2026-12-30* (AN12): 10 to 52 MB a second on the
   Chromebook, so it is bytecode. It needed nothing new of Geng: the
   core is a library with `runtime = "host"`, and the app's shell is Java. Geng's
   `android` runtime waits for a step that needs it.
3. **ssh on a desktop's Java**: `SshCrypto` in Java, against the real `sshd` the
   Linux tests use. *Done 2026-12-30* (AN13), and its cryptography on Android 13.
4. **The window**: the display list drawn, the Chromebook's keyboard and
   touchpad, resizing, one connection. The first build Gilbert can use.
   *Done 2026-12-30* (AN14) in the emulator; the Chromebook has yet to run it.
5. **Staying alive**: the service, reconnecting, Keystore, permissions. *The service and its
   permission done 2026-12-31* (AN16), *and Keystore* (AN17).
6. **Settings in the same process**, the host list, copy and paste, Korean by a
   real keyboard, a user guide, an icon (AN16). The first build for others.
7. **Google Play**: the bundle, the declarations, the closed test.
8. **Tablets, then phones** (AN11): the screen's keyboard, touch, small screens.

## AN9 · The questions, and Gilbert's answers

Answered 2026-12-30.

1. **Bytecode or C** (AN4)? *Bytecode, held to step 2's times.*
2. **The SDK's license**: *accepted, and installed.*
3. **Which device?** *A Lenovo Chromebook, code name "beetley": an Intel Pentium
   Silver N6000 (4 threads, 1.1 GHz, 3.3 at most), 8 GB of memory, ChromeOS
   158.0.8127.98, and Android 13 (API 33).*
4. **The cryptography** (AN6)? *Bouncy Castle, with Android's AES-GCM.*
5. **A local shell?** *No: ssh only, and not just at first.*
6. **Is Play a goal?** *Yes, to release there.*

## AN10 · Found on the way

**`harness/bench`'s own times are wrong: it prints 0 ms** for every input, on
x86-64 native. The optimizer moves the parsing, which is pure, past the second
reading of the clock. `harness/perf.py`'s times come from there; its instruction
counts are of the whole program and are not touched. AN3's times were taken with
a changed copy that uses each result before it reads the clock. The fix belongs
on `main`.

## AN11 · A Chromebook first, and what it leaves for later

A Chromebook runs an Android app in a window of its own that is dragged to any
size, with a keyboard, a touchpad and often a touch screen. It is close to the
desktop puritty was made for, so the first builds keep puritty's design:

- **Keys come as `KeyEvent`s**, with Ctrl, Alt, Esc and Tab, and go through
  puritty's own encoder. Which combinations ChromeOS keeps for itself, and what it
  sends for its top row, is to be seen on the machine.
- **The pointer** hovers, right-clicks and scrolls, as a mouse does.
- **A resize must not restart the `Activity`**, which Android does unless the app
  says it handles one, and a connection must not hang on an `Activity` at all.
- **It has Android 13**, well over the floor of 8 (API 26). What came later has to
  be asked for only where it is: a foreground service's `specialUse` type is
  Android 14's (AN5). nene's emulator has Android 13 as well as 16, to try both.
- **`android.hardware.touchscreen` must be declared as not required**, or Play
  does not offer the app to a Chromebook without one.

Left for later, and open: the screen's keyboard and its missing keys, a finger's
gestures, and a layout for a phone (AN5). Nothing before step 8 should assume a
keyboard so deeply that they cannot be added: the `View` answers an input method
from the start, since Korean needs one on a Chromebook too.

## AN12 · The timing app

`harness/android` is step 2's app: `build.sh` makes
`.harness-work/android/puritty-timing.apk`, 4.7 MB. `Core.geng` is the core as a Java
library, and `Timing.java` a button and a text. It feeds the first 4 MB of each of
`harness/perf.py`'s 13 inputs to a new terminal 12 times and shows the median, then
holds the screen and scrollback, as `Vt.dump` has them, to the hash native's
`core-bench` gives. It asks for no permission. `build.sh desktop` runs the same on
this machine's Java.

There is no Gradle: `geng make`, `javac`, `d8`, `aapt2`, `zipalign` and `apksigner`.
The key it signs with is made on the machine that builds, and is for `adb` only.

In the emulator, 2026-12-30: Android 13, 4 of nene's cores, with gates running
beside it. All 13 screens were right everywhere. MB a second, at the median:

| input | desktop Java | Android 13, emulator | Android 13, Chromebook |
|---|---|---|---|
| cup | 137 | 45 | 15 |
| gitlog | 125 | 52 | 18 |
| ls | 312 | 70 | 26 |
| cursor motion | 134 | 45 | 16 |
| dense cells | 188 | 64 | 21 |
| light cells | 488 | 134 | 52 |
| scrolling | 99 | 38 | 10 |
| scrolling, full screen | 436 | 108 | 37 |
| scrolling in a region, four inputs | 131 to 134 | 61 to 64 | 20 |
| unicode | 243 | 74 | 21 |

**The Chromebook settles AN4 for bytecode.** Gilbert ran it there the same day, and all
13 screens were right. The slowest, scrolling, is 10.5 MB a second: 84 megabits, or
some 170 KB in a frame of 16 ms. That is the core alone. Decrypting and drawing come
on top, on 4 slow threads, and are measured in steps 3 and 4. Whether ART had
compiled the app ahead of time there is not known. It is about a third of the
emulator's speed, and native was not timed there.

The emulator needs `/dev/kvm`. A login from before its user joined the group `kvm`
runs it with `sg kvm -c`.

## AN13 · ssh on Java

*Built 2026-12-30.* `packages/ssh` and `packages/ssh-crypto` serve `jdk` as well as
`os`, and the whole ssh client runs on a desktop's Java.

### Where each piece comes from

| what | on Java |
|---|---|
| hashes, HMAC, AES-GCM, AES-CTR, ECDSA, RSA signing | Java's own, so Android's own there |
| X25519, Ed25519 | Bouncy Castle 1.87, 17 files copied by `vendor-bc.sh` |
| ChaCha20-Poly1305 as OpenSSH joins them, `bcrypt_pbkdf`, key files | ours: `ChaChaPoly`, `BcryptPbkdf`, `Keys` |
| checking an RSA signature | ours, in `BigInteger`: all of it is public |

It is in `src/Ext/org/puritty/crypto`. Bouncy Castle's `SHA512Digest` would bring 230
more files, so ours of that name uses Java's. The copies are changed only in their
package's name.

**What was read for timing** in Bouncy Castle: X25519's ladder takes
the same steps for every secret and swaps by a mask; the base point's table is
read whole at each look; inversion runs a fixed number of steps; Ed25519's
arithmetic on the secret scalar has no branch.
**Nothing was found that depends on a secret.** That is a reading of its source: what
a Java compiler makes of it is not held by anything, and was not measured. ECDSA's
and RSA's are the platform's, and were not read.

### What differs from native

- **A forgotten key may leave copies.** `forget` clears the bytes that are kept, but
  Java's collector moves what it keeps, and a `BigInteger` cannot be cleared.
- **No agent takes a key from Java.** Whose a socket is has to be asked first, and
  Java alone cannot. It is `Unreachable`. Signing by an agent on a Unix socket works.
- **A pipe's agent is native's only.** `AgentPath`'s `Pipe` is marked
  `@targets(native)`, and `optionsFor` is handed `agentPipe`, what the platform has for
  an `IdentityAgent` that names one.
- An RSA key under 1,024 bits is `UnsupportedKey`; native signs with one.

### How it is held

`packages/ssh/tests/jvm/gate.sh` runs `gate.sh`'s checks on Java, side by side, in 67
seconds: the 2,720 vectors, 20,000 rounds of the fuzzer, 90 cases against `sshd` (one with an
answer of Java's own, above), 29 against the scripted server, SFTP and both
kinds of transfer, and 15,000 damaged replays. The vectors were seen to fail with an
RSA check and Poly1305's last step taken out.

**On Android 13**, in the emulator, by `dalvikvm64`: all vectors pass with Android's own
provider. The ssh client itself has not run there.

| MB sealed a second | native | desktop Java | Android 13, emulator |
|---|---|---|---|
| ChaCha20-Poly1305 | 489 | 430 | 351 |
| AES-128-GCM | 1,560 | 217, warming up | 599 |
| AES-256-GCM | 1,598 | 2,097 | 621 |

### Found in Geng

- **`String.popFirst` in a loop was quadratic on Java**: `trimLeft` of 8 MB of line
  ends did not finish. Mended (geng-lang `m6-jvm.md` §JV31).
- **`Os.File` calls `Path.of`**, which Android has only since 14. The vectors ran on 13
  with `Paths.get` in its place. Mended, with what else puritty met there (AN14).

## AN14 · The window

The whole app runs on Android: `app/build-android.sh` makes `app/puritty.apk`, 2.2 MB,
from the same `app/src` as Linux's and Windows's.

### The pieces

| where | what |
|---|---|
| `app/android` | the platform's modules, as `app/linux` and `app/windows` have them |
| `app/desktop/src/Machine.geng` | what only a computer has (a local terminal, a lock on a file, the program's own path), shared by Linux and Windows; `app/android` has its own |
| `packages/android` | the window in Geng, with the names `packages/x11` has, and in plain Java what needs no Android: the display list's decoder, the box characters, the keys' table, the events' queue |
| `app/android/shell` | what does need Android: an Activity, one View, the drawing on a Bitmap, the clipboard |

The window's Java names no class of Android's, so Geng needs no `android` runtime for it.

### How it behaves

- **Text** is drawn by Android with its own monospace font, at the size nearest the one
  asked whose cells are a whole number of pixels wide. A font asked for by a name whose
  letters are not all as wide is not used. The settings offer `monospace` and each font
  of fixed width among Android's files (`Fonts.java`), by the family's name in it: Android has
  no list of its families, and until 2026-12-31 only `monospace` was offered. Before Android
  10 its files are not told, and `serif-monospace` is offered. A character wider than its cells is made
  to fit them.
- **An inch** is 96 pixels times the display's scale, so 12 points look as on a desktop.
- **Keys** go by the keyboard's own codes and Android's layout. The search key, volume and
  power stay Android's. Back leaves puritty running.
- **A finger**, until step 8: a tap is a click and a drag is the wheel.
- **No local shell**: its row in the host list says "not on this device", and does nothing.
- **When the shell ends, so does the app**, as a window does elsewhere.

### How it is held

`harness/android/window.py`, 50 seconds, on the Android 13 emulator with a simulated USB
keyboard and mouse, against a real `sshd`: 27 keys by their bytes, 5 by kitty's
protocol, the mouse's reports, and the screen after 120 random scrolls and edits, three
times, equal to a whole redraw within 4 parts in 255 a pixel: the emulator's own screen
differs by up to 3 at letters' edges from one time to another. By eye: colors, styles, boxes,
Korean, Japanese, Chinese, emoji; selecting by drag and by word, copy and paste, the wheel in the
history, resizing (the server is told), Back, and `exit`.

15.7 MB of colored lines took 2.6 seconds through ssh in the emulator, and the app then held
86 MB.

### Found on the way

- **A scroll moved too few rows**: the list's `bottom` is the last row filled, and the
  Java took it for the last row moved. The C had it right.
- **Two of Android's gaps ended the program** (geng-lang `m6-jvm.md` §JV32): the
  process's own number, asked for when a file is written, and opening a TCP connection.

### Not there yet

- **A key file has to be brought in** (since done, AN17), and nothing did that then: a password works, and so
  does a key made elsewhere and put in the app's own files by `adb`, for a debugging build.
- The connection does not outlive Android closing the app (step 5).
- Another window of terminals (since done, AN18), notifications (since done, AN16), Korean by a real keyboard (since done, AN19).

### On the Chromebook

Gilbert tried the first build on theirs, 2026-12-30. It installs, connects, and:

- **Ctrl+T reaches puritty**, Ctrl+Shift+E opens the files, and Ctrl+W and Ctrl+Tab seem to
  arrive too. Two fingers scroll at a good speed. The text is a good size, 11 points perhaps a
  little large.
- **The screenshot key did nothing**, though it works in other apps: puritty took Print Screen
  as a terminal's key, so ChromeOS never had it back. The app leaves it now, and the key works
  there.
- **The first window was very narrow**: the app named no size. It asks for 1000 by
  680 now, and is never under 600 by 320. It opens at a good size there.
- **The host list's words ran into each other** in it. Its three fixed rows are cut to
  their room now, as the saved hosts' were, and so are the hint in the field and "Modified only"
  beside the search, on every system.
- **Ctrl+, did nothing**, and said nothing: settings are a program of their own, which an
  app cannot start. They are one now, below.
- **Gaps in lines**: `htop`'s `/usr/bin/pipewire` was `/usr/bin/ pipewire`. Android's
  `Paint.measureText` answers a width rounded up to a whole pixel. At the Chromebook's scale,
  1.375, a letter of 11 points is 12.1 pixels wide; it was said to be 13, so the cells were 13 and the
  letters, drawn a run at a time, were left as they were. Each run fell short of the
  next one's place. `Paint.getRunAdvance` is exact, and the letters are made to fit a cell of 12.
  The emulator's scale of 2 had it too, by less, and no check could see it: each compared a screen
  with a redraw of itself. `window.py` runs at 1.375 now, and holds a row drawn at once to
  the same row with each letter a style of its own.

The second build, 2026-12-31: the settings open beside the terminal. Two things were wrong:

- **The list was drawn over the header** when scrolled, on every system: a row's clip took the
  place of the list's (docs/settings-gui.md, `clipWithin`). `harness/settings.py`'s
  `header-kept` holds it.
- **The close button asked nothing**, and left the session open with no window.

### The close button

Android tells a program that its window was closed once it is gone: `onDestroy`, with
`isFinishing`. There is no asking before. So the shell passes the close on then, and puritty does as
on a desktop: with nothing open it ends, and with a session open it asks, for which
`Machine.showAgain` starts the Activity again. A second close while the question is up is a
yes (TB18). The settings' window ends its process.

**Android may refuse the window its return**: an app with no window may not open one, but for some
seconds in some cases. Android 13 refused it in the emulator, with only the home screen behind.
The session then stays open, and the question is there when puritty is opened next. Before, the
session stayed open too, and nothing said so. `window.py` holds both, the second
with Android's `background_activity_starts_enabled`.

**ChromeOS lets the window return**: Gilbert pressed X with a session open on the Chromebook on
2026-12-31, and the window came back by itself with the question.

Not known yet: how long ChromeOS leaves a process with no window. A foreground service (since done, AN16),
with a notification that says a session is open and can end it, would need neither answer, and is
what an Android that refuses still wants.

### The settings' window

Ctrl+, opens `puritty settings` in a window and a process of its own, as on a desktop:
`Machine.startAgain` starts puritty again, which here is the Activity `Settings`, in the
process `:settings`. Asked for again, the same window comes forward. A setting it writes is the
terminal's at once, since the file is watched, and closing it leaves the session alone.

**Two processes write the same files now**, so the lock beside the settings and the recent
hosts is a real one (`Machine.takeLock`, `giveLock`). It was always taken while Android ran one
puritty. Java's lock is the process's, and closing any handle on the file lets it go, so it
is on a file nothing else opens, `NAME.lock.held`. The lock of a window's saved tabs stays
always taken then, there being one window of terminals (since AN18, a real one).

**Another window of terminals** cannot be started, from the menu or the settings' host list. The
settings say so; the menu's words go to standard error, which nobody sees there.

## AN15 · The device's files in the file view (2026-12-31)

Gilbert, on the Chromebook: the file view's own side was puritty's folder, which holds only
`.config`, `.local` and `.ssh`, so SFTP was of no use there. An app sees no other files until it is
allowed to.

**It asks for all files** (`MANAGE_EXTERNAL_STORAGE`), and this side then opens at `Download` in
`/storage/emulated/0`, which is its `~`. Copies need paths: the file view lists, renames, walks and
writes with `Os`, as it does everywhere.

- **puritty's own question comes first**, when the file view is asked for and the files are not
  allowed yet: Android's page says nothing of why. Yes opens that page, and the file view opens
  when the window has the focus again, at the shared files if they were allowed. Allowing them leaves
  puritty running, session and all; taking it back later ends it, by Android's rule.
- **Not now** opens the file view at puritty's own folder, and it is not asked again until puritty
  is started again. A tab restored with its file view opens there without asking.
- **Before Android 11** the permission is another one. puritty does not ask, and shows its own folder.
- `Machine.sharedFiles` and `askFiles` are the two calls; a desktop's answer is `Own`.

**Google Play** reviews an app that asks for all files, and allows it where files are what the app
is for. An SFTP client's case is to be made in step 7; if it is refused, the picked folder below is what
is left.

**A Chromebook's Linux files are not among them.** The way round is a folder both see: in ChromeOS's Files
app, right-click Downloads and choose Share with Linux, and Linux has it under `/mnt/chromeos`.
Android's `Download` is ChromeOS's Downloads: Gilbert saw the same files there on 2026-12-31.

**Whether they can be had directly** is `harness/android/folder`'s question, a small app of its own:
a folder is picked in the system's picker (`ACTION_OPEN_DOCUMENT_TREE`), and it says whether the
folder can be remembered, listed, and a file made in it, read back and deleted. In the emulator all
of it works on a folder of Android's own. The Chromebook is to say about Linux's. If it does work, such a folder is
no path, so the file view's own side would need a second way to do all it does.

**Tested.** `window.py`, on Android 13: the question, Android's page, the session kept, a file of
300,000 bytes copied each way and compared, and Not now. The permission itself is given by `appops`,
which is what the page's switch sets. Not tried: Android before 11, and from 14 on.


## AN16 · Kept running while a session is open, notifications, and the icon (2026-12-31)

**An app behind others may be ended at any time**, and its connections with it. While an ssh session is
open puritty is a foreground service (`Alive.java`), which Android leaves alone, and which has to have a
notification: "An ssh session is open", with the host, or the count and the hosts.

- **What is open is the program's to say**: `sessionsTold`, each turn, compares the hosts of the tabs whose
  ssh has started and has not ended or dropped with what it last told, and calls `Machine.sessionsOpen`
  when they differ. The last one's end takes the notification away. On a desktop none of it runs
  (`Machine.tellsSessions`).
- **A tap on it** brings the window; **Close…**, once it is unfolded, brings it with "Close the
  window?", as the window's close button does. It ends nothing by itself.
- **The type is `specialUse`**, as AN5 leaned: `dataSync` is ended after 6 hours. Google Play wants a
  reason, which is in the manifest, and reviews it (step 7).
- **Android 13 and later ask the user** whether an app may notify. It is asked once, when the first
  session opens. Refused, the session is kept all the same and nothing is shown.
- **Android refuses a service to an app that is behind** when a session starts, one reconnected say; it is
  asked for again when the window is next in front.
  So a session being connected again (`ssh-client.md` SC55) counts as open, and the service stays.
- **What it does not do**: a device asleep may still stop the network (Doze), and no lock is held against
  that. The server's own patience decides what comes through.

**Programs' notifications** (OSC 9, 777, 99; `claude-code.md` CL8) are shown too, now that there is leave
for any. They have a channel of their own, "From programs", so that either kind can be turned off alone, and a
group of their own, or Android folds the two together and hides Close….

**The icon** is one of puritty's own, on a dark green, which the launcher cuts to its shape:
`two_terminals`, the desktop's ssh icon, for now, since here puritty is ssh alone; `ICON=one_terminal
app/build-android.sh shell` makes it the other. Gilbert has not chosen yet. `app/icon/build.sh`
draws both from the same SVGs as the rest. The status bar, which shows only a shape, has the lambda.

**Tested.** `window.py`, on Android 13: the service and its notification with a session open; puritty sent
behind and `am kill`, which ends what may be ended, leaving it, and ending it with nothing open; a
program's notification, its `<` and `&` as sent; Close… asking, and Esc keeping; the notification gone
at the end; Android's question, allowed. The whole of `window.py` was run on Android 16 too, for
the first time. Not tried: hours behind, a sleeping device, and ChromeOS.

**On Android 16 Ctrl+Space does not come to puritty**, where on 13 it does: the system is believed to keep
it, for the keyboard's language. tmux's and Emacs' users of it have Ctrl+2 and Ctrl+@ (not tried).
`window.py` expects it. What ChromeOS does with it is not known.


## AN17 · A key brought in, and passwords remembered (2026-12-31)

**"Bring in a key…"** is a row of the host list, which is the first window puritty opens, and the
settings' Hosts page. It has the place of "Local shell", which Android has not (`Platform.localShell`), so
no other row moved. It opens Android's page to choose a file, at Downloads, which needs no permission.

- **Kept as `~/.ssh/id_ed25519`**, `id_rsa` or `id_ecdsa` by its type when that name is free: ssh tries
  those for every host, so there is nothing more to set. When it is taken, by its file's own name, with a
  number if need be, and the window's foot says to give that as the connection's Key. No file is written
  over, and the same key again is said to be there (`KeyImport`).
- **What is not a usable key is said**, each with what to do: PuTTY's `.ppk`, a public key, an older PEM
  format, one damaged or a security key's.
- The file is read on a thread of its own, since it may be a cloud's, and 64 KB of it at most.
- The original stays where it was, in Downloads for one: puritty does not remove it.

**Passwords and passphrases** are remembered as on Windows, by the same box and rules
(`saved-secrets.md` PW13), encrypted by a key in Android's Keystore (`Secrets.java`).
Nothing is backed up (`allowBackup` is off), so another device asks again. There is no list of
them to look through yet.

Each secret is a file of its own, since each window is a process (AN18) and Android's
shared preferences are read once by each.

**Tested.** `window.py --only keys`, on Android 13 and 16, by Android's own page: a public key refused; a
key kept by ssh's name and the next by its file's, byte for byte, and not twice; a login with the
passphrase typed and Remember ticked; the stored file as long as a sealed passphrase and without it; the
next login, in a new process, asking nothing; and a stored one changed by two characters not
given. `KeyImport` has four unit tests. Not tried: a file from a cloud, a password (that
sshd takes none), and ChromeOS.


## AN18 · More windows of terminals (2026-12-31)

A window's tabs are all one host's, so another host is another window, which is a process, as on a desktop.
Android has an app's processes named beforehand, so there are **four**: `Puritty` and `Puritty2` to `Puritty4`,
each with a task of its own. The menu's "Hosts…", "Open SFTP…" and "Connect to …", and a connection made
in the settings, open the first whose process is not running (`App.free`); with four open, the window says
that there can be no more. "New local window" is not in the menu, there being no local shell.

- **Each is kept by a service of its own** (`Alive` to `Alive4`), with its own notification and its own
  Close…: one window ended leaves the others kept.
- **A window's lock** (`tabs.md` TB10) is a file's beside it, `ID.lock.held`. geng-lang has no lock on an open
  file for Java, whose own is the process's, and is let go when any handle on that file is closed. Each
  opening has a ticket, so that one refused lets go of nothing. The lock goes with its file when that is
  moved, and before it (`Machine.openLock` to `lockRemoved`; `Restore` has the same steps as before).
- **`[tabs] restore`** opens them all again. It missed the first window, which begins as the host list, on
  every system; that is mended (TB10).

**Tested.** `window.py --only windows`: four windows, each a process, kept, with its notification and its
lock; a fifth refused; one closed and the rest kept; its place given again; and all four, ended at once,
opened again. The menu's own items were not pressed there: they start a window by the same call.
Not tried: four windows' memory on a small device, and ChromeOS.


## AN19 · Korean by a real keyboard (2026-12-31)

**The view is one of text now.** It had no input type, as Termux's has none, and Android's methods then
send it keys alone. ChromeOS's code says the same of itself (Chromium's `arc_ime_service.cc`, read
2026-12-31): a view of Android's `TYPE_NULL` is no text input to it. Text committed or composed would
come through, but its own method is told there is no field, so nothing is composed.

**The price is that a letter comes as text**, in English too, where a terminal needs a key: its
modifiers, its release (kitty's protocol), and puritty's own one-letter answers. So (`Terminal.java`):

- **Text that is the key just pressed** is that key, its release told when it comes, whether the method
  lets the release by or not. The key is seen before the method has it (`onKeyPreIme`).
- **One letter with no key**, as ChromeOS may send, is the key that types it, by Android's virtual
  keyboard. Anything longer, or not ASCII, is text.
- **What is composed stays when it is finished**: `finishComposingText` threw it away before, so the last
  syllable of a word would have been lost.
- **A key let by while a syllable is composed finishes it first.** The method says so as well, but by
  another way, and the key can come before: `안녕하세` Enter `요` was what the emulators gave. The same text
  said within 0.3 s after is not taken twice (until the next key, not by a clock: AN33).
- **Where the cursor is** is told to a method that asks, for its list of Chinese characters.

**Tested.** The emulators have no Korean method, so `harness/android/ime` is one, two-set, which gives an
app what Chromium's code says ChromeOS does. `window.py --only korean`, on Android 13 and 16: every key
of the main test, plain and by kitty's protocol, the same through it in English; words, double letters,
Backspace within a syllable and after it, an arrow in the middle, and syllables that move on; the bytes
the shell got compared. By eye, a syllable composed at the prompt and in the find box.
**ChromeOS's own Korean method has not been tried**, nor Gboard's, nor any for Japanese or Chinese, nor the
list of Chinese characters.

## AN20 · Fingers, and a phone's screen (2026-12-31)

Step 8. No phone is at hand: this is Android 16 and 13 in the emulator, at 1080 by 2400
and 420 dots an inch, about a phone of 6 inches, with AOSP's own keyboard.

**What it was like before**, at that size:

- The terminal is 47 columns, 28 rows with the keyboard up. It lays itself out again as the
  keyboard comes and goes, and `ls -l` wraps.
- Nothing brought the keyboard: a tap was a click alone, so on a phone nothing could be typed.
- No Esc, Tab, Ctrl, Alt or arrows, so no way to interrupt a program, or to answer a question with Esc.
- The menu needs Ctrl and the right button, a selection a held button and a clipboard key, the font's size Ctrl
  and the wheel. A finger has none of them.
- The host list keeps its column of pages, half the screen, and cuts "Quick connect" to "Quick…".
- The ssh questions are answered by keys alone.

### The keyboard

A tap shows it, where there is no real keyboard or Android's switch for both is on, **and where there
is something to type**: the terminal, a field, a password. A question of buttons, a host's key to trust, the menu,
the settings' rows and the file view's list are for a finger and want the room, so it goes for
them and is back after them, if it was up. The program says which at each frame (`Window.typing`), and a
real keyboard's window is told nothing. The row's ⌨ shows or hides it all the same, since a list is
searched by typing though it has no field.

**Letters go
to the program as they are typed.** A screen's keyboard composes English words too, and sends them
at a space, though the view asks for no suggestions; held until then, `vim`'s commands would not work. So what is composed
in ASCII is sent at once, and when the method changes the word, what differs is taken back with
Backspace and sent again. Anything else, Korean's syllables, is composed at the cursor as in AN19.
What the method does to a word after a space is not known to the program.

### The row of keys

`KeyRow`, above the keyboard: Esc, Tab, Ctrl, Alt, the arrows, ☰ for puritty's menu and ⌨ for the keyboard, and
to the left by a drag `/ - | ~`, Home, End, Page up and Page down. It is there with the screen's
keyboard, and always on a device with no real one, so a Chromebook as a laptop never has it. A key held repeats.
**Ctrl and Alt** touched once are for the next key, twice until touched again, underlined.
A letter typed with one is no part of a word, and the method is told to begin anew: otherwise its
Backspace would take back what was before it.

### The gestures

Each is what the pointer or the wheel already does, so the program, the file view, tmux's panes
and the settings needed nothing new:

| a finger | is |
|---|---|
| a tap | a click, to the program if it asked for the mouse |
| a drag up or down, and a flick | the wheel, 24 dp a step |
| two quick taps | two clicks, the second one the program's double click |
| held, then dragged | a double click with Shift: a word, and more by words; Android's bar then offers Copy, Paste and the menu |
| drawn across, and let go 48 dp or more away | the next tab to the left, the one before to the right, round past the ends |
| two fingers apart or together | Ctrl and the wheel: a point of the font's size for each tenth |

**The swipe** is the one that is an event of its own (`Swiped`), and not the keys it stands for: those can be
changed, and with one tab they are the program's. It does what they do, so under tmux -CC it is tmux's
next window. Which way a finger goes is settled as it sets out, so scrolling never changes the tab.
A question or a menu that is up keeps its tab.

**Held where nothing is typed**, in the file view, the settings or tmux's map, a finger is the button held and
no more, so what it is on is dragged; there is no text there to select.

**The second of two quick taps was lost** until the map asked for one: Android's detector keeps it for a double tap of
its own, unless it is told that nobody listens for one. The check for it was run against the
fault, and gives one click there.

Copy takes what was selected; Paste is the clipboard, bracketed and asked about as by a key.

### A narrow window

Under about 520 of the interface's pixels, which a phone upright is and a window on a desktop can be:

- **The host list and the settings** have the whole width, and their pages behind a button at the
  top, `Hosts ▾`. Its list covers the rest until one is chosen, or Esc. "Modified only" is by
  Ctrl+M alone.
- **The file view** shows one side at a time, its two heads as tabs. Its buttons are in two rows,
  without their keys' names. A drag to the other side has nowhere to go; Copy and Move do it.
- **A question's buttons** go to a second row when they do not fit.

**The ssh questions are answered by a tap** on the words of the hint, "O: trust once", on every
system and at any width: a click on them is the key they name. They wrap where they were cut.

Ctrl from the row counts for a tap too: another file chosen, or a link opened. A finger held in
the host list no longer opens what it is on.

- **tmux's map** has two windows beside each other, no title, and says what fingers do. A pane is as
  high for its width as in a wide window.
- **The folder picker** has the list at the whole width, and its places behind the ▾ at the path bar's
  end; Esc closes them, and the picker after. It opens for files dropped on the terminal alone, which Android's puritty took no
  sooner than AN24.

### The tab bar

Two rows high where fingers press the window: with no real keyboard, or with Android's switch for the
screen's keyboard beside one. The first tab is told as it begins, the rest as it changes
(`Window.fingers`, `Fingers`). It is one row in a window of under 14, so on its side with the keyboard
up nothing is lost. tmux's own bar under -CC is a row of the terminal, and stays one.

### On its side

2400 by 1080: 97 columns, and with the keyboard up six rows of them. The host list had none: its header
and footer took them all. A host's key was to be trusted with "…" for its fingerprint, and the file
view's parts lay over each other.

- **Android's bar at the top goes** while the screen is under 480 dp high, and a drag from the edge shows
  it for a moment. The row of keys is 36 dp and not 44. Eight rows, then, and seven under a tab bar.
- **The host list and the settings**, in under 14 rows, have a header of two rows and a footer of one, and
  their pages behind the button as in a narrow window, in as many columns as they need. A host's row
  is then whole.
- **The questions and the file view** have the whole height, since the keyboard goes for them.

- **tmux's map** has smaller cards under 400 of the interface's pixels high, so that a second session is seen.

Beside the list the pages are closer together where they would not all fit.

### How it is held

`harness/android/window.py --only touch`, 41 of 41 on both: the bytes of taps on the keyboard
and the row, among them a letter taken back, Ctrl once and held, and Alt; the mouse's reports of a tap and
a drag; scrolling and a flick back; two fingers of a `uinput` touchscreen; a word held, copied and pasted; the pages' list, a question
answered by a tap, and the file view's sides; the keyboard gone for
the menu, the file view and the settings, and back; a finger across, which the program is not told of, through two tabs and round;
the tab bar's height, and a tap at its top and its foot; under tmux -CC a finger across, two taps on the
map's window, and a window held and dragged before another; and the rows of a phone on its side. The narrow and the short forms have unit tests too.

**Found on the way**: before Android 15 a window makes room for the keyboard itself and tells no
View of its insets, so the row never came on 13. It is looked for after each layout now.
A keyboard may also be "visible" with no height, beside a real one, and the row then took a line of the
screen for nothing: it is judged by its height. And AOSP's, after the screen's size was changed under it, once
said it took the whole window, which left puritty no room to start in; such a one is not made room for.

**`uinput` misled the checks** in three ways. Its touchscreen is the emulator's real screen, 2560 by 1600, with the phone's
drawn in the middle, so a touch near an edge fell beside it. Android 16 counts its delays from the
touchscreen's making and sends the first touch at once, a tap then being a hold of three seconds. And closing its pipe loses what
is not sent yet. The touches are now placed on the real screen, and timed from the host.

### Not there yet

- Other keyboards, Gboard and Samsung's, which differ most, and a real device.
- tmux's own bar under -CC is one row high.
- Files dropped on the terminal, and with them the folder picker: there since AN24.

## AN21 · A selection's handles, and a link held (2026-12-31)

**A handle at each end of a selection**, where fingers press the window. At each frame the
program tells where the ends are (`Window.grips`: `Selecting.ends`, or `TmuxMode.selectionEnds` for a pane's
under tmux -CC), and the View draws them, over the picture, and knows when a finger is on one. They go for
what the keyboard goes for, a question or the file view, and an end scrolled out of sight has none. At the window's edge a handle
hangs on the inside.

A handle dragged is one new event, `Gripped`, by which the selection is turned so that the other end stays
and goes by cells from there. After it come the pointer's own motions and release, with Shift, so a program that takes
the mouse is told of none of it. The end goes by the middle of its cell, as far from the finger as it was, so the text
is in sight above it.

**A tap lets go of the selection**, over a program that takes the mouse too, which has the next tap.

**A finger held on a link** selects the word as before, and the bar offers "Open example.com" and "Copy link"
too. The link is the one the selection begins on, an OSC 8 one or an address in the text (CL9, CL13). The name is what
says whose it is (CL14), and a long one is cut at its front. Opening it is the click that opens a link, Ctrl and Shift with it, so
`[links]` has its say.

**How it is held**: `window.py --only touch`, 50 of 50 on both. In a terminal and under tmux -CC: a word held, each end dragged a word
further, and what is copied; a tap; and a link held and opened, which Android's log tells of. A unit test turns a selection
by either end and past the other.

**Not there**: the view does not scroll when a handle is dragged past its edge, as a mouse's drag does not.


## AN22 · A font brought in (2026-12-31)

Android has two fonts of fixed width, and gives an app no way to install one. So the font's list ends with
**"Bring in a font…"**, which opens the page "Bring in a key…" does (AN17), for one file or several.

- **Kept in `~/.local/share/fonts`** in puritty's own folder, by the file's name, so that a newer file of
  that name takes its place. Its family is listed from then on, and is the font at once.
- **Refused, and said why**: a `.zip`, as fonts are often downloaded; a font whose letters are not all as
  wide; what is no font, whatever its name; and one over 64 MB.
- **A family's files are one font** (Android 10 and later), so its own bold and italic are drawn; without them
  Android makes the regular bolder. Of a variable font, weights 400 and 700 are taken. What the font lacks comes from
  Android's.
- Each window is a process (AN18), and sees a font another brought in by the folder's time.

**How it is held**: `window.py --only fonts`, 9 checks, by Android's own page: a `.zip`, a text named
`.ttf` and Roboto refused; Fira Code kept byte for byte and chosen; JetBrains Mono's regular and bold chosen together; and the same
line in four fonts, one without its bold, each drawn differently. Not tried: a variable font, and a font from a cloud.

**Not there**: a way to remove one, but for "Clear storage", which removes everything.


## AN23 · Pasting from another app, and a closed window's question (2026-12-31)

Three things Gilbert found on the Chromebook.

**What Chrome copied could not be pasted by the mouse.** The paste button pasted PRIMARY, which Android has not, so it
was puritty's own. It is as on Windows now (`windows.md` WS27): a selection is copied to the clipboard as the button is let go, and the paste
button and Shift+Insert paste the clipboard. The button stays the middle one unless `paste_button` says otherwise, as on every
system (Gilbert, 2026-12-31). Ctrl+V stays the program's, as in every terminal; Ctrl+Shift+V pastes.

What a *finger* selects is not copied by itself (`Window.pressedByFinger`): a finger held to paste selects the word
under it first, which would take the place of what was to be pasted.

**A window closed with a session open did not always ask.** The window is gone before puritty hears of it (AN14), and the one
it opens to ask in may be refused, silently. Then the session stayed, its question in no window, and the launcher's icon had
its dot. (It comes back since AN25, but for a window closed out of sight.) A second and a half after, with no window, a notification asks: "End the session?", with
**End** and **Back to it**. End is the second close, which is a yes (`tabs.md` TB18). It goes when the window is back or the program ends. Where
notifications are not allowed, nothing can ask, and the question waits in the window as before.

**How it is held**: `window.py --only pastes`, 11 checks: a name copied in Android's Contacts and pasted by the middle button,
Ctrl+Shift+V and Shift+Insert, and not by the right one; a word the mouse selected, pasted; one a finger selected, which
leaves the clipboard alone; and the window closed and refused its return, asked about by a notification, and ended by it. ChromeOS itself
is not in any check.


## AN24 · Files dropped on the window (2026-12-31)

Gilbert, on the Chromebook: files dragged from ChromeOS's Files app onto puritty did nothing. They had not been built for
Android. They go where they do elsewhere now (`sftp.md` FT22 to FT33): the pane under them, the shell's folder, or the folder picker.

- **Any drag is accepted**, and what it holds looked at when it is let go: Google's pages disagree on the kind ChromeOS gives a
  file (`application/x-arc-uri-list`, or each file's own). One with no file in it goes back to where it came from.
- **Android gives leave to read a file, and no path**, which sending needs (`Dropped.java`). One on the device's shared storage is sent from
  where it is, if puritty is allowed all files (AN15), and a folder too. Any other is copied first, into puritty's cache; the copies go at the next drop after
  their window ended, or after a day.
- **All or none**, as elsewhere: one that cannot be read, or whose app fails in the middle, is named, and nothing is sent.
- **Only to the tab they were let go on.** A cloud's file may take a while to come. If another tab is shown by then, nothing is sent,
  and a note says so (`Dropping.gathered`, on every system).
- **A `file://` is refused**: another app could name puritty's own key by it.

**How it is held**: `window.py --only dragged`, 10 checks on Android 13 and 16, with an app of its own beside puritty's
window (`harness/android/drag`): the picker opened; two files and a slow one sent and compared; the tab left; three refused, puritty's own key among
them; a folder of `Download` sent whole with no copy made. On the Chromebook, files and a whole folder from ChromeOS's Files app were
sent (Gilbert, 2027-01-01). Not tried: its Linux files, which may come in a way of their own; a drop on the file view, and on a pane of `tmux -CC`.


## AN25 · A closed window comes back to ask (2027-01-01)

Gilbert, on the Chromebook: the close button's question came as ChromeOS's notification (AN23), not in the window. What had been
seen to work once (AN14) was within ten seconds of puritty's having opened a window, when Android lets an app open another; later it
is refused.

- **The moment to ask is as the window is being closed**, `onPause` with `isFinishing` (or `onStop`, for a window not in front), when it still counts as
  seen. `onDestroy`, half a second later, is too late. With a session open, an Activity with nothing to show (`Again`) is opened then. While it is there
  puritty has a window, so the real one may come back with its question, and `Again` goes.
- **Each window has its own**, `Again` to `Again4`, in its process: in the first window's, it would start that one's process, which would be taken
  for a window in use.
- **The notification of AN23 stays** for a window closed while out of sight, as from the list of recent apps, which Android refuses still.
- **A program that ends stops its service first** (`Alive.over`), and ends its `Again`. Left to end with the process, either is a crash to Android, which
  started the process again a second later, with nothing in it: seen in the first form of this change. Whether it happened before is not known.

**How it is held**: on Android 13 and 16, more than ten seconds after puritty last opened a window: `window.py --only pastes`, closed twice and back both times, with no
notification and no `Again` left, then closed out of sight and asked by the notification; `--only windows`, the same of the second window;
`--only window`, closed again while it asks, and no process two seconds after. The build before fails the first. ChromeOS itself is not in any check.

**On the Chromebook it did not do** (Gilbert, 2027-01-01): the window closed, and the notification asked. Its End ended the session, and the icon's dot
went. In the Android 13 emulator a floating window comes back too, closed by its own X, or with another app in front. What ChromeOS does
otherwise AN26 told: AN27.


## AN26 · A trace, for a device that is not at hand (2027-01-01)

Two things on the Chromebook do not happen in the emulators: the close of AN25, and letters changed as they are typed over ssh ("notification;" came as
"notificatio;", once). ChromeOS has an autocorrect of its own for a real keyboard. By Chromium's source (read 2027-01-01) its bridge to Android has no flag for
"no suggestions", so ours is likely not heard, and a field of text is corrected unless the user's setting is off. Whether that is what took the letter is not
known.

`TRACE=1 app/build-android.sh` makes a puritty whose version ends in `-trace`, and which writes `puritty-trace.txt` in its home, where the file view
shows it: each window made, paused, closed and asked back; each call of the input method's, and each key. **Never what was typed**: a text is its
length and how many letters, spaces and signs it has, and a key that types something is "text". Any other build writes nothing.

`TRACE=keys` is one that does write the letters, which Gilbert offered for his own (2027-01-01). It does so only while a session is open, so a
password or passphrase that opens one is not in it; one typed into a program, as `sudo`'s, is. Its version ends in `-trace-keys`.


## AN27 · What the Chromebook's trace said: corrections refused, and leave to come back (2027-01-01)

An Android 13 Chromebook ("dedede").

**ChromeOS corrects words typed by a real keyboard**, and puritty made them worse. At the key after a word came `deleteSurroundingText(8, 0)`,
`commitText` of another word, and `commitText` of what the key types.

- **Our deletions came after what was to follow them**: `BaseInputConnection.sendKeyEvent` has a key wait its turn, and the commits do not. So the
  eight took the end of the new word, not the old one: "notificatio;". They are made at once now, which a screen's keyboard needs too.
- **A correction is refused** (no longer: AN30). When a deletion comes while a key is being offered to the method, and the key is not Backspace or Delete, it
  and the commit after it are let go by (`Terminal.refusing`, and AN28); what the key types follows. ChromeOS cannot be asked not to (AN26), and does not
  know of Enter: one correction in the trace was of six letters before it and two after, as a word. Korean is composed and not deleted, so it is as it was.
  A method's own window, used with no key, still replaces.

**ChromeOS refused both windows puritty asked for**, `Again` as the window was paused, and the window itself. Why is not known: its Android is not public, and
in the emulator the first is let. What Android lets an app do from anywhere is open a window with the user's leave to display over other apps
(`SYSTEM_ALERT_WINDOW`). puritty names it now and draws nothing over others. It is not asked for by itself: the notification that asks in the window's place has
**Ask in the window…**, which opens Android's page for it, until it is given.

**How it is held**: `window.py --only korean`, whose method corrects "teh" as the trace has it: refused, before a space and a sign; and a replacement with no
key, in its order. The build before fails both. `--only pastes`: the notification's button opens the page; with the leave a window closed out of sight, which Android refuses
otherwise, comes back; without it, not. On Android 13 and 16. That the leave is enough on ChromeOS is not known yet.


## AN28 · A correction among releases, and the window's place (2027-01-01)

With AN27 on the Chromebook the window comes back to ask, once it has the leave to display over other apps (Gilbert, 2027-01-01). Two things were left.

**"pop up over" came as "pop upup over over".** A trace with the letters (`TRACE=keys`) had it: Space; ChromeOS's deletion; *Backspace's release*, from the key before;
ChromeOS's "up over". The release ended the refusal, so the commit was taken and the deletion not. Now only the next key pressed ends it. The
release can come before the deletion as well, so one within 0.3 s of a key's press is a correction too, whether the key is still down or not. Only what follows ASCII is one: a method for Thai or Vietnamese may replace its own
letter with a key (Gilbert types Thai on the Chromebook too). And only a real keyboard's key begins one: a screen's gives some letters as
keys as well, and its Backspace as a deletion, which was taken for a correction until `--only touch` said so.

**The window came back smaller than it was**, and was maximized again once the question was answered. It is opened at the place it was closed at now
(`App.there`). Android heeds the place only with the window's mode, full screen or floating, which the options have a name for and no public method.

**How it is held**: `--only korean`, a correction that comes late, with releases before it and within it; the build before fails it. `--only pastes`, a floating window
moved, closed, and back at its place. On Android 13 and 16. What ChromeOS makes of a maximized window's place is not known yet; a trace has it now,
with each size the window is given.


## AN29 · The network gone, and the device's sleep (2027-01-01)

Gilbert shut the Chromebook's lid and came back. puritty showed the session as if it were there, and a new one could not be had: `connect
192.168.1.100:22: Network is unreachable`, by address, to two hosts, while Terminal reached both. Some while later, after the lid was shut once more, it worked.
So Android had no network and ChromeOS had; others report the same of Android's apps on ChromeOS. puritty cannot mend that, but it can notice, say so, and go on by itself.

**What is told.** `Links` listens to Android's default network, and `Window` has two events more:

- `Network`: one has come, or none has been there for 3 seconds, and whether this is a Chromebook, by the system features ChromeOS's Android has
  (`org.chromium.arc`). The host list takes the events that come before a session, so a session asks as it begins (`Machine.network`).
- `Woke`: the screen came on after more than 5 seconds off, or the time of day went ahead of the time awake, which is looked at every 5 seconds while a
  session is open and when the window comes to the front: ChromeOS may stop Android whole, and then no event says so. With no network it is not told, as its coming back is.

What puritty does then is `docs/ssh-client.md` SC56. A trace (AN26) has each of these, and what Android says of each network, its addresses among it.

**How it is held**: `window.py --only drops`, on Android 13 and 16, with a relay that goes silent: noticed and logged in again 9 s after the screen came on, 12 s after
the clock was set ahead as a sleep leaves it, and a session that answers left alone; the network turned on again, at once, for a session and for a first connection made
without one. The box and the note with ChromeOS's words were looked at in a build that took the emulator for a Chromebook. Not tried: a real lid, whether ChromeOS's Android has the feature by
that name on this Chromebook, and whether Android there says its network is gone: a trace will have all three.

**On the Chromebook** (Gilbert, the same day): with the lid opened again, a message was there for a moment and the session was connected again by itself. Which
message is not known, and a network gone for long has not been met there since.


## AN30 · Corrections left to ChromeOS's setting, and a syllable taken back (2027-01-01)

**Corrections are not refused any more.** AN27 and AN28 told one by guesses: a deletion within 0.3 s of a key, by a real keyboard's device, after ASCII, not after
Backspace. Two traces had each asked for one more, and a method not met yet could be taken for a correction and lose text. Gilbert: no hacks that are likely to
fail where nobody has tested. What ChromeOS asks for is done, and in its order, which was the bug of ours in it; the user guide says to turn the
correction off.

**A syllable taken back came again.** He typed 안 and a wrong 눃, pressed Backspace twice, then a vowel, and had "뇨하". The trace: ChromeOS's method lets Backspace by to the app
while it composes; puritty ended the syllable and deleted it, and the method, told nothing, went on from 눃. A field of text tells its
method that nothing is composed any more (`InputMethodManager.updateSelection`), and by Chromium's `arc_ime_service.cc` ChromeOS has a call for just that
(`OnCancelComposition`). A restart of the input would not do: of the same kind it is ignored there. puritty tells it now, and how long what is composed is before
that (`Terminal.told`). Backspace takes the whole unfinished syllable, not its last letter, since the method does not act on the key.

**How it is held**: `window.py --only korean`, whose method has a mode that leaves Backspace to the app and keeps its syllable until told: the build before gives
"뇨하" there as the Chromebook did. That ChromeOS's Android passes on what it is told is not known, as that part is not public; a trace has what was told.


## AN31 · What is composed is there when a method asks (2027-01-01)

With AN30, and the auto-correction off, 나, Backspace and ㄴ gave "난" on the Chromebook: the method still had 나.

**ChromeOS's method seems never to get the Backspace.** In the trace from before AN30, a key's time from being offered to what came of it has a median of 4 to 5 ms for
letters, Space, Enter and Escape, which go to ChromeOS and back. Backspace's is 1 ms, over 247 of them, and ChromeOS's "finish", which comes before other keys it
lets by, never came before it. So the part in Android, which is not public, most likely keeps it. Why is inferred, not known: puritty said, when asked, that
there was no text before the cursor, with a syllable composed there too, and a Backspace with nothing to delete need not be asked about.

puritty answers now as a field of text does, by each way there is to ask (`getTextBeforeCursor`, `getSurroundingText`, `getExtractedText`): what is composed, and
nothing else, since the rest is the program's. If that is the reason, Backspace takes one letter of the syllable and not all of it. If not, it is as with AN30.
A trace has each question, and how long the answer was.

**How it is held**: `window.py --only korean`, whose method has a mode that leaves Backspace to the app while nothing is before the cursor. The build before gives
"나⌫나나" for 나, Backspace, 나 there. On Android 13 and 16. That it mends the Chromebook's is not known until it is tried there.


## AN32 · The cursor moves with what is committed (2027-01-01)

With AN31's build 나, Backspace, ㄴ was right on the Chromebook, and 안, 뇨, Backspace, ㄴ gave "뇬". The trace had both: of 43 Backspaces while a syllable
was composed ChromeOS's method got 20, as letters back, and 23 were let by to puritty at once. One rule has all 43: it gets a Backspace only when Android has passed on
what is composed (AN30) since something was last committed. puritty said "one letter, from 0 to 1" for each syllable, and Android does not pass on the same thing twice
(`InputMethodManager.updateSelection`), so after 안 the 뇨 was never told.

**AN31's reason was wrong.** AN30's build, which answered that there was no text, had the three of its Backspaces right that the rule says. The answers stay, since
they are what a field of text gives, but they are not what mended it.

puritty keeps the place of a cursor now (`Terminal.at`), which moves with what is committed and deleted, and tells it after each, as a field of text does.
The search box of Android's settings, measured on Android 13 with 안 and ㄴ typed: cursor 1 with nothing composed, then cursor 2 with 1 to 2 composed, which is what puritty says.
So nothing of this is ChromeOS's alone. Backspace takes the last letter of the syllable, and after the first letter the syllable before it.

**How it is held**: `window.py --only korean`, whose method follows the trace's rule: a letter taken back after another syllable. AN31's build gives "안뇨⌫ㅕ" there. The method
took "nothing is composed" after a commit as a reason to forget what came next, which no field of text would let it; it heeds only what follows a Backspace now.
On Android 13 and 16. On the Chromebook Korean, Thai and Chinese were typed and right (Gilbert, the same day): its trace has
17 Backspaces within a syllable, and the method got each.


## AN33 · No clock for a syllable said twice, and puritty's folder among the places (2027-01-01)

**The 0.3 s of AN19 is gone, and the rule stays.** A key let by finishes the syllable, and a method that commits the same text for that key is not taken twice. Gilbert asked
whether puritty does anything unreliable here, and this was the one time it went by. ChromeOS's method never needs it: in the traces no commit came within 0.3 s of such a key.
Others may: with the rule taken out, the test's method gave "값" twice around an arrow, on Android 13 and 16. So it is kept, and ends at the
next key pressed, since the text belongs to the key before. A method that says so slowly is heeded now too.

**puritty's own folder is a place** in the file view's list of them, after `Download`, where the shared files are the home (AN15). No other app sees it, and it has
the settings, the keys and a trace; before, its path had to be typed. `Picker.Places.own`.

**How it is held**: `window.py --only korean`; `--only window`, which chooses the place and copies a file of it to the host; and a unit test of the list.


## AN34 · Above the folders Android lists (2027-01-01)

Gilbert, in the file view: "list /storage/emulated: No such file or directory", in red. The device's shared files are `/storage/emulated/0`, and `..` there, the
first part of the path and the places' `/` all led to folders that Android lists for no app: `/`, `/storage`, `/storage/emulated`, `/data` and `/data/user/0`
are refused on Android 13 and 16.

Such a folder shows the way to the ones puritty can list (`Picker.towards`, `Hosted.tops`): `/` has `data` and `storage`, and `/storage/emulated` has `0`, as `/` on
Windows has the drives. Only when Android refuses, and only above the shared files and puritty's own folder; anything else refused is said as before. A memory card or a USB disk
is not among them. A desktop's folders are as they were.

**How it is held**: a unit test of the way, and `window.py --only window`, which goes from `/` by each name to `Download` and copies a file from there.


## AN35 · The menu and a held Ctrl; a trace sent (2027-01-01)

**The menu closed by the key that opens it.** Gilbert: Ctrl and the right button brought the menu up at a shell, and over Claude Code only a blink of the pointer. Any key closed the menu,
a modifier by itself too, and a held Ctrl is repeated, on the Chromebook (13 times in its trace) and in the emulators, from half a second on. A modifier alone
leaves it up now (`Menu.key`), everywhere puritty draws the menu itself. In the emulators a shell and Claude Code's modes (kitty's keys, focus, every motion of the pointer) did
the same: up with Ctrl held for 0.3 s, gone with 2 s. That was a fault, and not the one he saw: AN36.

**Send trace…**, on the notification of an open session, in a build made with `TRACE` alone. Gilbert chose it over adb, which may take a Powerwash to turn off again, and
which reaches all of Android. It copies the trace, takes a picture of the window, and gives both to the program as files dropped (AN24), so they go to
the host of the tab shown, by the connection it has: to the shell's folder when that is known, else to the one chosen. Each is named by its time. Nothing is sent by
itself. A trace has the pointer's buttons now as well, with the modifiers held.

**How it is held**: a unit test of `Menu.key`; `window.py --only menu`, whose Ctrl and button are two devices at once; `--only trace`, with a build
made by `TRACE=keys DEBUG=1`: both files at the host, twice, the trace whole and the picture the window's; with another build, that it is not offered. On Android 13 and 16.


## AN36 · The menu over tmux's panes (2027-01-01)

With AN35 the menu still did not come, and the first trace sent said why: every press of Ctrl and the right button reached puritty, and the picture showed Claude Code in a pane
of `tmux -CC`. There the frame is drawn from tmux's canvas, and the menu was painted over the shell's screen alone. It was open, unseen, and took the next key or press.
It is painted over the canvas now. The code is `app/src/Main.geng`'s, so it was so wherever puritty draws the menu itself, X11 too; not on Windows, whose menu is its own.

**How it is held**: `window.py --only menu` has a third place, Claude Code's modes in a pane of `tmux -CC`, and sees that Esc leaves nothing of the menu. Without the change it
fails there, and there alone.

The menu has since been made one for every place, in the interface's font and over everything (`settings-gui.md` SG41), and has a button on tmux's bar (`tmux.md`
TM185): what is painted over the canvas here is gone.
