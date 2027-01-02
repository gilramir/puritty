#!/usr/bin/env python3
"""The unit suites' gate (docs/vt-core.md VC61, VC62): every unit
suite puritty has, built and run where puritty runs, each held to its count.

- on node: vt, tmux and the application's suites (each `run.sh`);
- natively on Linux: the same three (`native/run.sh`), ssh-crypto's
  vectors, and ssh-tests' known-hosts, config and connection cases;
- on Windows: the same, cross-compiled and run on beelink1 over ssh.

A run passes when the program ends with status 0 and its runner says
"OK — N passed" with N the count below. A count moves only with the commit
that moves it, as geng-lang's suites.py holds its suites (D356).

Before the suites, every Geng source is held to `geng fmt`
(`scripts/fmt.sh --check`), and the whole program to its checks list
(`scripts/checks.sh`, docs/vt-core.md §VC66): an unformatted file, a new
fallback that can run and is not meant, an open check, a stale `meant` or
an unused reason fails the gate. `--no-checks` leaves the checks out on
purpose, saying so. The checks compile against the xcb-imdkit that
`app/build.sh` builds, so in a fresh checkout run `app/build.sh` first.

Windows is part of the gate: when beelink1 cannot be reached the gate
fails, and `--no-windows` leaves Windows out on purpose, saying so.

usage (from puritty's devbox):
    harness/units.py                  every suite, every platform
    harness/units.py --no-windows     node and Linux only
    harness/units.py -s app -s vt     some suites
    harness/units.py -v               each run's report
"""

import argparse
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".harness-work" / "units"
WINDOWS_HOST = "beelink1"
WINDOWS_DIR = "geng-probe/units"
MEMORY = "8G"


@dataclass
class Run:
    """One build and run of a suite: `build` makes the program (or, for
    `run.sh`-style scripts, builds and runs it); `run` runs what was built,
    with its arguments, in `cwd`."""

    platform: str
    build: list[str]
    run: list[str] | None = None
    cwd: str = "."
    # Windows: the program and the files it reads, copied to beelink1
    exe: str | None = None
    files: list[str] = field(default_factory=list)


@dataclass
class Suite:
    name: str
    expected: int
    runs: list[Run]


def runs_of(folder: str, node: bool = True) -> list[Run]:
    """A suite with a node `run.sh` and a `native/run.sh` that also builds
    `native/tests.exe` with `--windows`."""
    out = []
    if node:
        out.append(Run("node", [f"{folder}/run.sh"]))
    out += [
        Run("linux", [f"{folder}/native/run.sh"]),
        Run("windows", [f"{folder}/native/run.sh", "--windows"], exe=f"{folder}/native/tests.exe"),
    ]
    return out


SUITES = [
    # 100 since DG6: what the diagnostic log hears, six; 102 since VC71:
    # the DEC status reports and # colors; 103 since IM3: the cell size
    # after a zoom; 104 since IM16: the Kitty protocol off at a limit of 0;
    # 118 since SX2: Sixel's decoding, placing, cursor and reports, fourteen;
    # 121 since TB19: a reconnect resets the modes, keeps the screen;
    # 132 since IT2: iTerm2's images, eleven; 141 since IM23: text and
    # erases over an image drawn into the cells, nine; 153 since IT4: JPEG,
    # seven, and GIF, five; 161 since IT6: Exif orientation, four,
    # progressive, four, the progressive "says so" made a lossless one;
    # 163 since IM30: Kitty's images in tmux's panes, two; 174 since IM35:
    # Kitty's Unicode placeholders, eleven; 185 since CL7: the Program
    # Status Protocol (OSC 7501), eleven; 192 since CL8: desktop
    # notifications by OSC 9, 777 and 99, seven; 199 since CL9: OSC 8
    # hyperlinks, seven; 208 since KG9: Kitty's pictures from files, nine;
    # 211 since FT29: OSC 7 kept, the last one said, cleared by RIS, three;
    # 215 since the code review's VP1, VI1, VI2 and VI3: a hostile count,
    # Sixel size, TIFF strips and JPEG scans, one each; 216 since MAN1:
    # rows read as text from the pages, as selectionText reads them; 218
    # since VP3 and VP7: ED 3's count of rows, and what RIS keeps; 220
    # since VS2 and VS3: OSC 99's parts held, a selection from a wide tail;
    # 224 since VI5 to VI8: images over images, refusals, eviction, pruning;
    # 226 since VI10 and VI20: Sixel's painting held, broken files taken;
    # 230 since VP5 and VP6: the tables compacted, four; 231 since VI4's
    # replies; 232 since VP9: APC, PM and SOS text read as UTF-8; 234 since
    # VI4's decoders in bytes: a GIF's indices a byte each; 235 since SX4:
    # a Sixel band's top where the band before ended; 236 since VP10:
    # XTRESTORE with nothing saved, every private mode; 237 since VP13:
    # DECRQSS's SGR with the underline's colour; 238 since VP15: modes 80
    # and 8452 kept and not said to be ignored; 239 since VP17: prompt
    # jumps across pages; 240 since VS6: a DCS body logged by its size;
    # 241 since VS7: base64's unused bits; 242 since VI12: a flat grey JPEG;
    # 243 since VI14: iTerm2's limit on what is kept; 244 since VI15: why
    # an iTerm2 image is not shown; 245 since VI16: an incomplete code;
    # 247 since VI17: PNG's chunks held, an index past the palette; 248
    # since VI19: a JPEG's second frame; 249 since the stored blocks of
    # Inflate.stored (a8e7276); 250 since the notifications kept past
    # core's takeLast (Dnene77 in geng-lang); 252 since the security
    # review's P4: placements and images counted; 253 since sftp.md FT66
    # and geng-lang m4-model-check.md §MK9: Vt.copy written apart; 265
    # since docs/claude-code.md CL13: web addresses found in the text; 269
    # since images-kitty.md KG10 and pixelgui.md PX5: shared memory's
    # medium, its size and PixelGUI's probe, and adler32 over its blocks
    Suite("vt", 271, runs_of("vt/tests")),
    # 100 since VC63: a choice moved on from the last; 114 since TM72:
    # what a tmux takes, and its 2.x keys, fourteen; 117 since TK2: the
    # catalog held to every dumped tmux, three; 121 since TK9: the 2.x keys
    # through a model of tmux 2.7, four; 123 since TM79: an answer with
    # % and a digit filled whole, and each %% the next answer
    # 124 since TM84: a menu's -O and -C read; 125 since TM94: a paste's
    # line ends and UTF-8 written for every tmux's parser; 133 since TK13:
    # a line not tmux's, once it has begun, ends control mode; 136 since
    # TK14: such a line is in doubt until tmux speaks (wall) or not; 139
    # since TP1, TP3 and TP5: ~ in a paste, a line held to 1 MiB, what is
    # held by commands' names; 140 since TP2: ESC \\ inside a reply; 145
    # since TA3: an entry not expected, asked (docs/tmux.md TM108); 148
    # since TM123/TP2, TP3's 64 MiB reply and the customize filter (11-24,
    # the count left at 145 then); 149 since TP8: the text before a bare
    # backslash; 150 since TP6: a binding's spaces kept; 151 since TP10: a
    # layout's depth bounded; 152 since TP7: a paste's ; on 2.x; 153 since
    # TP12: a word with a line end kept on its line; 154 since TP15: colourN
    # held to 0..255, the digit names; 155 since TP14: theme names in
    # expanded text only inside #[…]; 157 since TP11: tmux's escapes decoded, two;
    # 158 since TP17: an undoubled ESC in passthrough dropped; 157 since
    # TP19: the version's send-keys -K answer, never used, gone; 160 since
    # TP20: a long line over many reads, a later piece's ~, quoted names;
    # 161 since TP13: an entry's start held to the next output; 163 since
    # the security review's P8: an expectation that lapses, two; 164 since
    # P6: a guard for a closed reply is a forgery
    # 166 since TM170: the key names each tmux knows; 167 since TM172: a
    # paste that starts with -; 171 since TM175: a reply whose %end was lost
    # is cut at a later reply's guard
    Suite("tmux", 172, runs_of("packages/tmux/tests")),
    Suite(
        "app",
        # 162 since TM70: a tmux -CC that never attaches, two. 170 since
        # TB15: the tab order's moves and closings, eight. 173 since SN7: a
        # sound heard as it is chosen, three; 175 since DG6: a log keeping
        # only probes, two; 180 since SG14: recent connections, five; 182
        # since WP8: the last window's state, two; 183 since SG15: the
        # local shell's row; 193 since RE11: the clock that starts over,
        # ten; 195 since TM71: the cursor shown under tmux before 3.8, on
        # each tmux; 197 since TK8: copy mode's cursor where tmux cannot
        # say, on each; 199 since TK10: the fake's lines held to every
        # dumped tmux, and the explorer (check 3); 201 since ST35: a font
        # the file names that cannot be used, said and kept in the list;
        # 202 since ST36: the Han characters' regions named; 203 since TK11:
        # the fake's windows held to every tmux's notifications; 244 since
        # TV10: the per-version tests on 3.4, 3.2a, 3.0 and 2.7 too, forty,
        # and no condition 2.7 would take as true; 246 since SG19: a
        # recent's arguments, and the jump list's quoting; 252 since TM77:
        # the tree's rows as each tmux draws them, on each; 264 since TM79:
        # status off and the panes' letters, on each; 276 since TM80: C-y
        # at the prompt, on each; 282 since TM81: a buffer's whole text
        # searched, case by version; 288 since TM82: a popup's title, on
        # each; 294 since TM83: a title's [z] clicked, on each; 300 since
        # TM84: a menu's -C and -O, on each; 318 since TM86: the mouse in
        # choose-buffer, a tree row's double click and its preview, on each;
        # 324 since TM87: a mode's menu by the right button, on each; 330
        # since TM88: the tree's preview labels in tmux's look, on each;
        # 336 since TM89: tmux's prompt history at the prompt, on each;
        # 342 since TM91: a selection dropped as its pane changes, on each;
        # 348 since TM92: nothing sent after what detaches, on each; 354
        # since TM96: Tab at the prompt as each tmux completes, on each;
        # 360 since TM97: a -t word's session and window before 3.2; 366
        # since TM98: 3.2 to 3.7's menu of matches, on each; 372 since
        # TM99: a bell as bell-action, visual-bell and monitor-bell say;
        # 378 since TM100: status-keys vi at the prompt, on each;
        # 384 since TM101: leaving copy mode shows the live screen;
        # 390 since TM102: nothing of an ended session comes back;
        # 396 since TM104: the prompt's word keys by word-separators;
        # 402 since IM18: a pane's image on the canvas, on each;
        # 408 since SG20: the host list's boxes edited, F2 and Up's recall;
        # 420 since SG21: PuTTY's sessions read and listed as hosts, twelve;
        # 425 since PW8: what is remembered, by what name, and when; 426
        # since CL8: desktop notifications' setting; 427 since CL9: which
        # links are opened; 428 since KG9: the setting for pictures from
        # files; 437 since FT22: a drop's list read and its paths quoted,
        # nine; 446 since FT33: the folder picker's keys, its memory's
        # file and a tmux pane's drop label, nine; 448 since FT33's
        # TOML state files: the folders' file written, the recent
        # connections' read back, the old recent.txt imported; 457 since
        # the code review's PS1, MA1 and TA2: no font picked, a stale
        # frame time, and which detach ends this client (on each tmux);
        # 459 since MA2 and PS2: file links to a share or from a host, and
        # a click away from quick connect; 466 since MA3 and TA1: search in
        # the paged scrollback, and a typed line that makes no command, on
        # each tmux; 467 since W1: a file link shown before it is opened;
        # 473 since TB1: the wheel over a pane in copy mode, on each tmux;
        # 474 since MAN1: a query typed on after a miss; 475 since MA13:
        # a time set ahead and read days later; 476 since VI11: a picture's
        # file by a share's path; 488 since TA5 and TA7: the size's reply
        # waited for, a grab let go, on each tmux; 489 since PS11: the
        # picker's wheel after the keys; 519 since TA3 and TA15: control
        # mode asked about, and in a pane no key sent, on each tmux; 520
        # since ST3: a remembered password given alone to the known key
        # only; 526 since TA4: keys typed behind a binding, on each tmux;
        # 532 since TA8: a closed pane forgotten, on each tmux; 538 since
        # TB7: a version that is not one estimated, on each tmux; 540
        # since MB6: a hidden tab's OSC 52 requests bounded; 541 since PS5:
        # the header's clicks not a row's; 542 since PS4: a scheme's colors
        # as the default; 548 since TM112: [tmux] start, on each tmux; 554
        # since TA11: a layout's panes less their scrollbars, on each tmux;
        # 560 since TA12: the key tables read again, on each tmux; 566 since
        # TA13: a hidden window's panes sized, on each tmux; 567 since PS3:
        # what is typed stays its setting's; 573 since TA6: a binding's
        # commands each waited for, on each tmux; 579 since TB2: Shift+PgUp
        # in copy mode is tmux's, on each tmux; 580 since PS10: a host's
        # change undone alone; 586 since TB6: tmux's text drawn inert, on
        # each tmux; 592 since TA10: a capture asks for the history kept,
        # on each tmux; 598 since TB4: a popup's title expanded once, on
        # each tmux; 599 since VI11: a picture's drive asked before it is
        # opened; 605 since TA9: an attach asks for its panes once, on each
        # tmux; 608 since PS8: a long name cut in a few measures; 609 since
        # PS9: a listing's parts merged in; 610 since TB10: a long preview
        # line cut first; 611 since PS7: names sorted in the host's
        # character set; 612 since PS6: two listings of a folder kept apart;
        # 615 since PS12: config.toml written through a link, its mode and
        # a lock kept; 616 since ST9: a
        # shell upload's block of channels bounded; 617 since ST26: a dropped
        # folder that can't be read; 618 since ST19: a channel not opened
        # is not SFTP turned off; 619 since ST24: the picker after its SFTP
        # broke; 620 since ST21: a batch not started shown; 621 since ST20:
        # a read's extra bytes answer the next piece; 622 since ST27: a
        # broken SFTP stream ends the batch once; 628 since TP13: tmux -CC
        # found though tmux cut its entry between two %output lines, once
        # for each of six tmux versions; 629 since X28: a notification's
        # body as plain text; 630 since MB13: typed text in the log by length;
        # 631 since MB16: a temporary image file removed when its read fails;
        # 632 since MB12: connections remembered at once all kept; 633 since
        # MB11: a starting window's lock file kept; 635 since MA17: a match's
        # columns after emoji and after a letter that lowers to two; 636
        # since TB16: a nested host's OSC 7 not taken under ssh; 637 since
        # TB8: list rows in each tmux's words; 643 since TA17: a pane gone
        # in copy mode forgotten on an %error, on each of six versions; 649
        # since TB13: a hidden clock does not wake the loop, six versions;
        # 655 since TA14: nothing written after %exit, six versions; 661
        # since TB14: a mode closed with its pane, six versions; 667 since
        # TA16: no poll while the last is unanswered (run in each version's
        # suite); 673 since TB15: the mouse's options unset, six versions;
        # 674 since PS21: a paste's controls dropped; 675 since PS15: a
        # command's words round-trip; 676 since PS14: a text record held to
        # 65,535 bytes; 677 since PS23: the scrollbar over millions of rows;
        # 678 since PS20: the file's messages shown and cleared; 679 since
        # PS25: what names a renamed host follows it; 680 since PS19: the
        # places column scrolls; 681 since PS18: completion through a link;
        # 682 since PS27: two settings written at once; 683 since PS22: a
        # dialog's lines wrapped and held to the window; 684 since LB3: a key
        # defined twice reported at the second's line; 685 since PS13: the
        # picker's copy, paste and pasted text; 688 since TB19: Cells; 693
        # since MB19: TabBar; 698: ClosedTabs; 705: Selecting; 710 since
        # MA12: Menu; 715: HostCommand; 720: Frame; 727: Notices;
        # 735: Saving; 743: Diag's file, lines and state (TB40); 751:
        # PicturePaste; 758: Dropping; 763: Tabs; 779: SshScreen and
        # DiagEvents, natively (TB44); 781: the bar fitted (TB45); 785:
        # chords of shifted characters, other layouts, the keypad (TB46);
        # 786: a round of prompts with none left, boxed (MB17); 798: the
        # mode tree's paging and Y, on each (TM153); 799: the picker's
        # words in Korean (PS24); 805: the modes stacked, on each version
        # (TM154); 811: lines naming detach as an argument (TK17); 826:
        # the security review's P2 and P10 on each version, P5 and P13; 827:
        # P14's writes admitted only where a program may write; 833: P6's
        # forged guard leaving tmux, on each version; 835: Korean particles
        # chosen for their word (SG33); 836: the picker's times in a zone
        # with summer time (sftp.md FT54); 844: the file tab's working
        # model against its pretend machines (FT55); 845: [window] language
        # over the system's (FT56); 847: a pane's F7 and a rename over a
        # filter (FT57); 848: a file tab's menu (FT58); 851: a host's file names
        # (FT60); 857: a search in a pane, on each tmux (TM160);
        # 863: the map's moves, keys and pointer (TM161); 864:
        # a line in the menu (SG34); 866: the keys after tmux's
        # prefix read (TM162); 872: a pane's Program
        # Status on each tmux (TM163); 873: the map's cards
        # inside their rows (TM165); 875: Files of this host in
        # the menu, a folder's count before a delete (FT61); 876: Tab in
        # the copy box (FT62); 877: search every pane (TM167); 878:
        # an unset choice named for what it means (SG35); 884: a
        # pane's synchronized output, on each of six tmuxes (TM169); 896:
        # every chord by no name tmux lacks, and a C-M- binding found, on
        # each (TM170, TM171); 898: TB26's test restated for a new
        # window's lock locked before it is in place, a gone window's left
        # lock removed, ending.turn no window's (docs/tla.md TL4, TL5);
        # 906: RestoreMachine explored in the TLA+ model's eight scenarios
        # (docs/tla.md TL11); 910: its wait explored giving up and as a
        # loop with a holder hung, and shown able to wait for ever (TL12);
        # 916: a pane paused inside a passthrough envelope, on each tmux
        # (docs/tmux-checks.md TK19.1); 928: the drift check told, once
        # and at its end, and quiet on a moving screen or off, on each
        # tmux (TM173); 937: Thai's words, held to English's and Korean's
        # keys, and a line too wide wrapped between grapheme clusters
        # (docs/settings-gui.md SG36); 938: the search in the window's
        # language (SG37); 940: Thai's words broken only where one ends,
        # the marks never shown (SG38); 946: a tmux pane's desktop
        # notification taken to be shown, on each tmux (docs/tmux.md TM174);
        # 952: the restore explorer's scenarios with one fault, six (docs/
        # tla.md TL14); 958: copy mode's view held as output comes in, on
        # each tmux (docs/tmux.md TM176); 965: the map's round × closes it,
        # and the tab bar's ◳ makes a floating pane on 3.8 and is not there
        # before, on each tmux (TM177); 983: a pane scrolled back kept so
        # through the focus going and coming, twice, and prefix ; typed
        # with Ctrl held, on each tmux (TM178, TM179, which left the count
        # at 965); 985: Delete on a PuTTY session hides it, Ctrl+Z lists it
        # again, and a file's hidden names (docs/settings-gui.md SG39);
        # 992: a sequence a pause cut mended once the pane is quiet, on each
        # tmux (docs/tmux-checks.md TK19.6); 998: prefix Right after a
        # quick prefix Left moves the focus back, on each tmux (TM180);
        # 1004: Ctrl let go of after the prefix, on each tmux (TM181, which
        # left the count at 998); 1007: a link's program by its scheme, {url}
        # in its arguments, and [links] read (docs/claude-code.md CL13)
        # 1011: the copy flash, its timing, copy_flash and the badge (§34);
        # 1017: a pane's OSC 52 write under tmux -CC, on each tmux (§35);
        # 1019: [images] read_shared_memory off by default, and a shared
        # memory object read and unlinked, its link refused (KG10, Dnene168);
        # 1022: the file view's × (docs/sftp.md FT68) and the shells' list and menu (docs/windows.md WS46);
        # 1028: a double click on customize-mode's headings, on each tmux (TM182);
        # 1030: a link's address, and where it is shown (docs/claude-code.md CL14);
        # 1035: a file's full path pasted in the file view (docs/sftp.md FT69,
        # which left the count at 1030); 1036: [window] admin_mark and
        # admin_color (docs/windows.md WS47); 1043: the next pane that waits
        # among thousands of windows, on each tmux (TM166), and the search's
        # windows far down the list (TM167); 1045: the output queue against
        # one Bytes (docs/phase3-select.md §36); 1046: the file view's
        # scrollbar dragged (docs/sftp.md FT70); 1050: a key brought in
        # (docs/android.md AN17); 1055: a lost connection made again
        # (docs/ssh-client.md SC55)
        # 1060: a narrow window's pages, a question's answers, the file view's sides, a short window's
        # list and pages, and where there is something to type (AN20); 1062: tmux's map and the folder
        # picker in a narrow window (AN20); 1063: no question holds a tab (docs/tmux.md TM183);
        # 1064: a selection's ends held (AN21); 1070: a recalled tmux -CC, on each of six tmuxes (TM184); 1071: a box cut at the window's edge; 1072: a drop whose tab is left; 1074: no network on Android (SC56); 1075: puritty's own folder among the places (AN33); 1076: the way to them (AN34); 1077: a modifier leaves the menu up (AN35);
        # 1085: the menu laid out in pixels (docs/settings-gui.md SG41), and its button on tmux's bar,
        # on each tmux (TM185); 1097: a pane written to before its size is said, on each tmux (TM186)
        1097,
        [
            Run("node", ["app/tests/run.sh"]),
            Run("linux", ["app/tests/native/run.sh"]),
            Run("windows", ["app/tests/windows/build.sh"], exe="app/tests/windows/tests.exe"),
        ],
    ),
    Suite(
        "ssh-crypto",
        10,
        [
            Run("linux", ["packages/ssh-crypto/tests/build.sh"], ["./ssh-crypto-tests"], cwd="packages/ssh-crypto/tests"),
            Run(
                "windows",
                ["packages/ssh-crypto/tests/build.sh", "--windows"],
                ["vectors.txt"],
                exe="packages/ssh-crypto/tests/ssh-crypto-tests.exe",
                files=["packages/ssh-crypto/tests/vectors.txt"],
            ),
        ],
    ),
    Suite(
        "ssh-known-hosts",
        # 40 since SC28: a changed key put in place of the old, six; 44
        # since ST7: a line appended after a line end, four
        44,
        [
            Run("linux", ["packages/ssh/tests/build.sh"], ["./ssh-tests", "known-hosts", "known-hosts.txt"], cwd="packages/ssh/tests"),
            Run(
                "windows",
                ["packages/ssh/tests/build.sh", "--windows"],
                ["known-hosts", "known-hosts.txt"],
                exe="packages/ssh/tests/ssh-tests.exe",
                files=["packages/ssh/tests/known-hosts.txt"],
            ),
        ],
    ),
    Suite(
        "ssh-config",
        # 45 since SC27: time forms, and lines OpenSSH refuses, fifteen; 49
        # since the code review's ssh findings (e48a865 to 02ed576), which
        # added cases without moving this count
        49,
        [
            Run("linux", ["packages/ssh/tests/build.sh"], ["./ssh-tests", "config", "config-cases.txt"], cwd="packages/ssh/tests"),
            Run(
                "windows",
                ["packages/ssh/tests/build.sh", "--windows"],
                ["config", "config-cases.txt"],
                exe="packages/ssh/tests/ssh-tests.exe",
                files=["packages/ssh/tests/config-cases.txt"],
            ),
        ],
    ),
    Suite(
        # ssh-client.md SC31: what the client makes of ssh_config beyond its
        # options, the keywords it does not act on, the authentication and
        # algorithm restrictions honoured, and the ones it refuses
        "ssh-client-config",
        27,
        [
            Run("linux", ["packages/ssh/tests/build.sh"], ["./ssh-tests", "client-config", "client-config.txt"], cwd="packages/ssh/tests"),
            Run(
                "windows",
                ["packages/ssh/tests/build.sh", "--windows"],
                ["client-config", "client-config.txt"],
                exe="packages/ssh/tests/ssh-tests.exe",
                files=["packages/ssh/tests/client-config.txt"],
            ),
        ],
    ),
    Suite(
        # sftp.md FT14: Ssh.Sftp reading packets split and joined, 64-bit
        # sizes, and the streams it refuses; 9 since FT18: the shell's
        # upload paced by its queue, and cancelled while it opens; 10 since
        # FT19: an EUC-KR name in its command as its own bytes (in its
        # script since 76c7e9f)
        "ssh-sftp",
        # 11 since ST5: a NAME of 300,000 entries, and a count too long;
        # 12 since FT66: Ssh.Transfer explored in every order
        12,
        [
            Run("linux", ["packages/ssh/tests/build.sh"], ["./ssh-tests", "sftp"], cwd="packages/ssh/tests"),
            Run(
                "windows",
                ["packages/ssh/tests/build.sh", "--windows"],
                ["sftp"],
                exe="packages/ssh/tests/ssh-tests.exe",
            ),
        ],
    ),
    Suite(
        # since SC27: a channel message that does not read ends the session;
        # 7 since sftp.md FT12: a side channel's bad data closes only it, and
        # its data waits for a pump; 8 since FT17: writes kept in pieces go in
        # order, each pump saying what waits
        "ssh-connection",
        # 9 since SC1: a side channel closed while it opens; 11 since SC8
        # and ST6: keyboard-interactive again, a file key through the agent;
        # 30 since the code review's ssh findings (e48a865 to 02ed576), which
        # added tests without moving this count; 32 since the security
        # review's F1 and F2 (SC47); 34 since SC53: the session's output
        # explored in every order, and as it was before; 36 since SC54: a
        # session's channels explored, the exit status before data
        36,
        [
            Run("linux", ["packages/ssh/tests/build.sh"], ["./ssh-tests", "connection"], cwd="packages/ssh/tests"),
            Run(
                "windows",
                ["packages/ssh/tests/build.sh", "--windows"],
                ["connection"],
                exe="packages/ssh/tests/ssh-tests.exe",
            ),
        ],
    ),
]


def capped(cmd: list[str]) -> list[str]:
    return ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={MEMORY}", "-p", "MemorySwapMax=0", *cmd]


def passed(output: str) -> int | None:
    """The count the runner reported passed, or None when it said nothing."""
    m = re.findall(r"^OK — (\d+) passed\s*$", output, re.M)
    if m:
        return int(m[-1])
    m = re.findall(r"^FAILED — (\d+) passed", output, re.M)
    return int(m[-1]) if m else None


def windows(run: Run, log: Path) -> subprocess.CompletedProcess:
    """The program and its files copied to beelink1 and run there."""
    exe = ROOT / run.exe
    name = exe.name
    copy = subprocess.run(
        ["timeout", "180", "scp", "-q", str(exe), *[str(ROOT / f) for f in run.files], f"{WINDOWS_HOST}:{WINDOWS_DIR}/"],
        capture_output=True, text=True,
    )
    if copy.returncode != 0:
        return copy
    args = " ".join(f"'{a}'" for a in (run.run or []))
    script = f"cd {WINDOWS_DIR}; .\\{name} {args}; exit $LASTEXITCODE"
    return subprocess.run(["timeout", "600", "ssh", WINDOWS_HOST, script], capture_output=True, text=True)


def windows_ready() -> str | None:
    """Why beelink1 cannot run the Windows programs, or None."""
    r = subprocess.run(
        ["timeout", "30", "ssh", "-o", "ConnectTimeout=10", WINDOWS_HOST, f"New-Item -ItemType Directory -Force {WINDOWS_DIR} | Out-Null"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return f"{WINDOWS_HOST} cannot be reached: {(r.stderr or r.stdout).strip()[:200]}"
    return None


def one(suite: Suite, run: Run, verbose: bool) -> tuple[bool, str, list[str]]:
    WORK.mkdir(parents=True, exist_ok=True)
    log = WORK / f"{suite.name}-{run.platform}.log"
    start = time.monotonic()
    build = subprocess.run(capped([str(ROOT / run.build[0]), *run.build[1:]]), cwd=ROOT, capture_output=True, text=True)
    text = build.stdout + build.stderr
    if run.platform == "windows" or run.run is not None:
        if build.returncode != 0:
            log.write_text(text)
            return False, f"does not build (exit {build.returncode}; {log.relative_to(ROOT)})", text.splitlines()[-30:]
        if run.platform == "windows":
            result = windows(run, log)
        else:
            result = subprocess.run(capped(run.run), cwd=ROOT / run.cwd, capture_output=True, text=True)
        text += result.stdout + result.stderr
        status = result.returncode
    else:
        status = build.returncode
    log.write_text(text)
    got = passed(text)
    took = time.monotonic() - start
    ok = status == 0 and got == suite.expected
    said = f"passed {got} of {suite.expected} expected, exit {status}, {took:.0f} s"
    tail = text.splitlines()[-40:] if (verbose or not ok) else []
    return ok, said, tail


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-s", "--suite", action="append", choices=[s.name for s in SUITES], help="suite(s) to run")
    ap.add_argument("--no-windows", action="store_true", help="leave Windows out, on purpose")
    ap.add_argument("--no-checks", action="store_true", help="leave geng report proofs out, on purpose")
    ap.add_argument("-v", "--verbose", action="store_true", help="print each run's report")
    args = ap.parse_args()

    if not shutil.which("pkg-config"):
        print("units.py: run from puritty's devbox (the X11 build needs its libraries)", file=sys.stderr)
        return 2
    chosen = [s for s in SUITES if not args.suite or s.name in args.suite]
    formatted = subprocess.run([str(ROOT / "scripts" / "fmt.sh"), "--check"], cwd=ROOT, capture_output=True, text=True)
    fmt_ok = formatted.returncode == 0
    print(f"[{'  ok  ' if fmt_ok else ' FAIL '}] {'fmt':<24} {(formatted.stdout + formatted.stderr).strip().splitlines()[-1] if (formatted.stdout + formatted.stderr).strip() else ''}")
    if not fmt_ok:
        for line in (formatted.stdout + formatted.stderr).strip().splitlines()[:40]:
            print("         " + line)
    # every tmux command made from Tmux.Command's catalog, and the catalog's
    # test reading the dumps as they are (docs/tmux-checks.md TK2); every
    # format variable asked, against each tmux's (TK8); the lines of
    # several commands each tmux answered, as the explorer reads them (TK10);
    # the Thai words as app/words/th.txt has them (docs/settings-gui.md SG38);
    # every notification a tmux sends, with what puritty does with it (TK11);
    # every piece from elsewhere with its notice (THIRD-PARTY-NOTICES.md); and
    # the terminal updated in place on feed's path (docs/vt-core.md VC81)
    commands_ok = True
    for name, cmd in [("tmux-commands", [sys.executable, str(ROOT / "scripts" / "tmux-commands.py")]),
                      ("tmux-formats", [sys.executable, str(ROOT / "scripts" / "tmux-formats.py")]),
                      ("tmux-versions", [sys.executable, str(ROOT / "packages" / "tmux" / "tests" / "gen-versions.py"), "--check"]),
                      ("tmux-keynames", [sys.executable, str(ROOT / "packages" / "tmux" / "tests" / "gen-keynames.py"), "--check"]),
                      ("tmux-lines", [sys.executable, str(ROOT / "app" / "tests" / "gen-lines.py"), "--check"]),
                      ("thai-words", [sys.executable, str(ROOT / "app" / "words" / "gen-thai.py"), "--check"]),
                      ("tmux-notices", [sys.executable, str(ROOT / "scripts" / "tmux-notices.py")]),
                      ("notices", [sys.executable, str(ROOT / "scripts" / "notices.py")]),
                      ("inplace", [sys.executable, str(ROOT / "scripts" / "inplace.py")])]:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip().splitlines()
        print(f"[{'  ok  ' if r.returncode == 0 else ' FAIL '}] {name:<24} {out[-1] if out else ''}")
        if r.returncode != 0:
            commands_ok = False
            for line in out[:-1][:40]:
                print("         " + line)
    checks_ok = True
    if args.no_checks:
        print(f"[ skip ] {'checks':<24} left out by --no-checks")
    else:
        start_checks = time.monotonic()
        checked = subprocess.run(
            ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=16G", "-p", "MemorySwapMax=0",
             str(ROOT / "scripts" / "checks.sh")],
            cwd=ROOT, capture_output=True, text=True,
        )
        text = checked.stdout + checked.stderr
        (WORK).mkdir(parents=True, exist_ok=True)
        (WORK / "checks.log").write_text(text)
        totals = next((l.strip() for l in text.splitlines() if "checks hold" in l and "fallbacks never run" in l), "")
        against = next((l.strip() for l in text.splitlines() if "entries against" in l), "")
        # a program that does not compile has no report, and geng report proofs
        # has said so with status 0: no report is a failure either way
        checks_ok = checked.returncode == 0 and against != ""
        print(f"[{'  ok  ' if checks_ok else ' FAIL '}] {'checks':<24} {totals}; {against} ({time.monotonic() - start_checks:.0f} s)")
        if not checks_ok:
            for line in [l for l in text.splitlines() if l.startswith(("NEW", "  STALE", "  UNUSED", "  open"))][:40]:
                print("         " + line)
            if not against:
                for line in [l for l in text.splitlines() if l.startswith(("-- ", "checks: "))][:10]:
                    print("         " + line)
            print(f"         the whole report: {(WORK / 'checks.log').relative_to(ROOT)}")
    sys.stdout.flush()
    why_not = None if args.no_windows else windows_ready()
    start = time.monotonic()
    failed = []
    for suite in chosen:
        for run in suite.runs:
            label = f"{suite.name} {run.platform}"
            if run.platform == "windows" and args.no_windows:
                print(f"[ skip ] {label:<24} left out by --no-windows")
                continue
            if run.platform == "windows" and why_not:
                print(f"[ FAIL ] {label:<24} {why_not}")
                failed.append(label)
                continue
            ok, said, tail = one(suite, run, args.verbose)
            print(f"[{'  ok  ' if ok else ' FAIL '}] {label:<24} {said}")
            for line in tail:
                print("         " + line)
            sys.stdout.flush()
            if not ok:
                failed.append(label)
    total = sum(len([r for r in s.runs if not (args.no_windows and r.platform == "windows")]) for s in chosen)
    print(f"\n{total - len(failed)}/{total} runs pass in {time.monotonic() - start:.0f} s")
    if args.no_windows:
        print("Windows was left out (--no-windows): this is not the whole gate.")
    if args.no_checks:
        print("geng report proofs was left out (--no-checks): this is not the whole gate.")
    return 1 if failed or not fmt_ok or not checks_ok or not commands_ok else 0


if __name__ == "__main__":
    sys.exit(main())
