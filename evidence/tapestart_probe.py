#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How a file from tape starts or ends, on tapes of our own:

    start    the registers a `BLOAD "CAS:",R` calls the loaded code with
    prompt   a program in SCREEN 2 does CLOAD: the screen mode (SCRMOD) when BASIC reads the next line
    files    a program with file 1 open does RUN "CAS:" of an ASCII program that opens file 1 again

    python3 evidence/tapestart_probe.py > evidence/tapestart_probe.out
    python3 evidence/tapestart_probe.py --check           ours against the recorded answers

IX and IY are not compared: they differ from one load to the next on the VG-8020 too.

CLEAN-ROOM: the registers at our own code, one published work-area cell at the hook H.PINL ($FDDB), and the text on the screen.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REFS, OURS = ("Philips_VG_8020", "Philips_NMS_8250"), ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
SYNC = bytes([0x1F, 0xA6, 0xDE, 0xBA, 0xCC, 0x13, 0x7D, 0x74])


def cas(kind, *blocks):
    """A .cas file: the header block with the name T, then the data blocks, each at a multiple of eight bytes."""
    out = b""
    for block in (bytes([kind]) * 10 + b"T     ",) + blocks:
        out += b"\0" * (-len(out) % 8) + SYNC + block
    return out


CODE = 0xD000
LINE = bytes([0x91, 0x20, 0x12])                     # PRINT 1
ASCII = b'10 OPEN"GRP:"AS#1:SCREEN 0:PRINT"second"\r\n'
CASES = {
    "start": (cas(0xD0, b"".join(w.to_bytes(2, "little") for w in (CODE, CODE + 1, CODE)) + b"\xc9\0"), ['BLOAD"CAS:",R'],
              f'debug set_bp {CODE} {{}} {{ say "AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] DE=[format %04X [reg DE]] '
              'HL=[format %04X [reg HL]]" }'),
    "prompt": (cas(0xD3, (0x8001 + 4 + len(LINE) + 1).to_bytes(2, "little") + b"\x0a\0" + LINE + b"\0" + b"\0" * 9), ["10 SCREEN 2:CLOAD", "RUN"],
               'debug set_bp 0xFDDB {} { say "SCRMOD=[peek 0xFCAF]" }'),
    "files": (cas(0xEA, ASCII + b"\x1a" * (256 - len(ASCII))), ['10 OPEN"GRP:"AS#1:RUN"CAS:"', "RUN"],
              'after time 25 { foreach w {second already} { if {[string first $w [get_screen]] >= 0} { say $w } } }'),
}


def run(tmp, machine, name):
    tape, lines, look = CASES[name]
    base = os.path.join(tmp, f"{machine}_{name}")
    with open(base + ".cas", "wb") as f:
        f.write(tape)
    typed = "".join("after time %d { type \"%s\\r\" }\n" % (12 + n, line.replace('"', '\\"')) for n, line in enumerate(lines))
    with open(base + ".tcl", "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set said {{}}
proc say {{text}} {{ global said; if {{$said eq ""}} {{ set said $text }} }}
after time 11 {{ cassetteplayer insert {{{base}.cas}} }}
{typed}after time 14 {{ {look} }}
after time 41 {{ set f [open {{{base}.out}} w]; puts $f $said; close $f; exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=100)
    return open(base + ".out").read().strip() or "nothing"


def main():
    check = "--check" in sys.argv
    machines = OURS if check else REFS + OURS
    with tempfile.TemporaryDirectory(prefix="tapestart_") as tmp, concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs = [(m, c) for m in machines for c in CASES]
        got = dict(zip(jobs, pool.map(lambda j: run(tmp, *j), jobs)))
    if check:
        for line in open(os.path.join(HERE, "tapestart_probe.out")):
            if line.startswith(REFS):
                machine, name, answer = line.rstrip("\n").split(None, 2)
                got[machine, name] = answer
    else:
        print("# command: python3 evidence/tapestart_probe.py")
        for m in REFS:
            for c in CASES:
                print(f"{m:18} {c:8} {got[m, c]}")
    bad = sum(got[m, c] == "nothing" for m in REFS for c in CASES)        # a reference that says nothing proves nothing
    for ref, m in zip(REFS, OURS):
        unlike = [c for c in CASES if got[m, c] != got[ref, c]]
        bad += len(unlike)
        print(f"{m:18} {len(CASES) - len(unlike)} of {len(CASES)} as the {ref}" + "".join(f"; {c}: {got[m, c]}" for c in unlike))
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
