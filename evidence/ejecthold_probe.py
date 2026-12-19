# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/ejecthold_probe.py > evidence/AE_ejecthold.out
"""A directory lookup right after the disk is taken out: is the held root sector trusted?

Each phase does one directory operation, ejects disk A (a write watchpoint on $D001 = 1 runs `diska eject`), then
does a second operation at once, well inside the 2-second media check; $D001 = 2 puts the disk back. ON ERROR prints
each error as [E err line]. Every FDC command is logged with the phase marker in $D000:
  1 OPEN of a missing file, eject, OPEN of another missing file (the DOS project's case, under BASIC);
  2 FILES, eject, FILES;
  3 OPEN of a missing file, eject, OPEN of a file that exists;
  4 KILL of a missing file, eject, KILL of another missing file;
  5 OPEN of a missing file, eject, a 3 s pause, OPEN of a missing file (the media check's own path);
  6-9 as 1 with a pause between the eject and the second OPEN of 200 / 500 / 900 / 1400 FOR iterations, its
    length printed in jiffies as [P phase jiffies].
Clean-room: I/O register writes, the screen and work-area RAM only; no ROM byte is read.
"""
import collections, os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the counts are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

PROG = ['10 ON ERROR GOTO 900',
        '20 POKE&HD000,1:OPEN"NOPE1"FOR INPUT AS 1',
        '30 POKE&HD001,1:OPEN"NOPE2"FOR INPUT AS 1',
        '40 POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT',
        '50 POKE&HD000,2:FILES:POKE&HD001,1:FILES',
        '60 POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT',
        '70 POKE&HD000,3:OPEN"NOPE3"FOR INPUT AS 1',
        '80 POKE&HD001,1:OPEN"HAVE.TXT"FOR INPUT AS 1:CLOSE 1',
        '90 POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT',
        '100 POKE&HD000,4:KILL"NOPE4"',
        '110 POKE&HD001,1:KILL"NOPE5"',
        '120 POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT',
        '130 POKE&HD000,5:OPEN"NOPE6"FOR INPUT AS 1',
        '140 POKE&HD001,1:FOR T=0 TO 2500:NEXT:OPEN"NOPE7"FOR INPUT AS 1',
        '150 POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT',
        '160 FOR P=6 TO 9:READ N:POKE&HD000,P:OPEN"NOPE8"FOR INPUT AS 1',
        '170 POKE&HD001,1:Z=TIME:FOR T=0 TO N:NEXT:Z=TIME-Z:OPEN"NOPE9"FOR INPUT AS 1',
        '180 PRINT"[P";P;Z;"]";:POKE&HD001,2:POKE&HD000,0:FOR T=0 TO 2500:NEXT:NEXT',
        '190 PRINT"[DONE]":END',
        '200 DATA 200,500,900,1400',
        '900 PRINT"[E";ERR;ERL;"]":RESUME NEXT']
SETUP = ['OPEN"HAVE.TXT"FOR OUTPUT AS 1:PRINT#1,"X":CLOSE 1', 'CLS']
PHASES = {1: "miss,ej,miss", 2: "FILES,ej,FILES", 3: "miss,ej,exists", 4: "KILL,ej,KILL", 5: "miss,ej,3 s,miss",
          6: "miss,ej,200,miss", 7: "miss,ej,500,miss", 8: "miss,ej,900,miss", 9: "miss,ej,1400,miss"}


def kind(b):
    return ("R" if (b & 0xE0) == 0x80 else "W" if (b & 0xE0) == 0xA0 else
            "I" if (b & 0xF0) == 0xD0 else "S" if (b >> 5) == 0 else "?")


# the WD2793's command register: $7FB8 on the CF-3300 and ours, $7FF8 on the NMS 1200 (Philips-style mapping)
for side, m, base in (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200", 0x7FF8),
                      ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8)):
    log = probe_tmp.tmp(f"ejecthold_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"ejecthold_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%d:%d} $p $::wp_last_value "
           f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }} }}",
           f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}",
           "proc __ej {} { set p [debug read memory 0xD000]; "
           "if {$::wp_last_value == 1} { puts $::__cf \"$p:EJECT\"; flush $::__cf; diska eject } "
           f"elseif {{$::wp_last_value == 2}} {{ diska {{{dsk}}} }} }}",
           "debug set_watchpoint write_mem 0xD001 {} { __ej }")
    scr = omsx_repl.run_cases(m, [("direct", SETUP + PROG + ['RUN'])], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0", "NEW"), step=4.0,
                              run_gap=70.0, prologue=pro)[0] or ""
    v = open(log).read().split() if os.path.exists(log) else []
    rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)]
    print(f"== {side}: finished={'[DONE]' in scr}", flush=True)
    print("   screen: " + " | ".join(r.strip() for r in rows if r.strip())[:900], flush=True)
    by = collections.defaultdict(list)
    for x in v:
        f = x.split(":")
        if f[1] == "EJECT":
            by[int(f[0])].append("EJECT")
            continue
        k = kind(int(f[1], 16))
        by[int(f[0])].append(f"{k}{f[2]}/{f[3]}" if k in "RW" else k)
    for p, name in PHASES.items():
        print(f"  {p} {name:16s} " + " ".join(by[p]), flush=True)
