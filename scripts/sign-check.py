#!/usr/bin/env python3
"""A signed exe or MSI checked against the unsigned one it was made from
(the code review's W17; docs/windows.md WS39 for the MSI): run by
scripts/sign-windows.sh on the build machine, after the signed file comes
back from the signing machine, before it replaces the unsigned one.

  scripts/sign-check.py UNSIGNED SIGNED THUMBPRINT [CAFILE]

Three checks, each saying why it failed:

1. The file is the one sent.
   An exe: Authenticode leaves a PE as it was but for the header's
   checksum and its certificate table entry, and appends the signature
   (after zeros to an 8-byte boundary): every other byte of the unsigned
   file must be in the signed one, unchanged, and the table must point
   past them.
   An MSI: a Compound File, which signing writes anew with the signature
   as streams of its own (\x05DigitalSignature, and
   \x05MsiDigitalSignatureEx when signtool adds it): every stream and
   storage of the unsigned file must be in the signed one with the same
   bytes, and nothing else may be there.
2. The signature is good and the file's digest is its own (`osslsigncode
   verify`, against CAFILE or the system's certificates).
3. Its signer is the certificate THUMBPRINT names (the SHA-1 of its DER,
   as Windows shows it): `-require-leaf-hash`.

The signing machine's `signtool verify` said only that what it holds is
signed; nothing here checked that what came back is that file, nor whose
signature it carries.
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pe_fields(data):
    """The offsets of the checksum and the certificate table entry."""
    if data[:2] != b"MZ":
        raise ValueError("not a PE file (no MZ)")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("not a PE file (no PE signature)")
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic == 0x20B:
        dirs = opt + 112
    elif magic == 0x10B:
        dirs = opt + 96
    else:
        raise ValueError(f"an optional header of magic {magic:#x}")
    return opt + 64, dirs + 4 * 8


def same_bytes(unsigned, signed):
    """Why the signed file is not the unsigned one with a signature, or None."""
    checksum, table = pe_fields(unsigned)
    if pe_fields(signed) != (checksum, table):
        return "the signed file's headers are not where the unsigned file's are"
    if len(signed) <= len(unsigned):
        return f"the signed file is {len(signed)} bytes, not longer than the {len(unsigned)} sent"
    skip = set(range(checksum, checksum + 4)) | set(range(table, table + 8))
    for i, (a, b) in enumerate(zip(unsigned, signed)):
        if a != b and i not in skip:
            return f"byte {i} of the file sent was changed ({a:#04x} to {b:#04x})"
    at, size = struct.unpack_from("<II", signed, table)
    if at < len(unsigned) or at + size > len(signed) or size == 0:
        return f"the certificate table ({at}, {size} bytes) is not after the file sent"
    if any(signed[len(unsigned):at]):
        return "something other than padding is between the file sent and its signature"
    return None


# a Compound File's sector numbers that end a chain or mark no sector
END_OF_CHAIN, FREE = 0xFFFFFFFE, 0xFFFFFFFF
# what signing adds to an MSI
MSI_SIGNATURE = {"\x05DigitalSignature", "\x05MsiDigitalSignatureEx"}


def cfb_entries(data):
    """A Compound File's streams and storages: {path: bytes, or None for a
    storage}, a path its names from the root joined by "/". [MS-CFB]."""
    if data[:8] != bytes.fromhex("D0CF11E0A1B11AE1"):
        raise ValueError("not a Compound File (no signature)")
    sector = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    mini = 1 << struct.unpack_from("<H", data, 0x20)[0]
    fat_count, first_dir = struct.unpack_from("<II", data, 0x2C)
    cutoff, first_minifat, _, first_difat, difat_count = struct.unpack_from("<IIIII", data, 0x38)

    def at(n):
        start = (n + 1) * sector
        if start >= len(data):
            raise ValueError(f"sector {n} is past the file's end")
        # the file's last sector may end where its bytes do, as WiX leaves it
        return data[start:start + sector].ljust(sector, b"\0")

    fat_sectors = [n for n in struct.unpack_from("<109I", data, 0x4C) if n not in (FREE, END_OF_CHAIN)]
    n, seen = first_difat, 0
    while n not in (FREE, END_OF_CHAIN) and seen < difat_count:
        words = struct.unpack(f"<{sector // 4}I", at(n))
        fat_sectors += [w for w in words[:-1] if w not in (FREE, END_OF_CHAIN)]
        n, seen = words[-1], seen + 1
    fat = []
    for f in fat_sectors[:fat_count]:
        fat += struct.unpack(f"<{sector // 4}I", at(f))

    def chain(first, table, limit):
        out, n = [], first
        while n != END_OF_CHAIN:
            if n >= len(table) or len(out) > limit:
                raise ValueError("a sector chain that is broken or loops")
            out.append(n)
            n = table[n]
        return out

    def read(first, size):
        b = b"".join(at(n) for n in chain(first, fat, len(fat)))
        return b[:size]

    dirs = read(first_dir, 1 << 30)
    entries = [dirs[i:i + 128] for i in range(0, len(dirs) - 127, 128)]

    def field(e):
        name_len = struct.unpack_from("<H", e, 0x40)[0]
        name = e[:max(0, name_len - 2)].decode("utf-16-le")
        kind = e[0x42]
        left, right, child = struct.unpack_from("<III", e, 0x44)
        start, size = struct.unpack_from("<IQ", e, 0x74)
        return name, kind, left, right, child, start, size

    root = field(entries[0])
    ministream = read(root[5], root[6]) if root[6] else b""
    minifat = []
    if first_minifat not in (FREE, END_OF_CHAIN):
        for n in chain(first_minifat, fat, len(fat)):
            minifat += struct.unpack(f"<{sector // 4}I", at(n))

    def stream(start, size):
        if size >= cutoff:
            return read(start, size)
        b = b"".join(ministream[n * mini:(n + 1) * mini] for n in chain(start, minifat, len(minifat)))
        return b[:size]

    out = {}

    def walk(i, prefix, depth):
        if i in (FREE, END_OF_CHAIN) or depth > len(entries):
            return
        if i >= len(entries):
            raise ValueError(f"directory entry {i} is past the directory's end")
        name, kind, left, right, child, start, size = field(entries[i])
        path = prefix + name
        if kind == 2:
            out[path] = stream(start, size)
        elif kind == 1:
            out[path] = None
            walk(child, path + "/", depth + 1)
        walk(left, prefix, depth + 1)
        walk(right, prefix, depth + 1)

    walk(root[4], "", 0)
    return out


def same_msi(unsigned, signed):
    """Why the signed MSI is not the unsigned one with a signature, or None."""
    a, b = cfb_entries(unsigned), cfb_entries(signed)
    if any(k in MSI_SIGNATURE for k in a):
        return "the file sent was signed already"
    for k, v in a.items():
        if k not in b:
            return f"the stream {k!r} of the file sent is not in the signed one"
        if b[k] != v:
            return f"the stream {k!r} was changed"
    extra = sorted(set(b) - set(a) - MSI_SIGNATURE)
    if extra:
        return f"the signed file has streams the file sent had not: {extra[:3]!r}"
    if "\x05DigitalSignature" not in b:
        return "the signed file has no signature stream"
    return None


def osslsigncode():
    sys.path.insert(0, str(ROOT / "harness"))
    import pixels  # the pinned nixpkgs
    out = subprocess.run(["nix", "build", "--no-link", "--print-out-paths", f"{pixels.NIXPKGS}#osslsigncode"],
                         capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    return f"{out}/bin/osslsigncode"


def main():
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__.split("\n\n")[1])
    unsigned, signed = Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes()
    thumb = sys.argv[3].replace(":", "").replace(" ", "").upper()
    cafile = sys.argv[4] if len(sys.argv) == 5 else "/etc/ssl/certs/ca-certificates.crt"
    try:
        why = same_msi(unsigned, signed) if sys.argv[1].lower().endswith(".msi") else same_bytes(unsigned, signed)
    except (ValueError, struct.error, UnicodeDecodeError) as e:
        why = str(e)
    if why:
        sys.exit(f"sign-check: {why}")
    r = subprocess.run([osslsigncode(), "verify", "-CAfile", cafile, "-require-leaf-hash", f"sha1:{thumb}",
                        "-in", sys.argv[2]], capture_output=True, text=True)
    if r.returncode != 0:
        said = [l.strip() for l in (r.stdout + r.stderr).splitlines()
                if "mismatch" in l or "failed" in l.lower() or "error" in l.lower()]
        sys.exit("sign-check: osslsigncode verify: " + ("; ".join(said[:3]) or f"exit {r.returncode}"))
    print(f"sign-check: {len(unsigned)} bytes sent, {len(signed)} signed: the same file, signed by {thumb}")


if __name__ == "__main__":
    main()
