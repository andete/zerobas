# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/verifydefault_probe.py > evidence/AE_verifydefault.out
"""VERIFY's state at power-on, in Disk BASIC: the CF-3300 against ours.

Three writes of the same 2 KB file from Disk BASIC (the CF-3300, the VG-8020 + NMS 1200, ours): (1) as the machine boots, (2) after BDOS $2E VERIFY with
E = 0 through $F37D, (3) after $2E with E = 1. Each FDC command is logged (a write watchpoint on the WD2793
command register, recslow_fdc_probe.py's apparatus) with the phase marker in $D000. A phase whose data
writes are each followed by a READ of the same sector reads back (VERIFY on). Clean-room: I/O register
writes and reads and work-area RAM, our own 8-byte caller at $D100; no ROM byte is read.
"""
import collections, os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the counts are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

CALLER = "POKE&HD100,&H0E:POKE&HD101,&H2E:POKE&HD102,&H1E:POKE&HD104,&HCD:POKE&HD105,&H7D:POKE&HD106,&HF3:POKE&HD107,&HC9:DEFUSR=&HD100"
WRITE = 'OPEN "V{n}.TXT" FOR OUTPUT AS 1:FOR I=1 TO 20:PRINT#1,STRING$(98,65):NEXT:CLOSE 1'
LINES = [CALLER,
         f"POKE &HD000,1:{WRITE.format(n=1)}:POKE &HD000,0",
         "POKE&HD103,0:A=USR(0)",
         f"POKE &HD000,2:{WRITE.format(n=2)}:POKE &HD000,0",
         "POKE&HD103,1:A=USR(0)",
         f"POKE &HD000,3:{WRITE.format(n=3)}:POKE &HD000,0",
         'PRINT "[DONE]"']
PHASES = {1: "as booted", 2: "after VERIFY E=0", 3: "after VERIFY E=1"}


def kind(b):
    return ("READ" if (b & 0xE0) == 0x80 else "WRITE" if (b & 0xE0) == 0xA0 else
            "force-int" if (b & 0xF0) == 0xD0 else "restore/seek" if (b >> 5) == 0 else "other")


# the WD2793's command register: $7FB8 on the CF-3300 and ours, $7FF8 on the NMS 1200 (Philips-style mapping)
for side, m, base in (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200", 0x7FF8),
                      ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8)):
    log = probe_tmp.tmp(f"verifydefault_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"verifydefault_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%d:%d} $p $::wp_last_value "
           f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }} }}",
           f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}")
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0"), step=4.0,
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
        print(f"  {p} {name:18s} W={len(writes):2d} read back within 3 commands={backs:2d}  "
              + " ".join(f"{k}{t}/{s}" for k, t, s in cmds), flush=True)
