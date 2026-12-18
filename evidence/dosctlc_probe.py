#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- our own three-instruction programs call the BDOS; typed keys in, the screen out. Microsoft's
# MSXDOS.SYS / COMMAND.COM run as they are; no ROM or RAM code read.
# command: python3 -u evidence/dosctlc_probe.py > evidence/AE_dosctlc_fns.out
"""D-CONINCTLC: Ctrl-C at BDOS 01h (CONIN), 07h (DIRIN) and 08h (INNOE) under MSX-DOS, CF-3300 against ours.

The DOS console session (disk_probe_dosctl's harness: the reference DOS disk, keys typed at A>) gets three programs
of our own, K1.COM, K7.COM and K8.COM. Each calls the BDOS once with C = 01h / 07h / 08h, then prints `GOT xx`, the
returned A in hex, and ends. Each runs twice: with `a` typed (the program works: GOT 61) and with Ctrl-C typed.
A break shows as no GOT line (and whatever the break prints); a key returned shows as GOT 03.

    python3 -u evidence/dosctlc_probe.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dosctl as CTL  # noqa: E402
DS = CTL.DS


def kprog(fn):
    """ld c,fn / call 5 / push af / ld de,msg / ld c,9 / call 5 / pop af / push af / rrca x4 / call hex / pop af /
    call hex / ret / hex: and 0Fh / add a,90h / daa / adc a,40h / daa / ld e,a / ld c,2 / jp 5 / msg: CR LF "GOT $"
    (org $0100; hex at $011C, msg at $012A)."""
    code = bytes([0x0E, fn, 0xCD, 0x05, 0x00, 0xF5, 0x11, 0x2A, 0x01, 0x0E, 0x09, 0xCD, 0x05, 0x00, 0xF1, 0xF5,
                  0x0F, 0x0F, 0x0F, 0x0F, 0xCD, 0x1C, 0x01, 0xF1, 0xCD, 0x1C, 0x01, 0xC9,
                  0xE6, 0x0F, 0xC6, 0x90, 0x27, 0xCE, 0x40, 0x27, 0x5F, 0x0E, 0x02, 0xC3, 0x05, 0x00])
    assert len(code) == 0x2A
    return code + b"\r\nGOT $"


DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
]
NOPROMPT = set()
for fn in (1, 7, 8):
    DS.SESSION += [(f"k{fn}a", f"K{fn}", 3), (f"k{fn}akey", "~a", 4), (f"k{fn}c", f"K{fn}", 3), (f"k{fn}ckey", "^C", 5)]
    NOPROMPT |= {f"k{fn}a", f"k{fn}c", f"k{fn}ckey"}
CTL.NOPROMPT = NOPROMPT

_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        for fn in (1, 7, 8):
            _add(img, f"K{fn}", "COM", kprog(fn))


DS.fat12_add = fat12_add


def main():
    if not os.path.isfile(DS.DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DS.DOS}")
        return 2
    got = {side: CTL.run(m)[0] for side, m in CTL.MACHINES}
    for tag, typed, _ in DS.SESSION[3:]:
        if not tag.endswith("key"):
            continue
        cf, zb = got["CF"].get(tag), got["ZB"].get(tag)
        same = cf is not None and zb is not None and cf == zb
        print(f"ROW {tag:9s} {typed!r:6s} {'SAME' if same else 'DIVERGES' if cf and zb else 'NO-READING'}")
        for side, s in (("CF", cf), ("ZB", zb)):
            rows = [r for r in (s[1] if s else []) if r.strip()][-4:]
            for r in rows:
                print(f"   {side} |{r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
