# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/dirtag_probe.py > evidence/AE_dirtag.out
"""D-DIRKEEP: where do the references keep the number of the directory sector they hold?

A disk with 17 more (empty) files written into the root on the host, so the root spans two sectors (logical 7 and 8). Phase 1: FILES (reads both). Phase 2: OPEN
F17.DAT FOR APPEND (its entry is in sector 8), CLOSE. Phase 3: FILES again within 2 s. Logged with the phase
marker in $D000: every FDC command (a write watchpoint on the command register) and every RAM write in
$C000-$FFFF whose value is 7 .. 13 (the address and the value). Printed: per phase the FDC sequence, and the cells
whose LAST value in each phase is the last directory sector read or written in that phase. A cell that follows the sector numbers as they are
read, and keeps it while nothing else is read, is the reference's tag. Clean-room: RAM data writes and I/O
register writes only; no ROM byte and no RAM-resident code is read.
"""
import collections, os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

LINES = ['FOR T=0 TO 2500:NEXT',
         'POKE &HD000,1:FILES:POKE &HD000,2:OPEN "F40.DAT" FOR APPEND AS 1:POKE &HD000,3:CLOSE 1:POKE &HD000,0',
         'POKE &HD000,4:OPEN "F40.DAT" FOR APPEND AS 1:PRINT#1,"Z":POKE &HD000,5:FILES:POKE &HD000,6:CLOSE 1:POKE &HD000,0',
         'CLS:PRINT "[DONE]"']
for side, m, base in (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200", 0x7FF8),
                      ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8)):
    log = probe_tmp.tmp(f"dirtag_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"dirtag_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())             # 17 empty files in the root's free slots (no cluster, size 0)
    slots = [o for o in range(7 * 512, 14 * 512, 32) if img[o] in (0, 0xE5)]
    for i, o in enumerate(slots[:100]):
        img[o:o + 32] = f"F{i + 1:<7d}DAT".encode() + bytes([0x20]) + bytes(20)
    open(dsk, "wb").write(img)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d F %02X %d/%d} $p $::wp_last_value "
           f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }} }}",
           f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}",
           "proc __ram {} { set p [debug read memory 0xD000]; set v $::wp_last_value; "
           "if {$p != 0 && $v >= 6 && $v <= 13} { puts $::__cf [format {%d W %04X=%02X} $p $::wp_last_address $v]; "
           "flush $::__cf } }",
           "debug set_watchpoint write_mem {0xC000 0xFFFF} {} { __ram }")
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0"), step=9.0,
                              run_gap=120.0, prologue=pro)[0]
    root = open(dsk, "rb").read()[7 * 512:14 * 512]
    names = [root[o:o + 11].decode("latin-1") for o in range(0, len(root), 32) if root[o] not in (0, 0xE5)]
    f40 = [root[o + 28] | root[o + 29] << 8 for o in range(0, len(root), 32) if root[o:o + 11] == b"F40     DAT"]
    print(f"== {side}: root entries {len(names)}, F40 size {f40}, F1..F100 all present: "
          f"{all(f'F{i:<7d}DAT' in names for i in range(1, 101))}", flush=True)
    print(f"== {side}: finished={'[DONE]' in (scr or '')}", flush=True)
    lines = open(log).read().splitlines() if os.path.exists(log) else []
    # per phase: the FDC sequence and each cell's last value. The root is logical 7 .. 13 (track 0: 0/8, 0/9 on
    # head 0, then 0/1 .. 0/5 on head 1); the last root sector touched is 13 after FILES, 9 after the OPEN (F40's
    # entry) and 9 after the CLOSE (its write) -- read off the FDC lines printed here.
    expect = {"1": 13, "2": 9, "3": 9, "4": 9, "5": 13, "6": 9}
    last = {}
    for p in ("1", "2", "3", "4", "5", "6"):
        seq, fin = [], {}
        for ln in lines:
            q, k, rest = ln.split(" ", 2)
            if q != p:
                continue
            if k == "F":
                b_, ts = rest.split()
                cmd = int(b_, 16)
                if (cmd & 0xE0) in (0x80, 0xA0):
                    seq.append(("R" if cmd & 0x20 == 0 else "W") + ts)
            else:
                a_, v = rest.split("=")
                fin[a_] = int(v, 16)
        print(f"  phase {p} FDC: {' '.join(seq)}")
        last[p] = (fin, expect[p])
    f1, f2, f3 = (last[p][0] for p in ("1", "2", "3"))
    cands = [a_ for a_ in f1 if f1[a_] == 13 and f2.get(a_) == 9 and f3.get(a_, 9) == 9]
    print(f"  candidates (13 after FILES, 9 after OPEN, 9 or untouched at CLOSE): {' '.join(sorted(cands)) or 'none'}")
    for want, tag in ((13, "absolute"), (6, "root-relative")):
        hits = sorted(a_ for a_ in f1 if f1[a_] == want)
        print(f"  phase 1 cells ending on {want} ({tag}): " + (" ".join(
            f"{a_}->{f2.get(a_, '-')}/{f3.get(a_, '-')}" for a_ in hits) or "none"))
