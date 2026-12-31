# File transfer over the tab's connection: a survey before the design

Gilbert, 2026-11-19: "do a survey of different sftp apps and ssh terminals
that provide sftp (so, putty, mobaxterm, even ChromeOS's "Terminal", and
maybe file transfer software like filezilla etc); I do want to provide sftp
functionality with our ssh client; it's very useful when running puritty on
windows and connecting to a remote host. In addition to the drag-and-drop
into the terminal (perhaps opening a file UI), general SFTP functionality
should be provided. I'm undecided on the UX/UI. What positive & negative
feedback do people write about online about this topic?"

This is the survey; nothing is built. `feature-plan.md` §9 (a file dropped
on the window, uploaded to a folder the user chooses) is the piece already
asked for, and §8 (a screenshot pasted as a remote path) shares its second
channel. The sources are four sets of notes in
`research/research_notes/SFTP survey/`, each claim there with its link:

- `ssh_clients.md`: MobaXterm, Termius, SecureCRT/SecureFX, Xshell/Xftp,
  Bitvise, Tabby, WindTerm, electerm, Royal TS, Remote Desktop Manager,
  XPipe, Solar-PuTTY, PuTTY, Warp, iTerm2 and Windows Terminal.
- `file_transfer_apps.md`: WinSCP, FileZilla, Cyberduck, Mountain Duck,
  Transmit, ForkLift, Commander One, Total Commander, Far's NetBox,
  VS Code Remote-SSH, JetBrains' Remote Host, SSHFS-Win, rclone and
  SFTP Drive.
- `os_and_inband.md`: ChromeOS Terminal and Secure Shell, GNOME Files,
  Dolphin, Finder, Explorer, ZMODEM, trzsz/tssh, iTerm2's `it2ul`/`it2dl`,
  kitty's `transfer` and `dnd`, and what terminals do with a dropped file.
- `pain_points_and_requests.md`: the same material by theme rather than by
  program.

**What the sources are.** Reddit was out of reach: the search and fetch
tools both refuse reddit.com. G2 and Capterra pages mostly answered 403, and
Stack Exchange pages would not fetch, so those claims come through search
summaries or mirrors and the notes mark them. The user voice is therefore
Hacker News, GitHub issues, the vendors' forums and trackers (WinSCP's
forum and FileZilla's and Cyberduck's trackers most of all), university
help pages, and some review sites. This is signal, not a count. Where FT1
says "many", several independent sources say it; "one" means one.

## FT1 · What users say, ranked

**1. Logging in twice is the most widespread complaint.** A file panel that
opens its own SSH connection asks for the password and second factor
again. MobaXterm's sidebar does it on login. Alliance Canada's MFA page says
"each time you navigate to a different folder on the left pane, another
transaction requiring MFA is started", sometimes in "hidden MFA-Duo
windows". FileZilla asks per transfer and Cyberduck per file. University
help pages at Alliance Canada, Hawaii, NeSI, Kennesaw and Oakland exist to
tell users to turn the panel off. Clients that read only part of
`~/.ssh/config` also lose jump hosts and agents: WinSCP, Cyberduck,
iTerm2's scp, and Royal TS. The fix people name is one login with SFTP as
another channel on it. SecureCRT advertises its SFTP tab as working
"without having to re-authenticate", and Remote Desktop Manager moved SFTP
onto the terminal's connection in 2023 because Azure Bastion allows one.
On Linux and macOS, OpenSSH's ControlMaster does the same; Windows'
OpenSSH has nothing like it. Many sources.

**2. MobaXterm's sidebar is the model everyone asks for.** The browser opens
by itself on login and "follows" the shell's directory. "Integration with
sftp browser and follow terminal path saved me many hours" (HN). A DEV
guide calls it MobaXterm's "killer feature", and it appears in nearly every
"why I use MobaXterm" thread. Royal TS users ask for it by name; Tabby,
electerm, Xshell and WindTerm users asked, and electerm and WindTerm built
it. Users also ask that the panel live in the terminal's tab, not a window
of its own: Royal TS, Xftp, SecureFX and Bitvise open one, and users put up
with it. Many sources.

**3. Following the directory is fragile, everywhere.** MobaXterm labels it
"experimental". It breaks after `su` and `sudo su`, under byobu or tmux,
after several ssh hops, when a startup file prints something, on old
Unixes, and when the sidebar was on another tab during the `cd`. Xshell
reads the directory from the window title and fails when the title says
`~`. Tabby opens at `/` until you press a button. PuTTY's author calls
uploading into the shell's directory "mayhem" and "not feasible": the
terminal cannot know it without the shell's help. OSC 7 is the modern
help, but it needs `allow-passthrough` in tmux and carries no user name, so
after `sudo su` it gives the right path for the wrong user. Several threads
each, always the same three cases: a user switch, a multiplexer, a nested
ssh.

**4. Files only root can write are the most-asked "how do I".** SFTP runs
as the login user, and users expect the panel to follow their `sudo -i`.
The one recipe is to point the client at `sudo /usr/lib/openssh/sftp-server`
with a sudoers rule that needs no password. Only WinSCP and Xftp offer it,
users are uneasy about the rule, the path differs per distribution, and a
mistake shows only "Cannot initialize SFTP protocol". WinSCP's request
"Allow providing a password to sudo" has been open since 2014; its 2024
note calls the askpass workaround "a huge hack". FileZilla rejected sudo,
Cyberduck has open tickets, Tabby's author answered "You cannot elevate the
SSH connection itself", and VS Code needs an extension. MobaXterm later
added a "sudo su" button to its panel. What people do instead: upload to
home, then `sudo mv`. Many sources.

**5. A built-in panel is judged against WinSCP and FileZilla, and loses.**
On speed: Tabby gave one user 5.5 MB/s against FileZilla's 120 MB/s, and
Termius and Remote Desktop Manager draw the same complaint. On basics:
Tabby's most-voted SFTP issue was folders and several files at once
("If there is no folder to upload, I feel that sftp does not make much
sense"), then rename, chmod, a typed path, search and two panes. A Termius
user keeps FileZilla for SFTP. Many sources.

**6. Editing a remote file in a local editor is expected, and it fails
silently.** MobaXterm, Termius, WinSCP, electerm, Cyberduck and FileZilla
download to a temporary file and upload on save. The reported failures:
a tabbed editor hands the file to its first process and later saves go to
an older temporary copy; a disconnect "de-links" the file; the temporary
copy is deleted while open; a save is not noticed; Vim's write-by-rename
defeats a watcher; text mode rewrites line endings although SFTP itself is
always binary. Almost nobody checks that the server's copy is unchanged
before writing over it: JetBrains shows a diff, Transmit has a setting,
Mountain Duck keeps both copies with the time in the name, and the rest
overwrite. Many WinSCP threads over fifteen years; fewer elsewhere because
fewer tools do it.

**7. Overwrite prompts get no praise, only complaints.** WinSCP's dialog is
the fullest: size and time of both files, Yes, No, Cancel, Yes to all,
Newer only, New name, Append/Resume. Transmit adds "Keep both" and
separate rules for folders, with a warning on Replace and Merge. The
complaint is the reach of "apply to all": in WinSCP it covers one batch, so
with files sent one by one it asks for each; in FileZilla it lasts the
session, misses files queued later, and is reported to come back after
"always". "Only if newer" is fooled by clocks and by servers that round
times. People want one default they set once, and a "newer only" that
works. A steady trickle of tickets.

**8. Transfers belong in a queue that doesn't steal focus.** WinSCP and
FileZilla run every transfer in a background queue (Queued, Failed, Done in
FileZilla); WinSCP marks a row that needs an answer and waits rather than
pop a dialog. Cyberduck removed queuing in version 6 and users filed "When
will CyberDuck restore the ability to queue transfers?". Resume after a
dropped connection is expected (WinSCP's `.filepart`, OpenSSH's `reput`).

**9. Speed is latency and small files.** SFTP waits for answers per request;
with 32 KiB requests and one outstanding, 100 ms of latency caps a transfer
near 0.3 MB/s, and clients that keep many requests in flight go far faster
(libssh2 reported 8x from pipelining; PuTTY keeps up to 1 MiB outstanding,
`putty.md`). Many small files are slow by any SFTP client: one user's 16 GB
of small files took over 14 hours by SFTP and under 7 minutes by tar over
ssh.

**10. Dropping a file on the terminal is requested in many projects.**
Windows Terminal (discussion #17029), xterm.js, Konsole (since 2005),
PuTTY's wishlist, Tabby, Royal TS. What ships: Xshell and SecureCRT send a
dropped file by ZMODEM (Xshell: run `rz`, then drop); iTerm2 uploads it by
scp into "the directory you were in on the line where you dropped it",
with shell integration on the host; tssh runs `trz` in the shell, with a
file dialog; kitty 0.47's `kitten dnd` receives drops into its own
directory on the remote host. Each one gets the directory from the remote
side, which is FT1.3 again.

**11. Transfer inside the terminal stream is loved for one reason.** ZMODEM
(`rz`/`sz`), trzsz, iTerm2's `it2ul`/`it2dl` and kitty's `transfer` ride the
shell itself, so they work through jump hosts, nested ssh, `sudo su` and
serial lines with no second login. "It's so much easier then switching to a
local terminal to use scp" (HN); Lennart Poettering wishes terminals did
ZMODEM "so that you can ssh into some host of your choice and just type
sz". ZMODEM is the most-voted file request on Windows Terminal (#1999,
185 thumbs-up, locked as "not a high priority"); Alacritty, WezTerm and
GNOME Terminal declined it. Its failures: it breaks in tmux (tmux declined;
trzsz exists because of that), escaping errors corrupt or stall it, it is
slow, and it needs a program on the host. Its danger: the remote side can
ask the terminal for local files, so kitty asks before every transfer and
tssh warns that its auto-upload folders let "the server ... stealthily
steal all files". "A serious violation of the cleanliness and available
attack surface involved in a terminal interface" (HN).

**12. Mounting the host as a drive feels native and freezes.** ChromeOS's
Terminal mounts a host into the Files app (`chrome://flags#terminal-sftp`
since ChromeOS 109; "Mount to Files" beside a saved connection). In the
nassh source the mount is its own ssh with the `sftp` subsystem, so it logs
in again, and it belongs to a tab: "Keep this tab open. Closing this tab
will remove the mount connection from Files." It measured 0.46 MB/s on a
90 ms link, and the maintainer answered "help wanted ;)". GNOME Files and
Dolphin are two to four times slower than scp and freeze when the link
drops; SSHFS-Win and rclone slow Explorer down (thumbnails for every file,
minute-long listings), and sshfs leaves 0-byte files when it flakes out.
Transmit dropped its Finder mount in 5.6. Neither Finder nor Explorer
speaks SFTP: "It baffles me that Windows Explorer still doesn't know how
to connect to an SFTP site out of the box" (HN). Many sources.

**13. Dragging a file out to Explorer is hard.** Windows wants the data
before the drop finishes and doesn't tell the source where it landed.
WinSCP's answer is a shell extension that drags an empty dummy folder and
learns the target from a CopyHook. It works only with Explorer, stays
loaded at boot, is missing from portable and Store installs, and still
leaves empty `scpNNNNN` folders. Without it, WinSCP downloads to a temporary
folder first, can't transfer in the background, and can strand the file
if the Explorer window closes mid-copy. The non-invasive way is virtual
files (`CFSTR_FILEDESCRIPTOR` with an `IStream` per file), as in Raymond
Chen's "What a drag" series. Remote Desktop Manager had no drag to or from
Explorer until 2026.3; Termius users say it "isn't possible".

**14. Servers that refuse.** Some admins and appliances turn the SFTP
subsystem off or give a restricted shell (pfSense, F5, Data Domain);
Dropbear and OpenWrt often have no `sftp-server`, which OpenSSH 9.0's
switch of `scp` to SFTP made visible (`scp -O`). A login script that prints
breaks SFTP, the same cause as byobu breaking MobaXterm's following. People
want a fallback through the shell and an error that says why.

**15. Keyboard users want to skip the mouse.** scp is loved for its short
syntax, lftp for completing remote paths, WinSCP's Commander for its
Norton keys, and Termius is faulted for missing shortcuts. "Or better yet,
a full keyboard workflow" (HN, on drag and drop).

**16. Trust decides switches.** FileZilla's Windows installer has carried
"bundled offers" since 2013, and HN users say that is why they moved to
WinSCP ("switched to WinSCP on Windows and never looked back") or banned it
at work. Plain-text saved passwords until 2017 were the second blow. puritty
has nothing to bundle; its secrets already go through `saved-secrets.md`.

**Smaller points, each worth carrying:**

- **A transfer error must not end the session.** In Tabby, a failed SFTP
  upload "interrupts the SSH connection". On one connection, a channel's
  failure has to stay that channel's.
- **Dotfiles.** WinSCP and FileZilla hide them by default, and web-hosting
  users can't find `.htaccess`. Termius hides them too.
- **Overwrite in place.** Writing over a file keeps its owner and mode; a
  delete-and-create gives the uploader's and the umask's. An upload through
  `sudo` makes the file root's.
- **Times.** FileZilla doesn't keep modification times by default; XPipe
  users asked for it. Sync features depend on them.
- **Symlinks.** ChromeOS's mount filters them out; a WinSCP setting turned
  a symlink into a plain file. Rare and severe.
- **Logins that print.** sshd starts a subsystem through the user's shell,
  so an `echo` in `.bashrc` corrupts SFTP for every client (MobaXterm and
  pfSense reports). A client can't prevent it; it can say what it read
  instead of an SFTP version, which is what the user needs to fix it.

## FT2 · Where the files are shown: five models

**A. A dialog when needed.** A drop on the window opens a folder chooser on
the remote host; nothing else is on screen until then. `feature-plan.md`
§9 is this. iTerm2 and tssh are close (tssh opens a dialog when no folder
is configured). Nobody complains about it, because few ship it; it doesn't
answer "general SFTP".

**B. A panel in the tab.** MobaXterm, WindTerm's filer, electerm, Tabby,
Remote Desktop Manager. The most asked for (FT1.2), and the one users
leave other programs for. It costs width beside the terminal, which changes
the terminal's columns when it opens, and it is a whole file manager to
build.

**C. A file tab.** SecureCRT's "Connect SFTP Tab" (on the same connection)
and Termius (one click between a host's terminal and its SFTP). In
puritty, a tab in the tab bar whose page is a file list of the same host,
over the same connection, opened from the terminal tab. Full width, so two
panes (local and remote) fit, as WinSCP's Commander does, which WinSCP's
author says 97% of its users choose. The terminal keeps its size. Less
discoverable than a panel and needs a key or a click to go between them.

**D. A separate window or program.** Xftp, SecureFX, Bitvise, Royal TS,
Cyberduck. Tolerated; users ask for it to be inside the tab instead
(Xshell's "Combine xshell + xftp tabs", Royal TS's "within the terminal
connection").

**E. A mount in the system's file manager.** ChromeOS, GNOME Files,
Dolphin, SSHFS-Win, Mountain Duck. Native, and the slowest and the most
prone to freezing (FT1.12). On Windows it needs a file-system driver
(WinFsp) or a cloud-files provider, which is a large dependency for one
feature.

Not a model of its own but beside any of them: **commands typed in the
session** (FT1.15). `put` and `get` in the shell, the files moved over
puritty's channel; see FT4.

## FT3 · What puritty has that the others don't

- **One connection, already authenticated.** On the built-in client, SFTP
  is another channel on the tab's connection: no second password, no second
  factor, through the same jump hosts (`ssh-client.md` SC21), with the same
  agent. That removes FT1.1, the most widespread complaint, and it is the
  feature HPC users can't get from MobaXterm. On Linux with OpenSSH as the
  client, `ControlMaster` on a socket of puritty's does the same
  (`feature-plan.md` §9). The cost is one connection's limits: OpenSSH's
  `MaxSessions` (10 by default) caps the channels, and a slow upload shares
  the pipe with the typing (window sizes and how the loop schedules the two
  are to be measured).
- **Its own prompt box** (SC23) can ask a sudo password over the screen, so
  "as root" can be offered without a sudoers rule (FT4, question 4).
- **tmux control mode knows each pane's directory.** In a `tmux -CC` tab,
  `#{pane_current_path}` is read by tmux on the host from the pane's
  foreground process (`/proc` on Linux), so it needs no shell hook and is
  not broken by byobu or a noisy `.bashrc`. puritty already uses the format
  (the pane lines in `TmuxMode.geng`'s `infoLines`). After `sudo su`, tmux,
  running as the user, may not be allowed to read a root process's
  directory, and after a nested ssh the path is the ssh program's own
  directory on the outer host. Neither is measured yet.
- **The shell's own directory, without tmux, needs the shell's help.**
  puritty doesn't read OSC 7 yet (`tmux.md`'s table: "build first";
  `tabs.md` reads `/proc` for local tabs only). OSC 7's hostname field
  tells a nested ssh apart (the directory belongs to another host); it does
  not tell a `sudo su` apart.

## FT4 · Options for puritty

**The drop (§9), with what the survey adds.** The dialog opens at the
directory the tab knows (tmux's pane path, else OSC 7 when its host is the
tab's host, else home) and *shows where that came from* ("the shell's
folder" or "home"), since FT1.3 says it will sometimes be wrong. The
dialog is the guard: puritty never uploads into a guessed folder without
the user seeing it. This answers PuTTY's "mayhem" objection by not
trusting the guess.

**Uploading and downloading.** Requests pipelined from the start (FT1.9);
several files and folders as the normal case, not a later one (FT1.5);
bytes as they are, never a text mode (FT1.6); write to a temporary name in
the same folder and rename at the end, so a broken transfer leaves no half
file, falling back to writing in place where rename is refused; an existing
file overwritten in place so it keeps its owner and mode (FT1 smaller
points); the modification time kept.

**Conflicts.** One question per batch with the scope said in words ("3 of
the 12 files are already there"), size and time of both sides, and
Replace, Keep both (`name (2).ext`), Skip, and "Replace if newer"; a
default per direction in the settings. Never a silent overwrite (§9
already says so).

**Progress.** In the tab (a line or a bar over the terminal's bottom edge,
or the tab title's progress, as OSC 9;4 does for programs), with cancel;
a question that needs an answer waits in the transfer list rather than
taking the keyboard from the shell (FT1.8).

**General SFTP.** Two shapes, from FT2:

- **B, the panel.** What users ask for by name. Follows the directory
  where puritty knows it, with a "go to the shell's folder" key where it
  doesn't. Remote only, as MobaXterm's is.
- **C, the file tab.** Full width, local and remote side by side, keyboard
  first (arrows, Enter, F5 copy and the Commander keys, a typed path with
  completion). Same connection. The terminal's size never changes.

**Commands in the shell, for keyboard users.** A small program on the host
(or a shell function) prints a request in an escape sequence: "get this
path", "put into this folder". Only the *request* travels in the stream; the
data goes over puritty's SFTP channel, at SFTP's speed, and the request
carries the directory it was typed in, so FT1.3 is answered exactly. The
remote side can only *ask*: a get always ends in puritty's save dialog,
a put always in puritty's file picker, so a host can neither read a local
file nor write one without the user choosing it (FT1.11's danger). Its
hostname is checked against the tab's host; a request from a nested ssh is
refused with a message, since the file is on another machine. This is
iTerm2's `it2ul`/`it2dl` shape with the bytes moved off the terminal
stream. It needs something installed on the host, as every in-band scheme
does.

**Remote edit.** Download to a folder of puritty's, open in the user's
editor, upload on each change seen, *after checking the server's copy has
not changed since* (size and time; ask if it has), and show each upload's
result in the tab ("saved to host at 14:02", or the error). Watch the
folder, not the file, so Vim's rename-on-write and tabbed editors are
seen (FT1.6). This is the feature most likely to lose someone's work, so
it should come after the rest.

**As root** (ruled out, FT6). An `exec` channel running `sudo -S -p '' <sftp-server>`, with
the password from puritty's box written first to its standard input, then
SFTP over the rest. The server's path is read from `/etc/ssh/sshd_config`'s
`Subsystem` line where it is readable, else the distributions' known
paths. Untested: whether sudo reads the password without a terminal on the
hosts Gilbert uses (`requiretty`), and what a sudo that wants a second
factor does. The panel or tab shows that it is root's view, in color.

**When SFTP is refused.** For an upload, an `exec` channel writing standard
input to the file (`cat > path`), as §8 already plans for screenshots; for
a listing, `ls`. The message says SFTP was refused and that the fallback is
in use.

**Drag out.** Windows: virtual files (`CFSTR_FILEDESCRIPTOR` and
`CFSTR_FILECONTENTS` with an `IStream`), never a shell extension. X11:
XDND with the direct-save protocol (XDS), which lets the drop target name
the folder. Both are new code in `win32` and `x11`.

**Not for puritty, with reasons.** A mount in the system's file manager
(E): the slowest and least reliable model in the survey, and a driver
dependency on Windows. A window of its own (D): what users ask to be rid
of. ZMODEM: breaks in tmux, which puritty's users run, slow, and the
remote side drives it; trzsz fixes tmux but keeps the rest. Each could be
revisited if asked for.

## FT5 · Questions for Gilbert, with leanings

1. **The panel (B) or the file tab (C) for general SFTP?** Leaning: **C
   first**, the file tab on the same connection, local and remote side by
   side, keyboard first. It never changes the terminal's size, it has room
   for two panes, and it is one view to build rather than a panel that
   must also be narrow. A panel can come later as a second way to show the
   same view. Against the leaning: B is what MobaXterm users name, and
   following the directory is most useful when the files are beside the
   prompt.
2. **The order.** Leaning: the second channel and an SFTP client with
   pipelining; the §9 drop and its dialog; uploads and downloads with
   conflicts and progress; the file tab; the shell commands; as root;
   drag-out; remote edit last.
3. **Following the directory.** Leaning: from `tmux -CC`'s pane path first
   (no shell setup; its `sudo su` and nested-ssh cases measured first), then
   OSC 7 (which means building
   it in the core), with a key for "go to the shell's folder" and the
   source shown. Never following silently into a directory on another host.
4. **As root.** Leaning: offer it, through `sudo -S` on its own channel
   with the password asked in puritty's box, after measuring it on the
   hosts you use. Not a sudoers rule, which is what users are uneasy
   about.
5. **The shell commands** (`get`/`put` printed as a request, data over
   SFTP). Leaning: yes, after the file tab, because it is the only way the
   directory is known exactly and the keyboard way to move files. It needs
   a name and a program or function on the host.
6. **§9's open questions, with the survey's answers:** the dialog is
   puritty's own, drawn as SC23's box is (a platform dialog can't show a
   remote host's folders); a drop in a local tab pastes the path, as every
   terminal does; after an upload the path is not pasted unless asked (a
   key, or a setting), since the shell may be in the middle of a command;
   §8's screenshot keeps its fixed folder (it is pasted, so where it goes
   matters less); a server with SFTP off falls back to `exec` with a
   message (FT1.14).
7. **The local side on Linux.** The file tab's local pane, and the drop's
   source, read through `os`. Leaning: the same view on both systems; no
   GTK or Explorer dialogs.

## FT6 · Gilbert's answers (2026-11-19)

The survey above is left as written; this section and those after it say
what was decided.

**No root.** "I don't care to support editing as root. Let's rule that
out too." FT4's "As root", FT3's note on the prompt box and FT5 question 4
are dropped. The SFTP session is the login user's, always. A file the user
can't write is an error with the server's text, and the answer is theirs
(upload to home, then `sudo mv` in the shell), as FT1.4 found most people do
anyway.

**Each tmux pane is its own drop target.** In a `tmux -CC` tab, a file
dropped on a pane goes to that pane's directory, read from tmux
(`#{pane_current_path}`, FT3) at the moment of the drop, not cached. So
dropping on the left pane and on the right pane can send files to two
different folders on the host, as the user sees them in the two shells.

- The pane under the pointer is the target, not the active pane. The pane
  is marked while the drag is over it (a frame or a tint), with the
  directory it will go to written in the mark, so the user knows where the
  file is going before letting go. This is the answer to FT1.3's
  fragility: the guess is shown, not trusted.
- When the directory can't be written (permission denied, a full disk, a
  read-only file system, the directory gone), the error says which and
  why, from the server's status, and offers the folder chooser (§9's
  dialog) opened at that directory, so the user picks another and the
  upload goes on. Cancel leaves nothing on the host.
- When tmux can't say (an empty path, a pane whose process isn't readable,
  the cases FT3 leaves to measure), the drop opens the chooser, as a tab
  without tmux does.
- A name already there is FT4's conflict question, before anything is
  written.

**A progress bar for large copies.** Shown when a transfer is not done
within a short time (a second, to be tuned), so a small file doesn't
flash one. It sits over the target pane or tab: the file name, bytes done
and the total, the rate, the time left, and a cancel. Several files show
one bar for the batch with "3 of 12". A transfer keeps going if the user
switches tabs, and the tab's title marks it.

## FT7 · "Writing through the shell": what the fallback is

A server can refuse the `sftp` subsystem (FT1.14): an admin turned it off,
an appliance's restricted shell, a Dropbear without `sftp-server`. The
connection still runs commands. The fallback opens an `exec` channel, the
same kind `ssh host command` uses, running

    cat > '/the/chosen/dir/name.part' && mv '/the/chosen/dir/name.part' '/the/chosen/dir/name'

and sends the file's bytes as that command's standard input, then closes
it; the exit status says whether it worked. Nothing is installed on the
host. It needs a POSIX shell, `cat` and `mv`, which a restricted shell may
not give either; then the upload fails with the server's words.

What it can't do as well as SFTP: the folder chooser has to list
directories by running `ls` and reading its output (fragile with odd
names; `find -print0` or `ls -b` help), the conflict question needs a
`test -e` first, a broken upload can't be resumed, and the names must be
quoted for the remote shell (single quotes, with `'` written `'\''`). The
§8 screenshot paste already plans this channel.

The leaning: keep it for uploads only (the drop, and §8), with the message
"SFTP is turned off on this host; uploading through the shell". The file
tab needs SFTP and says so.

## FT8 · Editing a remote file in a local program: expanded

**What it is.** In a file list (the file tab, or a "get" from the shell),
the user opens a remote file. puritty downloads it to a folder of its own
on the local machine, opens it in a local program, and watches the copy.
Each time the program saves, puritty uploads the copy back to where it came
from. To the user it is "edit that file on the server in Notepad++, or
VS Code, or GIMP", with no download and upload steps by hand. MobaXterm,
WinSCP, Termius, Cyberduck, FileZilla and electerm all do it (FT1.6).

**All file types?** The mechanism doesn't care about the type: it moves
bytes and watches for a save. What decides is the program that opens it.

- **Which program.** The default is the system's choice for the extension
  (Windows' file association, `ShellExecute`'s "open"; on Linux
  `xdg-open`), so an image opens in the image editor and a `.conf` in the
  text editor. The others let the user change it per pattern: WinSCP's
  editor list by file mask, Termius remembering the app per type,
  Cyberduck's "Edit With". A file with no extension, common on Unix hosts
  (`Makefile`, `hosts`, `crontab` files), has no association on Windows,
  so a default editor for those is needed; a setting naming a program,
  and patterns mapped to programs, would be the `config.toml` shape.
- **Text files** are the main case and the risky one: the program must
  write the bytes back as they were. puritty never converts anything (no
  text mode, FT1.6), but the editor can: some editors change LF to CRLF
  or add a byte-order mark on save (general knowledge, not measured).
  That is the editor's setting, and the upload carries whatever it wrote;
  puritty could warn when a file that had only LF comes back with CRLF.
- **Binary files** (images, office documents, PDFs, archives) work when the
  program saves to the same path. Office programs write a lock file
  (`~$name.docx`) beside the file and save through a temporary file and a
  rename; image editors often save under a new name or a new format
  ("Export"), which leaves the watched file unchanged. So for these, the
  upload follows the file that was opened, and a save under another name
  isn't uploaded (said in the tab, not silent).
- **Programs that open nothing but view** (a PDF reader, an image viewer)
  are fine: nothing is saved, nothing is uploaded.
- **Large files** download whole before the program opens; a progress bar
  as in FT6. Editing a 2 GB log this way is the wrong tool, and puritty
  can ask before downloading above a size.

**The failures the survey found, and what each needs** (FT1.6):

1. *The program saves by writing a new file and renaming it* (Vim, many
   editors, Office). A watch on the file sees the old one vanish. puritty
   watches the folder, one folder per opened file, and takes any write or
   rename to the file's name as a save.
2. *A tabbed editor* (Notepad++, VS Code) hands the file to the process
   already running and the process puritty started exits at once. So
   puritty can't use "the program closed" to mean "editing is done". The
   watch lasts until the user closes it in puritty (a list of open edits in
   the tab, each with a close), or until the tab closes.
3. *A save not noticed, or uploaded and failed* (permission denied, the
   connection gone). Each upload's result shows in the tab: "saved to
   host at 14:02", or the error, in the open-edits list and as a short note
   over the terminal. Never silent.
4. *The file changed on the server since it was opened* (someone else, a
   program, the user in the shell). Before each upload puritty compares the
   server's size and modification time with what it downloaded; if they
   differ, it asks: replace the server's copy, keep both (upload beside it
   with a name), or don't upload. Only JetBrains and Transmit check this
   among the programs surveyed.
5. *The connection drops while editing.* The local copy stays, marked
   "not uploaded"; when the tab reconnects, puritty offers to upload it
   (after check 4). The copy is never deleted while it has unsent changes.
6. *Two edits of the same file.* Opening a file that is already open
   switches to the existing edit rather than downloading a second copy.

**Where the copies live.** A folder of puritty's per host and path
(`%LOCALAPPDATA%\puritty\edit\…`, `~/.cache/puritty/edit/…`), the file
keeping its own name so the program's title and its type are right.
Removed when the edit is closed and uploaded, kept otherwise.

**Questions for Gilbert, with leanings:**

1. Whether to have this at all, now that it has been described. Leaning:
   yes, after the file tab, and last of the file features, since it is the
   one that can lose someone's work.
2. The program: the system's association by default, a `config.toml`
   table of patterns to programs, and a default editor for files with no
   extension. Leaning: yes, all three.
3. Office documents and image editors: allowed, with "a save under another
   name is not uploaded" said when it happens. Leaning: allowed; refusing
   by type would be a list to keep up.
4. The line-ending warning when LF comes back as CRLF. Leaning: yes, as a
   note, never a conversion.

## FT9 · Gilbert's answers on remote edit (2026-11-19)

"I agree to all 4 leanings" (FT8's questions):

1. **Remote edit is in**, after the file tab and last of the file
   features.
2. **The program**: the system's association by default, a `config.toml`
   table of patterns to programs, and a default editor for files with no
   extension.
3. **Office documents and image editors allowed**; a save under another
   name is not uploaded, and puritty says so when it happens.
4. **The line-ending note**: when a file that had only LF comes back with
   CRLF or a byte-order mark, a note says so; puritty never converts.

## FT10 · The plan (2026-11-19)

The steps, in order. Gilbert: the screenshot paste (`feature-plan.md` §8,
`image-paste.md`) comes before SFTP. Each step gets its own section here
with what was measured, gate cases (the hosts gate against the local sshd,
the paste gate, beelink1 for Windows), and a commit of its own. The user
guide, `docs/user/file-transfer.md`, begins with step 2.

0. **Measure what the surveys left open.** `#{pane_current_path}` after
   `sudo su` and after a nested ssh (nene, the RHEL8 hosts); the clipboard
   formats the Snipping Tool and Print Screen leave (beelink1); one
   channel's throughput against `sftp-server`, locally and to gmktec7; the
   typing latency while a large upload shares the connection.
1. **Several channels on one connection** (`packages/ssh`):
   `Ssh.Connection`'s `ourChannel` is a constant today. A table of
   channels, each with its window, events tagged by channel, `session`,
   `exec` and `subsystem` opens; one channel's failure closes that channel
   only (Tabby's lesson, FT1). Tested against the local sshd, the scripted
   server and the fuzzer.
2. **The screenshot paste.** The clipboard's image (Windows' `PNG` as it
   is, a `CF_DIB` encoded with zlib in C; X11's `image/png`); the upload on
   an `exec` channel (`cat > name.part && mv`); the absolute path pasted,
   bracketed; the setting, on by default; local tabs as IP6 says.
   Checked with Claude Code over ssh, in tmux and in `tmux -CC`, on
   beelink1.
3. **An SFTP client** (`Ssh.Sftp`, pure): version 3 and `posix-rename`,
   pipelined. Replayed, fuzzed, measured against OpenSSH's `sftp`.
4. **The transfer engine**: the queue, `.part` and rename, overwrite in
   place, times kept, the conflict question, the progress bar, the `exec`
   fallback (FT7).
5. **The drop** (§9, FT6): XDND and `IDropTarget`; the pane under the
   pointer marked with its directory in `tmux -CC`; the chooser
   (`Dialog.geng`) otherwise and on a write error; a path pasted in a local
   tab. **OSC 7 in the core** (Gilbert: in step 5; "it may not help me,
   but it could help other users"): the shell's directory and host for a
   tab without `tmux -CC`, where the shell prints it; its host checked
   against the tab's, a nested ssh's ignored; `tmux.md`'s `osc7` row then
   answered.
6. **The file tab** (FT5 question 1).
7. **`get` and `put` typed in the shell** (FT4).
8. **Drag out**: virtual files on Windows, XDS on X11.
9. **Remote edit** (FT8, FT9).

The OpenSSH-client tabs on Linux get the same through `ControlMaster`
after step 4.

## FT11 · Step 0, measured (2026-11-19)

**tmux's directory for a pane** (tmux 3.4 on nene, a tmux of its own
socket, `bash --norc`). `#{pane_current_path}` after `cd /usr/share` was
`/usr/share`, without any shell setup. The rest:

- *A root process in front.* tmux 3.4's `osdep_get_cwd` (osdep-linux.c)
  reads `/proc/<foreground process group>/cwd`, and when that fails,
  `/proc/<session leader>/cwd`, the user's own shell. A user can't read a
  root process's `cwd` (`readlink /proc/<root sshd>/cwd` failed on nene).
  So after `sudo su` and `cd /etc`, tmux says the directory where `sudo
  su` was typed, and nothing tells it apart from a true answer. Measured
  with a stand-in, since there's no sudo here or on gmktec7: `cd /tmp;
  su` waiting at its password prompt (root, `S+`) gave `/tmp` and
  `pane_current_command` `su`.
- *A nested ssh.* `cd /var; ssh gmktec7`, then `cd /etc` there: `/var`,
  the local `ssh` process's directory, with `pane_current_command` `ssh`.
- *OSC 7 is kept by tmux.* A shell on gmktec7 printing `ESC ] 7 ;
  file://gmktec7/usr/lib` set the pane's `#{pane_path}` to that URL, host
  included, with no `allow-passthrough`. So a `tmux -CC` tab can ask for
  both: `pane_current_path` (no setup, but blind to a user switch and a
  nested ssh) and `pane_path` (the shell's own word and its host, where
  the shell prints OSC 7).

What it means for step 5: the destination marked on a pane is
`pane_current_path` when `pane_current_command` is not `ssh`, `su`,
`sudo` or another program known to change host or user; `pane_path`
when its host is the tab's; else the folder chooser. A root shell's
directory is never offered without OSC 7, since tmux can't read it.

**Windows' clipboard after each kind of screenshot** (beelink1, Windows
11, a 4K screen; formats listed with `EnumClipboardFormats` from a script
in the desktop session, `clipfmt.ps1`):

| Taken with | Formats | Sizes |
|---|---|---|
| Alt+Print Screen (the active window) | `CF_BITMAP`, `CF_DIB`, `CF_DIBV5` | DIB 1.1 MB |
| Win+Print Screen (the whole screen, also saved to `Pictures\Screenshots`) | `CF_BITMAP`, `CF_DIB`, `CF_DIBV5` | DIB 33.2 MB (3840×2160×4); the saved PNG 22.9 MB |
| Snipping Tool, Win+Shift+S (Gilbert) | `PNG`, `CF_DIB`, `CF_DIBV5`, `CF_BITMAP`, `DataObject`, `Ole Private Data`, `CanUploadToCloudClipboard`, `CanIncludeInClipboardHistory` | PNG 49.9 KB, DIB 279 KB |

So the Snipping Tool's `PNG` goes up as it is, and the two Print Screen
keys leave only bitmaps, which step 2 encodes. A whole 4K screen is a
33 MB bitmap: the encoder's speed matters, and the upload is tens of MB,
so step 2 shows a progress bar for it as FT6 says.

**OpenSSH's `sftp` to gmktec7** (3.8 ms round trip, a 256 MiB file of
random bytes; `-R` is the requests in flight):

| | `-R 64` | `-R 16` | `-R 4` | `-R 1` |
|---|---|---|---|---|
| upload | 41.5 MB/s | 41.4 | 41.0 | 37.4 |
| download | 92.2 MB/s | | | 39.2 |

Uploads stop at about 41 MB/s whatever `-R` is, so something on the
path limits them, not round trips; downloads gain 2.4 times from
requests in flight. These are the numbers step 3 is held to. puritty's
own channel has no tool to measure it yet; step 1 adds one.

**Typing while a file goes up** (echo round trips of 2 bytes through
`cat` on a session channel, every 50 ms, while `sftp` uploads the same
file):

| | idle | during the upload |
|---|---|---|
| the upload on the same connection (`ControlMaster`) | 3.7 ms median | 42.9 ms median, p90 56.6, max 69.3 |
| the upload on a connection of its own | 3.7 ms | 17.2 ms median, p90 26.6, max 39.1 |

The busy link alone adds about 13 ms; sharing the connection adds about
26 ms more, the keystrokes waiting behind the file's bytes in OpenSSH's
buffers. puritty schedules its own channels, so step 1 sends a session
channel's bytes ahead of queued file data and keeps little file data
queued unsent; the same table, for puritty, is step 1's check.

**A `ControlPath` must be short.** A socket path under the scratchpad
failed: "too long for Unix domain socket" (Linux allows 108 bytes, and
OpenSSH adds a random suffix while it makes the socket). puritty's own
socket for its OpenSSH tabs goes under `$XDG_RUNTIME_DIR` with a short
name.

The plain Print Screen key on beelink1 (Gilbert): it opens Windows 11's
full-screen overlay for choosing an area, the one Win+Shift+S opens (the
Snipping Tool's screen capture, by the setting "Use the Print screen key
to open screen capture"), so a snip taken that way should leave the same
formats as the Snipping Tool row; he closed it without taking one, so
that is inferred, not listed. Alt+Print Screen and Win+Print Screen still
copy without the overlay, as measured above. Not measured: the RHEL8
hosts, which aren't reachable from here.

## FT12 · Step 1 built: channels beside the session (2026-11-19)

**`Ssh.Connection`** holds a table of channels instead of one. Channel 0
is the session (or a jump host's `direct-tcpip`), with its API as before.
Beside it:

- `openExec COMMAND` and `openSubsystem NAME` open more `session`
  channels on the same connection, numbered from 1, and answer the
  number; `writeSide`, `sendEofSide` and `closeSide` act on one.
- A side channel's events come in the step's `side` field, each with its
  number. Its refusal, a message about it that does not read, and its end
  close that channel only; the session goes on (Tabby's failure, FT1).
- Messages are dispatched by the recipient channel in them, which the
  one-channel code read and ignored.
- The session's bytes are sent as soon as the server's window allows. A
  side channel's wait until the caller calls `pump BUDGET`, which sends
  at most that many bytes from the side channels, then their EOFs;
  `sideWaits` says whether anything could go.

**`Ssh.Session`** takes `OpenExec`, `OpenSubsystem`, `SideWrite`,
`SideEof` and `SideClose` as inputs, each naming the channel by a number
of the window's choosing (`ref`), and tells `Side { ref, event }`. Its
loop races `writable` on the socket beside the server's bytes and the
window's inputs whenever a side channel has something to send, and pumps
32 KiB each time the socket has room. The socket is set with geng-lang's
new `Os.Net.limitUnsent` (Dnene62, its `m4-puritty.md` §VA68) to keep at
most 64 KiB unsent. The app logs side notices and otherwise ignores them
until step 2 uses them.

**Measured** (`ssh-tests session --echo` to gmktec7: the session's
command writes a byte every 50 ms and times its echo, 80 of them, while a
side channel uploads 256 MiB to a reader that times itself):

| | echo during the upload | upload |
|---|---|---|
| idle (no upload) | 3.9 ms | |
| pumped 32 KiB, no unsent limit | 32.5 ms median, p90 41.9 | 49.0 MB/s |
| pumped 32 KiB, 64 KiB unsent (chosen; three runs) | **5.2, 5.7, 5.4 ms** median, p90 7.2–7.8 | 34.8, 34.5, 34.4 MB/s |
| pumped 32 KiB, 128 KiB unsent (three runs) | 16.0, 15.7, 15.6 ms | 34.9, 30.9, 33.0 MB/s |
| pumped 128 KiB, 64 KiB unsent (one run) | 14.0 ms | 48.5 MB/s |
| OpenSSH, upload on the same connection (FT11) | 42.9 ms | 41.5 MB/s (`sftp`) |
| OpenSSH, upload on its own connection (FT11) | 17.2 ms | |

The same build uploads at 383 and 387 MB/s to a local sshd, so
puritty's loop is not what costs the 30% to gmktec7; the small unsent
buffer is, on that link, whose runs vary by several MB/s. The setting
puts keys first, as puritty's priorities do; the throughput is to be
looked at again with SFTP's own numbers (step 3) and on Windows.

**Tested.** `packages/ssh/tests/sshd.py` has eight side cases against
the local sshd: an exec beside the session, two, 3 MB written and
counted, standard error, `sftp` started and ended, `sftp` refused where
the server has no `Subsystem` line, a side channel refused under
`MaxSessions 1`, and a refused subsystem followed by an exec that works;
in each the session's own command ends after them, untouched. The unit
suite adds two: a side channel's unreadable data closes only it, and its
data waits for a pump. The gate's other cases are unchanged (76 sshd, 25
scripted, the replays, fuzz, known_hosts, config). The unit suite passes
on beelink1 too.

**Left for later steps:**

- On Windows `limitUnsent` does nothing (geng-lang's register, M7):
  measure the echo during an upload on beelink1 in step 2.
- No back-pressure to the window yet: `SideWrite` is kept in memory until
  pumped, and each one copies what waits (`Bytes.flatten`). Step 2's
  files are at most tens of MB; step 4's transfer engine needs a notice
  of how much waits.
- A side channel closed before the server confirms it is not closed.

## FT13 · Step 2 built: a screenshot pasted as a file's name (2026-11-19)

`feature-plan.md` §8, with `image-paste.md` IP4's details and IP6's
answers.

**The platform asks for text or a picture in one step.** `Window.pasteOrImage`
(both platforms) pastes the clipboard's text when it has any, told by
`Pasted` events as before, and otherwise its picture as PNG, told by a new
record (14) and `PastedImage` events; `pasted` takes either.

- *X11* asks the clipboard's owner for its `TARGETS` first: any text
  target (`UTF8_STRING`, `STRING`, `TEXT`, `text/plain;charset=utf-8`)
  means text; else `image/png` is asked for and read as a paste's text
  is, INCR pieces too; an owner that won't say its targets is asked for
  text. Asking for text first and for the picture only when none came was
  the first design, and it failed the first test: `xclip` holding only
  `image/png` answers a request for `UTF8_STRING` with the PNG's bytes,
  which were pasted as text.
- *Windows*: `CF_UNICODETEXT` means text, as before. Else the
  registered `PNG` format (the Snipping Tool's, FT11) is taken as it is,
  and a bitmap alone (the Print Screen keys') is encoded by the Windows
  Imaging Component through COM, while the clipboard is open, since the
  bitmap is the clipboard's. No new library: WIC is reached with
  `CoCreateInstance`, and `ole32` was linked already.

**The app.** On the paste key, with `[clipboard] paste_images` on (the
default; a new setting, with its Korean text), `Main` asks with
`pasteOrImage`; a picture, gathered as its pieces come, is then put where
the tab's program runs (`imagePasted`):

- *A tab on the built-in client*: a side channel (FT12) runs, under `sh -c`
  so that any login shell will do,
  `umask 077; mkdir -p ~/.cache/puritty/paste; find … -mmin +1440 -exec rm
  -f {} +; f=$(mktemp …/paste.XXXXXXXX) && cat > "$f" && mv "$f" "$f.png"
  && printf "%s.png" "$f"` (`$XDG_CACHE_HOME` when set), with the picture
  as its standard input. The path it writes back is pasted, bracketed, as
  any paste, in double quotes if it has a space. Its failure, the
  session's end before it finishes, a second picture while one is on its
  way and a tab not connected are each said.
- *A local tab on Linux*: written to `Platform.pasteDirectory`,
  `$XDG_RUNTIME_DIR/puritty/paste` or `~/.cache/puritty/paste`, and its
  path pasted.
- *A local tab on Windows*: an empty bracketed paste, where the program
  asked for bracketed pastes.
- *A tab on OpenSSH's `ssh`*: refused, with why.

What happened shows in a **note** at the window's bottom right
(`Dialog.noteBar`): "Sending the picture (49 KB) to the host" while it
goes, then "Pasted the picture as …", for six seconds, or the failure in
red. The `Backend` record gained `side`, an ssh session's way to its side
channels; a pseudo terminal has none.

**Tested** (`harness/sshwindow.py`, puritty on Xvfb against the local
sshd, the clipboard owned by `xclip`, the host's command
`harness/sshwindow/paste-check.py`, which turns bracketed paste on and
reads one paste):

| case | the host received |
|---|---|
| `paste-picture` (a 971-byte PNG) | a path in `~/.cache/puritty/paste`, named `paste.*.png`, mode 0600, the picture's bytes exactly |
| `paste-text` | `hello there`, as before |
| `paste-picture-off` (`paste_images = false`) | 970 bytes that are not text: the paste asked for text, as before FT13, and `xclip` answered with the PNG, its CR LF made CR as a paste's are |

The gate's 24 other cases are unchanged (27 of 27). It finds a window
whose program set no title by its class now, as these cases' does.

**Tested on Windows by Gilbert** (2026-11-19, puritty on beelink1, pasted
into Claude Code over an ssh tab on the built-in client): Alt+Print Screen,
which leaves a bitmap that WIC turns into a PNG, and Win+Shift+S, the
Snipping Tool's PNG taken as it is. Both pasted, and Claude Code took each
as a picture. Not yet tested: the local-tab paths (Linux's file, Windows'
empty paste).

**The compiler's memory.** A build of the app after these changes was
killed under a 12 GB cap. Measured with every process the build starts
sampled every 0.2 s: it is `geng`, the fork's Haskell backend, alone, at
10.3 GB when any module changes (an 85-line one) and 16.6 GB when `Main`
does, against 1.7 GB with all cached. Most of it is a pass over the whole
program, which splitting `Main` cannot lower. Recorded in geng-lang's
register, not fixed (D761); puritty builds under 24 GB.

## FT14 · Step 3 built: an SFTP client (2026-11-19)

**`Ssh.Sftp`**, pure as the rest of `packages/ssh`: SFTP version 3 as
OpenSSH's `sftp-server` speaks it. `start` gives the `INIT`; `request`
turns a request into bytes and a number; `received` turns the channel's
bytes into events (`Ready` with the version and extensions, `Answer` by
number, `Broken` for a stream it will not read on), joining packets split
across reads and splitting those joined in one. Any number of requests may
wait at once; the caller chooses how many.

- Requests: open (for reading; for writing, made and emptied; for writing
  only if new), close, read, write, stat, lstat, fstat, setstat, fsetstat,
  opendir, readdir, remove, mkdir, rmdir, realpath and rename, which is
  `posix-rename@openssh.com` when the server offers it (it replaces a
  file already there, as `rename(2)` does) and version 3's own else.
- **Paths and names are `Bytes`**: a host's names need not be UTF-8
  (EUC-KR, the "bytes first" rule); the caller makes text of them for a
  person.
- **Sizes and offsets are `Int64`** (`Wire.uint64`, `Wire.writeUint64`,
  new), since an `Int` is 32 bits; a mode, an owner's id and the flags
  are read with `Wire.uint32Bits`, which keeps 2^31 and more as their
  bits.
- Refused: an answer before the version, a version other than 3, a
  packet longer than 16 MiB or shorter than its type.

**Tested.**

- `ssh-tests sftp`, seven unit cases: posix-rename chosen, a packet split
  in two reads, two in one, a 2^32 + 5 size and the EXTENDED bit, and the
  three refusals. In the unit gate (`ssh-sftp`), on Linux and Windows.
- `packages/ssh/tests/sftp.py`, in the ssh gate: `SftpDrive.script`, every
  request kind once, against `sftp-server` two ways, over pipes with no ssh
  (`ssh-tests sftp-local`) and over a channel beside a session to the
  local sshd (`ssh-tests session … --sftp DIR`); the same lines both ways.
  A 1,000,000-byte file is written 16 requests in flight and read back
  the same; a byte written at offset 3,000,000,000 makes a file of
  3,000,000,001 bytes; an EUC-KR name (`c7 d1`) is made, listed as its
  bytes and removed; mkdir of a directory that is there, a second
  exclusive open and a second remove give the server's failure and "no
  such file", as they should.

**Measured** (`SftpDrive.transfer`, 256 MiB up and then down, 32 KiB a
request, 64 in flight, OpenSSH `sftp`'s defaults):

| | upload | download |
|---|---|---|
| over pipes to `sftp-server` on nene, no ssh (two runs) | 1,917 and 2,081 MB/s | 2,314 and 2,684 MB/s |
| over a side channel to gmktec7 (two runs) | 27.8 and 31.0 MB/s | **92.2 and 91.6 MB/s** |
| OpenSSH `sftp -R 64` to gmktec7 (FT11) | 41.5 MB/s | 92.2 MB/s |

The client is not what limits anything: through pipes it moves 2 GB/s.
Downloads to gmktec7 equal OpenSSH's. Uploads are held where FT12 chose,
a 32 KiB pump each time the socket has under 64 KiB unsent, which keeps a
key's echo at 5 ms during an upload and costs about 30% of the upload's
rate on that link. Whether to pump more when no key has been typed for a
while is a question for the transfer engine (step 4), measured there.
A request of 256 KiB fails: OpenSSH's `sftp-server` takes no packet of
256 KiB or more, its header counted, so the engine keeps to 32 or 64 KiB.

The SFTP script and transfer have an over-the-session mode (`--sftp`,
`--transfer SIZE,PIECE,MOST` on `ssh-tests session`), which is how the
gmktec7 numbers were taken; the app does not use `Ssh.Sftp` yet (step 4).

## FT15 · The paste folder chosen (2026-11-19)

Gilbert, after FT13's Windows test: the host's folder for a pasted
picture should be a setting, a fixed folder for now. It stays a temporary
place; putting the picture in the shell's current folder is for
drag-and-drop later (§FT10's step 5, once OSC 7 tells puritty that
folder).

**The settings.** `[clipboard] paste_folder`, and `paste_folder` in a
`[hosts.NAME]` entry, which comes first (`Main.pasteFolderOf`). Empty, the
default, is `~/.cache/puritty/paste` as before (`$XDG_CACHE_HOME`'s when
set); `~` or `~/…` is the home on the host. Both are in the settings
window, the host's in its host page, with their Korean text.

**The cleanup made safe for any folder.** FT13's command removed every file
in the folder older than a day, in its subfolders too: harmless in
puritty's own cache folder, not in one the user names. Now pictures are
named `puritty-paste.XXXXXXXX.png`, and each paste removes only files of
that name, in the folder itself (`find "$d" -maxdepth 1 -type f -name
"puritty-paste.*" -mmin +1440`), and nothing else. The folder is made if
it is not there.

**Quoting.** The folder reaches `sh -c '…'` inside double quotes, with `\`,
`"`, `$` and backquote escaped (`Main.doubleQuoted`), and the whole script
inside single quotes with each `'` closed and reopened; `~/` becomes
`"$HOME/"` followed by the rest, quoted.

**Tested** (`harness/sshwindow.py`, as FT13's cases):

| case | the host received |
|---|---|
| `paste-picture` | as FT13, the file now named `puritty-paste.*.png` |
| `paste-picture-folder` | settings' folder `/nowhere/not-this-one`, the host's `p "x" $HOME 'q'` under the home, holding beforehand puritty's picture of two days ago, the user's `keep.txt` of two days ago and puritty's picture of now: the picture went to the host's folder, mode 0600, its bytes exact; afterwards the folder holds `keep.txt`, the recent picture and the new one, the old picture gone |

28 of 28 cases pass. The settings' folder used alone, with no host
folder, is not a case of its own: it is the same command with another
string.

## FT16 · Asked first: paste_images is ask, allow or deny (2026-11-19)

Gilbert: writing a pasted picture writes to the user's files, so the user
should give puritty permission. `[clipboard] paste_images` was on or off;
it is now `"ask"` (the default), `"allow"` or `"deny"`.

- **ask**: a box (`Main.pasteBox`, drawn as the close question is) names
  the file by its whole path and where it goes ("on build.example.com",
  "on this computer"), and nothing is written until the user says yes:
  Enter, `y` or Paste; Escape, `n` or Don't paste writes nothing and says
  so. The box takes the keys and the pointer while it is up.
- **allow**: as FT13 and FT15, no question.
- **deny**: a picture is not pasted anywhere, and a note says why.
  (`false` used to ask the clipboard for text alone, and `xclip` holding
  only a PNG answered with the PNG's bytes, pasted as text; `deny` pastes
  nothing.)

A local tab on Windows writes nothing (the empty bracketed paste), so it is
not asked about; a local tab on Linux is, its file in
`Platform.pasteDirectory` named before the question.

**Naming the file before it is written.** FT13's command let `mktemp` choose
the name on the host, so the name was known only after the file was. Now
puritty chooses it, `puritty-paste.` and ten hex digits from
`Os.Random.bytes 5`. For an ssh tab under "ask", the host is first asked
only for its folder's path (`folderCommand`: `printf` of the folder, with
`$XDG_CACHE_HOME` and `~/` as the host reads them; nothing made or
changed), so that the question shows the path as it will be. On yes,
`uploadCommand` writes the bytes to `NAME.part`, made only if it is not
there (`set -C`), and renames it to the name if nothing has that name.
The old-pictures cleanup runs only then, so a "no" leaves the host as it
was. If the tab is no longer the one shown, or no longer connected, when
the answer comes, nothing is sent and that is said.

A long path is broken after its `/`s into lines of at most 56 characters
(`wrapPath`), since the box, 560 pixels at most, cuts a line off at its
edge, and the end of the path, the file's name, is what must show.

**Tested** (`harness/sshwindow.py`; the paste cases from FT13 and FT15 now
set `paste_images = "allow"`; `paste-check.py` waits 12 s for a paste, was
8, and writes the path it received beside its report):

| case | the host received |
|---|---|
| `paste-picture-off` (`"deny"`) | nothing pasted |
| `paste-picture-ask` (the default), Return | the picture, mode 0600, its bytes exact, at the path the question named (the diagnostic log's `asked: write PATH` against the path received) |
| `paste-picture-ask-no`, in FT15's folder `p "x" $HOME 'q'`, Escape | nothing pasted; the folder holds what it held before, puritty's two-day-old picture too, since nothing but the folder's path was asked of the host |

30 of 30 cases pass. The question as drawn was looked at in the cases'
window pictures (`--shots`): the FT15 folder's path in three lines, the
file's name whole on the last.

## FT17 · Step 4 begun: faster uploads while no key is typed (2026-11-19)

FT14 left a question for the transfer engine: whether to send more when no
key has been typed for a while. Gilbert: yes.

**What changed** (`Ssh.Session`). A session's options carry a `Pacing`:
while keys come, the socket keeps at most 64 KiB unsent and each turn
sends 32 KiB of the side channels, as FT12 chose. Once no key has come for
a second (`quietMs`), the socket is set to keep 256 KiB unsent and each
turn sends 128 KiB. The next key sets it back before it is sent, so that
key waits behind at most what the quiet setting let in, and the keys after
it behind FT12's 64 KiB. `Os.Net.limitUnsent` is set again on the open
socket (`TCP_NOTSENT_LOWAT` can be changed at any time); a link through a
jump host has no socket of its own and is not paced, as before.
`ssh-tests session --pacing UNSENT,PUMP,QUIET_MS,QUIET_UNSENT,QUIET_PUMP`
runs with another. The measuring scripts are kept now, in
`packages/ssh/tests/measure/` (`echo-timer.py`, which takes the gap
between keys, and `sink.py`); FT12's were in `/tmp` and were lost.

**Measured** (to gmktec7, which ran a load average of 35 throughout, so
each comparison was made in the same minutes, interleaved):

Uploads, 256 MiB on a side channel, no keys at all, MB/s (two rounds; a
third, when the load rose, was 20 to 35 for every setting, OpenSSH's too):

| quiet setting (unsent, pump) | round 1 | round 2 |
|---|---|---|
| 64 KiB, 32 KiB (FT12's, unchanged) | 31.4 | 34.8 |
| **256 KiB, 128 KiB** | **47.7** | **49.0** |
| 1 MiB, 256 KiB | 48.4 | 49.5 |
| 64 MiB, 512 KiB (no limit in effect) | 48.5 | 49.2 |
| OpenSSH `sftp -R 64`, its own connection, login counted | 46.5 | 41.9 |

The first key after a quiet spell (12 keys 1.2 s apart during a 1 GiB
upload; median, p90, two runs each):

| quiet setting | run 1 | run 2 |
|---|---|---|
| 64 KiB, 32 KiB (FT12's) | 5.7, 7.6 ms | 8.7, 13.5 ms |
| 128 KiB, 64 KiB | 17.0, 28.3 ms | 14.6, 19.8 ms |
| **256 KiB, 128 KiB** | **16.6, 22.0 ms** | **17.3, 23.1 ms** |
| no upload | 4.3, 4.8 ms | |

Steady typing (80 keys 50 ms apart, which never go quiet): 5.2 ms median
with FT12's setting and 5.3 to 5.4 ms with the quiet one, both runs; the
quiet one's worst is the run's first key, which comes after a second's
quiet.

**Chosen: 256 KiB and 128 KiB after one second.** An upload with no typing
runs 40% faster, as fast as with no limit and as OpenSSH's; the first key
after a pause of a second or more costs about 17 ms instead of 6 to 9, and
every key after it is as before. OpenSSH sharing its connection with an
upload gave 42.9 ms for every key (FT11). 128 KiB's first key cost the
same and its rate was not measured, so the larger, measured as fast as no
limit, is taken. On a slower link
the first key waits longer, by 256 KiB's time to drain (a quarter second
at 1 MB/s); a pacing from the link's measured rate would bound it, and is
left until a slow link shows it matters. On Windows `limitUnsent` does
nothing yet (FT12), so only the pump changes there.

**The rest of step 4**, in order, each held by cases against the local
sshd and `sftp-server` in `ssh-tests`, as FT14's were:

1. **Back-pressure** (FT12's leftover): how much waits for a side channel,
   so the engine keeps a few pumps' worth queued instead of a whole file
   in memory, and `SideWrite` stops copying what waits.
2. **`Ssh.Transfer`**, pure, over `Ssh.Sftp`: a queue of uploads and
   downloads, files and folders, pipelined; a new file written to
   `NAME.part` and renamed at the end (`posix-rename`), falling back to
   writing in place where the rename is refused; a file replaced written
   in place, so it keeps its owner and mode; the modification time kept;
   names already there found before anything is written, for the conflict
   question (FT4: Replace, Keep both, Skip, Replace if newer), answered by
   the caller; progress as bytes done of the total; cancel, which removes
   the `.part`.
3. **The `exec` fallback** for uploads where the server refuses SFTP
   (FT7): `cat > NAME.part && mv`, with the message saying so. Built,
   FT18, behind a setting that is off by default.

The progress bar and the conflict question are drawn by the app, and
their first caller is step 5's drop; they are built with it, on the
engine's events, rather than here with nothing to start a transfer.

**1, back-pressure, built.** A side channel's data waiting to be sent was
one `Bytes`, and each `writeSide` made a new one of what waited and the
new bytes (`Bytes.flatten`, which copies everything): an SFTP upload,
which writes one request at a time with up to 64 waiting, copied what
waited at every request. It is kept in pieces now, with their length
beside them; a packet copies only its own bytes, cutting a piece where it
ends (`Bytes.slice`, which costs nothing). Each pump that sends a side
channel's data tells how much still waits, a new `Connection.Sent`
event, which `Session` passes on as a `Side` notice, so that a writer
with no answers to pace it (the `exec` fallback, FT7) can keep a little
queued instead of a whole file. A unit case (`ssh-connection`, 8 now)
writes three pieces, pumps 32 KiB across the first two, and checks the
bytes, their order, and `Sent` saying 87,232 and then 0.

Measured, SFTP to a local sshd (`packages/ssh/tests/measure/local-sftp.py`,
256 MiB in 32 KiB requests, 64 in flight, no network, so the client's own
cost):

| | upload | download |
|---|---|---|
| before (72505cf, built in a worktree; two runs) | 136.6, 135.6 MB/s | 360.8, 366.2 MB/s |
| pieces (two runs) | **318.4, 325.3 MB/s** | 370.2, 355.5 MB/s |

To gmktec7 the link set the rate in the same minutes (ours 29.4 and 22.7
MB/s up, OpenSSH's `sftp` 18.5 and 29.4), so the gain shows only where
the client's work is what limits.

**2, `Ssh.Transfer`, built.** A pure state machine over `Ssh.Sftp`, since
the app runs on events and cannot wait in a chain of tasks as
`SftpDrive` does. It is told the channel's bytes, what the caller did on
this computer, and the answer to a conflict; it answers bytes to send,
`Local` actions for the caller (`ReadPiece`, `CreateFile`, `WritePiece`,
`Move`, `RemoveFile`), and events (`Conflicts`, `Progress`, `Done`,
`Skipped`, `Failed`, `Finished`, `Broken`). A batch's jobs are
`Upload`, `Download` and `MakeDir` (a folder made for an upload of a
folder, which the caller lists, having the file system). Files go one
after another, each pipelined: 32 KiB a request, 64 in flight.

- **Every target is looked at first** (`stat`), and if any name is there
  already, one question for the batch: replace, keep both, skip, replace
  if newer. A folder in the way is not asked about; that upload fails,
  saying so. A download's target the caller looks at, here.
- **A new file goes to `.NAME.puritty-part`**, made only if it is not
  there, and is renamed at the end (`posix-rename` when offered). A part
  in the way, left by a transfer that broke, is removed and made again,
  once. Where the server refuses the rename, the part is removed and the
  file written under its own name.
- **A file replaced is written in place** (`TRUNC`), so it keeps its
  owner and mode; a failure then says the file is partly written.
- **Keep both** finds the first free `name (N).ext` from 2; the number
  goes before the last dot, or at the end of a name with none or with only
  a leading one (`.hidden (2)`).
- **The modification time** is set on the open file before it is closed
  (`fsetstat`). A download's is handed to the caller with `Move`, which
  sets it on the part with geng's `Os.File.setTimes` (geng-lang Dnene63,
  `m3-os.md` §OS39) before the rename, so a failure to set it leaves no
  file in place.
- **`Finished` waits for every answer still owed.** OpenSSH's
  `sftp-server` exits when its input ends and drops the requests it has
  not done, so an engine that said "finished" with a close and a removal
  in flight left the part behind once the caller closed the channel (the
  first `cancel` pin had `.big.bin.puritty-part` in it). Cancel, a
  failure and the end of the batch now drain first.

**Tested** (`packages/ssh/tests/transfer.py`, in the ssh gate):
`ssh-tests transfer-local` (`TransferDrive`) runs one batch against
`sftp-server` over pipes and does the local actions with `Os.File`; the
script sets up each case's folders and pins what the engine said and what
the folders hold afterwards, each file's size, mode, bytes and time
against its source. Thirteen cases: new files (a 1,000,001-byte one, an
empty one, a folder and a file in it), skip, replace in place (the host's
mode 0600 kept), keep both (`a (3).txt` past an `a (2).txt`, `noext (2)`,
`.hidden (2)`), replace if newer (one replaced, one skipped), a stale
part, a folder that is not there (the server's "No such file"), a folder
in the way, folders made (one there already, one a file), a download, a
download's keep both, a cancel after three progress steps (no part left,
both files counted skipped), and a server that refuses renames
(`sftp-server -P rename,posix-rename`; its log shows the rename refused,
the part removed and the target opened with `TRUNCATE`). Five runs gave
the same pins.

Not yet: a folder downloaded whole (the host's folders listed); the
app's use, with step 5. Item 3 is FT18.

## FT18 · Step 4's fallback: uploads through the host's shell (2026-11-20)

**Off unless the user turns it on.** Gilbert, 2026-11-20: the fallback
runs commands on the user's behalf, so it is guarded by a setting,
disabled by default: `[files] upload_through_shell = false` (Advanced
page, with its Korean words). Where a host refuses the `sftp`
subsystem, an upload with the setting off fails, saying SFTP is off
there and naming the setting; with it on, it goes through the shell,
saying so. A host that has SFTP is never sent through the shell. The
screenshot paste keeps its own shell commands (FT13, FT16): Gilbert,
the same day, `paste_images` is its permission, and the new setting
does not cover it.

**`Ssh.ShellTransfer`**, pure, beside `Ssh.Transfer` and with its jobs,
choices, conflicts and events, so that the app drives both the same way.
Where `Transfer` is told one channel's bytes, this one asks the caller
to open, write, end and close `exec` channels (`Channel`: `Open`,
`Write`, `Eof`, `Close`, each with a reference from a base the caller
gives) and is told their events. Every command is `sh -c '…'`, each
name in single quotes with `'` written `'\''`. (As first built, a name that was
not UTF-8 failed its job, since a command was text; FT19 made it bytes.
That the login shell does not matter, as this said, was so only for
POSIX-style shells; FT34 made it so for fish and tcsh.)

- **One command looks at every target first**: `test -d`, `test -e`, the
  size from `ls -lnd` (fields, not the name, under `set -f`), and the
  time from `date -r FILE +%s` where the host's `date` has it (GNU, BSD,
  busybox; elsewhere the time is not known, and "replace if newer" then
  skips). The same one question for the batch follows.
- **A new file** is written by `cat` to `.NAME.puritty-part`, after
  removing a part a broken transfer left, under `set -C`; its size is
  checked against what was sent (`wc -c`); its time set with
  `TZ=UTC0 touch -m -t CCYYMMDDhhmm.SS`, POSIX's form; then renamed with
  `mv` to the first of its names not there at that moment, the name or,
  for keep both, `name (2).ext` to `name (50).ext`, which the command
  prints by number. Where the folder is not there, it says so.
- **A file replaced** is written in place by `cat`, keeping its owner
  and mode, its size checked and its time set.
- **A folder** is `mkdir`, if not there. **A download** fails: it needs
  SFTP.
- **Cut short or cancelled**, the command's input closes early; `cat`
  ends, the size is short, and the part is removed before anything is
  said (the channel may be gone). OpenSSH's sshd closes a session
  channel only once its command has exited, so the `Ended` the engine
  waits for comes after the removal.
- **Paced by the channel's queue**: the file is read here 32 KiB a piece,
  with at most 256 KiB read and not yet sent; `Connection.Sent` (FT17's
  item 1) says how much still waits, and more is read as it drains.

**Tested.**

- `packages/ssh/tests/shell-transfer.py`, in the ssh gate: `ssh-tests
  session … --upload` (`ShellDrive`) over a session to sshd.py's local
  sshd with no `Subsystem` line, so the subsystem is refused as on such
  a host. Sixteen cases: `transfer.py`'s twelve that apply, run through
  the shell (the same results: names, conflicts, keep both's `a (3).txt`,
  the replaced file's mode 0600 kept, times kept, the stale part, the
  cancel leaving no part; a folder's `mkdir` failure in coreutils' words;
  downloads failing), and four of its own: names with quotes, `$HOME`,
  `*` and a leading `-` arriving as written; 5 MiB, past what is read
  ahead; the setting off, nothing written; a host with SFTP, not sent
  through the shell. Five runs gave the same pins.
- Two unit cases in the `sftp` suite (9 now, `harness/units.py`): an
  upload reads 4 pieces of 32 KiB on starting with 128 KiB allowed, none
  more once they are written, and 4 more when the queue says it is
  empty (a changed expectation fails it); and a cancel while the command
  is opening closes it once it has started, the batch then cancelled.

Measured, 256 MiB to the local sshd, connecting included, three runs:
241 to 243 MB/s, the bytes the same (SFTP's own was 320 MB/s with the
connection made, FT17).

## FT19 · Names in the host's own character set: EUC-KR (2026-11-20)

*Why.* Gilbert: a user may be working in an EUC-KR environment. FT18's
engine failed any name that was not UTF-8, because `Session.OpenExec`
and `Connection.openExec` took the command as a `String`, written as
UTF-8. SSH sends an `exec` command as bytes, and `sh` takes every byte
inside single quotes as it is, but the quote: EUC-KR's bytes past ASCII
are 0xA1 to 0xFE, and CP949's second bytes add 0x41 to 0x5A, 0x61 to
0x7A and 0x81 to 0xFE, so neither ever makes 0x27. Nothing needed the
limit. Local paths had the same flaw on this computer's side:
`Ssh.Transfer`'s `Upload.local`, a download's `to`, `part` and
`keepBoth`, and every `Local` action's path were `String`s.

**Changed.**

- `Connection.openExec` and `Session.OpenExec` take the command as
  `Bytes`, sent with `Wire.writeString`. The paste's commands (FT13) are
  made from text, as before, with `Bytes.fromString`. The session's own
  `command` (a host's setting) is still text: it comes from the settings
  file, which is UTF-8. (FT20 sends both in the host's character set.)
- `Ssh.ShellTransfer` builds every script as bytes, each name spliced in
  as it came, `'` written `'\''` byte by byte. Its `notUtf8` failure is
  gone.
- `Ssh.Transfer` and `Ssh.ShellTransfer` take local paths as `Os.Path`,
  which holds a path's exact bytes (`Path.fromBytes`); the drivers read
  their arguments as bytes (`Os.Env`'s `argsAsBytes`).

Which character set a dropped file's name should be turned into, for a
host whose `charset` is `euc-kr` while this computer names files in
UTF-8, is step 5's: the drop knows both ends. The engines move names as
the caller gives them.

**Tested without an EUC-KR machine.** Linux names files by bytes, so a
name's EUC-KR bytes are a name like any other; what has to be real is
the host running in EUC-KR. glibc has no Korean locale installed here,
and `localedef -i ko_KR -f EUC-KR` (and `-f CP949`) builds one from
glibc's own sources without root, into the gate's work folder.
`shell-transfer.py` runs the Korean cases with `SetEnv LOCPATH=… LANG=…
LC_ALL=…` in the test sshd's config, so the login shell (zsh), `sh`,
`wc`, `ls` and `mv` all run in that locale; two pinned checks show it
holds (`locale charmap` says `EUC-KR` and `CP949`, and `wc -m` counts the
4 bytes of 한글, and of CP949's 똠방, as 2 characters).

- `transfer.py` (SFTP) and `shell-transfer.py` (the shell) each gain
  three cases: EUC-KR names both ways (`한글 파일.txt`, `it's 한.txt`
  with a quote inside, a folder `폴더` made and a file put in it, and over
  SFTP a download `받은.bin`, part and all); keep both on an EUC-KR name
  (`한글 파일 (2).txt`); and CP949's `똠방각하.txt`, whose 똠 is `8C 63`,
  a second byte that is an ASCII `c`. Every file arrives under its own
  bytes with its own bytes in it and its time kept. A name that is not
  UTF-8 is pinned as its bytes, `\xc7\xd1…`.
- A unit case (`sftp` suite, 10 now): `한'글.txt` in EUC-KR given to the
  engine, whose command is not UTF-8 and holds `C7 D1`, the quote
  escaped twice over (the script's quotes and `sh -c`'s), then `B1 DB`.
  With the expected escape changed, it fails.

All pass three runs in a row.

## FT20 · The paste folder and a host's command in the host's character set (2026-11-20)

*Why.* FT19 left two commands made from the settings file's text and
sent as UTF-8: the screenshot paste's (FT13, FT15), which hold
`paste_folder`, and the session's own, a host's `command`. On a host
whose `charset` is `euc-kr`, a Korean folder in `paste_folder` was made
under its UTF-8 bytes, a name its shell shows as mojibake; a Korean word
in `command` went the same way. Gilbert: fix both.

**Changed.**

- `Connection.Session`'s `command` is `Bytes`, and `Session.optionsFor`
  takes it so. `RemoteCommand` from `~/.ssh/config` goes as the file has
  it, as OpenSSH sends it.
- The app encodes text for a command with `Vt.Charset.encode`, the
  encoder typed keys go through: the paste's two commands in the tab's
  character set, a host's `command` in that host's (`charset`, else the
  window's). Where a character has no form in it (strict EUC-KR is KS X
  1001 only), nothing is sent: the paste stops with "the paste folder's
  name has characters EUC-KR cannot write", and the session with the
  same about its command, rather than a `?` in a name.
- What the paste's commands print back, the folder's path and the
  host's error, is decoded the same way (`Vt.Charset.decode`), so the
  path asked about and the path pasted are the folder as the host has
  it, which the paste then sends in the tab's character set.

**Tested.** A window case, `paste-picture-euc-kr` (31 in all now), runs
the app against sshd.py's sshd with its commands in `ko_KR.EUC-KR`
(FT19's locale, `SetEnv`), a host entry with `charset = "euc-kr"`, a
`paste_folder` named 붙여넣기 폴더 and a `command` that writes its result to
결과.txt. The result is found under 결과.txt's EUC-KR bytes; the picture
went to the folder under its EUC-KR bytes, none under UTF-8's; the path
pasted back, read in the host's locale, names the picture, whose bytes
are the clipboard's. Built with the commands sent as UTF-8 instead, the
case fails: the result is not found, and the folder is made under
UTF-8's bytes.

(The case's first run used `~/` for the folder; sshd's `$HOME` is the
real one, so the folder was made in the user's home. It was empty, and
removed; the case uses a folder under its own work directory.)

## FT21 · Step 5's survey: what a drop carries (2026-11-20)

Measured before building the drop (FT10 step 5), on both systems. The
probes are in `probes/xdnd/` and `probes/drop-windows/`.

### Linux: XDND from Nemo and Dolphin

A probe drop target (`probes/xdnd/target.py`, python-xlib, XDND version 5)
logs the types a source offers, each position, and on the drop the data in
every type. `drag-from-nemo.py` opens a file manager under Xvfb on a folder
of test names (`a plain.txt`, `it's $HOME.txt`, `한글 이름.txt` in UTF-8, a
name in EUC-KR's bytes, `a folder`) and drags with xdotool: each alone,
then five selected together. Nemo is the one installed here (GTK, as
Nautilus is); Dolphin 26.08.3 (Qt 6, KDE) came from nixpkgs for the run.

| | Nemo | Dolphin |
|---|---|---|
| version | 5 | 5 |
| types | `x-special/gnome-icon-list`, `text/uri-list`, `UTF8_STRING`, `COMPOUND_TEXT`, `TEXT`, `STRING`, `text/plain;charset=utf-8`, `text/plain` | `text/uri-list`, `text/x-moz-url` (UTF-16), `text/plain`, `application/x-kde4-urilist` |
| positions a drag | 12 to 21, each with `XdndActionCopy` | 11; in one run those after the first had no action |
| five items | five `file://` lines, CRLF | the same |
| `'` and `$` | not escaped in the URI | the same |
| a UTF-8 Korean name | percent-encoded UTF-8 | the same |
| an EUC-KR name | `%C7%D1%B1%DB`: the bytes as they are | `%EF%BF%BD%D1%B1%EF%BF%BD`: each byte that is not UTF-8 made U+FFFD |

- **`text/uri-list` is the one to read**: both offer it, it is exact for
  any name GTK can see, and the text types are no better (Nemo's
  `UTF8_STRING` holds the EUC-KR bytes raw, not UTF-8). Percent-decoded,
  each line is a path's bytes, for `Os.Path.fromBytes`.
- **Dolphin loses a name that is not UTF-8**, and not only under a UTF-8
  locale: run in `ko_KR.EUC-KR` (FT19's locale) it sent the same
  `%EF%BF%BD`, since Qt 6 takes every file name as UTF-8. No drop target
  can get that file back; puritty can only say the file it was given is
  not there.
- **A missing action is a copy.** XDND 5 lets a source leave it out after
  the first position.
- puritty's X11 layer (`packages/x11/src/Ext/puritty_x11.c`, Xlib) already
  reads selections, INCR included, for the clipboard and its pictures;
  XDND's data comes the same way, a `ConvertSelection` of
  `XdndSelection` with the drop's time.

Not measured: a drop from a Wayland program into puritty under XWayland
(GNOME and KDE on Wayland bridge it to XDND; there is no Wayland session
here), and a Flatpak'd source, which may offer only the portal's types.

### Windows: OLE drops on beelink1

A WinForms window (`probes/drop-windows/drop-probe.ps1`; WinForms' drop
target is OLE's `IDropTarget`, the one puritty's window would register),
run in Gilbert's session, logged four drops he made (the log is kept
beside it, `beelink1-2026-11-20.log`):

| Dragged | Allowed | Formats | What it gives |
|---|---|---|---|
| `한.txt` from Explorer (OneDrive Documents) | copy, move, link | `Shell IDList Array`, `FileDrop`, `FileNameW`, `FileGroupDescriptorW`, `FileContents`, drag image and context | `FileDrop`: the path, 한 intact |
| three files and a folder from Explorer | copy, move, link | the same without the virtual-file pair | `FileDrop`: four paths, the folder among them |
| a file inside a `.zip` in Explorer | copy, move | `Shell IDList Array`, `FileGroupDescriptorW`, `FileContents` only | no path at all: the name `built-from.txt` and 19 bytes, as a stream |
| a download from the browser's list | copy, link | `FileDrop`, drag image and context | `FileDrop`: the path |

- **`CF_HDROP` (`FileDrop`)** is what Explorer and the browser give:
  UTF-16 paths, read with `DragQueryFileW`, Korean as it is.
- **A file inside a zip is virtual**: `FileGroupDescriptorW` gives names
  and sizes, and `FileContents` the bytes, a stream for each file asked
  for by its index. Nothing on disk to read with `ReadPiece`.
- `DragOver` came 24 to 33 times a drag, each with the pointer's screen
  position; the drop has no modifier keys held.
- puritty's window runs on a thread of its own with its own message loop
  (WS4, WS15): that thread calls `OleInitialize` and `RegisterDragDrop`,
  and its `IDropTarget` answers each `DragOver` at once, a copy, posting
  the position on to the program, as the window's other events go.

### tmux and OSC 7

- **tmux's folder for a pane** was measured in FT11: `pane_current_path`
  needs no shell setup but is blind after `sudo su` (a root process's cwd
  can't be read) and inside a nested ssh (the local `ssh`'s folder);
  `pane_path` holds OSC 7, with its host, as the shell sent it.
- **OSC 7 is mostly not sent over ssh unless set up.** Mint's (and
  Fedora's) `/etc/profile.d/vte-2.91.sh` sends it only when `VTE_VERSION`
  is 3405 or more, which a VTE terminal sets in its own environment and
  ssh does not carry (sshd takes only `LANG` and `LC_*` by default). fish
  sends it by default. So the folder chooser stays the common path for an
  ssh tab without `tmux -CC`; OSC 7 serves those who set it up.
- puritty's core does not take OSC 7 yet (`tmux.md`'s `osc7` row: no).

### The plan for step 5

1. **The drop, on both systems.** X11: `XdndAware` (5) on the window;
   Enter, Position, Leave and Drop answered (`XdndStatus` accepting a copy
   where `text/uri-list` or `application/x-kde4-urilist` is offered,
   `XdndFinished`); the list read through the selection code and
   percent-decoded to bytes. Windows: `IDropTarget` on the window's
   thread, `CF_HDROP` read as UTF-16 and given on as UTF-8. Both give the
   program the same events: a drag over a cell, a leave, a drop of paths.
2. **A local tab** pastes the paths, each quoted for the shell, as other
   terminals do (FT5 question 6).
3. **An ssh tab**: the pane under the pointer marked with its folder in
   `tmux -CC` (FT6, FT11's rule); otherwise, or on a write error, the
   folder chooser, a dialog listing the host's folders over SFTP.
4. **The transfer in the app**: SFTP's engine, or the shell's where SFTP
   is refused and `upload_through_shell` allows it (FT18); the conflict
   question; the progress bar after a second, with cancel and "3 of 12";
   a folder dropped is made and its files listed here, each a job.
5. **Names in the host's character set**: a local name turned into the
   host's `charset` with `Vt.Charset.encode` (FT20), a name that set
   can't write failing its job, saying so.
6. **OSC 7 in the core**: the shell's folder and host for a tab, its host
   held against the tab's, so a nested ssh's is not offered.

### For Gilbert

1. **A file dragged out of a zip (or an Outlook attachment) on Windows**
   is not on disk: its bytes come as a stream. Taking it means writing it
   to a folder of puritty's first and uploading that. Leaning: not in the
   first drop; such a drop says the program gave no file to send, and it
   comes later if wanted.
2. **A name Dolphin has already spoiled** (a file named in EUC-KR on a
   UTF-8 or Qt 6 desktop) can't be sent from a Dolphin drag at all.
   Leaning: say so, naming the file as Dolphin gave it, and nothing more.
3. **A local file whose name is not UTF-8** (EUC-KR bytes on this
   computer), dropped on a host whose `charset` is `euc-kr`: leaning,
   sent as its bytes, since they are already that host's; to a UTF-8 host,
   refused, since there is no right UTF-8 for them.

**Answered (2026-11-20).** Gilbert: the three leanings, as written. A
virtual file is not taken in the first drop, which says the program gave
no file to send; a name Dolphin spoiled is reported as given; a local
name that is not UTF-8 goes as its bytes to an `euc-kr` or `cp949` host
and is refused for a UTF-8 one.

## FT22 · Step 5, item 1 built: the drop on both systems (2026-11-20)

**X11** (`packages/x11/src/Ext/puritty_x11.c`, its DROPS section). The
window sets `XdndAware` to 5. A drag's Enter names its types (in the
message, or past three in the source's `XdndTypeList`); the window takes
`text/uri-list`, else KDE's `application/x-kde4-urilist`. Where the
window is on the screen is asked once a drag, on Enter, a round trip,
since positions come in the root's pixels. Each Position is recorded and
answered at once with a Status (accepted, a copy, every position wanted);
a missing action counts as a copy (FT21). Leave is recorded. On Drop the
list is read by the paste's code, `XdndSelection` as a third selection
asked for with the drop's own time, so a long list comes in INCR pieces
without the window waiting; Finished goes back when it has come. A drop
with no files offered gives an empty list and a refused Finished; one
while a paste is still being read counts as a leave, since the two would
share the paste's buffer.

**Windows** (`packages/win32/src/Ext/puritty_win32.c`, its DROPS
section). The window's thread calls `OleInitialize` and registers an
`IDropTarget` written in C (its vtable, `IID`s declared in the file as
the jump list's are, no import library). A drag holding `CF_HDROP` is
taken as a copy; one holding only `FileGroupDescriptorW` (virtual files)
is taken too, so its drop can say why nothing came; any other is refused.
`DragOver` answers at once and records the position, made the window's
from the screen's. A drop reads `CF_HDROP` with `DragQueryFileW`, UTF-16
to UTF-8, a path a line, into a buffer of its own under the queue's lock,
since it fills on the window's thread and is taken on the program's.

**The same events from both** (records 15, 16, 17 in the X11 file's
list): `Window.DragOver` (the pointer's place in the cells' area, with
the area and the cell, as a pointer event's), `DragLeft`, and `Dropped
more`, whose list `Window.dropped` takes: `file://` URIs on X11, paths on
Windows.

**The app** (`app/src/Drop.geng`, `Main.filesDropped`). `Drop.paths`
reads either shape into path bytes: a `file://` URI percent-decoded to
bytes after its host, a `#` line skipped, another scheme counted as not
a file, a Windows path taken as it is. Then:

- every path is checked to be there (`File.exists`): a name a file
  manager spoiled names no file (FT21: Dolphin's U+FFFD), and the note
  says so, with the name as given, as Gilbert chose;
- in a tab on this computer the paths are pasted, each followed by a
  space as GNOME Terminal and Windows Terminal paste a drop: for a POSIX
  shell a path with anything but letters, digits and `_./+-:@%,=` in
  single quotes, `'` written `'\''`; on Windows in double quotes, a
  backslash plain;
- a name that is not UTF-8 is read in the tab's character set, so the
  paste hands the shell its own bytes; one the set can't carry, or any
  in a UTF-8 tab, is not pasted, and the note says so;
- a drop with no file on disk says the program it came from gave none,
  and a file inside a zip or an attachment must be saved first;
- in an ssh tab, for now, a note that sending dropped files is not built
  yet (items 3 and 4).

The drag's position is not yet used: item 3 marks the pane under it.

**Tested.**

- Nine unit cases (`drops`, the app suite 437 now): Nemo's list with a
  space and an EUC-KR name, Dolphin's spoiled name read as given,
  Windows' paths, a comment and a web address, a URI naming its host and
  a last line with no end, a `%` with no hex after it, and the quoting
  for both shells (a quote and a dollar; a Korean name; a Windows path
  with a space).
- `harness/drop.py` (new): under Xvfb, Nemo and Dolphin (from nixpkgs)
  drag onto puritty's window, whose local tab runs a program that records
  the paste (`harness/drop/record-paste.py`), and each case pins what was
  pasted and what the window said. Six cases: one file; four items, a
  folder, a quote and a dollar, and Korean among them, from each file
  manager; an EUC-KR name in a UTF-8 tab (not pasted, said) and in an
  EUC-KR tab (its four bytes pasted as they are); and Dolphin's spoiled
  EUC-KR name, said and not pasted. Its first run pasted `???` for the
  last, the spoiled name's U+FFFD sent as EUC-KR's stand-in: that is why
  every path is checked and a name the set can't carry refused. Three
  runs gave the same pins.
- beelink1 (Windows 11), with Gilbert's drags onto the window: Explorer's
  `한.txt` pasted as `"C:\Users\yosup\OneDrive\Documents\한.txt" `;
  three files at once pasted plain, one after another; a file from inside
  a zip pasted nothing, and the note said why. The diagnostic log has
  each (`drop   1 paths pasted`, `drop   3 paths pasted`, the note).

## FT23 · Step 5, item 3 begun: the pane a drop would go to, under tmux -CC (2026-11-20)

Gilbert: the tmux part of item 3 first. In an ssh tab under `tmux -CC`,
a drag of files over the window marks the pane under the pointer with the
folder they would go to (FT6).

**TmuxMode** (`app/src/TmuxMode.geng`). `dragOver` finds the pane under
the cell (floating ones first, as the pointer's lookups do) and, when the
drag comes to a pane it was not over, asks tmux on one line, a
`display-message -p -t %PANE` each: `#{pane_current_path}`,
`#{pane_current_command}`, `#{pane_path}`, `#{host}` and `#{host_short}`.
A command each, since tmux's answer makes a control character `_`: the
first try, one format with tabs between, gave `left dir_sh__nene_nene`.
The answer is read by FT11's rule (`dropFolderOf`):

1. the shell's own word by OSC 7, `pane_path`'s `file://` URI, when its
   host is empty, `localhost`, or tmux's host, long or short;
2. else the folder tmux reads for the pane's foreground process, unless
   that process is a program that goes to another host or user (`ssh`,
   `mosh`, `su`, `sudo`, `doas`, `docker`, `kubectl` and the like), whose
   folder tmux can't see: it reads `/proc`, and a root process's is closed
   to it;
3. else none, and why, which is the folder chooser's to ask.

`pane_path` is tmux 3.1's: before it (2.7 to 3.0a, RHEL 8's 2.7 among
them) tmux answers it empty, which reads as no OSC 7, so the folder is
rule 2's. `corpus/checks/tmux-formats.tsv` says so for the format check
(TK8), which held the two new names to the 33 dumped tmuxes.

The folder is kept as the host's bytes, for sending. `paint` draws the
mark over the composed panes: the pane's first row a label (" Drop into
FOLDER ", black on yellow; while tmux is asked, " Drop here: asking tmux
for the folder "; with none, why and that a folder will be asked), the
rest of it inverse. A folder too long for the pane keeps its end, the
folder's own name, after an ellipsis. `dragLeft` takes the mark away, as
does a drop. The diagnostic log names the replies (" a pane's folder,
for a drop") without their lines, so no host path reaches it.

**The app** sends `dragOver`'s commands and repaints when the mark moved;
a drop on such a pane, until item 4 sends files, says where they would
have gone ("they would go to …", or that the pane runs `ssh` and a
folder would be asked).

**Tested.** `harness/drop.py` gains three cases: an ssh tab to the local
sshd running `harness/drop/tmux-panes.sh`, `tmux -CC` on a server of its
own with three panes, and a file dragged from Nemo onto each. A shell in
`left dir`: its folder. A shell started in `started here` that said by
OSC 7 it is in `osc dir`: `osc dir`. A program whose name is `ssh`
(`exec -a ssh`), started in `ssh dir`: none, the pane runs ssh. Each case
also keeps a screenshot taken while the drag is over the pane
(`marked.png`), which showed the label and the tint; it first showed a
long folder cut on the right, which is why the label keeps the end. All
nine drop cases passed twice.

Not yet: the folder asked at the drop rather than when the drag came to
the pane (FT6 says at the drop; the mark's answer is a second or so
older); the folder chooser, for ssh tabs without `tmux -CC` and for a
pane with no folder; sending (item 4). A host whose files are named in
EUC-KR under `tmux -CC` shows its folder's bytes as UTF-8 in the label,
as TmuxMode's panes read every byte (it keeps no charset).

## FT24 · Step 5, item 3: the folder chooser (2026-11-20)

For an ssh tab without `tmux -CC`, and for a pane whose folder tmux can't
say (FT23's rule 3), a drop opens a box that lists the host's folders
over SFTP (FT6): `app/src/Chooser.geng`, pure as `Ssh.Transfer` is, on an
SFTP channel of its own (`Session.OpenSubsystem`), as the transfer that
follows will use one.

- **It opens at the host's home** (`realpath .`). The field holds the
  folder listed; under it its folders, `..` first, the rest by name with
  case not counted and hidden ones (`.name`) last, twelve shown around
  the one chosen. A folder is what its attributes say (`S_IFDIR`); a link
  to one is not listed, since `readdir`'s attributes are the link's.
- **Keys** (keyboard first, FT5): Up and Down choose a row, which puts
  its path in the field; Enter goes to the path in the field (`realpath`
  reads `..`, `~`-less relative paths and links), and Enter on the folder
  listed chooses it; a path can be typed or pasted (TextEdit's keys: the
  field starts as the folder's path); Esc cancels. With the mouse, Send
  here chooses the folder listed, Cancel cancels.
- **Names are the host's bytes**, read and written in the tab's character
  set (FT20's `fromHost` and `inHostCharset`); a typed path that set
  can't write is refused, saying so.
- **What goes wrong is said in the box**, in lines it holds: a path not
  there, not a folder, not readable (the server's words, the folder
  listed before kept); SFTP refused ("SFTP is turned off on this host,
  and the folders are read with it"); the channel closed.
- A tab whose ssh is OpenSSH's has no channel of puritty's: the drop says
  so. Until item 4 sends, the chosen folder is named in the note.

**Tested** (`harness/drop.py`, ten cases now; two runs): `ssh-chooser`, an ssh
tab to the local sshd (with SFTP, `Subsystem sftp`) and no tmux, a file
dropped, then Ctrl+A and the case's folder typed, Enter (its `alpha`,
`beta dir` and `.hidden` listed in that order), Down three times
(`..`, `alpha`, `beta dir`), Enter into it, and Enter to choose it: the
note names `HOST/beta dir`. A screenshot after each key is kept; they
showed the listing and the chosen row's mark. Its first run had no
`Subsystem` in the sshd's config, and the box said SFTP was off, which
is how the problem lines came to be wrapped. `tmux-ssh-pane` now opens
the chooser for the pane running `ssh`, and Esc cancels it.

## FT25 · Step 5, item 4: dropped files sent (2026-11-20)

Once the folder is known, a tmux pane's (FT23) or the chooser's (FT24),
the files go there.

**`app/src/Sending.geng`**, pure, holds a batch: its jobs, its engine,
its progress, the conflict question, and the outcome. It answers outs,
session inputs to send and pieces of local files to read, which `Main`
does (`sendingStep`) and tells back.

- **The jobs** (`jobsFor`): a file an `Upload` (its size and time from
  this computer); a folder a `MakeDir` and then what it holds, listed
  here and sorted, at any depth. Each name is the host's (FT21's answers,
  `hostName`): UTF-8 put in the host's character set, a name not UTF-8
  sent as its bytes to an EUC-KR or CP949 host and refused for a UTF-8
  one; a path that can't be read here is refused too, the refusals in the
  final note.
- **The engine**: `Ssh.Transfer` on an SFTP channel of its own; where the
  host refuses the subsystem, `Ssh.ShellTransfer` on exec channels if
  `[files] upload_through_shell` is on (their references follow the SFTP
  one: a block of 100,000 kept), and otherwise nothing sent, the note
  naming the setting.
- **The conflict question** (FT4), a box: the names there already (six,
  and how many more), Replace, Keep both, Skip, Replace if newer, as
  buttons and as R, K, S, N; Enter replaces; Esc cancels the batch.
- **The progress**, in the note bar once a second has gone (FT6): the
  file, which of how many, MB of the total, the rate, the time left. A
  click on it cancels: what is being sent leaves no part on the host, the
  rest is not sent (`Dialog.noteBarAt`, the bar's place).
- **At the end** a note: what was sent, skipped, failed and refused, why
  for each; "cancelled:" first when it was. The session ending under a
  batch says so.

**Found on the way: the window's events starved by a transfer's.** The
first cancel case's click did nothing: the main loop races the session's
read against the window's events, and which of two ready tasks wins is
not said (`Task.race`); natively the session's did every time while an
upload's SFTP replies kept coming, so clicks and keys waited for the
transfer's end. After every turn the session's output or a notice won,
`Main` now takes the window's events too (`windowToo`, `Window.take`
does not wait). And the log no longer has a line for each side channel's
output and pacing notice: the first cancel run wrote 18,351 lines for
300 MB; the next, 209.

**Tested** (`harness/drop.py`, fifteen cases; each now lists what the
host's folder holds afterwards, each file's size and whether its bytes
are the dropped file's):

- a file onto a tmux pane's folder, and onto the chooser's;
- four items, a folder with a file in it, a quote and a dollar, and
  Korean, through the chooser: five jobs, every byte there;
- a name there already, answered K: `a plain (2).txt` beside the older
  file, untouched;
- SFTP off with the setting on: sent through the shell; off: nothing
  sent, the note naming the setting;
- 4 GiB of a sparse file onto a pane: its progress in the note bar
  (`progress.png`), a click on it, "Cancelled: nothing sent", and no
  `.big.bin.puritty-part` on the host.

**Measured, not yet improved**: 46.7 MB/s to the local sshd, where the ssh
package alone sends 320 MB/s (FT17). Each 32 KiB piece opens, seeks and
closes its file (`File.withHandle`), and each SFTP reply is a turn of the
window's loop. To gmktec7 the link limited uploads to 41–49 MB/s (FT11,
FT17), so it may not show there; on a faster link it would. Keeping the
file open for its job, and the replies taken in batches, are the next
step when measured.

## FT26 · A batch keeps to its tab (2026-11-20)

FT25's batch and FT24's chooser were the window's: they talked to the
host through `m.remote`, the shown tab's session. Another tab shown
mid-way, and the next piece would have gone to that tab's session, while
the first tab's replies, read behind (`atTab`), reached no batch. Found
by reading the code, not by a failure; FT6 says a transfer goes on when
the user switches tabs, and its tab is marked.

- **`sending` and `choosing` are the tab's**, in `Tab` beside the
  picture's `upload` (which was already), swapped in and out with it
  (`swapTab`). Its session's replies, read while it is not shown, are
  handled with it swapped in, as everything a hidden tab's session says
  is, so the batch goes on talking to its own host. A chooser or a
  conflict question goes away with its tab and is there again with it.
- **The bar marks a tab sending**: `↑ ` before its name, shown or not.
- **Its progress is over its own tab only** (`isShownTab`: the tab
  `atTab` swapped in is not the one `m.order` shows); its end is said
  whichever tab is shown, "In the tab NAME: …" when it is another.
- **A note kept for work going on** (a transfer's progress, a picture's
  "Sending…") is dropped when another tab is shown: it was about the tab
  left, whose mark says it goes on; its next progress puts it back.

**Tested** (`harness/drop.py`, sixteen cases): `switch-tab`, 2 GiB (512 MiB until FT27 made a shown tab fast enough to finish it before the switch) of
a sparse file dropped on an ssh tab and its folder chosen; two seconds
in, Ctrl+Shift+T opens a second tab on the host and stays shown. The
whole file arrives, every byte; the bar shows `↑ test` on the first tab
(`after-5.png`); and the note says "In the tab test: Sent 1 item".

## FT27 · A shown tab's upload: a frame for what changed (2026-11-20)

FT25 measured 46.7 MB/s to the local sshd and blamed the file opened for
each piece and a loop turn for each reply. Measured before changing
either, 1 GiB of a sparse file dropped on an ssh tab without tmux, the
time from "sending" to "Sent" in the window's log
(`harness/drop.py`'s `run_tmux_case`, the tab shown throughout, or
another tab shown a second in):

| | tab shown | tab hidden |
|---|---|---|
| before | 51.8 MB/s | 280.9 MB/s |
| a frame only for what changed | **171.0, 171.9 MB/s** | 280.4, 280.5 MB/s |

A hidden tab's upload already ran at nearly the ssh package's own speed
(FT17's 320 MB/s with no window), so neither suspect was the cost: every
engine step set `urgent`, a frame drawn for each SFTP reply. Now a step
asks for one only when the screen changes (the conflict question, its
answer, a cancel, the end), and the progress goes in the note bar at
most four times a second (`Sending.shownAt`).

Tried and taken back: the window's events taken after a session's turn
at most every 10 ms rather than each (`windowToo`): 171.9 MB/s against
171.0, no difference, so it was not kept. What is left between 172 and
280 MB/s was not found; to a host over a network the link sets the speed
well under either (gmktec7: 41 to 49 MB/s, FT11, FT17).

## FT28 · Asked before dropped files are sent: drop_uploads (2026-11-20)

Gilbert: a setting for uploads by drop, three values as the picture
paste's (FT16), ask by default. `[files] drop_uploads`: `"ask"`,
`"allow"` or `"deny"` (he chose `allow` over `always`, to match
`paste_images`).

- **deny**: a drop on an ssh tab sends nothing, and the note says which
  setting.
- **ask**: where puritty found the folder itself, a tmux pane's (FT23), a
  box before anything is sent: "Send this to HOST?", the files (five, and
  how many more), "into" and the folder, wrapped at its slashes, and
  "Nothing is sent unless you say yes"; Enter, Y or Send sends, Esc, N or
  Don't send does not, and a tab no longer shown when it is answered
  sends nothing. Where the folder chooser asked (FT24), choosing a folder
  is the yes: there is no second question.
- **allow**: sent as soon as the folder is known, as FT25 did.
- A drop on a tab on this computer pastes the paths whatever it says.

**Tested** (`harness/drop.py`, nineteen cases; the pane cases that send
now say `allow`, the chooser cases keep the default): on a pane with the
default, Enter sends the file, its bytes on the host; Esc sends nothing
and says so; with `deny` nothing is sent and the note names the setting.
Each case keeps a screenshot after the drop (`dropped.png`), which shows
the box.

## FT29 · Step 5, item 6: OSC 7 in the core, a drop's folder (2026-11-20)

The last of step 5 (FT10): the shell's folder for a tab without
`tmux -CC`, where the shell says it (FT21: over ssh most don't unless set
up; fish does).

**The core** (`vt/src/Vt/Osc.geng`) keeps OSC 7's text as it came,
`file://HOST/PATH`, in the term's `workingDirectory`, the last one said;
RIS clears it, as it does the title (`Vt.workingDirectory`). It answers
nothing and draws nothing. Three cases in the core's suite (211 now):
kept, ended by BEL or by ST; the last one said wins; RIS clears it.

**The tab's host** (`shellHost`, kept with the tab): the host the first
OSC 7 after a read names, the login shell's. puritty has no other word
for the host's own name: the tab's host entry is a name or an address of
the user's. An OSC 7 naming another host later comes from a program run in
the tab, an `ssh` to another host, whose folder is not this host's and is
not used. The rule reads the last OSC 7 after each read: two in one read
(a shell and a nested ssh both printing at once) would be read as the
second; a shell prints its OSC 7 at its prompt, so a nested ssh's comes
after the login shell's has, in a read of its own.

**A drop** on an ssh tab without `tmux -CC` whose shell's folder is
known goes there, as a tmux pane's does (FT23): with `drop_uploads =
"ask"`, the box (FT28) first. The box gains a third answer, "Another
folder…" (C), which opens the folder chooser at that folder: the chooser
starts where the shell is (FT10 item 5's "the chooser could start there").
With no folder known, the chooser opens at home as before.

`tmux.md`'s `osc7` row: yes, kept; under `-CC` tmux keeps OSC 7 as
`pane_path`, which puritty asks for (FT23).

**Tested** (`harness/drop.py`, twenty-two cases): an ssh tab whose login
shell says by OSC 7 it is in `beta dir` (`%20` in the URI, this host's
name), a file dropped: the box, Enter, the file there; C, the chooser at
`…/beta dir` (`after-0.png`), Enter, the file there. A shell whose second
OSC 7, a second later, names `elsewhere`: the chooser at home, Esc. The
first run of that case printed both in the same moment and was asked about
`elsewhere`'s folder, which is how the rule's limit above was found.

## FT30 · Smaller gaps closed (2026-11-20)

- **A pane's folder asked again while the drag stays** (FT6 asked for it
  at the drop, not when the drag came): `TmuxMode.dragOver` takes the
  time, and over the same pane a second after the last answer asks tmux
  again, the folder shown kept until the new answer is in. The mark keeps
  the answer's parts apart from the folder (`DropMark`), and asks no
  second question while one is out. A drag that stops moving sends no
  positions (XDND, OLE), so the folder is the one of the last second it
  moved; with `drop_uploads = "ask"` the box shows it before anything goes.
- **The progress, shorter**, so that a window of 80 columns holds it to
  its end: `big.bin 3/12: 120/512 MB, 45 MB/s, 9 s · click to cancel`,
  MB to a tenth under 10 and whole above.
- **The chooser lists a link to a folder.** `readdir`'s attributes are a
  link's own (`S_IFLNK`); each link in a folder is `stat`ed, which follows
  it, and listed when it leads to a folder; the listing is shown once the
  folder's end and every link's answer are in. A link to nothing, or to a
  file, is not listed.

`Chooser` and `Sending` are not in the application's unit suite: it runs
on node too, and both use the ssh package, which is native only. The
drop harness holds them.

**Tested** (`harness/drop.py`): the chooser's host folder gains `link to
alpha` and `dangling`; the chooser lists the first among the folders and
not the second (`ssh-chooser`'s `after-2.png`), the six cases that list
the folder re-pinned for the two links.

## FT31 · Tabs of OpenSSH's ssh send through ControlMaster (2026-11-20)

FT10: "The OpenSSH-client tabs on Linux get the same through
`ControlMaster` after step 4". On Linux OpenSSH's `ssh` is the default
client, so until now a drop or a pasted picture on most Linux ssh tabs
said it could not be sent.

**The tab's `ssh` a master** (`Main.controlled`, at the tab's start and
at each new tab of the window): for a host of the settings run with
OpenSSH, `-o ControlMaster=auto -o ControlPath=SOCKET -o
ControlPersist=no` before the rest of its command, SOCKET
`$XDG_RUNTIME_DIR/puritty-` and ten random hex digits, a tab each, gone
with the tab. Where the runtime folder is too deep for Linux's 108 bytes
with the 17 OpenSSH adds while it makes the socket (FT11), `/tmp`. A host
whose own config sets up a master already (`ssh -G` says `controlmaster`
is not `no` and a `controlpath`) is left as it is, and the helpers use the
user's master: another socket would be a second login, its second factor
included. Not on Windows: its OpenSSH has no masters.

**Side channels by helpers** (`Backend.withSshHelpers`): the pty's
backend gains the session's `side` inputs, each a helper `ssh` on pipes
that goes through the master: `ssh -S SOCKET -o ControlMaster=no -o
BatchMode=yes OPTIONS -s HOST sftp` for SFTP, `… HOST COMMAND` for an
exec; the host's options (port, user, key, jump) as the tab's
(`Hosts.sshOptions`). `BatchMode` makes one that finds no master fail
rather than ask for a password. Its output comes through the backend's
`read` as the session's `Side` notices do, raced with the pty's own read
(a race loses nothing a branch took, geng-lang `m3-os.md` OS28); a write
is answered `Sent 0` once the pipe has taken it, for the shell engine's
pacing; a subsystem whose helper ends having written nothing, its status
not 0, is `Refused` with what `ssh` said, so the shell fallback (FT18)
works as on the built-in client. Sending, the chooser and the picture
paste are unchanged above it.

A tab is an ssh tab, for the drop, the OSC 7 host and pictures from
files, when it has either client's host (`isRemoteTab`): before, a tab
of OpenSSH's `ssh` was taken for one on this computer, its drop pasted
paths and, with `[images] read_files` on, a program on the host could
have had a local file shown. `sideUp` takes an OpenSSH tab with helpers
as up.

**Tested.** `harness/drop.py`: `openssh-chooser` (a tab of OpenSSH's ssh,
no tmux: the chooser and the file sent) and `openssh-tmux` (a `tmux -CC`
pane's folder); `harness/sshwindow.py`: `paste-picture-openssh` (the
picture on the host, its bytes and mode 0600). Each case's sshd log has
one `Accepted publickey` against five to seven sessions: every helper
went through the tab's master. OpenSSH reads the user's own `~/.ssh`,
not `$HOME`'s, so these cases put a wrapper `ssh` first on `PATH` that
gives it a config of the case's; the first runs also met the socket
path's limit, under the harness's deep folders, which is how the `/tmp`
fallback came to be.


## FT32 · The remote folder picker, redesigned: survey and plan (2026-11-20)

Gilbert tried FT24's chooser on Windows (the test build of 5a08b39): "it
works. i find the directory-selection UI awkard … I find the
keyboard-only control limiting; no mouse?" and then: "we have the
opportunity to make a really good UI here, i might even say, the best. Do
a survey of different styles of directory/file selection UIs across OSes,
and even across time".

**The survey** is in `research/research_notes/folder picker survey/`, each
claim with its link: `os_dialogs.md` (Windows IFileDialog and the old
Browse For Folder tree, the Mac's panels, GTK, KDE, Qt's own dialog, the
desktop portal), `history.md` (Norton Commander, FAR, Total Commander,
Midnight Commander, XTree, Windows 3.x File Manager and its dialogs,
System 7's Standard File, NeXTSTEP, Amiga ASL and ReqTools, RISC OS's drag
to save) and `terminal_and_remote.md` (ranger, lf, nnn, yazi, fzf, zoxide,
VS Code's remote dialog, JetBrains, WinSCP, FileZilla, Cyberduck and
Transmit, MobaXterm, Termius, Tabby, iTerm2, kitty). Reddit and Stack
Exchange were out of reach, as in FT1; the users' voice is Hacker News,
GitHub issues, vendors' trackers and forums, and designers' own documents.

**What users say, in every era:**

1. A path you can type, always visible. GTK hides its field behind Ctrl+L
   and it is that dialog's longest complaint (#2443: "removing/hiding the
   address bar is very counter intuitive"); Tabby's SFTP panel had none
   (#5646).
2. Enter in a typed path goes there and does not choose it. GTK #268:
   "Hitting enter after typing the path closes the dialog and selects the
   path you just typed".
3. The default is what most people take. Microsoft's Windows 95 tests:
   intermediate users "usually saved all of their documents in the default
   directory"; Norton Commander's F5 filled in the other panel, so a copy
   was one Enter. Following the shell's folder is what users leave tools
   for (Tabby #10481, on MobaXterm).
4. Say exactly where it goes. Windows' "Select Folder" takes the
   highlighted subfolder, else the current one; FileZilla #2191 (critical,
   22 years): "I brought down a client's site overnight."
5. Places beat navigation: XTree's histories, NeXT's shelf, Default Folder
   (sold because System 7 had no recent folders), mc's hotlist, iTerm2's
   recent folders per user@host. Losing them is "absolutely maddening"
   (macOS).
6. A remote listing never blocks. mc takes 9 s for a folder of 1023 that
   `sftp` lists in 0.7 s, stat'ing each entry again (mc #5179); VS Code's
   remote dialog "takes 35 – 40 seconds" (remote-release #970).

**Five styles short-listed**, shown to Gilbert with screenshots: two panels
(Norton Commander, WinSCP Commander), one list with places and a breadcrumb
(Windows, KDE, Standard File), a path box over the list (VS Code's remote
dialog, iTerm2's recent folders), columns (NeXTSTEP, ranger), and dropping
on a folder you can see (RISC OS, MobaXterm's panel).

### What was decided

- **An overlay that opens with the drop**, not a docked panel: "i don't like
  the docked pane; I like the overlay that pops up when you perform the drag
  and drop." Columns are left out ("correct"): they take width, and each is
  another remote listing.
- **One list with places and a breadcrumb, a path you can type, and folder
  rows a drag can drop on**: "I like your proposal."
- **The destination is the folder you are in**, never the highlighted row:
  "Now (a) makes sense (the folder you're in)." Moving the highlight never
  changes where files go; opening a folder does. Dropping on a folder row
  sends into that row's folder, and the row says so while the drag is over
  it.
- **The send button names the destination** (Gilbert: "Send here" was
  ambiguous, "here" being the highlight or the folder). It reads `Send to
  site/   Ctrl+Enter`: as much of the path's end as fits a third of the
  box, `…/` before it when cut, the folder's segment in the breadcrumb
  drawn in the button's color.
- **Plain Enter goes into a folder; Ctrl+Enter sends** ("ok"). In a drop
  whose folder puritty found itself, FT28's Send / Another folder… / Don't
  send box stays, and "Another folder…" opens the picker there.
- **Typing filters the list** ("good"), as Total Commander and nnn do,
  rather than jumping to the first match.
- **Long paths** (Gilbert: "some Unix paths are very long"). The breadcrumb
  keeps its first segment (`/`, or `~` under the home) and as many of the
  last as fit, the middle a `…` that drops down the hidden ones; one name
  too long for its room loses its middle, not its end
  (`customer-portal-…-2026-11-20-final`); the full path is shown on the
  box's status line under the pointer, and the breadcrumb clicked, or `/`
  or `~` typed, becomes the path as text, which scrolls. The same rules for
  the drop question, the tmux pane label and the upload's note.
- **Bookmarks are per user@host**, toggled by the ☆ in the path bar or
  Ctrl+D for the folder you are in, or a folder row dragged onto the places
  column; removed by the ✕ beside one or Delete. They are settings, kept in
  the host's table of `config.toml` (`[hosts."web1"] bookmarks = [...]`),
  the table made for a host typed in a tab. Recent folders, only ones files
  were sent to, are kept in a state file beside the window state: they
  change with every send, and the settings file, which people keep under
  version control or sync, would change with them.

### The picker

The box is drawn with the dialogs' records (`Dialog`, `SettingsGui`), as
large as the window allows, nothing in it moving under the pointer while a
drag is over it.

- **Title**: what is sent and to which host, `Send report.pdf and 2 more to
  deploy@web1`.
- **Path bar**: the breadcrumb, each segment a button; ☆ or ★ at its right
  end; the filter, when one is typed, beside it.
- **Places**, a column at the left: the shell's folder (OSC 7, tmux) when
  known, Home, `/`, then Recent on this host and Bookmarks. The place the
  folder you are in is drawn marked.
- **The list**: `..`, then folders, then files, each by name with case not
  counted and hidden ones last; a folder that is a link shows where it
  leads; files are dimmed and can't be opened, and one with a dropped
  file's name is marked `◆ same name`. Size and modification time in
  columns.
- **Status line**: the full path of what is under the pointer, or what the
  listing is doing (`Reading… 1,200 so far`), or what went wrong in the
  server's words.
- **Footer**: New folder, Cancel, and the send button.

| action | mouse | keys |
|---|---|---|
| highlight | click a row, the wheel | Up, Down, PgUp, PgDn, Home, End |
| go into a folder | double-click | Enter, Right |
| go up | a breadcrumb segment, `..` | Backspace (no filter), Left |
| a place | click it | Tab to the places, or Alt+1…9 |
| type a path | the breadcrumb's blank end | `/`, `~` or Ctrl+L; Tab completes; Enter goes there |
| filter | — | any other character; Esc clears it |
| new folder | the button | Ctrl+N; a name, then Enter goes into it |
| bookmark this folder | ☆ | Ctrl+D |
| refresh | — | Ctrl+R |
| send | the button, or a drop on a row | Ctrl+Enter |
| cancel | the button | Esc with nothing typed |

No F-key or Alt+letter is the only way to anything: the program in the
terminal may own them.

Listings come a READDIR at a time and are shown as they come, folders
from READDIR's own attributes with no `stat` per entry except for links;
a folder listed once is kept for the box's life and shown at once when
gone back to, with Ctrl+R to read it again. Completion reads what is kept,
and lists a folder it has not seen without going there.

### First a working model

Gilbert: "make a working model of the UI that lets me play with it before
you hook it up into actually saving bookmarks and history and files."

So the picker is built first as the real code, `app/src/Picker.geng`, pure
as FT24's chooser was: told keys, pointer events and listings, it answers
what to list and what came of it. It is driven by a pretend host,
`app/src/PickerDemo.geng`: folders held in memory, each listing answered
after a delay (a slow one in pieces), a folder too big for the box
(`/usr/lib`, 2,000 entries), long names, a deep path, links, and a folder
not readable. `puritty --try-folder-picker` opens the picker at start over
the first tab with three pretend files, and every drop while it runs opens
it with the dropped ones; Send and Cancel say in the note what would have
happened. Bookmarks and recent folders live in memory only. Hooking it to
SFTP (replacing FT24's box), keeping bookmarks and recent folders, and the
long-path rules elsewhere come after Gilbert has used it.

## FT33 · The folder picker over SFTP, its places kept (2026-11-20)

FT32's picker replaces FT24's box: a drop on an ssh tab whose folder
puritty doesn't know, and "Another folder…" (FT28), open it over an SFTP
channel of its own, as the box did. `Chooser.geng` is gone.

**`PickerSftp`**, pure, makes each of `Picker`'s requests SFTP:
- a listing is `REALPATH` (`~` is the session's own folder, so `~/x` is
  sent as `x`), `OPENDIR`, then `READDIR` again after each part, every part
  handed to the picker as it comes, with the attributes `READDIR` gave;
- a link is the one entry with more: its attributes are its own, so a
  `STAT` says whether it leads to a folder and a `REALPATH` where (the
  client has no `READLINK`), and it is handed on when both are in. A link
  that leads nowhere is listed, not as a folder (FT30 left it out);
- a new folder is `MKDIR`, then gone into;
- the home is a `REALPATH` of `.` once the server is ready, for `~` in the
  breadcrumb and the places;
- what fails is told to the request it serves, in the server's words with
  the path; a channel refused or closed is said in the status line.

**Kept**, as FT32 decided:
- **Bookmarks** of a host of the settings are its table's `bookmarks`,
  written with `SettingsFile.change` (an edit in place, `config.toml.bak`
  first) when the picker closes having changed them, in the host's
  character set's text (`Schema` reads the key; a list of strings).
- A host `puritty ssh` reached has no table, and making one would put it
  in the host list. Its bookmarks are kept in the state folder instead,
  in `folders.toml` beside `recent.toml`, in a `[[hosts]]` table with
  `ssh = "user@host:port"`; a saved host's table there, for its recent
  folders, has `host = NAME`.
- **Recent folders** are the folders files were sent to on the host, five,
  newest first, whichever way the folder was found, in the same file: a
  folder is kept when its batch ends having sent anything (`sentRecent`),
  so a batch that sent nothing (SFTP off, the shell fallback off) leaves
  none. A path is a string when it is UTF-8, else `{ bytes = HEX }`.
- The file is read at start with the recent connections and each change
  reads it again first, so another window's are kept.

**Times** are in the computer's zone, by `Time.here`: its offset from UTC
now, so a time on the other side of a change to or from summer time is an
hour off. Geng's `Time` has no zone rules to do better. Accepted for now
(the user guide says so); reading the system's zone database is on the
roadmap.

**The state files are TOML.** `folders.toml` was first a file of
tab-separated lines and `recent.txt` (SG14) one of `host NAME` and `quick
TEXT` lines, each a format of puritty's own. puritty has a TOML package and
writes TOML already (`config.toml`, the saved windows' `RestoreFile`), so
both are TOML now: `Folders` an array `[[hosts]]`, each `host = NAME` or
`ssh = "user@host:port"` with arrays `recent` and `bookmarks`, `Recent` an array of tables
`[[connections]]`, each `host = NAME` or `quick = TEXT`. What a later
puritty might add (a table, a connection of another kind, a path of
another form) is passed over. Not `[saved.NAME]` tables: `Toml.Encode`
writes an empty `[saved]` header above them, which its own suite pins, and
an array of tables has none. With no `recent.toml` yet, an old `recent.txt` is read
once and written as one (`RecentFile.imported`, `Recent.fromOldText`); the
old file is left as it was, and a later start does not read it again. The
import is to be removed once the machines that had a `recent.txt` have
been through it. Tried on the built binary: a home with only `recent.txt`
(a quick connection, then a saved host) started with `recent.toml` holding
both, in order; `recent.txt` changed and puritty started again left
`recent.toml` as it was.

**Long paths elsewhere** (FT32's last rule). The tmux pane's label kept the
end of a long path a character at a time (`…ojects/site`); it now keeps
whole names after `/…/`, and a last name too long by itself loses its
middle, as the picker does. The drop question already wraps the whole path
over its lines, and the upload's note names no folder.

**Found while hooking it up.** `Array.get` reads a negative index from the
end: with nothing highlighted (-1), a later part of a listing highlighted
the last row, and Enter would have opened it. A row is now looked up by
`rowAt`, which answers nothing for -1. A link's target, a whole path,
took the name's room; a tag is now at most half the name's column, its
middle left out, and the link's own size (its target's length) is not
shown.

**Tested.**
- `harness/drop.py`, 26 cases, all passing. The chooser cases drive the
  picker by its keys now: Ctrl+L, Ctrl+A and the case's folder typed,
  Enter, a second for the listing, then Ctrl+Enter (`ssh-chooser` goes
  down to `beta dir` with Down and Enter first). Each file landed where it
  did with FT24's box; the pins differ only in the keys.
- Each case's report now ends with what was kept: the `bookmarks` line of
  the host's table and the lines of `folders.toml`. Every case that sent
  files has its folder as the host's recent one; `tmux-no-sftp`, which
  sends nothing, and `tmux-cancel`, cancelled, have none.
- `ssh-bookmark`, new: the folder typed, Ctrl+D, Esc. Nothing is sent, the
  log says "the bookmarks kept in the settings", and the host's table has
  `bookmarks = ["HOST"]`.
- `ssh-drop-on-row`, new (a `redrag:` step drags the case's file again):
  the picker open at the folder typed, the file dragged onto its `beta
  dir` row, which says "Drop into beta dir/" and the status line the whole
  path; it lands in `beta dir`, with no question, and that folder is the
  host's recent one.
- The pictures after each key showed the listing over the local sshd,
  `link to alpha/ → …/alpha` among the folders and `dangling → …/nowhere`
  dimmed.
- The unit gate's app suites, 446 (nine new, `picker`): Enter with
  nothing highlighted after a listing's second part goes nowhere; Down,
  Down and Enter go into the first folder; Ctrl+Enter sends the folder
  you are in; Ctrl+D bookmarks it and takes it off; `folders.toml` read
  back, a path not UTF-8 among them; the tmux label's three lengths. Two
  more (448) with the TOML files: `folders.toml` as written, and
  `recent.toml` read back with a connection of a later kind; one more
  (449), the old `recent.txt`'s lines read for the import. The
  picker's layout needs text widths, so the tests on node have a
  stand-in `Text` (`app/tests/stub/Text.geng`: half an em a character), as
  they have one for `Window`; and `FolderFile` is split as `RecentFile`
  is, the file's text in `Folders`, which the tests read.
- The Windows build (`app/build-windows.sh`) builds.

**The checks list holds** (2026-11-21), with geng-lang's newer checker
(fork `cce34a5c`). Two `meant` defaults in `Main.draw` were left undecided
when the picker's layer was added beside the dialogs': the input method's
spot, three `Maybe.withDefault`s each in the default of the next, and the
frame's layers, a `Maybe.withDefault` of an empty list for each. The
newer checker left them undecided too, so they are written away: the
spot is `spotOver`, a `when` over the picker's, a dialog's box's and the
search field's spots, and the layers that are up are kept by
`Array.mapAndKeepJust`, with no default to decide. The newer checker
found two more in the picker: `tailLabel` added 1 to `n` before testing
`n` against the path's names (the test now comes first), and the filter's
width summed `Text.width`, which it cannot bound, with a pixel size (each
now through `little`). `scripts/checks.sh`: 0 new, 0 gone.


## FT34 · The shell's commands are the same to every login shell (2026-11-24)

The code review's ST2. sshd runs a command as `$SHELL -c COMMAND`, so the
account's login shell parses each command before `sh` does. FT18's
commands were `sh -c '<script>'`, the script holding each name in single
quotes, then quoted again. That is read one way by POSIX shells only:

- fish reads `\'` and `\\` inside single quotes as escapes, so the
  doubly quoted `'\''` of a name with a quote put the rest of the
  script outside the quotes.
- csh and tcsh refuse a newline inside quotes, and every look script has
  one.

Run here (below), every upload failed under both. fish failed with a
parse error; tcsh with "Unmatched '".

Now the command is fixed, and the script travels on the channel's input:

    sh -c 'eval "$(dd bs=1 count=N 2>/dev/null)"'

Inside its single quotes there is no quote, backslash, newline or `!`,
so sh, bash, zsh, fish, csh and tcsh all hand `sh` the same string, and
no name is in it. `ShellTransfer.underSh` makes it from the script's
length, and `openCommand` writes the script first when the channel
starts, before an upload's bytes. `dd bs=1` reads a byte at a time,
exactly the script's length, so nothing after it is taken, and the bytes
after it are the script's own input, as they were.

**Tested:** `shell-transfer.py` can now run a case under another login
shell. sshd's `ForceCommand fish -c "$SSH_ORIGINAL_COMMAND"`, handed to
the account's own shell, passes the client's command whole to fish, as
a fish login shell would get it. fish 4.9.3 and tcsh 6.24.16 come from
nixpkgs. The new cases:

- `quotes-and-backslashes`: `it's.txt`, `a';echo INJECTED;'`,
  `back\slash` and `ends\`.
- The same with fish and with tcsh as the login shell.
- FT18's `odd-names` with fish and with tcsh.

| case | before | now |
|---|---|---|
| `quotes-and-backslashes` (sh-like login shell) | all four uploaded | the same |
| `quotes-and-backslashes-fish` | broken: fish's parse error | all four uploaded, bytes and times the same |
| `quotes-and-backslashes-tcsh` | broken: "Unmatched '" | all four uploaded |
| `odd-names-fish` | broken: fish's parse error | all three uploaded |
| `odd-names-tcsh` | broken: "Unmatched '" | all three uploaded |

26 of 26 pass. The 21 cases already pinned did not move, the 5 MB upload
among them.

## FT35 · A long name cut in a few measures (2026-11-24)

The code review's PS8. The picker's `middle`, which leaves out the middle
of a name or a path too wide for its place, tried one character fewer at
a time from the whole length down, measuring the whole cut string each
time: a name of L characters cost up to L measures of L characters. It
runs for each row's name and link target, each place, the status line and
the title, at every frame. A tmux pane's drop label (`TmuxMode.dropLabel`,
FT23) had the same loop twice: its last names dropped one at a time, then
the last name's characters one at a time, at every pointer motion of a
drag.

Now each is a search by halves for the most kept that fits (`keptFitting`
in `Picker`, `mostFitting` in `TmuxMode`), as the settings window's `fit`
is. A width that grows with what is kept gives the same answer as before.

The drop label also had a bug: a path of one name (`/name`) too long to
fit started from no last names at all, and `/…/` fit, so the label said
`Drop into /…/` and nothing of the name. Now one name is cut in its
middle, as the last of several is.

**Tested** (app suite, three new): the search itself (`keptFitting`, the
most that fit of 3,999, all, none); the drop label of a 4,000-character
name (`/…/` and 16 of its first characters, `…`, 28 of its last at 60
cells; before, `/…/` alone); and of a path of 1,500 names, the 21 last
that fit with the final one. **Measured** on node with a third case that
drew the picker with twenty folders of 4,000-character names: the three
took 129 ms before and 9 ms now. That case is not kept: natively
`Text.width` asks the renderer, which has no font in the test runner, so
every name fit and none was cut on Linux and Windows.

## FT36 · A listing's parts merged in, not sorted again (2026-11-24)

The code review's PS9. A folder's listing comes in parts, one for each
READDIR answer, and `listed` sorted everything received so far again at
each part: `sorted (before ++ l.entries)`. `Array.sortBy` makes each key
once a call, so every entry's key (its name decoded, lowered and joined
to its kind and whether it is hidden) was made again at every part, and
the sort, a bottom-up merge sort that only stops early on an array
already wholly in order, compared N log N times a part. A folder of N
names in parts of k cost N/k such sorts.

Now the cache keeps each entry with its key (`Listing.keys`, `Keyed`),
made once when its part came; a part is sorted alone and merged into what
came before in one pass (`mergedIn`, `mergeFrom`, into an
`Array.Builder`), an entry before an equal one of a later part as the
stable sort had it. What is shown is the same.

**Measured** (app suite, new): 20,000 folder names in 200 parts of 100,
out of order, the picker going to the folder: in order at the end, and
the test took 2,216 ms on node before; with the keys kept but the whole
still sorted with `Array.sortWith`, 938 ms; merged, 189 ms. Each part
still copies what came before into the new array and draws the rows
again (`highlightName`), a pass each, not a sort.

## FT37 · Names sorted and filtered as the host's character set reads them (2026-11-24)

The code review's PS7. The picker draws a name and completes a typed
path with the host's character set (`With.decode`), but it sorted and
filtered by the name's bytes read as UTF-8 (`Bytes.toStringLossy`). On a
host in EUC-KR every Hangul name read as U+FFFD: Korean names kept
READDIR's order among themselves, and a Korean filter matched nothing
("No name here has … in it") though the names were drawn right.

Now `Picker.answer` (and `listed`) takes the host's `With`, as `draw`
and `key` do, and an entry's key (FT36) is made from its name decoded
that way. The picker keeps the shown entries' keys beside them
(`keyed`), and the filter looks for what is typed in each key's name,
which is already lowered, so it no longer lowers every name at every
frame. Main passes the tab's charset (`fromHost`) for the SFTP picker
and the demo's `With` for the demo.

**Tested** (app suite, new): a host whose character set reads the byte
`A1` as `Zeta` and `B2` as `alpha`, neither UTF-8, listing `A1` then
`B2`: before, they stayed in that order and a filter `alp` showed
neither; now `B2` sorts first and `alp` shows `alpha` and not `Zeta`.

## FT38 · Two listings of one folder kept apart (2026-11-24)

The code review's PS6. A listing's parts were merged into the cache's
entry for its folder whenever that entry was not yet complete, whichever
request they came for, and either request's end marked it complete. Two
listings of one folder at once (Ctrl+R while it lists, a bookmark or a
crumb pressed twice, a typed path's peek beside a going) interleaved:
names twice, then, after the first ended, the second's next part began
from nothing, and the folder was shown and kept as that last part alone,
"complete".

Now each request's parts are kept by its id (`Picker.parts`), merged
there, and the cache's entry and the shown rows are written from that
request's own listing; a request's parts are dropped when it ends or
fails. The cache holds whichever listing of the folder wrote last, each
whole or marked incomplete.

**Tested** (app suite, new): `/x` listed as `a b` (more to come),
Ctrl+R (request 2), request 2's `a b`, request 1's `c` (its end), request
2's `c` (its end). Before, the picker showed `c` alone, complete; now
`a b c`, complete.

## FT39 · A shell upload's channels are its own block, not every one after it (2026-11-25)

The code review's ST9. A transfer keeps the 100,000 channel numbers from
its own (`Main` numbers later side channels after them), and when SFTP is
refused the shell fallback numbers its commands' channels within them;
but `Sending.owns` claimed every channel above the transfer's, with no
top. A chooser opened or a picture pasted while a shell upload ran had
its channel's events, `Refused` and `Ended` among them, taken by the
upload and dropped: the chooser waited for a listing for good. `owns` now
stops at the block's end, `Sending.refsKept`, which `Main` uses too. The
native app suite holds it (616): after SFTP is refused, refs 11 and
10 + 100,000 are the upload's, 10 + 100,001 is not; the old rule took the
last.

## FT40 · One version, packets joined once, a chatty login shell, and counts that add up (2026-11-25)

The code review's ST14 to ST18.

**ST14.** `Sftp` took a VERSION packet whenever it came, and `Transfer`
began its checks again at every `Ready`: in the middle of a batch the
targets were stat'ed anew, the file moving replaced, its handle never
closed and its job never counted. A second version is now `Broken` ("a
second version"), and `Transfer` begins its checks on `Ready` only while
it is `Starting`. `ssh-tests connection` holds it; the old code took the
second as ready again.

**ST15.** `Sftp.received` joined the bytes kept with each piece that
came, so a packet announced at up to 16 MiB and sent a kilobyte a channel
packet was copied whole for every piece, in the window's own loop. The
pieces are now kept apart with their total, the announced length read
from the first four bytes, and joined once the packet is whole.
`ssh-tests connection` feeds a version a byte at a time and holds that it
is read once whole; the old code read it too (the cost was the copies,
which no test times).

**ST16.** A shell job's status 0 was taken as done only when the whole of
its output, trimmed, was the number of the name written; a login shell's
startup files that print anything (an `echo` in `.bashrc`, which FT7
already notes is common) made every upload "the command did not say which
name it wrote", though it was written. The number is now read from the
output's last line. `shell-transfer.py`'s `startup-prints` (sshd's
`ForceCommand` printing "Welcome to the host" before each command): the
old code failed the upload; it is done now.

**ST17.** A shell upload that failed took its whole size off the total,
though the bytes sent stayed in what was moved: `run` was cleared before
`failJob` asked what was unsent. `ended` now gives back what the run had
sent. No case fails an upload part way through, so this is not held by a
test.

**ST18.** `Transfer.remaining` said it counted the file moving but did
not, so a broken stream's `Finished` was a file short of the jobs, and
`cancel` added it by hand; and a broken download's part here was left.
`remaining` counts the file moving, `cancel` no longer adds it, and a
broken stream removes a download's part (the host's cannot be, the
channel going). `ssh-tests connection` breaks a one-file upload once its
part is opened: the old code finished it 0 failed, it is 1 now.

## FT41 · A dropped folder that cannot be read is refused (2026-11-25)

The code review's ST26. A file in a drop that cannot be stat'ed is put
in `refused` with why, but a folder that cannot be listed was taken as
empty: made on the host, and the summary said everything was sent.
`Sending.jobsFor` now refuses it too, "a folder that can't be read here",
with the system's words. The native app suite drops a folder of mode 0
(Linux): the old code made one folder job and refused nothing (617).

## FT42 · SFTP turned off is a refused subsystem, not any refusal (2026-11-25)

The code review's ST19. FT18 says a host that has SFTP is never sent
through the shell, but `Connection.Refused` was told for a channel not
opened (`MaxSessions`, short of resources), for a session not yet
connected and for the `subsystem` request refused alike, and `Sending`
took each as SFTP turned off: "SFTP is turned off on this host (the
session is not connected)", or with the setting on, `exec` channels on a
host that has SFTP. `Connection` now tells a refused `subsystem` request
as `SubsystemRefused`, and `Backend` tells an OpenSSH helper for a
subsystem that ended having written nothing so too. `Sending` falls back
to the shell, or says SFTP is off, on that alone; a `Refused` is "The
host would not open a channel for the files (why)", and the folder
chooser's "The host would not open a channel to read the folders". The
native app suite refuses a transfer's channel as `MaxSessions` does: the
old code went to the shell (618).

## FT43 · The picker after its SFTP stream breaks (2026-11-25)

The code review's ST24, in part. When the folder picker's SFTP stream
stopped being SFTP, the requests waiting failed, but the source went on:
a later request was still made, its answer never came (`Sftp.received`
answers nothing once broken), and the folder showed loading for good;
and failing a request sent `Close` on the broken stream. The source now
keeps why it broke: a request after it fails at once with that, those
queued before the version came fail with it, and nothing more is sent.
The native app suite breaks the stream and asks a listing: the old
source queued it and answered nothing (619). Left: a listing begun
cannot be abandoned when the user moves on; it is read to its end.

## FT44 · A batch that has not started is shown, and can be cancelled (2026-11-25)

The code review's ST21, in part. The note bar showed a batch only once
its engine had said `Progress`, the first file opened, and a click on the
bar is the only way to cancel it outside the conflict question: an SFTP
subsystem that started but said nothing (a wrapper that hangs) left the
batch on with nothing on screen, and every later drop was told files are
still being sent, until the session ended. `Sending.progressText` now
shows a batch with no progress after a second, "starting to send N items
· click to cancel". A cancel while the server has not said its version
finishes the batch at once; one while its checks are unanswered still
waits for those answers, and nothing gives up `Starting` or `Checking`
on its own. The native app suite holds the text at 0.5 s and 1.5 s: the
old code showed nothing (620).

## FT45 · An upload's file read 256 KiB at a time (2026-11-25)

The code review's ST20. Each 32 KiB piece of an upload was an open, a
seek and a read of the file of its own; `File.read` answers up to 64 KiB,
so half of every read was thrown away and read again by the next
piece's open. Now the window reads 256 KiB (`Sending.readSize`) from the
piece's offset, gives the engine the piece, and `Sending` keeps the rest
with its file, offset and whether it reached the end (`readAhead`); the
next piece of that file at that offset comes from it (`Sending.held`),
with no open. A piece asked for anywhere else, or of another file, is
read as before. Both engines' pieces are 32 KiB: one open in eight.

**Measured** (a native program reading a 1 GiB file of random bytes as
the window does, an open, a seek and reads per piece; two runs each,
warm cache):

| | gmktec7 (Linux) | beelink1 (Windows) |
|---|---|---|
| an open per 32 KiB (before) | 488, 522 ms | 3,012 / 4,216 ms; 3,012 / 4,220 ms |
| an open per 256 KiB (now) | 245, 229 ms | 1,683 / 1,672 ms; 1,638 / 1,710 ms |

On Linux the reads were about a fifth of a local upload's time (383
MB/s, FT17) and next to nothing over a network. On Windows the reads
alone held an upload under 250–350 MB/s; they now cost about 1.7 s a
GiB, 1.3–2.5 s less. An upload's own speed was not measured before
and after.

**Tested.** `harness/drop.py` gains `pieces-sftp` and `pieces-shell`:
a file of 5,000,003 seeded random bytes dropped on an ssh tab, by SFTP
through the chooser and through the shell on a tmux pane; the host holds
its bytes. The bytes vary from piece to piece, where the larger cases'
files are holes, which a piece from the wrong offset would match. Both
fail with the kept bytes made to start one piece late (the file cut
short or wrong, and "the upload stopped before its end").

On gmktec7 every Nemo case had failed before dropping: Nemo's window
came 25 s after it started, the screenshot and the drag at about 8 s.
`drop.py` runs the file manager on a D-Bus session of its own but in
the user's `XDG_RUNTIME_DIR`, where the `gnome-keyring-daemon` that
session starts finds the desktop's and leaves `org.freedesktop.secrets`
unowned; the desktop portal waits on it, and GTK, in
`nemo_application_startup` (`g_dbus_proxy_new_sync`, gdb), waits on the
portal for GDBus's 25 s. Measured on a private bus, twice: the secrets
service and the desktop portal 25.0 s each to fail, the document portal
and gvfs about 10 ms; Nemo alone, no window at 24 s and one at 27 s,
and with a runtime folder of its own, one by 3 s. `file_manager` now
gives each file manager such a folder. The native app suite holds `held` and `localRead` over a
read of 40,000 bytes, its end among them (621); it fails with the same
planted fault.

## FT46 · The code review's ST27: what was left of the test gaps (2026-11-26)

ST27 named three gaps. Where they stand:

- **`Sending`, the module between the engines and the window**, had no
  test of its own. It has since gained native app tests for `owns` (ST9),
  the shell only on a refused subsystem (ST19, FT42), a batch not yet
  started (ST21, FT44), the read-ahead (ST20, FT45) and an unreadable
  folder (ST26); `harness/drop.py` drives it through the window and pins
  its summaries' words. New: an SFTP stream that breaks while the batch
  starts ends it once, as a failure that says so, its channel closed
  once; with `finish`'s once-only check taken out, the channel is closed
  twice and the test fails (622).
- **The SFTP parser's hostile cases**: a count of a million names in 120
  bytes was already refused; a second version (ST14) and a packet that
  comes a byte at a time (ST15) gained tests with their fixes.
- **The shell fallback under one login shell**: fish and tcsh came with
  FT34. `shell-transfer.py` adds dash and bash, the `quotes-and-
  backslashes` and `odd-names` cases under each; every file arrives as
  under fish. Its `nix_shell` took the first path `nix build` printed,
  which for bash is its manual, with no `bin/bash`: the session ended
  with nothing sent. It now takes the output that holds the shell.

## FT47 · A paste command's answer held to 4 KB (2026-11-26)

The code review's MA25. A picture pasted to a host (FT13) is written by
a command on a channel beside the session, which answers the file's
path. Whatever came on that channel was kept, each piece appended by
copying all before it, until the channel ended: a host whose shell
answered the command without end (or a hostile one) made memory grow
without limit, and the upload never ended, so no other picture could be
pasted in that tab. Now at most 4 KB of the answer, output and errors
together, is kept (`mostAnswer`); past that the channel is closed and
the paste said to have failed, "The host answered more than 4 KB to the
paste command, not a path".

**Tested**: sshwindow's `paste-picture-endless` runs the host's sshd
with a ForceCommand that answers the paste's command with `yes` and runs
every other as asked, and pastes a picture twice. Before, the second
paste was refused, "A picture is still being sent to the host"; now each
is closed and said to have failed.

## FT48 · A far host's OSC 7 is not a folder on tmux's host (2026-11-26)

The code review's TB16. A drop on a tmux pane goes to the pane's folder
by FT11's rules; the first takes the folder a shell said with OSC 7
(`pane_path`) when its URI names no host, `localhost`, or tmux's host,
and it was asked before the second, which says no folder for a pane
running `ssh` and the like (`blindCommands`). A pane running `ssh other`
whose far shell's prompt sends `file:///srv/www`, as many hand-written
prompts do with no host, had its drop's label say "Drop into /srv/www"
and the files went to that folder on tmux's host, where the second rule
would have said the pane runs ssh; a hostile far host could name any
folder it could guess. Now, in a pane running one of those commands, an
OSC 7 is taken only when it names tmux's host (`#{host}` or
`#{host_short}`); one naming none or `localhost` falls through to the
second rule.

**Tested** (the app suite, 636): under `ssh`, `file:///srv/www` and
`file://localhost/srv/www` give no folder and `file://box/srv/www` on the
host `box` gives `/srv/www`; under `bash`, `file:///srv/www` still gives
it. Before, all four gave `/srv/www`.

## FT49 · The places column scrolls, and its hidden rows take no click (2026-11-27)

The code review's PS19. The picker's places column (the shell's folder,
home, `/`, recent folders and bookmarks, 24 px a row) was cut by its clip
with no scroll: a place past its foot could not be seen, nor reached by
the mouse, nor seen when chosen with the keys, and its click box went on
below the column, so a click on the status line under it went to a
bookmark that was not drawn. Now the column has a first row
(`placesTop`): the wheel over the column moves it three rows a notch,
and while the places have the keys it keeps the chosen place in view
(`placesTopOf`). Only rows wholly inside the column take a click.

**Tested** (the picker suite): twenty bookmarks in a window 14 rows high;
a click just under the column asks for no bookmark, and after ten wheel
notches over the column a click on its first row asks for a bookmark's
listing. Before, the first went to a hidden bookmark and the wheel
scrolled the list instead.

## FT50 · Completion through a link, and Tab over every match (2026-11-27)

The code review's PS18. A typed path's folder is listed for completion
(a `Peek`), and the listing is cached under the path the host answered
by: for a folder reached through a link (`/var/www/` answered as
`/srv/www`), or typed as `~/…` before the home folder was known, that is
not the path typed, so completion never found it, and since the peek was
answered each further character asked for the whole listing again. Now
a peek answered by another path records the asked path's key against the
answered path (`answeredAs`), and completion and the peek look listings
up through it (`listingOf`). And Tab completed to the common prefix of
the eight names shown, not of all that match: with nine or more it could
complete past where they agree. `completions` now gives `all` the
matches, which Tab uses; the list still shows eight.

**Tested** (the picker suite): `/var/www/` typed and answered as
`/srv/www` with nine folders (`alpha1` to `alpha8`, `alpine`); `a` typed
asks nothing more, and Tab gives `/var/www/alp`; answered by the path
asked, Tab gives `/var/www/alp` too. Before, `a` asked for the listing
again and Tab completed nothing; by the path asked, Tab gave
`/var/www/alpha`.

## FT51 · A pointer's event finds its target without the frame, and the rows are kept (2026-11-27)

The code review's PS16. `pointer` and `dropTarget` took `(scene size with
p).hits`. That laid out and encoded every record of the box, times
formatted included, and then kept only the hits. And `rows`, the listing
with `..` and the filter applied, was made again at every call. With a
filter typed, that meant lowering and testing every name, several times
an event: once in `pointer`, once in the scene, and again in each `rowAt`.

- `geometry` is the scene's first half: the layout, the breadcrumb's
  places, the places column, the rows shown, the footer's buttons, the
  completions, the menu, and the hits. `sceneWith` draws from it, and
  `pointer` and `dropTarget` ask it alone. `scene` had no other caller
  and is gone.
- The rows are a field of the picker, `listing`, made by `relisted` where
  the folder, its entries or the filter change: going to a folder, a
  listing's later part, a filter typed, cut or cleared. `rows` reads it.

**Measured** natively (a scratch program over the picker, 20,000 names,
`1` typed as the filter, 120 by 40 cells): 1,000 presses and releases on
the rows took 2,280 to 2,310 ms before and 3 ms after, three runs each,
ending at the same highlighted row. 2,000 motions took 2,090 to 2,160 ms
before and 3 to 4 ms after. A motion reads no hit, and the build now
drops the geometry it does not use. The app suites pass, 683 of 683 on
node and natively.

## FT52 · The picker's boxes copy, cut and paste, and are drawn by the field the settings window draws (2026-11-28)

The code review's PS13, its first step, the folder picker's two boxes, the
path typed (Ctrl+L) and the new folder's name (Ctrl+N). Both took
`TextEdit.key`, so the selection keys made a selection, but:
- **Copy and cut lost the text.** `Copied` kept the edit and dropped its
  text: Ctrl+C put nothing on the clipboard, and Ctrl+X deleted the
  selection without it reaching the clipboard.
- **A path could not be pasted.** `PasteAsked` did nothing.
- **The selection was not drawn**, so Ctrl+A and then a letter replaced
  the whole path unseen.
- **The name box had no clip and no scroll**, so a long name ran out of
  the box over the list with the caret out of sight. Neither box drew an
  input method's preedit.

**Built.**
- `Picker.Step` has `clip`: `CopyText` with what was copied or cut,
  `PasteWanted`, or `NoClip`. Main serves it as the terminal's own copy
  and paste are served: the text made the clipboard's (`toOwn`), or a
  paste asked (`toPaste`), the picker's keys now going through `owned`.
  The pasted text comes back to `Picker.pasted`, which puts it in the box
  being typed in, in place of the selection, with its control characters
  dropped, and completes a path as one typed is. A paste the picker asks
  for is text only, never a picture (`pickerUp`).
- `SettingsGui.field` is the one field: `typingField`'s, with `hidden`
  for a secret and `frame` for a caller that frames a label beside it.
  `typingField` is now a call of it. Both picker boxes draw with it, with
  the selection, the scroll and its `…` at a cut end, and what the IME
  composes, which `Picker.draw` now takes from Main.

**Tested.** `harness/pickerfield.py` (new) drives `--try-folder-picker` on
Xvfb: Ctrl+C of the whole path and Ctrl+X of its last three characters,
read back with xclip, were empty before and are `/srv/www/site` and `ite`
now. Its pictures show the selection drawn, a pasted path, and a long name
clipped with its end cut, where before it ran past the box. An app test
holds `clip` for Ctrl+C and Ctrl+V and `pasted`'s text, control
characters dropped (685).

**Then the rest onto it** (PS13's second step). `field` gained `focused`
(no caret where the keys are elsewhere) and `placeholder` (drawn dim while
nothing is typed or composed). The dialogs' field (a password, a
passphrase, a keyboard-interactive answer, a tab's name), the search bar
over the scrollback, and the settings window's search field draw with it
now, so all five of puritty's one-line fields are one drawing. Pictures
of each before and after, on Xvfb: the search bar's long query ran out of
its box with the caret held at the edge, and now scrolls with `…` at the
cut start; the rename dialog, the settings search and the empty search
bar look as they did.

## FT53 · The folder picker speaks the settings window's language, Korean among them (2026-11-29)

The code review's PS24. The settings window went through `Words`, English
and Korean; the picker's every word was an English literal, its plurals
built by hand ("1 item", " and 1 more"), and its places' headings told
from the "Ctrl+D adds this folder" hint by comparing a row's label with
"Recent" and "Bookmarks", which a translation would have broken. The
settings window wrote a number's unit in the schema's English in the
Korean window ("25000 lines"), and the search bar's placeholder was
"Search" whatever the language.

A `Picker` keeps its language (`lang`, given to `open` by `Main` from the
locale, as the settings window takes it), and every word it shows is a
`Words` key, 33 of them, `picker.*`, with their placeholders: the title,
the tips, the places and their headings, the columns, the buttons, the
problems, the counts, "Drop into", "Reading…". A place row has `heading`,
so a heading is told by its kind. The send button's fitting (`tailLabel`)
fits the words around a path in either order, since Korean puts the path
first. The settings' `cells` and `lines` are `unit.cells` and `unit.lines`
in Korean (칸, 줄; `ms`, `pt` and `MB` stay), and the search bar takes its
placeholder from `window.searchPlaceholder`.

One app test, 799, and the tables' own (Korean has every key English
has). On Xvfb with `--try-folder-picker`, `LANG=ko_KR.UTF-8`: the title
`logo.png 외 2개을(를) me@demo-host(으)로 보내기`, 셸의 폴더, 홈, 최근, 북마크,
이름, 크기, 수정한 때, ◆ 같은 이름, 항목 7개, 새 폴더, 취소, and the send button
`/srv/www/site/(으)로 보내기`; with `en_US.UTF-8`, the picker as before.

## FT54 · The picker's times in the zone's rules (2026-12-01)

The roadmap's "Time zones' rules". The picker's modified times went through
`Time.here`, asked once when puritty started, which gave the offset at that
moment and nothing else. A file modified in July was shown in December an
hour off in a zone with summer time, and a puritty left running across a
change to or from summer time showed every time with the old offset.

`Time.here` now gives the zone with its rules (geng-lang Dnene88,
`docs/time-zones.md`): the system's time zone database on Linux, Windows'
own rules on Windows. `zonedText` is unchanged, and a July time now has
July's offset. `chooserIo` asks `Time.here` again each time the picker
opens, when it opens the picker's SFTP channel, so the zone is the one in
force then.

**Tested:** the app suite's "a modified time in July has July's offset and
one in January January's", in `CST6CDT,M3.2.0,M11.1.0`: 2025-07-02 12:00 UTC
is `07:00` and 2025-01-02 12:00 UTC is `06:00`. Under the old `here`, both
would have had one offset. The zone itself is checked in geng-lang
(`time-zones.md` TZ6): every zone against Python's `zoneinfo`, and `here`
natively, on the BEAM, on node, under Wine and on beelink1.

## FT55 · Step 6 begun: the file tab, decided and designed (2026-12-01)

FT5's first question was left open in FT6, and FT32 since spent part of
its premise: Gilbert chose an overlay over a docked pane for the picker.
Asked again with that in mind, his answers (2026-12-01):

- **A tab in the bar** (FT2's C), not a panel beside the terminal and not
  an overlay over it. Full width; the terminal's size never changes; a
  transfer goes on while the terminal tab is shown.
- **Two panes, this computer's and the host's**, copied between, as
  Norton Commander and WinSCP's Commander do (FT5 question 7's leaning:
  the same view on Linux and Windows, no GTK or Explorer dialogs).
- **A working model first**, as the picker had (FT32), driven by a
  pretend host, before it is hooked to SFTP and real transfers.

What follows is the design. Where it says *leaning*, it is a choice made
here for the model, for Gilbert to try and overrule.

### The tab

- **Opened from an ssh tab**: the tab menu's **Files** and `[keys] files`,
  Ctrl+Shift+E by default (Ctrl+Shift+F is search). It opens beside its
  ssh tab, named `web1 · files` with a folder mark; a second press on the
  ssh tab shows the file tab it already has, so a session has one. From a
  file tab, the same key goes back to its terminal tab.
- **Its connection is its ssh tab's**, on an SFTP channel of its own (as
  the picker's is, FT33). *Leaning:* closing the ssh tab asks first when
  the file tab has transfers under way, and closes both; a file tab
  doesn't hold a connection open by itself.
- A local tab has no file tab: its files are already the computer's.

### The panes

Local at the left, the host at the right (WinSCP's default; the
direction a user reads "from here to there"). Each pane is the picker's
list (FT32) without its places column, title and send button:

- **The path bar**: the breadcrumb with its long-path rules, ☆ for a
  bookmark, and ▾, which drops down the **places** (FT32's places,
  per pane: on the host the shell's folder, home, `/`, recent folders and
  bookmarks; here home, Desktop, Documents, Downloads, and `/` on Linux or
  the drives on Windows). Places are a menu, not a column: two columns of
  places would take a third of the width. Alt+Down or Ctrl+P opens it.
- **The list**: `..`, folders, files, hidden ones last; Name, Size,
  Modified. Unlike the picker's, files are not dimmed: they are what is
  copied.
- **A pane's status line**: what is under the pointer, or what the listing
  is doing, or the count (`48 items · 3 selected, 12.4 MB`).
- **The pane with the keys** has its path bar drawn in the accent color;
  Tab goes to the other, as does a click.
- *Leaning:* the host's pane opens at the shell's folder when puritty
  knows it (tmux's pane path, OSC 7; FT23, FT29), else home; the local pane
  at the last local folder used with this host, else home. The place it
  came from is the one drawn marked in the places menu.

### Choosing what to copy

The FT32 rule, kept and carried over: **where files go is the other
pane's folder, never a highlighted row in it.** What is copied is the
**selected** rows, or the highlighted row when none is selected.

| action | mouse | keys |
|---|---|---|
| highlight | click a row | Up, Down, PgUp, PgDn, Home, End |
| select one more | Ctrl+click | Space or Insert (and down one) |
| select a range | Shift+click | Shift+Up, Shift+Down |
| select all, none | — | Ctrl+A; Esc with nothing typed |
| go into a folder | double-click | Enter, Right |
| go up | a breadcrumb segment, `..` | Backspace, Left |
| the other pane | click in it | Tab |
| places | ▾ | Alt+Down, Ctrl+P |
| type a path | the breadcrumb's blank end | `/`, `~`, Ctrl+L; Tab completes |
| filter | — | any other character |
| copy to the other pane | drag to it, or the button | F5, Ctrl+Shift+Right or Left (toward the other pane) |
| move to the other pane | Shift+drag, or the button | F6 |
| rename | the button | F2 |
| new folder | the button | F7, Ctrl+N |
| delete | the button | F8, Delete |
| refresh | — | Ctrl+R |
| bookmark the folder | ☆ | Ctrl+D |

F-keys are fine here, unlike in the picker, which is over a terminal whose
program may own them: a file tab has no program. Each still has a button
and a second key.

### What asks first

- **A copy or move by key or button** asks once, in a box that says what
  and where: `Copy 3 items (12.4 MB) to this folder on deploy@web1:` over
  the destination's path, which can be edited, Enter to go, Esc not to.
  (Tab completing it, as the path bar's does, is not built yet.)
  FT32's "say exactly where it goes" (FileZilla #2191). A **drag** onto
  the other pane or a folder row asks nothing: the target is drawn while
  the drag is over it, as the picker's rows are.
- **A name already there** is the conflict question the drop has
  (`Sending`, FT25): Replace, Keep both, Skip, Replace if newer.
- **Delete always asks**, naming what and where (`Delete stylesheets/
  from deploy@web1:/srv/www/site?`) and that it can't be undone: SFTP has
  no wastebasket. Saying what a folder holds (`The folders hold 310
  more.`) needs a listing of each, and is not built yet. On the
  local side too, *leaning*, though the system's wastebasket would be
  possible; one rule for both panes is easier to trust.
- **A move** is a copy, then the sources removed only where each copy
  ended well; a move within one pane is a rename (`posix-rename`, or the
  local rename).

### Transfers

They run in the tab's background (`Sending`'s batches and
`Ssh.Transfer`), and a strip above the footer shows the one under way:
the file, `3 of 12`, bytes done of the total, the rate, the time left,
and a cancel; queued batches as a count beside it. Its tab's title marks
it (FT6) while another tab is shown. A finished batch leaves its outcome
in the strip until the next begins, and the panes list again the folders
it wrote into.

### Opening a file

Enter or a double-click on a file does nothing yet, and the status line
says that opening a file comes with remote edit (step 9). *Leaning:* a
local file opens in its program then too.

### The working model

As FT32's was: the real code, pure, driven by a pretend host.

- **`app/src/FileView.geng`**: the two panes, the boxes, the strip, told
  keys, pointer events, listings and transfer progress, answering what to
  list, make, rename, delete and copy. Each pane is a `Picker` in a new
  browsing role, so the list, the breadcrumb, the typed path, completion
  and the filter are the picker's code, not a second copy.
- **`app/src/FileViewDemo.geng`**: two pretend trees, the computer's and
  the host's (`PickerDemo`'s, which has the slow folder, the big one, the
  long names and the links), answering after a delay; a copy runs as
  pretend progress at a few MB/s and then is in the tree, so the strip,
  the conflict question and the relisting can be tried. Nothing touches a
  real file.
- **`puritty --try-file-view`** opens the file view at start, drawn over the
  whole window under the tab bar, Ctrl+Shift+E going between it and the
  terminal. Being a tab of its own comes with the hook-up, after Gilbert
  has used the model.

### The model, built (2026-12-01)

As designed above, with these differences: the progress strip shows from
the first progress, not after a second (the pretend copy runs at 8 MB/s,
so most copies would show none); a key or a click clears a finished
job's line from the strip, not a failure's.

- **`Picker` in a browsing role** (`Picker.browse`): the pane is drawn in
  an area it is given (`placedIn`), without the title, the places column
  or the footer; its places are a drop-down from ▾ at the path bar's end
  (Ctrl+P, Alt+Down), as tall as its rows; a `usual` field of `Places`
  adds this computer's Desktop, Documents and Downloads after `/`. Rows are
  selected by Space and Insert (and down one), Ctrl+click, Shift+click and
  Shift+Up or Down from an anchor, Ctrl+A; Esc lets go of the places, then
  of the selection, and never closes the pane. A press on a selected row
  keeps the selection, so that the selection is what a drag takes; on
  another row it lets go of it. `picked` is what a command works on, the
  selected entries, else the highlighted row, never `..`. Enter on a file
  answers `Open`, which the view says comes with remote edit. A folder
  read again keeps the selection, and when the highlighted row is gone (a
  delete) the highlight stays at its place; after a rename the new name is
  highlighted.
- **`FileView`** holds the two panes, the copy, move, delete and rename
  boxes, the conflict question (R, K, S, N, Enter, Esc, and its buttons),
  the strip (the file, `n of N`, bytes of the total, the rate, the time
  left, a bar and Cancel), and the footer's buttons, whose arrows point the
  way a copy goes. A press in a pane keeps the pointer until it is let go
  (`holder`): a drag of rows over the other pane marks the row or the
  folder it would land in (`Drop into img/`, the status line `Drop to copy
  to /srv/www/site/img`), and letting go there copies, Shift moving.
  Each finished job lists again the panes in the folders it wrote in.
- **`FileViewDemo`**: the computer's pretend home (a holiday folder of 24
  pictures, a 96 MB download to try Cancel on) and `PickerDemo`'s host;
  copies and moves walk folders, keep the modification times, and answer
  the conflict question as `Ssh.Transfer` does, keep both as `name
  (2).ext`.
- **`puritty --try-file-view`** opens it over the terminal;
  Ctrl+Shift+E goes between them.

**Tested.**

- The app suite's `file view`, eight cases against the pretend machines
  (844 in all, from 836): the panes open listed; two rows selected with
  Space and copied with F5 and Enter land in the other pane's folder; a
  name already there asks and K keeps both as `logo (2).png`; F6 moves;
  Ctrl+Shift+Left from the host's side copies to the computer; Delete asks,
  Esc deletes nothing, Enter deletes and the highlight stays at its place;
  F2 refuses `a/b` and renames `css` to `styles`, highlighted after; Tab
  goes to the other pane, and F5 with nothing highlighted asks nothing.
- `harness/fileview.py`, on Xvfb at 1372×724: the pictures of each step
  (opened, a selection, the copy box, the strip, the conflict question,
  keep both, a drag onto `img/` and the copy in it, the rename box, the
  delete box, the places' drop-down, the terminal and back) were looked
  at. The folder picker's own pictures (`harness/pickerfield.py`) are as
  before.
- `geng checks` over the program: nothing new, nothing stale. The picker's
  double click compared two clock readings by `-`, which the checker
  could not hold within `Int` once the file view called it with a time it
  did not bound; it is `Clock.since` now, which is also right across the
  clock's wrap (`docs/rhel8-etx.md` RE11).

**Not yet**, for the hook-up after Gilbert has used it: being a tab of its
own beside its ssh tab, `[keys] files`, the panes over SFTP and this
computer's files (`Ssh.Transfer` and `Sending`, the local side through
`Os`, Windows' drive letters), completion in the copy box, what a deleted
folder holds, and files dropped from the system on a pane.

## FT56 · Each side says whose it is; a language of puritty's own (2026-12-02)

Gilbert, trying the model on beelink1 (2026-12-02): the two panes should
say which host is which, "enough for the user to be certain"; and puritty
needs a setting for its own language, since a computer set to prefer
Korean is sometimes one he wants puritty in English on.

- **A head over each pane**: `This computer` and the computer's name at
  the left, `Host` and `user@host` at the right, each with a mark of its
  own color (green for this computer, amber for the host) so the two
  never read alike at a glance, and the head of the side with the keys
  lit, its frame in that color. The name is the system's:
  `/proc/sys/kernel/hostname` on Linux, `COMPUTERNAME` on Windows
  (`Platform.machineName` says where, `Main` reads it once as the window
  opens; the node test build has no `Os` to read with); empty when it
  cannot be read, and the head then says `This computer` alone.
- **`[window] language`**, `"en"` or `"ko"`, on the settings window's
  Text & language page as Language: the language of the settings window,
  the host list, the folder picker and the file view, over the system's
  (`Words.langFor`). It is a setting of its own, not `[font] language`,
  which is the forms Han characters are drawn in and keeps following the
  system. A picker or file view opened after a change speaks the new
  language, and the settings window redraws in it, its title too, the
  moment it is chosen there or written in the file. A value
  other than the two is reported in the title, as any setting's is, and
  the system's language used.

**Tested.** The app suite's Schema case "`[window] language` chooses
puritty's own words over the system's" (845 in all, from 844): `en` gives
English on a Korean system and `ko` Korean on an English one, unset gives
the system's, `[font] language` stays unset, and `fr` is reported and
left unset. `harness/fileview.py` takes a language and the setting
(`harness/fileview.py ko_KR.UTF-8 en`); its pictures were looked at in
English, in Korean, and on a Korean system with `language = "en"`, where
every word of the view is English.

Gilbert, the same day: the settings window should change language the
moment one is chosen, "esp. for choosing the language". It now works its
language out from the settings it holds each time it draws
(`SettingsProgram.speaking`), and gives its title again when that
language changes, so a second `puritty settings` still finds it.
`harness/settings.py`'s `language-chosen` case starts the window in
Korean, chooses English in it, and pins the file; its picture, taken
after the choice and before anything else, is in English.

## FT57 · The hook-up, step 1: the panes over the host and this computer (2026-12-02)

Gilbert, 2026-12-02, after the heads and the language: "proceed with
development". FT55's *Not yet* is three steps: the panes over real files
(this one), copies between them, and the file view a tab of its own.

**Where it lives.** A tab's file view is its session's (`files`, beside
`sending` and `choosing`), as each talks to its own session: a tab not
shown is answered with its session swapped in (`atTab`), so the view's
channels are answered there too. Ctrl+Shift+E on an ssh tab of puritty's
own opens it, and goes between it and the terminal after; on a tab of
this computer, or of OpenSSH's ssh, it says why there is none, in the
note bar. Being a tab of its own is step 3; until then it is drawn over its
ssh tab, as the working model was, and `--try-file-view` puts the working
model on the first tab.

**The host's side**, over two SFTP channels of the tab's session:

- the panes' listings and new folders on one, `PickerSftp` as the folder
  picker has it, so the host's names are read in the tab's character set
  and links are followed as there (FT30);
- renames and deletes on the other, `FileOps` (new): one operation at a
  time, a request at a time. A delete looks at each name with `LSTAT`; a
  folder is read (`OPENDIR`, `READDIR` to its end), what it holds removed,
  deepest first, then the folder (`RMDIR`); a link is removed, never what
  it leads to. It stops at the first refusal, saying the path and the
  server's words. A rename is `posix-rename` where the server has it.
  `FileOps` also walks folders (`STAT`, following links, 32 deep at most),
  for the downloads of step 2.

**This computer's side**, `FileLocal` (new), with `Os`: a folder listed
with each entry's `linkMetadata` (a link's by what it leads to, and where),
`Directory.create`, `File.move` refused when the new name is taken, and
`Directory.removeAll` (which walks by handle on Windows and never into a
junction, §OS57). Its paths are the picker's, `/` between names. **On
Windows a drive is a folder of `/`**: the pane's `/C:/Users/me` is
`C:/Users/me` to Windows, and `/` lists the drives there are, so the
breadcrumb, the typed path and `..` need nothing of their own. The home is
`HOME`, else `USERPROFILE`; the places add Desktop, Documents and
Downloads where they are.

**What the model taught**, changed in the picker's browsing role:

- **F7 stays in the folder**, the new one highlighted, as mc's and Total
  Commander's do. The folder picker still goes into a folder it made: there
  the new folder is where the files go.
- **A rename clears the filter**: a file found by typing `old` and renamed
  `new name.txt` was hidden by the filter that found it.
- **Esc lets go of the filter before the strip's line**; it went to the
  line first, so the filter stayed.

**Not yet:** a copy or a move between the panes says it comes with step 2.

**Tested.**

- `harness/fileviewhost.py` (new): puritty's own ssh to a local sshd with
  OpenSSH's `sftp-server`, the host's pane at the folder the shell names by
  OSC 7, the computer's at the harness's `HOME`. On the host a file is
  renamed, a folder holding a folder and two files deleted, a folder made;
  on this computer the same. The folders afterwards hold exactly what they
  should, and the pictures were looked at.
- The app suite's file view, 10 cases (847 in all, from 845): F7 in a
  pane stays and highlights the new folder; a file found by the filter and
  renamed is highlighted with the filter let go of.

### Step 2: copies and moves between the panes (2026-12-02)

**`FileCopy`** (new, pure) runs one copy or move: `Ssh.Transfer` on an
SFTP channel of its own, opened when the copy begins and closed when it
ends, its events made the view's (the strip's progress, the conflict
question, the end), and a file read for an upload `readSize` at a time,
the rest kept for the next piece, as `Sending` does (FT45).

- **To the host**: the uploads are `Sending.jobsFor`'s, a drop's own, made
  per name, so that each name's jobs are known: a folder is made and what
  it holds sent after it, a link to a folder inside one not followed, and a
  name the host's character set can't write refused, saying so.
- **From the host**: `FileOps` walks the names first (a folder before what
  it holds, links followed, 32 deep at most); then this computer's folders
  are made, and each file is a download by way of `.NAME.puritty-part`
  beside it, with what is there already for the conflict question and the
  first free `NAME (n).EXT` for keep both.
- **A move** is a copy, then each name removed where it came from only
  when every file it held arrived; one that failed or was skipped stays.
  *Not so until FT60:* what was never made a job was removed with it.
  The view hears the move ended once the removal has, and a removal that
  failed says the files were copied but not removed.
- **One copy at a time**; a copy asked while one runs waits its turn, and
  Cancel takes a waiting one out, or stops the walk, or the copy under way
  (its part removed, as `Ssh.Transfer` does).

**Frames.** A frame for each of a copy's channel events held a 300 MB
download to the frames' pace. The strip is told the progress at most every
150 ms, and the events of a copy's channel draw only when its step changed
something shown. Measured on nene to a local sshd, 300 MB of random bytes,
from the key to the whole file there:

| | before | after |
|---|---|---|
| download, the view shown | 40.7 MB/s | **219.3, 219.5 MB/s** |
| download, the terminal shown | 221.0 MB/s | 220.9 MB/s |
| upload, the view shown | 80.6 MB/s | **174.5 MB/s** |

The upload's first figure was a bug of its own: a piece found in what was
read ahead replaced what was kept with that piece alone, so every next
piece read the file again. The drops' 318 MB/s (FT45) was measured another
day on another build; the two have not been run side by side.

**Tested.** `harness/fileviewhost.py` now also copies a file and a folder
of folders to the host, copies the file again and answers the question
Keep both (`keep (2).txt`), copies a file and a folder from the host,
moves a file from it, and copies a 30 MB file of random bytes; every copy
holds its source's bytes, the moved file is gone from the host, and the
big file's time is kept (to the second, as SFTP carries it). The pictures
were looked at: the copy box, the conflict question, the strip's progress
and its end.

**Not yet** (step 3 and after): the file view a tab of its own; completion
in the copy box; what a deleted folder holds, said before; files dropped
from the system on a pane; a copy within one pane.

### Step 3: a tab of its own (2026-12-02)

The file view is a **tab in the bar after its ssh tab**, `web1 · files`,
not a second kind of session: the two share the ssh tab's session, and
showing one or the other is whether its view is drawn (`files.shown`).
That keeps one connection, one set of channels, and the session's own
handling of a tab not shown (`atTab`) for both, which is FT55's "its
connection is its ssh tab's".

- **In the bar** a tab with a file view has a second mark after it, of
  an id of its own below every tab's (`fileMark`, −id−1), drawn in the
  tab's color, active when the view is shown; `↕` begins its name while a
  copy runs or waits. The bar counts the marks, so one ssh tab with its
  file view shows the bar, and the terminal is laid out again when the bar
  comes or goes.
- **Keys and the mouse**: a click on either mark shows it; the next and
  previous tab keys go through the marks in the bar's order, a file tab
  among them, from the file view too (the tab keys are taken before the
  view's); Ctrl+Shift+E goes between the two. Ctrl+Shift+W, or the middle
  button where it closes tabs, closes the file tab alone, its channels
  with it; not while a copy runs or waits, which the note bar says. A
  double click on the file mark renames nothing.
- **`[keys] files`**, Ctrl+Shift+E by default, in the settings' Keys
  page; empty for none.
- **OpenSSH's ssh**: the file view works through the tab's master
  connection, as drops do (FT31); `harness/fileviewhost.py --openssh`
  runs every step so.
- **The guide**: `docs/user/file-view.md` (new), in the site's guides
  after file-transfer.

**Tested.** `harness/fileviewhost.py`, both ways (`--openssh` too): the
bar shows `test` and `test · files`; Ctrl+PgUp shows the terminal and
Ctrl+PgDn the files; Ctrl+Shift+E goes back; Ctrl+Shift+W closes the file
tab and the bar goes with it; Ctrl+Shift+E opens it again. Three pictures
were looked at, of the run with puritty's own ssh: the files' tab, the
terminal's and the bar gone; the `--openssh` run's folders and bytes were
checked, and its pictures not looked at. `harness/fileview.py`, the
working model, was run, and its pictures not looked at.

*Corrected by FT58:* the note that a copy is under way was drawn under the
file view, so a refused close said nothing.

Closing the ssh tab while its session is open asks first, as it did; the
question now also says that a copy under way in its file view would stop
(FT55's leaning). *Corrected by FT58:* that is a tab of puritty's own ssh.
A tab of OpenSSH's is an idle shell to TB7, so it, or its window, closes
unasked, a copy with it.

**Not yet:** the tab menu has no Files item; the file tab is not restored
with the others (`[tabs] restore`).

## FT58 · Closing a file tab from its menu, and boxes over the file view (2026-12-02)

Gilbert, using it on beelink1: the right-click menu on `host · files` needs
a "close this tab"; and the window's close button, pressed with the file
tab shown, seemed to do nothing, since its question was on the host's tab.

- **Close this tab**, after Tab color…, only in the menu over a file tab
  (`Menu.popup`). It closes the file tab as Ctrl+Shift+W does, and nothing
  when a file tab is no longer the one shown, so it never closes an ssh
  tab. Windows shows the menu itself; on Linux puritty's was painted into
  the terminal's cells, under the file view, and is drawn over it now
  (`menuDrawn`, where `Menu.press` looks for it).
- **A box over the file view has the keys.** `FilesUp` came before the
  close question, the rename and color boxes in `dialogUp`, so a box up
  over it was not drawn, and what was typed went to the view. It is last
  now, and gives way to the menu. The view stays drawn under the box.
- **The note bar is drawn over the file view**; a close refused because a
  copy is under way said nothing anyone could see.

**Tested.** `harness/fileviewhost.py`, on Linux, six pictures looked
at: the window's close button (`WM_DELETE_WINDOW`) asks over the file tab
and Esc keeps the window; a rename typed in its box, with the view's
filter left empty; the menu over the file tab, Close this tab by its keys,
and a middle click, each closing the file tab alone; and Ctrl+Shift+W
during a conflict question, refused with its note. The app suite is 848,
from 847. Not run on Windows: its own menu, and its close button.

## FT59 · A copy under way is asked about with either ssh (2026-12-02)

Gilbert, of FT58's correction: ask first. Closing a tab, or the window,
asks when a file view has a copy under way or waiting, also where the tab
is an idle shell to TB7, as one of OpenSSH's ssh is; the window's question
says so of each tab, shown or not. `[tabs] ask_before_closing = false`
still never asks.

**Tested.** `harness/fileviewhost.py`, both ways: with the conflict
question up, the window's close button and Ctrl+Shift+W on the ssh tab
each ask, and Esc keeps them. The four pictures were looked at. Not run:
a copy in a tab that is not shown, and Windows.

## FT60 · The file view loses and overwrites nothing (2026-12-02)

Read back by its author before the next step, the file view's copies had
faults that lose files, or let a host write where it should not. Each was
reproduced first: `harness/filesafe.py` (new) failed all five of its cases
on 108bc55, and passes them now.

- **A move deleted what it had not copied.** A name went once its jobs
  were done, and what is refused never becomes a job: a name the host's
  character set can't write (deleted outright, having no jobs), and a link
  to a folder inside a folder. The folder then went whole, with anything
  added to it meanwhile. Now a name with anything refused under it stays;
  and a move removes **the files it copied, one by one, then the folders
  that leaves empty** (`FileLocal.prune`, `FileOps.Prune`), so that what
  was not copied is never removed, whatever else is wrong.
- **A chosen link to a folder** is copied, and the link and what it leads
  to are left; the strip says so. A walk of the host's folders no longer
  follows one inside a folder, as an upload does not.
- **Names that become one.** Two of the host's names that read alike (not
  in its character set; on Windows, differing by case), and two of this
  computer's that are written alike on the host, were copied one over the
  other, and a move removed both. The second is refused.
- **A host's names** (`FileName`, new; `FileOps.isName`): one with a `/`
  or a NUL from `READDIR`, or a part that is empty, `.` or `..`, is
  refused, as are on Windows `\`, `:` (a drive, a stream), the other
  characters and devices Windows does not allow, and a last dot or space.
  Before, a host's `../x` was written outside the folder chosen. A delete
  that meets such a name stops.
- **A rename on the host replaced** a file that had the name, by
  `posix-rename`. The new name is looked for first (`LSTAT`), and one that
  is there is refused. A file made in the moment between is still replaced.

**Tested.** `harness/filesafe.py`, on Linux, puritty's own ssh, the host's
character set EUC-KR: `move`, `late`, `same`, `rename`, and `evil`, whose
SFTP server (`filesafe/evil-sftp.py`) sends names that lead out. The app
suite is 851, from 848, with Windows' name rules. **Not tested:** any of it
run on Windows; names alike sent from this computer; OpenSSH's ssh for
these cases, whose engine is the same.

## FT61 · Files from the menu, and what a folder holds before a delete (2026-12-02)

Gilbert, 2026-12-02: carry on with the file view's leftovers (FT57's,
FT58's *Not yet*).

- **The tab's menu** (Ctrl and the right button) has **Files of this host**
  after the tab's color on an ssh tab of puritty's own ssh, as Ctrl+Shift+E
  (`Menu.OpensFiles`); over the file tab it has Close this tab, as before.
- **A delete of a folder says what it holds.** The question asks for a count
  when a folder (not a link to one) is among what is chosen
  (`FileView.Measure`), says "Counting what it holds…" until it comes, then
  "It holds 2 files in 2 folders, 4 B in all." The host's is a walk on the
  operations' channel, as a download's (`FileOps.Walk`); this computer's is
  `FileLocal.measure`, links counted and not followed, 64 folders deep at
  most, what cannot be read counted as nothing. The folders counted include
  the chosen ones. A count that comes after the question has gone is
  dropped; a delete confirmed before it waits behind the walk on the host's
  channel.

**Tested.** `harness/fileviewhost.py`: the host's and this computer's
questions on a folder of folders, the counts against what the harness
made (2 files in 2 folders; 1 in 2); pictures looked at. The app suite,
875: the menu's item; a folder's question asks a count and keeps it, a
file's asks none. **Not run** on Windows.

## FT62 · Tab completes the copy box's path (2026-12-02)

F5's and F6's box holds the destination's path, which could be typed and
not completed. Tab completes it now as the path box at a pane's top does
(PS18): as far as the folders it could be agree, and a slash after the
only one. The destination side's picker does it (`Picker.completeTyped`),
from its listings; each key typed lists the folder the path has reached
ahead (`Picker.peekPath`), so that Tab has it.

**Tested.** The app suite, 876: `/home/me/Doc` and Tab is
`/home/me/Documents/`, then `le` and Tab `.../letters/`.
`harness/fileviewhost.py`: on the real host the box's path typed to
`.../host/dow`, Tab, `.../host/downdir/`; the picture looked at.

## FT63 · The file view keeps the host's bookmarks (2026-12-02)

A bookmark made in the host's pane (☆, Ctrl+D) lasted until the tab
closed. Each step of the view now compares the host pane's bookmarks with
the step before's, and a change is kept as the folder picker's are
(`Main.keepMarks`, what `marksKept` did, made to serve both): a saved
host's in `[hosts.NAME] bookmarks` of the settings, another host's in the
state folder. The pane opens with them, as before. This computer's pane's
bookmarks are not kept: it has none to begin with.

**Tested.** `harness/fileviewhost.py`: Ctrl+D on the host's folder, and
`bookmarks = ["…/host"]` is in the host's table after.

## FT64 · A file tab opened again with its ssh tab (2026-12-02)

FT57's *Not yet*: with `[tabs] restore`, a file tab did not come back.
The saved window's tab says `files = true` when it had its file view
(`RestoreFile.SavedTab.files`, read as false when absent); a tab restored
with it is marked (`Session.filesWanted`), and when its session says
`Started` the view is opened as Ctrl+Shift+E opens it and its ssh tab is
kept shown (`Main.filesRestored`). A channel asked for before the session
has a connection is refused at once (`Ssh.Session.openSide`), which is why
it waits for `Started`.

- The host's side opens at the home: the shell has not said its folder
  (OSC 7) yet when the session starts.
- A tab restored behind another is opened when its own `Started` comes
  while it is the shown tab; one connected while hidden opens when shown.
  Not tried with more than one tab.
- Only puritty's own ssh: OpenSSH's tabs have no `Started`.

**Tested.** `harness/filerestore.py` (new): the file view opened, the
window closed by its button and the question answered, the saved window
held to `files = true`, a plain `puritty` started again, and the log's
"the file view opened" counted once more; the bar's `test · files` and the
view looked at. The app suite's save and read of the state file with
`files`.

## FT65 · Files from the file manager dropped on the file view (2026-12-03)

FT57's *Not yet*: with the file view shown, files dragged from the
system's file manager went to the ssh tab's drop (FT21's chooser or tmux
pane), not to the view. Now, with the view of a host shown
(`Main.filesHostedShown`):

- **While dragging**, the pane under the pointer is lit, and its row,
  with where they would go, as a drag between the panes shows it
  (`FileView.outsideOver`, `outsideLeft`).
- **Dropped on the host's pane**, each folder's files are one copy from
  this computer's side to the folder under the pointer, its row's or the
  pane's (`FileView.outsideDropped`, `Picker.dropTarget`), with the
  copy's conflict question and progress. The paths are this computer's as
  its pane writes them (`FileLocal.paneOf`).
- **Dropped on this computer's pane**, nothing is copied, and the strip
  says the files are this computer's already.
- `[files] drop_uploads`, which asks before a drop on a tab sends, is not
  asked here: a drop on the host's pane is a copy asked for, as a drag
  between the panes is.

**Tested.** `harness/drop.py`, two new cases, Nemo dragging onto the
view: `files-view-host`, two files (one named in Korean) copied to `beta
dir`, the host's folder the shell's OSC 7 opened, with their bytes; and
`files-view-local`, nothing on the host. The lit pane and the strip's
words looked at. The other 28 cases pass as before.

## FT66 · `Ssh.Transfer` explored in every order (2026-12-04)

geng-lang's `m4-model-check.md` §MK4 named `Ssh.Transfer` as the second
machine worth exploring, and §MK10 made the search a package
(`Geng.Explore`). `packages/ssh/tests/src/TransferExplorer.geng` runs the
engine against a host and a disk of its own: the host answers the
requests in order as OpenSSH's `sftp-server` does (v3, with
`posix-rename@openssh.com`; `OPEN`'s `CREAT`, `TRUNC` and `EXCL`, a v3
`RENAME` refused onto a name there), and the disk does the `Local` actions
as the app does, each one asked for done even after `Finished`.

At each step one of these: the host answers its oldest request; this
computer does its oldest local action; the user answers a conflict (each
answer tried); the user cancels (once). Once a scenario, a fault: the host
answers a request with a failure, or a local action fails. Five scenarios,
4-byte pieces and 2 in flight, so that a 6-byte file is two writes or two
reads: an upload to a new name, an upload over a name there, the same two
downloads, and a folder made with an upload into it.

The rules, after every step: no event after `Finished`; no job told twice;
nothing left to do means `Finished` was said; `Finished`'s counts are the
jobs told, with every job not run skipped when cancelled and failed after
`Broken` (ST18); a job done has its whole file at the name it says, and
with no fault its time; with no fault, a job not done leaves its target as
it was, but for a file replaced in place and cancelled (FT17), and no part
behind. The keys are the engine's whole state (`Transfer.describe`,
`Sftp.describe`: a package may not declare an `Inspect` instance), the
host's, the disk's and what is queued.

**What it found**, each also broken by the engine before (every scenario
fails against it):

- **A job whose first request was in flight was not counted on a cancel.**
  `remaining` counted the jobs from `next` and the one moving, but a
  keep-both name looked for, or a folder being made, has `next` past it
  and nothing moving: `Finished` said 0 skipped of 1 job (upload over a
  name there, keep both, cancel while the second name's `STAT` is out),
  1 of 2 (a folder, cancel while its `MKDIR` is out). `remaining` is now
  every job not yet told: `jobs - (done + skipped + failed)`.
- **An upload cancelled while its `RENAME` was out was told skipped, and
  the rename landed.** The file was there, whole, under its name; over a
  name there, the user's file was replaced while the window said skipped.
  An answer drained after a cancel that is a rename's `OK` is now `Done`,
  counted done, not skipped.
- **A download cancelled once its `Move` was asked was told skipped, and
  the app moved it.** The app does every local action asked for; the
  cancel's `RemoveFile` of the part came after the move and found nothing.
  The engine now remembers the asked move (`moving`), a cancel does not
  drop it, and the batch finishes when the move ends: done, or failed with
  the system's words.

3,022 states over the five (260, 463, 529, 1,495, 275), in 0.2 s;
`ssh-tests sftp` is 12 tests. The engine's other suites are as they were.

## FT67 · Open SFTP: from the menu, from a command, and an × (2026-12-28)

Gilbert: the menu needs an "Open SFTP"; the file view over a terminal had
no visible way to close it; and the packages should have an icon that opens
SFTP directly.

- **The menu.** "Open SFTP…" comes after "Hosts…" in every menu, the
  system menu too, and starts `puritty sftp`. Over an ssh tab that can show
  its host's files the pop-up's says "Open SFTP" and shows them
  (`Menu.OpensFiles`), in the same place: it was FT61's "Files of this
  host".
- **`puritty sftp`** is the host list, its title saying SFTP, whose chosen
  host opens with its file view shown; `puritty sftp HOST` a host of the
  settings by its name, else as `puritty ssh` takes one (`Start.SftpList`,
  `SftpTo`). The first tab is marked as a restored file tab's is (FT64,
  `filesWanted`), and the view is left shown.
- **OpenSSH's ssh has no `Started`**, and is Linux's default. A helper that
  finds no master would log in by itself, or fail in `BatchMode`, so the
  view waits until the master answers `ssh -O check` (`Backend.master`),
  asked when the tab prints (`Main.filesAwaited`), at most 200 times. ssh
  listens on the control socket once it has logged in and before it asks for
  the shell, so the shell's first output finds it.
- **The ×** (FT68 keeps it from some windows) is at the view's top right, past the host's head, round and red
  under the pointer as the map's (TM177). It is Ctrl+Shift+W's close: the
  ssh tab stays, and a copy under way refuses it with its note. While a
  question is up it does nothing.

The launcher's icon and its entries in the packages are `windows.md` WS42.

*Not yet:* a restored file tab of OpenSSH's ssh (FT64) could wait the same way, and does
not. The host list for SFTP still offers a local shell.

**Tested.** `harness/sftpwindow.py` (new), its cases at once: `puritty
sftp test` with either ssh, OpenSSH's asking about the host's key first and
no file view until it is answered; the × lit and pressed, the window kept;
the host list and Enter; a local shell's menu starting the list. The
pictures were looked at. `harness/fileviewhost.py` with either ssh. The app
suite is 1020, from 1019. **Not run** on Windows, only built.

## FT68 · Whose × it is, and one menu (2026-12-28)

Gilbert, trying 0.6.0's preview on a Windows laptop: in an ssh window he
chose "Open SFTP…" in the title bar's menu, went to another host, pressed
the view's ×, and was left in a terminal on that host. He had taken the
files for part of the window he came from. Then he found that the menu
Ctrl and the right button open had an "Open SFTP" with no dots, for the
host he was on, and the title bar's did not.

- **The ×** is in a file view beside an ssh session the user opened, and
  not in a window `puritty sftp` opened for the files
  (`FileView.View.closable`), where the window's own is the one meant.
  Ctrl+Shift+W, a middle click and "Close this tab" work in both.
- **The names.** "Files on this host" shows the host's of the tab; "Open
  SFTP…", in every menu now, asks for a host and is a window and a
  connection of its own. They were one place in the menu, told apart by
  its dots.
- **One menu.** Windows' system menu was made as the window opened, and
  again when the hosts or the recent connections changed, so it had none of
  the tab's items: the host's files, "Close this tab", tmux's. It has the
  pop-up's items now (`Main.systemMenuKept`), made again when what they
  depend on changes (`menuOver`, compared once a turn), and the item chosen
  is looked up in those it was made with.

**Tested**: the app's suite; `harness/sftpwindow.py`: no × in `puritty
sftp`'s window with either ssh, and the × pressed beside an ssh session. On
beelink1 the system menu read in a local window and in an ssh one.
`harness/hosts.py`, whose menu case counts the new item, had two things
stale: it knew only windows of class `puritty`, where ssh's are
`puritty-ssh` since `windows.md` WS44, and the host list's width was from
before R36's narrower side padding (742 px, now 730: 6 less at each side).

## FT69 · A file's full path, pasted on either side (2026-12-29)

Gilbert, in an ssh session, copied a file's full path and opened the file
view to download it. The path box did not take it: opened by a click it had
`~` with the caret after it, so the paste went after the `~`; opened with
`/`, the paste made two; and Enter took only a folder's path, so the file's
name had to be cut off by hand.

- **The path box opens with its path selected** (Ctrl+L, or a click on the
  path's empty end), as a browser's address does (`startTypingOver`). `/`
  and `~` still open it with that character alone.
- **Ctrl+V, or Shift+Insert, with no box open** asks for the clipboard. A
  text with a `/` in it, or `~`, opens the path box holding it; any other
  goes to the filter. Enter is still what goes there, so the path is seen,
  and can be changed, first.
- **A file's path** goes to the file's folder with the file highlighted.
  The path is listed as before; when the host says it can't be, the folder
  above is listed (`Purpose.Find`), and the pane goes there only when the
  name is in it and is not a folder's. Otherwise the pane stays where it
  was, with what the host said of the path typed.
- **Pasted paths made plain** (`pastedPath`): the space and line ends around
  one dropped, a pair of quotes too, and `C:\Users\me` turned to
  `/C:/Users/me`, which both this computer's pane and SFTP on a Windows host
  read. `C:\…` typed is read the same way.

Both panes and the folder picker have it, being one `Picker`: a path copied
from this computer's file manager finds the file to upload as the host's
finds the one to download.

*Not yet:* a Windows share's path (`\\server\share`).

**Tested.** `harness/filepath.py` (new), with puritty's own ssh and
OpenSSH's at once: a host's file copied here and this computer's copied
there, each by its full path from the X clipboard, and a path that is
nowhere leaving the pane where it was; the pictures were looked at.
`harness/pickerfield.py` (whose selection by Shift+Home starts from End
now), `sftpwindow.py` and `fileviewhost.py`. The app suite is 1035. **Not
run** on Windows, whose paths only a unit test has.

## FT70 · The list's scrollbar can be dragged (2026-12-31)

Gilbert, with over 1000 files in a folder: the bar drawn at a list's right
could not be held; a press on it was a press on the file under it, and
moving dragged the file. It was drawn and nothing else, in both panes and in
the folder picker.

- **The bar has a place of its own over the rows' ends** (`ScrollBar`), 14
  pixels wide where it is drawn 4, and is drawn 8 wide and brighter with the
  pointer on it.
- **The thumb is held where it was pressed** (`barHeld`), and follows the
  pointer until the button is let go, off the bar or over the other pane too.
- **A press off the thumb** brings its middle to the pointer, as the
  terminal's own scrollbar does, and holds it.
- The highlight and what is selected stay as they were, and the view does
  not go back to the highlight until a key moves it, as after the wheel
  (PS11).

The places' column scrolls too, and has no bar.

**Tested.** The app suite, 1046: the thumb of 2000 rows held, moved to
the end off the bar, to the middle, and let go of; a press at the end; a
row still dragged by its name. `harness/android/window.py`: a folder of 1000 files,
the bar dragged and let go of over the host's side with nothing copied,
then dragged back to the first row.
