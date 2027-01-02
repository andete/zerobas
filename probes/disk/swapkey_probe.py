#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a program of our own runs under MSX-DOS (probes/disk/swapkey.asm); the text screen, and when openMSX's script put in the other disk. No ROM is read.
"""One drive as A: and B:: which key does `Insert diskette for drive B:` take?

    python3 probes/disk/swapkey_probe.py --record                four originals, to evidence/swapkey_probe.out
    python3 probes/disk/swapkey_probe.py --check [MACHINE...]    ours against them

`pq` is typed ahead. Then nothing (A), or console calls that take or hold one of the two keys: CONOUT (B), CONST (C), CONIN (D), CONIN and CONOUT (E), DIRIO (F), INNOE and a new
line (G). Then a file on B: is opened. `waited`: the question stood until the disk was changed and a new key pressed. Behind KEYS: what was still there to be read."""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/programs", "probes/lib", "tools")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2P_JP_DISK"]
OUT = os.path.join(R, "evidence", "swapkey_probe.out")
TYPE = (r"!proc sk_l {} { set s [get_screen]; if {[regexp {WAITING[^!-~]*$} $s]} { if {!$::sk_d} { set ::sk_d 1; after time 0.5 { type_via_keybuf pq } } } else { set ::sk_d 0 };"
        " after time 0.1 sk_l }; set ::sk_d 0; sk_l")


def machine(name):
    a, b, com = (probe_tmp.tmp(f"swapkey-{x}{name.replace('+', '-')}") for x in ("a", "b", "com"))
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(R, "probes", "disk", "swapkey.asm"), com], check=True)
    first = msxrun.disk({"SK.COM": open(com, "rb").read(), "ONE.TXT": "1"}, base=os.path.join(R, "build", "zerobas-dos-720k.dsk"))
    for path, image in ((a + ".dsk", first), (b + ".dsk", msxrun.disk({"ONE.TXT": "1"}))):
        with open(path, "wb") as f:
            f.write(image)
    lines = ["", "MODE 37", "!set ::sw_a {diska {%s.dsk}}; set ::sw_b {diska {%s.dsk}}; diska {%s.dsk}" % (a, b, a), "!" + random_baddisk.SWAP, TYPE]
    for n, row in enumerate("ABCDEFG"):
        lines += [f"!mr_note {n}", f"SK {row}", "DIR A:ONE.TXT"]
    s = msxrun.session(name, lines, limit=400, silent=20, disks={"a": first})
    asked = re.split(r"\d", "".join(s.notes.split()))[1:]       # the disks asked for in each row
    out = []
    for row, disks in zip("ABCDEFG", asked):
        screen = next(([y.strip() for y in x] for x in s.screens if any(y.strip() == f"A>SK {row}" for y in x)), [])
        keys = [y for y in screen if y.startswith("KEYS")]
        out.append(f"{row}: {'waited' if 'B' in disks else 'did not wait'}, {keys[-1] if keys else 'no answer'}")
    return "; ".join(out)


def main(argv):
    record = argv[:1] == ["--record"]
    names = REFS if record else argv[1:] or OURS
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(names, pool.map(machine, names)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/swapkey_probe.py --record\n" + "".join(f"{m}: {a}\n" for m, a in got.items()))
    want = {line.split(": ", 1)[1].rstrip("\n") for line in open(OUT) if line[0] != "#"}
    bad = 0
    for m, a in got.items():
        right = a in want and "no answer" not in a and a.count("KEYS") == 7
        bad += not right
        print(f"{'ok   ' if right else 'WRONG'} {m}: {a}")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
