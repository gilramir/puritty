# The built-in ssh client: a survey (2026-11-10)

Gilbert, 2026-11-10: the Windows build gets an ssh client of its own,
started from the same `[hosts."name"]` entries that start OpenSSH today
(`settings.md` ST10, ST23, ST24), in place of `ssh.exe` on the pseudo
console. This survey says what an ssh client is, what Geng has toward one,
what was measured on nene, the main decision with its options, and the order
to build it in. Sections are SC1, SC2, and so on; the questions for Gilbert
are last (SC12), each with a leaning.

What was measured is marked so. Facts about protocols and libraries that
were not checked here are marked "general knowledge"; what was reasoned and
not run is marked "inferred". Nothing here connected to another host, and
nothing ran on beelink1.

## SC1 · Why a client of its own

Three reasons, each already written down elsewhere:

- **ConPTY sits between ssh and puritty.** Today a session is `ssh.exe` on
  a pseudo console (WS9, WS20, ST23). Conhost parses everything into its own
  buffer, translates input through `INPUT_RECORD`s, reflows separately on a
  resize, and can stall a DSR-CPR for about 500 ms (`synthesis.md` §10.1).
  An ssh channel needs none of it: the bytes from the server are already
  the terminal's bytes.
- **EUC-KR cannot pass through ConPTY.** ConPTY carries a program's output
  as UTF-16, so invalid UTF-8 becomes U+FFFD before puritty sees it
  (`synthesis.md` §10.1). An EUC-KR host (`cjk-and-thai.md` §10) therefore
  does not work on Windows today, while on Linux `ssh` on a pty passes the
  bytes and puritty's charset filter works (ST10). A built-in client hands
  the channel's bytes straight to the same filter.
- **The product.** The Windows product replaces PuTTY and MobaXterm
  (`feature-plan.md` §2): a host list, quick connect, passwords in the
  credential store, reconnect, later file transfer. Each needs the
  session's state in puritty, not in a child process.

It is a Windows feature. It is built and tested on Linux too, since the
gates run here (SC10), and whether Linux users get it is question 5.

## SC2 · What an ssh client is, layer by layer

SSH-2 is three layers over TCP (RFC 4251 §1). PuTTY builds them as a stack
of coroutines joined by packet queues (`putty.md` §2.1); the layering is
what matters, not the coroutines.

**Transport** (RFC 4253):

- *Version exchange* (§4.2): `SSH-2.0-…` lines, with lines before the
  server's version allowed. The server's version string keys the server-bug
  table (`synthesis.md` §10.2).
- *Binary packets* (§6): length, padding, payload, MAC; sequence numbers
  that wrap at 2^32. With an AEAD cipher the length is the associated data
  (RFC 5647 for AES-GCM; OpenSSH's `PROTOCOL.chacha20poly1305`, where the
  length is encrypted with a second key).
- *Algorithm negotiation* (§7.1): two `KEXINIT`s, first match from the
  client's lists. The guessed-packet rule (`first_kex_packet_follows`).
- *Key exchange*: curve25519-sha256 (RFC 8731, over X25519 of RFC 7748).
  The exchange hash, the server's host-key signature over it, and the six
  derived keys (§7.2).
- *`NEWKEYS`*, then everything under the new keys.
- *Strict KEX* (`kex-strict-c-v00@openssh.com`, OpenSSH's `PROTOCOL`), the
  Terrapin fix (CVE-2023-48795): sequence numbers reset at `NEWKEYS`, and no
  stray packets allowed during the first exchange (`putty.md` §3.4).
- *Extension negotiation* (RFC 8308): `ext-info-c` in the client's list,
  and the server's `server-sig-algs`, without which an RSA key cannot be
  used with SHA-2 (RFC 8332).
- *Rekey* (§9; RFC 4344 §3): after 1 GB, or when the server asks. Not after
  an hour: OpenSSH's client has no time limit by default (`RekeyLimit`'s
  "default none"), and the ciphers taken are AEAD (SC37, the code review's SC9).
  Channel output waits while a rekey runs, so channels never see one
  (`putty.md` §2.1, §3.3). The host key must not change in a rekey.
- `IGNORE`, `DEBUG`, `UNIMPLEMENTED`, `DISCONNECT` with its reason codes.

**User authentication** (RFC 4252):

- `none` first, to learn the methods the server allows.
- *publickey* (§7): a query without a signature first, and the passphrase
  asked only if the server answers `PK_OK` (`putty.md` §5.1). The signature
  algorithm for RSA is `rsa-sha2-256` or `-512` (RFC 8332), never SHA-1.
- *password* (§8), with the password-change request.
- *keyboard-interactive* (RFC 4256): any number of rounds of prompts.
- Partial success, the pre-auth banner, and `MaxAuthTries`: try only the
  configured identity when there is one (`putty.md` §5.1).

**Connection** (RFC 4254):

- A *session channel* (§6.1) with its window and maximum packet size, and
  `WINDOW_ADJUST` (§5.2) tied to how fast the terminal parses (`putty.md`
  §1.3, §2.3).
- *`pty-req`* (§6.2): `TERM`, the size in cells and pixels, and the
  terminal modes (§8). Mode 42, `IUTF8` (RFC 8160), is the one that matters
  here: on for a UTF-8 host, off for an EUC-KR one, so the remote line
  editor erases a character by its own encoding.
- *`env`* (§6.4), which most servers refuse (`synthesis.md` §10.2).
- *`shell` or `exec`* (§6.5), pipelined with `pty-req` and `env` in one
  round trip (`putty.md` §2.3).
- *`window-change`* (§6.7) on every resize; *`signal`* (§6.9); *`break`*
  (RFC 4335).
- *`exit-status` and `exit-signal`* (§6.10), then `EOF` and `CLOSE`.
- *Global requests*: `keepalive@openssh.com` with want-reply, so a dead
  server is noticed (`putty.md` §7); later `hostkeys-00@openssh.com`
  (OpenSSH's UpdateHostKeys).
- *`direct-tcpip`* (§7.2): the channel ProxyJump runs the next hop over
  (`putty.md` §6.4).

**Around the protocol:**

- *known_hosts* (sshd(8), "SSH_KNOWN_HOSTS FILE FORMAT"): patterns with `*`,
  `?` and `!`, `[host]:port`, `@cert-authority` and `@revoked` markers, and
  hashed names `|1|salt|hash`, whose hash is HMAC-SHA1. Ubuntu and Debian
  hash by default (general knowledge), so a file copied from Linux needs
  SHA-1's HMAC to be read.
- *Key files*: OpenSSH's own format (`PROTOCOL.key`), whose passphrase is
  turned into a key by `bcrypt_pbkdf` (Blowfish and SHA-512) and whose
  cipher is `aes256-ctr` (measured: a key made by `ssh-keygen -t ed25519 -N
  …` on nene says `aes256-ctr` and `bcrypt` in its header). Old RSA keys in
  PEM (PKCS#1 with `DEK-Info`, PKCS#8) still exist. Public keys in RFC 4716
  and OpenSSH's one-line form.
- *Agents* (`draft-ietf-sshm-ssh-agent`, formerly draft-miller): on
  Windows, OpenSSH's agent at `\\.\pipe\openssh-ssh-agent` and Pageant at a
  per-user pipe name derived with `CryptProtectMemory` and SHA-256, with
  `WM_COPYDATA` for old Pageants (`putty.md` §5.3).
- *`~/.ssh/config`* (SC7).

### SC2.1 · The algorithms

OpenSSH on nene (9.6p1) offers these by default (measured, `ssh -G`):

| | offered, in order |
|---|---|
| kex | `sntrup761x25519-sha512@openssh.com`, `curve25519-sha256`, `curve25519-sha256@libssh.org`, `ecdh-sha2-nistp256/384/521`, `diffie-hellman-group-exchange-sha256`, `-group16-sha512`, `-group18-sha512`, `-group14-sha256` |
| host keys | the `-cert-v01` forms, then `ssh-ed25519`, `ecdsa-sha2-nistp256/384/521`, the two `sk-` forms, `rsa-sha2-512`, `rsa-sha2-256` |
| ciphers | `chacha20-poly1305@openssh.com`, `aes128/192/256-ctr`, `aes128/256-gcm@openssh.com` |
| MACs | `umac-64/128-etm`, `hmac-sha2-256/512-etm`, `hmac-sha1-etm`, then the same without `-etm` |

What a modern OpenSSH server accepts is the same set (general knowledge;
RFC 9142 is the IETF's view of which kex methods are current). OpenSSH 9.9
added `mlkem768x25519-sha256`, and 10.0 made it the default (general
knowledge). A server still accepts curve25519, so post-quantum kex is not
needed to connect; newer OpenSSH clients warn when it is not used (general
knowledge), which users will compare puritty with.

**Proposed for the first version**, the smallest set that every OpenSSH
server since about 6.5 (2014) takes:

| | algorithms | primitives |
|---|---|---|
| kex | `curve25519-sha256` (and its `@libssh.org` alias) | X25519, SHA-256 |
| host keys (verify) | `ssh-ed25519`, `rsa-sha2-512`, `rsa-sha2-256`, `ecdsa-sha2-nistp256` | Ed25519, RSA PKCS#1 v1.5 with SHA-2, P-256 ECDSA |
| ciphers | `chacha20-poly1305@openssh.com`, `aes256-gcm@openssh.com`, `aes128-gcm@openssh.com` | ChaCha20 (64-bit nonce), Poly1305, AES, GHASH |
| MACs | none needed with an AEAD cipher | |
| user keys (sign) | Ed25519, RSA with SHA-2; ECDSA P-256 | the same, private side |
| key files | OpenSSH format, unencrypted or `aes256-ctr` + `bcrypt_pbkdf` | AES-CTR, Blowfish, SHA-512 |
| known_hosts | plain and hashed names | HMAC-SHA1 |
| extensions | `ext-info-c`, `server-sig-algs`, strict KEX, `keepalive@openssh.com` | |

**Decided (2026-11-10):** v1 must support at least `curve25519-sha256` kex;
`ssh-ed25519` and `ecdsa-sha2-nistp256` host keys, both verified from the
start; `chacha20-poly1305@openssh.com` and `aes256-gcm@openssh.com`; and
public-key and password login. The FIPS set (`ecdh-sha2-nistp256` or
`diffie-hellman-group14-sha256`, AES-CTR with `hmac-sha2-256-etm`) is not
in v1.

One case wants more later, and SC12 asks about it:

- **Post-quantum kex**, `mlkem768x25519-sha256`: ML-KEM-768 and SHA3.

## SC3 · What Geng has today

**Sockets: none.** `os` exposes `Os.Directory`, `Os.Env`, `Os.Error`,
`Os.File`, `Os.Path`, `Os.Process` and `Os.Signal`
(`packages/os/geng.toml`); its C, on both platforms, has no `socket`,
`connect`, `getaddrinfo` or Winsock call (searched). geng-lang
`m3-native.md` lists `Os.Net` as "post-M3", and `open-items.md` has
"puritty's ssh client" as puritty's own item, "to be registered in puritty
when it starts". **DNS: none** either.

What the runtime gives a socket row is enough (`packages/c-backend/runtime/geng.h`):

- On Linux, `geng_io_wait(fd, POLLIN | POLLOUT, …)` beside the timers, in
  the loop's `ppoll`. A non-blocking `connect` waits for `POLLOUT`; reads
  and writes wait on `EAGAIN`, as a pty's do.
- On Windows, a handle bound to the loop's completion port
  (`geng_overlapped_bind`) and an operation per read or write
  (`geng_overlapped_new`). A socket made with `WSA_FLAG_OVERLAPPED` binds as
  a pipe does; `ConnectEx`, `WSARecv` and `WSASend` complete through it.
- Blocking work, `getaddrinfo` on Linux, goes on a C thread
  (`geng_thread_start`) that answers through a post (D897). Windows'
  `GetAddrInfoExW` can complete by itself, through
  `geng_overlapped_post`.
- `Os.File`'s rule that a read which loses a `Task.race` keeps what it took
  (D1045) is what a socket needs too, since `Main` races its read every
  turn (SC8).

**The `crypto` package is WebCrypto, and JavaScript only.**
`packages/crypto` is 2,904 lines of Geng over one `Ext/Crypto.js`, with no C
row; geng-lang `m3-native.md` and `m3-closeout.md` both list it as having
"`js` rows only". Its API, behind a `SecureContext` and every call a `Task`:

| primitive | in `crypto` | SSH needs it |
|---|---|---|
| SHA-256, -384, -512 (`digest`) | yes; SHA-1 is left out on purpose | SHA-256, SHA-512; SHA-1 for hashed known_hosts |
| HMAC (`generateHmacKey`, sign, verify) | yes, SHA-2 | HMAC-SHA1, HMAC-SHA2 (the `-etm` MACs, later) |
| AES-CTR, AES-CBC, AES-GCM | yes | AES-GCM; AES-CTR for key files |
| RSA-OAEP, RSA-PSS, RSASSA-PKCS1-v1_5 | yes | PKCS1-v1_5 with SHA-256/512, exactly `rsa-sha2-*` |
| ECDSA (P-256/384/521) | yes | P-256 |
| Ed25519 | generate, import, export, sign, verify | yes |
| PBKDF2 | yes | no |
| X25519 | **no** | the kex |
| ChaCha20, Poly1305 | **no**, and WebCrypto has neither | the default cipher |
| Blowfish, `bcrypt_pbkdf` | **no** | encrypted key files |
| random bytes | `getRandom…Values`, through the host | yes |

So the package covers more than half of SSH's primitives by name, but none
of them natively, and its shape does not fit a packet loop: each call is a
`Task` and each key a host object, where a cipher wants a pure function from
bytes to bytes, run tens of thousands of times a second.

**Secure random: eight bytes, for seeding.** `core`'s
`Random.seedFromEntropy` reads `getrandom(2)` on Linux and `rand_s` on
Windows, as two `UInt32`s (`core/src/Ext/*/geng_core_random.c`). There is
no "n bytes from the system's generator" on native. The rows exist; a
`Bytes` form of them is small.

**Arithmetic is enough for ChaCha20, SHA-2 and Poly1305.** `Int` is 32 bits
and wraps (`arithmetic.md` A6); `UInt32`, `UInt64` and `Int64` exist, and
`Bitwise` works on all four (A5). Poly1305 and X25519 in 26-bit or 51-bit
limbs need 32×32→64 multiplies, which `UInt64` gives. **There are no big
integers**, which RSA needs (2048 to 4096 bits) and DH groups would.

**Bytes:** `Bytes.get` is checked or proved in range (the refinement
checker, D863), and `Bytes.Transient` is written in place (affine, D921).
A parser of packets from a hostile server cannot read out of bounds.

**Constant time: nothing promises it.** Geng compiles to C through passes
that inline and specialize; nothing says a branch-free Geng function stays
branch-free, and `Bytes` equality is a `memcmp` that stops early (assumed;
`primEq`). Secret-dependent table lookups, AES's classic tables, are out in
any language.

**Secrets cannot be wiped.** `Bytes` are immutable and the collector frees
them when it likes. A password or a private key that becomes a Geng value
stays in the heap until reused, and may reach swap or a crash dump. C holds
memory it can clear.

**Named pipes: workable.** `Os.File.open` on a path that is a pipe reads it
on a thread of its own (`os/src/Ext/windows/geng_os_file.c`'s header), so
`\\.\pipe\openssh-ssh-agent` can be opened and spoken to today, slowly but
correctly. Pageant's pipe name needs `CryptProtectMemory`, a C row.

**The Windows credential store** (`CredReadW`, `CredWriteW`) is not
wrapped. It belongs in `packages/win32`.

## SC4 · Measured on nene

All on nene (Ryzen 9 9950X). beelink1, where the client will run, was not
touched, and its speed at these is not known; step 3 (SC11) measures there.

**ChaCha20 in Geng.** A probe written for this survey (in the session's
scratch directory, not committed): RFC 8439's block function over `Int`,
the state a record of sixteen words, 20 rounds, the keystream XORed into a
`Bytes.Builder` byte by byte, over a 16 MiB file, ten times. Built as
`probes/base64` builds (the core-bench passes). Its first output byte for
RFC 8439 §2.3.2's key, nonce and counter is `0x10`, as the RFC's is, and a
C version of the same loop gives the same checksum over the 16 MiB.

| ChaCha20 over 160 MiB | ms | MB/s |
|---|---:|---:|
| Geng, as above, three runs | 635, 616, 613 | ≈ 270 |
| C, the same loop, `clang -O2`, scalar | 167, 160, 167 | ≈ 1,000 |
| OpenSSL 3.0.13's `chacha20-poly1305`, 16 KiB blocks | | 7,000 (and Poly1305) |
| OpenSSL's `aes-128-gcm`, 16 KiB blocks | | 32,000 |

Geng is 3.8 times scalar C here. For scale, puritty's core parses `ls` and
`gitlog` at 108 to 124 MB/s (`geng-plan.md` §1.3): a Geng ChaCha20 alone
would add about 40% to the CPU of a `cat` over ssh, before Poly1305 (not
measured; its 130-bit multiplies in `UInt64` limbs are likely slower per
byte than ChaCha20). Scalar C adds about 10%. Either is far above what a
network gives; the cost is CPU and battery, not speed.

**Public-key operations, OpenSSL on nene** (`openssl speed`): RSA-2048
sign 0.16 ms, verify 10 µs; Ed25519 sign 17 µs, verify 45 µs; X25519 18 µs.
A connection does a few of these, so in C they never matter. In Geng
without a bignum, RSA would have to be written first, and a constant-time
modular exponentiation in Geng is the hardest part of option B (SC5).

**Decrypting a key file.** `ssh-keygen -y` on an Ed25519 key with a
passphrase: 0.10 s at the default 16 rounds of `bcrypt_pbkdf`, three runs;
0.41 s at `-a 100`; 0.00 s without a passphrase. Whatever does this must
not run on the loop, or a frame and the window's events wait for it: a C
thread and a post (D897), as font fallback does (`geng-plan.md` §3.1).

**Libraries** (nixpkgs at puritty's pin, built for Linux):

| | version | license | `.so` | C lines in `src/` | crypto from |
|---|---|---|---:|---:|---|
| libssh2 | 1.11.1 | BSD-3-Clause | 336 KB | 45,271 | OpenSSL, mbedTLS, libgcrypt, WinCNG, OS/400 |
| libssh | 0.12.2 | LGPL-2.1 | 702 KB | 81,435 | OpenSSL, mbedTLS or libgcrypt, plus its own 25519, ChaCha, Poly1305, ML-KEM, sntrup |
| OpenSSL libcrypto | 3.6.4 | Apache-2.0 | 7.6 MB | | |
| libsodium | 1.0.22 | ISC | 683 KB | | |
| Monocypher | 4.0.3 | BSD-2 or CC0 | 74 KB | 3,491 | |
| PuTTY's `crypto/`, the subset SSH needs (33 files) | vendored, 2026-10-14 | MIT | 180 KB of text as objects | 13,997 | |

PuTTY's subset (AES with AES-NI, AES-GCM with CLMUL, ChaCha20-Poly1305,
the curve arithmetic for X25519, Ed25519 and P-256, `mpint`, RSA, RFC 6979,
SHA-1/256/512 with SHA-NI, HMAC, Blowfish, `bcrypt`, its PRNG, ML-KEM)
compiled here with `clang -O2` straight from `vendor/putty`, once the
x86 files were given `-maes -mpclmul -mssse3 -msse4.1 -msha`. Linked
together, it leaves 47 symbols undefined that are not libc's, all from
PuTTY's `utils/` (`BinarySink_*`, `strbuf_*`, `smemclr`, `safemalloc`,
`ptrlen_*`) or from files left out (SHA-3, MD5, NTRU). Measured as built;
not linked into a program or tested.

From the libraries' sources (read here):

- **libssh2's kbd-interactive callback is synchronous** (`userauth.c`:2241):
  the library calls it in the middle of `libssh2_userauth_keyboard_interactive`,
  and it must fill in the answers before it returns. An async prompt means
  a thread that blocks, or a second connection.
- **libssh2 on WinCNG has no Ed25519 and no AES-GCM** (`wincng.h`:64, :74),
  and its curve25519 kex is compiled only with Ed25519 (`kex.c`:2490). On
  Windows without OpenSSL it cannot speak puritty's proposed set. It does
  speak to OpenSSH's agent pipe (`agent_win.c`:124) and to Pageant by
  `WM_COPYDATA` (`agent.c`:340), but not Pageant's pipe.
- **libssh's agent is a Unix socket only** (`agent.c`, `SSH_AUTH_SOCK`,
  `AF_UNIX`): neither Windows agent. Its non-blocking API answers
  `SSH_AUTH_AGAIN` and its keyboard-interactive is a state
  (`SSH_AUTH_INFO`, prompts read and answers set between calls), which an
  async UI can drive; it has `ssh_userauth_try_publickey` for the query
  before the passphrase. Its kex list has the ML-KEM hybrids and sntrup761.

## SC5 · The main decision: who speaks SSH

Five routes. Gilbert's priorities, from the project notes: correctness over
everything; a crash is the worst failure, a leak second; native should be
fast; and code in Geng is part of the point.

**A. The protocol in Geng; the primitives in C.** Transport, kex, userauth,
connection, known_hosts, key files and `~/.ssh/config` are Geng: a pure
session, `step : Input -> Session -> { session, output, events }`, the way
`Vt.feed` is the terminal (SC8). The primitives (SC2.1's right-hand column)
are `@externPure(c, …)` functions over `Bytes` in a package of their own.

- *Correctness and crashes:* every byte from the server is parsed by Geng,
  where an index out of range is refused by the checker and nothing can
  overrun a buffer. That is where SSH clients' worst bugs have been: libssh2's
  CVE-2019-3855 family were integer overflows in packet parsing that led to
  writes out of bounds (general knowledge). The C left is the primitives,
  whose inputs are fixed-size keys and buffers, and which are tested by
  known answers.
- *Speed:* ciphers at C's speed, with AES-NI where the library has it.
- *Geng:* everything that decides something is Geng, which is puritty's
  rule (`geng-plan.md` §3.2).
- *Async UX:* the session is a value. A host-key question or a password
  prompt is an event out and an answer is an input; nothing in it can
  block, and other work in the loop goes on (`synthesis.md` §10.2,
  `putty.md` §2.2).
- *Tests:* a pure session replays. With its random bytes drawn from a
  generator seeded once, a recorded conversation with a real sshd replays
  byte for byte with no network (SC10), as the replay corpus replays the core.
- *Cost:* the most work of the five. A Geng SSH client of SC2's scope is
  perhaps 4,000 to 6,000 lines (inferred from PuTTY's and libssh2's
  protocol files, less their crypto, SSH-1 and SFTP).

**B. Everything in Geng, crypto too.** As A, with the primitives written in
Geng.

- ChaCha20 runs at 270 MB/s (SC4), so throughput is acceptable.
- Constant time is not something Geng can promise (SC3). ChaCha20 and
  Poly1305 have no secret-dependent branches by construction, so they could
  be Geng; AES (without AES-NI, which Geng cannot reach), RSA signing and
  P-256 signing cannot be written safely without that promise and a bignum.
- Writing one's own crypto is what `putty.md` §3 advised against.

The honest version of B is A with ChaCha20-Poly1305 and SHA-2 later moved
into Geng, if measured fine and wanted. Not v1.

**C. A C library: libssh or libssh2.** One call does each layer, written and
tested by others.

- *libssh2* (BSD): synchronous auth callbacks (SC4), and on Windows it needs
  OpenSSL for curve25519 and Ed25519. Its own blocking or EAGAIN-style API
  fits a loop that owns the socket (it can be given send and receive
  callbacks).
- *libssh* (LGPL-2.1): the better API for an async loop, and the broader
  algorithms, but no Windows agent, and LGPL in a statically linked
  program means the user must be able to relink it.
- *Both:* the hostile input is parsed in C, in-process, where a bug is a
  crash or worse; WezTerm's two libraries show how features drift across a
  wrapper (`wezterm.md` §3.1); the session's state is the library's, so
  reconnect, the trust UX and replay tests sit around a black box; and on
  Windows each needs OpenSSL or mbedTLS built for it.

**D. OpenSSH, but over pipes: `ssh.exe -tt` with no pseudo console.**
puritty would start `ssh.exe` with its standard streams as pipes, so conhost
is not in the path. Reasoned, not run:

- *The bytes:* Win32-OpenSSH writes to a console as UTF-16 and to a pipe as
  bytes (inferred from how it treats a console), so EUC-KR would pass. Not
  tested.
- *The size:* `-tt` forces `pty-req`, but ssh learns the size from its
  console, and with pipes there is none. It would send a default or zero
  size and **never send `window-change`**, since it watches the console for
  a resize (inferred). A terminal that cannot resize its session is broken.
- *The prompts:* host-key questions and passphrases are read from the
  console too; `SSH_ASKPASS` with `SSH_ASKPASS_REQUIRE=force` could send them
  to a puritty helper (general knowledge), which is a second program to
  write and check.
- *Nothing else improves:* no reconnect, no credential store, no trust
  marker, no shared state.

D fails on the resize alone. A cheap test on beelink1 would confirm it
(SC12, question 1 does not depend on it).

**E. Port PuTTY's SSH whole, in C.** MIT, decades of Windows use, the
layering this survey admires. But it is 30,000 lines of C for the hostile
input, on PuTTY's own framework, against puritty's rule that C does only
what only C can (`geng-plan.md` §3.2). It is the C-library option with more
work and no upstream.

**Leaning: A.** It puts the hostile input in the memory-safe language,
keeps every decision in Geng, keeps the session testable and replayable,
and buys C's speed and C's constant-time care for exactly the primitives.
It is the most work, and the work is the kind this project does well: a
pure state machine with a corpus.

### SC5.1 · Which C for the primitives

No small library has all of SC2.1's primitives. The candidates:

| | covers | lacks | notes |
|---|---|---|---|
| **PuTTY's `crypto/`** (vendored) | all of SC2.1, plus ML-KEM, SHA-3, `bcrypt_pbkdf` | | MIT. Written to be free of secret-dependent timing (`mpint.c` says so of its exponentiation and division). AES-NI, CLMUL, SHA-NI chosen at run time. Compiles here standalone with 47 outside symbols (SC4). PuTTY's CVE-2024-31497, biased P-521 ECDSA nonces that leaked keys, is a reminder that it has had a serious flaw (general knowledge). |
| **OpenSSL libcrypto** | all of SC2.1 but `bcrypt_pbkdf` | Blowfish-based KDF (a 200-line file from OpenBSD) | The most examined and the fastest (SC4). 7.6 MB shared here; built for Windows by its own Perl-driven build, which puritty's zig cross-build would have to take on (not measured). |
| **Monocypher** + **BearSSL** | Monocypher: ChaCha20, Poly1305, X25519, Ed25519, SHA-512. BearSSL: AES (constant time, and AES-NI), GCM, RSA, P-256, SHA-1/256, HMAC | `bcrypt_pbkdf` | Both small, permissive and careful about timing. Two upstreams; BearSSL's last release was 2018 (general knowledge). |
| **libsodium** | ChaCha20, Poly1305, X25519, Ed25519, SHA-2, HMAC-SHA2; AES-256-GCM only with AES-NI | RSA, P-256, AES-CTR, SHA-1 | ISC. Needs a second library for RSA. |
| Windows CNG (`bcrypt.dll`) | RSA, ECDSA, ECDH incl. Curve25519, AES-GCM, SHA, HMAC, random | Ed25519, ChaCha20, Poly1305 | Windows only, so the Linux gates would test other code (general knowledge for the list). |

**Leaning: PuTTY's `crypto/` subset**, wrapped in a thin C file that gives
Geng pure functions over bytes. It is the only one that is exactly SSH's
set, it is already in the tree and studied (`putty.md` §3), it is MIT, it
is careful about timing on the machines Windows runs on, and one upstream
can be watched the way geng-lang watches its forks. `putty.md` §3 said "use
a vetted library" against writing one's own; PuTTY's is vetted by use, if
not by audit. OpenSSL is the alternative if Gilbert would rather have the
most examined code and pay its size and build. Question 2.

## SC6 · The package boundary

Proposed:

- **`packages/ssh-crypto`** in puritty (or in geng-lang, question 3): the C
  wrapper over the primitives and its Geng module of `@externPure`
  functions, each total, with every length checked in Geng before the call:
  `chacha20 : key -> nonce -> counter -> Bytes -> Bytes`,
  `poly1305 : key -> Bytes -> Bytes`, `aesGcmSeal`/`Open`, `x25519`,
  `ed25519Verify`, `rsaVerify`, `ecdsaP256Verify`, the signers, `sha256`,
  `sha512`, `hmacSha1`, `bcryptPbkdf`, and a constant-time `equal`. An
  `Open` that fails answers `Nothing`; tag checks happen in C.
- **Secrets that live long stay in C.** A decrypted private key and a
  password kept for reconnect are C-held handles that are cleared when
  dropped; signing takes the handle. Session keys are Geng `Bytes`, which is
  accepted (question 7). `bcrypt_pbkdf` and RSA signing run on a C thread
  and answer through a post (SC4).
- **`Os.Net`** in geng-lang's `os` (question 4): `connect : Permission ->
  { host, port, timeoutMs } -> Task Error Socket` (DNS on a thread or by
  `GetAddrInfoExW`, the addresses tried in turn with Happy Eyeballs, RFC
  8305), `read`, `writeSome`, `writable`, `close`, `TCP_NODELAY` set, and the
  same race rule as `Os.File` (D1045). Linux and Windows together, as every
  `os` row is.
- **Secure random bytes**, `n` of them, in `core` or `os`: `getrandom` and
  `BCryptGenRandom` (or `ProcessPrng`).
- **`packages/ssh`** in puritty: the protocol, pure Geng, with no platform
  code, so it builds and is tested on Linux and runs on Windows unchanged.
- **`packages/win32`** gains the credential store and Pageant's pipe name.

## SC7 · `~/.ssh/config`

`SshConfig.aliases` lists `Host` names that are not patterns, and nothing
more (ST24). The built-in client needs the whole file, since a user's
`ProxyJump`, `User` and `IdentityFile` there must work as they do with
OpenSSH (`synthesis.md` §10.2). What the parser must do (ssh_config(5),
general knowledge, with what nene's `ssh -G` showed):

- **First value wins**, for most keywords, across the whole file in order;
  `IdentityFile`, `CertificateFile`, `LocalForward`, `RemoteForward` and
  `SendEnv` add up instead.
- **`Host` patterns** match the name as typed, with `*`, `?`, `!` and lists.
  *Measured:* `Host *.example.com` did not apply to `ssh build` whose
  `HostName` is `build.example.com`: its `ServerAliveInterval 30` stayed 0.
- **`Match`** criteria: `all`, `canonical`, `final`, `exec`, `host` (the
  name after `HostName`), `originalhost`, `user`, `localuser`,
  `localnetwork`, `tagged`. *Measured:* `Match host build.example.com user
  gilbert` did apply to `ssh build` (`forwardagent yes`), since `Match host`
  sees the `HostName`. `Match exec` runs a command (`cmd.exe` on Windows);
  WezTerm's `Match User` tested the local user by mistake (`wezterm.md`
  §3.2).
- **`Include`**, with globs; a relative path is under `~/.ssh` for the
  user's file, not beside the file that names it. *Measured:* an
  `Include extra.conf` in a `-F` file in another directory did not read the
  `extra.conf` beside it.
- **Tokens** (`%h`, `%p`, `%r`, `%u`, `%d`, `%C`, `%L`, `%l`, `%n`, `%i`,
  `%k`, `%j`, `%%`) in the keywords that take them, and `${VAR}` in some.
  *Measured:* `HostName %h.internal.example` gave `web1.internal.example`;
  `UserKnownHostsFile ~/.ssh/kh_%h_%p` printed as
  `/home/gram/.ssh/kh_web1.internal.example_22`, with `%h` the final host
  name; but `IdentityFile ~/.ssh/id_%r@%h` printed unexpanded, so `ssh -G`
  is an oracle for some expansions and not others.
- **Syntax:** keywords in any case, `=` or space, quoted arguments,
  comments, `CanonicalizeHostname` (which re-reads the file), and the system
  file (`%ProgramData%\ssh\ssh_config` on Windows) after the user's.
- **Keywords the client acts on in v1:** `HostName`, `User`, `Port`,
  `IdentityFile`, `IdentitiesOnly`, `IdentityAgent`, `ProxyJump`,
  `ProxyCommand` (later), `ServerAliveInterval`, `ServerAliveCountMax`,
  `ConnectTimeout`, `StrictHostKeyChecking`, `UserKnownHostsFile`,
  `HostKeyAlias`, `RequestTTY`, `RemoteCommand`, `SetEnv`, `SendEnv`,
  `ForwardAgent`, the algorithm lists. A keyword it does not act on is
  reported once, by name, not silently ignored.
  *As built (SC31):* `ConnectTimeout`, `RequestTTY` and `ForwardAgent`
  are not acted on and are named; `ProxyCommand` refuses the connection;
  `SendEnv` and `HashKnownHosts` are acted on (SC31, 2026-11-23).

**The oracle.** `ssh -F FILE -G HOST` prints the resolved settings, one per
line (82 lines for the first example), without connecting. A case is a
config, a host name and the lines expected; the expected lines are what
OpenSSH printed, recorded once and kept, and re-recorded with a note when
OpenSSH changes. The gate runs puritty's parser over every case and
compares the keywords it implements. `ssh -G` also prints to standard error
when standard input is not a terminal, which a recorder drops. The same
cases are worth recording on beelink1 with Windows' OpenSSH, since its
paths and `Match exec` differ.

A host entry in `config.toml` (ST10) is applied as if it were a `Host`
block before the file's, so a saved host and an alias resolve the same way
(question 9).

## SC8 · A session in puritty's loop

Today `Main.race` (app/src/Main.geng) races, every turn: the terminal's
`File.read`, `Window.events`, a timer, `File.writable` while the outbox has
bytes, and the settings watch. A `Read chunk` goes through the charset
filter into `Vt.feed`; keys and replies go out through `Outbox` and
`File.writeSome`; a resize is `Process.resize`; the end is the child's exit.

With a built-in session, the same shape, with the source changed:

| today (a pty) | a built-in session |
|---|---|
| `File.read fd` | `Net.read socket`, fed to `Ssh.step`, whose events are the channel's data, prompts, the host key, the end |
| `Outbox` written by `File.writeSome` | the session's encrypted output, written by `Net.writeSome`; keys and replies go to the session as channel data first |
| `Process.resize terminal` | `Ssh.resize`, a `window-change` |
| the charset filter, `Vt.feed` | unchanged, fed the channel's data |
| the child's exit status | `exit-status` or `exit-signal`; a lost connection keeps the screen (SC9) |
| `Process.kill` on close | `CLOSE` and `DISCONNECT` |
| the timer | also keepalive, the connect timeout |
| — | an agent's pipe, raced while a request is out |

What stays: the window, the frame rules, the core, the outbox discipline
(V48), the settings watch, the charset (V49). The 128 KiB-per-turn budget
(`geng-plan.md` §3.1) becomes the channel's window: the session adjusts
the window only for data the core has taken, so a fast `cat` cannot fill
memory (`putty.md` §1.3).

`Main` should not hold two loops. Proposed: a `Backend` type, `Pty` or
`Ssh`, behind four functions (read, write, resize, end), as WezTerm and
PuTTY both found (`wezterm.md` §2, `putty.md` §1.3), so `race` names one
source. That change is made first, with only `Pty`, and the gates show
nothing moved.

**ProxyJump** composes: the outer session's `direct-tcpip` channel is the
inner session's transport. Both are values in one model, and still one
socket in the race.

**One process per window** (`geng-plan.md` §3.5) means a new window is a new
connection and a new authentication. `synthesis.md` §10.2's in-process
sharing applies to tabs in a window, when there are tabs. Sharing across
windows would need a cross-process multiplexer like OpenSSH's
`ControlMaster`, and is not v1 (question 10).

## SC9 · Security UX

`synthesis.md` §10.2 and `putty.md` §4, §5.5 set the rules; what is new is
how puritty's window can carry them.

**Who is speaking.** Before the session has a channel, the window shows
puritty's own screen: a `Vt.Term` written by puritty, as the settings window
is (ST7), so the font, the IME and Hangul input work in a password field
for nothing. Server bytes never reach that `Term`. But a user cannot see
which `Term` is shown, so the screen also needs a marker the server cannot
draw: **a strip outside the cell grid**, drawn only while puritty's screen
is up, with the host's name and puritty's icon. PuTTY's sigil does the same
in reserved columns (`putty.md` §8.8); a strip outside the grid needs no
per-line trust bit. Each hop is announced in it ("bastion, then
build-box") before any prompt (`putty.md` §5.5).

**First contact.** puritty's screen: the host, the key type, its SHA-256
fingerprint, the other key types the server has; Accept (store in
`known_hosts`), Connect once, Cancel.

**A changed key.** The one modal dialog (`synthesis.md` §10.2): on Windows,
a native dialog, so it cannot be mistaken for anything a server prints;
Cancel the default and the only choice called safe. A key pinned in the
host's entry fails with no prompt. A rekey with a different key ends the
connection.

**Server text.** The banner and keyboard-interactive prompts are shown in
puritty's screen, framed as from the server, with control characters
stripped and a length cap (`putty.md` §5.5).

**After authentication.** Refuse a server that lets the user in with no
credential, when the host asks for it (`SshNoTrivialAuth`, `putty.md`
§5.5). From then on the window is the session.

**Weak choices.** A negotiation that lands below a "warn" line, or is open
to Terrapin, says so in the strip once, with what would avoid it
(`putty.md` §3.2, §3.4).

**Disconnect.** The screen and scrollback stay; the strip says why and
offers Reconnect, which starts a new session under the same screen
(`synthesis.md` §10.2).

## SC10 · Testing

- **Primitives:** known answers from the RFCs (8439, 7748, 8032), NIST's
  vectors for AES-GCM and SHA-2, and Wycheproof's for the signature and
  AEAD edge cases (general knowledge), on Linux and on Windows.
- **A real server on nene.** OpenSSH's `sshd` runs unprivileged on a high
  port with its own host keys, `authorized_keys` and an `-o` per case
  (`Ciphers`, `KexAlgorithms`, `AuthenticationMethods`), all on localhost:
  each algorithm, each auth method, a changed host key, `MaxAuthTries`, a
  rekey forced by `RekeyLimit`, `window-change` seen by the remote `stty
  size`, and **EUC-KR bytes printed by the remote end arriving in `Vt.feed`
  unchanged**.
- **Replay.** With its random bytes from a seeded generator, the client is
  deterministic, so a conversation recorded against that sshd replays
  offline, byte for byte, in the corpus. A recording breaks only when the
  client's own output changes, which is then a change to explain.
- **A scripted server**, a few hundred lines of Geng on the same `ssh`
  package (the server side of transport only), for what a real server will
  not do: a bad MAC, a short packet, a packet during strict KEX, a channel
  window of zero, a banner full of escapes (`putty.md` §2.5's Uppity is the
  model).
- **Fuzzing** the packet parser and the session with random server bytes:
  no crash, no hang, memory bounded.
- **`~/.ssh/config`:** SC7's oracle table.
- **The app:** the hosts gate (`harness/hosts.py`) gains cases that start
  the built-in client against the local sshd and hold the window's title,
  background and screen.
- **Windows:** the same gates run there over ssh, as the pixel and replay
  gates do (WS22), against an sshd on nene or beelink1's own.

## SC11 · The steps, in order

Each ends with its gate passing, and the gates before it still passing.

1. **`Backend` in `Main`**, with only the pty behind it. *Gate:* every
   existing gate, unchanged. **Done 2026-11-10:** `app/src/Backend.geng`
   holds what the loop asks of the remote end (read, write some, wait to
   write, resize, kill, wait for its exit), and `Backend.pty` makes one of
   a program on its pseudo terminal; `Main` knows nothing else. Every
   gate passed unchanged, on Linux and on beelink1.
2. **`Os.Net` and secure random bytes** in geng-lang (Linux and Windows).
   *Gate:* corpus cases against a local listener: connect, refused, timeout,
   a name that does not resolve, a read that loses a race keeping its bytes,
   a large write; run on beelink1 too.
   **Done 2026-11-10** (geng-lang Dnene41, `m4-puritty.md` §VA66):
   `Os.Net.connect` with Happy Eyeballs, `listen` and `accept`,
   `Os.Random.bytes`, and four connection kinds of `Os.Error`;
   `accept/os-net` passes on Linux, Wine and beelink1. Timeout is a race
   against `Process.sleep`, not a parameter; an unreachable address and a
   name that does not resolve have no case (the harness has no network).
3. **`ssh-crypto`.** *Gate:* the known-answer and Wycheproof tests, on both
   platforms; ChaCha20-Poly1305 and AES-GCM throughput measured beside SC4's.
   **Done 2026-11-10:** SC13.
4. **Transport**: version, packets, curve25519-sha256, Ed25519/RSA/ECDSA
   host-key verification, strict KEX, ext-info, rekey. *Gate:* the local
   sshd for each algorithm; the first replays; the scripted server's bad
   packets; the parser fuzzed for a set time.
   **Done 2026-11-10:** SC14.
5. **known_hosts and `~/.ssh/config`.** *Gate:* the `ssh -G` table; known_hosts
   cases (hashed, `[host]:port`, revoked, changed).
   **Done 2026-11-10:** SC15.
6. **User authentication**: key files (OpenSSH format, `bcrypt_pbkdf` on a
   thread), the agent (Linux's socket for the gate, then Windows' pipe and
   Pageant), password, keyboard-interactive. *Gate:* sshd with each method
   and with `MaxAuthTries 2`; a wrong passphrase.
   **Done 2026-11-10:** SC16, Linux's agent with it (geng-lang Dnene42).
   Windows' agent pipe and Pageant move to step 9: beelink1's OpenSSH
   agent service is disabled and Pageant is not running, and turning either
   on is a change to Gilbert's machine.
7. **Connection**: session channel, `pty-req` with modes and `IUTF8`, `env`
   and `SetEnv`, shell or command, `window-change`, exit status,
   keepalives. *Gate:* the EUC-KR case; a resize seen by `stty size`; `exit
   3` ending puritty with 3; `tmux -CC` attaching.
   **Done 2026-11-10:** SC17. `exit 3` ending puritty with 3 is the
   window's, step 8; `tmux -CC` waits for it too.
8. **The window**: puritty's screen, the strip, the host-key screens, the
   mismatch dialog, disconnect and reconnect. *Gate:* the hosts gate's new
   cases; the settings gate's way of holding a screen (ST7) for each prompt.
9. **On Windows**: hosts start the built-in client (question 6), the
   credential store, Gilbert's own hosts. *Gate:* the Windows runs of all
   the above; Gilbert's session to an EUC-KR host.
10. **Later:** ProxyJump (needed early by Gilbert's hosts? question 8),
    agent forwarding, the FIPS set, ML-KEM, certificates, UpdateHostKeys,
    port forwarding, SFTP.

## SC12 · Questions for Gilbert, with leanings

**Decided 2026-11-10: every leaning below is taken.** Question 11 was
answered on its own (SC2.1). The work follows SC11 in order.

1. **Who speaks SSH** (SC5): the protocol in Geng over C primitives (A),
   everything in Geng (B), libssh or libssh2 (C), OpenSSH over pipes (D),
   or PuTTY's client whole (E). *Leaning: A.* The hostile input is parsed in
   Geng; C does only the primitives, at C's speed and with C's care for
   timing.
2. **Which primitives** (SC5.1): PuTTY's `crypto/` subset, OpenSSL's
   libcrypto, or Monocypher with BearSSL. *Leaning: PuTTY's,* since it is
   exactly SSH's set, MIT, already vendored, and careful about timing;
   OpenSSL if the most examined code is worth its size and Windows build.
3. **Where the primitives live** (SC6): a puritty package, or C rows for
   geng-lang's `crypto`. *Leaning: puritty's `packages/ssh-crypto` now,*
   with pure functions shaped for packets; `crypto` keeps WebCrypto's shape,
   and geng-lang can take the package later if its standard library wants
   one.
4. **`Os.Net` in geng-lang's `os`** (SC3, SC6), as a Dnene decision built
   before puritty's step 2, or a puritty package of its own. *Leaning: in
   `os`,* since sockets are platform and every Geng program will want them.
5. **On Linux too?** *Leaning: built and gated on Linux; offered on
   Windows only, until Gilbert wants it on Linux* (where OpenSSH on a pty
   already passes EUC-KR).
6. **Which client a host uses on Windows.** *Leaning: the built-in one by
   default once step 9 passes, with a per-host `client = "openssh"`* for
   what it lacks (GSSAPI, FIDO keys, certificates at first).
7. **Secrets in Geng's heap** (SC3, SC6). *Leaning: private keys and saved
   passwords as C handles that are cleared; session keys as Geng `Bytes`,
   accepted.*
8. **ProxyJump in v1.** Do the hosts Gilbert uses need a jump host from
   the start? *Leaning: right after step 7,* since `jump`
   is already a host field (ST10).
9. **A host entry over `~/.ssh/config`** (SC7): applied as a `Host` block
   before the file's, so the entry wins and the file fills in the rest.
   *Leaning: yes,* which is what `ssh -p … -l …` does today (ST23).
10. **Sharing a connection between windows** (SC8). *Leaning: not v1;*
    within a window when tabs come.
11. **The FIPS set** (SC2.1). **Decided 2026-11-10:** not in v1; v1
    must support the set SC2.1 names, ECDSA P-256 host keys included.
12. **Post-quantum kex** (`mlkem768x25519-sha256`): v1 or later. *Leaning:
    after v1 and before release,* since OpenSSH warns without it and PuTTY's
    subset already has ML-KEM.
13. **The mismatch dialog** (SC9): a native Windows dialog, or puritty's
    own screen like every other prompt. *Leaning: native,* the one modal
    dialog, as `synthesis.md` §10.2 says.

## SC13 · ssh-crypto as built (2026-11-10)

`packages/ssh-crypto` is SC11's step 3, as SC6 and questions 2 and 3 said:
PuTTY's primitives in C, under one Geng module, `SshCrypto`, of pure
functions over `Bytes`.

**What it carries of PuTTY.** `vendor.sh` copies 48 of PuTTY's C files
(the crypto subset SC4 compiled, SHA-3 and MD5 which `ecc-ssh.c` and
`rsa.c` name, eleven of `utils/` and three of `stubs/`) and the headers
they include, unchanged, from `vendor/putty` at the commit in
`src/Ext/putty/COMMIT` (`7507c54b`). A package compiles only
`src/Ext/*.c`, so each PuTTY file is compiled through a one-line file of
its own there (`pc_*.c`). Two files are ssh-crypto's own: `putty/putty.h`,
in place of PuTTY's, which the `*-select.c` files include and which would
bring PuTTY's whole program; and `ssh_crypto_config.h`, what PuTTY's CMake
would find. The AES-NI, SHA-NI and CLMUL files are compiled with those
instructions enabled for their functions alone (`#pragma clang attribute`),
and PuTTY picks them at run time when the CPU has them, as it does in
PuTTY. Compiled with `-Wall`, none warns.

**The functions.** Hashes (SHA-1, -256, -384, -512); HMAC (SHA-1, -256,
-512); a constant-time `equal`; X25519's public value and shared `K` (as
the SSH `mpint` the exchange hash takes); `verify` for `ssh-ed25519`,
`ecdsa-sha2-nistp256`, `rsa-sha2-256` and `rsa-sha2-512`, over SSH's
blobs; `seal`, `openLength` and `open` for whole packets under
`chacha20-poly1305@openssh.com` and `aes128`/`aes256-gcm@openssh.com`;
AES-CTR and `bcrypt_pbkdf` for OpenSSH key files. Nothing draws random
bytes: PuTTY's `random_read` answers only what a row supplies (the X25519
private value) and is a crash otherwise. Nothing keeps state: a packet
cipher is keyed again per packet from the sequence number and the count of
packets under those keys, AES-GCM's nonce counter set to the starting IV's
plus the count, as that many of PuTTY's `next_message` would leave it.
Signing (step 6) is not here yet.

**Two places PuTTY accepts what the standards refuse**, found by
Wycheproof: an RSA signature not below the modulus (RFC 8017 §5.2.2), and
an Ed25519 point encoding `x = 0` with the sign bit set (RFC 8032 §5.1.3).
`ssh_crypto.c` refuses both before PuTTY sees them;
`docs/upstream/putty-verify-accepts-malleable-signatures.md` has the
report, not filed.

**The gate.** `packages/ssh-crypto/tests/make-vectors.py` writes
`vectors.txt`, 2,421 vectors, none from PuTTY: FIPS 180's and RFC 4231's
and 2202's examples and random inputs against Python's `hashlib` and
`hmac`; RFC 7748's X25519 parties and Wycheproof's `x25519` (266);
Wycheproof's `ed25519`, `ecdsa_secp256r1_sha256` and the six
`rsa_signature_{2048,3072,4096}_sha{256,512}` files, as SSH blobs (2,000
with OpenSSH's own); `ssh-keygen -Y sign`'s signatures with each key type;
36 packets sealed by `cryptography`'s ChaCha20, Poly1305 and AES-GCM to
OpenSSH's two specifications, with counters that wrap; SP 800-38A's
AES-CTR; and three `ssh-keygen` key files with a passphrase, which must
decrypt to equal check words and the public key, and must not under the
wrong passphrase. A packet is also opened with each of seven bytes
changed and under the next nonce, and refused. Left out, and counted in
the file's head: Wycheproof's "acceptable" cases (x25519 254, ed25519 29,
rsa 6), which a verifier may take either way, and 221 ECDSA signatures
whose DER does not parse and so have no SSH form. `tests/build.sh` builds
the runner (`--windows` for the `.exe`); `ssh-crypto-tests` reads
`vectors.txt` and ends with status 1 on any failure. Since 2026-11-13 the
check is a suite on `gren-unit-node`'s native runner (geng-lang
`m1b-test.md` §TS11, Dnene54): a test for each kind of vector, a failing
one showing its counts and first failures, and the runner's arguments
taken (`-v` for each kind's time, a glob such as `'Vectors.hmac'`).

| | nene (Ryzen 9 9950X), Linux | beelink1 (Ryzen 7 5700U), Windows 11 |
|---|---|---|
| vectors | 2,421 pass | 2,421 pass |
| chacha20-poly1305, MB/s | 486, 489, 493 | 188, 189, 191 |
| aes128-gcm, MB/s | 1,560 (three runs) | 860, 871, 871 |
| aes256-gcm, MB/s | 1,560 (three runs) | 945, 958, 972 |

Measured by `ssh-crypto-tests --bench`: 2,048 packets of 32,756 bytes
sealed with each, from Geng, each call keying again. On Windows the
clock's 15.6 ms steps make a run of about 70 ms good to some 20%, which is
why AES-128 reads slower than AES-256 there. Against SC4's: PuTTY's
ChaCha20-Poly1305 seals at about half of SC4's scalar C ChaCha20 alone on
nene and 1.8 times the Geng probe's 270 MB/s; AES-GCM with AES-NI and
CLMUL at three times that. Either is far above what a connection carries.
On nene, decrypting ChaCha20-Poly1305 would add about a fifth to the CPU
the core spends parsing a `cat` of a large file (108 to 124 MB/s,
`geng-plan.md` §1.3); AES-GCM about a fourteenth.

## SC14 · The transport as built (2026-11-10)

`packages/ssh` is SC11's step 4: `Ssh.Transport`, the client's side of
RFC 4253, in Geng with no I/O and no clock, over `Ssh.Wire` (SSH's data
types, every length checked before anything is taken) and `Ssh.Random`
(HMAC_DRBG with SHA-256, NIST SP 800-90A §10.1.2, seeded once with 32
bytes of `Os.Random`).

**Its shape.** `start`, `receive`, `send`, `rekey` and `disconnect` each
answer a step: the transport after, the bytes to write, and events
(`Banner`, `ServerVersion`, `HostKey`, `KeysChanged`, `ExtInfo`,
`Received`, `Closed`, `Failed`). Everything random comes from the seeded
generator, so a seed and the server's bytes decide every byte written:
`ssh-tests --record` writes a session and `replay` runs it again with no
server. The host key is reported with its signature checked; whether it is
the host's (`known_hosts`) is step 5's, and the layers above must not send
a secret before it is settled.

**What it does.** The version line (up to 1,024 lines before it, as RFC
4253 §4.2 allows, each shown); packets to OpenSSH's 256 KiB; KEXINIT with
`ext-info-c` and `kex-strict-c-v00@openssh.com` on the first exchange;
curve25519-sha256 and its libssh name; the exchange hash and keys of RFC
4253 §7.2; the host key's signature by `SshCrypto.verify`; NEWKEYS each
way; strict KEX, its first-packet rule, nothing but the exchange's messages
until it is done, and the sequence numbers reset at every NEWKEYS, as
draft-miller-sshm-strict-kex says ("for each subsequent KEX"); a server's
wrong `first_kex_packet_follows` guess dropped; a new exchange either side
begins, the layers' packets held until it is done; a host key that
changes between exchanges refused; a new exchange each GiB, or at 2^30
packets under one key; `EXT_INFO` reported; DISCONNECT both ways.

**Measured against OpenSSH 9.6p1** (`tests/sshd.py`, an sshd of the test's
own on 127.0.0.1 with host keys of each type): each of the three ciphers
with each of the four host key algorithms, twelve exchanges, each followed
by `ssh-userauth` accepted and a `none` authentication refused, which
needs both directions' keys; the defaults; refusals that name what the
server offers when no cipher, host key or kex is shared. **OpenSSH does not
take a client's new exchange before authentication**: it answers the
KEXINIT with UNIMPLEMENTED (`dispatch_protocol_error: type 20`). The
transport turns that into a failure instead of waiting forever; a
client-begun exchange against sshd waits for step 6. Against **Windows 11's
own sshd** (OpenSSH_for_Windows 9.5p2, LibreSSL, beelink1), the Windows
build made all twelve exchanges.

**The scripted server** (`tests/scripted.py`, Python's `cryptography`)
does what sshd does not, one thing a case: banner lines; an SSH-1 version;
no line in 8 KiB; a length of 2^31; padding of 3; a KEXINIT cut short; an
IGNORE before the KEXINIT with strict KEX (refused) and without it (taken);
a wrong guess; a signature over the wrong hash; an all-zero X25519 value;
NEWKEYS early; two KEXINITs; a MAC that does not hold; a new exchange it
begins (taken), and one that changes its host key (refused); DISCONNECT. 18
cases. The first version of that server reset sequence numbers only at the
first NEWKEYS, and the client's failure there led to the draft's text.

**Replays and fuzzing.** Three recorded sessions, one a cipher, replay to
the same bytes on Linux and Windows. `ssh-tests fuzz` replays them with the
server's bytes changed (bytes replaced, a run cut out, reads split
elsewhere), 5,000 runs each in the gate: about a third end as recorded,
two thirds with a failure the transport names, a few wait for bytes that
never come, and none crashes or speaks after failing. Its first run found
a crash in PuTTY: an `ssh-ed25519` key shorter than 32 bytes fails an
assertion in `eddsa_decode`. `ssh-crypto-tests --fuzz`, written then, found
a second, an even RSA modulus in `mp_modpow`. `ssh_crypto.c` now checks
every key and signature blob's shape before PuTTY sees it (`well_formed`),
and 200,000 rounds of that fuzzer since crash nothing and verify no random
signature or packet. Both are reproduced against PuTTY's code alone, and
`docs/upstream/putty-asserts-on-malformed-host-keys.md` keeps the report,
not filed.

**The gate:** `packages/ssh/tests/gate.sh`, 79 s on nene: ssh-crypto's
2,421 vectors and 20,000 fuzz rounds, `sshd.py`'s 21 cases (three of them
replays), `scripted.py`'s 18, and 15,000 fuzzed replays.

**Not yet:** keepalives (`keepalive@openssh.com`, step 7's); a time limit
on an exchange or on the version line (the caller's clock); and a
client-begun exchange against a real server after authentication (step 6).

## SC15 · known_hosts and ssh_config as built (2026-11-10)

SC11's step 5, in `packages/ssh`, both pure: the caller reads the files.

**`Ssh.KnownHosts`** parses a `known_hosts` file (each line that is not
an entry is reported with why), finds the lines for a host (by its name on
port 22, `[name]:port` otherwise; patterns with `*`, `?` and `!`, without
regard to case; hashed `|1|salt|hash` names by HMAC-SHA1), judges a key
(`Known`; `Unknown` with the types the host is known by; `Changed` with the
lines; `KeyRevoked` for a key on a `@revoked` line, whatever its names),
writes the line for a new key, plain or hashed, and orders the host key
algorithms so that those whose type the host is known by come first, as
OpenSSH's `order_hostkeyalgs` does. That last is what SC2.1's RHEL8 finding
needs: a host known by its ECDSA key is asked for ECDSA first.
`@cert-authority` lines are left out until certificates are taken.
`tests/make-known-hosts.py` makes a file of every kind of line with keys
from `ssh-keygen` and hashed lines from `ssh-keygen -H`, and holds the lines
found for 16 names to what `ssh-keygen -F` finds: 34 cases with the
verdicts and orders, all passing. One expectation of mine was wrong, not
the code: a host known by an Ed25519 key through `*.example.com` shows a
*changed* key when another Ed25519 key comes, not an unknown one.
Since 2026-11-13 `ssh-tests known-hosts FILE` and `ssh-tests config FILE`
run their cases as suites on gren-unit-node's native runner, a test for
each (`vt-core.md` §VC61), the runner's arguments after the file.

**`Ssh.Config`** parses `ssh_config` lines (any case, `=` or space, double
quotes, a `#` after a space ending the line) and resolves a host as `ssh
-G` does, for the keywords SC7 lists. `ssh -G` is the oracle
(`tests/make-config.py`, 30 cases, all passing), and it corrected five
things I had from the documentation and SC7:

- **`Host` patterns are case-sensitive and comma is not a separator**:
  `Host build` does not take a host typed `BUILD`, and `Host alpha,beta`
  is one pattern that takes neither. `Match host` and `Match originalhost`
  are the other way: lists split at commas, case not regarded.
- **`SetEnv`'s first line wins whole**; it does not add up as `SendEnv`
  and `IdentityFile` do.
- **`RemoteCommand`'s tokens are expanded** (`echo %h` printed as the host
  name), as `UserKnownHostsFile`'s are; `IdentityFile`'s are printed as
  written.
- **`IdentityAgent none` is printed**.

Measured as SC7 said: `Match host` sees a `HostName` set by an earlier
line; a later `User` is not seen by an earlier `Match user`; `Match final`
blocks apply on a second pass, adding only what the first left unset; an
`Include` inside a `Host` block that does not match is not read, and what
an included file's own `Host` lines do ends with the file. A relative
`Include` is under `~/.ssh`, which no case tests, so as not to write there.
`Match exec` and `Match localnetwork` are not judged: the block is left out
and a problem says so.

**Not yet:** the `config.toml` host entry applied as a `Host` block before
the file's (question 9) and the system file after it, which come with the
window (steps 8 and 9); `CanonicalizeHostname`; the algorithm lists'
`+`, `-` and `^`; recording the cases on beelink1 with Windows' OpenSSH,
whose paths differ.

## SC16 · User authentication as built (2026-11-10)

SC11's step 6, without the agent.

**Keys stay in C** (SC12 question 7). `SshCrypto.keyFileInfo` reads an
OpenSSH key file's public half without its passphrase; `loadKey` takes the
file's text (read by Geng, which SC36 keeps only while it signs), runs
`bcrypt_pbkdf` and AES-256-CTR on a thread of its own,
checks the two check words, and has PuTTY make its key of the private part
(`ssh_key_new_priv_openssh`), clearing every copy of the decrypted bytes
and of the passphrase it was handed; Geng holds a handle. `sign` signs on
a thread, as the server's algorithm asks (`rsa-sha2-512` or `-256` for an
RSA key); `forget` frees the key and PuTTY clears its numbers, after any
signature in flight. A canceled signature still hands its work back, so
the key is freed and cleared on the program's thread. Ed25519, ECDSA
P-256, P-384 and P-521 and RSA; FIDO keys and PEM files not yet.
`ssh-crypto-tests`' 14 `keyload` vectors (`ssh-keygen` files of each type,
with a passphrase and without) hold the public key to the `.pub` file,
sign and verify, refuse a wrong passphrase and a forgotten key: on Linux and
Windows 11.

**`Ssh.Auth`** is RFC 4252 and 4256's client, as pure as the transport:
the `ssh-userauth` service, `none`, then the methods the server allows in
the client's order. It asks the caller for a signature, a password or
answers to prompts, and the caller may refuse each. A key is offered first
without a signature, and signed only after the server's PK_OK, so a key
with a passphrase is unlocked only when it would be taken; an RSA key signs
with `rsa-sha2-512` unless `server-sig-algs` offers only `-256`. It reports
the banner, each refusal with the methods left, partial success, a
password-change request (which it does not answer: the method is given
up), success, and running out.

**Against OpenSSH 9.6** (`tests/sshd.py`, `ssh-tests login`), OpenSSH
checked the client's Ed25519, ECDSA P-521 (behind a passphrase), RSA
`rsa-sha2-512` and, with `PubkeyAcceptedAlgorithms rsa-sha2-256`,
`rsa-sha2-256` signatures; an unknown key before a known one; a wrong
passphrase (the key is given up, and nothing is left); `MaxAuthTries 2`
(the server closes with "Too many authentication failures"); no key; and
a new exchange begun by the client **after** authentication, which
OpenSSH takes (SC14: before, it does not). Against **Windows 11's sshd**
from nene, the test client logged in with an Ed25519 key and made a new
exchange. **The scripted server** plays what a server without root cannot
check: a password, a wrong one twice, a banner, two prompts, two rounds
of keyboard-interactive, partial success, and a password-change request.
Gate: 9 login cases in `sshd.py`, 7 in `scripted.py`.

**The agent.** `Ssh.Agent` writes and reads the agent protocol's messages
(draft-ietf-sshm-ssh-agent): the keys it holds, and a signature by one,
with the RSA flags; the agent's private keys never leave it. On Linux the
connection is geng-lang's `Os.Net.connectLocal` (Dnene42) to
`SSH_AUTH_SOCK`. `ssh-tests login --agent` offers the agent's keys after
the key files', and asks the agent to sign. Against an `ssh-agent` of the
case's own and OpenSSH 9.6: an Ed25519 key, an RSA key (`rsa-sha2-512`),
an unknown key before a known one, and a key added with `ssh-add -c`, which
with no way to confirm the agent refuses to sign, so the login runs out of
keys. 4 cases in `sshd.py`.

**Not yet:** Windows' agent pipe and Pageant (step 9); `publickey-hostbound-v00@openssh.com`;
which keys to offer from `~/.ssh/config` (`IdentityFile`, `IdentitiesOnly`),
which is the window's (step 8).

## SC17 · The session as built (2026-11-10)

SC11's step 7: `Ssh.Connection`, RFC 4254's client for one session
channel, pure as the layers under it.

**What it does.** It opens a `session` channel with a 2 MiB window and
32 KiB packets, as OpenSSH's; asks for the terminal (`pty-req`, its type
and size, and its modes: `IUTF8` set for a UTF-8 terminal and cleared for
any other, as V49 does for a local pty), each variable (`env`, no reply
asked, since OpenSSH says nothing to one its `AcceptEnv` does not take),
then the shell or the command; and matches the replies to the requests
that asked, in order, so a refused terminal or command ends the session
with why. It sends the program's input in the server's window and
largest packet, keeping the rest until a `WINDOW_ADJUST`, then the EOF
after it; gives its own window back once half is used; sends
`window-change`; reports output and error output as bytes in no character
set, `exit-status`, `exit-signal`, and the channel's close, closing its
side. A server's global request or channel request that wants an answer
and is not one of these is refused (OpenSSH's `hostkeys-00@openssh.com`
asks none). A keepalive is `keepalive@openssh.com`, a global request the
server must answer, and those unanswered are counted for the caller's
`ServerAliveCountMax`. A window or packet size of 2^31 or more is read as
2^31 - 1 (`Wire.uint32Clamped`), since some servers send 2^32 - 1.

**Against OpenSSH 9.6** (`sshd.py`'s 13 session cases, after an Ed25519
login): **EUC-KR bytes** (`printf` of 한글's `c7 d1 b1 db`) arrive as
they were sent; `exit 3` is exit status 3; `stty size` on a 100 by 30
terminal says `30 100`; a resize to 120 by 40 before a line is read says
`40 120`; `stty -a` shows `iutf8` for a UTF-8 terminal and `-iutf8` for
one that is not; `LANG=ko_KR.EUC-KR` reaches the command under `AcceptEnv
LANG` and is dropped without it; 5,000,000 bytes out and 3,000,000 bytes in
(`wc -c` after the EOF), so both windows turn over many times; error
output; `kill -TERM $$` as the TERM signal; a keepalive. **Against
Windows 11's sshd** from nene: output, exit status 3, and a terminal 100
columns wide, through ConPTY.

**Not yet:** `SetEnv` from `~/.ssh/config`, which the window passes as
`env` (step 8); a server's global requests before the channel opens go to
the layer that has the session, which the window's loop is (step 8);
`tmux -CC`; X11 and agent forwarding, port forwarding.

## SC18 · The window's session (step 8, begun 2026-11-10)

**`Ssh.Session`** is the client as one task, for puritty's window to run
beside its loop: it connects, makes the exchange, holds the host's key to
`known_hosts`, logs in with the key files and an agent, and runs the
session channel, telling the window what happens through a `Source` of
notices (`Status`, `Asking`, `Banner`, `Started`, `Output`, `Exited`,
`Failed`, `Ended`) and taking keys, sizes, answers and a hang-up through a
`Source` of inputs. Its loop races the socket's read, the inputs and the
keepalive's timer; a read and a `Source.next` that lose keep what they
took (D1045, D377).

What it decides, as OpenSSH does and SC9 asks:

- **Nothing goes to a server before its key is settled.** Authentication
  begins only when the keys are in use *and* the host's key is trusted.
- **A known key** goes on; **a revoked one** is refused; **a changed one**
  is refused with no question, the message saying which line of the known
  hosts holds the old key and what to do if the host was rebuilt; **an
  unknown one** is refused under `StrictHostKeyChecking yes`, written
  without a question under `accept-new` and `no`, and asked about under
  `ask` (the default): trust and remember, trust this once, or decline.
  Under `accept-new`, a key of a type the host is not known by, when it is
  known by another, is asked about too (SC30).
  The known key types order the host key algorithms (SC15).
- **A key file with a passphrase** is asked about only when the server
  would take its key (SC16), and asked again after a wrong passphrase,
  three tries in all; the key is loaded, signs, and is forgotten.
- **Keepalives**, when `ServerAliveInterval` is set, end the session after
  `ServerAliveCountMax` go unanswered.
- **The exit status** is the program's, 255 for a signal, as `ssh` gives.

`ssh-tests session` drives it as the window does, answering from its
options; `sshd.py`'s ten `driver-*` cases hold the decisions above
against OpenSSH 9.6, with the port, the file's path, the fingerprint and
the user masked in the pins.

**The window** (puritty `app/src/Main.geng`, `Backend.geng`). A host
whose `client` is `"built-in"` (`settings.md` ST28) starts `Backend.ssh`
instead of a program on a pty: its options are `Ssh.Session.optionsFor`'s,
`~/.ssh/config` and what it includes resolved by `Ssh.Config` with the host
entry's user, port and key first, as `ssh -l -p -i` put theirs (question
9), the home, the local user and `SSH_AUTH_SOCK` from the environment, and
the terminal's size and character set (`IUTF8` as V49 says). A small
supervisor runs the session, and runs it again on a reconnect, until the
window hangs up. `Backend.read` answers the terminal's bytes or a notice,
which a pty never sends.

**puritty's own screen** (SC9) is up before the session runs, while it
asks, and after it failed: a `Vt.Term` puritty writes, of the window's
size, drawn instead of the session's, its text from the server (a banner,
a prompt's words) with every control character shown as `?`; the window's
title is `puritty: ssh to NAME` while it is up, which no server can set,
since the session's own title is not shown until it runs. Keys go to it:
`A` trusts and remembers an unknown key, `O` trusts it once, `Esc`
declines; a password, a passphrase and a server's prompts are typed
there, shown as `*` unless the server asks for an echo, with what an IME
commits taken as typed; after a failure, `Enter` closes the window and `R`
connects again. A session that ends ends the window with its exit status
(`Exited`), which is puritty's exit status, 255 for a signal.

**The gate** (`harness/sshwindow.py`): `puritty --host test` on Xvfb
against the local sshd, keys pressed with xdotool. Eight cases hold the
title while puritty's screen is up, puritty's exit status (the command's,
7), whether `known_hosts` took the key, and the size `stty size` saw
there (24 80): trust and remember, trust once, a known host, a passphrase,
a wrong passphrase then the right one, a key declined (the failure screen,
then Enter: status 0), a changed key, and no key that logs in followed by
R and Enter.

**Not yet:** the strip outside the cell grid that SC9 asks for (the title
is the marker for now); the changed-key dialog (a changed key is refused
outright, which is stricter); a jump host (the built-in client does not
take `jump` yet; such a host stays OpenSSH's); the session's exit status
when it is killed by a signal, which is 255 as `ssh`'s.

## SC19 · The agents on Windows (2026-11-10)

SC11's step 9, its agent part. Gilbert allowed turning on beelink1's
OpenSSH agent service and running Pageant (2026-11-10).

**An agent is a socket or a pipe.** `Ssh.Session.AgentPath` is
`LocalSocket` (Linux's `SSH_AUTH_SOCK`, through `Os.Net.connectLocal`) or
`Pipe` (a Windows named pipe, opened with `Os.File.open` for reading and
writing, which Windows' `os` reads on a thread of its own and writes in
place). The options carry a list, tried in turn until one lists its keys;
`IdentityAgent none` empties it, `IdentityAgent SSH_AUTH_SOCK` keeps the
platform's, and a path names one. Each platform's list is `SshAgents`'s
(kept apart from `Platform` so the application's tests, on node, need no
native package): on Linux `SSH_AUTH_SOCK`; on Windows the one
`SSH_AUTH_SOCK` names if it is set, else **Windows' OpenSSH agent**,
`\\.\pipe\openssh-ssh-agent`, then **Pageant**.

**Pageant's pipe** is named as PuTTY names it (`agent_named_pipe_name`,
`capi_obfuscate_string`): `\\.\pipe\pageant.USER.HASH`, USER the
user principal's name before its `@` (else the logon name), HASH the
SHA-256 in hex of "Pageant", NUL-padded to `CryptProtectMemory`'s block
and protected by it with `CRYPTPROTECTMEMORY_CROSS_PROCESS`, as an SSH
`string`. The C (`Locale.pageantParts` in `packages/win32`, linking
`crypt32` and `secur32`) answers the name and the protected bytes;
`SshCrypto` hashes them.

**Measured on beelink1** (`harness/windows/agents/`), against the test
sshd on nene listening on the LAN, with keys of the test's own:

- **OpenSSH's agent**: the service started, a test key added with
  `ssh-add`, and `ssh-tests.exe session ... --agent-pipe
  \\.\pipe\openssh-ssh-agent` logged in with the agent's key alone and
  ran `exit 7`. Then `ssh-add -D` (Windows' agent keeps keys in the
  registry until then), the service stopped and set back to Disabled.
- **Pageant** (0.85's `pageant.exe` from PuTTY's site, its signature
  valid, Simon Tatham's), run with the test key as a PPK: `puritty.exe
  --host test` (client built-in, its `%APPDATA%` and `HOME` the test's
  own) found the pipe by the name above, `pageant.yosup.9cf31a…`, logged
  in with Pageant's key while OpenSSH's agent was stopped, and exited 7,
  the command's status.

Each run leaves beelink1 as it was: no process left, the files removed,
the service Disabled, no key in the agent's store.

**The default on Windows** (2026-11-10): Gilbert made the built-in
client Windows' default before his own EUC-KR session, which SC12
question 6 had waited for. `Platform.defaultClient` is `"built-in"` on
Windows and `"openssh"` on Linux (question 5); `client = "openssh"` keeps
a host on `ssh.exe`, and a host with a jump host stays OpenSSH's. Quick
connect (`user@host:port` in the host list) and `puritty ssh TARGET` make
a host with no `client`, so they take the default too. On beelink1 a host
with no `client` line logged in through Pageant, which `ssh.exe` does not
use, and exited with the command's status.

**Not yet, of step 9:** Gilbert's own session to an EUC-KR host;
passwords kept in Windows' Credential Manager (built: `saved-secrets.md` PW8); the strip of SC18. (The
jump host was built the same day, SC21; the changed-key dialog in SC28.)

## SC20 · A typed secret shown as bullets (2026-11-10)

Gilbert, typing a password on Windows: a star rose while Shift was held
and fell back when it was let go. Shift was not the cause. Two scripted
runs on beelink1 held Shift (once, then repeated as a keyboard repeats
it), and the frames with Shift held and let go were identical. What
moved was a font's ligature. Fira Code, his font, joins `***` and draws
its middle star higher, so the third star typed raised the second, and
the fourth undid it. The same shows on Linux with Fira Code, three stars
at the end of the passphrase line.

U+200C ZERO WIDTH NON-JOINER between the stars did not stop it: the core
joins it to the star's cell and HarfBuzz is given it, but Fira Code's
rule still matched. What is typed at a password, a passphrase or a
hidden answer is now shown as bullets (U+2022), which no font joins.
The core gives a bullet one cell, as its widths (Ghostty's) do every
ambiguous-width character. Fira Code, Cascadia Mono and DejaVu Sans Mono
each have the glyph. Checked on Linux with Fira Code: eight bullets,
level. The sshwindow gate passes, 8 of 8.

**The cursor after what is typed.** The own screen's cursor showed where
its text ended, at the start of the line under the last hint, not after
what was being typed. Each line that takes typing now ends what is typed
with DECSC (ESC 7), and the screen ends with DECRC (ESC 8). The cursor
is drawn after the last bullet, and the IME's candidate window follows
it there. Checked on Linux; the sshwindow gate passes, 8 of 8.

## SC21 · Jump hosts (2026-11-10)

The built-in client goes through jump hosts as OpenSSH's `ProxyJump` and
`-J` do, so a host behind a bastion no longer falls back to OpenSSH (SC18
had left it there).

**How.**

- **Hops before the host.** `Session.run` takes the jump hosts, in order,
  before the host. Each hop is a session of its own over the previous
  one's link: its key is checked against `known_hosts`, and its user logs
  in with its keys, its agent or a password, asking in the same window.
  Its status lines and its failure begin with `jump host NAME:`.
- **A channel to the next.** Once logged in, a hop opens a `direct-tcpip`
  channel (RFC 4254 §7.2) to the next hop or the host
  (`Connection.openDirect`). The next connection's transport runs inside
  that channel, so a jump host carries only encrypted bytes.
- **The link.** A session's transport reads and writes a `Link` (read,
  write, close): a socket, or a hop's channel. When a hop's channel is
  open, a process of its own (`carry`) runs the hop. It races the hop's
  link, the next connection's writes and the keepalive timer, as the
  session's loop does.
- **The end, down the chain.** When the host's session ends, it closes
  its link. The hop then closes its channel and its connection, and so on
  down. If a hop ends first, the next connection reads its end and says
  the server closed the connection.
- **A refusal says why.** A channel the jump host refuses is said with its
  reason: forwarding not allowed there (`AllowTcpForwarding no`), or the
  connection to the host failed.

**Where the hops come from.** A puritty host's `jump` comes first; if it
has none, the user's `~/.ssh/config` `ProxyJump` does (`Hosts.jumpSpec`).
`jump` is written as OpenSSH's `-J` takes it: another puritty host's name
becomes that host's `user@host:port`. A `ProxyJump` value is a
comma-separated list of `[user@]host[:port]`, an `ssh://` before one taken
off. Each hop is resolved through `~/.ssh/config` as a host of its own
(its `HostName`, `User`, `Port`, `IdentityFile`, known hosts and agent),
as `ssh -J` does. Two limits:

- A jump host's own `ProxyJump` is not followed.
- A puritty host named as a jump keeps its user, host and port but not its
  `identity`, which `-J` cannot carry either. Its key comes from
  `~/.ssh/config` or the agent.

**Held.** The ssh gate (`packages/ssh/tests/sshd.py`) has five jump cases
against two or three local sshd:

- through one jump host, every key known;
- the jump host's key unknown and trusted once;
- through two jump hosts;
- a jump host with `AllowTcpForwarding no`, refused with that reason;
- the host down, refused with "the connection failed".

The host's `SSH_CONNECTION` shows the connection came from the jump host.
The ssh gate is 62 of 62. `harness/sshwindow.py` has a `jump` case:
puritty's window, a host entry with `jump = "user@127.0.0.1:PORT"`, the
remote command's exit status and terminal size through it. That gate is
9 of 9.

## SC22 · A nicer login: Gilbert's question, for later (2026-11-11)

*Gilbert, 2026-11-11*, with a screenshot of ChromeOS's Terminal: it asks
for an ssh password in a box over the terminal, "gram@host's password:",
a field and an eye to show it. Can puritty do that on Windows, a window
with no title bar, and is puritty really held to one window a process?

Answers, not built:

- **ChromeOS's box is not a window.** It is drawn inside the terminal's
  window, over its text. puritty can do the same: the renderer's UI
  records (rounded boxes, text, text in a named font, clipping;
  `settings-gui.md`) already draw the settings window, so the password
  question (SC20's bullets) can become a centered box with a field and a
  show button, drawn over the terminal, with the terminal's line kept
  as a record of what was asked.
- **Windows has windows with no title bar** (`WS_POPUP`), so a separate
  one is possible. An overlay is the better choice: a second window can
  open behind the first, lose the focus, or land on another screen.
- **One window a process is puritty's limit, not the systems'.** Win32
  and X11 both give a process as many windows as it wants. puritty's
  window packages (`packages/win32`, `packages/x11`) keep one window's
  state, and the settings window is a second process because of that.
  Lifting it is work in those packages and in `Main`'s loop. tmux's tabs
  and floating panes (phase 4) are drawn inside one window and need none
  of it.

## SC23 · The question in a box over the screen (2026-11-11)

*Gilbert, 2026-11-11:* do the password box (SC22's first answer). The ssh
session's questions, a host key not known, a password, a key's passphrase,
a server's questions, and why a session could not go on, are asked in a
box in the middle of the window, in the settings window's look, over
puritty's own screen, which keeps the connection's lines. The box has a
title, lines, a field with bullets for a secret (the typed text where the
server says it may be shown) and a caret, and the keys that answer. The
keys are the same as before (SC18, SC20), and the sshwindow gate's nine
cases pass unchanged.

- **`app/src/Dialog.geng`** draws it with the renderer's interface records
  (rounded boxes, text, a clip), sized from the cell's height as the
  settings window's are, `Text.width` placing the caret, a line cut to fit
  with an ellipsis. A key's passphrase is asked by the key's file name, its
  path on the line under it.
- **`Main.draw`** writes puritty's screen without the question (`ownTerm`'s
  `boxed`), frames it, and puts the box's records after the cells' runs; in
  the frame the box comes or goes in, every cell is drawn (`overlaid`), so
  nothing of it is left behind. An input method's window goes to the
  field's caret.
- **The executor** (`puritty_text.c`, `pt_frame`) read interface records as
  they came, and draws the runs' glyphs only after the list is read, so a
  box after the runs would have had the terminal's letters drawn over it.
  Interface records after runs are now drawn after the glyph passes; and a
  frame with interface records shows every row again, since a box may lie
  on rows no run changed. The settings window's lists, which have no runs,
  draw as before.

Tested: the pixel gate has `ui-over-cells` (`over`, a mode of its own:
text, then records drawn over its cells in a frame of every cell, as
`Main` draws one), 42 of 42; `harness/sshwindow.py --shots` saves the
window as each question is asked.

## SC24 · A key's thread read what it had handed over (2026-11-11)

*Gilbert, 2026-11-11, after geng-lang's §OS34 (a name lookup's cancel
read freed memory):* "if we made the mistake once, we might have made it
again." Every thread puritty and geng-lang start, and every handover to
one, was read: `geng_thread_start`'s six callers, the runtime's own
threads (the program's, Windows' timer, `thread_main`), Windows' thread
pool (`QueueUserWorkItem` for a console's close, `RegisterWaitForSingleObject`
for a child's exit), and every `geng_post_send`.

Two had the fault's other side, in `ssh-crypto`'s `load_run` (a key file
loaded) and `sign_run` (a signature made): the thread sends its struct to
the program thread, which frees it when it takes the message, and then
read `l->post` / `s->post` from it for `geng_post_done`. Probed: with a
20 ms sleep after the send, the old code's read differed from the post
every time, ten times in one run of the suite, sometimes a misaligned word
(`0x7f50fc016`, as §OS34's), sometimes a pointer into other memory, where
`geng_post_done`'s write would have gone unseen. Both now read the post
before the send; `loadKey` returns its cancel from a local too, though
`l` cannot be freed before it returns there. The others hand over nothing
they touch again: the window thread is given `NULL`, the console's close a
handle's value, the exit wait an operation only the program thread ends,
and `thread_main` copies its start before freeing it.

**The rule, for every thread start and every send:** read what you need
from the handed-over struct into locals first; once the thread is started
or the send has answered 1, the struct is not yours.

Held by `ssh-crypto`'s `keyload` (14) and the ssh gate (the transport, 25
scripted cases, the fuzzers, known-hosts 34, config 30), and the probe
above, not kept.

## SC25 · Two logins at once corrupted PuTTY's curves (2026-11-12)

**Found** by restoring tabs (`tabs.md` TB10): a host's window with two
tabs, restored, connects both sessions at once, and the server refused
both logins. Its log said `Accepted key` and then `Failed publickey`: the
key was right and the signatures wrong. Pressing R in each tab connected
it, since by then nothing else ran.

**Why.** ssh-crypto loads and signs with keys on threads of their own
(D897, SC16), and verifies host keys and reads public keys on the
program thread. PuTTY runs its cryptography on one thread: it makes each
elliptic curve the first time it is used, in a static with no lock
(`ecc-ssh.c`'s `ec_ed25519()` and six others), and each curve keeps a
Montgomery context whose scratch numbers every multiplication on that
curve writes. Two of those at once on one curve overwrite each other's
numbers. Before tabs, one window held one session and never signed twice
at a time, so it never showed.

**Shown first, then fixed.** `packages/ssh-crypto/tests` gains
`--at-once KEYFILE`: a fresh process loads an ed25519 key four times at
once, signs with each at once, and checks every signature with `verify`.
Before: 19 of 20 runs failed to load the keys (PuTTY checks a loaded
key's public half against its private one) and the twentieth made four
wrong signatures. Making every curve on the program thread before the
first key thread was not enough: with the curves made, the loads still
failed in 30 of 30, which is how the scratch numbers were found.

The fix is one lock over PuTTY's curves (`ssh_crypto_lock.c`: a pthread
mutex, an SRW lock on Windows), held around every call that does curve
arithmetic: loading a key and signing (on key threads), and verifying a
signature and reading a key's public blob (on the program thread). The
key exchange's curve25519 is used only on the program thread and is not
under it. The vendored PuTTY code is not touched. After: 100 of 100 runs
load four keys and make four signatures that verify, and 20 of 20 on
beelink1 (`tests/build.sh --windows`, the SRW lock); the vectors pass
(2,421); `bench/tabs/restore.py` restores a host's two tabs and both log
in. A signature waits for another's, a few milliseconds for ed25519, and
the program thread waits as long when it verifies a host key meanwhile.

## SC26 · A reconnect asked for the old size (2026-11-12)

**Found** by Gilbert on Windows: a session to a Linux box with tmux,
started on a laptop's small screen; the laptop closed, the connection
dropped, and at a desk with two big monitors he pressed R and ran
`tmux attach`. tmux drew the session in a small rectangle at the top
left of the window until he changed sessions.

**Why.** The terminal's size reached the server in three ways, and two
of them lost it:

- The `pty-req` asked for the size in the options, made once when the
  window began: the settings' `columns` and `rows`. A reconnect ran the
  same options again, whatever size the window had since.
- A resize while the session was down went to the backend's wait for R
  or a hang-up (`Backend.afterEnd`), which dropped it.
- A resize before the connection existed (the key exchange, a question
  asked: a passphrase, a host key) went to `Session.onInput`, which had
  no connection to give it to and dropped it. A jump host drops it too
  while it connects (`role = Forward`).

The third way, `window-change` on a running session, was right, and
`Connection.resize` already folded a size given while its channel opened
into the `pty-req`.

**Fixed** in each place. `Session.resized` puts a new size into the
options while there is no connection, so the `pty-req` asks for it;
`afterEnd` does the same with a resize while the session is down; and
the reconnect is given the window's size (`Backend.reconnect size`, a
resize before the reconnect). As a backstop for the jump hosts, `Main`
sends the window's size when a session starts (`sshTold`); the same size
again is a `window-change` the server takes as nothing new.

**Shown first.** `harness/sshwindow.py` gains two cases, the remote
command writing `stty size`: `resize-while-asking` resizes the window at
the passphrase question, and `resize-then-reconnect` drops the
connection (the command kills its sshd, so no exit status comes), resizes
the window and presses R. Before the fix the remote side saw `24 80` in
both, `24 80, 24 80` in the second; after, `29 100`, and `24 80, 29 100`.

If tmux still draws a small rectangle after this, the other cause is
tmux's own: the dropped connection's client can stay attached on the
server until its TCP connection times out, and with `window-size
smallest` (tmux before 3.1, or set so) the window keeps that client's
size and fills the rest with dots. `tmux list-clients` shows it, and
`tmux attach -d` detaches it.

## SC27 · What the fallbacks hid, said or refused (2026-11-13)

Marking every fallback that can run (`docs/vt-core.md` §VC64) found eleven
that hid something in the ssh client and its caller. Each is now said or
refused:

| where | was | now |
|---|---|---|
| `Config.checked` (`Port`) | `abc`, `0`, `70000`, `0x16` silently 22 | the line is left out and a problem names it, as `ssh -G` refuses it |
| `Config.checked` (`ServerAliveInterval`) | `1m`, `1h30m` silently 0: only bare seconds read | OpenSSH's time forms (`convtime`: `s m h d w`, either case, `1m30`), kept in seconds as `ssh -G` prints them; anything else left out and said |
| `Config.checked` (`ServerAliveCountMax`) | `3x` silently 3 | `+4` and `07` read, as `strtonum` does; anything else left out and said |
| `Config.matchLine` | `Match host` with no argument judged against `""` | the block is left out and said |
| `Connection.onChannel` | a window adjustment, data or extended data that does not read dropped, losing output or stalling | the session ends, `Refused`, as an unreadable confirmation already did |
| `Transport.sendPacket` | a packet that could not be sealed sent as nothing, and the sequence number counted | the transport ends, `Failed`, and nothing is sent or counted |
| `Main.sshBackend` | no `HOME` nor `USERPROFILE`: `~/.ssh` read from `/` | the connection is refused and says why; an empty `HOME` counts as unset |
| `Main.sshBackend` | no `USER` nor `USERNAME`: `""` logged in as | refused when nothing (host, config, a `Match`) gives a user |
| `Session.remember` | a root path's own path made as a directory | not made; the append fails and says so, as before |

OpenSSH refuses the whole configuration for a bad line ("terminating, 1
bad configuration options"); puritty leaves the line out and shows the
problem in yellow before the session's output, as it does for a line
that does not read. A tab opened later to a host dropped those problems
(`Starter.ssh` kept only the backend); it shows them too now. A service name as a port (`Port ssh`, which OpenSSH
looks up in `/etc/services`) is not looked up, and the problem says so.
The `remember` one was not a bug in effect: a root path's `createAll`
does nothing, and the append failed and was said; it reads as meant now.

**Cases.** `make-config.py` gains three of time forms and twelve of lines
OpenSSH refuses: for each, `ssh -G` is checked to refuse that line, and
the case wants what `ssh -G` prints with the line (a bad `Match`'s whole
block) taken out; the runner holds the problems to naming just that line,
and every other case to none. `ssh-tests connection` feeds a confirmed
channel a message that does not read, of each kind, and wants `Refused`
and `Ended`. On the code before: 15 of the 45 config cases and 3 of the
5 connection cases fail. `harness/units.py`: ssh-config 45 (was 30), and
ssh-connection 5 on Linux and Windows. The sealing failure has no case:
its keys are the transport's own, and a test cannot hand it bad ones.

**Found, not fixed:** a new tab that does not start (an ssh tab refused
for want of `HOME`, say) is said only on standard error, which a window
started from a desktop does not show. How the window should show a tab
that could not start is Gilbert's to decide. (Decided and done in
`docs/tabs.md` TB16: a box in the window.)

`geng checks`: 8 of the 11 left the baseline (125 entries); the other
three are `Session.resolveOne`'s `String.toInt` defaults for those three
numbers, which `Config.checked` now makes unreachable, though the checker
cannot see it, so they join the provable ones.


## SC28 · A changed host key asked about (2026-11-15)

Gilbert asked for the changed-key dialog of SC10 and SC18, which had been
left as a refusal. A key that is not the one `known_hosts` holds for the
host, of the same type, is now a question, `Ask.HostKeyChanged`, with
three answers:

- **Cancel**, the default and the one called safe: refused, as before.
- **Trust once** (`Trust { remember = False }`): the connection goes on,
  `known_hosts` as it was.
- **Trust, in place of the old key** (`Trust { remember = True }`): in each
  `known_hosts` file the host's own lines with another key of that type are
  taken out (`KnownHosts.replaced`; the file written whole and moved into
  place), and the new key written as a first contact's is. A line that
  names other hosts too, or the host by a pattern, is left, and said:
  taking it out would change what those hosts are trusted by.

Under `StrictHostKeyChecking yes` it is refused with no question, as
OpenSSH refuses it. A revoked key is still refused outright.

**Where it is asked.** On Windows by the platform's own message box over
the window (`Window.warning`: Yes, No, Cancel, Cancel the default,
`MB_ICONWARNING`), which nothing a server prints can pass for, as SC10
asks; the same words are in puritty's box behind it. On Linux, where X11
has no such dialog, in puritty's box over the screen (SC23): "THE KEY OF
host HAS CHANGED", the line of `known_hosts`, the new key's fingerprint,
and Esc (don't connect, safe), O (trust once) and A (trust, in place of
the old key); Enter does nothing, so that no habit trusts it.

**Checked:** `ssh-tests known-hosts` 40 (six new `replace` cases: the
host's own line and a hashed one taken out, a shared and a pattern line
kept, the known key changing nothing, a `[host]:port` line), each with the
whole text after; the ssh gate's sshd cases (`driver-changed`, refused
with no answer; `-once`, `-replace`, `-strict`, `-shared`), the file's old
and new keys checked after each; `harness/sshwindow.py` 13 of 13
(`changed`: Enter does nothing, Esc refuses; `changed-once`;
`changed-replace`), and the box seen in its picture.

**Seen on Windows** (beelink1, a probe with its own home and state folders
and a made-up key for `localhost`, `puritty ssh yosup@localhost`): Windows'
warning box over puritty's window, titled "puritty: localhost's key has
changed", the warning icon, the key's type, the line of `known_hosts`, the
new key's fingerprint and what Yes, No and Cancel do, Cancel focused. Esc
answered Cancel, and the probe's `known_hosts` was as it was. The probe and
its files were removed after; Gilbert's own `~/.ssh` was not touched.

## SC29 · A session whose program fails keeps its window (2026-11-18)

Gilbert, puritty 0.1.1 on Windows: the built-in client to a host with
the command `tmux -CC attach -t main` logged in, and the window closed.
The log said only `outside control mode 21 bytes`, `the program exited,
status 1`. The cause was the host's: its zsh puts `tmux` on `PATH` in a
file a command's shell does not read (a command runs in a shell that is
neither interactive nor a login one, as OpenSSH and PuTTY run it), so the
shell said it could not find `tmux`. The full path worked.

puritty's part: the one line that said why was thrown away with the
window. Measured here, the same command against a server without a
`main` session: tmux says `can't find session: main` inside control mode
(2.7 to 3.8 alike), puritty logs it and the window closes too.

**Decided** (Gilbert, 2026-11-18): when a session's program ends with a
status other than 0, or tmux's control mode ends with an error, the
window stays open. It shows what the program wrote, tmux's error lines
among them, then a line of puritty's own, `the command "tmux -CC attach
-t main" ended with status 1` (or the error tmux gave), and closes on the
next key. A program that ends with 0 closes the window as now.

**Built.** It holds for a host whose entry gives a command: a login
shell's exit status is its last command's, so a shell left with `exit`
after a failed `grep` would otherwise keep its window. `Main.commandFailed`
says why, and a session that ends with that keeps its screen, as a dropped
one does (TB8): the box "The session could not go on" with the last four
lines the program left on its terminal (`lastWritten`, read from the
screen and the rows just above it, so tmux's error from inside control
mode is among them, TM70), then `the command "…"` and `ended with status
N` on their own lines, so a long command is not cut. Enter closes it, the
window's exit status the command's; R connects again. tmux's control mode
ending with an error needs nothing of its own: tmux then exits with 1.

**Measured** in `harness/sshwindow.py`, three cases, the window's picture
read: `echo it went wrong; exit 7` shows `it went wrong` and status 7;
`no-such-tmux -CC attach -t main` shows the shell's `command not found:
no-such-tmux` and status 127, the case reported; `tmux -CC attach -t main`
with no server shows tmux's `no sessions` and status 1. Each stays until
Enter and exits with the status. The other cases' commands now end with
`exit 0`, closing as before (`exit 7` would now wait for a key); two
resizes' pins moved from 29×100 to 28×97, R20's gap (0fb39e4), not pinned
again then. 17 of 17 pass.


## SC30 · accept-new takes new hosts, not new keys for known ones (2026-11-22)

The code review's SC6: under `accept-new` (and `no`), a key of a type the
host is not known by was written and trusted with no question even when
`known_hosts` holds a key of another type for it. The client knows
better: SC15 put the known type first in its KEXINIT, so an honest server
that still has that key would have used it, and a man in the middle that
offers only another type is the case `accept-new` should not take.
OpenSSH does the same, so this was Gilbert's to decide (2026-11-22):
under `accept-new` it is asked about with `ask`'s question, which names
the types the host is known by; under `no`, where checking was turned off
on purpose, it is taken as before.

Checked (`packages/ssh/tests/sshd.py`, two cases, the host known by its
ECDSA key and the server offering only Ed25519): before, under
`accept-new` the Ed25519 key was written and the session logged in; now
the driver is asked, declines, and nothing is written. Under `no` it is
written as before. The saved password a host asks for under such a key is
PW11's (`saved-secrets.md`).


## SC31 · What ssh_config says that the client does not do (2026-11-22)

The code review's SC7: `Config.apply` stored every keyword and
`resolveOne` read the dozen it knows; nothing compared the rest, so SC7's
"reported once, by name" was not so. Some of them restrict the client:
with `ProxyCommand` it connected straight to the name, with
`PasswordAuthentication no` it still asked for and sent a password, and
`KexAlgorithms`, `HostKeyAlgorithms`, `Ciphers` and `RevokedHostKeys` were
passed over. The system file was not read either. Gilbert's decision
(2026-11-22): report, honour the cheap ones, refuse the rest.

`Config.client` makes of a host's settings, beside its options:

- **Named:** each keyword the host's lines set (`Settings.given`, before
  `ssh -G`'s defaults) that is not in `Config.actedOn`, in one line among
  the connection's problems: "for HOST, the built-in client does not act on
  … (OpenSSH's ssh does: client = "openssh")". As first built, Debian's
  and Ubuntu's system file had its `SendEnv`, `HashKnownHosts` and
  `GSSAPIAuthentication` named on every connection; Gilbert found that too
  noisy (2026-11-23), so the first two are now acted on (below) and
  `GSSAPIAuthentication` and `GSSAPIDelegateCredentials` are taken as
  moot: a method the client does not have is the same as one the server
  does not offer, and `ssh` falls back from it the same way. A connection
  under that system file names nothing.
- **Acted on (2026-11-23):** `SendEnv` sends each local variable one of
  its patterns matches (they add up over lines; a `-pattern` takes out the
  patterns before it that it matches, as OpenSSH does), then `SetEnv`'s,
  a `SendEnv` variable of the same name giving way to it; `SetEnv`'s
  value is now everything after its first `=` (`A=b=c` was dropped
  before). `HashKnownHosts yes` writes a newly trusted key under a hashed
  name, `|1|salt|HMAC-SHA1(salt, name)` with 20 random bytes of salt, the
  form `KnownHosts` already read.
- **Honoured:** `PubkeyAuthentication`, `KbdInteractiveAuthentication` (and
  `ChallengeResponseAuthentication`, its old name) and
  `PasswordAuthentication` `no` take their method out, and
  `PreferredAuthentications` keeps the methods it lists, in its order.
  `KexAlgorithms`, `HostKeyAlgorithms` and `Ciphers` are read in OpenSSH's
  forms (a list, `+`, `-`, `^`, patterns) over what the client has; the
  host key order of SC15 then applies within what is left. `MACs` is moot:
  every cipher the client has is AEAD.
- **Refused:** `ProxyCommand` (not `none`), `RevokedHostKeys` and
  `CertificateFile`, and a restriction that leaves no method, key
  exchange, host key algorithm or cipher. `Session.run` does not connect,
  to the host or through a jump host so set, and fails saying why and that
  `client = "openssh"` uses OpenSSH's ssh, which acts on them.
- **The system file**, `/etc/ssh/ssh_config` or
  `C:/ProgramData/ssh/ssh_config`, is read after the user's, as OpenSSH
  reads it. An `Include` in it with a relative path is looked for under
  `~/.ssh`, where OpenSSH looks under `/etc/ssh`; Debian's is absolute.

Tested: `ssh-tests client-config client-config.txt`, 21 hand-written
cases (the `ssh-client-config` suite in `harness/units.py`, on Linux and
Windows); the sshd cases, 78 of 78, unchanged.

The 2026-11-23 change: `client-config.txt` has 27 cases, the six new
ones (the Debian system file naming nothing, `SendEnv` adding up, `-` by
name and by pattern, a pattern nothing matches, `SetEnv` over `SendEnv`)
failing on the old build ("no such field") and passing now; `sshd.py`
has `driver-accept-new-hashed`, where under `accept-new` with
`HashKnownHosts` the key is written as a `|1|` line not naming
`[127.0.0.1]:PORT`, and a second connection under
`StrictHostKeyChecking yes` finds it ("the host's ssh-ed25519 key is the
one known"). 79 of 79 sshd cases pass; no other pin moved.


## SC32 · `HostKeyAlias` is looked up bare, whatever the port (2026-11-23)

The code review's SC5. `KnownHosts.lookupName` brackets a name with a
port other than 22 (`[name]:port`), and both places that name a host's
key in `known_hosts` passed it `HostKeyAlias` when one was set. OpenSSH
uses the alias as it is.

**Measured** (OpenSSH 9.6p1 against the test sshd on its own port, with
`HostKeyAlias=box` and `StrictHostKeyChecking=yes`): a `known_hosts` of
`box KEY` logs in; one of `[box]:PORT KEY` fails, "Host key verification
failed". So with an alias on a port not 22, puritty took a key OpenSSH
wrote as unknown: refused under `yes`, the first-contact question under
`ask` where a changed key's was due, and taken with no question under
`accept-new`.

Now `Session.knownName` is the alias as it is when one is set, and the
bracketed host otherwise, for the lookup and for the line written.
Tested: `sshd.py`'s `driver-alias-known` (the alias `box`, its key under
`box`, `StrictHostKeyChecking yes`): before, "not known, and
StrictHostKeyChecking is yes"; now "the one known" and logged in. 80 of
80 sshd cases pass, no other pin moved.


## SC33 · A connection open to Terrapin says so (2026-11-23)

The code review's SC3. The client prefers `chacha20-poly1305@openssh.com`,
and with a server that offers no strict key exchange
(`kex-strict-s-v00@openssh.com`, OpenSSH 9.6 and later) it goes on
without it: the combination CVE-2023-48795 (Terrapin) needs, a man in
the middle dropping the first encrypted messages after the keys. This
document promised that such a negotiation "says so in the strip once,
with what would avoid it"; nothing did, and `KeysChanged` did not carry
whether strict KEX was on.

Now `Transport.Algorithms` has `strict`, and `Session.terrapin` makes the
notice at the first exchange when the server is not strict and
ChaCha20-Poly1305 is in use either way: what was found, and that a newer
server, or `Ciphers aes256-gcm@openssh.com` for the host in
`~/.ssh/config` (honoured since SC31), avoids it. With GCM the nonce
does not come from the sequence number.

Not done, for Gilbert to decide: choosing GCM by itself for such a
server. Our KEXINIT goes before the server's is read, and the cipher is
the first of ours the server has, so the client would have to wait for
the server's KEXINIT on every connection (RFC 4253 §7.1 allows it), half
a round trip more each time.

Tested: the transport driver's `keys:` line says `strict` or `not
strict`; `scripted.py`'s `ignore-first-not-strict` says `not strict`, the
other 24 scripted and sshd cases with keys `strict` (re-recorded, only
that word added). The notice itself is read, not run: the test sshd is
strict, and the scripted server ends before a session.


## SC34 · AES-GCM, by itself, for a server with no strict key exchange (2026-11-23)

The rest of the code review's SC3, which SC33 left for Gilbert; he chose
it. For a server with no strict key exchange, the first exchange now
offers the ciphers with ChaCha20-Poly1305 last, so a server that also
has AES-GCM gets GCM. GCM's nonce does not come from the sequence number
that Terrapin shifts. The order is kept for the connection's later
exchanges. A user's own `Ciphers` list is reordered the same way. With
no GCM in common (a server, or a `Ciphers` line, with only ChaCha20), the
connection goes on with ChaCha20 and SC33's notice says so.

To know whether the server is strict before naming our order,
`Transport.start` no longer sends our KEXINIT with the version line. It
goes when the server's KEXINIT is read (`theirKexinit`, which already
sent ours for an exchange the server began), together with our
`ECDH_INIT`. SC33 guessed this would cost half a round trip on every
connection. It does not: our `ECDH_INIT` already waited for the server's
KEXINIT, since the key exchange is chosen from it, and the server can
answer nothing before it has both. Only the bytes of our KEXINIT move
later, into the write that already carried `ECDH_INIT`. Strict KEX's
rule, that our KEXINIT is our first packet, still holds.

RFC 4253 §7.1 has each side send its KEXINIT without waiting, and
OpenSSH's sshd, the scripted server and every server the tests meet do.
For a server that waits for ours instead, `Session.loop` races one
second's `Process.sleep` while `Transport.awaitingServer` holds, and then
`Transport.rekey` sends our KEXINIT unreordered; SC33's notice covers
that case if it ends on ChaCha20 without strict KEX. The test program's
`connect` command has no such timer; only `Session.run` does.

Tested, each through `scripted.py`:

| case | the server | before | now |
|---|---|---|---|
| `not-strict-gcm` | not strict, ChaCha20 and AES-256-GCM | `chacha20-poly1305@openssh.com` both ways | `aes256-gcm@openssh.com` both ways |
| `waits-for-ours` | sends its KEXINIT only after ours (through `ssh-tests session`) | connects | connects, in 1.03 s against 0.01 s for `ok` |
| `not-strict-chacha` | not strict, ChaCha20 only (through `ssh-tests session`) | not run | SC33's notice, run for the first time |

The other 25 scripted cases and the 80 sshd cases pass with no pin moved.


## SC35 · The session's window is given back only for output taken (2026-11-23)

The code review's SC2 and MA10. SC8 (above, "the session adjusts the
window only for data the core has taken, so a fast `cat` cannot fill
memory") was not what was built: `Connection.consume` gave the window
back as soon as half of it had arrived, whatever became of the bytes, and
the session put each `Output` into a `Source`, which does not wait for its
reader. A server sending faster than the window drew was acknowledged at
network speed, and the queue between the session and the window grew by
the difference. Nor were our window or our 32 KiB largest packet held
against what came.

Now:

- `Connection.within` drops data past our window or larger than our
  largest packet, as OpenSSH's `ssh` does ("rcvd too much data", "rcvd
  big packet"). A server can make us hold at most the window.
- The session's own channel is given back only what the caller says it
  has taken, `Connection.taken n`, once half the window has been. Every
  other channel (side channels, and a jump hop's direct channel, whose
  bytes go straight to the inner session's transport) is given back as
  data comes, as before. A hop needs nothing more: the inner session's
  own window now holds its server back, so the hop carries no more than
  that window, encrypted.
- `Session.Input` has `Taken Int`. `Backend.ssh` sends it as its `read`
  hands an `Output` to the loop, which feeds it to the core in the same
  turn. What waits between the session and the window is at most the
  window, 2 MiB, and a fast `cat` runs at the speed the window takes it.
- A reader of `Session` notices that never says `Taken` gets 2 MiB and
  then nothing. The test program's `watch` and its `login` driver say it.

Not done: the other direction. `writeSome` still takes a whole paste into
the session's inputs at once, and the session's pending bytes wait for the
server's window there. That queue is the user's own paste, not something
a server can grow.

Tested:

| test | before | now |
|---|---|---|
| `sshd.py` `flow-held`: 8 MB of output to a reader that takes none (`--hold-output`, three quiet seconds) | the command ran to its end, all 8 MB taken in | `held: 2097152 bytes came` |
| `sshd.py` `flow-taken`: the same, taken as it comes | done | done |
| `ssh-tests connection`: 65 packets of 32 KiB on the session's channel | | 2,097,152 bytes out, the 65th dropped |
| the same: one packet of 32,769 bytes | | dropped |
| the same: 2 MiB in, then 1 MiB taken | | no adjustment before, one of 1,048,576 after, and room for 1 MiB more |
| the same: a direct channel, 2 MiB in | | two adjustments of 1 MiB as it comes |

The first three `connection` cases fail with the drop and `taken` turned
off (12 of 15 then). The `connection` suite was not in `gate.sh`; it is
now. 82 of 82 sshd cases pass twice; no other pin moved.


## SC36 · A key file is read again to sign, its text not kept (2026-11-24)

The code review's SC4. `identitiesOf` read every `IdentityFile` and kept
its whole text in `State.identities` for the session, to hand to
`loadKey` later. For a key with no passphrase that text is the private
key, held in the collector's heap for hours, where SC12 question 7
decided private keys must not be. `SshCrypto.Key`'s comment and SC16
said the key was read in C and never in Geng's memory; it was read in
Geng and C was handed a copy.

Now `Session.Identity`'s file is its path only. `keyFileAgain` reads the
file when the server asks for a signature, checks that it still holds
the public key it held when the session began, and gives the text to
`signWith`, so the text lives only while it signs. With a passphrase,
the question waits with the path and the key, not the text, and the
file is read again when the answer comes. A file that cannot be read,
is not a key file, or holds another key now is said once, and that key
is passed over. The two comments are corrected. Reading the file in C,
the review's other way, is not done: Geng still reads the text, for as
long as it signs.

Tested: `sshd.py`'s `driver-key-file-replaced`. The identity is a copy
of the authorized key. When the session asks to trust the host's key,
the test program writes another key over the file
(`--replace-before-trust`), after the session read it and before it
signs. Before: "logged in", signed with the text it had kept. Now: "the
key file WORK/userkeys/edcopy holds another key now", and the login
fails, as the file's key is not authorized. 83 of 83 sshd cases pass,
the passphrase cases among them.

## SC37 · Windows, packets, the agent, the clear and server-sig-algs held (2026-11-25)

The code review's SC9 to SC14.

**SC10.** `WINDOW_ADJUST` added the server's amount to the window and took
the least of the sum and 2^31 - 1; both can be near 2^31 (a server's
window of 2^32 - 1 is read as 2^31 - 1), so the sum wrapped negative and
the channel never sent again. Now the sum saturates before it is made.
`ssh-tests connection`: a direct channel opened with a window of 2^32 - 1
and adjusted by 2^32 - 1 still sends a write.

**SC11.** A server's largest packet was taken down to one byte, and
`flushUpTo` called itself for each packet, a call nested in the one
before. A channel whose largest packet is below 256 bytes is now refused
(`leastPacket`; OpenSSH names 32 KiB), and the flush is a loop carrying
what it has sent. `ssh-tests connection`: a confirmation naming 1 byte is
refused, the channel not started.

**SC12.** `Agent.unframe` took any failure to read a message as "not all
here yet", so a length of 2^31 or more was waited for until the agent
closed, and any smaller was believed, each read flattening everything
read before. It now answers `Ok Nothing` while a message is short, the
message when whole, and an error for a length past 256 KiB (OpenSSH's
`AGENT_MAX_LEN`); `Session.agentRead` keeps the pieces apart and flattens
them once, when the length the first four bytes name has come, and a
message past the most ends the read as the agent closing would. A timer
on the agent's answer is not made. `ssh-tests connection` holds the three
answers.

**SC13.** Outside strict KEX the transport handed any message outside the
exchange's to the layers above before the first exchange was done: in the
clear, its host key not yet checked. Now, strict or not, only the
transport's own messages and the exchange's are taken before then; any
other fails the connection. The scripted server's `early-not-strict`
sends `USERAUTH_SUCCESS` before its KEXINIT, not strict: the client said
"received message 52" and went on; it now says "message 52 before the
first exchange was done" and ends.

**SC14.** `EXT_INFO`'s `server-sig-algs` was applied to the authentication
under way, and dropped when there was none: at first contact the server
sends it right after `NEWKEYS`, while the user is asked about its host
key, and authentication begins after, with an empty list. An RSA key was
then signed `rsa-sha2-512`, which a server that takes `rsa-sha2-256` alone
refused, and the same login worked once the host was known. The list is
now kept in the session and given to authentication when it begins.
`sshd.py`'s `driver-trust-rsa-sha256-only` (an empty `known_hosts`, the
host trusted once, an RSA key, sshd's `PubkeyAcceptedAlgorithms
rsa-sha2-256`): "the server refused publickey" before, "logged in" now.

**SC9.** SC2 said a rekey comes after 1 GB or an hour, and SC8's table
gave the timer the rekey hour, but only the byte and packet counts begin
one. OpenSSH's client has no time limit by default (`RekeyLimit` is
"default none"), and the ciphers taken are AEAD, so the hour is struck
from SC2 and SC8 rather than built. `Session.keysAt`, the time a key was
last typed, is `typedAt`.

## SC38 · Numbers of 32 bits, a channel the server opens, keepalives, a key refused while signed, and known_hosts' lines (2026-11-25)

The code review's SC15 to SC19.

**SC15.** `Wire.uint32`, which is for lengths and refuses a value with its
top bit set, read the server's channel number in `OPEN_CONFIRMATION`, an
open failure's reason, the extended data's type and `exit-status`. Each is
a number of 32 bits and is now read by `uint32Bits`. Windows' sshd sends
NTSTATUS codes as exit statuses (0xC000013A, ended by Ctrl+C): the session
ended with none; it now has it, below 0 as an `Int`, and `Session.
statusText` says it in hex where the window and the log say a status.

**SC16, in part.** `CHANNEL_OPEN` from the server went down the path of a
message about one of ours, its type's name's length read as a channel
number, and nothing was answered. It is now refused, `OPEN_FAILURE` 1
("administratively prohibited") to the sender's channel, before any
channel is looked up. An unknown message number is still not answered
`UNIMPLEMENTED`, which needs the transport's sequence number carried
with each packet to the session; that is left.

**SC17.** A keepalive said the count of those unanswered before the one it
had just sent, so with a silent server and `ServerAliveCountMax` 3 the
session gave up at the fifth tick; OpenSSH gives up at the fourth. The
count now includes the one sent.

**SC18.** A `FAILURE` while a key was being signed (after `PK_OK`, the
passphrase perhaps being asked) sent authentication to the next try,
which found the same key untried and queried it again; a server
alternating `PK_OK` and `FAILURE` asked for its passphrase without end.
A key refused while signed is now tried, and a `FAILURE` when nothing of
ours is outstanding (before the service is accepted, while a password or
responses are asked of the user, after the end) moves nothing.

**SC19.** `KnownHosts.parse` numbered lines with `String.lines`, which
also breaks at a lone CR, and `replaced` removed the lines it named from
`String.split "\n"`: below a stray CR the two counted apart, and
accepting a changed key took out the line after the stale one, another
host's. `parse` now splits on LF as OpenSSH reads the file, the CR left
to the trim.

`ssh-tests connection` gains a test of each (23), and each fails on the
code before.

## SC39 · One glob, one token expander, one yes, a seed held, and known_hosts unreadable (2026-11-25)

The code review's SC20, SC21, SC25, SC26 and SC27.

**SC27.** `KnownHosts` and `Config` each had a `glob`, the same, trying
both ways at every `*` with no memo, exponential in the stars. Both now
use `Ssh.Glob.matches`, which walks the pattern and the name by index and
goes back only to the last `*` seen. `ssh-tests connection` holds eight
patterns, two of them ten stars against thirty `a`s, and the config cases
gain the latter as `ssh -G` resolves it (`pattern-many-stars`).

**SC21.** `HostName`'s `%h` and `%%` were expanded by two `String.replace`,
`%%` first, so `%%h` came out as the host. `expandHost` now uses
`tokensIn`, the one-pass expander `expandTokens` uses. The config case
`hostname-percent` (`HostName a%%h` for `box`, OpenSSH's `ssh -G` says
`hostname a%h`) failed with `abox` before.

**SC20.** A relative `Include` went under `~/.ssh` whatever file it was
in; in a file under `/etc/ssh/` it now goes under `/etc/ssh`, as
ssh_config(5) has it. The system's file is not read yet, so no case
reaches it.

**SC26.** `IdentitiesOnly` was taken only as `yes`; OpenSSH also takes
`true`. `Config.isYes` reads it, and the config cases gain
`identitiesonly-true`. A `known_hosts` that could not be read was taken as
empty: every host unknown, its `@revoked` lines lost, and under
`accept-new` a key appended to it. One not there still knows no host, as
OpenSSH takes it; one there that cannot be read now ends the session with
the error. `sshd.py`'s `driver-unreadable-known-hosts` (the host's key in
the file, the file's mode 0): the old code asked to trust the host's key;
now "failed: readFile KNOWN_HOSTS: Permission denied".

**SC25.** `Transport.start` took a seed of any length, an empty one
included, though the same seed makes the same key exchange secret. A seed
under 32 bytes now fails the transport at once, nothing sent, not even the
version line; `ssh-tests connection` holds it (25).

## SC40 · An agent's keys offered under names a server takes, and a key not kept past its signature (2026-11-25)

The code review's SC22 to SC24.

**SC22.** An agent's keys were offered with whatever type their blobs
named. An RSA certificate went as `ssh-rsa-cert-v01@openssh.com`, SHA-1,
which OpenSSH refuses since 8.8, signed with the agent's flags 0; and DSA
keys and types nothing signs for were offered too, each a query that
counts against the server's `MaxAuthTries`. An RSA certificate is now
offered under `rsa-sha2-512-cert-v01@openssh.com` (or `-256-`, as for a
plain RSA key by `server-sig-algs`) with the agent's SHA-2 flags, and
`Auth.offerable` leaves out of the agent's keys any type outside the
Ed25519, ECDSA, RSA and FIDO keys and their certificates. `ssh-tests
connection`: a certificate's query names the SHA-2 algorithm, its sign
request carries flag 4, DSA is not offerable and FIDO's Ed25519 is (26).

**SC23.** `signWith` loaded a key, signed and forgot it; a task canceled
during the signature (the window closing while RSA signs on its thread)
never forgot it, and the key, its private numbers among them, stayed
allocated and uncleared. `SshCrypto.signOnce` signs and frees the key's
numbers when the signature ends, taken or canceled; the box stays,
holding nothing, until `forget`. `signed_` now releases the box before it
hands the signature on, so what runs on from it sees the key as it is
after. The ssh-crypto suite signs each of its 14 key files once and holds
that a second signature, before `forget` and after, is refused.

**SC24.** `aesCtr` and `bcryptPbkdf`, the earlier way of decrypting a key
file into Geng's heap, were exported beside the API that keeps it out;
only the tests' vectors use them. They are now `SshCrypto.Testing`'s,
and the C `bcryptPbkdf` takes at most 64 rounds (a pure call holds the
loop about 6 ms a round; the vectors use 16 at most). The ssh-crypto
fuzz's answers are as before (checksum 658983976).

## SC41 · ConnectTimeout acted on, and the keepalive's interval from the server's last word (2026-11-25)

The code review's ST10 and ST13.

**ST10, in part.** SC7's list has `ConnectTimeout` among the keywords the
client acts on, but it was only read: the connection waited as long as
the system does, minutes for a host that drops what it is sent. `Config`
now reads it as a time, as OpenSSH's `convtime` does (`1m5` is 65; the
config case `connecttimeout`, from `ssh -G`, printed `1m5` before), and
the session races the connection against it (`connectWithin`), failing
`TimedOut`, "no answer in N s (ConnectTimeout)". A hang-up while
connecting is still seen only when the connection is made or fails: the
window's inputs are first read in the loop, and reading them in the race
would take a key typed meanwhile. No case makes a host that never answers
a connection, so the race itself is not driven by a test.

**ST13.** The keepalive's timer was a new `Process.sleep` in each turn's
race, so any turn (a key, a resize, a pump) put it off: with a dead link
and a user typing, the end came the interval times `CountMax + 1` after
the last key. OpenSSH counts from what the server last sent. The session
now keeps `heardAt`, the monotonic time the server was last heard from or
a keepalive last sent, set on data from the server and on a keepalive
alone, and each turn sleeps for what is left (`keepaliveLeft`, which also
holds the interval below 2,000,000 s so that its milliseconds cannot wrap
an `Int`). `ssh-tests connection` holds the arithmetic (27); no case
drives a silent server with keys typed into the loop.

## SC42 · No host read as an option, a bare IPv6 address, and known_hosts rewritten as it was (2026-11-25)

The code review's ST22, ST23 and ST25.

**ST23.** The command OpenSSH is run with was `ssh <options> [-t] HOST
[command]`, nothing ending the options before the host, so quick connect
given `-oProxyCommand=… x` ran `ssh -t -oProxyCommand=… x`: a command on
this computer. Harmless while only the user writes host names; the
classic `ssh://-oProxyCommand` hole once a name comes from a link, a file
someone else wrote, or an imported session list. `Hosts.sshCommand` and
the `ssh -G` that reads the user's settings now put `--` before the host,
and quick connect refuses a host or a user that starts with `-`. The app
suite's quick-connect cases gain both.

**ST22.** `SetEnv`'s first `=` was already its split, and `IdentitiesOnly
true` is SC39's. Left was a bare IPv6 address: `ProxyJump fe80::1` and
quick connect's `::1` were cut at their last colon into host and port. A
host of two or more colons and no brackets is now an address with no
port, in quick connect and in `jumpSpecs` (`[fe80::1]:22` as before for a
port). The app suite holds `::1` and `me@fe80::1`.

**ST25.** A changed key put in place rewrote each `known_hosts` through
`Bytes.toStringLossy` and wrote a new file: every byte that is not UTF-8
(a comment in EUC-KR) became U+FFFD, and the file had the default mode,
not the old one's (0600 became 0664). The lines are now found in the text
as before and taken out of the file's bytes (`KnownHosts.withoutLines`),
and the new file is a copy of the old one first, which keeps its mode,
then written and moved into place. `sshd.py`'s changed-key cases start
the file with an EUC-KR comment at mode 600: `driver-changed-replace`
gave mode 0o664 before, and keeps both now.

## SC43 · The link closed when a session fails, and the agent asked a connection at a time (2026-11-26)

The code review's ST12. A session that ended by an error (a reset, a
broken pipe, a timeout on the link) told `Failed` and `Ended`, and
nothing closed its socket: only the session that ended well did. Now
`through` closes a host's or a jump host's link when its session fails
(`closedOnError`), then fails as before. `carry`, the jump host's side
of a forwarded connection, passed over its link's error, and the inner
session said only that the server closed the connection; it now tells
the error with the jump host's name first, then closes as before.

The agent's connection was opened for the session and never closed, nor
when `agentOf` moved past an agent that answered badly. An `AgentLink`'s
`call` now connects, asks, reads the answer and closes, the socket closed
whether the request fails or not (`File.withHandle` for a Windows pipe):
a session's requests are a few, a list and a signature. OpenSSH's `ssh`
holds one connection; nothing in the protocol asks for it.

**Tested.** `sshd.py`'s agent is reached through a proxy that counts
each connection's requests and sees it close; the new `driver-agent`
logs in with the agent's key through the session: two connections, one
request each, the first closed before the second opened. The client
before this change: one connection, both requests. Not tested: the link
closed after a failed read or write, and the jump host's error told;
the harness has no link that fails other than by closing.

## SC44 · A paste goes into the question's field (2026-11-26)

The code review's MB18. While puritty's own ssh screen asks a question
(a passphrase, a password, a host's key), keys go to its field (SC18)
and an input method's text too, but a paste went to `pasteIn`, which
hands it to the session, and the paste keys (Ctrl+Shift+V, Shift+Insert)
were swallowed by the screen. A password manager's middle click on
"password for gilbert@build:" put nothing in the field and gave the
password to the session, to be typed at the shell if anything there
took it. Now a paste key on the screen asks for a paste, and pasted text
goes into the question's field, its control characters dropped as typed
text's are.

**Tested**: sshwindow's `passphrase-pasted` puts the key's passphrase
on the clipboard, presses Ctrl+Shift+V at the question and then Enter:
the login goes on and the command ends with 0. Before, the field stayed
empty and the window was still asking when the case ended.

## SC45 · An OpenSSH tab's helpers closed and forgotten (2026-11-26)

The code review's MA22, in part. A tab of the OpenSSH client runs a
second `ssh` for each channel beside the session (the folder chooser's
SFTP, a picture's upload), kept by its reference in `Backend.helpers`.
`SideClose` killed the helper and forgot it but left its input pipe
open, which only `SideEof` closed, and the folder chooser ends with
`SideClose` alone: each chooser left a pipe. A helper that ended by
itself stayed in the dictionary for good. And its error output was read
only once its output had ended, so a helper that wrote more than a
pipe's buffer to its error output first stopped, and the read with it.
Now `SideClose` closes the input pipe too; a helper that ends sends
`SideClose` for itself, so that the loop drops it (`kill` does nothing to
a child known to have ended, and goes through a pidfd on Linux); and the
output and the error output are read side by side (`Task.concurrent`).

Left: `SideWrite` writes a piece whole inside the one loop that takes
every helper's inputs, so a slow `ssh` reading a large picture holds the
chooser's requests behind it.

**Tested**: nothing fails on the code before; the gates' OpenSSH cases
(sshwindow's `paste-picture-openssh`, the drop gate's) pass.

## SC46 · An agent's pipe cannot act as the user, and another account's is refused (2026-11-27)

The code review's W5. The client end of `\\.\pipe\openssh-ssh-agent` and
of Pageant's pipe was opened as an ordinary file: the pipe's server could
impersonate the user, and its owner was not checked. Because a pipe's name
is anyone's to take first, a service account could make the OpenSSH
agent's pipe while the service is off, its default, and take the user's
token at the next login (geng-lang `m3-os.md` §OS40).

- geng-lang's os package now opens every file on Windows with
  `SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION`. The server can tell
  who the client is and cannot act as them.
- `Session.linkTo` asks the open pipe's owner (`Os.File.owner`, Dnene75)
  and sends nothing to one that is `AnotherAccount`'s. It answers the call
  as `PermissionDenied` with why. This user, the system and the
  Administrators group are trusted, as PuTTY trusts the user and as
  OpenSSH's service makes its pipe as SYSTEM: an account that can make
  objects as either already owns the machine.

**Tested** on beelink1. OpenSSH's agent pipe is `NT AUTHORITY\SYSTEM`'s,
and `harness/windows/agents/openssh-agent.py` logs in through it
(`ssh-tests.exe`, exit status 7). The script leaves the service stopped
and disabled again. Pageant's pipe is the user's, and the same
`ssh-tests.exe` logs in through it with the latest signed
`pageant.exe` from PuTTY's site (exit status 7). The refusal was not made to happen, since
that needs a pipe made by another account there. `harness/windows/agents/pageant.py`'s
own check, puritty ending with the command's status, waits 40 s and says
"did not end" with this change and without it: since TB11 a tab whose
program ended keeps its window, so the script is older than that.

## SC47 · A login with no credential is said, the first KEXINIT on a timeout avoids ChaCha, and ~/.ssh is made private (2026-11-30)

A security review of the client (2026-11-30, after the code review of
SC33's day) found three things the earlier one had not:

- **F1, a login with no credential.** §"After authentication" above
  promised to refuse a server that lets the user in with nothing proved
  (PuTTY's `SshNoTrivialAuth`, CVE-2021-36367), and nothing did:
  `USERAUTH_SUCCESS` was taken in any state, and a keyboard-interactive
  request with no prompts was answered by itself. A hostile server could
  let the user in at once and draw a copy of puritty's passphrase screen
  in the terminal. `Auth` now keeps whether a signature, a password or an
  answer went out, and a success without one is the event `NoCredential`
  before `Authenticated`, which the session puts in the strip: "the
  server let you in without a key, a password or an answer: anything it
  now asks for in the terminal, a passphrase among it, is the server
  asking, not puritty". The strip is puritty's, which a server cannot
  draw. Refusing such a login outright, the per-host option, is not
  built: it is a setting, and Gilbert's to add. One test, failing with
  the old behavior.
- **F2, the first KEXINIT on a timeout.** SC34's client waits a second
  for the server's KEXINIT and then sends its own; that one went out
  with ChaCha20-Poly1305 first, since `againstTerrapin` ran only when the
  server's came. A man in the middle holding the server's back for a
  second got ChaCha with a server without strict KEX. `Transport.rekey`
  now takes a server not yet heard as not strict. One test, failing
  before (ChaCha listed at byte 177, AES-GCM at 207).
- **F3, `~/.ssh`.** A missing `~/.ssh` was made by `createAll`, 0755
  under the usual umask, so others could read `known_hosts`. It is now
  made with geng-lang's new `Os.Directory.createPrivate` (`m3-os.md`
  §OS55, Dnene81), 0700 whatever the umask; the directories above it as
  before. Checked by hand: under umask 002 the directory is 700.

`ssh-connection` is 32.


## SC48 · A login with nothing proved is refused unless the host allows it (2026-11-30)

Gilbert decided, on 2026-11-30, the setting SC47's F1 left to him: a
server that lets the user in with no signature, password or answer is
refused by default, as PuTTY's `SshNoTrivialAuth` refuses it, and a host
allows it with `trivial_login = "allow"`.

`Auth.Config` has `trivialAllowed`. A `USERAUTH_SUCCESS` with no credential
sent is, when it is set, `NoCredential` and `Authenticated` as in SC47; when
it is not, the new event `TrivialRefused` and nothing after it. The session
ends the connection on it (disconnect 11, "a login with nothing proved")
and puts in the strip what happened and the setting that allows it.
`Session.Options` has `trivialLogin`, from `optionsFor`'s given, which the
app sets from the host's `trivial_login`; a jump host, which comes from
`ssh_config` and not from puritty's hosts, always refuses. The settings
schema and the host reader take `trivial_login = "refuse" | "allow"`;
`docs/user/settings.md` says what it is for.

SC47's test is now both: with the host's allowance, a login at once and one
after a keyboard-interactive round with no prompts are `NoCredential` then
`Authenticated`; without it, each is `TrivialRefused` alone; a login by
password is `Authenticated` either way. The connection tests pass 32.

## SC49 · A read the loop's race drops gives nothing up (2026-12-06)

Gilbert, 2026-12-06, at work over VDI with puritty 0.4.0 on Windows and
`tmux -CC` to Linux: the window stopped changing, but tmux still took
his keys. Panes he opened while the window was frozen were there when
he attached again.

**What the log showed** (`diagnostics.md`, a 9 MB log of seven hours).
At 11:47:43.239 the last of tmux's lines was read. At 11:47:43.449 the
drift check (TM173) sent its nine `capture-pane`s, as it had every 5
seconds, each batch answered within 30 ms. These were never answered,
and nothing more came from tmux: no `%output`, and none of the
subscriptions it had sent every second. puritty went on writing: a
`refresh-client -C` for each size, and the keys at 12:01. The monitor
change Gilbert remembered, at 11:54, came seven minutes after the
freeze, and only its first change was seen.

**Why.** SC35 made `Backend.ssh`'s read say `Taken` itself: it was
`Source.next` on the session's notices, and for an `Output` a
`Source.emit … Taken` before it answered `Data`. `Main.race` races that
read against the window's events, the timer and the rest, every turn.
geng-lang gives a reader's answer back when its process is killed before
it steps it (D377, D1045). But once it has stepped the answer, the item
is read. Here the step ran the emit, a second task, and the process
waited a round for it. A sibling that settled in that round, a timer or
an event, killed it with the output in it. `Taken` had gone, so the
server's window was not lost, but the bytes were. Most such losses
garble a pane for a moment, which the drift check shows. One that holds
a reply's `%end` leaves the reply open, and every later line goes into
it (TM175's before). That is the freeze.

A nested race loses in the same way. `withSshHelpers` (FT31) raced the
tab's read against the helpers' events inside its read. The inner race
answers the outer read with a plain value, with no give-back, so OpenSSH
`ssh` tabs could lose output too.

**What changed.**

- `Backend` has `reads`, a list, in place of `read`, and `taken`. Each
  read is a reader's answer and pure work after it (`Task.map`), never a
  second task nor a race of its own. `Main.race` puts every read of the
  shown tab and of the tabs behind it in its own race. `withSshHelpers`
  adds its events' read to the list.
- `Main.feed` says `taken` for the bytes once the loop has them, before
  `TmuxMode` or the core sees them. A pseudo terminal's `taken` does
  nothing.
- TM175: a reply whose `%end` is lost is cut at the next reply's guard,
  so a loss can no longer freeze the window.

What geng-lang could do so that this cannot be written again is in
`upstream/geng-lang-race-drops-a-reader-at-work.md`.

**Tested.**

- `sshd.py` has `flow-raced`, which reads the session's 8 MB as the
  window does. Every other turn the read races a sibling that settles one
  round after it, the round in which the old read was still at work. The
  turns between race a 1 ms sleep. The window's `Taken` is said once the
  read has won. Every byte came, 8,000,005, in each run. The old read
  (`--raced-old`, not pinned) got 4,133,376, 4,112,389 and 4,100,101 in
  three runs: each quick turn lost the notice it found waiting. 87 cases
  pass.
- The app suite passes 946 tests. puritty builds for Linux.

## SC50 · P-384 host keys (2026-12-09)

Gilbert, 2026-12-09: puritty must take a server whose host key is
ECDSA P-384. Its host keys were SC2.1's v1 set, `ssh-ed25519`,
`ecdsa-sha2-nistp256`, `rsa-sha2-512` and `rsa-sha2-256`: a server
with only a P-384 key failed with "no host key algorithm both sides
have". P-384 was already a user key (SC16), signed by PuTTY's
`ssh_ecdsa_nistp384`; only verifying was missing.

**What changed.**

- `SshCrypto.signatureAlgorithms` has `ecdsa-sha2-nistp384`, after
  `ecdsa-sha2-nistp256`, as OpenSSH orders them (SC2.1). The transport
  offers that list, and `HostKeyAlgorithms` in `~/.ssh/config` is
  matched against it, so both take P-384 with no change of their own.
- `ssh_crypto.c`'s `keyalg_of` maps the name to PuTTY's
  `ssh_ecdsa_nistp384`. `well_formed`, which every blob passes before
  PuTTY's decoding sees it, checks a P-384 key and signature as it
  checks P-256's, with the curve's lengths: `nistp384`, a 97-byte
  uncompressed point, and r and s of at most 49 bytes.
- `known_hosts` needed nothing: it takes a key's type from the key. Its
  three `order` cases (`packages/ssh/tests/known-hosts.txt`), the default
  offer with a host's known types first, have P-384 in it now, among the
  types none of their hosts has.

**Tested.**

- `make-vectors.py` writes Wycheproof's
  `ecdsa_secp384r1_sha384_test.json` as SSH blobs, as it does P-256's
  (283 cases; 221 more that are not DER are left out, as for P-256),
  and an OpenSSH `ssh-keygen -Y sign` signature by a P-384 key, good
  and changed. The verify vectors went from 2,000 to 2,285. With the
  name taken out of `keyalg_of`, 195 of them fail; with it, all pass,
  on Linux and on Windows.
- The robustness cases in `ssh-crypto-tests` pick from the whole list,
  and make P-384-shaped keys for P-384.
- Against OpenSSH's `sshd` on 127.0.0.1 with one host key, P-384:
  `ssh-tests connect` offering only `ecdsa-sha2-nistp384`, and with the
  default offer, both said "host key: ecdsa-sha2-nistp384, signature
  good" and went on to authentication.

`ecdsa-sha2-nistp521` is left as it was: PuTTY has it too, and it is
the same change with 66-byte fields, if a server needs it.

## SC51 · The session's output goes to the window in chunks it can take (2026-12-12)

Gilbert, 2026-12-12, at work over VDI with puritty 0.5.0 on Windows,
the built-in client and `tmux -CC`: while a `tar zxvf` printed in one
pane, a click on another tmux window's tab did nothing for many seconds.
The file names scrolled past steadily the whole time.

**What the log showed.** Clicks on @0's tab at 16:35:52.418, :57.806,
16:36:01.960 and :10.483 each sent `select-window`. tmux's
`session-window-changed` was read at 16:36:17.614, 25 s after the
first. Every other switch that day was answered within 6 ms. During those
25 s the pane's output was read at only 4 to 40 KB/s, one ~140-byte
`%output` every 23 to 25 ms. Right after the click, 40 of them were
read within 5 ms, then it was back to one every ~24 ms. So the bytes
were already inside puritty, waiting for the window's loop, and the
loop was taking one at a time.

**Why.** The session tells the window each channel-data packet as an
`Output` of its own, and sshd sends about a packet per line tmux writes.
The window's loop takes one notice a turn (`Backend.ssh`'s read, SC49),
and after the turn draws a frame once `frameMs` has passed (TM90). On a
display where a frame takes about 16 ms or more, as on a VDI desktop
with no GPU, every packet had a frame of its own. The pane drained at
about one line a frame, and the 2 MiB window (SC35) let minutes of
output wait ahead of tmux's answer to the click. A pseudo terminal never
did this: its read returns everything waiting at once.

**What changed.** `Session.tell` gives the window the program's output
at once only when the window has taken all it was told before
(`outstanding`, counted down by `Taken`). Until then the output is held,
and when `Taken` comes, everything held goes as one `Output`, whole
packets up to `outputChunk` (64 KiB). So the window takes everything
that came while it drew. A turn holds at most about 96 KiB, and a click
waits about a frame. A notice other than output (an exit, a failure,
the end) takes the held output before it, so the order holds. A side
channel's doesn't, as its order against the session's output never
mattered. When the session ends, what is held goes before `Ended`. The
window says `Taken` for every `Output` it reads, shown tab or not
(`Main.feed`), so nothing is held for want of it. The server's window
is still given back only for what is taken (SC35), so the session holds
at most 2 MiB.

**Not covered** then, and done in SC52: a session that fails with an
error (a reset link, say) ended without its state, so output still held
then was lost, where before it was waiting in the window's queue.

**Tested.**

- `sshd.py` has `flow-grouped`: 8 MB read by a window that sleeps 10 ms
  after each notice, as if it drew a frame a read. It got the 8,000,005
  bytes in notices of more than 32 KiB on average, which one notice a
  packet cannot give. With the old `Session.geng` it got 272 notices,
  at most 32 KiB each, and fails.
- `flow-held` (no `Taken` at all) now gets one notice of output, and the
  rest, 2,097,152 bytes in all as before, when the session ends. 89
  cases pass.

## SC52 · Output held when the link fails is told before the failure (2026-12-12)

SC51 left a gap. The output the session holds lives only in its loop's
state (`held`). A turn that fails with an OS error ended the loop and
lost the state. `closedOnError` passes the error on, `through`'s
`flushHeld` runs only on success, and `run`'s `Task.onError` says
`Failed` with no state to flush from. A clean close, a keepalive timeout
and an exit all go through `ending` or `tell`, which flush. Only an error
lost the output.

**What changed.** A link that dies nearly always shows it as a failed
read at the top of a turn, before the turn has done anything. The read in
`loopAt`'s race now turns its failure into a turn of its own,
`LinkFailed`, which flushes `held` with the state as it is, then fails as
before. The read's answer still comes straight from the reader, and a
failed read has taken nothing, so a race that drops it loses nothing
(SC49). A write that fails partway through a turn still loses what is
held. Flushing there from the turn's first state could tell the window
bytes the turn had already told it, and a repeat is worse than a gap.

**Tested.** `sshd.py` has `flow-reset`: a proxy between the client and
sshd passes 1,000,000 of the server's bytes, then resets the connection
(`SO_LINGER` 0, after waking its own reader, as a socket still in a
`recv` is not released by `close`). The window takes nothing
(`--hold-output`), so everything after the first notice is held. It got
2 notices of output before `Failed: read …: Connection reset by peer`.
With SC51's session it got 1, and only 24,576 of the ~980,000 bytes
ever came. 90 cases pass, three runs in a row.

**Found on the way:** `side-two`, two exec channels beside the session,
now and then loses a side channel's output. It says
`side 2: output: ; exit status 1` for `echo b; exit 1`. It does so
before SC51 too: 1 of 60 runs with 98a3f9b's session, 2 of 60 with this
one. SC54 found why, and fixed it.

## SC53 · The session's output explored in every order (2026-12-12)

SC49, SC51 and SC52 were three bugs in one short path: the server's
window, the session, the notices, the window's race and its `Taken`.
Gilbert asked for that path to be model-checked in TLA+ (`docs/tla.md`
TL17) and explored, as `Ssh.Transfer` is (`docs/sftp.md` FT66).

**What changed.** The hold-and-release of SC51 moved out of
`Ssh.Session` into `Ssh.Outflow`, a step machine with no effects: `new`
(the piece size), `came` (output came), `taken` (the window took `n`),
`flush` (before another notice, at the end, when the link fails), each
answering the outflow after it and a piece to tell the window, if one goes
now. The session keeps one (`outflow`, pieces of `outputChunk`) and tells
what it answers. It does what it did before: 90 of 90 `sshd.py` cases.

**The explorer.** `packages/ssh/tests/src/OutflowExplorer.geng` runs
`Ssh.Outflow` between a server, its link and a window made in the test.
The server sends packets 1..N, a byte each, while it has window, and gets
it back as `Connection.consume` gives it, once what was taken reaches
half the window. The link may be reset once, dropping what is on it. The
session reads, hears `Taken`, ends or fails as the session does. The
window takes a notice a turn and says `Taken`. The rules are TL17's:
what is shown is 1, 2, 3 … in order; once the end is read, every packet
read is shown; no more is inside puritty than the window lets the server
send; the reply is shown within 1 + ⌈(Reply − 1) / Chunk⌉ of the window's
turns of its being read. And with `Explore.eventually`, every actor fair
but the reset, the window reads the end.

Three scenarios: a flood of three packets ahead of the reply in a window
of four, pieces of two (341 states); the same with the link reset at any
point (546); pieces that take the whole window, reset too (849). The
connection suite runs it in 13 ms.

**That the rules catch what they are for.** The same scenarios run as the
code was before. A notice a packet (0.5.0) breaks `ReplyPrompt` in all
three. SC51 alone breaks `NoLossOnEnd` in the two with a reset, and
nothing in the one without. With `Outflow.taken` changed so it never
lowers what is outstanding, the search reports "the window reads the end"
owed where the steps end, after the window's first `Taken`: the stall a
missed `Taken` would be.

**What it leaves out.** The window here is the `Connection` rule with
small numbers, not `Connection` itself, whose window is fixed at 2 MiB
and its packets at 32 KiB. The window's race is the one SC49 made safe,
with nothing lost. TL17's model has the old read too, and finds SC49's
loss.

## SC54 · A channel's output read at its end, not at its exit status (2026-12-13)

SC52 found `side-two` losing a side channel's output now and then:
`side 2: output: ; exit status 1` for `echo b; exit 1`. Gilbert asked for
it to be model-checked and explored as SC53 did the session's output.

**Why.** Nothing was lost. ssh-tests, with a line that says each event
after it came, showed the `b` arriving after the channel's
`exit-status`, in 1 run of 60. RFC 4254 §6.10 asks only that the
status come before the close. OpenSSH's sshd sends it when it reaps the
command, and the command's last output may still be in its pipe then.
`Ssh.Connection` and `Ssh.Session` tell the data that comes after the
status as they tell any. ssh-tests' driver said a channel's output at its
`Exited`, so what came after was never said. The session's own channel
had the same race in the driver, though it never showed.

puritty's own readers were right all along: `PicturePaste.told`,
`ShellTransfer.onEvent` and `SshScreen.noticed` each keep the status and
act at `Ended`.

**What changed.** Only the tests. `packages/ssh/tests/src/SideLines.geng`
is what ssh-tests says of a channel, as a pure function of its events.
It keeps the exit status and says the output with it at `Ended`.
The driver's side channels use it, and the session's output, its exit
status and `--raced` and `--frame-ms`'s counts are said at the session's
`Ended` too. No pin moved: 90 of 90 `sshd.py` cases, and `side-two` 100
of 100 runs on its own.

**The TLA+ model.** `harness/tla/SideOutput.tla` (`docs/tla.md` TL18):
the server sends each channel's start, data, EOF and close, its
`exit-status` at any point between, on one link. What reads a channel
says its output at the status (built) or at the end (fixed). `sidetwo`,
side-two's shape, breaks `AllSaid` as built, in three steps: the start,
the status, the data. `sidelate`, the status only after the EOF, holds
either way, which is what ssh-tests had taken for granted.

**The explorer.** `packages/ssh/tests/src/SideExplorer.geng` runs the
real `Connection.received` on the server's packets in every order, and
`SideLines` on what it tells. After every step, for each channel:
`Started` first, the data in order, nothing after `Ended`; once it has
ended, all the data the server sent told (`NoLoss`); once its output is
said, all the data the server sent in it (`AllSaid`). And with
`Explore.eventually`, every channel ends. Three scenarios: the session and
two side channels, a byte each (1,323 states); a side channel of two
packets (99); the same with the client closing it at any point, the
server sending until it hears that (50,559). As before SC54, the output
said at the status, all three break `AllSaid`. With `Connection` changed
to drop data that comes once the client has closed, the third breaks
`NoLoss`, after eight steps.

**What it leaves out.** `Session.onSideEvent`, which maps a channel's
number to its `ref`, is a task and is not explored. Its order is
`Connection`'s, event for event.

## SC55 · A session the network ended connected again by itself (2026-12-31)

A Chromebook sleeps and changes networks, and each time every session
waited for an R. `[connections] reconnect = "auto"` has puritty's own ssh
connect again itself; `"ask"` is as it was. Android's default is `auto`,
and Linux's and Windows' `ask`, which nobody has asked to change.

**What counts as the network's.** `Session` tells `Lost` where it told
`Failed` for a host that cannot be reached, a connection that broke or was
closed with no word, and keepalives unanswered. So is a
jump host that could not connect to the next (`Connection.unreached`). A refused login, a host's
key, a `known_hosts` that cannot be read, a server's own disconnect
message and a broken protocol are still
`Failed`, and end the tries. A first connection is never tried again by
itself: its name may be wrong.

**What is started again** is a login shell, or a command whose first word
is tmux. Any other command, the host's or `RemoteCommand`'s, may do its
work a second time (`SshScreen.rerunnable`), so it waits for R. It is a new
shell: what ran in the lost one is gone, and only tmux on the host keeps it.

**When.** After 1, 2, 4, 8 and 16 seconds, then every 30, 120 times: about
an hour. A session that lasted a minute starts the count over; a server
that lets one in and ends it at once does not, so it is not tried for ever.
A window that gets the focus tries at once. A question on the way (a
password not remembered, a host's key) waits as ever.

**The keys.** While it waits, Enter connects now: before, it closed the
tab, and an Enter meant for the shell that had just gone would do that.
Escape stops the tries, and the old box is back.

**A connection that has died in silence** has to be noticed. With `auto`
the server is asked every 30 seconds, and three unanswered end the
session, when `~/.ssh/config` says nothing of `ServerAliveInterval`; its 0
is kept. The price is that a gap of two minutes, which a quiet connection
might have outlived, ends it.

**Tested.** The planning and the keys in the app's suite; what is `Lost` and
what `Failed` in `sshd.py`'s 90 pins, of which two moved. In the emulators
(`harness/android/window.py --only drops`, Android 13 and 16), with a relay
before the sshd and nothing pressed: reset, logged in again after 1 s;
refused for 5 s, 1 s after it was let through; behind other apps, still
kept by Android, 8 s after; brought to the front, at once; Android's
network turned off and on, 22 s; gone silent, 121 s. The model of the
session (`docs/tla.md`) has no reconnecting in it. Not tried: a real sleep,
a real change of network, and `auto` in a window on Linux or Windows.


## SC56 · A session asked whether it is still there, and no network at all (2027-01-01)

On a Chromebook a session that had died in its sleep looked alive, for up to two minutes by SC55's keepalives; and when Android had no network the tries
went on with nothing said of why (`docs/android.md` AN29).

**Asked at once.** `Session.Probe` is a keepalive sent now, with a time to be answered in, past which the session is `Lost`. After a sleep it is 8
seconds. After the network came back it is 20, since what was sent without one is sent again at intervals that have grown by then. What comes in the
first second is no answer: it may have lain on this side since before the sleep. Only Android's window tells of either.

**While there is no network a session is not ended.** A short gap is one TCP lives through, and a shell without tmux would be lost for it. A note says that
Android has none. Keepalives still end it after some two minutes.

**A failure for want of a network** is told from others by what Android says, or by "Network is unreachable". Its box says that Android has none, on ChromeOS also that Chrome and
Terminal may still be connected and what may bring it back. It is tried again for as long as it lasts, uncounted, and at once when the network is back. So is a first connection, which SC55 never tried again:
nothing has been learned of its name. A command that has not run yet may be tried as well. With `reconnect = "ask"` nothing is tried by itself.

**A connection that never answers** is given up after 30 seconds with `reconnect = "auto"`, when `ConnectTimeout` is not set: one begun as the network changed waited for the system's two minutes.

**Found on the way: a server given up for dead that had answered.** The session kept the count of keepalives as it was when the last was sent. Three held up by a slow network
and then all answered still counted as three when the next was due, and it ended the session. It asks the connection now, which counts the answers.

**Tested.** `sshd.py`, four pins more (94): a probe answered, one not, one with only old output after it, and three keepalives answered late, which the count as it was fails. The app's suite: what is planned
with no network, and the box. `harness/android/window.py --only drops`. Not covered: a connection that dies while it logs in is not asked, as there is no keepalive before the login.
