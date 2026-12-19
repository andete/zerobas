# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/closedir_probe.py > evidence/AE_closedir.out
"""CLOSE's directory sector: when do the references read it before writing the entry?

At CLOSE both references write the directory sector without reading it (evidence/AE_verifydefault.out), so the
sector is kept from OPEN. Each phase opens a file for output, does something between, then closes it; every FDC
command is logged (a write watchpoint on the WD2793 command register) with the phase marker in $D000:
  1 all on one line (the baseline);
  2 OPEN on one line, PRINT# + CLOSE on the next after a 3 s pause (the 2-second media check between);
  3 FILES between OPEN and CLOSE (the directory read again into the same buffer);
  4 a second file opened and closed between (another entry's sector work);
  5 OPEN + PRINT# of 2 KB (data through the data buffer), then CLOSE;
  6 FILES twice on one line; 7 FILES, a 3 s pause, FILES; 8 KILL of another file between OPEN and CLOSE;
  9 DSKF between OPEN and CLOSE.
Clean-room: I/O register writes and work-area RAM only; no ROM byte is read.
"""
import collections, os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the counts are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

LINES = ['MAXFILES=2',
         'POKE &HD000,1:OPEN "C1.TXT" FOR OUTPUT AS 1:PRINT#1,"X":CLOSE 1:POKE &HD000,0',
         'POKE &HD000,2:OPEN "C2.TXT" FOR OUTPUT AS 1',
         'FOR T=0 TO 2500:NEXT:PRINT#1,"X":CLOSE 1:POKE &HD000,0',
         'POKE &HD000,3:OPEN "C3.TXT" FOR OUTPUT AS 1:FILES:CLOSE 1:POKE &HD000,0',
         'POKE &HD000,4:OPEN "C4.TXT" FOR OUTPUT AS 1:OPEN "C5.TXT" FOR OUTPUT AS 2:CLOSE 2:CLOSE 1:POKE &HD000,0',
         'POKE &HD000,5:OPEN "C6.TXT" FOR OUTPUT AS 1:FOR I=1 TO 20:PRINT#1,STRING$(98,65):NEXT:CLOSE 1:POKE &HD000,0',
         'POKE &HD000,6:FILES:FILES:POKE &HD000,0',
         'POKE &HD000,7:FILES',
         'FOR T=0 TO 2500:NEXT:FILES:POKE &HD000,0',
         'POKE &HD000,8:OPEN "C7.TXT" FOR OUTPUT AS 1:KILL "C1.TXT":CLOSE 1:POKE &HD000,0',
         'POKE &HD000,9:OPEN "C8.TXT" FOR OUTPUT AS 1:PRINT DSKF(0):CLOSE 1:POKE &HD000,0',
         'CLS:PRINT "[DONE]"']
PHASES = {1: "one line", 2: "3 s pause", 3: "FILES between", 4: "another file", 5: "2 KB of data", 6: "FILES twice",
          7: "FILES,3 s,FILES", 8: "KILL between", 9: "DSKF between"}


def kind(b):
    return ("READ" if (b & 0xE0) == 0x80 else "WRITE" if (b & 0xE0) == 0xA0 else
            "force-int" if (b & 0xF0) == 0xD0 else "restore/seek" if (b >> 5) == 0 else "other")


# the WD2793's command register: $7FB8 on the CF-3300 and ours, $7FF8 on the NMS 1200 (Philips-style mapping)
for side, m, base in (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200", 0x7FF8),
                      ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8)):
    log = probe_tmp.tmp(f"closedir_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"closedir_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%d:%d} $p $::wp_last_value "
           f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }} }}",
           f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}")
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0"), step=9.0,
                              run_gap=60.0, prologue=pro)[0]
    v = open(log).read().split() if os.path.exists(log) else []
    print(f"== {side}: finished={'[DONE]' in (scr or '')}", flush=True)
    by = collections.defaultdict(list)
    for x in v:
        p, b, trk, sec = x.split(":")
        k = kind(int(b, 16))
        if k in ("READ", "WRITE"):
            by[int(p)].append((k[0], int(trk), int(sec)))
    for p, name in PHASES.items():
        cmds = by[p]
        writes = [(t, s) for k, t, s in cmds if k == "W"]
        backs = sum(1 for i, (k, t, s) in enumerate(cmds) if k == "W" and any(
            k2 == "R" and (t2, s2) == (t, s) for k2, t2, s2 in cmds[i + 1:i + 4]))
        print(f"  {p} {name:14s} "
              + " ".join(f"{k}{t}/{s}" for k, t, s in cmds), flush=True)
