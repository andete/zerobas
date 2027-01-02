#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The player in docs/concepts/fm-bios.md: taken out of the page, assembled and run from BASIC.

    python3 probes/bios/fmexample_probe.py [MACHINE ...]       default: three machines of ours

It must write the page's notes to the FM chip twice, each at its time, leave the hook as it was after `stop`, and write nothing more.
CLEAN-ROOM: our own program. Of the chip writes only registers $0E and $20-$28 are kept, which our tune sets; no voice."""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + "/probes/lib"]
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402
import msxrun  # noqa: E402

OURS = ["zerobas_MSXTR_JP_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSX1_EU_DISK+zerobas-music"]
WATCH = """set ::fe_r 0; set ::fe_f 0
proc fe_d {} { set v $::wp_last_value; if {$::fe_r == 14 || ($::fe_r >= 32 && $::fe_r <= 40)} { mr_note "[format {%.3f %02X=%02X} [machine_info time] $::fe_r $v] " } }
debug set_watchpoint write_io 0x7C {} { set ::fe_r $::wp_last_value }
debug set_watchpoint write_io 0x7D {} fe_d
"""
LINES = ['CLEAR 200,&HBFFF:BLOAD"FM.BIN":H=PEEK(&HFD9F)', "DEF USR=&HC000:U=USR(0):PRINT PEEK(&HFD9F)=195",
         "FOR I=1 TO 300:T=TIME:FOR J=0 TO 1:J=-(T<>TIME):NEXT J,I", "DEF USR=&HC003:U=USR(0):PRINT PEEK(&HFD9F)=H", "PRINT 1"]
# the moments of the melody (channel 6), the bass (channel 5) and the drums, in frames: the tune is 60 long and plays twice
NOTES = {0x25: [0, 15, 30, 45], 0x24: [0, 30], 0x0E: [0, 15, 30, 45]}


def program():
    text = open(os.path.join(ROOT, "docs/concepts/fm-bios.md")).read()
    code = re.search(r"```asm\n(.*?)```", text, re.S)[1]
    with tempfile.TemporaryDirectory(prefix="fmex_") as d:
        open(d + "/p.asm", "w").write(code)
        subprocess.run([os.environ.get("PASMO", "pasmo"), d + "/p.asm", d + "/p.bin"], check=True)
        b = open(d + "/p.bin", "rb").read()
    return b"\xFE" + b"".join(x.to_bytes(2, "little") for x in (0xC000, 0xC000 + len(b) - 1, 0xC000)) + b


def run(machine, image):
    r = msxrun.session(machine, LINES, disks={"a": msxrun.disk({"FM.BIN": image})}, before=WATCH, silent=12, limit=120)
    return r.notes, [s if isinstance(s, str) else " ".join(s) for s in r.screens]


def main():
    image, bad = program(), 0
    machines = sys.argv[1:] or OURS
    with ThreadPoolExecutor(3) as ex:
        for m, (notes, screens) in zip(machines, ex.map(lambda x: run(x, image), machines)):
            w = [(float(t), int(r, 16), int(v, 16)) for t, r, v in re.findall(r"([\d.]+) (\w\w)=(\w\w)", notes)]
            down = {r: sorted({t for t, q, v in w if q == r and (v & 0x1F if r == 0x0E else v & 0x10)}) for r in NOTES}
            t0, hz = min(sum(down.values(), []) or [0]), 50 if "_EU" in m or "Philips" in m else 60
            got = {r: sorted({round((t - t0) * hz) for t in ts}) for r, ts in down.items()}
            shown = " ".join(" ".join(s.split()) for s in screens[-1:])
            ok = got == {r: n + [60 + x for x in n] for r, n in NOTES.items()} and shown.count(" -1 Ok") == 2
            print(("OK   " if ok else "FAIL ") + m, {f"{r:02X}": ts for r, ts in got.items()})
            if not ok:
                print(shown[-700:])
            bad |= not ok
    return bad


if __name__ == "__main__":
    sys.exit(main())
