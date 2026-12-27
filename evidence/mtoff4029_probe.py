#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The disk ROM's entries $401F (MTOFF, published) and $4029, called with CALSLT in the slot at $F348 right after FILES: the registers
that come back, and how long after the call the drive's light goes out, with a run without the call beside it. The emulator puts
the light out up to a second after the motor's command. MACHINE+EXTENSION plugs in a second interface. "in" names the slots in which
the published $401F was entered during the call, and the table at $FB21 is what the entry works from. Programs that stop the motor themselves call $4029 on every machine.

CLEAN-ROOM: our own routine in RAM; the registers it stores, the interrupt state and the drive light. No ROM byte is read.

    python3 evidence/mtoff4029_probe.py MACHINE... > evidence/mtoff4029_probe.out"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), *([".."] if "evidence" in __file__ else ["..", ".."]))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "tools")]
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

BOOT = {"National_CF-3300": 16, "Panasonic_FS-A1GT": 18, "Panasonic_FS-A1ST": 18}


def code(ix):
    c = bytes.fromhex("3E12 01 5634 11 9A78 21 DEBC FD2A47F3 DD21") + bytes((ix & 255, ix >> 8)) + bytes.fromhex("CD1C00" if ix else "000000")
    after = 0xD000 + len(c)
    return c + bytes.fromhex("2200D1 ED5302D1 ED4304D1 F5 E1 2206D1 C9"), after


def one(tmp, machine, ix, disk):
    c, after = code(ix)
    script, out, dsk = (os.path.join(tmp, f"{machine}_{ix:X}.{x}") for x in ("tcl", "out", "dsk"))
    with open(disk, "rb") as a, open(dsk, "wb") as b:
        b.write(a.read())
    t = BOOT.get(machine, 20)
    pokes = "; ".join(f"poke 0x{0xD000 + i:X} 0x{x:02X}" for i, x in enumerate(c))
    with open(script, "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set f [open {{{out}}} w]
set at 0; set in 0
trace add variable ::led_FDD write lamp
proc lamp {{args}} {{ if {{$::at && $::led_FDD ne "on"}} {{ puts $::f "out [format %.1f [expr {{[machine_info time] - $::at}}]]"; set ::at 0 }} }}
after time {t} {{ type "\\r\\rCLEAR200,&HCFFF:SCREEN0\\r" }}
after time {t + 4} {{ {pokes}; type "DEFUSR=&HD000\\r" }}
after time {t + 7} {{ type "FILES:A=USR(0)\\r" }}
after time {t + 6.5} {{
  debug set_bp 0xD000 {{}} {{ puts $::f "before $::led_FDD"; set ::in 1 }}
  debug set_bp 0x401F {{$::in}} {{ set p [expr {{([debug read ioports 0xA8] >> 2) & 3}}]; set x [expr {{[peek [expr {{0xFCC1 + $p}}]] & 0x80}}]
    if {{$x}} {{ append p - [expr {{(([peek 0xFFFF] ^ 255) >> 2) & 3}}] }}; puts $::f "slot $p" }}
  debug set_bp 0x{after:X} {{}} {{ set ::in 0; set ::at [machine_info time]; if {{$::led_FDD ne "on"}} {{ puts $::f "out 0.0" }}; after time 6 {{
    set r {{}}; foreach a {{0xD107 0xD106 0xD105 0xD104 0xD103 0xD102 0xD101 0xD100}} {{ append r [format %02X [peek $a]] }}
    set d {{}}; for {{set i 0}} {{$i < 8}} {{incr i}} {{ append d [format %02X [peek [expr {{0xFB21 + $i}}]]] }}
    puts $::f "regs $r table $d"; close $::f; exit }} }}
}}
after time {t + 25} {{ puts $f "no answer"; close $f; exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine.split("+")[0], *[x for e in machine.split("+")[1:] for x in ("-ext", e)], "-diska", dsk,
                                              *(["-diskb", dsk] if "+" in machine else []), "-script", script]),
                   capture_output=True, timeout=240)
    w = open(out).read().split() if os.path.exists(out) else []
    if "regs" not in w:
        return "no answer: " + " ".join(w)
    r = w[w.index("regs") + 1]
    out = f"out after {w[w.index('out') + 1]} s" if "out" in w else "still on after 6 s"
    return f"light {w[w.index('before') + 1]}, {out}" + (f";  AF={r[:4]} BC={r[4:8]} DE={r[8:12]} HL={r[12:]} in {','.join(w[i + 1] for i, x in enumerate(w) if x == 'slot') or 'none'}; table {w[w.index('table') + 1]}" if ix else "")


def main():
    disk = os.path.join(ROOT, "disk", "test720.dsk")
    print("# command: python3 evidence/mtoff4029_probe.py " + " ".join(sys.argv[1:]))
    print("# in: A=12 BC=3456 DE=789A HL=BCDE")
    with tempfile.TemporaryDirectory(prefix="mtoff_") as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = [(m, ix, pool.submit(one, tmp, m, ix, disk)) for m in sys.argv[1:] for ix in (0, 0x401F, 0x4029)]
        for m, ix, g in got:
            print(f"{m:38} {f'${ix:04X}' if ix else 'none '}  {g.result()}")


if __name__ == "__main__":
    main()
