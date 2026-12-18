# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FCBHIDDEN: do MSX-DOS's commands find hidden (02h) and system (04h) files? CF-3300 against ours.

The DOS console session (disk_probe_dosctl's harness: the reference DOS disk, keys typed at A>) gets five files of
our own, each holding its own name: PLAIN.TXT (attribute 20h), RO.TXT (01h, read-only), HID.TXT (02h, hidden),
SYS.TXT (04h, system) and HS.TXT (06h). COMMAND.COM then TYPEs, COPYs, RENames and DELetes them; a last
`DIR *.TXT` shows which are left. Every command reaches the files through the BDOS FCB functions (FOPEN, SFIRST /
SNEXT, FREN, FDEL), so each row shows whether those find the file. FCBHID.COM (evidence/fcbhid.asm) first calls
FOPEN, SFIRST / SNEXT, FDEL, FREN and FMAKE itself, with the FCB's drive byte 00h and 80h, and prints each result (FDEL on HS.TXT
only). Only our own files are listed (the disk's own entries are left out of the recorded output).

    python3 -u evidence/fcbhid_probe.py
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


def fcbhid_com():
    """FCBHID.COM, assembled from evidence/fcbhid.asm with pasmo."""
    out = probe_tmp.tmp("FCBHID.COM")
    subprocess.run(["pasmo", os.path.join(REPO, "evidence", "fcbhid.asm"), out], check=True, capture_output=True)
    return open(out, "rb").read()

FILES = (("PLAIN", 0x20), ("RO", 0x01), ("HID", 0x02), ("SYS", 0x04), ("HS", 0x06), ("DIRX", 0x10))

DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("dir0", "DIR *.TXT", 4),
    ("fcbhid", "FCBHID", 6),
]
for n, _ in FILES:
    DS.SESSION.append((f"type_{n}", f"TYPE {n}.TXT", 3))
DS.SESSION += [
    ("copy_hid", "COPY HID.TXT C1.TXT", 4),
    ("copy_sys", "COPY SYS.TXT C2.TXT", 4),
    ("copy_all", "COPY *.TXT *.CPY", 6),
    ("ren_hid", "REN HID.TXT H2.TXT", 3),
    ("del_hid", "DEL HID.TXT", 3),
    ("del_sys", "DEL SYS.TXT", 3),
    ("del_ro", "DEL RO.TXT", 3),
    ("dir1", "DIR *.TXT", 4),
    ("dir2", "DIR *.CPY", 4),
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
        _add(img, "FCBHID", "COM", fcbhid_com())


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
            for r in rows[k:k + (26 if tag == "fcbhid" else 9)]:
                print(f"   {side} |{r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
