# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-ROWRITE: do MSX-DOS's write functions and commands honour the read-only attribute (01h)? CF-3300 against ours.

The DOS console session (disk_probe_dosctl's harness: the reference DOS disk, keys typed at A>) gets our own files,
each holding its own name: PLAIN.TXT (20h) and R1..R4.TXT, R6.TXT (01h, read-only). ROWR.COM (evidence/rowrite.asm)
writes to them through FOPEN / WRSEQ / WRRND / FMAKE / FREN / FCLOSE and lists each R?.TXT with its attribute; then
COMMAND.COM TYPEs them, COPYs PLAIN.TXT onto R6.TXT, and `ROWR L` lists the attributes again. Only our own files
are listed (the disk's own entries do not match R?.TXT).

    python3 -u evidence/rowrite_probe.py
"""
import os
import struct
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dosctl as CTL  # noqa: E402
import probe_tmp  # noqa: E402
DS = CTL.DS


def rowr_com():
    """ROWR.COM, assembled from evidence/rowrite.asm with pasmo."""
    out = probe_tmp.tmp("ROWR.COM")
    subprocess.run(["pasmo", os.path.join(REPO, "evidence", "rowrite.asm"), out], check=True, capture_output=True)
    return open(out, "rb").read()

FILES = (("PLAIN", 0x20), ("R1", 0x01), ("R2", 0x01), ("R3", 0x01), ("R4", 0x01), ("R6", 0x01))

DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("dir0", "DIR R?.TXT", 4),
    ("rowr", "ROWR", 6),
    ("type_R1", "TYPE R1.TXT", 3),
    ("type_R2", "TYPE R2.TXT", 3),
    ("type_R4", "TYPE R4.TXT", 3),
    ("copy_R6", "COPY PLAIN.TXT R6.TXT", 4),
    ("type_R6", "TYPE R6.TXT", 3),
    ("rowr_l", "ROWR L", 4),
    ("dir1", "DIR R?.TXT", 4),
]
CTL.NOPROMPT = set()

_add = DS.fat12_add


def _set_attr(img, name, attr):
    bps = struct.unpack_from("<H", img, 11)[0]
    resv = struct.unpack_from("<H", img, 14)[0]
    nfat = img[16]
    rootent = struct.unpack_from("<H", img, 17)[0]
    spf = struct.unpack_from("<H", img, 22)[0]
    root = (resv + nfat * spf) * bps
    want = name.encode().ljust(8) + b"TXT"
    for i in range(rootent):
        off = root + 32 * i
        if bytes(img[off:off + 11]) == want:
            img[off + 11] = attr
            return
    sys.exit(f"no entry for {name}.TXT")


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        for n, attr in FILES:
            _add(img, n, "TXT", f"THIS IS {n}.TXT\r\n".encode())
            _set_attr(img, n, attr)
        _add(img, "ROWR", "COM", rowr_com())


DS.fat12_add = fat12_add


def main():
    if not os.path.isfile(DS.DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DS.DOS}")
        return 2
    got = {side: CTL.run(m)[0] for side, m in CTL.MACHINES}
    for tag, typed, _ in DS.SESSION[3:]:
        cf, zb = got["CF"].get(tag), got["ZB"].get(tag)
        same = cf is not None and zb is not None and cf == zb
        print(f"ROW {tag:9s} {typed!r:24s} {'SAME' if same else 'DIVERGES' if cf and zb else 'NO-READING'}")
        for side, s in (("CF", cf), ("ZB", zb)):
            rows = [r for r in (s[1] if s else []) if r.strip()]
            k = max((i for i, r in enumerate(rows) if typed in r), default=len(rows) - 4)
            for r in rows[k:k + (12 if tag.startswith("rowr") else 9)]:
                print(f"   {side} |{r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
