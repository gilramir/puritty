# Releasing puritty

How a build that leaves this machine is made. Section numbers are RL*n*.

## RL1 · Pre-releases (2026-11-13)

Gilbert, 2026-11-13: a pre-release for GitHub has a Windows build and a
RHEL8 build, made by a script under git, with more Linux builds for
particular distribution releases to come. Before it, the Windows previews
(preview-2026-11-11 to -12c) were built with `app/release-windows.sh` and
zipped by hand.

    scripts/prerelease.sh [--sign] TAG [TARGET...]

from puritty's devbox, with a clean working tree:

- **`--sign`** signs puritty.exe before it is zipped, with Gilbert's
  certificate (`scripts/sign-windows.sh`, `windows.md` WS28: SimplySign
  Desktop logged in on beelink1); the README and notes then say so.
  Gilbert, 2026-11-17: optional, since a quick build to try may be made
  when he is not at his desktop; public releases are signed. A release
  (a version tag) built without it is warned about at the end.

- **Targets**: `windows-x64`, and `NAME-x64` for each folder of
  `app/distro` (`rhel8-x64`); all of them when none is named.
- **One profile** (`harness/bench/pgo.sh`), used by every target: MinGW's
  clang, the devbox's and AlmaLinux 8's are all 21.1.8, which reads it.
  A distribution whose clang is another version needs its own training, or
  no profile.
- **Each Linux target passes `app/distro/smoke.sh`** (its run image: no
  missing library, a line drawn, the program's exit seen) before it is
  packed.
- **Out**, in `dist/TAG/` (ignored by git): `puritty-TAG-windows-x64.zip`,
  `puritty-TAG-NAME-x64.tar.gz`, each with LICENSE and a README.txt naming
  the commit; `SHA256SUMS`; and `notes.md`, the release's text with the
  downloads and checksums, its "New in this preview" left to be written.
- **Nothing is uploaded.** The script prints the `gh release create
  --draft --prerelease` command. Uploading is Gilbert's call each time,
  and the commit must be pushed first (`scripts/push.sh` in geng-lang)
  for the release's `--target` to name it.

## RL2 · Adding a Linux build

A folder `app/distro/NAME/` with `Containerfile` (the distribution, clang,
and the `-devel` packages of the X libraries: libxcb, xcb-util,
xcb-util-image, -renderutil, -keysyms, -wm, libxkbcommon(-x11),
fontconfig, libpng, zlib) and `run/Containerfile` (the run-time libraries,
a monospace font, Xvfb). `app/distro/README.md` has the rest; RHEL8's
folder is the model (`docs/rhel8-etx.md` RE4).

## RL3 · RHEL9 and a .deb for Linux Mint 22.3: planned (2026-11-14)

Gilbert, 2026-11-14: the release builds gain a RHEL9 build and a `.deb`
for the Linux Mint in use here (22.3 "Zena", on Ubuntu 24.04 "noble"),
which he will install on gmktec7 as its test. Not built.

- **RHEL9** is RL2's shape: `app/distro/rhel9/` with its two
  Containerfiles (AlmaLinux 9 for RHEL8's AlmaLinux 8), `rhel9-x64` in
  `scripts/prerelease.sh`, through `smoke.sh` before it is packed. Its
  clang's version decides whether the shared profile (RL1) is read or the
  target trains its own.
- **The .deb** is a new kind of output, not a tarball: built in an
  Ubuntu 24.04 container (Mint 22.3's base), installed to `/usr` with a
  desktop entry and icon, its `Depends` the run-time libraries RL2 lists
  under their Ubuntu names, and checked by installing it into a clean
  noble container and running `smoke.sh` there. Then Gilbert's install on
  gmktec7, a desktop session, is the test that counts.

**Added the same day (Gilbert):**

- **RHEL 10**, RL2's shape like RHEL9 (`app/distro/rhel10/`, AlmaLinux
  10), for the current RHEL and its rebuilds.
- **A .deb for Debian 13** ("trixie"), built and checked as the noble one
  in a Debian 13 container: its library packages' names and versions
  differ from Ubuntu's, so the noble `.deb` does not cover it.
- **The RHEL8 build becomes the plain Linux tarball**, the download for
  any other x86-64 Linux. Its glibc (2.28) is older than every current
  distribution's, and the X libraries it uses keep their ABI, so it should
  run elsewhere as built; `smoke.sh` runs it in Fedora, Debian and Arch
  containers to show it before it is offered so. Its name in the release
  says both: RHEL8, and Linux in general.

Not planned now, and why: Windows and Linux on ARM64 (wait for someone
to ask and a machine to test on), Fedora `.rpm` and an Arch `-bin` package
(the tarball covers them), winget (later, from the same zip), Flatpak and
Snap (a terminal's sandbox keeps it from the system it is for), AppImage
(little over a tarball of one binary), macOS (puritty has no macOS
window code). Each distribution whose clang is not 21.1.8 trains its own
profile or goes without one (RL1).

## RL4 · RL3's builds made (2026-11-14)

Each in `app/distro/` (RL2's shape), built and run here with podman:

| target | image | clang | profile | checked |
|---|---|---|---|---|
| `rhel9-x64` | AlmaLinux 9.8 | 21.1.8 | the shared one | `smoke.sh`: drawn, ended by itself |
| `rhel10-x64` | AlmaLinux 10.2 | 21.1.8 | the shared one | `smoke.sh` under Xwayland (below) |
| `noble-x64` | Ubuntu 24.04 | 21.1.8 (apt.llvm.org, RL7) | the shared one | `smoke.sh`; the `.deb` installed with apt |
| `debian13-x64` | Debian 13 | 19 | none | `smoke.sh`; the `.deb` installed with apt |
| `rhel8-x64` | AlmaLinux 8 | 21.1.8 | the shared one | `smoke.sh` on RHEL 8, Fedora 43, Debian 13, Arch |

- **The plain Linux tarball.** The RHEL8 build ran, drew and ended by itself
  in Fedora 43, Arch and Debian 13 images (`app/distro/fedora/run`,
  `arch/run`; run-only folders, which `prerelease.sh` does not take for
  targets). `prerelease.sh` names it `puritty-TAG-linux-rhel8-x64.tar.gz`,
  its README says where it was checked, and the notes list it as "Linux,
  any x86-64 (built on RHEL 8)".
- **The .debs** (`app/distro/deb.sh NAME [VERSION] [OUT]`): the binary,
  `puritty.desktop` and the icons under `/usr`, `Depends` read from the
  binary by `dpkg-shlibdeps` in the build image (noble: libc6 ≥ 2.39,
  libfontconfig1, libpng16-16t64, libxcb1 and six xcb libraries,
  libxkbcommon-x11-0, libxkbcommon0, zlib1g), then installed with apt into
  the plain `ubuntu:24.04` or `debian:13` image, which fetched those, and
  run there as `smoke.sh` runs a build. `prerelease.sh` makes one for each
  Ubuntu or Debian target, versioned `0.1.0~TAG`.
- **Debian and Ubuntu name xcb's parts apart**: `xcb-render`, `xcb-xkb` and
  `xcb-randr`, which puritty-x11 links, need `libxcb-render0-dev`,
  `libxcb-xkb-dev` and `libxcb-randr0-dev`, which RHEL's `libxcb-devel`
  holds in one.
- **RHEL 10 has no Xvfb** (it dropped the X server). Its run image draws on
  Xwayland under a headless weston (`xwfb-run`, EPEL), which `smoke.sh`
  uses where Xvfb is missing. There the picture puritty writes on
  `PURITTY_SHOT` did not appear, while its `X11_STATS` line said it drew
  (2 frames, 18 glyphs); xterm ran there as well. So under Xwayland the
  check is that line. That puritty draws as it should on a Wayland desktop
  through Xwayland (RHEL 10's GNOME, Ubuntu's) is not yet seen by eye.
- **The profile**: `prerelease.sh` reads the shared profile only where the
  build image's clang is the devbox's, compared at build time.

**End to end** (`scripts/prerelease.sh rl4-check rhel8-x64 rhel9-x64
rhel10-x64 noble-x64 debian13-x64`, from a clean worktree under the home
folder, which the build images mount): every target built and passed its
smoke runs, the RHEL8 one on four distributions; noble's and debian13's
clang (18.1.3, 19.1.7) took no profile; both `.deb`s installed with apt and
ran; `SHA256SUMS` and `notes.md` written. It needed `prerelease.sh` to
compare with geng-lang's devbox clang, since puritty's has none on its
PATH. The output is kept in `dist/rl4-check/` (not in git).

## RL5 · Third parties' notices in every package (2026-11-15)

Gilbert asked whether the repository lists every licence it should. It
did not: the packages carried puritty's `LICENSE` alone, while the
programs hold PuTTY's cryptography, FreeType, HarfBuzz, Boehm GC, Gren's
and Geng's runtime and libraries, tmux's option descriptions and color
names, tables generated from libghostty-vt and Unicode's data, xcb-imdkit
and xcb-util-cursor (Linux), and zlib, libpng and mingw-w64's runtime
(Windows), most of whose licences ask for their notice in every copy.

- `THIRD-PARTY-NOTICES.md`: each component, what of it puritty has, its
  licence and platforms, FreeType's credit line, and the tests' and the
  website's own (Wycheproof's vectors, the 6502 excerpt, tmux's recorded
  answers); `LICENSES/` holds each text as its project gives it, taken
  from the very sources built (the pinned nixpkgs' tarballs, tmux 3.8's,
  mingw-w64 14.0.0's, the vendored trees).
- **xcb-imdkit**, LGPL 2.1, stays linked statically (**Gilbert,
  2026-11-15**): its source is fcitx's at `621048b` with puritty's four
  patches in `packages/x11/patches`, and puritty's whole source and build
  are public, so another version is used by building again; the notices
  say how.
- Every archive (`scripts/prerelease.sh`) carries the notices and
  `LICENSES/` beside `LICENSE`; the `.deb`'s copyright file is puritty's
  licence, the notices and every text, and installs the folder too.
- `scripts/notices.py`, in the unit gate: every vendored folder, patch,
  library source a build fetches, and generated file must be under a
  pattern of the notices' `paths` block (`own` for puritty's own), no
  pattern may match nothing, and no licence file may be missing or unused.
  Made to fail once on purpose: with `ColorNames.geng`'s line taken out, a
  stray licence file and a `$(src bzip2)` added, it names all three.

## RL6 · Before a release: puritty against every real tmux (2026-11-15)

`harness/puppet.py --all` (docs/tmux-checks.md TK12) attaches the release's
Linux build to every tmux release from 2.7 to 3.8 in turn and holds what it
shows to what tmux has after each of a puppet's 19 steps. It takes about
25 minutes and is run before a release, beside the unit gate.
`harness/puppet-trials.py -v 2.7 -v 3.0 -v 3.2 -v 3.4 -v 3.6a -v 3.8`
(TK13) runs the puppet's odd cases on those six: the server killed, the
client killed or detached from elsewhere, the session killed, odd names,
a bad command, garbage output. About 50 minutes; before a release too.

## RL7 · The noble build is profile-guided (2026-11-16)

Gilbert wants the Ubuntu (and Linux Mint) build profile-guided too. Noble's
own clang is 18 and cannot read the shared profile (RL1), so the noble image
now takes clang 21 from apt.llvm.org (`llvm-toolchain-noble-21`), linked as
`clang`, `clang++` and `ld.lld`; it is 21.1.8, the devbox's, so
`prerelease.sh` reads the profile there. Measured here: the noble build
ignores 41 of 8575 functions' profile data as out of date, the same count as
the RHEL8 build from the same commit, and `smoke.sh noble` draws and ends by
itself. glibc and the X libraries are still noble's, so the `.deb`'s
`Depends` are unchanged. Debian 13 still builds with its own clang 19,
without a profile.

## RL8 · Files named by version, not codename (2026-11-16)

The Ubuntu build's files said `noble`, Ubuntu's codename. Gilbert asked
whether `ubuntu24` would be better; it ships now as `ubuntu24.04`
(`puritty-TAG-ubuntu24.04-x64.tar.gz`, `puritty_V_ubuntu24.04_amd64.deb`),
the full version, since Ubuntu had a 24.10 as well. The codename is how
Ubuntu's own archive names a release, for people adding an apt source;
people choosing a download know their version, and Mint 22's users know
"Ubuntu 24.04" sooner than "noble". WezTerm's files name the version the
same way (`….Ubuntu22.04.deb`).

Only the shipped names changed: the build folder, its images, the puppet's
`app/puritty-noble` and `vendor/distro/noble` keep the codename, and
`prerelease.sh` still takes the target `noble-x64`, mapping it in
`shipped()`; `deb.sh` takes the file's label from `PURITTY_DEB_LABEL`. The
release notes name each distribution in words (RHEL 9, Ubuntu 24.04 and
Linux Mint 22, Debian 13).

## RL9 · 0.1.0, the first release (2026-11-16)

Gilbert, 2026-11-16: today's build is published as it stands, tagged
**0.1.0**; 1.0.0 comes with Geng's first alpha (the roadmap says so).
`prerelease.sh` takes a tag that is a version as a release: the `.deb`'s
version is the tag itself (`0.1.0`, where a preview's is
`0.1.0~preview20261116`), the notes say "puritty 0.1.0" and "What's in it",
and the `gh` command it prints leaves out `--prerelease`. puritty already
names itself 0.1.0 (`Main.geng`'s version strings), so the binary needs no
change.

The script also builds while `site/` has changes: the website is in no
package, and Gilbert edits it while a release is built.

## RL10 · The version the program says (2026-11-17)

0.1.1 went out saying 0.1.0, in `puritty --version`, the settings
program's and XTVERSION's answer (`puritty 0.1.0`): three literals in
`app/src/Main.geng`, not changed for the release. They are one constant
now, `purittyVersion`, and `scripts/prerelease.sh` refuses a version tag
(a release) that is not it, so a release is made only once the program
says its number. A preview tag is not checked. The 0.1.1 builds stay as
published; 0.1.2 is the first to say its own number.


## RL11 · The next release is 0.2.0, with images (2026-11-18)

Gilbert, 2026-11-18: the next release has the images (Sixel, Kitty
graphics, iTerm2's inline images, `docs/images.md`) and is **0.2.0**, not
0.1.2; RL10's "0.1.2" is that release. Before it is tagged:

- `purittyVersion` in `app/src/Main.geng` says `0.2.0` (it says `0.1.1`
  now), which `prerelease.sh` checks (RL10).
- The user guide drafted in `docs/images.md` IM10 moves to
  `docs/user/images.md`, which `site/sync.py` publishes; not before, so
  that the website does not offer images a published build lacks.
- `imageLimit` stays on (IM16's switch, 320 MB).

The speed the release ships with (IM26, IM27, IM28): text with no picture
on the screen, or one scrolled away, as fast as before images; a Kitty
picture kept on the screen beside a scroll region costs its line feeds
about 4 times; a Sixel or iTerm2 picture kept on the screen makes text
about 19 times slower, some 30 MB/s on 12.8 MB of text, more than an ssh
link brings.

## RL12 · 0.2.0 (2026-11-19)

Gilbert, 2026-11-19: puritty 0.2.0 is released on GitHub, published, not
a draft. It has RL11's images, and since 0.1.1 also Claude Code's
support (program status, desktop notifications, OSC 8 links, Kitty's
pictures from files behind a setting that is off), passwords and
passphrases remembered in Windows' Credential Manager, PuTTY's saved
sessions in the host list, and the padding around the text.
`purittyVersion` says `0.2.0`, and the site says so. The checks run
first: the unit gate, `harness/puppet.py --all` and
`harness/puppet-trials.py` on RL6's six tmux releases.


Measured, 2026-11-19, from commit `07a9d0b`: the unit gate passed 17 of
17 runs; `puppet.py --all` passed every tmux release from 2.7 to 3.8;
`puppet-trials.py` passed 138 of 138 trials. `scripts/prerelease.sh
--sign 0.2.0` built all six targets, `windows-x64` (signed on beelink1),
`rhel8-x64`, `rhel9-x64`, `rhel10-x64`, `noble-x64` and `debian13-x64`,
each smoke run ending by itself. This is the first release with RHEL 10
and Debian 13 builds. The release was made with `gh release create`
without `--draft` and is GitHub's latest, with nine files: the
zip, five tarballs, two `.deb`s and `SHA256SUMS`.

## RL13 · 0.2.1 (2026-11-19)

Gilbert, 2026-11-19, after trying WS31's fix on beelink1: "looks good;
issue 0.2.1 release". 0.2.1 is 0.2.0 with WS31: on Windows, minimizing a
window no longer empties its screen. The only code changed is the Windows
window procedure's `WM_SIZE`; the Linux builds differ from 0.2.0's only
in the version they say. So the unit gate is run (it builds and runs the
app's suite on Windows too) and RL6's tmux runs, which drive the Linux
build, are not: they passed on 0.2.0 (RL12) with the same Linux code.

Measured, 2026-11-19, from commit `76a427b`: the unit gate passed 17 of
17 runs; `scripts/prerelease.sh --sign 0.2.1` built the six targets, the
Windows exe signed on beelink1 and every smoke run ending by itself. The
release was made with `gh release create` without `--draft` and is
GitHub's latest, with nine files.

## RL14 · The version is in `app/src/Start.geng` (2026-11-29)

`purittyVersion` moved from `Main.geng` to `Start.geng` with the rest of
how puritty starts (`docs/tabs.md` TB36), and the two scripts that read
it from the file by name did not follow: `app/build-windows.sh`, which
writes it into the Windows version resource, stopped with "no
purittyVersion in app/src/Main.geng", and `scripts/prerelease.sh`'s
check of a release's tag against it would have found none. Both read
`app/src/Start.geng` now. The sections above that name `Main.geng` say
where it was then.

## RL15 · 0.3.0 (2026-12-01)

Gilbert, 2026-12-01: "let's do a 0.3.0 release of puritty. Update the
website docs for puritty before you do that." 0.3.0 has what the code
review (`docs/code-review/`) and the security review after it
(`docs/code-review/16-security.md`) found fixed: among them the ssh
client's refusal of a server that checks nothing (`trivial_login`),
OSC 52 copies only from the shown tab of a focused window, a forged
tmux reply ending control mode (P6), file names quoted for every shell,
and the Korean messages' particles (`app/src/Josa.geng`).
`purittyVersion` says `0.3.0`, and the site's front page and roadmap say
what 0.3.0 has. The checks are RL12's.

Measured, 2026-12-01, from commit `a4c642b`: the unit gate passed 21 of
21 runs; `puppet.py --all` passed every tmux release from 2.7 to 3.8, 24
of them (3.7 with 47 of 47 steps, its broken `break-pane` left out);
`puppet-trials.py` passed 138 of 138 trials. `scripts/prerelease.sh
--sign 0.3.0` built all six targets, `windows-x64` (signed on beelink1,
the signed file checked against the one sent), `debian13-x64`,
`noble-x64`, `rhel10-x64`, `rhel8-x64` and `rhel9-x64`, with ten smoke
runs, the two `.deb`s installed with apt, each ending by itself with
status 0. Gilbert, once the commits were pushed: "go ahead and push
the release". It was made with `gh release create` without `--draft`
and is GitHub's latest, with nine files: the zip, five tarballs, two
`.deb`s and `SHA256SUMS`, each checked against `SHA256SUMS` first.

## RL16 · An MSI beside the zip (2026-12-03)

`prerelease.sh` builds `puritty-TAG-windows-x64.msi` from the zip's files
(`windows.md` WS39: WiX v7 on beelink1, `scripts/msi-windows.sh`), and
with `--sign` signs the exe before both and the MSI after. Its version is
the tag's for a release, the program's for a preview. It is listed in
`SHA256SUMS`, the notes and the `gh` command. A Windows build now needs
beelink1 reachable even unsigned, since WiX runs there.

## RL17 · 0.4.0 (2026-12-05)

Gilbert, 2026-12-05: "we're going to release puritty 0.4.0 today". Then,
once everything was pushed: "go ahead and make the 0.4.0 release; i
logged into simplysign on beelink1 so you can sign the files; makes sure
you build the windows zip and the msi". 0.4.0 is the first release with
RL16's MSI. Its other additions are the file view (FT55–FT65), the tmux
map, search of every pane and the keys after the prefix (TM161, TM162,
TM167), Claude Code's state in tmux's panes with Ctrl+Shift+J (TM163,
TM166) and their desktop notifications (TM174), and Thai in the settings
window (`docs/settings-gui.md` SG36–SG38). `purittyVersion` says `0.4.0`,
and the site's front page and roadmap say what 0.4.0 has. The checks are
RL12's.

Measured, 2026-12-05, from commit `0aa7ae7`: the unit gate passed 21 of
21 runs; `puppet.py --all` passed every tmux release from 2.7 to 3.8, 24
of them (3.7 with 47 of 47 steps, its broken `break-pane` left out);
`puppet-trials.py` passed 138 of 138 trials. `scripts/prerelease.sh
--sign 0.4.0` built all six targets with their smoke runs and the two
`.deb`s installed with apt. puritty.exe was signed on beelink1 before the
zip and the MSI were made, and the MSI after. Each signed file was
checked against the one sent. WiX gave only WS39's two expected warnings,
ICE61 and ICE69. The release was made with `gh release create` without
`--draft` and is GitHub's latest, with ten files: the zip, the MSI, five
tarballs, two `.deb`s and `SHA256SUMS`. Each file, downloaded back, matched
`SHA256SUMS`.

## RL18 · 0.4.1 (2026-12-08)

Gilbert, 2026-12-08, once `geng fmt`'s list rule was in and every
repository reformatted: "after all that, I want a new 0.4.1 release of
puritty". 0.4.1 is a fix release. A read that the loop's race dropped no
longer loses ssh output, and a tmux reply whose `%end` was lost is cut
(`c1a944b`); puritty's exit status goes through a checked `UInt8`
(`8be52ae`); the Claude Code guide says why text repeats in the
scrollback after a resize. The rest is Geng's: the unit suites run on
Geng's test framework, no manifest or lock names a standard package by
its old identifier, imports name what they use, and the sources are
formatted with `geng fmt`'s list rule (29 blank lines above comments in
lists, nothing else). `purittyVersion` says `0.4.1`, and the site's
front page and roadmap say so. The checks are RL12's.

Measured, 2026-12-08, from `2f759b2` with the version bumped: the unit
gate passed 21 of 21 runs (1,456 s); `puppet.py --all`, against an
`app/puritty-noble` built that morning, passed every tmux release from
2.7 to 3.8, 24 of them (3.7 with 47 of 47 steps, its broken
`break-pane` left out), in 1,440 s; `puppet-trials.py` passed 138 of 138
trials in 2,269 s.

Gilbert then pushed, logged into SimplySign on beelink1, and said "once
it's all built you can upload the release to GitHub". `scripts/prerelease.sh
--sign 0.4.1`, from `91f3a06`, built all six targets with their smoke runs
in 1,312 s, and the two `.deb`s installed with apt. puritty.exe was signed
before the zip and the MSI were made, and the MSI after, each checked
against the file sent; WiX gave only ICE61 and ICE69. The release was made
with `gh release create` without `--draft` and is GitHub's latest, with
ten files, and each of the nine it lists, downloaded back, matched
`SHA256SUMS`.

## RL19 · 0.5.0 (2026-12-12)

Gilbert, 2026-12-12: "go ahead and build and release puritty 0.5.0;
update the new CHANGELOG too". 0.5.0 adds a key to the ssh agent from the
passphrase box, by C (`saved-secrets.md` PW12), a volume for the bell and
key sounds (`sounds.md` SN12), and hiding PuTTY's sessions from the host
list (`settings-gui.md` SG39). Under `tmux -CC`, copy mode and a
scrolled-back pane hold still (TM176, TM178), `prefix ;` typed quickly
changes panes, a pane continued after a pause is captured again
(`tmux-checks.md` TK19.6), and a floating pane is made from the tab bar.
Saved windows are restored more safely (`tla.md` TL13–TL16), and the
client takes P-384 host keys (SC50). `CHANGELOG.md`'s Unreleased section
is under 0.5.0's heading, `purittyVersion` says `0.5.0`, and the site's
front page and roadmap say so. The checks are RL12's.

Measured, 2026-12-12, from `e01755b` with the version bumped: the unit
gate passed 21 of 21 runs (1,238 s); `puppet.py --all`, against an
`app/puritty-noble` built from it, passed every tmux release from 2.7 to
3.8, 24 of them (3.7 with 47 of 47 steps, its broken `break-pane` left
out); `puppet-trials.py` on RL6's six releases (`-v` once for each)
passed 138 of 138 trials.

The first `scripts/prerelease.sh --sign 0.5.0` stopped at signing:
SimplySign Desktop was running on beelink1 but not logged in ("No
certificates were found"). Gilbert then logged in, pushed, and said
"continue the deployment". From `fc1c8161` it built all six targets with
their ten smoke runs, each ending by itself, and the two `.deb`s
installed with apt. puritty.exe was signed before the zip and the MSI
were made, and the MSI after, each checked against the file sent; WiX
gave only ICE61 and ICE69. The release was made with `gh release create`
without `--draft`, its notes the CHANGELOG's 0.5.0 section, and is
GitHub's latest, with ten files, each of the nine `SHA256SUMS` lists,
downloaded back, matching it.

## RL20 · 0.5.1 (2026-12-13)

Gilbert, 2026-12-13: "i actually want to issue a 0.5.1 release of
puritty for this", the tab click under `tmux -CC` that waited behind a
pane's fast output on his VDI desktop (`ssh-client.md` SC51), which he
will test from the released MSI. 0.5.1 is a fix release. The session's
output goes to the window in pieces it can take (SC51), output held when
the link fails is told before the failure (SC52), and `prefix ←` then
`prefix →` typed quickly both move the focus (TM180). The rest is tests:
TLA+ models of the session's output and of its channels (`tla.md` TL17,
TL18) and explorers for each (SC53, SC54). `CHANGELOG.md`'s Unreleased
section is under 0.5.1's heading, `purittyVersion` says `0.5.1`, and the
site's front page and roadmap say so. The checks are RL12's.

Measured, 2026-12-13, from `343fc88` with the version bumped: the unit
gate passed 20 of 21 runs and the 21st, app's on Linux, when run again
from puritty's devbox, which `app/tests/native/run.sh` needs for
FreeType's pkg-config file; `puppet.py --all`, against an
`app/puritty-noble` built from it, passed every tmux release from 2.7 to
3.8, 24 of them (3.7 with its broken `break-pane` left out), in 1,466 s;
`puppet-trials.py` on RL6's six releases passed 138 of 138 trials in
2,288 s.

The tmux builds the puppet runs had been reduced to five on this machine
(`~/.cache/puritty/tmux/build`), so the first `puppet.py --all` stopped
at 2.8 and the trials found no 3.2. `app/tests/tmux-versions/releases.sh`
built the rest, each tarball held to `sources.tsv`. It also wrote the
`corpus/tmux` dumps again, which differed from those in git (the key
lists another script writes removed, some answers changed); they were put
back from git, and that difference is not looked into here.

Gilbert then pushed, and said "go ahead and build and release 0.5.1".
The first `scripts/prerelease.sh --sign 0.5.1` stopped at signing, as
0.5.0's had: SimplySign Desktop on beelink1 was no longer logged in, its
session having lapsed during the puppet's runs. Gilbert logged in again.
A run after that stopped at once on the first run's `dist/0.5.1`, which
held only its stage and was removed. From `215b6ad` the next built all
six targets with their ten smoke runs, each ending by itself, and the
two `.deb`s installed with apt, in 1,692 s. puritty.exe was signed
before the zip and the MSI were made, and the MSI after, each checked
against the file sent; WiX gave only ICE61 and ICE69. `notes.md`'s
"What's in it" is the CHANGELOG's 0.5.1 section. The first `gh release
create` was refused (HTTP 403, a token without access to releases);
Gilbert fixed the token. The release was made without `--draft` and is
GitHub's latest, with ten files, each of the nine `SHA256SUMS` lists,
downloaded back, matching it.

Gilbert, 2026-12-13, after the release: "with this tarball I checked the
puritty fix for handling keystroke while a long "tar zxvf" output stream
is scrolling by, and the fix works". On his VDI desktop, the case SC51
began with, a key typed during `tar zxvf`'s output is no longer held
behind it.

## RL21 · 0.6.0 (2026-12-28)

What is new is in `CHANGELOG.md`: three icons (`puritty`, `puritty ssh`,
`puritty SFTP`), in the MSI and the `.deb`s and, for the zip and the
`.tar.gz`s, by a script each now carries; a choice of shell on Windows;
SFTP from the menu and the command line; links found in the text, and
shown under the pointer (`claude-code.md` CL14).

Gilbert tried three signed previews for Windows on another computer first,
`preview-0.6.0`, `b` and `c`; what he found in the first two was changed in
the next (the file view's ×, the title bar's menu, FT68; customize-mode's
headings, TM182). Of the third, 2026-12-28: "it works on the laptop; go
ahead and release 0.6.0". The previews' MSIs all have the version 0.6.0,
as the release's has, so one of them is uninstalled before the release is
installed; installing over one was not tried.

He also saw that the end of the site's front page still said 0.4.0. It and
the line at the top say 0.6.0 now, and `scripts/prerelease.sh` refuses a
release while the front page or the roadmap names any other version (1.0.0,
the roadmap's last, aside).

Measured from `7c6dbe60`, whose program is the release's: the unit gate
passed 21 of 21 runs in 1,143 s; `puppet.py --all` every tmux release from
2.7 to 3.8, 24 of them (3.7 with its broken `break-pane` left out); and
`puppet-trials.py` on RL6's six releases 138 of 138 trials.

From `d889c76`, `scripts/prerelease.sh --sign 0.6.0` built all six targets
in 979 s, puritty.exe and the MSI signed. `main` was pushed once they were
built, so that the site did not name a release that could not be
downloaded yet. The release is GitHub's latest, with ten files: each of
the nine `SHA256SUMS` lists, downloaded back, matched it, both signatures
were valid on beelink1, and the site's front page and roadmap said 0.6.0.
