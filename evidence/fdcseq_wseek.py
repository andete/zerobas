#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BLKIOPERCALL (2026-12-02): WHICH sectors the 32 KB WSEEK write (128 WRBLK calls of 256 B, disk_probe_wrblk_alt's
phase 7) writes and reads, on the CF-3300 and on zerobas -- fdccount_probe.py's phase binning with fdcseq_probe.py's
per-command track / sector / side logging. It decides when the CF-3300 writes its FAT back during a WRBLK run (at
every call that grew the file, or not), which D-COPYSLOW step 3 S3's per-call write-back assumed from a COPY.
Clean room: a write watchpoint on the WD2793's command register ($7FB8) and reads of its track / sector registers and
the drive latch (memory-mapped I/O, as fdcseq_probe.py does) and of the exerciser's PHASE byte in RAM; no ROM byte.

    python3 -u scratchpad/fdcseq_wseek.py [ours] [cf]
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import probe_tmp                                    # noqa: E402
import disk_probe_wrblk_alt as A                    # noqa: E402
RT = A.RT
PHASE = 7


def seq(machine, tag):
    dsk = probe_tmp.tmp(f"fdcseqw_{tag}.dsk")
    A.build(RT.DEFAULT_DOS, dsk, A.assemble(), False, True)
    out = probe_tmp.tmp(f"fdcseqw_{tag}.txt")
    if os.path.exists(out):
        os.remove(out)
    tcl = (f"set fc_f [open {{{out}}} w]\n"
           "debug set_watchpoint write_mem 0x7FB8 {} { set v $::wp_last_value; "
           f"if {{$v >= 0x80 && $v < 0xC0 && [debug read memory 0xC000] == {PHASE}}} {{ "
           "puts $::fc_f \"[expr {$v < 0xA0 ? {R} : {W}}] [debug read memory 0x7FB9] "
           "[debug read memory 0x7FBA] [debug read memory 0x7FBC]\"; flush $::fc_f } }\n")
    A.run_once(machine, dsk, 14, 600, 900, None, extra_tcl=tcl)
    rows = [ln.split() for ln in open(out)] if os.path.exists(out) else []
    # logical sector = (track * 2 + side) * 9 + sector - 1 on the 720 KB disk (side: the latch's bit 0)
    cmds = [(k, (int(t) * 2 + (int(l) & 1)) * 9 + int(s) - 1) for k, t, s, l in rows]
    fat = [c for c in cmds if 1 <= c[1] <= 6]
    dirs = [c for c in cmds if 7 <= c[1] <= 13]
    data = [c for c in cmds if c[1] >= 14]
    print(f"{tag}: {len(cmds)} commands in phase {PHASE}: FAT R {sum(k == 'R' for k, _ in fat)} "
          f"W {sum(k == 'W' for k, _ in fat)}, directory R {sum(k == 'R' for k, _ in dirs)} "
          f"W {sum(k == 'W' for k, _ in dirs)}, data R {sum(k == 'R' for k, _ in data)} W {sum(k == 'W' for k, _ in data)}",
          flush=True)
    print(f"  {tag} sequence: " + " ".join(f"{k}{n}" for k, n in cmds), flush=True)
    print(f"  {tag} raw (kind track sector latch): " + " ".join("/".join(r) for r in rows), flush=True)


which = sys.argv[1:] or ["ours", "cf"]
if "ours" in which:
    seq(RT.OUR_MACHINE, "ours")
if "cf" in which:
    seq(RT.REF_MACHINE, "cf")
