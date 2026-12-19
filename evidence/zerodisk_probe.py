# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/zerodisk_probe.py > evidence/AE_zerodisk.out
"""Disk BASIC on an unformatted disk: a 720 KB image of zero bytes in drive A, inserted after boot.
Second disk ("fat00"): disk/test720.dsk (a good BPB, files) with the media byte of both FAT copies set to $00.

Each statement runs on its own line under ON ERROR, which prints [E err line], after a 3 s pause (past the
2-second media check, so each meets a fresh mount, as one typed at the prompt); the FDC commands are logged per
line marker ($D000). Statements: FILES, OPEN of a name FOR INPUT, OPEN FOR OUTPUT, KILL, DSKF(0), LOAD.
Clean-room: I/O register writes, the screen and work-area RAM only; no ROM byte is read.
"""
import collections, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the counts are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

STMTS = ['FILES', 'OPEN"A.TXT"FOR INPUT AS 1', 'OPEN"B.TXT"FOR OUTPUT AS 1:CLOSE 1', 'KILL"A.TXT"',
         'PRINT DSKF(0)', 'LOAD"A.BAS"']
PROG = ['10 ON ERROR GOTO 900']
for i, s in enumerate(STMTS):
    PROG.append(f'{20 + 10 * i} FOR T=0 TO 2500:NEXT:POKE&HD000,{i + 1}:{s}:PRINT"[OK";{i + 1};"]"')
PROG += [f'{20 + 10 * len(STMTS)} POKE&HD000,0:PRINT"[DONE]":END', '900 PRINT"[E";ERR;ERL;"]":RESUME NEXT']


def kind(b):
    return ("R" if (b & 0xE0) == 0x80 else "W" if (b & 0xE0) == 0xA0 else
            "I" if (b & 0xF0) == 0xD0 else "S" if (b >> 5) == 0 else "?")


for disk in ("zero", "fat00"):
 for side, m, base in (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200", 0x7FF8),
                       ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8)):
     log = probe_tmp.tmp(f"zerodisk_{m}.txt")
     if os.path.exists(log):
         os.unlink(log)
     boot = probe_tmp.tmp(f"zerodisk_boot_{m}.dsk")
     with open(os.path.join(REPO, "disk", "empty720.dsk"), "rb") as f, open(boot, "wb") as g:
         g.write(f.read())
     zero = probe_tmp.tmp(f"zerodisk_{m}.dsk")
     with open(zero, "wb") as g:
         if disk == "zero":
             g.write(bytes(737280))
         else:
             b = bytearray(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
             b[512] = b[512 * 4] = 0
             g.write(b)
     pro = (f"set __cf [open {{{log}}} w]",
            "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
            "{ puts $::__cf [format {%d:%02X:%d:%d} $p $::wp_last_value "
            f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }} }}",
            f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}",
            f"proc __ins {{}} {{ if {{$::wp_last_value == 1}} {{ diska {{{zero}}} }} }}",
            "debug set_watchpoint write_mem 0xD001 {} { __ins }")
     scr = omsx_repl.run_cases(m, [("direct", PROG + ['POKE&HD001,1', 'RUN'])], batch=False, diska=boot, boot=14.0,
                               reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0", "NEW"), step=4.0,
                               run_gap=80.0, prologue=pro)[0] or ""
     v = open(log).read().split() if os.path.exists(log) else []
     rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)]
     print(f"== {disk} {side}: finished={'[DONE]' in scr}", flush=True)
     j = " | ".join(r.strip() for r in rows if r.strip())
     print("   screen: " + j[j.find("RUN"):][:700], flush=True)
     by = collections.defaultdict(list)
     for x in v:
         f = x.split(":")
         k = kind(int(f[1], 16))
         by[int(f[0])].append(f"{k}{f[2]}/{f[3]}" if k in "RW" else k)
     for i, s in enumerate(STMTS):
         print(f"  {i + 1} {s:34s} " + " ".join(by[i + 1])[:200], flush=True)
